#!/usr/bin/env python3
"""
Pocket Option Signal Bot v6.3 (Telegram) - VinceAlgoEdge live style.

Interface copied from Mohammed's screenshot of the @vincealgoedge TikTok
LIVE on 2026-12-16 18:47 (Asia/Qatar):
- Persistent reply-keyboard buttons (red dot, AUD/USD default):
    12 SEC 🔴 AUD/USD OTC
    8 SEC 🔴 AUD/USD OTC
    5 SEC 🔴 AUD/USD OTC
    Back | Main Menu
- Signal = roaring-bear graphic, CALL with a big green up-arrow and $
  signs, PUT with a big red down-arrow, then a separate pill message:
  "5 SEC 🔴 AUD/USD OTC" followed by entry/breakdown details.
- The trading screen in that screenshot was Quotex ("QT Real", blue
  "AI TRADING" button between BUY/SELL), balance $23,108.33, amount 60,
  payout +92%. That AI button belongs to the platform, not the bot.

What is real here:
- Prices/candles are REAL live data (Yahoo Finance forex/gold, Coinbase
  crypto, 1-minute candles). Indicators RSI/EMA/MACD/Bollinger/Stochastic/
  momentum are computed on those real candles.
- After expiry the bot re-checks the real price and reports WIN/LOSS.

What nobody can promise:
- The TikTok stream did not show any AI analysis, bot username, or proof
  the account was real-money vs demo. This bot cannot clone a hidden
  backend. Pocket Option OTC prices are broker-generated with no official
  public feed, so OTC can differ from the real market price used here.
- No signal is 100%. 5-12 second expiries are mostly noise. If indicators
  disagree, this bot says NO TRADE instead of guessing.
- Binary options are high risk. Test on demo first.
"""
import io, json, math, os, re, threading, time, urllib.request, urllib.parse, uuid
from datetime import datetime, timezone, timedelta

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
API = f"https://api.telegram.org/bot{TOKEN}"
QATAR = timezone(timedelta(hours=3))

ASSETS = {
    "EUR/USD OTC": ("yahoo", "EURUSD=X"), "GBP/USD OTC": ("yahoo", "GBPUSD=X"),
    "USD/JPY OTC": ("yahoo", "JPY=X"),    "EUR/GBP OTC": ("yahoo", "EURGBP=X"),
    "EUR/JPY OTC": ("yahoo", "EURJPY=X"), "GBP/JPY OTC": ("yahoo", "GBPJPY=X"),
    "AUD/USD OTC": ("yahoo", "AUDUSD=X"), "USD/CAD OTC": ("yahoo", "CAD=X"),
    "USD/CHF OTC": ("yahoo", "CHF=X"),    "NZD/USD OTC": ("yahoo", "NZDUSD=X"),
    "AUD/JPY OTC": ("yahoo", "AUDJPY=X"), "AUD/CAD OTC": ("yahoo", "AUDCAD=X"),
    "EUR/AUD OTC": ("yahoo", "EURAUD=X"), "EUR/CAD OTC": ("yahoo", "EURCAD=X"),
    "GBP/AUD OTC": ("yahoo", "GBPAUD=X"), "GBP/CAD OTC": ("yahoo", "GBPCAD=X"),
    "CAD/JPY OTC": ("yahoo", "CADJPY=X"), "USD/TRY OTC": ("yahoo", "TRY=X"),
    "GOLD OTC":    ("yahoo", "GC=F"),     "SILVER OTC":  ("yahoo", "SI=F"),
    "OIL OTC":     ("yahoo", "CL=F"),
    "BTC/USD OTC": ("coinbase", "BTC-USD"), "ETH/USD OTC": ("coinbase", "ETH-USD"),
    "LTC/USD OTC": ("coinbase", "LTC-USD"), "XRP/USD OTC": ("coinbase", "XRP-USD"),
    "SOL/USD OTC": ("coinbase", "SOL-USD"), "DOGE/USD OTC": ("coinbase", "DOGE-USD"),
}
# Expiries: 1 MIN added 2026-12-16 at Mohammed's request, plus the
# 12/8/5 SEC buttons from the TikTok live.
TIKTOK_EXPIRIES = [60, 12, 8, 5]

