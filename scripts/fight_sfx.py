"""効果音をコードで合成する(録音素材は使わない)。
使い方: python fight_sfx.py events.json out.wav [秒数]  → ffmpegで映像と結合"""
import sys, json, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def T(d): return np.arange(int(d * SR)) / SR


def band(x, lo, hi):
    """帯域だけ残す"""
    f = np.fft.rfft(x); fr = np.fft.rfftfreq(len(x), 1 / SR)
    f *= 1 / (1 + (lo / np.maximum(fr, 1)) ** 4) / (1 + (fr / hi) ** 4)
    return np.fft.irfft(f, len(x))


def norm(x, peak=1.0): return x / (np.abs(x).max() or 1) * peak


def noise(d, lo, hi): return norm(band(rng.standard_normal(int(d * SR)), lo, hi))


def drop(d, f0, f1, k):
    """音程が下がる低音(打撃の芯)"""
    t = T(d)
    return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * 30)) / SR) * np.exp(-t * k)


def swing(gain=1.0):
    d = 0.34; t = T(d)
    bump = lambda c, w: np.exp(-((t - c) / w) ** 2)
    x = noise(d, 250, 900) * bump(0.13, 0.07) + noise(d, 900, 3200) * bump(0.17, 0.045) * 0.8
    return norm(x) * (0.25 + 0.35 * gain), 0.15   # 0.15秒が頂点


def clash():
    d = 0.9; t = T(d)
    ring = sum(np.sin(2 * np.pi * f * t + i) * np.exp(-t * (5 + i * 2)) / (1 + i * 0.4) for i, f in enumerate((1180, 1873, 2746, 3519, 4630, 6120)))
    x = norm(ring) * 0.8 + noise(d, 2000, 9000) * np.exp(-t * 60) + drop(d, 300, 90, 18) * 0.5
    return norm(x, 0.75), 0.0


def slash():
    d = 0.55; t = T(d)
    x = noise(d, 1800, 8000) * np.exp(-t * 18) + noise(d, 200, 1200) * np.exp(-t * 12) * 0.8 + drop(d, 220, 55, 10)
    return norm(x, 0.85), 0.0


def kick():
    d = 0.8; t = T(d)
    x = drop(d, 190, 42, 7) * 1.4 + noise(d, 80, 700) * np.exp(-t * 22) + noise(d, 1500, 5000) * np.exp(-t * 55) * 0.5
    return norm(x, 0.95), 0.0


def thud():
    d = 0.7; t = T(d)
    x = drop(d, 110, 38, 9) + noise(d, 100, 900) * np.exp(-t * 14) * 0.6
    return norm(x, 0.7), 0.0


def roar():
    d = 2.0; t = T(d)
    f0 = 68 + 14 * np.sin(np.pi * t / d) + norm(band(rng.standard_normal(len(t)), 5, 30)) * 6
    ph = 2 * np.pi * np.cumsum(f0) / SR
    voice = band(sum(np.sin(ph * n) / n for n in range(1, 30)), 90, 900)
    x = (norm(voice) + noise(d, 150, 1400) * 0.5) * (0.75 + 0.25 * np.sin(2 * np.pi * 27 * t))
    return norm(x * np.minimum(t / 0.25, 1) * np.minimum((d - t) / 0.7, 1), 0.6), 0.0


def aura():
    d = 3.2; t = T(d)
    f = 55 + 55 * (t / d) ** 2
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.5 * np.sin(ph * 1.5) + 0.3 * np.sin(ph * 4.02) + noise(d, 400, 4000) * (t / d) ** 2 * 0.8
    return norm(x * np.minimum(t / 1.2, 1) * np.minimum((d - t) / 0.4, 1), 0.45), 0.0


def build(events, seconds):
    out = np.zeros(int(seconds * SR))
    make = dict(swing=swing, clash=clash, slash=slash, kick=kick, thud=thud, roar=roar, aura=aura)
    for e in events:
        x, lead = make[e["kind"]](**({"gain": e["gain"]} if "gain" in e else {}))
        a = max(int((e["t"] - lead) * SR), 0); n = min(len(x), len(out) - a)
        if n > 0: out[a:a + n] += x[:n]
    out += noise(seconds, 60, 300) * 0.02   # 空気の音(無音にしない)
    return np.tanh(out * 0.9)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    x = build(json.load(open(src)), float(sys.argv[3]) if len(sys.argv) > 3 else 27.0)
    assert np.isfinite(x).all() and np.abs(x).max() <= 1
    with wave.open(dst, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32000).astype("<i2").tobytes())
    print("ok", dst, round(len(x) / SR, 2), "s peak", round(float(np.abs(x).max()), 2))
