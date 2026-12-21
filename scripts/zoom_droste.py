"""Droste(タイル壁の額縁の中に、同じ壁が入れ子で続く)。使い方は zoom_sando.py と同じ。16:9 専用。

寸法は元のアーティファクトの layout() から。1段 = 1/2.2。縮む中心(原点)は壁の上から .4413H。
光が太陽だけ・平行投影なので完全に自己相似。0コマ目の1枚から全コマを切り出せる(droste_warp.py)。
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import zoom_lib
from zoom_lib import C, M, Part, finish, link, material

S = 2.2
W, H, U = 12.8, 7.2, .1152
IW, IH, IX, IY = W / S, H / S, (W - W / S) / 2, .468 * H - H / S / 2
FY, B = IY / (1 - 1 / S), 3 * U
COLS = 15  # 元は14。看板とスライダーの段が両方まるごと入る格子にする
T, OY = W / COLS, .16
R = random.Random(11)

# 時間帯: (太陽の向き, 色, 強さ, 空の色, 強さ, ランプ)。コマ番号の10万の位で選ぶ。段ごとに変えるのは droste_warp.py
HOURS = [
    ((.50, .70, -.62), (1.0, .965, .90), 2.9, (.80, .88, 1.0), .42, 5.0),   # 真昼
    ((.80, .52, -.42), (1.0, .56, .22), 3.3, (1.0, .74, .52), .27, 5.0),    # 夕方
    ((.60, .70, -.50), (.52, .50, .95), .75, (.36, .42, .88), .36, 9.0),    # 日暮れ
    ((.50, .70, -.62), (.45, .58, 1.0), .16, (.20, .28, .62), .10, 24.0),   # ランプの夜
    ((-.70, .60, -.40), (1.0, .72, .62), 1.7, (.72, .74, .98), .40, 5.0),   # 朝
]
HOUR = ILLUST = 0
if zoom_lib.frames.isdigit():
    HOUR, code = divmod(int(zoom_lib.frames), 100000)
    ILLUST, HOUR = divmod(HOUR, 10)  # 100万の位が1ならイラスト調
    zoom_lib.frames = str(code)
aim, sun_col, sun_pow, sky_col, sky_pow, lamp_pow = HOURS[HOUR]

C.update(s=1 / S, haze=(1.0, .86, .60), haze_depth=1e6, haze_pow=3.0)  # 霞は段ごとに変わり、1枚から切り出すと継ぎ目でずれるので使わない
M.update(
    tile=material("白い釉薬", (.80, .83, .82), .13, .05, 1.1, .0010),
    slab=material("看板の釉薬", (.84, .85, .81), .13, .04, 1.1, .0010),
    grout=material("目地", (.30, .29, .26), .95, .25, 9, .004),
    deep=material("濃い青", (.011, .036, .185), .16, .45, 5),
    mid=material("中の青", (.085, .17, .42), .16, .30, 4),
    pale=material("薄い青", (.36, .47, .67), .16, .18, 3),
    ebony=material("黒檀", (.026, .016, .012), .18, .25, 9, .002),
    gilt=material("金箔", (.92, .58, .17), .26, .12, 7, .002, metal=.8),
    brass=material("真鍮", (.93, .63, .22), .28, .06, 6, .0006, metal=.6, stretch=(.2, 1, 8)),
    ink=material("刻み", (.035, .02, .006), .5, .1),
    lamp=material("灯り", (.9, .7, .4), .5, 0, glow=lamp_pow, lamp=((1.0, .80, .46), (1.0, .80, .46))),
)


def P(x, y, d=0.0):
    """元のページの座標(左上原点、下向き)→ 1組の座標。d は壁から手前への高さ"""
    return Vector((x - W / 2, -d, FY - y))


def minus(r, h):
    """長方形 r から h を除いた残り"""
    x0, y0, x1, y1 = r
    a, b, c, d = max(x0, h[0]), max(y0, h[1]), min(x1, h[2]), min(y1, h[3])
    if a >= c or b >= d:
        return [r]
    parts = [(x0, y0, x1, b), (x0, d, x1, y1), (x0, b, a, d), (c, b, x1, d)]
    return [q for q in parts if q[2] - q[0] > .02 and q[3] - q[1] > .02]


# ---------- 筆の線(1筆 = 太さの変わる帯) ----------
class Ink:
    def __init__(self):
        self.d = {k: ([], []) for k in ("pale", "mid", "deep")}
        self.at = lambda x, y, d: P(x, y, d)

    def poly(self, pts, col):
        vs, fs = self.d[col]
        n = len(vs)
        lift = {"pale": .0010, "mid": .0018, "deep": .0026}[col]
        vs += [self.at(x, y, lift) for x, y in pts]
        fs.append(tuple(range(n, n + len(pts))))

    def stroke(self, pts, w, col="deep", taper=True, closed=False):
        p = curve(pts, closed)
        n = len(p)
        a, b = [], []
        for i, (x, y) in enumerate(p):
            x0, y0 = p[(i - 1) % n] if closed else p[max(i - 1, 0)]
            x1, y1 = p[(i + 1) % n] if closed else p[min(i + 1, n - 1)]
            l = math.hypot(x1 - x0, y1 - y0) or 1
            k = w / 2 * ((.22 + .78 * math.sin(math.pi * (i / (n - 1)) ** .7)) if taper and not closed else 1 + .16 * math.sin(i * .9))
            a.append((x - (y1 - y0) / l * k, y + (x1 - x0) / l * k))
            b.append((x + (y1 - y0) / l * k, y - (x1 - x0) / l * k))
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            self.poly([a[i], a[j], b[j], b[i]], col)

    def blob(self, pts, col):
        self.poly(curve(pts, True), col)

    def dot(self, x, y, r, col="deep"):
        self.poly([(x + r * math.cos(k * math.tau / 14), y + r * math.sin(k * math.tau / 14)) for k in range(14)], col)

    def ring(self, r, w, col="deep"):
        self.stroke([(r * math.cos(k * math.tau / 24), r * math.sin(k * math.tau / 24)) for k in range(24)], w, col, closed=True)

    def done(self):
        for col, (vs, fs) in self.d.items():
            me = bpy.data.meshes.new(col)
            me.from_pydata(vs, [], fs)
            link("絵_" + col, me, col)


def curve(p, closed, k=6):
    """Catmull-Rom"""
    n, o = len(p), []
    g = (lambda i: p[i % n]) if closed else (lambda i: p[min(max(i, 0), n - 1)])
    for i in range(n if closed else n - 1):
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for j in range(k):
            t = j / k
            o.append(tuple(.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t ** 3) for q in (0, 1)))
    return o if closed else o + [p[-1]]


I = Ink()


# ---------- 図柄(-1〜1 の正方形、y は下向き) ----------
def petal(a, r0, r1, w, col, line=True):
    c, s = math.cos(a), math.sin(a)
    f = lambda u, v: (c * u - s * v, s * u + c * v)
    m = (r0 + r1) / 2
    out = [f(r0, 0), f(m, w), f(r1, 0), f(m, -w)]
    I.blob(out, col)
    if line:
        I.stroke(out, .035, closed=True)
        I.stroke([f(r0, 0), f(m, w * .1), f(r1 * .86, 0)], .028)


def leaf(x, y, a, l, w, col="mid"):
    c, s = math.cos(a), math.sin(a)
    f = lambda u, v: (x + c * u - s * v, y + s * u + c * v)
    I.blob([f(0, 0), f(l * .45, w), f(l, 0), f(l * .45, -w)], col)
    I.stroke([f(0, 0), f(l * .5, w * .2), f(l, 0)], .03)


def tulip():
    I.stroke([(0, .72), (.03, .3), (0, -.05)], .06)
    for s in (-1, 1):
        leaf(0, .62, -math.pi / 2 + s * .75, .78, .13)
        I.stroke([(0, .3), (s * .22, .1), (s * .42, .02)], .04)
        I.blob([(s * .42, .04), (s * .33, -.14), (s * .47, -.3), (s * .57, -.12)], "mid")
        I.stroke([(s * .42, .04), (s * .33, -.14), (s * .47, -.3), (s * .57, -.12)], .03, closed=True)
    I.blob([(0, .02), (-.27, -.12), (-.3, -.66), (0, -.5), (.3, -.66), (.27, -.12)], "pale")
    I.blob([(0, .0), (-.13, -.25), (0, -.74), (.13, -.25)], "mid")
    for s in (-1, 1):
        I.stroke([(0, .02), (s * .27, -.12), (s * .32, -.4), (s * .27, -.7)], .055)
        I.stroke([(s * .27, -.7), (s * .16, -.52), (s * .08, -.36)], .04)
    I.stroke([(0, .0), (-.13, -.25), (0, -.76), (.13, -.25)], .035, closed=True)


def rosette():
    n = R.choice((6, 8))
    for k in range(n):
        petal((k + .5) * math.tau / n, .2, .58, .07, "mid", False)
    for k in range(n):
        petal(k * math.tau / n, .15, .72, .17 if n == 6 else .13, "pale")
        petal(k * math.tau / n, .16, .42, .07, "mid", False)
    I.dot(0, 0, .15, "pale"); I.ring(.15, .045); I.dot(0, 0, .06)


def star():
    for k in range(8):
        a = k * math.tau / 8
        r, q = (.76, .15) if k % 2 == 0 else (.56, .12)
        tip = (r * math.cos(a), r * math.sin(a))
        for s, col in ((1, "deep"), (-1, "pale")):
            side = (q * 1.6 * math.cos(a + s * .39), q * 1.6 * math.sin(a + s * .39))
            I.poly([(0, 0), tip, side], col)
            I.stroke([tip, side], .025, taper=False)
    I.ring(.84, .035); I.dot(0, 0, .055, "pale")


def water(y):
    for k in range(3):
        w = .62 - k * .17
        I.stroke([(-w + q * w / 3, y + k * .12 + (.022 if q % 2 else -.022)) for q in range(7)], .045, "deep" if k == 0 else "mid")


def ship():
    I.blob([(-.52, .2), (0, .24), (.56, .12), (.4, .42), (-.36, .42)], "mid")
    I.stroke([(-.54, .19), (0, .25), (.58, .1)], .055); I.stroke([(-.52, .2), (-.36, .42), (.4, .42), (.56, .12)], .05)
    for x, h, w in ((-.24, .62, .2), (.14, .74, .24)):
        I.stroke([(x, .24), (x, .25 - h - .2)], .04)
        for a, b in ((.0, .45), (.5, .92)):
            y0, y1, q = .12 - a * h, .12 - b * h, w * (1 - a * .35)
            I.blob([(x - q, y0), (x + q * .9, y0), (x + q * .95, (y0 + y1) / 2), (x + q * .7, y1), (x - q * .7, y1), (x - q * .7, (y0 + y1) / 2)], "pale")
            I.stroke([(x - q, y0), (x + q * .9, y0)], .035); I.stroke([(x + q * .9, y0), (x + q, (y0 + y1) / 2), (x + q * .7, y1), (x - q * .7, y1)], .035)
        I.stroke([(x, .05 - h), (x + .1, .02 - h), (x + .2, .06 - h)], .05)
    water(.5); I.ring(.88, .05)


def windmill():
    I.blob([(-.62, .56), (-.2, .46), (.3, .5), (.62, .56), (.2, .66), (-.3, .66)], "mid")
    I.poly([(-.2, .54), (-.12, -.1), (.12, -.1), (.2, .54)], "pale")
    I.poly([(.03, .54), (.03, -.1), (.12, -.1), (.2, .54)], "mid")
    I.stroke([(-.2, .54), (-.12, -.1)], .04); I.stroke([(.2, .54), (.12, -.1)], .04)
    I.blob([(-.14, -.1), (-.08, -.26), (.08, -.26), (.14, -.1)], "deep")
    I.poly([(-.05, .54), (-.05, .36), (.05, .36), (.05, .54)], "deep")
    for k in range(4):
        a = .55 + k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        f = lambda u, v: (c * u - s * v, -.16 + s * u + c * v)
        I.poly([f(.14, .02), f(.6, .02), f(.6, .15), f(.14, .13)], "pale")
        I.stroke([f(0, 0), f(.62, 0)], .04, taper=False)
        I.stroke([f(.14, .13), f(.6, .15)], .022)
        for u in (.14, .29, .44, .6):
            I.stroke([f(u, 0), f(u, .14)], .022)
    I.dot(0, -.16, .05); I.ring(.88, .05)


def bird():
    I.blob([(-.42, -.2), (-.3, -.36), (-.12, -.28), (.14, -.08), (.42, .1), (.16, .26), (-.14, .22), (-.34, .02)], "pale")
    I.blob([(-.1, -.14), (.2, -.08), (.56, .16), (.14, .12)], "mid")
    I.stroke([(-.4, -.22), (-.28, -.37), (-.1, -.26), (.16, -.08), (.74, .24)], .055)
    I.stroke([(-.42, -.2), (-.34, .04), (-.12, .23), (.16, .26), (.42, .12), (.7, .32)], .05)
    I.stroke([(-.08, -.14), (.1, .1), (.54, .16)], .04)
    I.poly([(-.41, -.27), (-.62, -.2), (-.41, -.17)], "deep")
    I.dot(-.29, -.24, .035)
    for x in (-.06, .08):
        I.stroke([(x, .24), (x - .02, .46)], .03)
    I.stroke([(-.66, .52), (-.2, .46), (.3, .5), (.66, .4)], .065)
    for x, a in ((-.5, .9), (.36, .7), (.52, -.8), (-.3, -2.4)):
        leaf(x, .48, a, .24, .06)


def fish():
    I.blob([(-.62, 0), (-.3, -.26), (.12, -.24), (.4, -.02), (.12, .22), (-.3, .24)], "pale")
    I.blob([(-.5, -.08), (-.2, -.22), (.14, -.2), (.36, -.04), (0, -.06)], "mid")
    I.stroke([(-.64, .0), (-.3, -.27), (.12, -.25), (.42, -.02), (.72, .26)], .055)
    I.stroke([(-.64, .0), (-.3, .25), (.12, .23), (.42, -.02), (.72, -.28)], .05)
    I.stroke([(.72, -.28), (.6, 0), (.72, .26)], .045)
    I.blob([(-.18, -.25), (.02, -.44), (.18, -.22)], "mid"); I.stroke([(-.18, -.25), (.02, -.45), (.18, -.22)], .04)
    I.stroke([(-.34, -.2), (-.26, 0), (-.34, .2)], .04); I.dot(-.46, -.05, .04)
    for x in (-.14, .0, .14):
        I.stroke([(x, -.12), (x + .06, 0), (x, .12)], .03)
    water(.5)


def corner(sx, sy):
    """四隅の花の1/4。4枚集まると1輪になる"""
    for k in range(3):
        a = (k + .5) * math.pi / 6
        c, s = math.cos(a), math.sin(a)
        f = lambda u, v: (sx * (1 - (c * u - s * v)), sy * (1 - (s * u + c * v)))
        I.blob([f(.10, 0), f(.26, .055), f(.37, 0), f(.26, -.055)], "mid" if k != 1 else "deep")
    I.poly([(sx, sy)] + [(sx * (1 - .085 * math.cos(k * math.pi / 12)), sy * (1 - .085 * math.sin(k * math.pi / 12))) for k in range(7)], "deep")
    I.dot(sx * .69, sy * .69, .026)


KINDS = [tulip, rosette, star, ship, windmill, bird, fish]

# ---------- タイル ----------
hole = (IX - B * .5, IY - B * .5, IX + IW + B * .5, IY + IH + B * .5)
frame = (IX - B, IY - B, IX + IW + B, IY + IH + B)
plate = (W / 2 - 6.75 * U, frame[3] + 1.5 * U, W / 2 + 6.75 * U, frame[3] + 5 * U)
lamp = (W / 2 - 10 * U, frame[1] - 1.35 * U, W / 2 + 10 * U, frame[1] - .3 * U)
slabs = [(4 * T, OY, 11 * T, OY + T), (5 * T, OY + 7 * T, 10 * T, OY + 8 * T)]  # 看板、スライダー
hit = lambda a, b, pad=0: a[0] < b[2] - pad and a[2] > b[0] + pad and a[1] < b[3] - pad and a[3] > b[1] + pad

tiles, slab = Part("タイル", "tile", .011, 3), Part("看板", "slab", .016, 3)
G = .008
blank = set()
cells = [(r, c) for r in range(-1, 9) for c in range(COLS)]
for r, c in cells:
    q = (c * T, OY + r * T, c * T + T, OY + r * T + T)
    if any(hit(q, s, .01) for s in slabs):
        blank.add((r, c))
prev = {}
for r, c in cells:
    if (r, c) in blank:
        continue
    q = (c * T, OY + r * T, c * T + T, OY + r * T + T)
    v = (q[0], max(q[1], 0), q[2], min(q[3], H))
    a, b = R.uniform(-.007, .007), R.uniform(-.007, .007)
    cx, cy = c * T + T / 2, OY + r * T + T / 2
    parts = minus(v, hole)
    if len(parts) == 2:  # 額縁の角にかかるタイル。2枚に割ると目地が1本余るので、L字の1枚にする
        hx, hy = (hole[0] if hole[0] > v[0] else hole[2]), (hole[1] if hole[1] > v[1] else hole[3])
        x0, y0, x1, y1 = v[0] + G, v[1] + G, v[2] - G, v[3] - G
        L6 = []
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            if hole[0] < x < hole[2] and hole[1] < y < hole[3]:
                L6 += [(hx, y), (hx, hy), (x, hy)] if (x > hx) != (y > hy) else [(x, hy), (hx, hy), (hx, y)]
            else:
                L6.append((x, y))
        lean = lambda x, y, d: P(x, y, d) + Vector((0, (x - cx) * b + (y - cy) * a, 0))
        tiles.prism([[lean(x, y, d) for x, y in L6] for d in (0, -.08)])
        parts = []
    for x0, y0, x1, y1 in parts:
        o = P((x0 + x1) / 2, (y0 + y1) / 2) - P(cx, cy)
        loc = P((x0 + x1) / 2, (y0 + y1) / 2, -.04) + Vector((0, o.x * b - o.z * a, 0))
        tiles.box((x1 - x0 - 2 * G, .08, y1 - y0 - 2 * G), loc, (a, 0, b))
    k = R.randrange(len(KINDS))
    while k in (prev.get((r - 1, c)), prev.get((r, c - 1))):
        k = R.randrange(len(KINDS))
    prev[r, c] = k
    flip, size = R.choice((-1, 1)), R.uniform(.60, .66)
    if KINDS[k] in (ship, windmill):
        flip = 1

    def place(sc, fl=1):
        def at(x, y, d):
            dx, dy = x * sc * fl * T / 2, y * sc * T / 2
            p = P(cx + dx, cy + dy, d + .0006)
            p.y += dx * b + dy * a
            return p
        return at
    whole = v == q and not any(hit(q, z, .10) for z in (frame, plate, lamp))
    if whole:
        I.at = place(size, flip)
        KINDS[k]()
    I.at = place(.985)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        px, py = cx + sx * T / 2, cy + sy * T / 2
        rad = .2 * T
        near = [(r + min(sy, 0) + i, c + min(sx, 0) + j) for i in (0, 1) for j in (0, 1)]
        if any(n in blank for n in near) or not (rad < px < W - rad and rad < py < H - rad):
            continue
        if any(hit((px - rad, py - rad, px + rad, py + rad), z) for z in (frame, plate, lamp)):
            continue
        corner(sx, sy)

# ---------- 看板とスライダー ----------
for x0, y0, x1, y1 in slabs:
    slab.box((x1 - x0 - 2 * G, .08, y1 - y0 - 2 * G), P((x0 + x1) / 2, (y0 + y1) / 2, -.034))
    w, h = (x1 - x0) / 2, (y1 - y0) / 2
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    I.at = lambda x, y, d: P(cx + x, cy + y, d + .0066)
    for m, t, col in ((.07, .026, "deep"), (.115, .010, "mid")):
        for s in (-1, 1):
            I.stroke([(-w + .3, s * (h - m)), (0, s * (h - m)), (w - .3, s * (h - m))], t, col, taper=False)
            I.stroke([(s * (w - m), -h + .3), (s * (w - m), 0), (s * (w - m), h - .3)], t, col, taper=False)
    for sx in (-1, 1):
        for sy in (-1, 1):
            f = lambda u, v: (sx * (w - u), sy * (h - v))
            I.stroke([f(.3, .07), f(.14, .08), f(.09, .16), f(.16, .22), f(.22, .17), f(.17, .14)], .035)
            for a, l in ((.12, .26), (.55, .2), (1.02, .2), (1.45, .24)):
                I.blob([f(.12, .12), f(.12 + l * .5 * math.cos(a) - .025 * math.sin(a), .12 + l * .5 * math.sin(a) + .025 * math.cos(a)),
                        f(.12 + l * math.cos(a), .12 + l * math.sin(a)),
                        f(.12 + l * .5 * math.cos(a) + .025 * math.sin(a), .12 + l * .5 * math.sin(a) - .025 * math.cos(a))], "mid")
I.at = lambda x, y, d: P(x, y, d + .0066)
sx0, sy0, sx1, sy1 = slabs[1]
my = (sy0 + sy1) / 2
I.stroke([(sx0 + .55, my), (W / 2, my), (sx1 - .55, my)], .05, "mid", taper=False)
for k in range(9):
    x = sx0 + .55 + k * (sx1 - sx0 - 1.1) / 8
    I.stroke([(x, my + .09), (x, my + (.21 if k % 4 == 0 else .15))], .018)
tiles.done(); slab.done(); I.done()

grout = Part("目地", "grout", .001, 1)
for x0, y0, x1, y1 in minus((0, 0, W, H), hole):
    grout.box((x1 - x0, .04, y1 - y0), P((x0 + x1) / 2, (y0 + y1) / 2, -.032))
grout.done()


# ---------- 額縁・プレート・ランプ ----------
def ring(name, mat, prof):
    """prof = [(開口の縁から外への距離, 高さ)] を四角に回す"""
    vs, fs = [], []
    for u, d in prof:
        vs += [P(IX - u, IY - u, d), P(IX + IW + u, IY - u, d), P(IX + IW + u, IY + IH + u, d), P(IX - u, IY + IH + u, d)]
    for i in range(len(prof) - 1):
        for k in range(4):
            j = (k + 1) % 4
            fs.append((i * 4 + k, i * 4 + j, i * 4 + 4 + j, i * 4 + 4 + k))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.validate()
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    link(name, me, mat)


def arc(u0, d0, u1, d1, bulge, n=10):
    return [(u0 + (u1 - u0) * i / n, d0 + (d1 - d0) * i / n + bulge * math.sin(math.pi * i / n)) for i in range(n + 1)]


g = B * .24
ring("金の縁", "gilt", [(-.012, -.03), (-.012, .045)] + arc(-.004, .055, g * .55, .085, .018) + arc(g * .62, .075, g, .10, .012) + [(g + .004, .02)])
ring("黒い額縁", "ebony", [(g, .02), (g, .088)] + arc(g + .012, .095, B * .56, .15, -.030) + [(B * .575, .165)] + arc(B * .60, .165, B * .84, .165, .030)
     + [(B * .85, .150), (B * .88, .150)] + arc(B * .89, .150, B * .985, .125, .022) + [(B, .10), (B, -.03)])

brass = Part("真鍮", "brass", .014, 4)
px, py = W / 2, (plate[1] + plate[3]) / 2
brass.box((plate[2] - plate[0], .05, plate[3] - plate[1]), P(px, py, .02))
for s in (-1, 1):
    brass.cone(.022, .018, .02, P(px + s * (plate[2] - plate[0]) * .455, py, .052), (math.pi / 2, 0, 0), 20)
ly = (lamp[1] + lamp[3]) / 2
brass.cone(.062, .062, lamp[2] - lamp[0], P(W / 2, ly, .30), (0, math.pi / 2, 0), 32)
for s in (-1, 1):
    brass.cone(.072, .072, .05, P(W / 2 + s * (lamp[2] - lamp[0]) * .49, ly, .30), (0, math.pi / 2, 0), 32)
    brass.box((.04, .30, .035), P(W / 2 + s * .42, ly, .15))
    brass.cone(.05, .05, .03, P(W / 2 + s * .42, ly, .01), (math.pi / 2, 0, 0), 24)
brass.cone(.13, .13, .07, P(W / 2, my, .045), (math.pi / 2, 0, 0), 40)
brass.cone(.085, .075, .05, P(W / 2, my, .095), (math.pi / 2, 0, 0), 40)
brass.done()
bulb = Part("管球", "lamp", .004, 2)
bulb.box((lamp[2] - lamp[0] - .2, .05, .02), P(W / 2, ly + .058, .29))
bulb.done()

font = bpy.data.fonts.load(os.path.join(HERE, "fonts", "imfell", "IMFeENit28P.ttf"))
digit = bpy.data.fonts.load(os.path.join(HERE, "fonts", "oldstandard", "OldStandard-Regular.ttf"))  # 看板の字体は 1 が I に見える


def text(name, body, size, x, y, d, mat, font=font):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.font, cu.size, cu.extrude = body, font, size, .0008
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    ob = link(name, cu, mat)
    ob.location, ob.rotation_euler = P(x, y, d), (math.pi / 2, 0, 0)


text("看板の文字", "Type over me. Every copy changes.", .43, W / 2, (slabs[0][1] + slabs[0][3]) / 2, .0085, "deep")
text("番号", "N\u00ba 1", .30, px, py, .0465, "ink", digit)

# コマ番号 18000〜18017 は「0コマ目を横18本の帯に分けた k 本目」。大きな原版を並列で描く(つなぐのは droste_warp.py --join)
BANDS, band = divmod(int(zoom_lib.frames), 1000) if zoom_lib.frames.isdigit() and int(zoom_lib.frames) >= 1000 else (0, None)
if band is not None:
    zoom_lib.frames, r = "0", bpy.context.scene.render
    r.use_border, r.border_min_x, r.border_max_x = True, 0, 1
    r.border_max_y, r.border_min_y = min(1, 1 - band / BANDS + .015), max(0, 1 - (band + 1) / BANDS - .015)  # ノイズ除去の端を捨てる分だけ重ねる
if ILLUST:
    sys.path.insert(0, os.path.join(HERE, "..", "addons"))
    import illust_look
    C["height"] = 1260  # 壁の下端まで入れる(droste_spin.py は壁1枚の範囲だけから切り出す)
    sc = bpy.context.scene
    C["engine"] = sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 32
    # EEVEE では光る形が周りを照らさないので、ランプの所に面光源を置く
    li = bpy.data.lights.new("ランプの光", "AREA")
    li.shape, li.size, li.size_y, li.color, li.energy = "RECTANGLE", lamp[2] - lamp[0] - .2, .05, (1.0, .72, .36), 7.0 if HOUR == 3 else 1.5
    ob = bpy.data.objects.new("ランプの光", li)
    ob.location, ob.rotation_euler = P(W / 2, ly + .09, .29), (.5, 0, 0)
    sc.collection.objects.link(ob)  # 段ごとに置くと、小さい段ほど強く照らして中心が明るくなる。原版に使うのは等倍の段だけ
    # 壁の日なたの明るさ = 太陽(壁への傾き/π) + 空
    base = sun_pow * max(sun_col) * Vector(aim).normalized().y / math.pi + sky_pow * max(sky_col)
    illust_look.enable(sc, **{"明るさの基準": base, "仕上がりの明るさ": (1.0, 1.0, .62, .36, .95)[HOUR], "太い線の段差": .035 / 70, "細い線の段差": .0015 / 70, "角の線": 6})  # 平行投影のカメラが70離れている
finish("zoom_droste", [("窓の光", aim, sun_col, sun_pow, .05)], sky_col, sky_pow,
       sky=[(0, (.99, .90, .70)), (1, (.99, .90, .70))], levels=range(-2, 12))
if band is not None:
    os.replace(os.path.join(zoom_lib.out, "0000.png"), os.path.join(zoom_lib.out, f"{HOUR * 100000 + BANDS * 1000 + band}.png"))
