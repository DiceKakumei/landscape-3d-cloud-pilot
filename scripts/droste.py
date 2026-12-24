"""CGの絵(四角い枠が正面を向いて1つ写ったもの)から、枠の中に同じ絵が続くDrosteのループ動画を作る。

python droste.py a.png --hole 700,300,1220,592 --still 0 --out t0.png        # 1コマ
python droste.py a.png b.png --hole auto --wind 1 --turns 2 --sec 10 --out x.mp4
python droste.py ... --part 3/20 --out part_03.mkv                           # 並列用(可逆。後でつなぐ)
python droste.py --check
--hole  枠の内側 x0,y0,x1,y1(画素)。auto はマゼンタ(#ff00ff)で塗った四角を探す
--outer 使う範囲(省略すると、枠と同じ縦横比で一番広く取る)
絵を2枚以上渡すと、段ごとに順に変わる(昼と夜など)。同じカメラ・同じ枠の位置で描いたものだけ。
"""
import argparse
import functools
import math
import subprocess

import cv2
import numpy as np

N, PHI = 32, .7  # 1コマの標本数、渦の切れ目を画面の端からずらす角度


def read(path):
    a = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)  # 日本語のパスでも読める
    assert a is not None, f"読めない: {path}"
    return a


def save(path, a):
    cv2.imencode(".png", a)[1].tofile(path)


