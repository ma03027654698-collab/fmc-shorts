"""Original, royalty-free tracks for the daily YouTube video (everything is synthesised here: no samples, no copyright).
make(dur, path, style, cash=[t..], hits=[t..])   style: "phonk" | "trap" | "house"
cash = coin/cash-register sound on TP posts, hits = low soft hit on SL posts."""
import sys, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100
rng = np.random.default_rng(11)
hz = lambda m: 440.0 * 2 ** ((m - 69) / 12)
T = lambda d: np.arange(int(d * SR)) / SR

def filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x)

def fade(x, a=0.002, r=0.01):
    n = len(x); e = np.ones(n); A = max(1, int(a * SR)); R = max(1, int(r * SR))
    e[:A] = np.linspace(0, 1, A)[:n]; e[-R:] *= np.linspace(1, 0, R)[-n:]
    return x * e

def saw(f, d, ph=0.0, bright=6000):
    t = T(d); out = np.zeros(len(t))
    for k in range(1, max(2, min(40, int(bright / f)))):
        out += np.sin(2 * np.pi * k * (f * t + ph)) / k
    return out * 0.6

# ---- drums ----
def kick(d=0.35, punch=110):
    t = T(d); f = 48 + punch * np.exp(-t * 38)
    return fade(np.tanh(1.8 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8)) + 0.15 * rng.standard_normal(len(t)) * np.exp(-t * 400))

def clap():
    t = T(0.28); x = filt(rng.standard_normal(len(t)), "band", [900, 5200])
    e = sum(np.where(t >= o, np.exp(-(t - o) * (160 if o < 0.02 else 20)), 0) for o in (0, 0.010, 0.021))
    return fade(x * e * 0.9)

def snap():
    t = T(0.16); return fade(filt(rng.standard_normal(len(t)), "band", [1800, 7000]) * np.exp(-t * 42) + 0.3 * np.sin(2 * np.pi * 1750 * t) * np.exp(-t * 90))

def hat(dec=70):
    t = T(0.07 if dec > 40 else 0.28); return fade(filt(rng.standard_normal(len(t)), "high", 7500, 4) * np.exp(-t * dec))

# ---- tones ----
def s808(m, d, glide=None, drive=1.8):
    t = T(d); f = np.full(len(t), hz(m))
    if glide is not None:
        f = f * 2 ** ((glide - m) / 12 * np.clip((t / d - 0.55) / 0.2, 0, 1))
    f = f * (1 + 1.2 * np.exp(-t * 60))
    return fade(np.tanh(drive * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.6)), 0.003, 0.04)

def cowbell(m, d=0.35):
    t = T(d); f = hz(m)
    x = np.tanh(3 * np.sin(2 * np.pi * f * t)) + 0.75 * np.tanh(3 * np.sin(2 * np.pi * f * 1.498 * t))
    return fade(filt(x, "band", [350, 4500], 1) * (0.7 * np.exp(-t * 22) + 0.5 * np.exp(-t * 6.5)))

def bell(m, d=1.4):
    t = T(d); f = hz(m)
    return fade((np.sin(2 * np.pi * f * t + 2.2 * np.exp(-t * 5) * np.sin(2 * np.pi * 3.5 * f * t)) + 0.35 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 3), r=0.1)

def piano(m, d=1.6):
    t = T(d); f = hz(m); out = np.zeros(len(t))
    for k in range(1, 9):
        out += np.sin(2 * np.pi * f * k * np.sqrt(1 + 4e-4 * k * k) * t) * np.exp(-t * (1.6 + 0.9 * k)) / k ** 1.2
    return fade(out, 0.003, 0.15)

def pluck(m, d=0.45):
    x = saw(hz(m), d, bright=5500) + saw(hz(m) * 1.006, d, 0.3, 5500); t = T(d)
    lo = filt(x, "low", 900); hi = filt(x, "low", 4200)
    e = np.exp(-t * 16); return fade((hi * e + lo * (1 - e)) * np.exp(-t * 6))

