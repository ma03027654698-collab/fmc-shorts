"""Daily VIP result video for FOREX MARKET CONQUER.

Usage:
  python3 vip_daily.py posts.json "15 Dec 2026" out.mp4

posts.json: [{"ts": ms, "msg_id": int, "txt": str, "photo": path|null,
              "reply_to": int, "edited": bool}, ...]  (already filtered to the day)

Shows the owner's real VIP posts exactly as posted (text + screenshots) in a
Telegram-style feed, with impacts on result posts, then a summary and end card.
Nothing is invented: totals are shown only when they can be computed safely.
"""
import json, os, re, subprocess, sys, tempfile, unicodedata
from datetime import datetime, timezone, timedelta
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nicemusic  # noqa: E402

W, H, FPS = 1080, 1920, 30
PKT = timezone(timedelta(hours=5))
FD = "/usr/share/fonts/truetype/google-fonts/"
F = lambda s, n: ImageFont.truetype(FD + "Poppins-" + s + ".ttf", n)
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
ARAB_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
MATH_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuMathTeXGyre.ttf"  # styled 𝗯𝗼𝗹𝗱 letters
LOGO = os.path.join(HERE, "logo.png")

BG = (14, 22, 33); BUBBLE = (24, 37, 51); TXT = (236, 240, 244); MUTED = (125, 140, 156)
GOLD = (245, 196, 66); GREEN = (46, 204, 113); TG = (34, 158, 217); RED = (231, 76, 60)

RESULT_RE = re.compile(r"(tp\s*\d*\s*(hit|done|achieved|smash|complete)|target\s*(hit|done|achieved|complete)|"
                       r"\+\s*\d+\s*pips?|\d+\s*pips?\s*(profit|running|secured|done)|profit|✅|💰|🔥.*pips|book(ed)?\s*profit|sl\s*hit)",
                       re.I)
SIGNAL_RE = re.compile(r"(buy|sell)\b.*?(\d{3,5}(\.\d+)?)", re.I | re.S)
PIPS_RE = re.compile(r"([+-])\s*(\d{1,4})\s*pips?", re.I)


# ---------------- text with emoji / Urdu fallback ----------------
def _is_emoji(ch):
    o = ord(ch)
    return (0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF or 0x2B00 <= o <= 0x2BFF or
            0x2300 <= o <= 0x23FF or o in (0x00A9, 0x00AE, 0x203C, 0x2049, 0x3030))

def _is_sym(ch):
    o = ord(ch)
    return 0x2190 <= o <= 0x21FF or 0x2200 <= o <= 0x22FF or 0x25A0 <= o <= 0x25FF

def _is_math(ch):
    return 0x1D400 <= ord(ch) <= 0x1D7FF

def _is_arab(ch):
    o = ord(ch)
    return 0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF

_ef = None
def _emoji_img(ch, size):
    global _ef
    if _ef is None:
        _ef = ImageFont.truetype(EMOJI_FONT, 109)
    im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
    try:
        ImageDraw.Draw(im).text((0, 0), ch, font=_ef, embedded_color=True)
    except Exception:
        return None
    bb = im.getbbox()
    if not bb:
        return None
    im = im.crop(bb)
    s = size / 109 * 1.05
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)

def _runs(s):
    """split into (kind, text) runs: 'e' emoji char, 'a' arabic run, 'l' latin run"""
    out = []
    for ch in s:
        if ch in ("️", "‍"):
            continue
        k = "e" if _is_emoji(ch) else ("a" if _is_arab(ch) else ("d" if _is_sym(ch) else ("m" if _is_math(ch) else "l")))
        if k != "e" and out and out[-1][0] == k:
            out[-1][1] += ch
        elif k == "a" and out and out[-1][0] == "l" and not out[-1][1].strip() and len(out) > 1 and out[-2][0] == "a":
            out[-1] = ["a", out[-1][1] + ch]
        else:
            out.append([k, ch])
    return out

