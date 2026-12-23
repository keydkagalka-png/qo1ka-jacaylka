'use strict';
/* Qolka Jacaylka — Telegram Mini App page.
   Served at /telegram and /mini. Reuses /api/resolve + /api/proxy from
   server.js, so a pasted website/movie link is resolved to a stream or
   embed and plays inside Telegram. Sites that block the server (403) or
   block framing cannot be forced open; the page says so plainly. */
module.exports = `<!DOCTYPE html>
<html lang="so">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Qolka Jacaylka — Telegram</title>
<script src="https://telegram.org/js/telegram-web-app.js"><\/script>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.5.13/dist/hls.min.js"><\/script>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, system-ui, sans-serif; background: #12081c; color: #fff;
         min-height: 100dvh; display: flex; flex-direction: column; }
  header { padding: 14px 16px 8px; display: flex; align-items: center; gap: 8px; }
  header .heart { color: #ff4d7e; font-size: 24px; }
  header h1 { font-size: 19px; }
  header .badge { margin-left: auto; background: #ff4d7e; color: #fff; font-size: 11px;
                  font-weight: 700; padding: 3px 8px; border-radius: 20px; }
  #stage { position: relative; width: 100%; aspect-ratio: 16/9; background: #000;
           display: flex; align-items: center; justify-content: center; }
  #stage.full { flex: 1; aspect-ratio: auto; }
  video, iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; background: #000; }
  .hidden { display: none !important; }
  #empty { text-align: center; padding: 20px; color: #cbb8dd; font-size: 15px; line-height: 1.5; }
  #empty .big { font-size: 44px; color: #ff4d7e; }
  #loading { position: absolute; inset: 0; display: flex; flex-direction: column; gap: 10px;
             align-items: center; justify-content: center; background: rgba(0,0,0,.75); font-size: 15px; }
  .spin { width: 38px; height: 38px; border-radius: 50%; border: 4px solid #4a2b63;
          border-top-color: #ff4d7e; animation: s 0.8s linear infinite; }
  @keyframes s { to { transform: rotate(360deg); } }
  main { padding: 14px 16px calc(16px + env(safe-area-inset-bottom)); display: flex;
         flex-direction: column; gap: 10px; }
  .row { display: flex; gap: 8px; }
  input[type=url] { flex: 1; min-width: 0; padding: 13px 12px; border-radius: 12px; border: 1px solid #4a2b63;
                    background: #1e1030; color: #fff; font-size: 15px; }
  button { padding: 13px 16px; border-radius: 12px; border: 0; font-size: 15px; font-weight: 700;
           background: #2a1844; color: #fff; cursor: pointer; }
  button.primary { background: #ff4d7e; }
  button:disabled { opacity: .55; }
  label.check { display: flex; gap: 9px; align-items: center; font-size: 14px; color: #e6d9f2; }
  label.check input { width: 20px; height: 20px; accent-color: #ff4d7e; }
  #error { color: #ff9db4; font-size: 14px; line-height: 1.5; white-space: pre-wrap; }
  .hint { color: #a98fc4; font-size: 13px; line-height: 1.55; }
  #history { display: flex; flex-direction: column; gap: 6px; }
  #history button { text-align: left; font-weight: 400; font-size: 13px; padding: 10px 12px;
                    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>
</head>
<body>
<header><span class="heart">♥</span><h1>Qolka Jacaylka</h1><span class="badge">18+</span></header>
<section id="stage">
  <div id="empty"><div class="big">♥</div>Link film ama website hoos ku dheji,<br>kadib <b>▶ Daar</b> taabo.<br>Film-ku halkan, Telegram gudihiisa, ayuu ka socdaa.</div>
  <video id="player" class="hidden" controls playsinline autoplay></video>
  <iframe id="embed" class="hidden" allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="no-referrer"></iframe>
  <div id="loading" class="hidden"><div class="spin"></div><div>Link-ga waa la furayaa…</div></div>
</section>
<main>
  <div class="row">
    <input id="url" type="url" inputmode="url" placeholder="Ku dheji link film / website…">
    <button id="playBtn" class="primary">▶ Daar</button>
  </div>
  <label class="check"><input type="checkbox" id="adult"> Waxaan xaqiijinayaa inaan 18+ ahay</label>
  <div class="row">
    <button id="fsBtn" style="flex:1">⛶ Shaashad buuxda</button>
    <button id="frameBtn" style="flex:1">Website ahaan fur</button>
    <button id="stopBtn">× Xir</button>
  </div>
  <p id="error"></p>
  <p class="hint">Waxa shaqeeya: link film oo toos ah (mp4/m3u8), YouTube, Vimeo, iyo website-yada film-ka stream-kooda soo bandhiga.
  Website qaar (kuwa 18+ qaarkoodna ku jiraan) way xannibaan server-ka ama way diidaan in gudaha app kale laga furo — kuwaas Telegram gudihiisa laguma qasbi karo, shaashaddu way madoobaanaysaa. Markaas link film oo toos ah isticmaal.</p>
  <div id="history"></div>
</main>
<script>
(function () {
  var tg = window.Telegram && window.Telegram.WebApp;
  if (tg) { try { tg.ready(); tg.expand(); } catch (e) {} }
  var $ = function (id) { return document.getElementById(id); };
  var player = $('player'), embed = $('embed'), stage = $('stage');
  var hls = null, lastUrl = '';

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
  }
  function stopAll() {
    if (hls) { hls.destroy(); hls = null; }
    player.pause(); player.removeAttribute('src'); player.load();
    embed.removeAttribute('src');
    show('empty'); setError('');
  }
  function saveHistory(url) {
    try {
      var list = JSON.parse(localStorage.getItem('qj_hist') || '[]').filter(function (x) { return x !== url; });
      list.unshift(url); list = list.slice(0, 6);
      localStorage.setItem('qj_hist', JSON.stringify(list));
      renderHistory(list);
    } catch (e) {}
  }
  function renderHistory(list) {
    var box = $('history'); box.innerHTML = '';
    (list || []).forEach(function (url, i) {
      var b = document.createElement('button');
      b.textContent = '↺ Film hore ' + (i + 1);
      b.onclick = function () { $('url').value = url; play(); };
      box.appendChild(b);
    });
  }
  try { renderHistory(JSON.parse(localStorage.getItem('qj_hist') || '[]')); } catch (e) {}

  function playStream(src, direct) {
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
      player.play().catch(function () {});
    }
  }

  function play() {
    var url = $('url').value.trim();
    if (!url) { setError('Marka hore link geli.'); return; }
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
        saveHistory(url);
        if (res.j.type === 'embed') { show('embed'); embed.src = res.j.src; }
        else playStream(res.j.src, res.j.direct);
      })
      .catch(function () {
        loading(false);
        setError('Server-ku ma jawaabin. Internet-kaaga hubi, kadib mar kale isku day.');
      });
  }

  /* Never leave a silent black screen: if the stream is refused, say so
     and try the site's own player inside this page once. */
  var triedFrame = false;
  player.addEventListener('error', function () {
    if (!lastUrl || player.classList.contains('hidden')) return;
    if (!triedFrame) {
      triedFrame = true;
      setError('Stream-kii tooska ahaa waa la xannibay. Hadda player-kii website-ka ayaan gudaha halkan ka furayaa…');
      show('embed'); embed.src = lastUrl;
    } else {
      setError('Film-kan halkan kama socon karo — website-ku wuu xannibay. Link film oo toos ah (mp4/m3u8) ama YouTube isku day.');
    }
  }, true);

  $('playBtn').onclick = play;
  $('url').addEventListener('keydown', function (e) { if (e.key === 'Enter') play(); });
  $('stopBtn').onclick = stopAll;
  $('frameBtn').onclick = function () {
    var url = $('url').value.trim() || lastUrl;
    if (!url) { setError('Marka hore link geli.'); return; }
    if (!$('adult').checked) { setError('Marka hore xaqiiji inaad 18+ tahay (sanduuqa calaamadee).'); return; }
    if (!/^https?:\\/\\//i.test(url)) url = 'https://' + url;
    setError('Haddii shaashaddu madoobaato, website-kani wuu diiday in gudaha app kale laga furo — taasi waa xannibaad website-ka, ma aha qalad telefoonkaaga.');
    show('embed'); embed.src = url;
  };
  $('fsBtn').onclick = function () {
    if (tg && tg.requestFullscreen) { try { tg.requestFullscreen(); return; } catch (e) {} }
    var el = !player.classList.contains('hidden') ? player : stage;
    if (el.requestFullscreen) el.requestFullscreen().catch(function () {});
    else if (player.webkitEnterFullscreen) player.webkitEnterFullscreen();
  };

  var params = new URLSearchParams(location.search);
  var startUrl = params.get('url') || (tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || '';
  if (startUrl) {
    try { startUrl = decodeURIComponent(startUrl); } catch (e) {}
    if (/^https?:\\/\\//i.test(startUrl)) $('url').value = startUrl;
  }
})();
<\/script>
</body>
</html>`;
