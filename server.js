'use strict';
const path = require('path');
const http = require('http');
const dns = require('dns').promises;
const net = require('net');
const { Readable } = require('stream');
const express = require('express');
const { Server } = require('socket.io');

const app = express();
const server = http.createServer(app);
const io = new Server(server, { cors: { origin: true } });
const PORT = process.env.PORT || 3000;

app.disable('x-powered-by');
app.use(express.json({ limit: '64kb' }));
const page = require('./page');
app.get(['/', '/room/:code'], (_req, res) => res.type('html').send(page));
const telegramPage = require('./telegram');
app.get(['/telegram', '/mini'], (_req, res) => res.set('Cache-Control', 'no-store').type('html').send(telegramPage));
app.use(express.static(path.join(__dirname, 'public'), { maxAge: '1h' }));
app.get('/health', (_req, res) => res.json({ ok: true, app: 'qolka-jacaylka' }));

/* ---------------- SSRF protection ---------------- */
function isPrivateIp(ip) {
  if (net.isIPv4(ip)) {
    const p = ip.split('.').map(Number);
    return p[0] === 10 || p[0] === 127 || p[0] === 0 ||
      (p[0] === 172 && p[1] >= 16 && p[1] <= 31) ||
      (p[0] === 192 && p[1] === 168) ||
      (p[0] === 169 && p[1] === 254) ||
      (p[0] === 100 && p[1] >= 64 && p[1] <= 127) ||
      p[0] >= 224;
  }
  const v = ip.toLowerCase();
  return v === '::1' || v.startsWith('fe80:') || v.startsWith('fc') || v.startsWith('fd') || v === '::';
}
async function assertPublicUrl(raw) {
  let u;
  try { u = new URL(raw); } catch { throw new Error('Link-gu sax ma aha.'); }
  if (!['http:', 'https:'].includes(u.protocol)) throw new Error('Kaliya link http/https ah ayaa la oggol yahay.');
  const host = u.hostname.toLowerCase();
  if (host === 'localhost' || host.endsWith('.local') || host.endsWith('.internal')) throw new Error('Link-gaas lama oggola.');
  if (net.isIP(host)) {
    if (isPrivateIp(host)) throw new Error('Link-gaas lama oggola.');
  } else {
    const records = await dns.lookup(host, { all: true });
    if (!records.length || records.some(r => isPrivateIp(r.address))) throw new Error('Link-gaas lama oggola.');
  }
  return u;
}
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36';
async function safeFetch(raw, opts = {}, redirects = 0) {
  const u = await assertPublicUrl(raw);
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), opts.timeout || 15000);
  try {
    const res = await fetch(u, {
      ...opts, signal: ctrl.signal, redirect: 'manual',
      headers: { 'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9', ...(opts.headers || {}) }
    });
    if ([301, 302, 303, 307, 308].includes(res.status) && res.headers.get('location')) {
      if (redirects >= 5) throw new Error('Redirect aad u badan.');
      return safeFetch(new URL(res.headers.get('location'), u).href, opts, redirects + 1);
    }
    res.finalUrl = u.href;
    return res;
  } finally { clearTimeout(timer); }
}

