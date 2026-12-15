"""終わらない参道（無限ズーム）。

blender --background --python-exit-code 1 --python scripts/zoom_sando.py -- <出力先> <コマ 例 0,15,90> <サンプル> <解像度%> <1ループのコマ数> <9:16 か 16:9>

仕組みは zoom_lib.py。石段の下端(y=-12, z=B)は、1段手前の踊り場の奥端(y=-3, z=G)のちょうど4倍なので、
階段が地続きになる。
"""
import math
import os
import sys

import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zoom_lib import C, M, UNIT, Part, blob, drive, finish, foliage, link, material, rnd, tube, wave

S, PITCH, HAZE = 0.25, math.radians(14), (1.0, 0.52, 0.42)
C.update(haze=HAZE, haze_pow=1.25)
W = wave()
SKY = [(0, HAZE), (.06, HAZE), (.17, (.72, .20, .27)), (.30, (.22, .075, .25)), (.42, (.115, .045, .19)), (.56, (.062, .030, .145)), (.72, (.040, .022, .110)), (.95, (.028, .016, .085))]  # 中心からの距離ごとの空の色

M.update(
    red=material("朱", (0.80, 0.060, 0.018), 0.32, 0.07, 2.5, 0.001),
    black=material("黒漆", (0.018, 0.016, 0.022), 0.3, 0.3, 4, 0.002),
    gold=material("金", (0.9, 0.55, 0.16), 0.3, 0.1, 6, metal=1.0),
    stone=material("石", (0.23, 0.20, 0.28), 0.85, 0.25, 2.2, 0.02),
    step=material("石段", (0.58, 0.53, 0.56), 0.8, 0.18, 1.7, 0.015),
    rock=material("岩", (0.15, 0.13, 0.21), 0.9, 0.4, 1.3, 0.05, top=(0.17, 0.34, 0.12)),
    moss=material("苔", (0.17, 0.33, 0.11), 0.95, 0.45, 2.5, 0.05),
    sakura=material("桜", (1.0, 0.66, 0.73), 0.7, 0.08, 1.2, translucent=0.4),
    sakura_in=material("桜の奥", (0.85, 0.36, 0.48), 0.9, 0.15, 2.0),
    leaf=material("葉", (0.13, 0.32, 0.13), 0.6, 0.4, 2.0, translucent=0.25),
    straw=material("縄", (0.78, 0.58, 0.24), 0.9, 0.35, 45, 0.006, stretch=(.1, 1, 1)),
    paper=material("紙垂", (1.0, 0.97, 0.93), 0.8, 0.02),
    lamp=material("灯り", (0.5, 0.25, 0.08), 0.6, 0.05, glow=16.0),
)

C["haze"] = (0.85, 0.45, 0.56)  # 木立だけ霞を紫寄りに。緑に橙の霞が混ざると枯れ木の色になる
M.update(
    shade=material("茂みの奥", (0.025, 0.105, 0.050), 0.95, 0.3, 2.5),
    bark=material("幹", (0.085, 0.05, 0.05), 0.9, 0.4, 5, 0.03),
    grove=material("木立", (0.085, 0.24, 0.17), 0.7, 0.4, 1.2, translucent=0.25),
    grove_in=material("木立の奥", (0.045, 0.12, 0.085), 0.95, 0.3, 2.5),
)
C["haze"] = HAZE

# ---------- 参道1組 ----------
B = -2.16  # 石段の下端の高さ
G, GY = B * S, -7.0  # 踊り場の高さ、鳥居の位置


def slope(y):
    return B + (G - B) * (y + 12) / 4

# 石段10段: (y=-12,z=B) -> (y=-8,z=G)。奥まった蹴上げに、張り出した踏み石を載せる
NST = 10
rise, run = (G - B) / NST, 4 / NST
tread, riser = Part("踏み石", "step", .022), Part("蹴上げ", "stone", .01)
for i in range(NST):
    y, top = -12 + run * i, B + rise * (i + 1)
    riser.box((3.84, run + .1, rise + .1), (0, y + run / 2 + .05, top - .05 - (rise + .1) / 2))
    j = -.75 if i % 2 else .6
    for x0, x1 in ((-1.9, j), (j, 1.9)):
        tread.box((x1 - x0 - .01, run + .06, .075), ((x0 + x1) / 2, y + run / 2 - .01, top - .0375))
