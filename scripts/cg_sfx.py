"""効果音を実録音(CC0)から並べる。
表(MIX)に無い種類は (0.7, 2秒, 頭=ファイル先頭) で鳴らす。環境音(ambience)は素材があれば全体に敷く。
使い方: python cg_sfx.py events.json SEフォルダ out.wav 秒数  → ffmpegで映像と結合"""
import sys, os, json, wave
import numpy as np

SR = 44100
# 種類: (音量, 最長秒, 頭合わせの方法)
MIX = dict(swing=(0.45, 0.9, "peak"), swing_whip=(0.45, 0.9, "peak"), clash=(0.75, 1.6, "onset"), slash=(0.85, 1.4, "onset"),
           kick=(0.95, 1.2, "onset"), thud=(0.7, 1.4, "onset"), roar=(0.7, 3.0, "start"), aura=(0.45, 3.4, "start"),
           flesh_tear=(0.7, 1.6, "start"), bone=(0.65, 1.2, "start"), draw=(0.6, 1.6, "start"), grind=(0.55, 4.0, "start"),
           ambience=(0.07, 60.0, "start"))


def load(path):
    with wave.open(path, "rb") as w:
        assert w.getframerate() == SR and w.getnchannels() == 1 and w.getsampwidth() == 2, path
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768


def fit(x, seconds, fade=0.15):
    """長すぎる音は切って、終わりをしぼる"""
    x = x[:int(seconds * SR)].copy()
    n = min(int(fade * SR), len(x))
    if n: x[-n:] *= np.linspace(1, 0, n)
    return x


def loop(x, seconds):
    """短い持続音は重ねながら繰り返す"""
    out = np.zeros(int(seconds * SR)); n = min(int(0.2 * SR), len(x) // 4)
    y = x.copy(); y[:n] *= np.linspace(0, 1, n); y[-n:] *= np.linspace(1, 0, n)
    a = 0
    while a < len(out):
        m = min(len(y), len(out) - a); out[a:a + m] += y[:m]; a += len(y) - n
    return fit(out, seconds, 0.25)


def build(events, folder, seconds):
    bank = {}
    for s in json.load(open(os.path.join(folder, "sources.json"), encoding="utf-8")):
        bank.setdefault(s["kind"], []).append((load(os.path.join(folder, s["file"])), s.get("onset", 0.0)))
    out = np.zeros(int(seconds * SR))
    used = {}

    def put(x, at, gain):
        a = int(at * SR)
        if a < 0: x, a = x[-a:], 0
        n = min(len(x), len(out) - a)
        if n > 0: out[a:a + n] += x[:n] * gain

    for e in sorted(events, key=lambda e: e["t"]) + ([dict(t=0, kind="ambience", dur=seconds)] if "ambience" in bank else []):
        kind = e["kind"]
        gain, longest, align = MIX.get(kind, (0.7, 2.0, "start"))
        k = used.get(kind, 0); used[kind] = k + 1
        x, onset = bank[kind][k % len(bank[kind])]
        gain *= 0.5 + 0.5 * e.get("gain", 1.0)
        if kind in ("grind", "ambience"):
            if kind == "grind": x, onset = bank[kind][min(2, len(bank[kind]) - 1)]   # grind_3が持続音向き
            put(loop(x, e["dur"] + (0.2 if kind == "grind" else 0)), e["t"], gain)
            continue
        if kind == "bone":   # 単発の骨の音を重ねて、引き抜く連続音にする
            for i, (y, _) in enumerate(bank[kind]):
                put(fit(y, longest), e["t"] + i * 0.27, gain * 0.8)
            continue
        x = fit(x, longest)
        lead = onset if align == "onset" else np.argmax(np.convolve(np.abs(x), np.ones(800) / 800, "same")) / SR if align == "peak" else 0
        put(x, e["t"] - lead, gain)
    out = np.tanh(out * 1.1)
    return out / np.abs(out).max() * 0.89


if __name__ == "__main__":
    src, folder, dst, seconds = sys.argv[1:5]
    x = build(json.load(open(src)), folder, float(seconds))
    assert np.isfinite(x).all() and np.abs(x).max() <= 1
    with wave.open(dst, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print("ok", dst, round(len(x) / SR, 2), "s")
