module.exports = `<!DOCTYPE html>
<html lang="so">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Qolka Jacaylka — Daawo wadajir</title>
<link rel="stylesheet" href="style.css">
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.5.13/dist/hls.min.js"><\/script>
<script src="/socket.io/socket.io.js"><\/script>
</head>
<body>
<main id="home" class="wrap">
  <div class="brand"><span class="heart">♥</span><h1>Qolka jacaylka</h1></div>
  <p class="tag">Daawo wadajir, xitaa markaad kala fog tihiin.</p>
  <section class="card">
    <h2>Samee qol cusub</h2>
    <input id="nick1" placeholder="Magacaaga (nickname)" maxlength="30">
    <input id="roomName" placeholder="Magaca qolka" maxlength="40">
    <label class="check"><input type="checkbox" id="adult"> Qolkani waa 18+</label>
    <button id="createBtn" class="primary">Samee qol</button>
  </section>
  <section class="card">
    <h2>Ku biir qol</h2>
    <input id="nick2" placeholder="Magacaaga (nickname)" maxlength="30">
    <input id="joinCode" placeholder="Code-ka qolka (tusaale: ABC123)" maxlength="10" style="text-transform:uppercase">
    <label class="check"><input type="checkbox" id="adultConfirm"> Waxaan xaqiijinayaa inaan 18+ ahay haddii qolku 18+ yahay</label>
    <button id="joinBtn" class="primary alt">Ku biir</button>
  </section>
  <p id="homeError" class="error"></p>
</main>
<main id="room" class="wrap hidden">
  <header class="roomHead">
    <div><h1 id="roomTitle">Qolka Jacaylka</h1><p id="roomMeta"></p></div>
    <span class="live">● LIVE</span>
  </header>
  <div class="codeBar">Code: <strong id="roomCode"></strong>
    <button id="copyCode">Koobiyee</button>
    <button id="copyLink">Koobiyee link-ga casuumadda</button>
  </div>
  <section class="stageCard">
    <div id="stage">
      <div id="stageEmpty">
        <div class="bigHeart">♥</div>
        <p>Ku soo dhawoow ❤️<br>Hoos ku dheji link film ama website, wuxuuna qolka gudihiisa ka furmayaa.</p>
      </div>
      <video id="player" class="hidden" controls playsinline></video>
      <iframe id="embed" class="hidden" allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="no-referrer"></iframe>
      <div id="stageMsg" class="hidden"></div>
    </div>
    <div class="stageBar"><span>🎬 Fiidiyow</span><button id="closeMedia">× Xir</button></div>
  </section>
  <section class="card">
    <h2>🎬 Daawo wadajir</h2>
    <div class="row">
      <input id="watchUrl" placeholder="Ku dheji link film ama website…">
      <button id="watchBtn" class="primary small">Daar</button>
    </div>
    <p class="hint">Link walba waa la isku dayayaa: website film, YouTube, Vimeo ama mp4/m3u8 toos ah. Wax walba qolka gudihiisa ayay ka socdaan.</p>
    <p id="watchError" class="error"></p>
  </section>
  <section class="controls">
    <button id="micBtn">🎤 Cod</button>
    <button id="camBtn">🎥 Camera</button>
    <button id="screenBtn">🖥️ Wadaag shaashad</button>
    <button id="heartBtn">❤️ Qalbi</button>
    <button id="leaveBtn" class="danger">Ka bax</button>
  </section>
  <div id="tiles"></div>
  <div id="hearts"></div>
  <section class="card">
    <h2>💬 Sheeko</h2>
    <div id="users"></div>
    <div id="chatBox"></div>
    <div class="row">
      <input id="chatInput" placeholder="Fariin qor…" maxlength="500">
      <button id="chatBtn" class="primary small">Dir</button>
    </div>
  </section>
</main>
<script src="app.js"><\/script>
</body>
</html>`;