tread.done()
riser.done()
Part("石段の芯", "rock", 0.02).prism(
    [[(x, -11.9, B - .3), (x, -7.9, B - .3), (x, -7.9, G - .2), (x, -11.9, B - .05)] for x in (-2.0, 2.0)]).done()
p = Part("袖石", "stone", 0.04)
for s in (-1, 1):
    p.prism([[(s * x, -12.0, B - .3), (s * x, -7.9, G - .4), (s * x, -7.9, G + .16), (s * x, -12.0, B + .26)] for x in (1.92, 2.26)])
p.done()

# 踊り場と石畳
ring = [(-4.9, -7.9), (4.9, -7.9), (5.1, -6.2), (4.2, -4.6), (2.4, -3.4), (1.6, -2.95), (-1.6, -2.95), (-2.4, -3.4), (-4.2, -4.6), (-5.1, -6.2)]
Part("地面", "moss", 0.08).prism([[(x, y, z) for x, y in ring] for z in (G - .7, G - 0.008)]).done()
Part("目地", "stone", .02).prism([[(x, y, z) for x, y in ((-1.9, -8), (1.9, -8), (1.9, -7.2), (1.22, -7.2), (1.22, -3), (-1.22, -3), (-1.22, -7.2), (-1.9, -7.2))] for z in (G - .2, G - .014)]).done()
p = Part("石畳", "step", 0.018)


def pave(x0, x1, y0, y1):
    g = .009
    p.box((x1 - x0 - 2 * g, y1 - y0 - 2 * g, .2), ((x0 + x1) / 2, (y0 + y1) / 2, G - .1 + rnd.uniform(-.004, .006)))


for x0, x1 in ((-1.9, -1.1), (-1.1, -.42), (-.42, .42), (.42, 1.1), (1.1, 1.9)):
    pave(x0, x1, -8, -7.2)
for y0, y1 in ((-7.2, -5.5), (-5.5, -4.1), (-4.1, -3)):  # 中央は縦長の敷石
    pave(-.42, .42, y0, y1)
for s in (-1, 1):  # 両脇は大小まぜた敷石
    y = -7.2
    while y < -3.05:
        d = min(rnd.uniform(.75, 1.15), -3 - y)
        d = -3 - y if -3 - y - d < .5 else d
        c = rnd.uniform(.68, .95)
        if d > .95:
            m_ = rnd.uniform(.4, .6) * d
            pave(*sorted((s * .42, s * c)), y, y + d)
            pave(*sorted((s * c, s * rnd.uniform(1.19, 1.25))), y, y + m_)
            pave(*sorted((s * c, s * rnd.uniform(1.19, 1.25))), y + m_, y + d)
        else:
            pave(*sorted((s * .42, s * rnd.uniform(1.19, 1.25))), y, y + d)
        y += d
p.done()

# 岩
rocks = [((s * rnd.uniform(1.4, 4.2), rnd.uniform(-7.6, -4.6), G - rnd.uniform(1.9, 2.5)), (rnd.uniform(1.3, 1.9), rnd.uniform(1.0, 1.5), rnd.uniform(1.1, 1.4))) for s in (-1, 1) for _ in range(5)]
for s in (-1, 1):
    for i in range(6):
        y = -11.8 + i * .75
        g = slope(y)
        rocks.append(((s * rnd.uniform(2.75, 3.1), y, g - .45), (.7, .65, rnd.uniform(.65, .95))))
        rocks.append(((s * rnd.uniform(3.7, 4.4), y + .2, g - .9), (.95, .8, rnd.uniform(.9, 1.4))))
    for x, y in ((4.7, -7.5), (4.9, -6.2), (4.0, -4.7), (2.5, -3.6)):
        rocks.append(((s * x, y, G - .3), (.6, .55, .5)))
blob("岩", "rock", rocks, 0.38, 1.5)

# 左右へ続く丘。奥の組の輪郭を、手前の鳥居の外まで広げる(下端は踊り場の陰に隠れる)
hills = [((s * x, y, z + .14 * s * math.sin(x) - rz), (rx, 2.6, rz)) for s in (-1, 1) for x, y, z, rx, rz in
         ((6.2, -7.2, G + .15, 2.4, 5.5), (8.6, -6.4, G + .75, 3.0, 6), (12, -5.6, G + .4, 3.6, 6))]
