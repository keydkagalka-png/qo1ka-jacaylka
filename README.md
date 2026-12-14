# Qolka Jacaylka — Server Version

Watch-together app oo server leh: qolal code leh, dad dhab ah oo isku qol ku kulma,
chat live ah, film sync ah, camera/cod, wadaag shaashad, iyo link film/website oo
server-ku raadiyo stream-ka si uu qolka gudihiisa uga socdo.

## Sida loo host-gareeyo (Render, bilaash)

1. Samee account GitHub (github.com) haddii aadan lahayn.
2. Samee repository cusub oo magaciisu yahay `qolka-jacaylka`.
3. Upload-garee faylasha folder-kan oo dhan repository-gaas.
4. Tag render.com → samee account → **New +** → **Web Service**.
5. Dooro repository-ga `qolka-jacaylka`.
6. Settings: Build Command = `npm install`, Start Command = `npm start`.
7. Riix **Create Web Service**. Markuu dhisiddu dhammaato, Render wuxuu ku siinayaa
   link public ah, tusaale: `https://qolka-jacaylka.onrender.com`
8. Link-gaas qof walba waad u diri kartaa. Qol samee, code-ka ama link-ga
   casuumadda (`/room/CODE`) la wadaag qofka kale.

Fiiro: Render free plan-ku wuu seexdaa markaan la isticmaalin, furitaanka koowaad
wuxuu qaadan karaa ilaa 1 daqiiqo.

## Beddel kale: Railway / VPS / Docker

- Railway: New Project → Deploy from GitHub repo (Dockerfile-ka si toos ah ayuu u akhriyaa).
- VPS kasta: `docker build -t qolka . && docker run -p 3000:3000 qolka`
- Local: `npm install && npm start` kadib fur http://localhost:3000

## Sida filmku u shaqeeyo

Markaad link dhejiso, server-ku:
1. YouTube/Vimeo/Dailymotion/Twitch → player embed ah oo qolka gudihiisa ah.
2. Link mp4/m3u8 toos ah → server-ku wuu proxy-gareeyaa si uu qolka uga socdo.
3. Website kale → server-ku wuxuu bogga ka raadiyaa stream-ka filmka
   (og:video, video/source, m3u8/mp4 ku jira page-ka) oo wuxuu ku ciyaaraa
   qolka gudihiisa isagoo proxy-gareynaya.

Haddii website-ku stream-ka qariyo (DRM, login, ama player xiran), server-kuna
ma soo saari karo — markaas isticmaal **Wadaag shaashad** (computer) ama link
mp4/m3u8 toos ah. Tani waa xadka ugu dambeeya ee browser/server caadi ah.

## Amniga

- Link-yada private/internal ah (localhost, IP gudaha) waa la xannibay (SSRF protection).
- Magaca website-ka la dhejiyay meelna kama muuqdo UI-ga.
- Qolalku memory-ga server-ka ayay ku jiraan; markii qof walba baxo qolku wuu tirmaa.
