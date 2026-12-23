#!/usr/bin/env python3
"""
Pocket Option Signal Bot v6.5.4 (Telegram) - VinceAlgoEdge live style.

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
import io, json, math, os, re, subprocess, sys, threading, time, urllib.request, urllib.parse, uuid
from datetime import datetime, timezone, timedelta

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
API = f"https://api.telegram.org/bot{TOKEN}"
QATAR = timezone(timedelta(hours=3))

def ensure_pillow():
    """Render build did not install requirements.txt (v6.4 photo scanner
    hit 'No module named PIL' live), so install Pillow on first use."""
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        pass
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--quiet",
             "--disable-pip-version-check", "Pillow>=10"],
            timeout=180)
        import importlib
        importlib.invalidate_caches()
        import PIL  # noqa: F401
        return True
    except Exception as e:
        print("Pillow install failed:", e)
        return False

ASSETS = {
    "EUR/USD OTC": ("yahoo", "EURUSD=X"), "GBP/USD OTC": ("yahoo", "GBPUSD=X"),
    "USD/JPY OTC": ("yahoo", "JPY=X"),    "EUR/GBP OTC": ("yahoo", "EURGBP=X"),
    "EUR/JPY OTC": ("yahoo", "EURJPY=X"), "GBP/JPY OTC": ("yahoo", "GBPJPY=X"),
    "AUD/USD OTC": ("yahoo", "AUDUSD=X"), "AED/CNY OTC": ("yahoo", "AEDCNY=X"), "USD/CAD OTC": ("yahoo", "CAD=X"),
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
            [[{"text": "🟣 META SCANNER"}],
             [{"text": "📸 SCANNER SAWIR 1 MIN"}],
             [{"text": "Back"}, {"text": "Main Menu"}]],
            "resize_keyboard": True, "is_persistent": True}

def kb(rows):
    return {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row]
                                for row in rows]}

# ---------- real live data ----------
# Trustworthy-as-possible fetching (v6.5): every fetch is retried, Yahoo
# falls back query1 -> query2, AED/CNY falls back to the AED/USD x USD/CNY
# cross, and a recent cached candle set (<=15 min) is served - clearly
# labelled "cached" - only when live fetching fails. There is no 100%
# server feed for broker-generated Pocket Option OTC prices; this is
# real-market data and the source + timestamp travel with every result.
_closes_cache = {}   # asset -> (epoch, closes, source)

def _yahoo_closes(symbol):
    last_err = None
    for host in ("query1", "query2"):
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/"
               f"{urllib.parse.quote(symbol)}?interval=1m&range=5d")
        for attempt in range(3):
            try:
                result = http_json(url)["chart"]["result"][0]
                closes = [c for c in
                          result["indicators"]["quote"][0]["close"] if c]
                if len(closes) >= 40:
                    return closes[-120:]
                last_err = ValueError(f"only {len(closes)} candles")
            except Exception as e:
                last_err = e
            time.sleep(0.6 * (attempt + 1))
    raise last_err or ValueError("no candles")

def _coinbase_closes(symbol):
    last_err = None
    for attempt in range(3):
        try:
            rows = http_json("https://api.exchange.coinbase.com/products/"
                             f"{symbol}/candles?granularity=60")
            closes = [r[4] for r in reversed(rows)]
            if len(closes) >= 40:
                return closes[-120:]
            last_err = ValueError(f"only {len(closes)} candles")
        except Exception as e:
            last_err = e
        time.sleep(0.6 * (attempt + 1))
    raise last_err or ValueError("no candles")

def fetch_closes(asset, allow_cache=True):
    source, symbol = ASSETS[asset]
    try:
        if source == "yahoo":
            try:
                closes = _yahoo_closes(symbol)
                label = "Yahoo Finance (real market)"
            except Exception:
                if asset != "AED/CNY OTC":
                    raise
                aed = _yahoo_closes("AEDUSD=X")   # fallback: USD cross
                cny = _yahoo_closes("USDCNY=X")
                n = min(len(aed), len(cny))
                closes = [aed[-n + i] * cny[-n + i] for i in range(n)]
                label = "Yahoo AED/USD x USD/CNY cross (real market)"
        else:
            closes = _coinbase_closes(symbol)
            label = "Coinbase (real market)"
        _closes_cache[asset] = (time.time(), closes, label)
        return closes, label
    except Exception as e:
        cached = _closes_cache.get(asset)
        if allow_cache and cached and time.time() - cached[0] <= 900:
            when = datetime.fromtimestamp(cached[0], QATAR).strftime("%H:%M:%S")
            return cached[1], f"{cached[2]} — CACHED {when} Qatar (live fetch failed)"
        raise ValueError(f"live data fetch failed for {asset}: {e}")

def latest_price(asset):
    # WIN/LOSS exit checks must be fresh, never the cached entry candles.
    closes, _ = fetch_closes(asset, allow_cache=False)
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
            "closes": closes, "movement60": movement_gate(closes, 60)}

# ---------- CALL / PUT graphic (like the TikTok live) ----------
def signal_image(up, asset, expiry, closes):
    """Roaring-bear CALL/PUT graphic like the @vincealgoedge live screenshot:
    CALL = bear + big green up-arrow + green $ signs (word at top),
    PUT  = bear + big red down-arrow + red $ signs (word at bottom),
    on a light mint background. Needs Pillow."""
    ensure_pillow()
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


# ---------- 🟣 META SCANNER mini app (v6.5.4, 2026-12-23) ----------
# Interface/flow copied from Mohammed's screenshot of the "Meta BOT /
# Meta Trading" Telegram mini app (AED/CNY OTC, S5, 8 analysis stages).
# The other bot's hidden backend/server data cannot be cloned and is NOT
# used here: each stage below is a small honest calculation on real
# 1-minute candles (Yahoo/Coinbase), contributing a numeric vote.
# Checkmarks in the mini app only show a stage finished computing; they
# are not proof of accuracy. No signal is guaranteed, Pocket Option OTC
# prices are broker-generated and can differ from these real prices,
# weak setups return NO TRADE, and demo testing comes first.
# v6.5.4: cache-busted URL — Telegram WebView was serving a stale page
# that would not open on Mohammed's phone; old buttons in old messages
# still point at the unversioned URL, so /start must be sent again.
MINI_APP_URL = "https://pocket-option-signal-bot-5trw.onrender.com/app?v=654"
META_STAGES = [
    ("Wavelet", "Multi-resolution decomposition"),
    ("Kalman", "State-space filter"),
    ("PACF", "Partial autocorrelation"),
    ("GARCH(1,1)", "Conditional variance"),
    ("CUSUM", "Regime change points"),
    ("MAD", "Robust noise estimate"),
    ("EWMA", "Volatility weighting"),
    ("MTF", "Cross-scale coherence"),
]

def _mean(vals):
    return sum(vals) / len(vals) if vals else 0.0

def _sd(vals):
    if len(vals) < 2:
        return 0.0
    m = _mean(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals))

def _median(vals):
    s = sorted(vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2

def _vote(z, raw=None, floor=0.0):
    """Normalized metric -> vote -2..2. v6.5.1: thresholds raised and an
    absolute-movement floor added per stage, so microscopic moves on a
    flat/steppy feed (Mohammed's AED/CNY test: trend +0.007% voted CALL)
    vote 0 instead of producing a unanimous-looking 7/0."""
    if raw is not None and abs(raw) < floor:
        return 0
    if z >= 1.6:
        return 2
    if z >= 0.9:
        return 1
    if z <= -1.6:
        return -2
    if z <= -0.9:
        return -1
    return 0

def movement_gate(closes, expiry=60):
    """Freshness/movement gate (v6.5.1). Mohammed's phone test
    2026-12-23: AED/CNY S5 CALL 7/0, entry == exit exactly, counted
    LOSS, repeated 6 times with no win. Root cause: pegged/steppy
    1-minute Yahoo closes barely move (range10 0.022%, sd 0.006%/min,
    12 of last 30 returns exactly zero), so a 5-second expiry cannot
    move and every rescan repeats the same candle. If recent movement
    is below the floor for the expiry, the only honest answer is
    NO TRADE. Floors: seconds expiries need range10 >= 0.04% and
    sd60 >= 0.012%/min; 1 MIN needs range10 >= 0.025% and
    sd60 >= 0.008%/min; 2+ unchanged closes in a row is flat at any
    expiry. Returns dict with the numbers shown to the user."""
    rets = [(closes[i] / closes[i - 1] - 1) * 100
            for i in range(1, len(closes))]
    unchanged = 0
    for i in range(len(closes) - 1, 0, -1):
        if closes[i] == closes[i - 1]:
            unchanged += 1
        else:
            break
    last10 = closes[-10:]
    range10 = (max(last10) / min(last10) - 1) * 100 if min(last10) else 0.0
    sd60 = _sd(rets[-60:])
    move10 = (closes[-1] / closes[-11] - 1) * 100 if len(closes) > 10 else 0.0
    if expiry >= 60:
        range_floor, sd_floor = 0.025, 0.008
    else:
        range_floor, sd_floor = 0.04, 0.012
    flat = (unchanged >= 2 or range10 < range_floor or sd60 < sd_floor)
    return {"flat": flat, "unchanged_candles": unchanged,
            "range10_pct": round(range10, 4), "sd60_pct": round(sd60, 4),
            "move10_pct": round(move10, 4),
            "range_floor_pct": range_floor, "sd_floor_pct": sd_floor}

def _round_price(price):
    return round(price, 6) if abs(price) < 100 else round(price, 2)

_meta_last = {}   # (asset, expiry, entry, minute) -> result (dup guard)

def meta_analyse(asset, expiry=60):
    """8-stage Meta-style scan on real candles. Returns dict with
    direction CALL/PUT/NO TRADE, numeric scores and per-stage votes.
    Strong = winning score >=5 and margin >=3 (same spirit as v6.1)."""
    closes, source = fetch_closes(asset)
    if len(closes) < 40:
        raise ValueError("not enough live candles yet (market may be closed)")
    rets = [(closes[i] / closes[i - 1] - 1) * 100
            for i in range(1, len(closes))]          # % returns, 1m
    sd = _sd(rets[-60:]) or 1e-9
    stages = []

    # 1 Wavelet (Haar): coarse trend (last 8 vs previous 8 closes)
    #    against fine-scale detail noise (mean |return|).
    trend = (_mean(closes[-8:]) / _mean(closes[-16:-8]) - 1) * 100
    detail = _mean([abs(r) for r in rets[-16:]]) or 1e-9
    stages.append((trend / (detail * 2), f"trend {trend:+.3f}%", trend, 0.02))

    # 2 Kalman: alpha-beta state filter level+velocity on closes;
    #    velocity per candle normalized by return volatility.
    level, vel = closes[-40], 0.0
    for c in closes[-39:]:
        pred = level + vel
        resid = c - pred
        level = pred + 0.35 * resid
        vel = vel + 0.08 * resid
    vel_pct = vel / closes[-1] * 100
    stages.append((vel_pct / (sd * 0.6), f"slope {vel_pct:+.4f}%/candle", vel_pct, 0.005))

    # 3 PACF: lag-1 partial autocorrelation of returns; predicted next
    #    return = pacf1 * last return.
    r = rets[-40:]
    rm = _mean(r)
    denom = sum((x - rm) ** 2 for x in r) or 1e-12
    pacf1 = sum((r[i] - rm) * (r[i - 1] - rm)
                for i in range(1, len(r))) / denom
    pred_next = pacf1 * rets[-1]
    stages.append((pred_next / (sd * 0.5), f"PACF1 {pacf1:+.2f}", pred_next, 0.01))

    # 4 GARCH(1,1)-style conditional variance: recent drift counts
    #    less when conditional volatility is far above its long run.
    var = _sd(rets[-60:]) ** 2 or 1e-12
    long_var = var
    for x in rets[-40:]:
        var = 0.05 * long_var + 0.10 * x * x + 0.85 * var
    vol_ratio = math.sqrt(var / long_var) if long_var else 1.0
    drift = _mean(rets[-10:])
    stages.append(((drift / (sd / math.sqrt(10))) / max(vol_ratio, 0.6),
                   f"cond. vol x{vol_ratio:.2f}", drift, 0.004))

    # 5 CUSUM: cumulative standardized returns; a persistent regime
    #    drift ends far from zero.
    cusum = sum(x / sd for x in rets[-30:]) / math.sqrt(30)
    stages.append((cusum, f"CUSUM {cusum:+.2f}σ", cusum, 1.0))

    # 6 MAD: robust noise estimate; 5-candle move vs typical noise.
    mad = _median([abs(x - _median(rets[-40:])) for x in rets[-40:]]) or 1e-9
    move5 = (closes[-1] / closes[-6] - 1) * 100
    stages.append((move5 / (mad * 4), f"move {move5:+.3f}% / MAD {mad:.3f}%", move5, 0.03))

    # 7 EWMA: exponentially weighted recent returns (recent = heavier),
    #    scaled by EWMA volatility.
    ewma_r, ewma_v = 0.0, sd * sd
    for x in rets[-30:]:
        ewma_r = 0.25 * x + 0.75 * ewma_r
        ewma_v = 0.10 * x * x + 0.90 * ewma_v
    stages.append((ewma_r / (math.sqrt(ewma_v) * 0.35),
                   f"EWMA {ewma_r:+.4f}%", ewma_r, 0.01))

    # 8 MTF: slope agreement across 1m / 5m / 15m resampled closes.
    def slope_pct(step, bars):
        pts = closes[::step][-bars:]
        if len(pts) < 3:
            return 0.0
        return (pts[-1] / pts[0] - 1) * 100
    mtf = (slope_pct(1, 10) + slope_pct(5, 8) + slope_pct(15, 6)) / 3
    stages.append((mtf / (sd * 2.5), f"MTF slope {mtf:+.3f}%", mtf, 0.04))

    stage_rows, call_score, put_score = [], 0, 0
    for (name, subtitle), (z, value, raw, floor) in zip(META_STAGES, stages):
        v = _vote(z, raw, floor)
        if v > 0:
            call_score += v
        elif v < 0:
            put_score += -v
        stage_rows.append({"name": name, "subtitle": subtitle,
                           "value": value, "vote": v,
                           "side": "CALL" if v > 0 else
                                   "PUT" if v < 0 else "—"})
    agree = max(call_score, put_score)
    margin = abs(call_score - put_score)
    gate = movement_gate(closes, expiry)
    if gate["flat"]:
        direction = "NO TRADE"
        reason = ("Qiimuhu ma dhaqaaqayo — NO TRADE. "
                  f"Range 10 candle: {gate['range10_pct']:.4f}% "
                  f"(ugu yaraan {gate['range_floor_pct']:.3f}% loo baahan yahay), "
                  f"sd {gate['sd60_pct']:.4f}%/min, "
                  f"{gate['unchanged_candles']} candle oo isku mid ah. "
                  "Asset dhaqaaqaya dooro (tusaale BTC/USD) ama 1 MIN sug.")
    elif agree >= 5 and margin >= 3:
        direction = "CALL" if call_score > put_score else "PUT"
        reason = ""
    else:
        direction = "NO TRADE"
        reason = ("Setup-ku waa daciif — NO TRADE. Score 5+ iyo farqi 3+ "
                  "loo baahan yahay.")
    entry = _round_price(closes[-1])
    result = {
        "asset": asset, "direction": direction, "expiry": expiry,
        "call_score": call_score, "put_score": put_score,
        "score": agree, "margin": margin, "reason": reason,
        "movement": gate, "duplicate": False,
        "thresholds": "strong = score >=5 and margin >=3, else NO TRADE",
        "entry_price": entry, "source": source,
        "stages": stage_rows,
        "timestamp": datetime.now(QATAR).strftime("%Y-%m-%d %H:%M:%S"),
        "note": ("Real-market candles; Pocket Option OTC can differ. "
                 "No signal is guaranteed - demo first."),
    }
    # Duplicate-scan guard: same asset+expiry+entry inside the same
    # minute is the same candle, not a new signal (that repeat loop
    # produced Mohammed's 6 identical losses).
    dup_key = (asset, expiry, entry, int(time.time()) // 60)
    if dup_key in _meta_last:
        again = dict(_meta_last[dup_key])
        again["duplicate"] = True
        again["reason"] = ("Candle isku mid ah — signal cusub ma aha. "
                           "Sug candle cusub (1 daqiiqo), kadib mar kale scan.")
        return again
    _meta_last.clear()
    _meta_last[dup_key] = result
    return result

def meta_menu(chat):
    """Send the inline Telegram Mini App button for the Meta scanner."""
    call("sendMessage", chat_id=chat, parse_mode="HTML",
         text=("🟣 <b>META SCANNER</b> — 8 stages: Wavelet, Kalman, PACF, "
               "GARCH(1,1), CUSUM, MAD, EWMA, MTF.\n"
               "Asset dooro (default BTC/USD OTC, 1 MIN — asset dhaqaaqaya), "
               "kadib SCAN taabo. Score tiro ahaan ayuu kuu tusayaa; "
               "setup daciif ah = NO TRADE.\n"
               "⚠️ Muuqaalka oo keliya waa sidii screenshot-ka; backend-kooda "
               "qarsoon lama koobi karo. Signal 100% ma jiro, OTC wuu ka "
               "duwanaan karaa — marka hore demo ku tijaabi."),
         reply_markup={"inline_keyboard": [[
             {"text": "🟣 META SCANNER",
              "web_app": {"url": MINI_APP_URL}}]]})

MINI_APP_HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<title>Meta Trading</title>
<script defer src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
*{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif}
body{background:#070b1d;color:#fff;min-height:100vh;padding:14px 14px 92px}
.top{display:flex;justify-content:space-between;align-items:center;margin:6px 2px 14px}
.logo{font-size:21px;font-weight:800}.logo span{color:#b79cff}
.icons{display:flex;gap:10px}.icon{width:40px;height:40px;border-radius:12px;background:#1b2450;display:flex;align-items:center;justify-content:center;font-size:18px}
.row{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}
.connected{font-size:14px;color:#dfe4ff}.dot{color:#35e08a}
.ultra{border:1px solid #7c5cff;color:#cdbfff;border-radius:999px;padding:8px 14px;font-weight:700;background:rgba(124,92,255,.12)}
.card{background:linear-gradient(160deg,#3b2a8f,#1c2a7a 55%,#14205e);border-radius:24px;padding:20px 16px;box-shadow:0 12px 34px rgba(0,0,0,.45)}
.assetrow{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
select{background:rgba(255,255,255,.10);color:#fff;border:1px solid rgba(255,255,255,.35);border-radius:12px;padding:10px;font-size:15px;font-weight:800;flex:1 1 150px;min-width:0}
select option{color:#111}
.expiries{display:flex;gap:5px;flex:0 0 auto}.exp{border:1px solid rgba(255,255,255,.4);background:transparent;color:#fff;border-radius:10px;padding:9px 8px;font-weight:800;font-size:13px}
.exp.on{background:#7c5cff;border-color:#7c5cff}
.atom{display:flex;justify-content:center;margin:18px 0 4px}
h1{text-align:center;font-size:21px;margin-top:8px}.sub{text-align:center;color:#c9d2ff;font-size:13px;margin-top:3px}
.session{display:flex;justify-content:space-between;font-size:12.5px;color:#e6eaff;margin:16px 2px 10px}
.session b{color:#e9b8ff}
.stages{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.stage{background:rgba(20,32,94,.72);border-radius:14px;padding:11px 12px;opacity:.55;transition:.3s}
.stage.active{opacity:1;background:#6d4bd8}.stage.done{opacity:1}
.stage .name{font-weight:800;font-size:14.5px}.stage .desc{font-size:11px;color:#c9d2ff;margin-top:2px}
.bar{height:3px;background:rgba(255,255,255,.22);border-radius:3px;margin-top:9px;overflow:hidden}
.bar i{display:block;height:100%;width:0;background:#7dffd4;transition:width .45s}
.stage.done .bar i{width:100%}.stage.active .bar i{width:55%}
.check{float:right;color:#7dffd4;font-weight:900;visibility:hidden}.stage.done .check{visibility:visible}
.searching{margin-top:14px;background:rgba(20,32,94,.72);border-radius:16px;padding:14px;display:flex;justify-content:space-between;align-items:center}
.searching small{display:block;color:#c9d2ff;margin-top:2px}
.pulse{width:10px;height:10px;border-radius:50%;background:#fff;animation:p 1s infinite alternate}
@keyframes p{from{opacity:.25}to{opacity:1}}
#scanBtn{width:100%;margin-top:16px;border:0;border-radius:16px;padding:16px;font-size:17px;font-weight:900;color:#fff;background:linear-gradient(90deg,#7c5cff,#b04dff)}
#scanBtn:disabled{opacity:.55}
#result{display:none;margin-top:16px;text-align:center;background:rgba(10,16,48,.85);border-radius:20px;padding:20px 14px}
.arrow{font-size:74px;line-height:1}.call{color:#2ee66b}.put{color:#ff4757}.wait{color:#ffd94d}
.dir{font-size:34px;font-weight:900;margin:6px 0}
.scores{font-size:16px;color:#e6eaff}.meta{font-size:12.5px;color:#aeb9e8;margin-top:8px;line-height:1.55}
.breakdown{text-align:left;margin-top:14px;font-size:13px}
.breakdown div{display:flex;justify-content:space-between;padding:7px 2px;border-top:1px solid rgba(255,255,255,.12)}
#countdown{font-size:20px;font-weight:900;margin-top:12px}
#error{display:none;margin-top:14px;background:#5c1530;border:1px solid #ff6b81;border-radius:14px;padding:14px;font-size:14px}
.panel{display:none;background:#10183f;border-radius:20px;padding:18px;line-height:1.65;font-size:14.5px}
.panel h2{margin-bottom:10px}.panel li{margin-left:18px}
.warn{font-size:12px;color:#aeb9e8;text-align:center;margin-top:14px;line-height:1.55}
.tabs{position:fixed;left:0;right:0;bottom:0;background:#0a1030;display:flex;justify-content:space-around;padding:12px 0 calc(12px + env(safe-area-inset-bottom));border-top:1px solid rgba(255,255,255,.12)}
.tab{background:none;border:0;color:#aeb9e8;font-size:13px;font-weight:700}.tab.on{color:#cdbfff}
.tab span{display:block;font-size:20px;margin-bottom:2px}
</style></head><body>
<div class="top"><div class="logo">✕ <span>Meta</span> Trading</div>
<div class="icons"><div class="icon">🔔</div><div class="icon">☀️</div></div></div>
<div class="row"><div class="connected"><span class="dot">●</span> Account connected</div>
<div class="ultra">⚛ Meta Ultra</div></div>

<section id="tab-signal">
<div class="card">
 <div class="assetrow">
  <select id="asset">__ASSET_OPTIONS__</select>
  <div class="expiries" id="expiries">
   <button class="exp" data-e="5">S5</button><button class="exp" data-e="8">S8</button>
   <button class="exp" data-e="12">S12</button><button class="exp on" data-e="60">1 MIN</button>
  </div>
 </div>
 <div class="atom"><svg width="170" height="130" viewBox="0 0 170 130">
  <g fill="none" stroke="#e9e4ff" stroke-width="1.6" opacity=".9">
   <ellipse cx="85" cy="65" rx="78" ry="27"/><ellipse cx="85" cy="65" rx="78" ry="27" transform="rotate(60 85 65)"/>
   <ellipse cx="85" cy="65" rx="78" ry="27" transform="rotate(120 85 65)"/></g>
  <circle cx="85" cy="65" r="10" fill="#fff"/><circle cx="55" cy="42" r="6" fill="#fff"/>
  <circle cx="118" cy="48" r="5" fill="#fff"/><circle cx="104" cy="94" r="6" fill="#fff"/>
 </svg></div>
 <h1 id="headline">Meta Scanner ready</h1><div class="sub" id="headlineSub">Diyaar — SCAN taabo</div>
 <div class="session"><span>◉ Session</span><b>Pacific · Sydney · New York</b></div>
 <div class="stages" id="stages"></div>
 <div class="searching"><div><b id="searchTitle">Ready — tap SCAN</b>
 <small id="searchSub">Diyaar — SCAN taabo, server data waa diyaar</small></div><div class="pulse"></div></div>
 <button id="scanBtn">▶ SCAN</button>
 <div id="error"></div>
 <div id="result"></div>
</div>
<p class="warn">⚠️ Signal 100% ma jiro — checkmark-yadu waa stage dhammaaday oo keliya,
guul ballanqaad ma aha. Qiimuhu waa suuqa dhabta ah; Pocket Option OTC wuu ka
duwanaan karaa. Marka hore <b>demo</b> ku tijaabi.</p>
</section>

<section id="tab-account" class="panel"><h2>Account</h2>
<p><span class="dot">●</span> Account connected &nbsp;•&nbsp; ⚛ Meta Ultra</p>
<p style="margin-top:10px">Bot: <b>@MohammedPocketSignalBot</b></p>
<p>Record-ka mini app-kan: <b id="record">0 WIN / 0 LOSS</b></p>
<div id="history" style="margin-top:12px;font-size:13px"></div>
<p style="margin-top:10px">Fiiro gaar ah: “Account connected” waa muuqaalka
screenshot-ka oo keliya — Pocket Option account-kaaga kuma xirna, lacag
automatic ahna lama geliyo. Trade-ka adigaa gacanta ku geliya.</p></section>

<section id="tab-help" class="panel"><h2>Help — sida scanner-ku u shaqeeyo</h2>
<ul>
<li>Asset dooro, S5/S8/S12/1 MIN dooro, <b>SCAN</b> taabo.</li>
<li>8 stage mid kasta xisaab dhab ah ayuu ku sameeyaa candle-yada suuqa
dhabta ah wuxuuna bixiyaa vote tiro leh: Wavelet, Kalman, PACF, GARCH(1,1),
CUSUM, MAD, EWMA, MTF.</li>
<li>Signal xoog leh = score <b>5+</b> iyo farqi <b>3+</b>. Inta kale =
<b>NO TRADE</b> — lacag ha gelin.</li>
<li>Qiimuhu haddii uusan dhaqaaqayn (range yar / candle isku mid ah) = <b>NO TRADE</b> — tusaale AED/CNY oo flat ah. Asset dhaqaaqaya dooro, 1 MIN-na waa ka fiican yahay S5.</li>
<li>Countdown-ka kadib WIN/LOSS/DRAW waxaa lagu hubiyaa qiimaha suuqa dhabta ah; entry = exit waa <b>DRAW (barbaro)</b>, LOSS ma aha;
OTC-ga broker-ku wuu ka duwanaan karaa.</li>
<li>Backend-ka bot-kii screenshot-ka lama koobi karo; kan waa engine-ka
bot-kaaga oo muuqaalkiisu la mid yahay. Guul ballanqaad ma aha — demo marka hore.</li>
</ul></section>

<nav class="tabs">
<button class="tab on" data-tab="signal"><span>⇄</span>Signal</button>
<button class="tab" data-tab="account"><span>👤</span>Account</button>
<button class="tab" data-tab="help"><span>?</span>Help</button></nav>

<script>
// Page must render even if telegram.org is slow/blocked: the Telegram
// script is deferred and only used for ready()/expand() when present.
function initTelegram(){ try { const tg = window.Telegram && window.Telegram.WebApp;
  if (tg) { tg.ready(); tg.expand(); } } catch(e) {} }
initTelegram(); window.addEventListener('load', initTelegram);
const STAGES = [["Wavelet","Multi-resolution decomposition"],["Kalman","State-space filter"],
["PACF","Partial autocorrelation"],["GARCH(1,1)","Conditional variance"],
["CUSUM","Regime change points"],["MAD","Robust noise estimate"],
["EWMA","Volatility weighting"],["MTF","Cross-scale coherence"]];
let expiry = 60, scanning = false;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const fmt = v => (Math.abs(v) >= 100 ? (+v).toFixed(2) : (+v).toFixed(6));
let history = [];
try { history = JSON.parse(localStorage.getItem('metaScannerHistory') || '[]'); } catch(e) { history = []; }
function renderHistory(){
  const w = history.filter(h => h.result === 'WIN').length;
  const l = history.filter(h => h.result === 'LOSS').length;
  const dr = history.filter(h => h.result === 'DRAW').length;
  document.getElementById('record').textContent = w + ' WIN / ' + l + ' LOSS / ' + dr + ' DRAW' +
    ((w + l) ? ' (' + Math.round(w * 100 / (w + l)) + '% win, DRAW lama tirin)' : '');
  document.getElementById('history').innerHTML = history.length
    ? '<b>WIN/LOSS history</b> (real-market check; OTC wuu ka duwanaan karaa)<br>' +
      history.slice(0, 15).map(h => `${h.result === 'WIN' ? '✅' : h.result === 'DRAW' ? '🤝' : '❌'} ${h.time} ${h.asset} ` +
        `${h.expiry === 60 ? '1 MIN' : 'S' + h.expiry} ${h.direction} ${fmt(h.entry)} → ${fmt(h.exit)}`).join('<br>')
    : 'History weli ma jiro — scan samee, countdown-ka kadib WIN/LOSS halkan ayuu ku kaydsamayaa.';
}
try { renderHistory(); } catch(e) {}
const stagesEl = document.getElementById('stages');
function drawStages(){ stagesEl.innerHTML = STAGES.map(s =>
 `<div class="stage"><span class="check">✓</span><div class="name">${s[0]}</div>
  <div class="desc">${s[1]}</div><div class="bar"><i></i></div></div>`).join(''); }
drawStages();
document.querySelectorAll('.exp').forEach(b => b.onclick = () => {
  document.querySelectorAll('.exp').forEach(x => x.classList.remove('on'));
  b.classList.add('on'); expiry = +b.dataset.e; });
document.querySelectorAll('.tab').forEach(b => b.onclick = () => {
  document.querySelectorAll('.tab').forEach(x => x.classList.remove('on'));
  b.classList.add('on');
  ['signal','account','help'].forEach(t =>
    document.getElementById('tab-'+t).style.display = t === b.dataset.tab ? 'block' : 'none');
});
async function scan(){
  if (scanning) return; scanning = true;
  const btn = document.getElementById('scanBtn'), err = document.getElementById('error'),
        res = document.getElementById('result'), asset = document.getElementById('asset').value;
  btn.disabled = true; btn.textContent = '⏳ SCANNING…';
  err.style.display = 'none'; res.style.display = 'none'; drawStages();
  document.getElementById('headline').textContent = 'Preparing your signal';
  document.getElementById('headlineSub').textContent = 'Analysis stages';
  document.getElementById('searchTitle').textContent = 'Searching for a suitable entry';
  document.getElementById('searchSub').textContent = 'Waiting for server data';
  const cards = [...stagesEl.children];
  const fetchP = fetch('/api/signal?asset=' + encodeURIComponent(asset) + '&expiry=' + expiry)
    .then(async r => { const j = await r.json(); if (!r.ok) throw new Error(j.error || ('HTTP ' + r.status)); return j; });
  try {
    for (let i = 0; i < cards.length; i++) {
      cards[i].classList.add('active'); await sleep(420);
      cards[i].classList.remove('active'); cards[i].classList.add('done');
    }
    const d = await fetchP;
    document.getElementById('searchTitle').textContent =
      d.direction === 'NO TRADE' ? 'NO TRADE — entry ma habboona' : 'Signal ready — ' + d.direction;
    document.getElementById('searchSub').textContent = d.timestamp + ' (Qatar)';
    showResult(d);
  } catch (e) {
    err.innerHTML = '⚠️ Live data lama helin: ' + e.message +
      '<br>Suuqa dhabta ahi wuu xidhnaan karaa. Mar kale <b>SCAN</b> taabo, ama asset kale dooro (crypto 24/7).';
    err.style.display = 'block';
    document.getElementById('searchTitle').textContent = 'Data lama helin';
    document.getElementById('searchSub').textContent = 'SCAN mar kale taabo';
  }
  btn.disabled = false; btn.textContent = '▶ SCAN AGAIN'; scanning = false;
}
function showResult(d){
  const res = document.getElementById('result');
  const isCall = d.direction === 'CALL', isPut = d.direction === 'PUT';
  const cls = isCall ? 'call' : isPut ? 'put' : 'wait';
  const arrow = isCall ? '⬆' : isPut ? '⬇' : '⏸';
  const label = isCall ? 'CALL / BUY' : isPut ? 'PUT / SELL' : 'NO TRADE — SUG';
  document.getElementById('headline').textContent =
    isCall || isPut ? 'Signal ready' : 'No suitable entry';
  res.innerHTML = `<div class="arrow ${cls}">${arrow}</div>
   <div class="dir ${cls}">${label}</div>
   <div class="scores">${d.asset} • ${d.expiry === 60 ? '1 MIN' : 'S' + d.expiry}<br>
   CALL <b>${d.call_score}</b> / PUT <b>${d.put_score}</b> — score ${d.score}, farqi ${d.margin}</div>
   ${d.reason ? `<div class="meta" style="color:#ffd94d">${d.reason}</div>` : ''}
   <div class="meta">Entry (real market): ${fmt(d.entry_price)}<br>${d.source} • ${d.timestamp} Qatar<br>
   Dhaqaaqa: range10 ${d.movement.range10_pct}% • sd ${d.movement.sd60_pct}%/min • candle isku mid ah: ${d.movement.unchanged_candles}<br>
   Strong = score 5+ &amp; farqi 3+, inta kale NO TRADE. Score-ku guul ballanqaad ma aha. OTC wuu ka duwanaan karaa.</div>
   <div class="breakdown">${d.stages.map(s =>
     `<div><span>${s.vote > 0 ? '🟢' : s.vote < 0 ? '🔴' : '⚪'} ${s.name}</span>
      <span>${s.value} • ${s.side} ${s.vote > 0 ? '+' + s.vote : s.vote}</span></div>`).join('')}</div>
   <div id="countdown"></div>`;
  res.style.display = 'block';
  res.scrollIntoView({behavior:'smooth'});
  if (isCall || isPut) countdown(d);
}
async function countdown(d){
  const el = document.getElementById('countdown');
  for (let s = d.expiry; s > 0; s--) { el.textContent = '⏳ ' + s + 's'; await sleep(1000); }
  el.textContent = '⏳ WIN/LOSS waa la hubinayaa (real market)…';
  try {
    const r = await fetch('/api/price?asset=' + encodeURIComponent(d.asset));
    const j = await r.json(); if (!r.ok) throw new Error(j.error || ('HTTP ' + r.status));
    const result = j.price === d.entry_price ? 'DRAW'
      : (d.direction === 'CALL' ? j.price > d.entry_price : j.price < d.entry_price) ? 'WIN' : 'LOSS';
    history.unshift({time: new Date().toLocaleTimeString(), asset: d.asset, expiry: d.expiry,
      direction: d.direction, entry: d.entry_price, exit: j.price, result: result});
    history = history.slice(0, 50);
    try { localStorage.setItem('metaScannerHistory', JSON.stringify(history)); } catch(e) {}
    renderHistory();
    el.innerHTML = (result === 'WIN' ? '✅ WIN' : result === 'DRAW' ? '🤝 DRAW (barbaro)' : '❌ LOSS') +
      ' — entry ' + fmt(d.entry_price) + ' → exit ' + fmt(j.price) +
      '<br><small>Real-market check; OTC wuu ka duwanaan karaa. DRAW record-ka WIN/LOSS lama tiriyo.</small>';
  } catch (e) { el.textContent = '⚠️ WIN/LOSS lama hubin karin: ' + e.message; }
}
document.getElementById('scanBtn').onclick = scan;
</script></body></html>
"""

def mini_app_html():
    options = "".join(
        f'<option value="{a}"{" selected" if a == "BTC/USD OTC" else ""}>{a}</option>'
        for a in ASSETS)
    return MINI_APP_HTML.replace("__ASSET_OPTIONS__", options)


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
               "🟣 META SCANNER: /meta (mini app, 8 stages, default BTC 1 MIN)\n"
               "📸 Sawir chart ii soo dir — scanner-ku wuxuu kuu sheegayaa Resistance / Support / Rejection / Breakout (1 MIN)\nAsset kale: /assets\nSignal xoog leh raadi (28 asset): /scan\nMartingale calculator: /martingale"),
         reply_markup=reply_kb(s["asset"]))
    meta_menu(chat)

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