blob("丘", "shade", hills, .10, 2.2)
cover = []  # 丘の表面を、手前の植え込みと同じ葉と花で覆う
for c, r in hills:
    for _ in range(90):
        d = Vector((rnd.gauss(0, 1), -abs(rnd.gauss(0, 1)), rnd.gauss(.5, .7))).normalized()
        cover.append((Vector(c) + Vector((d.x * r[0], d.y * r[1], d.z * r[2])), rnd.uniform(.28, .75)))
foliage("丘の葉", "leaf", cover, 1500, .085, 1)
foliage("丘の花", "sakura", [q for q in cover if noise.noise(q[0] * .9) > .08], 620, .06, 5)

tufts = [((s * (x + rnd.uniform(-.08, .08)), y, G), r) for s in (-1, 1) for x, a, b in ((1.34, -7.1, -3.1), (2.0, -7.9, -7.3)) for y in [a + (b - a) * k / 16 for k in range(17)] for r in [rnd.uniform(.05, .13)]]
foliage("石畳の縁の草", "leaf", tufts, 9000, .035, 1)

# 植え込み
bush = [((s * x, y, z), r) for s in (-1, 1) for x, y, z, r in
        ((2.8, -11.3, slope(-11.3) + .1, .42), (3.0, -10.1, slope(-10.1) + .1, .48), (2.85, -8.9, slope(-8.9) + .1, .42), (3.75, -9.6, slope(-9.6) - .1, .55), (3.9, -7.3, G + .15, .45), (1.95, -4.0, G + .1, .24), (3.1, -4.8, G + .15, .36),
         (2.75, -10.7, slope(-10.7) + .05, .36), (2.7, -9.5, slope(-9.5) + .1, .36), (3.5, -10.9, slope(-10.9), .5), (3.55, -8.6, slope(-8.6) + .1, .48), (4.4, -9.0, slope(-9.0) - .1, .5), (4.3, -10.2, slope(-10.2) - .2, .5), (2.75, -8.1, G + .1, .34), (4.6, -6.6, G + .1, .45),
         (5.4, -9.0, slope(-9) + .1, .6), (6.2, -8.8, G + .0, .65), (7.2, -8.7, G + .1, .6), (8.3, -8.5, G + .35, .7), (9.6, -8.2, G + .4, .7), (5.2, -10.0, slope(-10) - .1, .6))]
blob("植え込みの芯", "leaf", [(c, (r * .75,) * 3) for c, r in bush], .1, 2, 3)
foliage("植え込み", "leaf", bush, 5200, .06, 1)
foliage("つつじ", "sakura", bush, 1300, .05, 5)

# 鳥居
p = Part("柱", "red", 0.02)
for s in (-1, 1):
    p.cone(.25, .215, 4.95, (s * 2.21, GY, G + 2.45), (0, -s * math.radians(2.1), 0), 64)
p.box((6.3, .2, .4), (0, GY, G + 4.12))
p.done()
p = Part("黒い根巻", "black", 0.02)
for s in (-1, 1):
    p.cone(.3, .285, .55, (s * 2.3, GY, G + .3), (0, -s * math.radians(2.1), 0), 64)
    for d in (-1, 1):
        p.box((.2, .26, .12), (s * 2.15 + d * .31, GY, G + 4.38))
p.done()
p = Part("亀腹", "stone", 0.05)
for s in (-1, 1):
    p.cone(.46, .4, .16, (s * 2.31, GY, G + .05), seg=64)
p.done()


def beam(name, mat, half, z, h, d0, d1, curve, bev):
    """反りのある横木。下の奥行きd0、上の奥行きd1、端ほど上がる。"""
    rings = []
    for i in range(41):
        t = i / 20 - 1
        x, c = t * half, curve * abs(t) ** 2.6
        e = 0.12 * t  # 端を斜めに切る
        rings.append([(x, GY - d0, z + c), (x, GY + d0, z + c), (x + e, GY + d1, z + c + h), (x + e, GY - d1, z + c + h)])
    Part(name, mat, bev).prism(rings).done()


