'use strict';
const $ = id => document.getElementById(id);
const socket = io();
let selfId = null, room = null, hls = null, applyingRemote = false;
let localStream = null, screenStream = null;
const peers = new Map();

const pathCode = location.pathname.match(/\/room\/([A-Za-z0-9]+)/)?.[1];
if (pathCode) $('joinCode').value = pathCode.toUpperCase();

function enterRoom(data) {
  room = data.room; selfId = data.selfId;
  $('home').classList.add('hidden'); $('room').classList.remove('hidden');
  history.replaceState(null, '', '/room/' + room.code);
  renderRoom(room);
  $('chatBox').innerHTML = '';
  room.chat.forEach(addChat);
  if (room.media) showMedia(room.media, room.playback);
}
function renderRoom(r) {
  room = r;
  $('roomTitle').textContent = r.name + (r.adult ? ' 🔞' : '');
  $('roomCode').textContent = r.code;
  $('roomMeta').textContent = (r.hostId === selfId ? 'Waxaad tahay martigeliyaha' : 'Waxaad tahay marti') + ' • ' + r.users.length + ' qof';
  $('users').textContent = '👥 ' + r.users.map(u => u.nickname).join(', ');
}
$('createBtn').onclick = () => socket.emit('create-room',
  { nickname: $('nick1').value, roomName: $('roomName').value, adult: $('adult').checked },
  r => r.ok ? enterRoom(r) : ($('homeError').textContent = r.error));
$('joinBtn').onclick = () => socket.emit('join-room',
  { nickname: $('nick2').value, roomCode: $('joinCode').value, adultConfirmed: $('adultConfirm').checked },
  r => r.ok ? enterRoom(r) : ($('homeError').textContent = r.error));
$('copyCode').onclick = () => navigator.clipboard?.writeText(room.code);
$('copyLink').onclick = () => navigator.clipboard?.writeText(location.origin + '/room/' + room.code);
$('leaveBtn').onclick = () => { socket.emit('leave-room'); location.href = '/'; };

/* Watch together */
function showMedia(media, playback) {
  const player = $('player'), embed = $('embed');
  $('stageEmpty').classList.add('hidden'); $('stageMsg').classList.add('hidden');
  if (hls) { hls.destroy(); hls = null; }
  player.pause(); player.removeAttribute('src'); embed.removeAttribute('src');
  if (!media) { player.classList.add('hidden'); embed.classList.add('hidden'); $('stageEmpty').classList.remove('hidden'); return; }
  if (media.type === 'embed') {
    player.classList.add('hidden'); embed.classList.remove('hidden'); embed.src = media.src;
    return;
  }
  embed.classList.add('hidden'); player.classList.remove('hidden');
  const isHls = /\.m3u8/i.test(decodeURIComponent(media.src));
  if (isHls && window.Hls?.isSupported()) {
    hls = new Hls(); hls.loadSource(media.src); hls.attachMedia(player);
  } else player.src = media.src;
  player.muted = false;
  const startAt = playback ? playback.time + (playback.playing ? (Date.now() - playback.at) / 1000 : 0) : 0;
  player.addEventListener('loadedmetadata', () => { if (startAt > 2) player.currentTime = startAt; }, { once: true });
  player.play().catch(() => { player.muted = true; player.play().catch(() => {}); });
}
$('watchBtn').onclick = async () => {
  const url = $('watchUrl').value.trim();
  if (!url) return;
  $('watchError').textContent = '⏳ Filmka waa la raadinayaa…';
  $('watchBtn').disabled = true;
  try {
    const res = await fetch('/api/resolve', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url }) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Lama furi karin.');
    $('watchUrl').value = ''; $('watchError').textContent = '';
    socket.emit('set-media', { type: data.type, src: data.src });
  } catch (e) { $('watchError').textContent = e.message; }
  $('watchBtn').disabled = false;
};
$('closeMedia').onclick = () => socket.emit('set-media', null);
const player = $('player');
for (const ev of ['play', 'pause', 'seeked']) {
  player.addEventListener(ev, () => {
    if (applyingRemote || player.classList.contains('hidden')) return;
    socket.emit('playback', { playing: !player.paused, time: player.currentTime });
  });
}
socket.on('media', m => showMedia(m, { playing: true, time: 0, at: Date.now() }));
socket.on('playback', p => {
  if (player.classList.contains('hidden')) return;
  applyingRemote = true;
  const target = p.time + (p.playing ? (Date.now() - p.at) / 1000 : 0);
  if (Math.abs(player.currentTime - target) > 1.5) player.currentTime = target;
  (p.playing ? player.play() : player.pause())?.catch?.(() => {});
  setTimeout(() => applyingRemote = false, 300);
});

