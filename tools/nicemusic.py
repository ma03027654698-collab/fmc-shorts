"""Pleasant, energetic background track (not heavy): ~112 BPM chill-house groove,
warm chord pad, soft pluck arpeggio, light shaker, gentle chime + soft whoosh
on key moments.  make(dur, path, chimes=[t...], whooshes=[t...])"""
import numpy as np, wave

SR = 44100
CHORDS = [  # A minor feel: Am7, Fmaj7, Cmaj7, G6 (Hz)
    [220.0, 261.63, 329.63, 392.0],
    [174.61, 220.0, 261.63, 329.63],
    [130.81, 196.0, 246.94, 329.63],
    [196.0, 246.94, 293.66, 329.63],
]
BASS = [55.0, 43.65, 65.41, 49.0]


def _soft_kick(n):
    t = np.arange(n) / SR
    f = 50 + 70 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def _shaker(rng, n):
    x = rng.standard_normal(n)
    x = np.diff(np.concatenate([[0], x]))
    t = np.arange(n) / SR
    return x * np.exp(-t * 55)


def _pluck(f, n):
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
    return s * np.exp(-t * 6) * np.minimum(1, t / 0.004)


def _chime(n):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f, a in ((1318.5, 1.0), (1975.5, 0.55), (2637.0, 0.3)):
        out += a * np.sin(2 * np.pi * f * t)
    return out * np.exp(-t * 3.2) * np.minimum(1, t / 0.003)


def _whoosh(n, rng):
    t = np.arange(n) / SR
    T = n / SR
    x = rng.standard_normal(n)
    # simple one-pole low-pass with rising cutoff
    y = np.zeros(n)
    acc = 0.0
    a = 0.02 + 0.25 * (t / T)
    for i in range(n):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    env = np.sin(np.pi * np.clip(t / T, 0, 1)) ** 2
    return y * env


def make(dur, path, chimes=(), whooshes=()):
    n = int(dur * SR)
    out = np.zeros(n)
    rng = np.random.default_rng(3)
    bpm = 112
    beat = 60 / bpm
    t = np.arange(n) / SR
    # pad (chord per bar = 4 beats), slow attack
    bar = 4 * beat
    for b in range(int(dur / bar) + 1):
        s = int(b * bar * SR)
        if s >= n:
            break
        L = min(int(bar * SR), n - s)
        tt = np.arange(L) / SR
        env = np.minimum(1, tt / 0.35) * np.minimum(1, (L / SR - tt) / 0.25 + 0.2)
        ch = CHORDS[b % 4]
        pad = sum(np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 1.003 * tt) for f in ch)
        out[s:s + L] += 0.045 * pad * env
        # bass
        bl = np.sin(2 * np.pi * BASS[b % 4] * tt) * np.minimum(1, tt / 0.02)
        out[s:s + L] += 0.16 * bl * np.exp(-((tt % beat) * 3.5))
    # drums + arp
    for k in range(int(dur / beat * 2) + 2):
        s = int(k * beat / 2 * SR)
        if s >= n:
            break
        if k % 2 == 0:
            L = min(int(0.3 * SR), n - s)
            out[s:s + L] += 0.33 * _soft_kick(L)
        L = min(int(0.06 * SR), n - s)
        out[s:s + L] += (0.07 if k % 2 else 0.04) * _shaker(rng, L)
        # pluck arpeggio on 8ths
        ch = CHORDS[int(k / 8) % 4]
        f = ch[[0, 2, 1, 3, 2, 1, 3, 2][k % 8]] * 2
        L = min(int(0.4 * SR), n - s)
        out[s:s + L] += 0.06 * _pluck(f, L)
    for c in chimes:
        s = int(c * SR)
        L = min(int(1.4 * SR), n - s)
        if L > 0:
            out[s:s + L] += 0.22 * _chime(L)
    for w in whooshes:
        a = int(max(0, w - 0.6) * SR)
        b = min(n, int((w + 0.15) * SR))
        if b > a:
            out[a:b] += 0.18 * _whoosh(b - a, rng)
    out *= np.minimum(1, np.minimum(t / 0.8, (dur - t) / 1.5))
    out = np.tanh(1.1 * out)
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.82
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((out * 32767).astype(np.int16).tobytes())