beam("島木", "red", 3.35, G + 4.86, .34, .2, .22, .22, .015)
beam("笠木", "red", 3.6, G + 5.19, .24, .27, .33, .26, .015)
beam("笠木の屋根", "black", 3.68, G + 5.43, .11, .38, .34, .28, .02)
Q = .76  # 額の縮尺
Part("額の枠", "black", .02).box((.62 * Q, .12, .86 * Q), (0, GY - .27, G + 4.5), (-.14, 0, 0)).done()
Part("額の縁", "gold", .01).box((.54 * Q, .03, .78 * Q), (0, GY - .34, G + 4.51), (-.14, 0, 0)).done()
Part("額の面", "black", .01).box((.47 * Q, .03, .71 * Q), (0, GY - .36, G + 4.51), (-.14, 0, 0)).done()
p = Part("額の紋", "gold", .005)  # 先の割れた花びら5枚
for j in range(5):
    t = j * math.tau / 5
    pts = [(0, .012), (.026, .05), (.040, .085), (.030, .118), (.012, .125), (0, .108), (-.012, .125), (-.030, .118), (-.040, .085), (-.026, .05)]
    p.prism([[(x * math.cos(t) + z * math.sin(t), y, G + 4.515 - x * math.sin(t) + z * math.cos(t)) for x, z in pts] for y in (GY - .365, GY - .392)])
p.done()

# しめ縄と紙垂
def rope_at(x):
    return Vector((x, GY - .3, G + 3.84 - .12 * (1 - (x / 2.1) ** 2)))


tube("しめ縄", "straw", [[(rope_at(x) + Vector((0, math.cos(a), math.sin(a))) * .038 * th, .04 * th)
     for i in range(241) for x in [-2.1 + 4.2 * i / 240] for th in [1.35 - .6 * abs(x) / 2.1]
     for a in [x * 9 + k * math.tau / 3]] for k in range(3)])
# 両端は柱に2周巻く
tube("しめ縄の巻き", "straw", [[((s * 2.165 + .262 * math.cos(a) * s, GY - .262 * math.sin(a), G + 3.84 + .085 * (a / math.tau - 1)), .042) for a in [math.pi * (.5 + 4.2 * i / 90) for i in range(91)]] for s in (-1, 1)])
hair = []
for _ in range(420):
    x = rnd.uniform(-2, 2)
    a, o = rnd.uniform(0, math.tau), rope_at(x)
    d = Vector((rnd.uniform(.5, 1) * rnd.choice((-1, 1)), .5 * math.cos(a), .5 * math.sin(a)))
    q = o + Vector((0, math.cos(a), math.sin(a))) * .055
    hair.append([(q, .0035), (q + d * .05, .003), (q + d * .09 + Vector((0, 0, -.012)), .001)])
tube("縄の毛羽", "straw", hair)
vs, fs = [], []
for x in (-1.4, -.62, .62, 1.4):  # 左右交互に折れる4枚。左右で鏡像、付け根は縄の中
    o, m_ = rope_at(x), math.copysign(1, x)
    for j in range(4):
        k = 1 if j % 2 else -1
        a, i = o + Vector((m_ * k * .018, -.02 - .03 * (j % 2), -.02 - .105 * j)), len(vs)
        w, sl = .064, m_ * k * .014
        vs += [a + Vector((-w - sl, 0, 0)), a + Vector((w - sl, -.02 * k, 0)), a + Vector((w + sl, .035 * k, -.125)), a + Vector((-w + sl, .05 * k, -.125))]
        fs.append((i, i + 1, i + 2, i + 3))
me = bpy.data.meshes.new("紙垂")
me.from_pydata(vs, [], fs)
link("紙垂", me, "paper")


# 貫の端に吊る提灯(3秒で1往復ゆれる)
for s in (-1, 1):
    o = (s * 2.86, GY, G + 3.92)
    parts = [Part("提灯", "lamp", .004), Part("提灯の輪", "black", .012)]
    prof = [(math.sin(math.pi * (.14 + .72 * i / 16)) ** .7 * .27, -.22 - .62 * i / 16) for i in range(17)]
    parts[0].prism([[(o[0] + r * math.cos(a), o[1] + r * math.sin(a), o[2] + z) for a in [k * math.tau / 48 for k in range(48)]] for r, z in prof])
    for z in (-.2, -.86):
        parts[1].cone(.165, .165, .07, (o[0], o[1], o[2] + z), seg=48)
    for r, z in prof[2:-1:2]:
        parts[1].cone(r + .006, r + .006, .012, (o[0], o[1], o[2] + z), seg=48)
    parts[1].cone(.012, .012, .24, (o[0], o[1], o[2] - .08), seg=12)
    for q in parts:
        ob = q.done(o, [((0, 0, -.53), .36)] if q.mat == "lamp" else None)
        drive(ob, "rotation_euler", 1, f"0.07*sin({W}+{s})")