def expiry_label(e):
    return "1 MIN" if e == 60 else f"{e} SEC"
state = {}   # chat_id -> {"asset":..., "expiry":...}
record = {}  # chat_id -> {"win":n, "loss":n}

def http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())

def call(method, **params):
    data = urllib.parse.urlencode(
        {k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
         for k, v in params.items()}).encode()
    with urllib.request.urlopen(f"{API}/{method}", data=data, timeout=35) as r:
        return json.loads(r.read())

def send_photo(chat, png_bytes, caption):
    """sendPhoto with an in-memory PNG (multipart, stdlib only)."""
    boundary = uuid.uuid4().hex
    parts = []
    fields = [("chat_id", str(chat))]
    if caption:
        fields += [("caption", caption), ("parse_mode", "HTML")]
    for name, value in fields:
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                     f'name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                 'name="photo"; filename="signal.png"\r\n'
                 "Content-Type: image/png\r\n\r\n".encode())
    parts.append(png_bytes)
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        f"{API}/sendPhoto", data=b"".join(parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=35) as r:
        return json.loads(r.read())

def reply_kb(asset):
    """Persistent keyboard exactly like the TikTok live."""
    return {"keyboard": [[{"text": f"{expiry_label(e)} 🔴 {asset}"}]
                         for e in TIKTOK_EXPIRIES] +
            [[{"text": "Back"}, {"text": "Main Menu"}]],
            "resize_keyboard": True, "is_persistent": True}

def kb(rows):
    return {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row]
                                for row in rows]}

# ---------- real live data ----------
def fetch_closes(asset):
    source, symbol = ASSETS[asset]
    if source == "yahoo":
        url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
               f"{urllib.parse.quote(symbol)}?interval=1m&range=5d")
        result = http_json(url)["chart"]["result"][0]
        closes = [c for c in result["indicators"]["quote"][0]["close"] if c]
        return closes[-120:], "Yahoo Finance (real market)"
    url = f"https://api.exchange.coinbase.com/products/{symbol}/candles?granularity=60"
    rows = http_json(url)
    closes = [r[4] for r in reversed(rows)]
    return closes[-120:], "Coinbase (real market)"

def latest_price(asset):
    closes, _ = fetch_closes(asset)
    return closes[-1]

# ---------- indicators ----------
def ema(vals, n):
    k, out = 2/(n+1), vals[0]
    for v in vals[1:]:
        out = v*k + out*(1-k)
    return out

def rsi(vals, n=14):
    gains = [max(vals[i]-vals[i-1], 0) for i in range(1, len(vals))]
    losses = [max(vals[i-1]-vals[i], 0) for i in range(1, len(vals))]
    g, l = sum(gains[-n:])/n, sum(losses[-n:])/n
    return 100.0 if l == 0 else 100 - 100/(1 + g/l)