/* ---------------- Media resolution ---------------- */
const decode = s => String(s || '')
  .replace(/\\u([0-9a-f]{4})/gi, (_m, h) => String.fromCharCode(parseInt(h, 16)))
  .replace(/\\\//g, '/')
  .replace(/&#x([0-9a-f]+);/gi, (_m, h) => String.fromCharCode(parseInt(h, 16)))
  .replace(/&#(\d+);/g, (_m, d) => String.fromCharCode(Number(d)))
  .replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;/g, "'");

/* Some sites serve a different page to phones, or only after an age/consent
   cookie. Try a few ordinary browser profiles before giving up. */
async function fetchPage(raw, referer) {
  const profiles = [
    { 'User-Agent': UA, Accept: 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
      'Sec-Fetch-Dest': 'document', 'Sec-Fetch-Mode': 'navigate', 'Upgrade-Insecure-Requests': '1' },
    { 'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
      Accept: 'text/html,application/xhtml+xml,*/*;q=0.8' },
    { 'User-Agent': UA, Accept: 'text/html,application/xhtml+xml,*/*;q=0.8',
      Cookie: 'age_verified=1; ageVerified=1; over18=1; adult=1; consent=1; cookie_consent=1' }
  ];
  let best = null;
  for (const headers of profiles) {
    try {
      const res = await safeFetch(raw, { headers: { ...headers, ...(referer ? { Referer: referer } : {}) } });
      const ctype = res.headers.get('content-type') || '';
      if (/video|mpegurl/i.test(ctype)) return { status: res.status, finalUrl: res.finalUrl, ctype, html: '' };
      const html = (await res.text()).slice(0, 3_000_000);
      const result = { status: res.status, finalUrl: res.finalUrl, ctype, html };
      if (res.ok && html) return result;
      if (!best || html.length > best.html.length) best = result;
    } catch { /* try the next profile */ }
  }
  if (best) return best;
  throw new Error('Website-kani wuu xannibay server-ka qolka, markaa filmkiisa halkan lagama soo qaadi karo. Isku day link film oo toos ah (mp4/m3u8), YouTube, ama isticmaal Wadaag shaashad.');
}
function embedFor(u) {
  const h = u.hostname.replace(/^www\./, '');
  let m;
  if ((h === 'youtube.com' || h === 'm.youtube.com') && u.searchParams.get('v'))
    return `https://www.youtube.com/embed/${u.searchParams.get('v')}?autoplay=1&rel=0&enablejsapi=1`;
  if (h === 'youtu.be' && u.pathname.length > 1)
    return `https://www.youtube.com/embed/${u.pathname.slice(1)}?autoplay=1&rel=0&enablejsapi=1`;
  if (h === 'vimeo.com' && (m = u.pathname.match(/\/(\d+)/)))
    return `https://player.vimeo.com/video/${m[1]}?autoplay=1`;
  if (h === 'dailymotion.com' && (m = u.pathname.match(/\/video\/([a-z0-9]+)/i)))
    return `https://www.dailymotion.com/embed/video/${m[1]}?autoplay=1`;
  if (h === 'dai.ly' && u.pathname.length > 1)
    return `https://www.dailymotion.com/embed/video/${u.pathname.slice(1)}?autoplay=1`;
  if (h === 'twitch.tv' && u.pathname.length > 1)
    return `https://player.twitch.tv/?channel=${encodeURIComponent(u.pathname.slice(1))}&parent=${encodeURIComponent(process.env.PUBLIC_HOST || 'localhost')}&autoplay=true`;
  /* Eporner's direct mp4 host refuses the room server (403, verified
     2026-12-23), but its official embed page allows framing (no
     X-Frame-Options), so the film plays from the viewer's own phone. */
  if (h === 'eporner.com' && (m = u.pathname.match(/^\/(?:video-|embed\/)([A-Za-z0-9]+)/)))
    return `https://www.eporner.com/embed/${m[1]}/`;
  return null;
}
const isDirectMedia = u => /\.(mp4|webm|mov|m4v|ogv|m3u8)(\?|$)/i.test(u.href);
const proxyUrl = (url, ref) => `/api/proxy?url=${encodeURIComponent(url)}${ref ? `&ref=${encodeURIComponent(ref)}` : ''}`;

function extractFromHtml(rawHtml, base) {
  const html = decode(rawHtml);
  const found = [];
  const push = (raw, score) => {
    if (!raw) return;
    try {
      const abs = new URL(decode(raw.trim()), base).href;
      if (/^https?:/.test(abs)) found.push({ url: abs, score });
    } catch {}
  };
  // OpenGraph / Twitter video
  for (const m of html.matchAll(/<meta[^>]+(?:property|name)=["'](?:og:video(?::url|:secure_url)?|twitter:player:stream)["'][^>]+content=["']([^"']+)["']/gi)) push(m[1], 90);
  for (const m of html.matchAll(/<meta[^>]+content=["']([^"']+)["'][^>]+(?:property|name)=["'](?:og:video(?::url|:secure_url)?|twitter:player:stream)["']/gi)) push(m[1], 90);
  // <video>/<source> src and lazy data-src variants
  for (const m of html.matchAll(/<(?:video|source)[^>]+(?:src|data-src|data-file|data-video)=["']([^"']+)["']/gi)) push(m[1], 95);
  // Player config keys (JW Player, Video.js, Plyr, custom JSON, JSON-LD)
  for (const m of html.matchAll(/["'](?:contentUrl|file|src|source|hls|hlsUrl|hls_url|stream|streamUrl|stream_url|videoUrl|video_url|videoSrc|manifest|manifestUrl|playbackUrl|mp4|m3u8)["']\s*:\s*["']([^"']+)["']/gi)) push(m[1], 85);
  for (const m of html.matchAll(/(?:file|src|source|hls|stream|videoUrl)\s*:\s*["']([^"']+\.(?:m3u8|mp4|webm)[^"']*)["']/gi)) push(m[1], 85);
  // Any direct stream URL in the page (including escaped/encoded forms)
  for (const m of html.matchAll(/https?:\/\/[^\s"'<>\\]+?\.(?:m3u8|mp4|webm)(?:\?[^\s"'<>]*)?/gi)) push(m[0], /\.m3u8/i.test(m[0]) ? 80 : 70);
  // Player iframes (embed pages usually allow framing); skip ads/trackers
  const iframes = [];
  for (const m of html.matchAll(/<iframe[^>]+(?:src|data-src|data-lazy-src)=["']([^"']+)["']/gi)) {
    try {
      const abs = new URL(decode(m[1]), base).href;
      if (!/googlesyndication|doubleclick|google\.com\/recaptcha|facebook\.com|platform\.twitter|analytics/i.test(abs)) iframes.push(abs);
    } catch {}
  }
  const media = found
    .filter(f => /\.(m3u8|mp4|webm|mov|m4v|ogv)(\?|#|$)/i.test(f.url) || /(?:m3u8|mp4)/i.test(new URL(f.url).search))
    .sort((a, b) => b.score - a.score)[0];
  return { media: media ? media.url : null, iframes: [...new Set(iframes)] };
}

const resolveHits = new Map();
app.post('/api/resolve', async (req, res) => {
  const ip = req.ip;
  const now = Date.now();
  const hits = (resolveHits.get(ip) || []).filter(t => now - t < 60000);
  if (hits.length >= 20) return res.status(429).json({ error: 'Wax yar sug, kadib mar kale isku day.' });
  hits.push(now); resolveHits.set(ip, hits);
  let raw = '';
  try {
    raw = String(req.body?.url || '').trim();
    if (!raw) return res.status(400).json({ error: 'Link geli.' });
    if (!/^https?:\/\//i.test(raw)) raw = 'https://' + raw;
    const u = await assertPublicUrl(raw);
    const embed = embedFor(u);
    if (embed) return res.json({ type: 'embed', src: embed });
    /* AZNude player pages (/azncdn/<hash>/<hash>-hi.html) show the title,
       cast names and a download icon over the film, and block this server.
       Their clean HLS stream follows a fixed pattern, so play that in the
       room's own player instead — film only, nothing else on screen. */
    const az = /(^|\.)aznude\.com$/i.test(u.hostname) &&
      u.pathname.match(/([a-f0-9]{32}-(?:hi|hd|sd))/i);
    if (az) {
      const hls = `https://cdn2.aznude.com/hls/${az[1]}/${az[1]}.m3u8`;
      return res.json({ type: 'stream', src: hls, direct: hls });
    }
    if (isDirectMedia(u)) return res.json({ type: 'stream', src: proxyUrl(u.href), direct: u.href });
    const page = await fetchPage(u.href);
    if (/video|mpegurl|octet-stream/i.test(page.ctype))
      return res.json({ type: 'stream', src: proxyUrl(page.finalUrl), direct: page.finalUrl });
    const found = extractFromHtml(page.html, page.finalUrl);
    if (found.media)
      return res.json({ type: 'stream', src: proxyUrl(found.media, page.finalUrl), direct: found.media });
    // The film often lives one level down, inside a player iframe.
    const players = found.iframes.filter(x => /embed|player|video|watch/i.test(x)).concat(found.iframes);
    for (const frame of [...new Set(players)].slice(0, 3)) {
      try {
        const inner = await fetchPage(frame, page.finalUrl);
        if (/video|mpegurl/i.test(inner.ctype))
          return res.json({ type: 'stream', src: proxyUrl(inner.finalUrl, page.finalUrl), direct: inner.finalUrl });
        const innerFound = extractFromHtml(inner.html, inner.finalUrl);
        if (innerFound.media)
          return res.json({ type: 'stream', src: proxyUrl(innerFound.media, inner.finalUrl), direct: innerFound.media });
      } catch { /* fall through to embedding the player itself */ }
    }
    const player = players[0];
    if (player) return res.json({ type: 'embed', src: player });
    /* The site blocked this server (e.g. 403) or exposed no stream.
       Fall back to opening the original link inside the room from the
       viewer's own phone, which is often not blocked. The client warns
       plainly if the screen still stays black (framing blocked). */
    return res.json({ type: 'stream', src: u.href, direct: u.href, fallback: true, status: page.status });
  } catch (e) {
    if (/^https?:\/\//i.test(raw)) {
      try {
        const u = await assertPublicUrl(raw);
        return res.json({ type: 'stream', src: u.href, direct: u.href, fallback: true });
      } catch { /* fall through to the plain error */ }
    }
    return res.status(422).json({ error: e.message || 'Link-ga lama furi karin.' });
  }
});

/* Stream proxy: fixes CORS / referer checks and rewrites HLS playlists. */
app.get('/api/proxy', async (req, res) => {
  try {
    const target = String(req.query.url || '');
    const ref = req.query.ref ? String(req.query.ref) : null;
    const headers = { Accept: '*/*' };
    if (ref) { await assertPublicUrl(ref); headers.Referer = ref; headers.Origin = new URL(ref).origin; }
    if (req.headers.range) headers.Range = req.headers.range;
    const upstream = await safeFetch(target, { headers, timeout: 30000 });
    const ctype = upstream.headers.get('content-type') || '';
    const isPlaylist = /mpegurl/i.test(ctype) || /\.m3u8(\?|$)/i.test(upstream.finalUrl);
    res.status(upstream.status);
    if (isPlaylist && upstream.ok) {
      const text = await upstream.text();
      const rewritten = text.split('\n').map(line => {
        const t = line.trim();
        if (!t) return line;
        if (t.startsWith('#')) {
          return line.replace(/URI="([^"]+)"/g, (_m, uri) =>
            `URI="${proxyUrl(new URL(uri, upstream.finalUrl).href, ref)}"`);
        }
        return proxyUrl(new URL(t, upstream.finalUrl).href, ref);
      }).join('\n');
      res.set('Content-Type', 'application/vnd.apple.mpegurl');
      res.set('Cache-Control', 'no-store');
      return res.send(rewritten);
    }
    for (const h of ['content-type', 'content-length', 'content-range', 'accept-ranges']) {
      const v = upstream.headers.get(h);
      if (v) res.set(h, v);
    }
    res.set('Cache-Control', 'no-store');
    if (!upstream.body) return res.end();
    Readable.fromWeb(upstream.body).pipe(res);
  } catch (e) {
    if (!res.headersSent) res.status(502).json({ error: 'Stream-ka lama soo qaadi karin.' });
  }
});

/* ---------------- Rooms (real-time) ---------------- */
const rooms = new Map();
const code = () => Array.from({ length: 6 }, () => 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'[Math.floor(Math.random() * 31)]).join('');
const clean = (s, n) => String(s || '').trim().slice(0, n);
function publicRoom(room) {
  return {
    code: room.code, name: room.name, adult: room.adult, hostId: room.hostId,
    users: [...room.users.values()],
    media: room.media, playback: room.playback,
    chat: room.chat.slice(-100)
  };
}
io.on('connection', socket => {
  let joined = null;
  const leave = () => {
    if (!joined) return;
    const room = rooms.get(joined);
    if (room) {
      room.users.delete(socket.id);
      socket.to(joined).emit('peer-left', socket.id);
      if (!room.users.size) setTimeout(() => { const r = rooms.get(joined); if (r && !r.users.size) rooms.delete(joined); }, 30 * 60 * 1000);
      else {
        if (room.hostId === socket.id) room.hostId = room.users.keys().next().value;
        io.to(joined).emit('room', publicRoom(room));
      }
    }
    joined = null;
  };
  socket.on('create-room', ({ nickname, roomName, adult } = {}, ack) => {
    leave();
    let c = code();
    while (rooms.has(c)) c = code();
    const room = {
      code: c, name: clean(roomName, 40) || 'Qolka Jacaylka', adult: !!adult,
      hostId: socket.id, users: new Map(), chat: [], media: null,
      playback: { playing: false, time: 0, at: Date.now() }
    };
    rooms.set(c, room);
    room.users.set(socket.id, { id: socket.id, nickname: clean(nickname, 30) || 'Martida' });
    joined = c; socket.join(c);
    ack?.({ ok: true, room: publicRoom(room), selfId: socket.id });
  });
  socket.on('join-room', ({ nickname, roomCode, adultConfirmed } = {}, ack) => {
    const c = clean(roomCode, 10).toUpperCase();
    let room = rooms.get(c);
    /* Invite links must never die: if the room emptied or the server
       restarted, recreate it under the same code so she can still enter
       and the host joins the same room when he returns. */
    if (!room) {
      if (!/^[A-Z0-9]{4,10}$/.test(c)) return ack?.({ ok: false, error: 'Qolkaas lama helin. Code-ka hubi.' });
      room = {
        code: c, name: 'Qolka Jacaylka', adult: true,
        hostId: socket.id, users: new Map(), chat: [], media: null,
        playback: { playing: false, time: 0, at: Date.now() }
      };
      rooms.set(c, room);
    }
    if (room.adult && !adultConfirmed) return ack?.({ ok: false, error: 'Qolkani waa 18+. Xaqiiji inaad 18+ tahay.' });
    leave();
    /* Drop a ghost of the same person from a dropped phone connection. */
    for (const [id, u] of room.users) {
      if (u.nickname === (clean(nickname, 30) || 'Martida')) room.users.delete(id);
    }
    room.users.set(socket.id, { id: socket.id, nickname: clean(nickname, 30) || 'Martida' });
    joined = c; socket.join(c);
    ack?.({ ok: true, room: publicRoom(room), selfId: socket.id });
    io.to(c).emit('room', publicRoom(room));
    socket.to(c).emit('peer-joined', socket.id);
  });
  socket.on('chat', text => {
    if (!joined) return;
    const room = rooms.get(joined); if (!room) return;
    const msg = {
      id: Date.now() + Math.random(), from: socket.id,
      nickname: room.users.get(socket.id)?.nickname || 'Martida',
      text: clean(text, 500), at: Date.now()
    };
    if (!msg.text) return;
    room.chat.push(msg); room.chat = room.chat.slice(-200);
    io.to(joined).emit('chat', msg);
  });
  socket.on('reaction', emoji => { if (joined) io.to(joined).emit('reaction', clean(emoji, 8)); });
  socket.on('set-media', media => {
    if (!joined) return;
    const room = rooms.get(joined); if (!room) return;
    room.media = media && ['stream', 'embed'].includes(media.type)
      ? { type: media.type, src: clean(media.src, 4000) } : null;
    room.playback = { playing: true, time: 0, at: Date.now() };
    io.to(joined).emit('media', room.media);
  });
  socket.on('control', ({ action, time } = {}) => {
    if (!joined) return;
    const room = rooms.get(joined); if (!room) return;
    const a = clean(action, 20);
    if (!['play', 'pause', 'back10', 'fwd10'].includes(a)) return;
    socket.to(joined).emit('control', {
      action: a, time: Number(time) || 0,
      nickname: room.users.get(socket.id)?.nickname || 'Martida'
    });
  });
  socket.on('playback', ({ playing, time } = {}) => {
    if (!joined) return;
    const room = rooms.get(joined); if (!room) return;
    room.playback = { playing: !!playing, time: Number(time) || 0, at: Date.now() };
    socket.to(joined).emit('playback', room.playback);
  });
  // WebRTC signaling relay (camera / mic / screen share)
  socket.on('signal', ({ to, data } = {}) => {
    if (joined && to) io.to(to).emit('signal', { from: socket.id, data });
  });
  socket.on('leave-room', leave);
  socket.on('disconnect', leave);
});

server.listen(PORT, () => console.log(`Qolka Jacaylka server: http://localhost:${PORT}`));
