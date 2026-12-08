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
    air = bandsweep(n, 800, 1600, 0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t)) * 0.4
    out += air[:, None]
    fade = np.minimum(1, t / 3.0) * np.minimum(1, (dur - t) / 3.0)
    return out * fade[:, None]


if __name__ == "__main__":
    write("sfx_whoosh.wav", whoosh())
    write("sfx_meteor_flyby.wav", flyby())
    write("sfx_impact.wav", impact())
    write("music_ambient.wav", ambient())