def analyse(asset):
    closes, source = fetch_closes(asset)
    if len(closes) < 40:
        raise ValueError("not enough live candles yet (market may be closed)")
    r = rsi(closes)
    e9, e21 = ema(closes, 9), ema(closes, 21)
    macd = ema(closes, 12) - ema(closes, 26)
    sma = sum(closes[-20:])/20
    sd = math.sqrt(sum((c-sma)**2 for c in closes[-20:])/20) or 1e-9
    bb = (closes[-1]-(sma-2*sd))/(4*sd)
    lo, hi = min(closes[-14:]), max(closes[-14:])
    stoch = 100*(closes[-1]-lo)/((hi-lo) or 1e-9)
    mom = (closes[-1]/closes[-6]-1)*100
    # v4 REVERSAL / pullback engine. Backtest on 5 days of 1m candles
    # (next-candle direction): old trend-following votes won ~47.5% on
    # EUR/USD; this oversold/overbought reversal score won ~56%.
    # That is a backtest, not a promise - 5-12s OTC is still mostly noise.
    # v6.1 (2026-12-16): stricter NO TRADE filter (agree>=5, margin>=3).
    # 5-day 1m backtest next-candle: EUR/USD 56.1%->56.4% (n=799),
    # AUD/USD 50.6%->52.6% (n=642), GBP/USD 50.4%->51.0% (n=1496).
    # Payout 92% needs >52.1% just to break even. Still NOT 100% - no
    # backend can know a broker-generated OTC price 5 seconds ahead.
    call_score = put_score = 0
    if stoch < 10: call_score += 2
    elif stoch < 20: call_score += 1
    if stoch > 90: put_score += 2
    elif stoch > 80: put_score += 1
    if bb < 0.05: call_score += 2
    elif bb < 0.15: call_score += 1
    if bb > 0.95: put_score += 2
    elif bb > 0.85: put_score += 1
    if r < 30: call_score += 2
    elif r < 38: call_score += 1
    if r > 70: put_score += 2
    elif r > 62: put_score += 1
    if e9 > e21 and stoch < 40 and 40 < r < 55: call_score += 2
    if e9 < e21 and stoch > 60 and 45 < r < 60: put_score += 2
    if closes[-1] > closes[-2]: call_score += 1
    if closes[-1] < closes[-2]: put_score += 1
    up = call_score >= put_score
    agree = call_score if up else put_score
    margin = abs(call_score - put_score)
    rows = [("RSI (14)", f"{r:.1f}", r > 50),
            ("EMA 9/21 CROSS", f"{(e9/e21-1)*100:+.3f}%", e9 > e21),
            ("MACD", f"{macd:+.5f}", macd > 0),
            ("BOLLINGER %B", f"{bb:.2f}", bb > 0.5),
            ("STOCHASTIC %K", f"{stoch:.1f}", stoch > 50),
            ("MOMENTUM 5m", f"{mom:+.3f}%", mom > 0)]
    return {"up": up, "agree": agree, "margin": margin,
            "call_score": call_score, "put_score": put_score,
            "price": closes[-1], "rows": rows, "source": source,
            "closes": closes}