# 石段のあんどん
lamps = []
fr, li = Part("あんどんの枠", "black", .006), Part("あんどんの紙", "lamp", .01)
for s in (-1, 1):
    for i in (0, 3, 6):
        x, y = s * 2.09, -12 + run * (i + .5)
        z = slope(y) + .24
        li.lantern(.12, 4, .28, (x, y, z + .2), math.pi / 4)
        lamps.append(((x, y, z + .2), .15))
        for dx in (-.095, .095):
            for dy in (-.095, .095):
                fr.box((.025, .025, .38), (x + dx, y + dy, z + .19))
        for h in (.04, .37):
            fr.box((.24, .24, .03), (x, y, z + h))
        fr.cone(.17, .05, .09, (x, y, z + .42), (0, 0, math.pi / 4), 4)
fr.done()
li.done(lamps=lamps)

# 石灯籠
lamps = []
st, li = Part("石灯籠", "stone", .025), Part("石灯籠の火", "lamp", .01)
H6 = math.pi / 6
for s in (-1, 1):
    x, y = s * 3.2, -7.7
    for r1, r2, h, z in ((.34, .3, .16, .08), (.15, .13, .75, .5), (.2, .3, .14, .95), (.46, .12, .28, 1.58), (.09, .03, .2, 1.8)):
        st.cone(r1, r2, h, (x, y, G + z), (0, 0, H6), 6)
    for k in range(6):
        t = k * math.tau / 6 + H6
        st.box((.06, .06, .42), (x + .23 * math.cos(t), y + .23 * math.sin(t), G + 1.23))
    li.lantern(.2, 6, .38, (x, y, G + 1.22), H6)
    lamps.append(((x, y, G + 1.22), .2))
st.done()
li.done(lamps=lamps)

# 桜
lines, balls = [], []
TREES = ((-1, 4.45, -5.0, G - .1, 1.0, .16, 5.0), (-1, 7.0, -5.0, G + .3, .85, -.12, 4.2), (-1, 9.9, -4.6, G + .6, .95, .16, 5.0),
         (1, 4.25, -5.4, G - .05, .90, -.13, 3.9), (1, 6.9, -5.0, G + .3, 1.0, .18, 4.6), (1, 10.1, -4.6, G + .6, .85, -.14, 5.2))
for s, x0, y0, z0, k, sway, turn in TREES:
    base = Vector((s * x0, y0, z0))
    crown = [base + Vector((s * x, y, z)) * k + Vector([rnd.uniform(-.22, .22) for _ in range(3)]) for x, y, z in
             ((-.75, -.4, 5.3), (.45, -.6, 4.8), (.95, .2, 3.5), (-.15, .4, 6.1), (-1.55, .1, 5.95), (.55, -1.2, 3.8), (-.6, .2, 3.95))]
    fork = base + Vector((-s * .25, .05, 2.0)) * k
    lines.append([(base - Vector((0, 0, 2.2)), .62 * k)] + [(base.lerp(fork, t) + Vector((s * sway * math.sin(t * turn), .1 * math.sin(t * 4), 0)) * (1 - (1 - t) ** 3), k * (.34 - .10 * t + .12 * max(0, 1 - t * 4) ** 2)) for t in [i / 36 for i in range(37)]])
    end = lines[-1][-1][0]
    up = (end - lines[-1][-2][0]).normalized()

    def limb(c, bend, t):
        h = t * t * (3 - 2 * t)
        return end.lerp(c, h) + up * (c - end).length * t * (1 - t) ** 2 + (c - end) * t * t * (t - 1) + bend * math.sin(math.pi * t) * t

    for c in crown:
        bend = Vector((rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), .35))
        lines.append([(limb(c, bend, .75 * t), k * .24 * (1 - t) ** 1.2 + .02 * t) for t in [i / 30 for i in range(31)]])
        r = rnd.uniform(.85, 1.1) * k
        balls += [(c, r), (limb(c, bend, .72), .5 * k), (limb(c, bend, .5), .42 * k)]  # 枝先が黒くのぞかないよう花で包む
        for _ in range(4):
            d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, .7))).normalized()
            balls.append((c + d * r * .85, r * rnd.uniform(.42, .6)))