def find_hole(a):
    b, g, r = (a[..., i].astype(int) for i in range(3))
    key = ((np.minimum(b, r) - g > 90) & (abs(b - r) < 70)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(key)
    assert n > 1, "マゼンタの四角が無い"
    x, y, w, h, area = st[1 + st[1:, cv2.CC_STAT_AREA].argmax()]
    assert area / (w * h) > .97, f"枠が四角でない(埋まり {area / (w * h):.2f})。傾き・角の丸み・手前の物をなくす"
    return x - 1, y - 1, x + w + 1, y + h + 1  # にじんだ縁まで覆う


class Droste:
    def __init__(self, imgs, hole, outer=None, size=(960, 540), wind=1, turns=0, sec=10., fps=30, shutter=None):
        H, W = imgs[0].shape[:2]
        assert all(i.shape == imgs[0].shape for i in imgs), "絵の大きさがそろっていない"
        x0, y0, x1, y1 = map(float, hole)
        if outer is None:  # 枠と相似で、枠を同じ割合の位置に含む一番大きい範囲
            assert min(x0, y0, W - x1, H - y1) > 0, "枠が絵の端に触れている"
            s = min(W / (x1 - x0), H / (y1 - y0))
            w, h = s * (x1 - x0), s * (y1 - y0)
            ox, oy = (W - w) * x0 / (W - x1 + x0), (H - h) * y0 / (H - y1 + y0)
            outer = ox, oy, ox + w, oy + h
        X0, Y0, X1, Y1 = map(float, outer)
        assert X0 < x0 and Y0 < y0 and X1 > x1 and Y1 > y1, "枠が使う範囲からはみ出している"
        s = (X1 - X0) / (x1 - x0)
        r = (Y1 - Y0) / (y1 - y0) / s
        assert abs(r - 1) < .02, f"枠と使う範囲の縦横比が {abs(r - 1):.1%} 違う"
        self.s, self.L, self.unit = s, math.log(s), X1 - X0
        self.cx, self.cy = X0 + (x0 - X0) / (1 - 1 / s), Y0 + (y0 - Y0) / (1 - 1 / s)  # 縮む中心
        self.box = tuple(v / self.unit for v in (self.cx - X0, X1 - self.cx, self.cy - Y0, Y1 - self.cy))
        self.hole = tuple(round(v) for v in (x0, y0, x1, y1))
        self.size, self.wind, self.turns, self.sec, self.fps = size, wind, turns, sec, fps
        self.k, self.loop = len(imgs), round(sec * fps)
        step = abs(turns) * 360 / self.loop  # 1コマに回る角度。ブレは1.5度まで(それ以上は文字と絵柄がつぶれた)
        self.shutter = shutter if shutter is not None else min(.5, 1.5 / step if step else .5)
        assert H * self.k < 32767, "絵が大きすぎる(高さ×枚数が OpenCV の上限 32767 を超える)"
        self.h, self.imgs = H, np.vstack([self.nest(i.copy()) for i in imgs])  # 縦に積む
        self.sharp = self.unit / size[0] / s  # 一番粗い所で、出力1画素に使える原版の画素数

    def nest(self, a):
        """枠の中を、その絵自身の縮小で埋める"""
        h, w = a.shape[:2]
        x0, y0, x1, y1 = self.hole
        q = 1 - 1 / self.s
        m = np.float32([[1 / self.s, 0, (self.cx - .5) * q], [0, 1 / self.s, (self.cy - .5) * q]])  # 画素の中心は .5
        for _ in range(math.ceil(math.log(self.unit) / self.L)):
            small = cv2.warpAffine(cv2.GaussianBlur(a, (0, 0), .34 * self.s), m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            a[y0:y1, x0:x1] = small[y0:y1, x0:x1]
        return a

    @functools.lru_cache(16)
    def polar(self, i):
        W, H = self.size
        x, y = np.meshgrid((np.arange(W) + (i % 4 + .5) / 4) / W - .5, ((np.arange(H) + (i // 4 + .5) / 4) / H - .5) * H / W)
        return (.5 * np.log(x * x + y * y + 1e-18)).astype(np.float32), np.arctan2(y, x).astype(np.float32)

    def look(self, lr, th0, p):
        """画面の位置と、1周のうちの割合 p → 原版の位置(縮む中心が0、範囲の幅が1)と、何枚目の絵か"""
        L, wind = self.L, self.wind
        t, a = p * self.k, -wind * L / math.tau
        raw = np.mod(th0 - math.tau * self.turns * p + math.pi, math.tau) - math.pi
        th = raw + wind * PHI
        m, ang = np.exp(lr - a * th - t * L), th + a * lr
        u, v = m * np.cos(ang), m * np.sin(ang)
        l, r, o, b = self.box
        room = -np.log(np.maximum.reduce([-u / l, u / r, -v / o, v / b]) + 1e-12) / L
        fine = (math.log(math.hypot(1, a)) - a * th) / L - t
        k = self.s ** np.floor(np.minimum(room, 1e-4 - fine))
        return u * k, v * k, np.mod(np.floor(room) + wind * raw / math.tau, self.k)

    def frame(self, f):
        acc = np.zeros((self.size[1], self.size[0], 3), np.float32)
        for i in range(N):
            lag = ((i * 7) % N + .5) / N - .5
            u, v, d = self.look(*self.polar(i % 16), (f + lag * self.shutter) / self.loop)
            x, y = (u * self.unit + self.cx - .5).astype(np.float32), (v * self.unit + self.cy - .5).astype(np.float32)
            y = np.clip(y, 0, self.h - 1.01)  # 積んだ隣の絵を拾わない
            get = lambda j: cv2.remap(self.imgs, x, (y + j * self.h).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            if self.k == 1:
                acc += get(0)
                continue
            i0 = np.floor(d) % self.k
            mix = d - np.floor(d)
            mix = (mix * mix * (3 - 2 * mix))[..., None].astype(np.float32)
            p, q = get(i0), get((i0 + 1) % self.k)
            acc += p + (q - p) * mix
        return np.clip(acc / N + .5, 0, 255).astype(np.uint8)


def check():
    a = np.full((540, 960, 3), 90, np.uint8)
    cv2.rectangle(a, (300, 100), (699, 324), (255, 0, 255), -1)  # 中心から外れた枠
    hole = find_hole(a)
    assert max(abs(p - q) for p, q in zip(hole, (300, 100, 700, 325))) <= 1, hole
    for wind in (-1, 0, 1, 2):
        for k in (1, 3):
            d = Droste([a] * k, hole, size=(320, 180), wind=wind, turns=3)
            lr, th = d.polar(5)
            away = np.abs(np.abs(th) - math.pi) > .02
            p, q = d.look(lr, th, 0), d.look(lr, th, 1)
            z = np.log(np.hypot(p[0], p[1]) / np.hypot(q[0], q[1])) / d.L
            # 段のちょうど境目の画素は、丸めで隣の段に落ちることがある
            assert np.percentile(np.abs(z - np.round(z))[away], 99.5) < 1e-3, "1周後に絵が戻らない"
            e = np.abs(p[2] - q[2])
            assert np.percentile(np.minimum(e, k - e)[away], 99.5) < 1e-3, "1周後に何枚目かが戻らない"
            l, r, o, b = d.box
            assert (p[0] > -l - 1e-3).all() and (p[0] < r + 1e-3).all() and (p[1] > -o - 1e-3).all() and (p[1] < b + 1e-3).all(), "範囲の外を見ている"
    print("ok")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", nargs="*")
    p.add_argument("--hole", default="auto"); p.add_argument("--outer"); p.add_argument("--out")
    p.add_argument("--size", default="960x540")
    p.add_argument("--wind", type=int, default=1, help="渦のひねり。0=まっすぐ、1=Escher風、2=二重。整数だけが継ぎ目なし")
    p.add_argument("--turns", type=int, default=0, help="1周の間に画面が回る回数。負で逆回り")
    p.add_argument("--sec", type=float, default=10, help="1周の秒数")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--shutter", type=float)
    p.add_argument("--part", default="0/1")
    p.add_argument("--still", type=float, help="この秒の1コマを png で")
    p.add_argument("--check", action="store_true")
    o = p.parse_args()
    if o.check:
        raise SystemExit(check())
    imgs = [read(f) for f in o.src]
    hole = find_hole(imgs[0]) if o.hole == "auto" else [float(v) for v in o.hole.split(",")]
    d = Droste(imgs, hole, o.outer and [float(v) for v in o.outer.split(",")], tuple(map(int, o.size.split("x"))), o.wind, o.turns, o.sec, o.fps, o.shutter)
    print(f"枠 {d.hole} 1段 1/{d.s:.2f} 中心 ({d.cx:.0f},{d.cy:.0f}) 1周 {d.loop}コマ ブレ {d.shutter:.2f} 細かさ {d.sharp:.2f}" + (" ← 1未満。甘く写る所が出る。原版を大きく描く" if d.sharp < 1 else ""))
    if o.still is not None:
        save(o.out, d.frame(o.still * o.fps))
        raise SystemExit
    k, n = map(int, o.part.split("/"))
    enc = ["-c:v", "libx264rgb", "-crf", "0", "-preset", "ultrafast"] if n > 1 else ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-bf", "0", "-movflags", "+faststart"]
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", o.size, "-r", str(o.fps), "-i", "-", *enc, o.out], stdin=subprocess.PIPE)
    for f in range(d.loop * k // n, d.loop * (k + 1) // n):
        ff.stdin.write(d.frame(f).tobytes())
    ff.stdin.close()
    assert ff.wait() == 0, "ffmpeg が失敗"