# ---------- CALL / PUT graphic (like the TikTok live) ----------
def signal_image(up, asset, expiry, closes):
    """Roaring-bear CALL/PUT graphic like the @vincealgoedge live screenshot:
    CALL = bear + big green up-arrow + green $ signs (word at top),
    PUT  = bear + big red down-arrow + red $ signs (word at bottom),
    on a light mint background. Needs Pillow."""
    from PIL import Image, ImageDraw, ImageFont
    W, H = 900, 900
    main = (0, 190, 80) if up else (225, 30, 45)
    fur = (70, 78, 88) if up else (96, 70, 66)
    fur_dark = (38, 44, 52) if up else (56, 38, 36)
    img = Image.new("RGB", (W, H), (196, 226, 198))  # mint, like the live
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(H):  # soft vertical gradient
        t = y / H
        d.line([(0, y), (W, y)],
               fill=(int(210-40*t), int(235-35*t), int(205-30*t)))
    def font(size):
        try:
            return ImageFont.load_default(size=size)
        except TypeError:
            return ImageFont.load_default()
    # big arrow behind the bear (left/up for CALL, right/down for PUT)
    if up:
        d.polygon([(215, 120), (365, 330), (285, 330), (285, 640),
                   (145, 640), (145, 330), (65, 330)], fill=main)
    else:
        d.polygon([(685, 780), (835, 570), (755, 570), (755, 260),
                   (615, 260), (615, 570), (535, 570)], fill=main)
    # $ signs around the bear
    for x, y, size in ((110, 190, 90), (740, 250, 80), (150, 560, 70),
                       (760, 520, 90), (90, 380, 60), (790, 390, 60)):
        d.text((x, y), "$", font=font(size), fill=main,
               stroke_width=2, stroke_fill=(255, 255, 255))
    cx, cy = 450, 450
    # ears
    for ex in (cx-190, cx+190):
        d.ellipse([ex-85, cy-265, ex+85, cy-95], fill=fur_dark)
        d.ellipse([ex-45, cy-225, ex+45, cy-135], fill=fur)
    # head
    d.ellipse([cx-265, cy-250, cx+265, cy+270], fill=fur)
    d.ellipse([cx-265, cy-250, cx+265, cy+270], outline=fur_dark, width=10)
    # angry brows + eyes
    d.line([(cx-185, cy-120), (cx-60, cy-75)], fill=fur_dark, width=26)
    d.line([(cx+185, cy-120), (cx+60, cy-75)], fill=fur_dark, width=26)
    for ex in (cx-120, cx+120):
        d.ellipse([ex-34, cy-80, ex+34, cy-12], fill=(255, 255, 255))
        d.ellipse([ex-16, cy-62, ex+16, cy-30], fill=(10, 10, 10))
    # muzzle + nose
    d.ellipse([cx-150, cy+10, cx+150, cy+230], fill=(205, 190, 175))
    d.ellipse([cx-62, cy+18, cx+62, cy+92], fill=(25, 25, 30))
    # roaring open mouth, tongue, teeth
    d.ellipse([cx-115, cy+95, cx+115, cy+245], fill=(90, 8, 18))
    tongue = (0, 190, 80) if up else (235, 60, 80)
    d.ellipse([cx-70, cy+165, cx+70, cy+245], fill=tongue)
    for i, tx in enumerate(range(cx-95, cx+80, 44)):  # top fangs
        d.polygon([(tx, cy+105), (tx+36, cy+105), (tx+18, cy+165)],
                  fill=(255, 255, 255))
    for tx in (cx-80, cx+45):  # bottom fangs
        d.polygon([(tx, cy+240), (tx+36, cy+240), (tx+18, cy+185)],
                  fill=(255, 255, 255))
    word = "CALL" if up else "PUT"
    wy = 35 if up else H-215
    f = font(175)
    box = d.textbbox((0, 0), word, font=f)
    d.text(((W-(box[2]-box[0]))/2, wy), word, font=f,
           fill=(255, 255, 255), stroke_width=6, stroke_fill=main)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()

# ---------- menus ----------
def main_menu(chat):
    s = state.setdefault(chat, {"asset": "AUD/USD OTC", "expiry": 12})
    rec = record.get(chat, {"win": 0, "loss": 0})
    total = rec["win"] + rec["loss"]
    rate = f"\nRecord: {rec['win']} WIN / {rec['loss']} LOSS" if total else ""
    call("sendMessage", chat_id=chat, parse_mode="HTML",
         text=("📈 <b>AI TRADING SIGNAL</b>\n"
               "Hoos ka dooro waqtiga — signal-ku isla markiiba wuu soo baxayaa:"
               f"{rate}\n\n"
               "⚠️ Signal 100% ma jiro. OTC price-ka broker-ka ayaa sameeya, "
               "kan suuqa dhabta ah wuu ka duwanaan karaa. Marka hore demo "
               "ku tijaabi, lacag dhab ah ha ku degdegin.\n"
               "Asset kale: /assets\nSignal xoog leh raadi (27 asset): /scan\nMartingale calculator: /martingale"),
         reply_markup=reply_kb(s["asset"]))

