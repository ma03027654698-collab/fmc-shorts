"""Hard-hitting original background track: 140 BPM trap/EDM style with 808 bass,
punchy kick/snare, hats, risers before cuts and boom impacts at key moments."""
import numpy as np, wave, sys, json

SR = 44100

def _env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t * d)

def kick(n):
    t = np.arange(n) / SR
    f = 48 + 140 * np.exp(-t * 35)
    return np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7))

def snare(rng, n):
    t = np.arange(n) / SR
    return (0.7 * rng.standard_normal(n) * np.exp(-t * 18) + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 25))

def hat(rng, n):
    x = rng.standard_normal(n); x = np.diff(np.concatenate([[0], x]))
    return x * np.exp(-np.arange(n) / SR * 70)

def b808(f0, n):
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f0 * t) + 0.3 * np.sin(4 * np.pi * f0 * t)
    return np.tanh(1.8 * s) * np.minimum(1, t / 0.005) * np.exp(-t * 1.6)

def boom(n):
    t = np.arange(n) / SR
    f = 35 + 80 * np.exp(-t * 12)
    rng = np.random.default_rng(9)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    crack = rng.standard_normal(n) * np.exp(-t * 14) * 0.6
    return np.tanh(2.5 * (body + crack))

def riser(n):
    t = np.arange(n) / SR; T = n / SR
    rng = np.random.default_rng(4)
    noise = rng.standard_normal(n)
    # crude band-sweep via moving emphasis
    sweep = np.sin(2 * np.pi * (200 * t + 900 * t ** 2 / T))
    return (0.5 * noise + 0.5 * sweep) * (t / T) ** 2

def make(dur, path, impacts=(), risers=()):
    n = int(dur * SR); out = np.zeros(n); rng = np.random.default_rng(1)
    bpm = 140; beat = 60 / bpm
    notes = [43.65, 43.65, 51.91, 38.89]  # F1 F1 G#1 D#1 (dark minor)
    nb = int(dur / beat) + 1
    for b in range(nb):
        s = int(b * beat * SR)
        if s >= n: break
        bar_pos = b % 8
        # kick pattern (half-time trap)
        if bar_pos in (0, 3, 5):
            L = min(int(.35 * SR), n - s); out[s:s + L] += .9 * kick(L)
        if bar_pos in (2, 6):
            L = min(int(.25 * SR), n - s); out[s:s + L] += .55 * snare(rng, L)
        # 808 per 2 beats
        if bar_pos % 2 == 0:
            f0 = notes[(b // 8) % 4]
            L = min(int(beat * 2 * SR), n - s); out[s:s + L] += .55 * b808(f0, L)
        # hats 1/8 with rolls every 4th beat
        div = 4 if bar_pos == 7 else 2
        for h in range(div):
            hs = s + int(h * beat / div * SR)
            if hs < n:
                L = min(int(.04 * SR), n - hs); out[hs:hs + L] += .13 * hat(rng, L)
    # dark pad
    t = np.arange(n) / SR
    out += 0.05 * np.sin(2 * np.pi * 174.6 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * t))
    out += 0.04 * np.sin(2 * np.pi * 207.7 * t)
    for r0, r1 in risers:
        a, b_ = int(r0 * SR), min(n, int(r1 * SR))
        if b_ > a: out[a:b_] += .35 * riser(b_ - a)
    for it in impacts:
        s = int(it * SR); L = min(int(1.6 * SR), n - s)
        if L > 0: out[s:s + L] += 1.1 * boom(L)
    out *= np.minimum(1, np.minimum(t / .3, (dur - t) / 1.0))
    out = np.tanh(1.3 * out); out = out / np.max(np.abs(out)) * .9
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    dur = float(sys.argv[1]); path = sys.argv[2]
    cfg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    make(dur, path, cfg.get("impacts", []), cfg.get("risers", []))