/* Chat + reactions */
function addChat(m) {
  const d = document.createElement('div');
  d.className = 'msg' + (m.from === selfId ? ' me' : '');
  const b = document.createElement('b'); b.textContent = m.nickname;
  d.append(b, document.createTextNode(m.text));
  $('chatBox').append(d); $('chatBox').scrollTop = 1e9;
}
function sendChat() { const v = $('chatInput').value.trim(); if (v) { socket.emit('chat', v); $('chatInput').value = ''; } }
$('chatBtn').onclick = sendChat;
$('chatInput').addEventListener('keydown', e => { if (e.key === 'Enter') sendChat(); });
socket.on('chat', addChat);
socket.on('room', renderRoom);
$('heartBtn').onclick = () => socket.emit('reaction', '❤️');
socket.on('reaction', emoji => {
  const s = document.createElement('span');
  s.className = 'floatHeart'; s.textContent = emoji;
  s.style.left = (10 + Math.random() * 80) + 'vw';
  $('hearts').append(s); setTimeout(() => s.remove(), 2700);
});

/* Camera / mic / screen (WebRTC mesh) */
function tile(id, stream, muted) {
  let v = document.querySelector(`video[data-peer="${id}"]`);
  if (!v) {
    v = document.createElement('video'); v.dataset.peer = id; v.autoplay = true; v.playsInline = true;
    v.title = 'Taabo si shaashaddu u weynaato';
    v.onclick = () => { (v.requestFullscreen || v.webkitEnterFullscreen)?.call(v); };
    $('tiles').append(v);
  }
  v.srcObject = stream; v.muted = !!muted;
}
function makePeer(id, initiator) {
  if (peers.has(id)) return peers.get(id);
  const pc = new RTCPeerConnection({ iceServers: [{ urls: 'stun:stun.l.google.com:19302' }] });
  peers.set(id, pc);
  const stream = screenStream || localStream;
  stream?.getTracks().forEach(t => pc.addTrack(t, stream));
  pc.ontrack = e => tile(id, e.streams[0], false);
  pc.onicecandidate = e => { if (e.candidate) socket.emit('signal', { to: id, data: { ice: e.candidate } }); };
  if (initiator) pc.createOffer().then(o => pc.setLocalDescription(o))
    .then(() => socket.emit('signal', { to: id, data: { sdp: pc.localDescription } })).catch(() => {});
  return pc;
}
socket.on('peer-joined', id => { if (localStream || screenStream) makePeer(id, true); });
socket.on('peer-left', id => { peers.get(id)?.close(); peers.delete(id); document.querySelector(`video[data-peer="${id}"]`)?.remove(); });
socket.on('signal', async ({ from, data }) => {
  const pc = makePeer(from, false);
  try {
    if (data.sdp) {
      await pc.setRemoteDescription(data.sdp);
      if (data.sdp.type === 'offer') {
        const ans = await pc.createAnswer();
        await pc.setLocalDescription(ans);
        socket.emit('signal', { to: from, data: { sdp: pc.localDescription } });
      }
    } else if (data.ice) await pc.addIceCandidate(data.ice);
  } catch {}
});
async function ensureLocal(video) {
  if (!localStream) localStream = await navigator.mediaDevices.getUserMedia({ video, audio: true });
  else if (video && !localStream.getVideoTracks().length) {
    const s = await navigator.mediaDevices.getUserMedia({ video: true });
    s.getVideoTracks().forEach(t => localStream.addTrack(t));
  }
  tile('me', screenStream || localStream, true);
  // (Re)connect to everyone already in the room
  room.users.filter(u => u.id !== selfId).forEach(u => {
    peers.get(u.id)?.close(); peers.delete(u.id); makePeer(u.id, true);
  });
}
$('micBtn').onclick = async e => {
  try {
    await ensureLocal(false);
    const t = localStream.getAudioTracks()[0];
    t.enabled = !t.enabled; e.currentTarget.classList.toggle('on', t.enabled);
  } catch { alert('Codka lama furi karin. Oggolaanshaha microphone-ka hubi.'); }
};
$('camBtn').onclick = async e => {
  try {
    await ensureLocal(true);
    const t = localStream.getVideoTracks()[0];
    t.enabled = !t.enabled; e.currentTarget.classList.toggle('on', t.enabled);
    tile('me', screenStream || localStream, true);
  } catch { alert('Camera-ga lama furi karin. Oggolaanshaha camera-ga hubi.'); }
};
$('screenBtn').onclick = async e => {
  try {
    if (!navigator.mediaDevices.getDisplayMedia) throw new Error('no');
    screenStream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
    tile('me', screenStream, true);
    e.currentTarget.classList.add('on');
    room.users.filter(u => u.id !== selfId).forEach(u => {
      peers.get(u.id)?.close(); peers.delete(u.id); makePeer(u.id, true);
    });
    screenStream.getVideoTracks()[0].onended = () => { screenStream = null; e.currentTarget.classList.remove('on'); if (localStream) tile('me', localStream, true); };
  } catch { alert('Wadaag shaashad qalabkan kuma shaqeeyo (iPhone Safari wuu xannibaa). Computer isticmaal.'); }
};
