'use strict';
/* Qolka Jacaylka — watch-together room page.
   Served at /telegram and /mini. Opening it creates a private room and an
   invite link (/telegram?room=CODE); whoever opens the invite joins the
   same room: shared film, chat, and a clear joined/not-joined status.
   The pasted film link is cleared from the screen as soon as it plays,
   so the source website and its title are never shown. */
module.exports = `<!DOCTYPE html>
<html lang="so">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Qolka Jacaylka</title>
<script src="https://telegram.org/js/telegram-web-app.js"><\/script>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.5.13/dist/hls.min.js"><\/script>
<script src="/socket.io/socket.io.js"><\/script>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
  html, body { overflow-x: hidden; }
  body { font-family: -apple-system, system-ui, sans-serif; background: #160a26; color: #fff;
         min-height: 100dvh; }
  .wrap { max-width: 560px; margin: 0 auto; padding-bottom: calc(18px + env(safe-area-inset-bottom)); }
  header { padding: 14px 16px 10px; display: flex; align-items: center; gap: 8px; }
  header .heart { color: #ff4d7e; font-size: 24px; }
  header h1 { font-size: 19px; }
  header .badge { margin-left: 8px; background: #ff4d7e; color: #fff; font-size: 11px;
                  font-weight: 700; padding: 3px 8px; border-radius: 20px; }
  #topActions { display: flex; gap: 8px; margin: 0 16px 12px; }
  #countBadge { margin-left: auto; background: #2a1844; color: #e6d9f2; font-size: 13px;
                font-weight: 800; padding: 4px 10px; border-radius: 20px; }
  #countBadge.joined { background: #123d28; color: #b9f4d2; }
  #stage { position: relative; width: 100%; aspect-ratio: 16/9; background: #000;
           display: flex; align-items: center; justify-content: center; }
  #stage.full { aspect-ratio: 16/9; }
  video, iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; background: #000; object-fit: contain; }
  .hidden { display: none !important; }
  /* Covers the source player's title/download bar so only the film shows. */
  #topCover { position: absolute; top: 0; left: 0; right: 0; height: 58px;
              background: #000; z-index: 3; pointer-events: none; }
  #empty { text-align: center; padding: 20px; color: #cbb8dd; font-size: 15px; line-height: 1.5; }
  #empty .big { font-size: 44px; color: #ff4d7e; }
  #loading { position: absolute; inset: 0; display: flex; flex-direction: column; gap: 10px;
             align-items: center; justify-content: center; background: rgba(0,0,0,.75); font-size: 15px; }
  .spin { width: 38px; height: 38px; border-radius: 50%; border: 4px solid #4a2b63;
          border-top-color: #ff4d7e; animation: s 0.8s linear infinite; }
  @keyframes s { to { transform: rotate(360deg); } }
  main { padding: 14px 16px 0; display: flex; flex-direction: column; gap: 12px; }
  .row { display: flex; gap: 8px; }
  input[type=url], input[type=text] { flex: 1; min-width: 0; padding: 13px 12px; border-radius: 12px;
                    border: 1px solid #4a2b63; background: #1e1030; color: #fff; font-size: 16px; }
  button { padding: 13px 16px; border-radius: 12px; border: 0; font-size: 15px; font-weight: 700;
           background: #2a1844; color: #fff; cursor: pointer; min-height: 48px; }
  button.primary { background: #ff4d7e; }
  button:disabled { opacity: .55; }
  label.check { display: flex; gap: 9px; align-items: center; font-size: 14px; color: #e6d9f2; }
  label.check input { width: 20px; height: 20px; accent-color: #ff4d7e; flex: none; }
  #error { color: #ff9db4; font-size: 14px; line-height: 1.5; white-space: pre-wrap; }
  .hint { color: #a98fc4; font-size: 13px; line-height: 1.55; }
  .card { background: #241040; border: 1px solid #3a1e63; border-radius: 20px; padding: 16px; }
  .card h2 { font-size: 17px; margin-bottom: 8px; }
  .card p { color: #cbb8dd; font-size: 14px; line-height: 1.55; }
  #inviteLink { width: 100%; margin: 12px 0 10px; padding: 13px 12px; border-radius: 12px;
                border: 1px solid #4a2b63; background: #150826; color: #fff; font-size: 14px; }
  #copyBtn { flex: 1; background: #ffe600; color: #1a1a1a; }
  #shareBtn { flex: 1; background: #7b2ff7; }
  #chatBox { display: flex; flex-direction: column; gap: 8px; max-height: 320px; overflow-y: auto;
             padding: 4px 2px 10px; }
  .msg { align-self: flex-start; max-width: 86%; background: #33205a; border-radius: 16px;
         padding: 9px 12px; font-size: 15px; line-height: 1.45; word-break: break-word; }
  .msg.me { align-self: flex-end; background: #5b2a86; }
  .msg b { display: block; font-size: 12px; color: #ffd166; margin-bottom: 2px; }
  .msg.sys { align-self: center; background: transparent; color: #a98fc4; font-size: 13px; text-align: center; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
  .chips button { min-height: 42px; padding: 9px 14px; border-radius: 999px; font-weight: 600;
                  background: #2a1844; border: 1px solid #4a2b63; font-size: 14px; }
  #chatInput { border-radius: 999px; padding: 13px 16px; }
  #chatBtn { flex: none; width: 52px; height: 52px; min-height: 52px; border-radius: 50%;
             background: #ffd60a; color: #1a1a1a; font-size: 20px; padding: 0; }
  #joinGate { margin: 0 16px 12px; text-align: center; }
  #playBtn { flex: none; min-width: 104px; min-height: 52px; font-size: 17px; }
  #toast { position: fixed; left: 50%; top: calc(12px + env(safe-area-inset-top)); z-index: 50;
           transform: translate(-50%, -140%); transition: transform .35s ease;
           width: min(92vw, 480px); background: #2a1844; color: #fff; border: 1px solid #ff4d7e;
           border-radius: 16px; padding: 12px 16px; box-shadow: 0 10px 30px rgba(0,0,0,.55);
           font-size: 15px; line-height: 1.4; cursor: pointer; }
  #toast.show { transform: translate(-50%, 0); }
  #toast b { color: #ffd166; display: block; font-size: 13px; margin-bottom: 2px; }
  .chatRow { position: sticky; bottom: calc(8px + env(safe-area-inset-bottom));
             background: #241040; padding-top: 8px; }
  #joinGate button { width: 100%; margin-top: 12px; }
</style>
</head>
<body>
<div class="wrap">
<div id="toast" role="alert"></div>
<header><span class="heart">♥</span><h1>Qolka Jacaylka</h1><span id="countBadge">👤 0</span><span class="badge">18+</span></header>
<div id="topActions">
  <button id="copyBtn">📋 Koobiyee</button>
  <button id="shareBtn">↗ Wadaag</button>
</div>
<input id="inviteLink" type="text" readonly class="hidden" value="">
<section id="joinGate" class="card hidden">
  <h2>Ku soo dhawoow ❤️</h2>
  <p>Qof ayaa kugu casuumay inaad wadajir u daawataan. Xaqiiji inaad 18+ tahay si aad u gasho qolka.</p>
  <button id="joinBtn" class="primary">Waxaan 18+ ahay — gal qolka</button>
  <p id="joinError" class="hint" style="margin-top:10px"></p>
</section>
<section id="stage">
  <div id="empty"><div class="big">♥</div>Link film hoos ku dheji, kadib <b>▶ Daar</b> taabo.<br>Film-ku halkan ayuu ka socdaa, labadiinaba.</div>
  <video id="player" class="hidden" controls playsinline autoplay></video>
  <div id="topCover" class="hidden"></div>
  <iframe id="embed" class="hidden" allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="no-referrer"></iframe>
  <div id="loading" class="hidden"><div class="spin"></div><div>Link-ga waa la furayaa…</div></div>
</section>
<main>
  <div class="row">
    <input id="url" type="url" inputmode="url" autocomplete="off" placeholder="" aria-label="Link film">
    <button id="playBtn" class="primary">▶ Daar</button>
  </div>
  <label class="check"><input type="checkbox" id="adult"> Waxaan xaqiijinayaa inaan 18+ ahay</label>
  <p id="error"></p>
  <div class="row">
    <button id="backBtn" style="flex:1">⏪ 10s</button>
    <button id="pauseBtn" style="flex:1.4">⏯ Play / Pause</button>
    <button id="fwdBtn" style="flex:1">10s ⏩</button>
  </div>
  <div class="row">
    <button id="fsBtn" style="flex:1">⛶ Shaashad buuxda</button>
    <button id="stopBtn" style="flex:1">× Xir film-ka</button>
  </div>


  <section class="card" id="chatCard">
    <h2>💬 Sheekada qolka</h2>
    <div id="chatBox"></div>
    <div class="chips">
      <button data-say="Waan ku jeclahay ❤️">Waan ku jeclahay ❤️</button>
      <button data-say="Waan kuu xiisay 🥺">Waan kuu xiisay 🥺</button>
      <button id="loveQ">💌 Su'aal jacayl</button>
    </div>
    <div class="row chatRow">
      <input id="chatInput" type="text" placeholder="Qor farriin…" maxlength="500">
      <button id="chatBtn" aria-label="Dir">➤</button>
    </div>
  </section>
</main>
</div>
<script>
(function () {
  var tg = window.Telegram && window.Telegram.WebApp;
  if (tg) { try { tg.ready(); tg.expand(); } catch (e) {} }
  var $ = function (id) { return document.getElementById(id); };
  var player = $('player'), embed = $('embed'), stage = $('stage');
  var hls = null, lastUrl = '', triedFrame = false, applyingRemote = false, lastMediaKey = '', lastMediaAt = 0;
  var socket = io(), selfId = null, room = null, knownUsers = {};

  try { if (localStorage.getItem('qj_adult') === '1') $('adult').checked = true; } catch (e) {}
  $('adult').addEventListener('change', function () {
    try { localStorage.setItem('qj_adult', $('adult').checked ? '1' : '0'); } catch (e) {}
  });

  function setError(t) { $('error').textContent = t || ''; }
  function loading(on) { $('loading').classList.toggle('hidden', !on); $('playBtn').disabled = !!on; }
  function show(kind) {
    $('empty').classList.toggle('hidden', kind !== 'empty');
    player.classList.toggle('hidden', kind !== 'video');
    embed.classList.toggle('hidden', kind !== 'embed');
    stage.classList.toggle('full', kind !== 'empty');
    $('topCover').classList.toggle('hidden', kind !== 'embed');
  }
  function sysMsg(text) {
    var d = document.createElement('div');
    d.className = 'msg sys'; d.textContent = text;
    $('chatBox').appendChild(d); $('chatBox').scrollTop = 1e9;
  }
  var toastTimer = null;
  function toast(title, text) {
    var el = $('toast');
    el.innerHTML = '';
    var b = document.createElement('b'); b.textContent = title;
    el.appendChild(b); el.appendChild(document.createTextNode(text));
    el.classList.add('show');
    if (navigator.vibrate) navigator.vibrate([120, 60, 120]);
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('show'); }, 4500);
  }
  $('toast').onclick = function () {
    $('toast').classList.remove('show');
    $('chatCard').scrollIntoView({ behavior: 'smooth', block: 'start' });
  };
  function addChat(m, silent) {
    var d = document.createElement('div');
    d.className = 'msg' + (m.from === selfId ? ' me' : '');
    var b = document.createElement('b'); b.textContent = m.nickname;
    d.appendChild(b); d.appendChild(document.createTextNode(m.text));
    $('chatBox').appendChild(d); $('chatBox').scrollTop = 1e9;
    if (!silent && m.from !== selfId) toast('💬 Farriin cusub — ' + m.nickname, m.text);
  }

  /* ---------- Room, invite link, joined status ---------- */
  var params = new URLSearchParams(location.search);
  var inviteCode = (params.get('room') || '').toUpperCase();
  var myHostCode = '';
  try { myHostCode = localStorage.getItem('qj_host_code_v2') || ''; } catch (e) {}
  var isGuest = !!inviteCode && inviteCode !== myHostCode;

  function inviteUrl(code) { return location.origin + '/telegram?room=' + code; }
  function renderPresence(r) {
    var others = r.users.filter(function (u) { return u.id !== selfId; });
    var badge = $('countBadge');
    if (others.length) {
      badge.className = 'joined';
      badge.textContent = '👥 ' + r.users.length;
    } else {
      badge.className = '';
      badge.textContent = '👤 0';
    }
    var now = {};
    r.users.forEach(function (u) { now[u.id] = u.nickname; });
    Object.keys(now).forEach(function (id) {
      if (id !== selfId && !knownUsers[id] && Object.keys(knownUsers).length) {
        sysMsg('❤️ Jacaylkaaga waa soo gashay qolka');
        toast('❤️ Jacaylkaaga waa soo gashay', 'Hadda wadajir ayaad qolka ku joogtaan.');
        if (navigator.vibrate) navigator.vibrate(200);
      }
    });
    Object.keys(knownUsers).forEach(function (id) {
      if (id !== selfId && !now[id]) {
        sysMsg('👋 Jacaylkaaga waa ka baxday qolka');
        toast('👋 Jacaylkaaga waa ka baxday', 'Qolka way ka baxday. Link-ga mar kale u dir haddii aad rabto inay soo noqoto.');
      }
    });
    knownUsers = now;
  }
  function entered(data) {
    room = data.room; selfId = data.selfId;
    $('joinGate').classList.add('hidden');
    $('inviteLink').value = inviteUrl(room.code);
    try { history.replaceState(null, '', '/telegram?room=' + room.code); } catch (e) {}
    $('chatBox').innerHTML = '';
    room.chat.forEach(function (m) { addChat(m, true); });
    knownUsers = {};
    renderPresence(room);
    if (room.media) showMedia(room.media, room.playback);
  }
  function createRoom() {
    socket.emit('create-room', { nickname: 'Mohammed', roomName: 'Qolka Jacaylka', adult: true }, function (r) {
      if (r && r.ok) {
        try { localStorage.setItem('qj_host_code_v2', r.room.code); } catch (e) {}
        entered(r);
      } else sysMsg('Qolka lama samayn karin. Bogga dib u fur.');
    });
  }
  function joinRoom(code) {
    socket.emit('join-room', { nickname: isGuest ? 'Jacaylkeyga' : 'Mohammed', roomCode: code, adultConfirmed: true }, function (r) {
      if (r && r.ok) entered(r);
      else if (isGuest) {
        $('joinGate').classList.remove('hidden');
        $('joinError').textContent = 'Qolkan waa dhammaaday ama code-ku waa khaldan yahay. Link cusub weydiiso qofkii ku casuumay.';
        sysMsg('Qolka lama helin.');
      } else createRoom();
    });
  }
  socket.on('connect', function () {
    /* Phone browsers drop the socket when backgrounded. On reconnect,
       rejoin the same room at once instead of silently leaving it. */
    if (room) { joinRoom(room.code); return; }
    if (isGuest) {
      var confirmed = false;
      try { confirmed = localStorage.getItem('qj_adult') === '1'; } catch (e) {}
      if (confirmed) { $('adult').checked = true; joinRoom(inviteCode); }
      else {
        $('joinGate').classList.remove('hidden');
        sysMsg('💌 Casuumad ayaad heshay — qolka gal si aad wadajir u daawataan.');
      }
    } else if (inviteCode && inviteCode === myHostCode) joinRoom(inviteCode);
    else createRoom();
  });
  $('joinBtn').onclick = function () {
    $('adult').checked = true;
    try { localStorage.setItem('qj_adult', '1'); } catch (e) {}
    joinRoom(inviteCode);
  };
  socket.on('room', function (r) { room = r; renderPresence(r); });
  socket.on('chat', function (m) { addChat(m, false); });

  $('copyBtn').onclick = function () {
    var link = $('inviteLink').value;
    function done() { $('copyBtn').textContent = '✅ Waa la koobiyeeyay'; setTimeout(function () { $('copyBtn').textContent = '📋 Koobiyee'; }, 2000); }
    if (navigator.clipboard) navigator.clipboard.writeText(link).then(done, function () { $('inviteLink').select(); });
    else { $('inviteLink').select(); document.execCommand('copy'); done(); }
  };
  $('shareBtn').onclick = function () {
    var link = $('inviteLink').value;
    if (navigator.share) navigator.share({ title: 'Qolka Jacaylka ❤️', text: 'Ka soo gal qolkeyga, wadajir aan u daawanno ❤️', url: link }).catch(function () {});
    else $('copyBtn').click();
  };

  /* ---------- Chat ---------- */
  function sendChat(text) {
    var v = (text || '').trim();
    if (!v) return;
    if (!room) { sysMsg('Marka hore qolka gal, kadib farriin dir.'); return; }
    socket.emit('chat', v);
  }
  $('chatBtn').onclick = function () { sendChat($('chatInput').value); $('chatInput').value = ''; };
  $('chatInput').addEventListener('keydown', function (e) { if (e.key === 'Enter') $('chatBtn').click(); });
  document.querySelectorAll('[data-say]').forEach(function (b) {
    b.onclick = function () { sendChat(b.getAttribute('data-say')); };
  });
  var questions = [
    'Haddii aan hadda wada joogno, maxaad samayn lahayd? ❤️',
    'Hal eray oo jacaylkeena qeexa? 💌',
    'Meesha aad rabto inaan wada tagno waa xaggee? 🌍',
    'Maxaa ugu horreeya ee aad igu jeclaatay? ❤️',
    'Haddii aad hal maalin ila joogto, maxaan wada samayn lahayn? 🥺',
    'Heesta aad markaad i xusuusato dhageysato waa tee? 🎵',
    'Maxaad rabtaa inaan mustaqbalka wada dhisno? 💌'
  ];
  $('loveQ').onclick = function () {
    sendChat('💌 Su\\'aal jacayl: ' + questions[Math.floor(Math.random() * questions.length)]);
  };

  /* ---------- Film ---------- */
  function showMedia(media, playback) {
    if (!media) { stopLocal(); return; }
    if (media.type === 'stream' && media.src.indexOf('/api/proxy') !== 0) lastUrl = media.src;
    if (media.type === 'embed') { show('embed'); embed.src = media.src; return; }
    playStream(media.src, media.src, playback);
  }
  function playStream(src, direct, playback) {
    show('video');
    var isHls = /\\.m3u8/i.test(direct || '') || /mpegurl/i.test(direct || '');
    if (hls) { hls.destroy(); hls = null; }
    if (isHls && window.Hls && Hls.isSupported() && !player.canPlayType('application/vnd.apple.mpegurl')) {
      hls = new Hls(); hls.loadSource(src); hls.attachMedia(player);
      hls.on(Hls.Events.MANIFEST_PARSED, function () { player.play().catch(function () {}); });
      hls.on(Hls.Events.ERROR, function (_e, d) {
        if (d && d.fatal) setError('Stream-ku wuu istaagay. Mar kale Daar taabo, ama link kale isku day.');
      });
    } else {
      player.src = src;
      var startAt = playback ? playback.time + (playback.playing ? (Date.now() - playback.at) / 1000 : 0) : 0;
      if (startAt > 2) player.addEventListener('loadedmetadata', function () { player.currentTime = startAt; }, { once: true });
      player.play().catch(function () {});
    }
  }
  function stopLocal() {
    if (hls) { hls.destroy(); hls = null; }
    player.pause(); player.removeAttribute('src'); player.load();
    embed.removeAttribute('src');
    show('empty');
  }
  socket.on('media', function (m) {
    var key = m ? m.type + '|' + m.src : '';
    if (key && key === lastMediaKey && Date.now() - lastMediaAt < 4000) return;
    lastMediaKey = key; lastMediaAt = Date.now();
    setError(''); showMedia(m, { playing: true, time: 0, at: Date.now() });
    if (m) toast('🎬 Film cusub', 'Jacaylkaaga film cusub ayay daaray — wadajir ayaad u daawanaysaan.');
    else toast('× Film-ka waa la xiray', 'Jacaylkaaga film-kii way xirtay.');
  });
  socket.on('playback', function (p) {
    if (player.classList.contains('hidden')) return;
    applyingRemote = true;
    var target = p.time + (p.playing ? (Date.now() - p.at) / 1000 : 0);
    if (Math.abs(player.currentTime - target) > 1.5) player.currentTime = target;
    if (p.playing) player.play().catch(function () {}); else player.pause();
    setTimeout(function () { applyingRemote = false; }, 300);
  });
  ['play', 'pause', 'seeked'].forEach(function (ev) {
    player.addEventListener(ev, function () {
      if (applyingRemote || player.classList.contains('hidden') || !room) return;
      socket.emit('playback', { playing: !player.paused, time: player.currentTime });
    });
  });

  function play() {
    var url = $('url').value.trim();
    if (!url) { setError('Marka hore link geli.'); return; }
    if (/^[A-Za-z0-9]{6}$/.test(url)) {
      /* She pasted the room code here — join that room instead. */
      $('url').value = ''; setError('');
      inviteCode = url.toUpperCase(); isGuest = inviteCode !== myHostCode;
      $('adult').checked = true;
      try { localStorage.setItem('qj_adult', '1'); } catch (e) {}
      joinRoom(inviteCode);
      return;
    }
    if (!$('adult').checked) { setError('Marka hore xaqiiji inaad 18+ tahay (sanduuqa calaamadee).'); return; }
    if (!/^https?:\\/\\//i.test(url)) url = 'https://' + url;
    lastUrl = url; triedFrame = false; setError(''); loading(true);
    fetch('/api/resolve', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url: url })
    }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        loading(false);
        if (!res.ok || !res.j || !res.j.src) {
          setError((res.j && res.j.error) || 'Link-ga lama furi karin.');
          return;
        }
        /* Clear the pasted link so the source website is never shown. */
        $('url').value = '';
        if (res.j.fallback) setError('Website-ku server-ka qolka wuu xannibay, markaa telefoonkaaga ayaan si toos ah uga furayaa gudaha qolka. Haddii shaashaddu madoobaato, website-kani gudaha laguma furi karo — link kale isku day.');
        /* Show it here at once — Daar must work even if the room socket
           is reconnecting — then share it with the room. */
        lastMediaKey = res.j.type + '|' + res.j.src; lastMediaAt = Date.now();
        showMedia({ type: res.j.type, src: res.j.src }, { playing: true, time: 0, at: Date.now() });
        if (room) socket.emit('set-media', { type: res.j.type, src: res.j.src });
      })
      .catch(function () {
        loading(false);
        setError('Server-ku ma jawaabin. Internet-kaaga hubi, kadib mar kale isku day.');
      });
  }
  /* Never leave a silent black screen: if the stream is refused, say so
     and try the site's own player inside this page once. */
  player.addEventListener('error', function () {
    if (!lastUrl || player.classList.contains('hidden')) return;
    if (!triedFrame && lastUrl.indexOf('aznude.com') === -1) {
      triedFrame = true;
      setError('Stream-kii tooska ahaa waa la xannibay. Hadda player-kii film-ka ayaan gudaha halkan ka furayaa…');
      show('embed');
      var epId = lastUrl.match(/eporner[.]com[/](?:video-|embed[/])([A-Za-z0-9]+)/);
      embed.src = epId ? 'https://www.eporner.com/embed/' + epId[1] + '/' : lastUrl;
    } else {
      stopLocal();
      $('empty').innerHTML = '<div class="big">♥</div>Film-kan halkan kama socon karo — website-ku wuu xannibay.<br>Link kale hoos ku dheji oo <b>▶ Daar</b> taabo.';
      setError('Film-kan halkan kama socon karo — website-ku wuu xannibay. Link kale isku day.');
    }
  }, true);

  function sendControl(action) {
    if (!player.classList.contains('hidden')) {
      if (action === 'pause') player.pause();
      else if (action === 'play') player.play().catch(function () {});
      else if (action === 'back10') player.currentTime = Math.max(0, player.currentTime - 10);
      else if (action === 'fwd10') player.currentTime = player.currentTime + 10;
    }
    if (room) socket.emit('control', { action: action, time: player.currentTime || 0 });
  }
  $('pauseBtn').onclick = function () {
    var playing = !player.classList.contains('hidden') && !player.paused;
    sendControl(playing ? 'pause' : 'play');
    toast(playing ? '⏸ Pause' : '▶ Play', player.classList.contains('hidden') ? 'Jacaylkaaga waa loo sheegay.' : 'Labadiinaba waa idiin istaagay/soconayaa.');
  };
  $('backBtn').onclick = function () { sendControl('back10'); };
  $('fwdBtn').onclick = function () { sendControl('fwd10'); };
  socket.on('control', function (c) {
    var names = { play: '▶ Jacaylkaaga film-ka way daaray', pause: '⏸ Jacaylkaaga film-ka way pause-gareysay',
                  back10: '⏪ Jacaylkaaga 10s dib ayay u celisay', fwd10: '⏩ Jacaylkaaga 10s hore ayay u socodsiisay' };
    toast(names[c.action] || '🎬 Film-ka', 'Wadajir ayaad u daawanaysaan, isku meel.');
    if (!player.classList.contains('hidden')) {
      applyingRemote = true;
      if (c.action === 'pause') player.pause();
      else if (c.action === 'play') player.play().catch(function () {});
      else if (c.action === 'back10') player.currentTime = Math.max(0, player.currentTime - 10);
      else if (c.action === 'fwd10') player.currentTime = player.currentTime + 10;
      setTimeout(function () { applyingRemote = false; }, 300);
    }
  });
  $('playBtn').onclick = play;
  $('url').addEventListener('keydown', function (e) { if (e.key === 'Enter') play(); });
  $('stopBtn').onclick = function () {
    setError('');
    if (room) socket.emit('set-media', null); else stopLocal();
  };
  $('fsBtn').onclick = function () {
    if (tg && tg.requestFullscreen) { try { tg.requestFullscreen(); return; } catch (e) {} }
    var el = !player.classList.contains('hidden') ? player : stage;
    if (el.requestFullscreen) el.requestFullscreen().catch(function () {});
    else if (player.webkitEnterFullscreen) player.webkitEnterFullscreen();
  };

  var startUrl = params.get('url') || (tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || '';
  if (startUrl) {
    try { startUrl = decodeURIComponent(startUrl); } catch (e) {}
    if (/^https?:\\/\\//i.test(startUrl)) $('url').value = startUrl;
  }
})();
<\/script>
</body>
</html>`;