class TextR:
    def __init__(self, size, style="Regular"):
        self.size = size
        self.f = F(style, size)
        self.fa = ImageFont.truetype(ARAB_FONT, int(size * 0.95))
        self.raqm = features.check("raqm")
        self.fm = ImageFont.truetype(MATH_FONT, int(size * 0.85))

    def width(self, s):
        w = 0
        for k, t in _runs(s):
            if k == "e":
                w += int(self.size * 1.15)
            elif k == "d":
                w += self.fa.getlength(t)
            elif k == "m":
                w += self.fm.getlength(t)
            elif k == "a":
                w += self.fa.getlength(t, direction="rtl") if self.raqm else self.fa.getlength(t)
            else:
                w += self.f.getlength(t)
        return w

    def draw(self, img, xy, s, fill):
        x, y = xy
        d = ImageDraw.Draw(img)
        for k, t in _runs(s):
            if k == "e":
                e = _emoji_img(t, self.size)
                if e is not None:
                    img.alpha_composite(e, (int(x), int(y + self.size * 0.18)))
                elif t.strip("\ufe0f"):  # no colour glyph (e.g. ✓): draw it as a plain symbol
                    d.text((x + int(self.size * 0.1), y + 4), t.strip("\ufe0f"), font=self.fa, fill=fill)
                x += int(self.size * 1.15)
            elif k == "d":
                d.text((x, y + 4), t, font=self.fa, fill=fill)
                x += self.fa.getlength(t)
            elif k == "m":
                d.text((x, y + 6), t, font=self.fm, fill=fill)
                x += self.fm.getlength(t)
            elif k == "a":
                kw = {"direction": "rtl"} if self.raqm else {}
                d.text((x, y + 4), t, font=self.fa, fill=fill, **kw)
                x += self.fa.getlength(t, **kw)
            else:
                d.text((x, y), t, font=self.f, fill=fill)
                x += self.f.getlength(t)

    def wrap(self, text, maxw):
        lines = []
        for para in text.split("\n"):
            if not para.strip():
                lines.append("")
                continue
            cur = ""
            for word in para.split(" "):
                cand = (cur + " " + word) if cur else word
                if self.width(cand) <= maxw:
                    cur = cand
                else:
                    if cur:
                        lines.append(cur)
                    while self.width(word) > maxw and len(word) > 1:  # very long token
                        k = len(word)
                        while k > 1 and self.width(word[:k]) > maxw:
                            k -= 1
                        lines.append(word[:k]); word = word[k:]
                    cur = word
            lines.append(cur)
        while lines and lines[-1] == "":
            lines.pop()
        return lines


# ---------------- helpers ----------------
def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def rounded_mask(size, r):
    m = Image.new("L", size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], r, fill=255); return m

def logo_img(size):
    if os.path.exists(LOGO):
        im = Image.open(LOGO).convert("RGBA").resize((size, size), Image.LANCZOS)
    else:
        im = Image.new("RGBA", (size, size), GOLD + (255,))
    m = Image.new("L", (size, size), 0); ImageDraw.Draw(m).ellipse([0, 0, size - 1, size - 1], fill=255)
    im.putalpha(m); return im

TP_RE = re.compile(r"(tp\s*\d*\s*(hit|done|achieved|smash|complete)|target\s*(hit|done|achieved|complete)|book(ed)?\s*profit)", re.I)
SL_RE = re.compile(r"(sl\s*hit|stop\s*loss\s*hit|stopped\s*out|sl\s*touched|hit\s*sl|-\s*\d+\s*pips?)", re.I)
RUN_RE = re.compile(r"(running|floating|live\s*profit|in\s*profit)", re.I)

def kind(p):
    if p.get("kind"):
        return p["kind"]
    t = p.get("txt") or ""
    if SL_RE.search(t): return "sl"
    if TP_RE.search(t): return "tp"
    if RUN_RE.search(t): return "run"
    if is_signal(t): return "sig"
    if RESULT_RE.search(t): return "tp" if "+" in t else "upd"
    return "photo" if p.get("photo") else "upd"

def is_result(txt):
    return bool(txt and (RESULT_RE.search(txt) or SL_RE.search(txt) or RUN_RE.search(txt)))

def is_signal(txt):
    if not txt:
        return False
    t = txt.lower()
    return bool(SIGNAL_RE.search(txt)) and ("sl" in t or "stop" in t) and ("tp" in t or "target" in t)