for s in (-1, 1):  # 隣り合う木の間に枝と空の穴がのぞかないよう花で埋める
    for x, y, z, r in ((5.5, -5.5, 3.3, .75), (5.75, -5.3, 4.1, .9), (6.1, -5.5, 2.75, .62), (8.5, -5.1, 3.7, .85), (8.4, -5.0, 4.6, .9)):
        balls.append((Vector((s * x + rnd.uniform(-.15, .15), y, G + z + rnd.uniform(-.2, .2))), r))
trunks = lines[::8]  # 1本につき幹1+枝7
tube("幹", "bark", lines)
blob("花の奥", "sakura_in", [(c, (r * .68, r * .68, r * .55)) for c, r in balls], .2, 1.6, 3)
foliage("桜", "sakura", balls, 1500, .075, 5)

# 散り敷いた花びら
vs, fs = [], []
for _ in range(3600):
    y = rnd.uniform(-12, -3.1) if rnd.random() < .75 else -3.04 - abs(rnd.gauss(0, .14))  # 奥の石段の足元に吹き溜まり
    x = rnd.gauss(0, 1) * 2.2 if rnd.random() < .5 else rnd.choice((-1, 1)) * (rnd.uniform(1.5, 1.88) if y < -7.2 else rnd.uniform(.9, 1.7))
    if abs(x) > (1.88 if y < -7.9 else 4.6 + (y + 8) * -.6 * (y > -5) - (1.4 if y > -4.5 else 0)):
        continue
    i = min(NST - 1, int((y + 12) / run))
    z = (B + rise * (i + 1) if y < -8 else G + .012) + .006
    a, c = rnd.uniform(0, 6.28), rnd.uniform(.022, .04)
    u, w = Vector((math.cos(a), math.sin(a), 0)) * c, Vector((-math.sin(a), math.cos(a), 0)) * c * .6
    o, i = Vector((x, y, z)), len(vs)
    vs += [o - u, o + w, o + u, o - w]
    fs.append((i, i + 1, i + 2, i + 3))
me = bpy.data.meshes.new("散った花びら")
me.from_pydata(vs, [], fs)
link("散った花びら", me, "sakura")

# 舞う花びら(3秒でぴったり元に戻る)
me = bpy.data.meshes.new("花びら")
half = [(0, -1), (.2, -.75), (.42, -.4), (.56, 0), (.58, .35), (.45, .7), (.22, .9), (0, .68)]
edge = half + [(-x, y) for x, y in half[-2:0:-1]]
me.from_pydata([(x, y, .9 * x * x + .12 * y * y) for x, y in edge], [], [tuple([i, i + 1, 13 - i, (14 - i) % 14]) for i in range(0, 7)][:6] + [(6, 7, 8)])
me.materials.append(M["sakura"])
for i in range(130):
    ob = bpy.data.objects.new("花びら", me)
    UNIT.objects.link(ob)
    k = rnd.choices((.03, .05, .085), (5, 4, 2))[0]
    c = (rnd.choice((-1, 1)) * rnd.uniform(12 * k + .6, 5), rnd.uniform(-12, -4), rnd.uniform(-1.5, 6))
    ob.scale = (k * rnd.uniform(.85, 1.15),) * 3
    ob.rotation_euler = [rnd.uniform(0, 6.28) for _ in range(3)]
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    for ax, amp in enumerate((.35, .2, .22)):
        drive(ob, "location", ax, f"{c[ax]:.4f}+{amp}*sin({W}+{ph[ax]:.3f})")
    drive(ob, "rotation_euler", 0, f"{ph[0]:.3f}+{rnd.choice((-1, 1))}*{W}")

