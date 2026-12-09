"""Procedural sound design (pure DSP with numpy - no samples, no AI).

Writes 48 kHz WAV files to Assets/Audio/:
  sfx_whoosh.wav        band-pass noise sweep with Doppler-like pitch rise/fall
  sfx_meteor_flyby.wav  longer, brighter fly-by with crackle (ablation sparks)
  sfx_impact.wav        subtle sub-bass hit + air burst (for the title)
  music_ambient.wav     35 s cinematic drone/pad bed in D minor (sine partials,
                        slow LFOs, filtered-noise "space air")
Replace music_ambient.wav with a licensed track if you prefer; keep the name
or pass --music to assemble_video.py.
"""
import os
import wave

import numpy as np

SR = 48000
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Assets", "Audio")
rng = np.random.default_rng(14)


def write(name, x):
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    peak = np.max(np.abs(x)) or 1.0
    x = x / peak * 0.89
    os.makedirs(OUT, exist_ok=True)
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print("wrote", name, f"{len(x) / SR:.2f}s")


def onepole(x, a):
    """Time-varying one-pole low-pass, a in (0,1) per sample."""
    y = np.empty_like(x)
    s = 0.0
    for i in range(len(x)):
        s += a[i] * (x[i] - s)
        y[i] = s
    return y


def bandsweep(n, f_lo, f_hi, curve):
    noise = rng.standard_normal(n)
    fc = f_lo + (f_hi - f_lo) * curve
    a_hi = 1 - np.exp(-2 * np.pi * fc / SR)
    a_lo = 1 - np.exp(-2 * np.pi * (fc * 0.35) / SR)
    lp = onepole(noise, a_hi)
    return lp - onepole(lp, a_lo)  # band-pass = LP - lower LP


def whoosh(dur=1.2, peak_at=0.6, f_lo=200, f_hi=4500):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    curve = np.exp(-((t - peak_at) ** 2) / 0.04)
    env = curve ** 1.5
    x = bandsweep(n, f_lo, f_hi, curve) * env
    pan = np.clip((t - 0.2) / 0.8, 0, 1)  # left -> right fly-by
    return np.stack([x * np.cos(pan * np.pi / 2), x * np.sin(pan * np.pi / 2)], 1)


def flyby(dur=2.2):
    x = whoosh(dur, 0.45, 150, 7000)
    n = x.shape[0]
    t = np.arange(n) / SR
    crackle = (rng.random(n) < 0.004) * rng.standard_normal(n)
    crackle = onepole(crackle, np.full(n, 0.5)) * np.exp(-((t / dur - 0.5) ** 2) / 0.05)
    rumble = np.sin(2 * np.pi * 48 * t) * np.exp(-((t / dur - 0.45) ** 2) / 0.03) * 0.5
    x[:, 0] += crackle * 2 + rumble
    x[:, 1] += crackle * 2 + rumble
    return x


def impact(dur=3.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 55 * np.exp(-t * 2.5) + 32
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    air = bandsweep(n, 300, 2500, np.exp(-t * 6)) * np.exp(-t * 5) * 0.6
    return sub + air


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# i-VI-III-VII in D minor, one chord per bar at 84 BPM
CHORDS = [[50, 53, 57, 62, 65, 62, 57, 53],   # Dm
          [46, 50, 53, 58, 62, 58, 53, 50],   # Bb
          [53, 57, 60, 65, 69, 65, 60, 57],   # F
          [48, 52, 55, 60, 64, 60, 55, 52]]   # C
BPM = 84


def pluck(f, n):
    """Soft piano-like pluck: a few decaying harmonics (additive synthesis)."""
    tt = np.arange(n) / SR
    env = np.exp(-tt * 3.2) * np.minimum(1, tt / 0.006)
    x = sum(a * np.sin(2 * np.pi * f * k * tt) * np.exp(-tt * 1.5 * k)
            for k, a in ((1, 1.0), (2, 0.35), (3, 0.12), (4, 0.05)))
    return x * env


def arpeggio(t):
    n = len(t)
    out = np.zeros((n, 2))
    step = 60.0 / BPM / 2                      # eighth notes
    note_len = int(1.6 * SR)
    i, k = 0, 0
    while True:
        start = int((2.0 + k * step) * SR)    # enters after 2 s
        if start >= n - SR:
            break
        bar = (k // 8) % len(CHORDS)
        m = CHORDS[bar][k % 8] + 12
        seg = pluck(midi(m), min(note_len, n - start)) * (0.16 if k % 8 == 0 else 0.11)
        pan = 0.5 + 0.3 * np.sin(k * 0.9)
        out[start:start + len(seg), 0] += seg * (1 - pan)
        out[start:start + len(seg), 1] += seg * pan
        k += 1
    # simple stereo echo for space
    d = int(step * 1.5 * SR)
    out[d:, 0] += 0.3 * out[:-d, 1]
    out[d:, 1] += 0.3 * out[:-d, 0]
    return out


def pulse(t):
    """Low, soft heartbeat on beats 1 and 3 from 6 s (tension under the meteor scenes)."""
    n = len(t)
    out = np.zeros(n)
    beat = 60.0 / BPM
    b = 0
    while True:
        st = int((6.0 + b * 2 * beat) * SR)
        if st >= n - SR:
            break
        tt = np.arange(int(0.5 * SR)) / SR
        f = 55 * np.exp(-tt * 6) + 42
        hit = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9) * 0.35
        out[st:st + len(hit)] += hit[:n - st]
        b += 1
    return np.stack([out, out], axis=1)


def ambient(dur=35.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    # D minor add9 voicing (D2 A2 D3 F3 A3 E4)
    for i, f in enumerate([73.42, 110.0, 146.83, 174.61, 220.0, 329.63]):
        lfo = 0.6 + 0.4 * np.sin(2 * np.pi * (0.05 + 0.013 * i) * t + i)
        det = 1 + 0.0015 * np.sin(2 * np.pi * 0.11 * t + i)
        tone = np.sin(2 * np.pi * f * det * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t + i)
        g = (0.5 if i < 2 else 0.25) * lfo
        p = 0.5 + 0.35 * np.sin(i * 1.7)
        out[:, 0] += tone * g * (1 - p)
        out[:, 1] += tone * g * p
    # (the filtered-noise "space air" layer was removed: it read as hiss in the mix)
    out *= 0.7
    out += arpeggio(t) + pulse(t)
    fade = np.minimum(1, t / 3.0) * np.minimum(1, (dur - t) / 3.0)
    return out * fade[:, None]


if __name__ == "__main__":
    write("sfx_whoosh.wav", whoosh())
    write("sfx_meteor_flyby.wav", flyby())
    write("sfx_impact.wav", impact())
    write("music_ambient.wav", ambient())