# ---------------- bubble rendering ----------------
BW = 900           # bubble width
PAD = 26
TR = TextR(38)
TIME_F = F("Regular", 26)

def make_bubble(p):
    inner = BW - 2 * PAD
    parts = []
    hgt = 0
    photo = None
    if p.get("photo") and os.path.exists(p["photo"]):
        ph = Image.open(p["photo"]).convert("RGB")
        s = BW / ph.width
        nh = int(ph.height * s)
        if nh > 1150:
            s = 1150 / ph.height; nh = 1150
        photo = ph.resize((int(ph.width * s), nh), Image.LANCZOS)
        hgt += nh
    q = p.get("quote") or ""
    qh = 0
    if q:
        qh = 112
        hgt += qh + 16
    lines = TR.wrap(p.get("txt") or "", inner) if p.get("txt") else []
    lh = int(TR.size * 1.42)
    text_h = (len(lines) * lh + PAD + 8) if lines else 0
    hgt += text_h + 52
    b = Image.new("RGBA", (BW, hgt), (0, 0, 0, 0))
    base = Image.new("RGBA", (BW, hgt), BUBBLE + (255,))
    y = 0
    if q:
        dq = ImageDraw.Draw(base)
        dq.rounded_rectangle([PAD - 6, 16, BW - PAD + 6, 16 + qh], 14, fill=(32, 52, 72))
        dq.rectangle([PAD - 6, 16, PAD, 16 + qh], fill=TG)
        dq.text((PAD + 18, 26), "FOREX MARKET CONQUER(VIP)", font=F("Medium", 28), fill=(110, 180, 240))
        qq = q
        qf = TextR(28)
        while qf.width(qq) > BW - 2 * PAD - 40 and len(qq) > 3:
            qq = qq[:-2]
        if qq != q:
            qq = qq.rstrip() + "…"
        qf.draw(base, (PAD + 18, 66), qq, (200, 210, 220))
        y = qh + 16
    if photo is not None:
        base.paste(photo, ((BW - photo.width) // 2, y)); y += photo.height
    if lines:
        y += PAD
        for ln in lines:
            TR.draw(base, (PAD, y), ln, TXT); y += lh
    tm = datetime.fromtimestamp(p["ts"] / 1000, PKT).strftime("%I:%M %p").lstrip("0")
    d = ImageDraw.Draw(base)
    label = ("edited  " if p.get("edited") else "") + ("" if p.get("notime") else tm)
    d.text((BW - PAD - TIME_F.getlength(label), hgt - 44), label, font=TIME_F, fill=MUTED)
    b.paste(base, (0, 0), rounded_mask((BW, hgt), 30))
    return b


# ---------------- scenes ----------------
def header(img, date_label, cnt):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 190], fill=(23, 33, 43))
    img.alpha_composite(logo_img(110), (34, 40))
    d.text((166, 44), "FOREX MARKET CONQUER", font=F("Bold", 42), fill=TXT)
    d.text((166, 102), "VIP Channel  •  " + date_label, font=F("Medium", 32), fill=GOLD)
    d.rectangle([0, 190, W, 196], fill=GOLD)
    f = F("Medium", 28)
    items = [("Signals", cnt["sig"], TXT), ("TP", cnt["tp"], GREEN), ("SL", cnt["sl"], RED), ("Running", cnt["run"], GOLD)]
    parts = [(f"{a} {n}", c) for a, n, c in items]
    gap = 34
    tw = sum(f.getlength(t) for t, _ in parts) + gap * (len(parts) - 1) + 50
    x = (W - tw) / 2
    d.rounded_rectangle([x, 214, x + tw, 266], 26, fill=(10, 16, 24, 230))
    x += 25
    for t, c in parts:
        d.text((x, 222), t, font=f, fill=c); x += f.getlength(t) + gap