# 丘の向こうの木立と山。奥の組(x<4)には重ならない所から外側だけに立てる
# (乱数を使うものは最後に置き、ほかの物の並びを変えない)
green, pink, stems = [], [], []
for s in (-1, 1):
    x = 3.6  # 内側は低い茂みから始め、奥の組との間をふさぐ
    while x < 30:
        t = min(1, (x - 3.6) / 6.5)
        r = rnd.uniform(.6, 1.15) * (.75 + .35 * t)
        c = Vector((s * x, -3.5 + rnd.uniform(-.35, .35), G + .4 + .8 * t + rnd.uniform(-.5, .6) * t))
        crown = pink if t > .3 and rnd.random() < .55 and not (s < 0 and 11.7 < x < 12.9) else green  # 葉の木と桜をまぜる(左に1本だけ離れて丸い玉に見える桜は葉の木にする)
        low = c - Vector((0, 0, r))
        if crown is pink:
            c = c + Vector((0, -.9, .9))
            stems.append([(low.lerp(c, max(i, 0) / 8) + Vector((.06 * math.sin(i), -(1.2 * r + .15) * (1 - max(i, 0) / 8), .2 * min(i, 0))), .13 - .006 * i) for i in range(-7, 9)])  # i<0 は根元から真下へ。地面まで届かせる
        crown.append((c, r))
        for _ in range(int(4 * t + .5)):
            crown.append((c + Vector((rnd.uniform(-.6, .6), rnd.uniform(-.3, .2), rnd.uniform(.4, .95))) * r, r * rnd.uniform(.5, .75)))
        green.append((low, r * 1.2))
        x += r * rnd.uniform(.6, .95)
green.append((Vector((-7.66, -3.1, G + .7)), .6))  # 低い桜の下にのぞく空をふさぐ
blob("木立の奥", "grove_in", [(c, (r * .7, r * .7, r * .52)) for c, r in green], .2, 1.8, 3)
blob("遠い桜の奥", "sakura_in", [(c, (r * .68, r * .68, r * .52)) for c, r in pink], .2, 1.8, 3)
tube("遠い桜の幹", "bark", stems)


def on_trunk(p):
    """手前の幹の表面に刺さる花や葉"""
    for ln in trunks:
        q, r = min(ln, key=lambda v: abs(v[0].z - p.z))
        if abs(p.x - q.x) < r + .08 and p.y < q.y + r:
            return True


foliage("木立", "grove", green, 1900, .125, 1, on_trunk)
foliage("遠い桜", "sakura", pink, 1500, .08, 5, on_trunk)
hole = [(Vector((5.07, -5.4, G + 4.95)), .55), (Vector((6.35, -5.7, G + 3.35)), .6), (Vector((7.3, -5.3, G + 3.2)), .5), (Vector((5.9, -5.7, G + 2.2)), .5)]  # 右の桜の、空の穴と枝の切れ端をふさぐ
blob("花の奥2", "sakura_in", [(c, (r * .68, r * .68, r * .55)) for c, r in hole], .2, 1.6, 3)
foliage("桜2", "sakura", hole, 2600, .075, 5)
extra = []
for c, r in hills:
    for _ in range(220):
        d = Vector((rnd.gauss(0, 1), -abs(rnd.gauss(0, 1)), rnd.gauss(.7, .6))).normalized()
        extra.append((Vector(c) + Vector((d.x * r[0], d.y * r[1], d.z * r[2])), rnd.uniform(.3, .6)))
foliage("丘の葉2", "leaf", extra, 1500, .085, 1)
edge_ = [(Vector((s * 2.38, -11.9 + .13 * i, slope(-11.9 + .13 * i) + .04)), rnd.uniform(.12, .19)) for s in (-1, 1) for i in range(31)]
blob("袖石の脇の芯", "grove_in", [(c, (r * .75,) * 3) for c, r in edge_], .1, 2, 3)
foliage("袖石の脇の草", "leaf", edge_, 9000, .045, 1)