def asset_menu(chat):
    names = list(ASSETS)
    rows = [[(f"🔴 {a}", f"asset:{a}"), (f"🔴 {b}", f"asset:{b}")]
            for a, b in zip(names[::2], names[1::2])]
    if len(names) % 2:
        rows.append([(f"🔴 {names[-1]}", f"asset:{names[-1]}")])
    rows.append([("⬅️ Back", "main")])
    call("sendMessage", chat_id=chat,
         text="SELECT MARKET ASSET\nPOCKET OPTION OTC MARKETS",
         reply_markup=kb(rows))


# ---------- martingale calculator ----------
def martingale_table(base, payout_pct=92, steps=5):
    """Rows: (step, bet, total_risk_if_all_lost, net_profit_if_win_here)."""
    payout = payout_pct / 100
    target = base * payout
    rows, lost = [], 0.0
    for i in range(1, steps + 1):
        bet = base if i == 1 else (lost + target) / payout
        bet = math.ceil(bet * 100) / 100
        rows.append((i, bet, lost + bet, bet * payout - lost))
        lost += bet
    return rows

def martingale(chat, base, payout_pct=92, steps=5):
    rows = martingale_table(base, payout_pct, steps)
    lines = [f"🧮 <b>MARTINGALE CALCULATOR</b>",
             f"Base: ${base:g}  •  Payout: {payout_pct:g}%  •  Steps: {steps}", ""]
    for i, bet, risk, profit in rows:
        lines.append(f"Step {i}: geli <b>${bet:,.2f}</b> — guul: +${profit:,.2f} | "
                     f"wadarta khatarta: ${risk:,.2f}")
    total = rows[-1][2]
    lines += ["",
              f"⚠️ {steps} loss oo isku xiga = <b>-${total:,.2f}</b> oo dhan, "
              f"si aad u hesho faa'iido ${base * payout_pct / 100:,.2f} ah.",
              "Martingale loss-ka ma tirtiro — wuu dib u dhigaa, "
              "markuu dhacana waa weyn yahay. Demo marka hore, "
              "amount aad lumiso aad awooddo oo keliya geli.",
              "",
              "Amount kale: /martingale 20   (ama /martingale 20 85 4)"]
    call("sendMessage", chat_id=chat, parse_mode="HTML",
         text="\n".join(lines), reply_markup=reply_kb(
             state.setdefault(chat, {"asset": "AUD/USD OTC"})["asset"]))


# ---------- /scan: strongest setups across all 27 assets, in numbers ----------
def scan(chat):
    """Rank every asset by score so Mohammed sees strong vs weak numerically.
    Strong = agree>=5 and margin>=3 (same filter as signal())."""
    from concurrent.futures import ThreadPoolExecutor
    call("sendMessage", chat_id=chat,
         text="🔎 27 asset ayaan scan-gareynayaa... 10-20 ilbiriqsi sug.")
    def one(asset):
        try:
            r = analyse(asset)
            return (r["agree"], r["margin"], asset, r)
        except Exception:
            return None
    with ThreadPoolExecutor(max_workers=10) as ex:
        rows = [x for x in ex.map(one, list(ASSETS)) if x]
    rows.sort(key=lambda x: (x[0], x[1]), reverse=True)
    lines = ["📊 <b>SCAN — signal xoog leh vs daciif (tiro ahaan)</b>",
             "Xoog leh = score <b>5+</b> iyo farqi <b>3+</b>. "
             "Inta kale waa NO TRADE.", ""]
    for agree, margin, asset, r in rows[:8]:
        strong = agree >= 5 and margin >= 3
        lines.append(
            f"{'🟢 <b>XOOG LEH</b>' if strong else '⚪ daciif'} "
            f"{'CALL ⬆️' if r['up'] else 'PUT ⬇️'} <b>{asset}</b> — "
            f"CALL {r['call_score']} / PUT {r['put_score']} "
            f"(score {agree}, farqi {margin})")
    strong_n = sum(1 for a, m, _, _ in rows if a >= 5 and m >= 3)
    lines += ["", f"27 asset: <b>{strong_n} xoog leh</b>, "
              f"{len(rows)-strong_n} daciif (NO TRADE)."]
    if strong_n:
        lines.append("/assets ka dooro asset-ka xoogga leh, kadib "
                     "1 MIN / 12 / 8 / 5 SEC taabo. ⚠️ Xoog leh = guul ballanqaad ma aha.")
    else:
        lines.append("Hadda signal xoog leh ma jiro — sug 1-2 daqiiqo, "
                     "/scan mar kale dir. Lacag ha gelin setup daciif ah.")
    call("sendMessage", chat_id=chat, parse_mode="HTML",
         text="\n".join(lines),
         reply_markup=reply_kb(
             state.setdefault(chat, {"asset": "AUD/USD OTC"})["asset"]))