def sweep(d, up=True):
    n = len(T(d)); x = rng.standard_normal(n); out = np.zeros(n); N = 24
    for i in range(N):  # band-passed slices that rise (or fall) in pitch
        c = 400 * 18 ** ((i if up else N - 1 - i) / N); w = np.exp(-((np.arange(n) / n * N - i) / 1.1) ** 2)
        out += filt(x, "band", [c, c * 1.8]) * w
    e = np.linspace(0, 1, n) ** 2 if up else np.linspace(1, 0, n) ** 2
    return fade(out * e, r=0.02)

def coin():
    out = np.zeros(int(0.9 * SR))
    for o, f, a in ((0, 1976, .7), (0.075, 2637, 1), (0.075, 3951, .35)):
        t = T(0.8); s = int(o * SR); out[s:s + len(t)] += a * np.sin(2 * np.pi * f * t) * np.exp(-t * 7)
    t = T(0.12); out[:len(t)] += 0.25 * filt(rng.standard_normal(len(t)), "high", 5000) * np.exp(-t * 45)
    return fade(out)


class Mix:
    def __init__(s, dur):
        s.n = int(dur * SR) + 4 * SR; s.b = {k: np.zeros((s.n, 2)) for k in ("dry", "duck", "wet")}
        s.kicks = []
    def add(s, x, t, g=1.0, pan=0.0, bus="dry", send=0.0):
        i = int(t * SR)
        if i < 0 or i >= s.n: return
        x = x[:s.n - i]; st = np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1) * 1.41 * g
        s.b[bus][i:i + len(x)] += st
        if send: s.b["wet"][i:i + len(x)] += st * send
    def out(s, dur, path, depth, duck_len):
        e = np.ones(s.n); L = int(duck_len * SR); c = 1 - depth * (1 - np.linspace(0, 1, L) ** 0.6)
        for k in s.kicks:
            i = int(k * SR)
            if i < s.n: e[i:i + L] = np.minimum(e[i:i + L], c[:s.n - i])
        t = T(1.9); ir = np.stack([filt(rng.standard_normal(len(t)), "band", [300, 6500], 1) * np.exp(-t * 3.6) for _ in "LR"], 1); ir /= np.sqrt((ir ** 2).sum(0))
        wet = np.stack([fftconvolve(s.b["wet"][:, c], ir[:, c])[:s.n] for c in (0, 1)], 1)
        m = s.b["dry"] + (s.b["duck"] + 0.55 * wet) * e[:, None]
        m = filt(m.T, "high", 32).T[:int(dur * SR)]
        m = m / np.percentile(np.abs(m), 99.7) * 0.85
        m = np.tanh(m) ; m *= 0.89 / np.abs(m).max()
        t = np.arange(len(m)) / SR
        m *= np.minimum(1, np.minimum(t / 0.003, np.clip((dur - t) / 2.0, 0, 1)))[:, None]
        with wave.open(path, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((m * 32767).astype(np.int16).tobytes())

# every section = 4 bars. h=hook only, d=drop, D=bigger drop, b=break with riser into the next drop
FORM = {"phonk": "hdDbdDDb", "trap": "hdDbdDDb", "house": "DDdD"}   # house: owner wants the full beat from second 0, no soft intro/breaks

def make(dur, path, style="trap", cash=(), hits=()):
    global rng; rng = np.random.default_rng(11)
    bpm = {"phonk": 132, "trap": 144, "house": 124}[style]; st = 60 / bpm / 4; bar = 16 * st
    mx = Mix(dur); nb = int(dur / bar) + 1; cache = {}
    def C(f, *a):
        k = (f.__name__,) + a
        if k not in cache: cache[k] = f(*a)
        return cache[k]
    K, CL, SN, H, OH = kick(), clap(), snap(), hat(), hat(14)
    RU, RD = sweep(2 * bar), sweep(bar, False)
    for b in range(nb):
        sec = FORM[style][(b // 4) % len(FORM[style])]; i4 = b % 4; t0 = b * bar; drop = sec in "dD"
        if sec in "hb" and i4 == 2: mx.add(RU, t0, 0.22, send=0.2)
        if sec in "dD" and i4 == 0 and b: mx.add(RD, t0, 0.16, send=0.3)
        def k_(s, g=1.0): mx.add(K, t0 + s * st, g); mx.kicks.append(t0 + s * st)
        if style == "phonk":
            root = [41, 41, 44, 39][i4]                     # F F Ab Eb
            mel = [(0, 77), (3, 77), (6, 80), (8, 77), (11, 75), (14, 72)] if i4 % 2 == 0 else [(0, 77), (3, 80), (6, 82), (8, 80), (10, 77), (12, 75), (14, 72)]
            if i4 == 3: mel = [(0, 75), (3, 77), (6, 75), (8, 72), (11, 70), (14, 72)]
            for j, (s, m) in enumerate(mel):
                mx.add(C(cowbell, m - 5), t0 + s * st, 0.30 if drop else 0.34, 0.15 * (-1) ** j, "duck", 0.35)
                if sec == "D": mx.add(C(cowbell, m + 7, 0.2), t0 + s * st, 0.09, -0.4, "duck", 0.4)
            for m in (root + 12, root + 19, root + 24):     # dark pad
                mx.add(fade(filt(C(saw, hz(m), bar, 0.1 * (m % 5), 1500), "low", 700), 0.1, 0.1), t0, 0.07, (m % 3 - 1) * 0.5, "duck", 0.3)
            if drop:
                for s in (0, 4, 8, 12): k_(s)
                if sec == "D": k_(14, 0.7)
                for s in (4, 12): mx.add(CL, t0 + s * st, 0.62, send=0.18)
                for s in (0, 3, 6, 8, 11, 14): mx.add(C(s808, root - 12 if root > 41 else root, 2.6 * st, None, 2.4), t0 + s * st, 0.34, bus="duck")
                for s in range(16): mx.add(H, t0 + s * st, 0.17 if s % 4 == 2 else 0.08, 0.3)
                for s in (2, 6, 10, 14): mx.add(OH, t0 + s * st, 0.10, -0.25)
            elif i4 >= 2 or sec == "h":
                for s in range(0, 16, 2): mx.add(H, t0 + s * st, 0.11, 0.3)
                for s in (4, 12): mx.add(SN, t0 + s * st, 0.35, send=0.3)
        elif style == "trap":
            root, ch = [(45, (57, 60, 64)), (41, (53, 57, 60)), (48, (55, 60, 64)), (43, (55, 59, 62))][i4]   # Am F C G
            mel = [[(0, 76), (3, 72), (6, 69), (8, 76), (11, 77), (14, 76)], [(0, 72), (3, 69), (6, 65), (8, 72), (11, 74), (14, 72)],
                   [(0, 76), (3, 72), (6, 67), (8, 79), (11, 76), (14, 72)], [(0, 74), (3, 71), (6, 67), (8, 74), (10, 76), (12, 74), (14, 71)]][i4]
            for j, (s, m) in enumerate(mel):
                mx.add(C(piano, m), t0 + s * st, 0.30, -0.1, "duck", 0.35); mx.add(C(bell, m + 12), t0 + s * st, 0.07, 0.35, "duck", 0.5)
                mx.add(C(bell, m + 12), t0 + (s + 3) * st, 0.025, -0.6, "duck", 0.4)
            for m in ch: mx.add(C(piano, m, 2.2), t0, 0.16, (m % 3 - 1) * 0.4, "duck", 0.3)
            if drop:
                for s in ((0, 7, 10) if i4 % 2 == 0 else (0, 3, 10)): k_(s)
                mx.add(CL, t0 + 8 * st, 0.75, send=0.22); mx.add(SN, t0 + 8 * st, 0.4)
                nxt = [41, 48, 43, 45][i4]
                mx.add(C(s808, root - 12, 6.6 * st), t0, 0.46, bus="duck"); mx.add(C(s808, root - 12, 2.8 * st), t0 + 7 * st, 0.42, bus="duck")
                mx.add(C(s808, root - 12, 5.6 * st, nxt - 12), t0 + 10 * st, 0.44, bus="duck")
                for s in range(0, 16, 2): mx.add(H, t0 + s * st, 0.16 if s % 4 == 0 else 0.12, 0.2)
                rs, dv = [(6, 3), (12, 4), (4, 3), (13, 4)][i4]   # hat rolls
                for r in range(2 * dv): mx.add(H, t0 + (rs + r / dv) * st, 0.06 + 0.09 * r / (2 * dv), -0.5 + r / dv / 1.2)
                mx.add(OH, t0 + 14 * st, 0.10, -0.2)
                if sec == "D":                                   # brass stabs
                    for s in (0, 6): 
                        for m in ch: mx.add(filt(C(saw, hz(m), 2.2 * st, 0.2, 5000), "low", 2400) * np.exp(-T(2.2 * st) * 5), t0 + s * st, 0.13, (m % 3 - 1) * 0.6, "duck", 0.3)
            else:
                for s in (4, 12): mx.add(SN, t0 + s * st, 0.4, send=0.35)
                if i4 == 3:
                    for r in range(8): mx.add(SN, t0 + (8 + r) * st, 0.08 + 0.04 * r, send=0.1)
        else:
            root, ch = [(45, (57, 60, 64, 67)), (41, (57, 60, 65, 69)), (48, (55, 60, 64, 67)), (43, (55, 59, 62, 67))][i4]
            pat = (0, 3, 6, 8, 11, 14)
            for s in pat:
                for m in ch: mx.add(C(pluck, m + 12), t0 + s * st, 0.12 if drop else 0.10, (m % 4 - 1.5) * 0.4, "duck", 0.35)
            hook = [[(0, 88), (4, 84), (6, 83), (8, 81), (12, 84)], [(0, 81), (4, 84), (6, 83), (8, 84), (12, 88)], [(0, 91), (4, 88), (6, 86), (8, 84), (12, 86)], [(0, 86), (4, 83), (6, 81), (8, 79), (12, 83)]][i4]
            for s, m in hook: mx.add(C(bell, m - 12), t0 + s * st, 0.20, 0.1, "duck", 0.45)
            if sec in "Db":
                for m in ch:
                    for d, p in ((1.006, -0.7), (0.994, 0.7)): mx.add(fade(filt(C(saw, hz(m) * d, bar, 0.13 * (m % 7), 3500), "low", 2000), 0.05, 0.05), t0, 0.045, p, "duck", 0.2)
            if drop:
                for s in (0, 4, 8, 12): k_(s)
                for s in (4, 12): mx.add(CL, t0 + s * st, 0.5, send=0.2)
                for s in (2, 6, 10, 14):
                    mx.add(OH, t0 + s * st, 0.13, 0.15); mx.add(C(s808, root - 12 if root > 41 else root, 1.8 * st, None, 1.5), t0 + s * st, 0.36, bus="duck")
                    mx.add(C(s808, root, 0.9 * st, None, 1.5), t0 + (s + 1) * st, 0.16, bus="duck")
                for s in range(16): mx.add(H, t0 + s * st, 0.06 + 0.04 * (s % 2), -0.3)
            elif i4 == 3:
                for r in range(16): mx.add(SN, t0 + r * st, 0.05 + 0.022 * r, send=0.1)
            else:
                for s in (4, 12): mx.add(SN, t0 + s * st, 0.35, send=0.3)
    co = coin(); t = T(0.7); thud = fade(np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 5) + 38) / SR) * np.exp(-t * 5))
    for c in cash: mx.add(co, c, 0.26, 0.1, send=0.25)
    for c in hits: mx.add(thud, c, 0.55, send=0.2)
    mx.out(dur, path, {"phonk": 0.6, "trap": 0.45, "house": 0.7}[style], 1.5 * st if style == "trap" else 3 * st)

if __name__ == "__main__":
    make(float(sys.argv[2]), sys.argv[3], sys.argv[1], cash=[float(x) for x in sys.argv[4:]])