def ridge(name, tone):
    """真後ろの空の色を tone 倍した山。どの向き・どの段でも空になじむ。裾ほど明るい"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = (lambda t: nt.nodes.new("ShaderNode" + t)), nt.links.new

    def calc(op, *v):
        q = N("Math")
        q.operation = op
        for i, x in enumerate(v):
            if hasattr(x, "links"):
                L(x, q.inputs[i])
            else:
                q.inputs[i].default_value = x
        return q
    cr, ln = N("VectorMath"), N("VectorMath")
    cr.operation, ln.operation = "CROSS_PRODUCT", "LENGTH"
    cr.inputs[1].default_value = (0, math.cos(PITCH), -math.sin(PITCH))  # 視線。外積の長さ = 画面の中心からの距離
    L(N("NewGeometry").outputs["Position"], cr.inputs[0])
    L(cr.outputs[0], ln.inputs[0])
    d = calc("DIVIDE", ln.outputs["Value"], 10.0)
    dr = d.inputs[1].driver_add("default_value").driver
    dr.type, dr.expression = "SCRIPTED", f"10*pow({S},frame/{C['loop']})"
    ramp = N("ValToRGB")
    L(d.outputs[0], ramp.inputs[0])
    for i, (pos, c) in enumerate(SKY):
        el = ramp.color_ramp.elements[i] if i < 2 else ramp.color_ramp.elements.new(pos)
        el.position, el.color = pos, (*c, 1)
    g, nz = N("Attribute"), N("TexNoise")
    g.attribute_name = "g"
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 2.2, 5
    L(N("TexCoord").outputs["Object"], nz.inputs["Vector"])
    foot = calc("MULTIPLY", calc("SUBTRACT", 1.0, g.outputs["Fac"]).outputs[0], .25)
    mottle = calc("MULTIPLY", calc("SUBTRACT", nz.outputs[0], .5).outputs[0], .35 * (1 - tone))
    k = calc("ADD", calc("ADD", foot.outputs[0], mottle.outputs[0]).outputs[0], tone)
    em, out_ = N("Emission"), N("OutputMaterial")
    L(ramp.outputs[0], em.inputs[0])
    L(k.outputs[0], em.inputs[1])
    L(em.outputs[0], out_.inputs[0])
    return m


for name, tone, y, h, amp, fine in (("奥の山", .76, -2.7, 3.7, 1.1, 0), ("中の山", .56, -2.8, 2.9, .9, .03), ("手前の山", .38, -2.9, 2.2, .7, .10)):
    M[name] = ridge(name, tone)
    for s in (-1, 1):
        vs, gs, n = [], [], 1100
        for i in range(n + 1):
            x = 4.4 + 60 * i / n
            top = h + amp * noise.noise(Vector((x * .28, 5 * s, h))) + fine * (2 * abs(noise.noise(Vector((x * 3.1, s, 0)))) + noise.noise(Vector((x * 9, s, 3))))
            t = min(1, (x - 4.4) / 13)
            t = t * t * (3 - 2 * t)  # 内側の端は茂みの陰まで下げ、切り口を見せない
            z = G - 1.6 + (top + 1.6) * t
            vs += [(s * x, y, G - 30), (s * x, y, z - 2.2), (s * x, y, z)]
            gs += [0, 0, 1]
        me = bpy.data.meshes.new(name)
        me.from_pydata(vs, [], [(3 * i + q, 3 * i + 3 + q, 3 * i + 4 + q, 3 * i + 1 + q) for i in range(n) for q in (0, 1)])
        me.attributes.new("g", "FLOAT", "POINT").data.foreach_set("value", gs)
        ob = link(name, me, name)
        for a in ("diffuse", "glossy", "transmission", "shadow"):  # 背景なので、周りを照らさない
            setattr(ob, f"visible_{a}", False)

assert math.isclose(slope(-12) * S, slope(-8)) and -12 * S == -3  # 石段が地続き
# 左の低い桜の丸い輪郭を崩す3つと、右の桜の枝の切れ端をふさぐ1つ
puff = [(Vector((-5.05, -4.3, G + 1.95)), .42), (Vector((-6.15, -4.4, G + 1.9)), .40), (Vector((-5.4, -4.5, G + 2.25)), .42), (Vector((6.62, -5.7, G + 2.88)), .45)]
blob("花の奥3", "sakura_in", [(c, (r * .68, r * .68, r * .55)) for c, r in puff], .2, 1.6, 3)
foliage("桜3", "sakura", puff, 2600, .075, 5)

finish("zoom_sando", [
    ("主光", (.45, .8, -.85), (1.0, .80, .68), 4.2, .035),
    ("逆光", (-.35, -.8, -.5), (1.0, .42, .40), 3.0, .2),
    ("正面の補い", (-.2, 1, -.15), (.80, .70, 1.0), 1.1, .5, False),
], (.30, .22, .55), .55,
    SKY, pitch=PITCH)
