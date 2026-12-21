"""Drosteの原版1枚(zoom_droste.py の0コマ目)から、ループするズームを作る。

python droste_warp.py 原版.png 出力.mp4 --wind 0   # ひねりなし
python droste_warp.py 原版.png 出力.mp4 --wind 1   # Escher風。整数だけが継ぎ目なし(2 は元作品の初期値)
python droste_warp.py 帯のフォルダ 原版.png --join    # 並列で描いた帯 を1枚にする
python droste_warp.py --check                      # 数式の自己検査
式は元作品のシェーダと同じ: z = (1, -wind*L/2pi) * log(q) - t*L、はみ出したら 1/S ずつ内側へ折り返す。
"""
import argparse
import functools
import math
import pathlib
import subprocess

import cv2
import numpy as np

S, L = 2.2, math.log(2.2)


@functools.lru_cache(1)
def polar(w, h, wind, ss, phi=.7):
    x, y = np.meshgrid((np.arange(w * ss) + .5) / (w * ss) - .5, ((np.arange(h * ss) + .5) / (h * ss) - .5) * h / w)
    return (.5 * np.log(x * x + y * y + 1e-18)).astype(np.float32), (np.arctan2(y, x) + wind * phi).astype(np.float32)


def source(w, h, t, wind, ss):
    """出力の画素 → 原版の位置(中心が0、画面の横幅が1)。y は下向き"""
    lr, th = polar(w, h, wind, ss)
    a = -wind * L / math.tau
    m, ang = np.exp(lr - a * th - t * L), th + a * lr
    u, v = m * np.cos(ang), m * np.sin(ang)
    # 段を整数だけずらしても絵は同じ。原版からはみ出さず、細かさが足りる段を選ぶ(甘い段を混ぜると、継ぎ目や境界で鮮明さが跳ぶ)
    room = -np.log(np.maximum(np.abs(u) / .499, np.abs(v) / (.499 * h / w)) + 1e-12) / L
    fine = math.log(math.hypot(1, a)) / L + (-a * th - t * L) / L  # 出力1画素が原版の何画素か(S を底とする対数。0 = 原版の幅/出力の幅)
    k = np.floor(np.minimum(room, 1e-4 - fine) + 1e-6)
    return u * S ** k, v * S ** k


def frame(img, w, h, t, wind, ss):
    u, v = source(w, h, t, wind, ss)
    H, W = img.shape[:2]
    big = cv2.remap(img, (u * W + W / 2 - .5).astype(np.float32), (v * W + H / 2 - .5).astype(np.float32), cv2.INTER_CUBIC)
    return cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA)


def check():
    for wind in (0, 1, 2):
        a, b = (np.stack(source(320, 180, t, wind, 1)) for t in (0, 1))
        r = np.log(np.hypot(*a) / np.hypot(*b)) / L  # 1周後は、段がちょうど整数だけずれる
        turn = np.abs(np.angle((a[0] + 1j * a[1]) / (b[0] + 1j * b[1])))
        assert np.abs(r - np.round(r)).max() < 1e-4 and turn.max() < 1e-4, wind
        # 左の切れ目(偏角±pi)の上下で、同じ所を見ているか
        n = a[0][89:91, :150] + 1j * a[1][89:91, :150]
        q = np.log(np.abs(n[0] / n[1])) / L
        assert np.abs(q - np.round(q)).max() < .15, (wind, np.abs(q - np.round(q)).max())
    print("ok")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", nargs="?"); p.add_argument("out", nargs="?")
    p.add_argument("--wind", type=int, default=0)
    p.add_argument("--loop", type=int, default=150, help="1周のコマ数(30fps)")
    p.add_argument("--laps", type=int, default=4)
    p.add_argument("--size", default="960x540")
    p.add_argument("--still", type=float, help="この t(0〜1)の1枚だけ png で出す")
    p.add_argument("--join", action="store_true")
    p.add_argument("--check", action="store_true")
    o = p.parse_args()
    if o.check:
        raise SystemExit(check())
    if o.join:
        fs = sorted(pathlib.Path(o.src).rglob("*.png"), key=lambda f: int(f.stem))  # 番号は 帯の数*1000 + 何本目
        img = [cv2.imdecode(np.fromfile(f, np.uint8), cv2.IMREAD_COLOR) for f in fs]
        assert len(img) == int(fs[0].stem) // 1000, "帯が足りない"
        n = img[0].shape[0] // len(img)
        cv2.imencode(".png", np.vstack([a[k * n:(k + 1) * n] for k, a in enumerate(img)]))[1].tofile(o.out)
        raise SystemExit
    img = cv2.imdecode(np.fromfile(o.src, np.uint8), cv2.IMREAD_COLOR)  # 日本語のパスでも読める
    w, h = map(int, o.size.split("x"))
    ss = 4  # 原版は出力の8.8倍幅(8448)。間引くと継ぎ目で鮮明さが跳ぶ
    if o.still is not None:
        cv2.imencode(".png", frame(img, w, h, o.still, o.wind, ss))[1].tofile(o.out)
        raise SystemExit
    raw = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", o.size, "-r", "30", "-i", "-",
                            "-vf", f"loop={o.laps - 1}:{o.loop}:0,setpts=N/30/TB", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
                            "-movflags", "+faststart", o.out], stdin=subprocess.PIPE)
    for f in range(o.loop):
        raw.stdin.write(frame(img, w, h, f / o.loop, o.wind, ss).tobytes())
    raw.stdin.close()
    assert raw.wait() == 0, "ffmpeg が失敗"