def intro_frame(t, date_label):
    img = Image.new("RGBA", (W, H), BG + (255,))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([W / 2 - 380, 520, W / 2 + 380, 1280], fill=GOLD + (70,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(120)))
    a = ease(t / 0.6)
    lg = logo_img(int(330 * (0.85 + 0.15 * a)))
    img.alpha_composite(lg, ((W - lg.width) // 2, 640 - lg.height // 2 + 80))
    d = ImageDraw.Draw(img)
    def ctext(y, s, f, c):
        d.text(((W - f.getlength(s)) / 2, y), s, font=f, fill=c)
    if t > 0.4:
        ctext(1010, "TODAY'S VIP RESULT", F("Bold", 84), GOLD)
    if t > 0.8:
        ctext(1120, "XAUUSD  •  GOLD", F("Medium", 48), TXT)
        ctext(1190, date_label, F("Regular", 40), MUTED)
    if t > 1.3:
        ctext(1500, "Real posts from our VIP channel", F("Regular", 36), MUTED)
    return img

def summary_frame(t, date_label, cnt, res_lines, total):
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    img.alpha_composite(logo_img(150), ((W - 150) // 2, 120))
    def ctext(y, s, f, c):
        d.text(((W - f.getlength(s)) / 2, y), s, font=f, fill=c)
    ctext(300, "TODAY'S VIP SUMMARY", F("Bold", 68), GOLD)
    ctext(390, date_label, F("Medium", 36), MUTED)
    y = 480
    d.rounded_rectangle([60, y, W - 60, y + 200], 28, fill=(24, 37, 51))
    cols = [("Signals", cnt["sig"], TXT), ("TP Hit", cnt["tp"], GREEN), ("SL Hit", cnt["sl"], RED), ("Running", cnt["run"], GOLD)]
    cw = (W - 120) / 4
    for i, (lab, n, c) in enumerate(cols):
        cx = 60 + cw * i + cw / 2
        fl = F("Medium", 32); fn = F("Bold", 80)
        d.text((cx - fl.getlength(lab) / 2, y + 28), lab, font=fl, fill=MUTED)
        d.text((cx - fn.getlength(str(n)) / 2, y + 72), str(n), font=fn, fill=c)
    y += 240
    if total is not None:
        a = ease((t - 0.4) / 1.4)
        v = int(round(total * a))
        ctext(y, "NET RESULT", F("Medium", 40), MUTED)
        ctext(y + 50, f"{'+' if total >= 0 else '-'}{abs(v)} PIPS", F("Bold", 104), GOLD if total >= 0 else RED)
        y += 200
    n = len(res_lines)
    size = 34 if n <= 9 else (28 if n <= 14 else 24)
    tr = TextR(size)
    lh = int(size * 1.6)
    room = int((1740 - y) / lh)
    shown = res_lines if n <= room else res_lines[:room - 1]
    dotc = {"tp": GREEN, "sl": RED, "run": GOLD}
    for k, ln in shown:
        if t < 0.3:
            break
        s = ln
        while tr.width(s) > W - 200 and len(s) > 4:
            s = s[:-2]
        if s != ln:
            s = s.rstrip() + "…"
        d.ellipse([110, y + size * 0.45, 110 + size * 0.5, y + size * 0.95], fill=dotc.get(k, MUTED))
        tr.draw(img, (150, y), s, TXT); y += lh
    if len(shown) < n:
        d.text((150, y), f"+ {n - len(shown)} more updates (all shown in the video above)", font=F("Regular", size - 4), fill=MUTED)
    ctext(1790, "Trading involves risk. Past results do not guarantee future results.", F("Regular", 26), MUTED)
    return img

def end_frame(t):
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    img.alpha_composite(logo_img(260), ((W - 260) // 2, 330))
    def ctext(y, s, f, c):
        d.text(((W - f.getlength(s)) / 2, y), s, font=f, fill=c)
    ctext(680, "Join Our VIP Telegram Channel", F("Bold", 62), TXT)
    ctext(770, "Message us to get access", F("Medium", 42), MUTED)
    pulse = 1 + 0.05 * np.sin(t * 6)
    bw, bh = int(560 * pulse), int(140 * pulse)
    x0, y0 = (W - bw) // 2, 920 - (bh - 140) // 2
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], bh // 2, fill=TG)
    fb = F("Bold", int(58 * pulse))
    lab = "DM US NOW"
    tw = fb.getlength(lab)
    px = x0 + (bw - tw - 80) / 2
    cy = y0 + bh / 2
    d.polygon([(px, cy - 4), (px + 58, cy - 28), (px + 44, cy + 26), (px + 26, cy + 8)], fill=(255, 255, 255))
    d.line([(px + 26, cy + 8), (px + 58, cy - 28)], fill=TG, width=4)
    d.text((px + 80, cy - fb.size * 0.62), lab, font=fb, fill=(255, 255, 255))
    ctext(1140, "GOLD signals with Entry, TP & SL", F("Medium", 44), GOLD)
    ctext(1215, "t.me/FOREX_MARKET_CNP0", F("Regular", 38), TXT)
    ctext(1780, "Trading involves risk. Past results do not guarantee future results.", F("Regular", 26), MUTED)
    return img


# ---------------- encoding ----------------
def enc_open(path):
    return subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "18", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)

def dip(img, t, dur, d=0.25):
    k = min(1.0, t / d, (dur - t) / d)
    if k >= 1:
        return img
    return Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, max(0.0, k))

def render_scene(path, dur, fn):
    p = enc_open(path + ".tmp.mp4")
    n = int(round(dur * FPS))
    for i in range(n):
        t = i / FPS
        p.stdin.write(dip(fn(t), t, dur).convert("RGB").tobytes())
    p.stdin.close(); p.wait()
    if p.returncode != 0:
        raise SystemExit("ffmpeg failed on " + path)
    os.replace(path + ".tmp.mp4", path)


def main(posts_path, date_label, out):
    posts = json.load(open(posts_path))
    # keep latest version of edited posts
    by = {}
    for p in sorted(posts, key=lambda p: p["ts"]):
        k = p.get("msg_id")
        if k in by:
            first_ts = by[k]["ts0"]; p = dict(p); p["ts0"] = first_ts
            by[k] = p
        else:
            p = dict(p); p["ts0"] = p["ts"]; by[k] = p
    posts = sorted(by.values(), key=lambda p: (p["ts0"], p.get("msg_id", 0)))
    for p in posts:
        p["ts"] = p["ts0"]
    if not posts:
        raise SystemExit("no posts")

    for p in posts:
        p["kind"] = kind(p)
    sig_ids = {p["msg_id"] for p in posts if p["kind"] == "sig"}
    cnt = {k: sum(1 for p in posts if p["kind"] == k) for k in ("sig", "tp", "sl", "run")}
    n_sig = cnt["sig"]
    n_res = len(posts) - n_sig
    # net pips: only when every post with "+/-N pips" replies to a known signal; per signal take its LAST figure
    last, ok = {}, True
    for p in posts:
        m = PIPS_RE.findall(p.get("txt") or "")
        if not m or p["kind"] == "sig":
            continue
        if p.get("reply_to") in sig_ids:
            sg, v = m[-1]
            last[p["reply_to"]] = int(v) * (-1 if sg == "-" else 1)
        else:
            ok = False
    total = sum(last.values()) if (ok and last) else None
    res_lines = []
    for p in posts:
        if p["kind"] == "sig":
            continue
        if p["kind"] in ("upd", "photo") and not re.search(r"(pips?|tp|sl|profit|loss|hit|close|running|delete|cancel|\$|usd)", p.get("txt") or "", re.I):
            continue
        ls = [x.strip() for x in (p.get("txt") or "").split("\n") if x.strip()]
        best_l = [x for x in ls if re.search(r"(hit|running|pips?|delete|cancel|sl|profit)", x, re.I)]
        t = (best_l[0] if best_l else (ls[0] if ls else ""))
        res_lines.append((p["kind"], t if t else "Result screenshot"))

    # timing
    bubbles = [make_bubble(p) for p in posts]
    durs = []
    for p, b in zip(posts, bubbles):
        d = 1.7 + 0.018 * len(p.get("txt") or "") + (1.4 if p.get("photo") else 0)
        if is_result(p.get("txt")):
            d += 0.6
        if b.height > H - 420:
            d = max(d, 2.0 + (b.height - (H - 420)) / 260)
        durs.append(min(8.0, max(2.2, d)))
    tot = sum(durs)
    if tot > 160:
        durs = [max(1.6, d * 160 / tot) for d in durs]
    starts = np.cumsum([0] + durs[:-1]).tolist()
    feed_dur = sum(durs) + 1.0

    GAP = 30
    tops = []  # y of each bubble in feed space
    y = 0
    for b in bubbles:
        tops.append(y); y += b.height + GAP
    view_bottom = H - 120
    view_top = 300

    def feed_frame(t):
        img = Image.new("RGBA", (W, H), BG + (255,))
        k = max(i for i in range(len(posts)) if starts[i] <= t) if t >= 0 else 0
        # scroll so the newest bubble's bottom sits at view_bottom (tall photos: show top first)
        def target(i):
            b_bot = tops[i] + bubbles[i].height
            off = b_bot - view_bottom
            if bubbles[i].height > view_bottom - view_top:
                off = tops[i] - view_top
            return off
        def endoff(i):
            return tops[i] + bubbles[i].height - view_bottom
        prev = endoff(k - 1) if k > 0 else min(0, target(0))
        if k > 0 and bubbles[k - 1].height <= view_bottom - view_top:
            prev = target(k - 1)
        a = ease((t - starts[k]) / 0.45)
        off = prev + (target(k) - prev) * a
        if bubbles[k].height > view_bottom - view_top:  # long post: pan through it fully
            span = durs[k] - 1.2
            pa = ease((t - starts[k] - 0.8) / max(0.5, span))
            off = off + (endoff(k) - target(k)) * pa
        for i in range(k + 1):
            yy = tops[i] - off
            b = bubbles[i]
            if yy > H or yy + b.height < 0:
                continue
            x = (W - BW) // 2
            if i == k:
                fa = ease((t - starts[k]) / 0.35)
                yy += (1 - fa) * 80
                if fa < 1:
                    b = b.copy(); b.putalpha(b.getchannel("A").point(lambda v: int(v * fa)))
            col = {"tp": GREEN, "sl": RED, "run": GOLD}.get(posts[i]["kind"])
            if col and i >= k - 1:
                g = Image.new("RGBA", (b.width + 80, b.height + 80), (0, 0, 0, 0))
                pk = max(0.0, 1 - abs((t - starts[i]) - 0.4) / 1.2) if i == k else 0.25
                if pk > 0:
                    ImageDraw.Draw(g).rounded_rectangle([20, 20, b.width + 60, b.height + 60], 40,
                                                        outline=col + (int(255 * pk),), width=10)
                    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)), (x - 40, int(yy) - 40))
            img.alpha_composite(b, (x, int(yy)))
        header(img, date_label, cnt)
        return img

    tmp = tempfile.mkdtemp(prefix="vipd_")
    INTRO, SUM, END = 2.6, 6.0, 5.0
    scenes = [(os.path.join(tmp, "a.mp4"), INTRO, lambda t: intro_frame(t, date_label)),
              (os.path.join(tmp, "b.mp4"), feed_dur, feed_frame),
              (os.path.join(tmp, "c.mp4"), SUM, lambda t: summary_frame(t, date_label, cnt, res_lines, total)),
              (os.path.join(tmp, "d.mp4"), END, end_frame)]
    for path, dur, fn in scenes:
        render_scene(path, dur, fn)
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{s[0]}'\n" for s in scenes))
    silent = os.path.join(tmp, "v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent], check=True)
    total_dur = INTRO + feed_dur + SUM + END
    chimes = [INTRO + starts[i] + 0.25 for i, p in enumerate(posts) if p["kind"] in ("tp", "run")]
    whooshes = [INTRO, INTRO + feed_dur, INTRO + feed_dur + SUM]
    wav = os.path.join(tmp, "m.wav")
    nicemusic.make(total_dur, wav, chimes=chimes, whooshes=whooshes)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out + ".tmp.mp4"], check=True)
    os.replace(out + ".tmp.mp4", out)
    print(json.dumps({"out": out, "duration": round(total_dur, 2), "posts": len(posts), "counts": cnt, "total_pips": total}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
