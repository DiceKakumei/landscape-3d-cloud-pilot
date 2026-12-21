"""Drosteのひねり+回転+段ごとの昼夜。droste_warp.py の式に、画面の回転と時間帯の選び分けを足したもの。

python droste_spin.py 原版のフォルダ 出力 --part 0/20     # 出力.mp4 に、全コマの 0/20 番目の区間を書く(並列用)
python droste_spin.py 原版のフォルダ 出力.png --still 3.2  # 3.2秒のコマを1枚
python droste_spin.py --check
原版のフォルダには zoom_droste.py の帯(時間帯*100000 + 帯の数*1000 + 何本目 .png)を置く。
1周 = 5段(時間帯が一巡) * SEC 秒。回転は時計回り(渦が吸い込まれて見える向き)。
"""
import argparse
import functools
import math
import os
import pathlib
import subprocess

import cv2
import numpy as np

S, L, PHI = 2.2, math.log(2.2), .7
SPEED = float(os.environ.get("SPEED") or 1)  # 再生の速さ。.25 なら1周100秒
FPS, SEC, HOURS, TURNS = 60, 5 / SPEED, 5, 2 * SPEED  # TURNS = 1秒の回転数
LOOP = round(FPS * SEC * HOURS)
W, H, N = 960, 540, 32
SHUTTER = min(.12 / SPEED, .5)  # 1コマのうち、ブレとして写る割合。等速の .35 では絵柄と文字がつぶれた
# 壁1枚の四辺(縮む中心から、画面の横幅を1として)。額縁の内側の縁が重なる分だけ狭める
LIP = .0264 / 12.8
LEFT, TOP, BOTTOM = .5 - LIP, .4413333 * .5625 - LIP, (1 - .4413333) * .5625 - LIP