# ---------- /scan: strongest setups across all assets, in numbers ----------
def scan(chat):
    """Rank every asset by score so Mohammed sees strong vs weak numerically.
    Strong = agree>=5 and margin>=3 (same filter as signal())."""
    from concurrent.futures import ThreadPoolExecutor
    call("sendMessage", chat_id=chat,
         text=f"🔎 {len(ASSETS)} asset ayaan scan-gareynayaa... 10-20 ilbiriqsi sug.")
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
        strong = agree >= 5 and margin >= 3 and not r["movement60"]["flat"]
        lines.append(
            f"{'🟢 <b>XOOG LEH</b>' if strong else '⚪ daciif/flat'} "
            f"{'CALL ⬆️' if r['up'] else 'PUT ⬇️'} <b>{asset}</b> — "
            f"CALL {r['call_score']} / PUT {r['put_score']} "
            f"(score {agree}, farqi {margin})")
    strong_n = sum(1 for a, m, _, r in rows if a >= 5 and m >= 3 and not r["movement60"]["flat"])
    lines += ["", f"{len(ASSETS)} asset: <b>{strong_n} xoog leh</b>, "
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
    if exit_price == entry:
        outcome = "draw"          # barbaro: never counted as LOSS
    elif (exit_price > entry) if up else (exit_price < entry):
        outcome = "win"
    else:
        outcome = "loss"
    rec = record.setdefault(chat, {"win": 0, "loss": 0, "draw": 0})
    rec[outcome] = rec.get(outcome, 0) + 1
    total = rec["win"] + rec["loss"]
    rate = f" ({rec['win']*100//total}% win rate)" if total else ""
    label = {"win": "✅ <b>WIN</b>", "loss": "❌ <b>LOSS</b>",
             "draw": "🤝 <b>DRAW (barbaro)</b>"}[outcome]
    call("sendMessage", chat_id=chat, parse_mode="HTML",
         text=(f"{label} — {asset} "
               f"({'CALL ⬆️' if up else 'PUT ⬇️'}, {expiry_label(expiry)})\n"
               f"Entry: {entry:.6f}  →  Exit: {exit_price:.6f}\n"
               f"Record-kaaga: {rec['win']} WIN / {rec['loss']} LOSS / "
               f"{rec.get('draw', 0)} DRAW{rate}\n"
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
    gate = movement_gate(result["closes"], expiry)
    if gate["flat"]:
        call("sendMessage", chat_id=chat, parse_mode="HTML",
             text=(f"⚪ <b>NO TRADE</b>\n{expiry_label(expiry)} 🔴 {asset} • {now}\n"
                   "Qiimuhu ma dhaqaaqayo — "
                   f"range10 {gate['range10_pct']:.4f}%, sd {gate['sd60_pct']:.4f}%/min, "
                   f"{gate['unchanged_candles']} candle oo isku mid ah. "
                   "Asset dhaqaaqaya dooro (/assets, tusaale BTC) ama 1 MIN sug.\n\n"
                   f"{breakdown}"),
             reply_markup=reply_kb(asset))
        return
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

# ---------- 📸 SCANNER SAWIR (v6.4, 2026-12-16) ----------
# Mohammed sends a chart screenshot; bot finds green/red candles in the
# image, marks Resistance (saqafka) + Support (dhulka), and classifies the
# last candle for 1 MIN: REJECTION / BREAKOUT / AT RESISTANCE /
# AT SUPPORT / BARTAMAHA (NO TRADE). This is image reading, not a live
# feed: it can only see what the screenshot shows, so it is approximate
# and never a guaranteed signal. Demo first.
def _is_green(r, g, b):
    return g > 110 and g > r + 45 and g > b + 25

def _is_red(r, g, b):
    return r > 140 and r > g + 55 and r > b + 35

def scan_image(img_bytes):
    """Return (annotated_png_bytes, caption_html, label). Raises ValueError
    with a Somali explanation when no candles are found."""
    ensure_pillow()
    from PIL import Image, ImageDraw, ImageFont
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    W, H = img.size
    # Full phone screenshot: chart is roughly the upper-middle band and the
    # price labels sit on the right. Cropped chart: use the whole image.
    if H / max(W, 1) > 1.6:
        x0, x1, y0, y1 = 0, int(W * 0.84), int(H * 0.26), int(H * 0.475)
    else:
        x0, x1, y0, y1 = 0, W, 0, H
    crop = img.crop((x0, y0, x1, y1))
    scale = 720 / crop.width
    small = crop.resize((720, max(50, int(crop.height * scale))))
    sw, sh = small.size
    px = small.load()
    bad_rows = set()
    for y in range(sh):  # wide solid UI bars are not candles
        n = sum(1 for x in range(0, sw, 3)
                if _is_green(*px[x, y]) or _is_red(*px[x, y]))
        if n > sw / 3 * 0.35:
            bad_rows.add(y)
    NB = 48
    bins = []
    for i in range(NB):
        bx0, bx1 = i * sw // NB, (i + 1) * sw // NB
        greens, reds = [], []
        for x in range(bx0, bx1):
            for y in range(sh):
                if y in bad_rows:
                    continue
                r, g, b = px[x, y]
                if _is_green(r, g, b):
                    greens.append(y)
                elif _is_red(r, g, b):
                    reds.append(y)
        ys = greens + reds
        if len(ys) < 12:
            bins.append(None)
        else:
            bins.append({"hi": min(ys), "lo": max(ys),
                         "green": len(greens), "red": len(reds),
                         "mid": (min(ys) + max(ys)) / 2})
    filled = [b for b in bins if b]
    if len(filled) < 10:
        raise ValueError("candle-yo cagaar/casaan ah sawirka kama helin")
    top = min(b["hi"] for b in filled)
    bottom = max(b["lo"] for b in filled)
    rng = max(bottom - top, 1)
    # current candle = last filled bins; prior structure = the rest
    last_idx = max(i for i, b in enumerate(bins) if b)
    cur = [bins[i] for i in range(max(0, last_idx - 2), last_idx + 1) if bins[i]]
    prior = [(i, bins[i]) for i in range(0, max(0, last_idx - 2)) if bins[i]]
    if len(prior) < 8:
        raise ValueError("candle-yo ku filan ma muuqdaan, screenshot weyn soo dir")
    # swing highs / lows in prior structure (local extremes, window +-2)
    seq = [b for _, b in prior]
    peaks, troughs = [], []
    for i, b in enumerate(seq):
        win = seq[max(0, i - 2):i + 3]
        if b["hi"] < min(w["hi"] for j, w in enumerate(win)
                         if max(0, i - 2) + j != i) - 0.01 * rng:
            peaks.append(b["hi"])
        if b["lo"] > max(w["lo"] for j, w in enumerate(win)
                         if max(0, i - 2) + j != i) + 0.01 * rng:
            troughs.append(b["lo"])
    def cluster(points, want_top):
        """Cluster swing points; return (y, touches) of best level."""
        if not points:
            return (top if want_top else bottom), 1
        tol = 0.055 * rng
        best = None
        for p in points:
            grp = [q for q in points if abs(q - p) <= tol]
            score = (len(grp), -p if want_top else p)
            if best is None or score > best[0]:
                best = (score, sum(grp) / len(grp), len(grp))
        return best[1], best[2]
    res_y, res_touch = cluster(peaks, True)
    sup_y, sup_touch = cluster(troughs, False)
    if sup_y - res_y < 0.25 * rng:  # levels too close: fall back to extremes
        res_y, sup_y = top, bottom
    cur_hi = min(b["hi"] for b in cur)
    cur_lo = max(b["lo"] for b in cur)
    recent = [bins[i] for i in range(max(0, last_idx - 5), last_idx + 1)
              if bins[i]]
    recent_hi = min(b["hi"] for b in recent)
    recent_lo = max(b["lo"] for b in recent)
    green_n = sum(b["green"] for b in cur)
    red_n = sum(b["red"] for b in cur)
    is_green = green_n >= red_n
    # close estimate: green candle closes near its high, red near its low
    close_y = cur_hi + (0.15 if is_green else 0.85) * (cur_lo - cur_hi)
    dist_r = (close_y - res_y) / rng   # >0 means below resistance
    dist_s = (sup_y - close_y) / rng   # >0 means above support
    upper_wick = (close_y - cur_hi) / rng
    lower_wick = (cur_lo - close_y) / rng
    if close_y < res_y - 0.03 * rng and is_green:
        label, bias = "🚀 BREAKOUT KOR", "CALL / BUY ⬆️ (sug candle-ku inuu ka sarreeyo ku xirmo)"
    elif close_y > sup_y + 0.03 * rng and not is_green:
        label, bias = "🚀 BREAKOUT HOOS", "PUT / SELL ⬇️ (sug candle-ku inuu ka hooseeyo ku xirmo)"
    elif recent_hi <= res_y + 0.05 * rng and 0.06 < dist_r < 0.40 and dist_r < dist_s and (not is_green or upper_wick > 0.10):
        label, bias = "🔴 REJECTION — RESISTANCE", "PUT / SELL ⬇️ bias (saqafka ayaa diiday)"
    elif recent_lo >= sup_y - 0.05 * rng and 0.06 < dist_s < 0.40 and dist_s < dist_r and (is_green or lower_wick > 0.10):
        label, bias = "🟢 REJECTION — SUPPORT", "CALL / BUY ⬆️ bias (dhulka ayaa soo tuuray)"
    elif dist_r < 0.12:
        label, bias = "🔴 RESISTANCE AGTEEDA", "SUG — BUY halkan waa khatar, rejection ama breakout sug"
    elif dist_s < 0.12:
        label, bias = "🟢 SUPPORT AGTEEDA", "SUG — SELL halkan waa khatar, rejection ama breakout sug"
    else:
        label, bias = "⚪ BARTAMAHA — NO TRADE", "SUG — qiimuhu saqaf iyo dhul midna ma taaban"
    # big simple action so Mohammed can tell them apart at a glance:
    # BUY = green arrow UP, SELL = red arrow DOWN, SUG = yellow pause.
    if label.startswith("🚀 BREAKOUT KOR") or "REJECTION — SUPPORT" in label:
        action, action_color = "BUY", (40, 220, 120)
    elif label.startswith("🚀 BREAKOUT HOOS") or "REJECTION — RESISTANCE" in label:
        action, action_color = "SELL", (255, 60, 60)
    else:
        action, action_color = "SUG", (255, 210, 80)
    # ---- annotate: header strip + lines on the original screenshot ----
    def font(size):
        try:
            return ImageFont.load_default(size=size)
        except TypeError:
            return ImageFont.load_default()
    header = max(210, int(W * 0.27))
    out = Image.new("RGB", (W, H + header), (13, 20, 38))
    out.paste(img, (0, header))
    d = ImageDraw.Draw(out)
    d.text((24, 18), "SCANNER SAWIR - 1 MIN", font=font(int(W * 0.052)),
           fill=(255, 210, 80))
    d.text((24, 18 + int(W * 0.075)), label.encode("ascii", "ignore").decode().strip(" -"), font=font(int(W * 0.058)),
           fill=(255, 255, 255))
    # big arrow on the right of the header
    ax = int(W * 0.80)          # arrow centre x
    atop, abot = int(header * 0.06), int(header * 0.62)
    aw = int(W * 0.085)         # half width of arrow head
    sw_ = int(W * 0.038)        # half width of shaft
    amid = (atop + abot) // 2
    if action == "BUY":         # green arrow pointing UP
        d.polygon([(ax, atop), (ax + aw, amid), (ax + sw_, amid),
                   (ax + sw_, abot), (ax - sw_, abot), (ax - sw_, amid),
                   (ax - aw, amid)], fill=action_color,
                  outline=(255, 255, 255), width=5)
    elif action == "SELL":      # red arrow pointing DOWN
        d.polygon([(ax, abot), (ax + aw, amid), (ax + sw_, amid),
                   (ax + sw_, atop), (ax - sw_, atop), (ax - sw_, amid),
                   (ax - aw, amid)], fill=action_color,
                  outline=(255, 255, 255), width=5)
    else:                       # SUG: yellow pause bars, no arrow
        bw = int(W * 0.035)
        for bx in (ax - bw - 12, ax + 12):
            d.rounded_rectangle([bx, atop + 10, bx + bw, abot - 10],
                                radius=12, fill=action_color,
                                outline=(255, 255, 255), width=4)
    af = font(int(W * 0.075))
    abb = d.textbbox((0, 0), action, font=af)
    d.text((ax - (abb[2] - abb[0]) / 2, abot + 8), action, font=af,
           fill=action_color, stroke_width=2, stroke_fill=(0, 0, 0))
    def map_y(sy):  # small-crop y -> output y
        return header + y0 + sy / scale
    for sy, color, text in ((res_y, (255, 60, 60), "RESISTANCE  SAQAF"),
                            (sup_y, (40, 220, 120), "SUPPORT  DHUL")):
        yy = map_y(sy)
        for x in range(0, x1 - 30, 46):
            d.line([(x, yy), (x + 28, yy)], fill=color, width=max(4, W // 180))
        f = font(int(W * 0.040))
        bb = d.textbbox((18, yy - int(W * 0.055)), text, font=f)
        d.rounded_rectangle([bb[0] - 12, bb[1] - 8, bb[2] + 12, bb[3] + 8],
                            radius=16, fill=(0, 0, 0), outline=color, width=4)
        d.text((18, yy - int(W * 0.055)), text, font=f, fill=color)
    # circle the current candle
    cx = x0 + (last_idx + 0.5) * (x1 - x0) / NB
    cy = map_y((cur_hi + cur_lo) / 2)
    rad = max(45, int(W * 0.075))
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad],
              outline=(255, 210, 80), width=max(5, W // 160))
    if action in ("BUY", "SELL"):
        ay = cy - rad - int(W * 0.02) if action == "BUY" else cy + rad + int(W * 0.02)
        ah = int(W * 0.09)
        tip = ay - ah if action == "BUY" else ay + ah
        d.polygon([(cx, tip), (cx + int(W * 0.045), ay),
                   (cx - int(W * 0.045), ay)], fill=action_color,
                  outline=(255, 255, 255), width=4)
    buf = io.BytesIO()
    out.save(buf, "PNG")
    action_line = {"BUY": "🟢⬆️ <b>BUY / CALL</b>",
                   "SELL": "🔴⬇️ <b>SELL / PUT</b>",
                   "SUG": "🟡⏸ <b>SUG — waxba ha gelin</b>"}[action]
    caption = (
        f"📸 <b>SCANNER SAWIR — 1 MIN</b>\n{action_line}\n"
        f"<b>{label}</b>\n"
        f"Bias: <b>{bias}</b>\n\n"
        f"🔴 Resistance (saqafka): taabasho <b>{res_touch}</b> jeer • "
        f"qiimuhu wuxuu ka fog yahay <b>{abs(dist_r) * 100:.0f}%</b>\n"
        f"🟢 Support (dhulka): taabasho <b>{sup_touch}</b> jeer • "
        f"qiimuhu wuxuu ka fog yahay <b>{abs(dist_s) * 100:.0f}%</b>\n"
        f"Candle-ka ugu dambeeya: {'🟢 cagaar' if is_green else '🔴 casaan'}\n\n"
        "⚠️ Scanner-ku sawirkaaga oo keliya ayuu akhriyaa — waa qiyaas, "
        "signal 100% ma aha. Marka hore demo ku tijaabi. "
        "Sawir kale soo dir mar kasta oo aad rabto scan cusub.")
    return buf.getvalue(), caption, label

def scan_photo(chat, photo_sizes):
    """Download the largest photo Mohammed sent, scan it, reply annotated."""
    call("sendMessage", chat_id=chat,
         text="📸 Sawirka waan helay — scanner-ku wuu shaqeynayaa, sug...")
    try:
        file_id = photo_sizes[-1]["file_id"]
        info = call("getFile", file_id=file_id)
        path = info["result"]["file_path"]
        req = urllib.request.Request(
            f"https://api.telegram.org/file/bot{TOKEN}/{path}",
            headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=35) as r:
            data = r.read()
        png, caption, _label = scan_image(data)
        send_photo(chat, png, caption)
        call("sendMessage", chat_id=chat,
             text="Sawir kale soo dir si aad scan cusub u hesho, ama hoos "
                  "ka dooro signal-ka caadiga ah 👇",
             reply_markup=reply_kb(
                 state.setdefault(chat, {"asset": "AUD/USD OTC"})["asset"]))
    except ValueError as e:
        call("sendMessage", chat_id=chat, parse_mode="HTML",
             text=(f"⚠️ Scanner-ku sawirkan ma akhrin karin: {e}.\n"
                   "Screenshot cad soo dir oo muujinaya: magaca asset-ka, "
                   "candle-yada oo dhan, iyo qiimaha dhinaca midig."),
             reply_markup=reply_kb(
                 state.setdefault(chat, {"asset": "AUD/USD OTC"})["asset"]))
    except Exception as e:
        call("sendMessage", chat_id=chat,
             text=f"⚠️ Scanner error: {e}\nMar kale sawirka soo dir.",
             reply_markup=reply_kb(
                 state.setdefault(chat, {"asset": "AUD/USD OTC"})["asset"]))

def scanner_help(chat):
    call("sendMessage", chat_id=chat, parse_mode="HTML",
         text=("📸 <b>SCANNER SAWIR — 1 MIN</b>\n\n"
               "1. Pocket Option ka qaad screenshot chart-ka (M1)\n"
               "2. Sawirka halkan ii soo dir 📎\n"
               "3. Scanner-ku wuxuu kuu soo celinayaa sawir calaamadaysan:\n"
               "   🔴 Resistance (saqafka)\n"
               "   🟢 Support (dhulka)\n"
               "   🚀 Breakout / 🔴🟢 Rejection / ⚪ NO TRADE\n"
               "   + bias-ka 1 MIN (CALL, PUT ama SUG)\n\n"
               "⚠️ Waa akhris sawir — qiyaas, 100% ma aha. Demo marka hore."),
         reply_markup=reply_kb(
             state.setdefault(chat, {"asset": "AUD/USD OTC"})["asset"]))


def handle(update):
    if "message" in update:
        chat = update["message"]["chat"]["id"]
        if update["message"].get("photo"):
            threading.Thread(target=scan_photo,
                             args=(chat, update["message"]["photo"]),
                             daemon=True).start()
            return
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
        elif text.startswith("🟣") or text in ("/meta", "meta"):
            meta_menu(chat)
        elif text.startswith("📸") or text in ("/scanner", "scanner"):
            scanner_help(chat)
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
    """HTTP server: / health, /app Telegram Mini App, /api/signal and
    /api/price JSON for the mini app. Stdlib only."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype):
            data = body.encode() if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control",
                                 "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
            self.end_headers()
            self.wfile.write(data)
        def _json(self, code, obj):
            self._send(code, json.dumps(obj), "application/json; charset=utf-8")
        def do_GET(self):
            try:
                parsed = urllib.parse.urlparse(self.path)
                q = {k: v[0] for k, v in
                     urllib.parse.parse_qs(parsed.query).items()}
                if parsed.path in ("/", "/health"):
                    self._send(200, "Pocket Option Signal Bot v6.5.4 is running",
                               "text/plain; charset=utf-8")
                elif parsed.path == "/app":
                    self._send(200, mini_app_html(),
                               "text/html; charset=utf-8")
                elif parsed.path == "/api/signal":
                    asset = q.get("asset", "BTC/USD OTC")
                    try:
                        expiry = int(q.get("expiry", "60"))
                    except ValueError:
                        expiry = -1
                    if asset not in ASSETS:
                        self._json(400, {"error": f"unknown asset: {asset}"})
                    elif expiry not in (5, 8, 12, 60):
                        self._json(400, {"error": "expiry must be 5, 8, 12 or 60"})
                    else:
                        try:
                            result = meta_analyse(asset, expiry)
                            self._json(200, result)
                        except Exception as e:
                            self._json(502, {"error": str(e)})
                elif parsed.path == "/api/price":
                    asset = q.get("asset", "")
                    if asset not in ASSETS:
                        self._json(400, {"error": f"unknown asset: {asset}"})
                    else:
                        try:
                            self._json(200, {"asset": asset,
                                             "price": _round_price(latest_price(asset)),
                                             "timestamp": datetime.now(QATAR).strftime("%Y-%m-%d %H:%M:%S")})
                        except Exception as e:
                            self._json(502, {"error": str(e)})
                else:
                    self._json(404, {"error": "not found"})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:
                try:
                    self._json(500, {"error": str(e)})
                except Exception:
                    pass
        def log_message(self, *a):
            pass
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))),
                        H).serve_forever()

if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN first (from @BotFather).")
    if os.environ.get("PORT"):
        threading.Thread(target=health_server, daemon=True).start()
    print("Bot v6.5.4 running (signal bot + photo scanner + Meta mini app).")
    threading.Thread(target=ensure_pillow, daemon=True).start()
    offset = 0
    while True:
        try:
            for u in call("getUpdates", offset=offset, timeout=30).get("result", []):
                offset = u["update_id"] + 1
                handle(u)
        except Exception as e:
            print("retry:", e); time.sleep(3)