# ---------- signal + automatic WIN/LOSS check ----------
def check_result(chat, asset, expiry, entry, up):
    time.sleep(expiry + 2)
    try:
        exit_price = latest_price(asset)
    except Exception:
        return
    win = (exit_price > entry) if up else (exit_price < entry)
    rec = record.setdefault(chat, {"win": 0, "loss": 0})
    rec["win" if win else "loss"] += 1
    total = rec["win"] + rec["loss"]
    call("sendMessage", chat_id=chat, parse_mode="HTML",
         text=(f"{'✅ <b>WIN</b>' if win else '❌ <b>LOSS</b>'} — {asset} "
               f"({'CALL ⬆️' if up else 'PUT ⬇️'}, {expiry_label(expiry)})\n"
               f"Entry: {entry:.5f}  →  Exit: {exit_price:.5f}\n"
               f"Record-kaaga: {rec['win']} WIN / {rec['loss']} LOSS "
               f"({rec['win']*100//total}% win rate)\n"
               "<i>Natiijadu waa real market price; OTC wuu ka duwanaan karaa.</i>"),
         reply_markup=reply_kb(asset))

def signal(chat, asset, expiry):
    s = state.setdefault(chat, {"asset": asset, "expiry": expiry})
    s["asset"], s["expiry"] = asset, expiry
    try:
        result = analyse(asset)
    except Exception as e:
        call("sendMessage", chat_id=chat,
             text=f"⚠️ Live data lama helin {asset}: {e}\n"
                  "Suuqa dhabta ahi wuu xidhnaan karaa (weekend). "
                  "/assets ka dooro crypto (BTC, ETH...) oo 24/7 shaqeeya.",
             reply_markup=reply_kb(asset))
        return
    now = datetime.now(QATAR).strftime("%H:%M:%S")
    breakdown = "\n".join(
        f"{'🟢' if b else '🔴'} {n}: {v}" for n, v, b in result["rows"])
    if result["agree"] < 5 or result["margin"] < 3:  # v6.1 stricter filter
        call("sendMessage", chat_id=chat, parse_mode="HTML",
             text=(f"⚪ <b>NO TRADE</b>\n{expiry_label(expiry)} 🔴 {asset} • {now}\n"
                   f"Setup-ku waa daciif (CALL {result['call_score']} / "
                   f"PUT {result['put_score']}) — signal daciif ah lacag ha "
                   "gelin. Sug 1-2 daqiiqo, mar kale taabo.\n\n"
                   f"{breakdown}"),
             reply_markup=reply_kb(asset))
        return
    up = result["up"]
    caption = (f"<b>{expiry_label(expiry)} 🔴 {asset}</b> • {now}\n"
               f"{'🟢 CALL / BUY ⬆️' if up else '🔴 PUT / SELL ⬇️'} — "
               f"entry NOW, price {result['price']:.5f}\n"
               f"Reversal score: CALL {result['call_score']} / PUT {result['put_score']} "
               f"({result['source']})\n{breakdown}\n"
               f"⏳ {expiry_label(expiry)} kadib WIN/LOSS waan kuu soo sheegayaa. "
               "⚠️ Guul ballanqaad ma aha.")
    try:
        send_photo(chat, signal_image(up, asset, expiry, result["closes"]), "")
    except Exception:  # Pillow missing / photo failed -> text graphic
        call("sendMessage", chat_id=chat, parse_mode="HTML",
             text=f"{'🐻🟢⬆️ <b>CALL</b>' if up else '🐻🔴⬇️ <b>PUT</b>'}")
    # pill line + details under the graphic, keyboard restored (like the live)
    call("sendMessage", chat_id=chat, parse_mode="HTML", text=caption,
         reply_markup=reply_kb(asset))
    threading.Thread(target=check_result,
                     args=(chat, asset, expiry, result["price"], up),
                     daemon=True).start()