def load(folder):
    """5つの時間帯の原版を縦に積んだ1枚"""
    out = []
    for k in range(HOURS):
        fs = sorted((f for f in pathlib.Path(folder).rglob("*.png") if int(f.stem) // 100000 == k), key=lambda f: int(f.stem))
        n = int(fs[0].stem) % 100000 // 1000
        assert len(fs) == n, f"時間帯{k}: 帯が {len(fs)}/{n}"
        bands = []
        for i, f in enumerate(fs):
            a = cv2.imdecode(np.fromfile(f, np.uint8), cv2.IMREAD_COLOR)
            h = a.shape[0] // n
            bands.append(a[i * h:(i + 1) * h].copy())
        out.append(nest(np.vstack(bands)))
    return np.vstack(out)


def nest(a):
    """額縁の中を、その絵自身の 1/S で置き換える。画面上の太さで描いた線や筆あとも、これで完全な入れ子になる"""
    h, w = a.shape[:2]
    assert h / w > 2 * BOTTOM, "原版の縦が足りない(壁の下端が切れている)"
    cx, cy = w / 2 - .5, h / 2 - .5
    x0, x1 = (int(round(cx + s * LEFT / S * w)) for s in (-1, 1))
    y0, y1 = int(round(cy - TOP / S * w)), int(round(cy + BOTTOM / S * w))
    for _ in range(9):
        small = cv2.warpAffine(cv2.GaussianBlur(a, (0, 0), .75), np.float32([[1 / S, 0, cx - cx / S], [0, 1 / S, cy - cy / S]]), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        a[y0:y1, x0:x1] = small[y0:y1, x0:x1]
    return a


@functools.lru_cache(16)
def polar(i):
    """i 番目の標本の画素位置(4x4 の格子でずらす)を極座標で"""
    x, y = np.meshgrid((np.arange(W) + (i % 4 + .5) / 4) / W - .5, ((np.arange(H) + (i // 4 + .5) / 4) / H - .5) * H / W)
    return (.5 * np.log(x * x + y * y + 1e-18)).astype(np.float32), np.arctan2(y, x).astype(np.float32)


def look(lr, th0, sec, wind):
    """画面の位置 → 原版の位置 (u, v) と時間帯(0〜5の実数)"""
    t, a = sec / SEC, -wind * L / math.tau
    raw = np.mod(th0 - math.tau * TURNS * sec + math.pi, math.tau) - math.pi
    th = raw + wind * PHI
    m, ang = np.exp(lr - a * th - t * L), th + a * lr
    u, v = m * np.cos(ang), m * np.sin(ang)
    room = -np.log(np.maximum(np.maximum(np.abs(u) / LEFT, -v / TOP), v / BOTTOM) + 1e-12) / L
    level = np.floor(room)
    fine = (math.log(math.hypot(1, a)) - a * th) / L - t
    k = S ** np.floor(np.minimum(room, 1e-4 - fine))
    return u * k, v * k, np.mod(level + wind * raw / math.tau, HOURS)  # 切れ目では level と raw の跳びが打ち消し合う


def frame(img, f, wind=2):
    h, w = img.shape[0] // HOURS, img.shape[1]
    acc = np.zeros((H, W, 3), np.float32)
    for i in range(N):
        lag = ((i * 7) % N + .5) / N - .5  # 時間のずれと画素のずれが同じ向きに並ばないように混ぜる
        u, v, d = look(*polar(i % 16), (f + lag * SHUTTER) / FPS, wind)
        x, y = (u * w + w / 2 - .5).astype(np.float32), (v * w + h / 2 - .5).astype(np.float32)
        y = np.clip(y, 0, h - 1.01)
        i0 = np.floor(d) % HOURS
        mix = d - np.floor(d)
        mix = (mix * mix * (3 - 2 * mix))[..., None].astype(np.float32)
        a, b = (cv2.remap(img, x, (y + q * h).astype(np.float32), cv2.INTER_LINEAR).astype(np.float32) for q in (i0, (i0 + 1) % HOURS))
        acc += a + (b - a) * mix
    return np.clip(acc / N + .5, 0, 255).astype(np.uint8)


def check():
    lr, th = polar(5)
    away = np.abs(np.abs(th) - math.pi) > .02
    for wind in (0, 1, 2):
        a, b = look(lr, th, 0, wind), look(lr, th, SEC * HOURS, wind)
        z = np.log(np.hypot(a[0], a[1]) / np.hypot(b[0], b[1])) / L
        assert np.abs(z - np.round(z))[away].max() < 1e-3, "1周後に絵が戻らない"
        d = np.abs(a[2] - b[2])
        assert np.percentile(np.minimum(d, HOURS - d)[away], 99.5) < 1e-3, "1周後に時間帯が戻らない"
        n = look(np.full(2, -1.5, np.float32), np.array([math.pi - 1e-4, -math.pi + 1e-4], np.float32), 0, wind)[2]
        d = abs(n[0] - n[1])
        assert min(d, HOURS - d) < 1e-2, "切れ目で時間帯が跳ぶ"
    print("ok")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", nargs="?"); p.add_argument("out", nargs="?")
    p.add_argument("--wind", type=int, default=2)
    p.add_argument("--part", default="0/1")
    p.add_argument("--still", type=float)
    p.add_argument("--check", action="store_true")
    o = p.parse_args()
    if o.check:
        raise SystemExit(check())
    img = load(o.src)
    if o.still is not None:
        cv2.imencode(".png", frame(img, o.still * FPS, o.wind))[1].tofile(o.out)
        raise SystemExit
    k, n = map(int, o.part.split("/"))
    # 区間ごとは可逆で書き、最後にまとめて圧縮する(区間の境目で画質が変わらないように)
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264rgb", "-crf", "0", "-preset", "ultrafast", o.out], stdin=subprocess.PIPE)
    for f in range(LOOP * k // n, LOOP * (k + 1) // n):
        ff.stdin.write(frame(img, f, o.wind).tobytes())
    ff.stdin.close()
    assert ff.wait() == 0, "ffmpeg が失敗"