def handle(update):
    if "message" in update:
        chat = update["message"]["chat"]["id"]
        text = (update["message"].get("text") or "").strip()
        s = state.setdefault(chat, {"asset": "AUD/USD OTC", "expiry": 12})
        # TikTok-style button: "12 SEC 🔴 AUD/USD OTC" (🟢 = old v3-v5)
        matched = False
        for e in TIKTOK_EXPIRIES:
            if text.startswith(expiry_label(e)):
                asset = re.split("🔴|🟢", text)[-1].strip()
                if asset not in ASSETS:
                    asset = s["asset"]
                signal(chat, asset, e)
                matched = True
                break
        if matched:
            return
        if not text.startswith("/") and s.pop("await", None) == "martingale_amount":
            try:
                martingale(chat, float(text.replace("$", "").replace(",", "")))
            except ValueError:
                call("sendMessage", chat_id=chat,
                     text="Amount tiro ah qor, tusaale: 10",
                     reply_markup=reply_kb(s["asset"]))
        elif text.startswith("/martingale"):
            parts = text.split()[1:]
            try:
                base = float(parts[0]) if parts else None
                payout = float(parts[1]) if len(parts) > 1 else 92
                steps = int(parts[2]) if len(parts) > 2 else 5
            except ValueError:
                base = None
            if base and base > 0 and 1 <= steps <= 10 and 1 < payout <= 100:
                martingale(chat, base, payout, steps)
            else:
                s["await"] = "martingale_amount"
                call("sendMessage", chat_id=chat,
                     text="🧮 Amount-kaaga base-ka ah qor (tusaale: 10)\n"
                          "Payout 92%, 5 step ayaan ku xisaabinayaa.",
                     reply_markup=reply_kb(s["asset"]))
        elif text in ("/scan", "scan"):
            threading.Thread(target=scan, args=(chat,), daemon=True).start()
        elif text in ("/assets", "assets"):
            asset_menu(chat)
        else:  # /start, Back, Main Menu, anything else
            main_menu(chat)
    elif "callback_query" in update:
        q = update["callback_query"]
        chat, data = q["message"]["chat"]["id"], q.get("data", "")
        call("answerCallbackQuery", callback_query_id=q["id"])
        s = state.setdefault(chat, {"asset": "AUD/USD OTC", "expiry": 12})
        if data.startswith("asset:"):
            s["asset"] = data[6:]
            main_menu(chat)
        else:
            main_menu(chat)

def health_server():
    from http.server import BaseHTTPRequestHandler, HTTPServer
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Pocket Option Signal Bot v6.3 is running")
        def log_message(self, *a):
            pass
    HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), H).serve_forever()

if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN first (from @BotFather).")
    if os.environ.get("PORT"):
        threading.Thread(target=health_server, daemon=True).start()
    print("Bot v6.3 running (VinceAlgoEdge style AUD/USD, reversal engine + martingale).")
    offset = 0
    while True:
        try:
            for u in call("getUpdates", offset=offset, timeout=30).get("result", []):
                offset = u["update_id"] + 1
                handle(u)
        except Exception as e:
            print("retry:", e); time.sleep(3)
