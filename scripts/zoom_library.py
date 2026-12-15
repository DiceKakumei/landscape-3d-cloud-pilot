"""終わらない図書館（無限ズーム）。使い方は zoom_sando.py と同じ。

階段を上がったテラスに本棚の壁があり、アーチの奥の広間からまた階段が始まる。
手前の床(y=-12, z=B)は奥の床(y=-3, z=G)のちょうど4倍なので、床が地続きになる。
壁は、手前のアーチ越しに見える範囲(アーチの4倍)より広く作り、外側の空を見せない。
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zoom_lib import C, M, UNIT, Part, drive, finish, foliage, link, material, rnd, tube, wave

HAZE = (1.0, 0.62, 0.28)
C.update(haze=HAZE, haze_depth=5.5, haze_along=True, haze_pow=1.7)
W = wave()
BOOKS = [(.30, .035, .03), (.04, .10, .09), (.05, .07, .17), (.36, .20, .07), (.13, .05, .10), (.50, .40, .25), (.09, .13, .05)]
M.update(
    wood=material("木", (.19, .075, .03), .42, .35, 5, .002, stretch=(1, 1, .12)),
    dark=material("濃い木", (.075, .03, .016), .45, .3, 5, .002, stretch=(1, 1, .12)),
    floor=material("寄木", (.30, .14, .055), .55, .35, 3, .001, stretch=(.2, 1, 1)),
    marble=material("大理石", (.62, .52, .42), .3, .15, 1.6, .001),
    carpet=material("絨毯", (.30, .018, .022), .95, .2, 8, .006),
    weave=material("絨毯の柄", (.50, .17, .06), .95, .2, 8),
    gold=material("金", (.95, .58, .18), .28, .1, 6, metal=1.0),
    sheet=material("舞う紙", (.96, .90, .78), .8, .03, 4, translucent=.35),
    page=material("紙", (.85, .72, .50), .85, .1, 9),
    face=material("文字盤", (.90, .80, .60), .6, .05),
    leaf=material("葉", (.07, .20, .06), .55, .4, 3, translucent=.25),
    lamp=material("灯り", (.5, .25, .08), .6, .05, glow=42.0),
    pool=material("光だまり", (.1, .1, .1), .9, 0, glow=15.0),
    **{f"b{i}": material(f"本{i}", c, .6, .3, 7, .001) for i, c in enumerate(BOOKS)},
)

B = -2.16
G, WY = B / 4, -7.0  # テラスの高さ、本棚の壁の位置
AW, SP = 1.75, 1.0  # アーチの半幅、丸みが始まる高さ
XW, ZT = 9.2, 12.4  # 壁の半幅、上端


def in_arch(x, z, m=0.0):
    return abs(x) < AW + m and (z < SP or math.hypot(x, z - SP) < AW + m)


def runs(a, b, hit, step=.04):
    """a..b のうち hit でない区間"""
    res, start, n = [], None, int((b - a) / step)
    for i in range(n + 1):
        t = a + (b - a) * i / n
        if hit(t) or i == n:
            if start is not None and t - start > .08:
                res.append((start, t))
            start = None
        elif start is None:
            start = t
    return res


# ---------- 床と階段 ----------
NST = 10


def side(y):
    """階段の半幅。下へ行くほど外へ開く"""
    return 2.0 - (y + 8) * .11


rise, run = (G - B) / NST, 4 / NST
Part("床", "dark", .01).box((2 * XW, 6.2, .2), (0, -4.9, G - .12)).done()
p = Part("寄木の床", "floor", .006, 2)
state = rnd.getstate()  # ほかの物の並びを変えない
for i in range(46):  # 乱数の消費だけ残す
    y = -8 + rnd.uniform(-.8, 0)
    while y < -1.8:
        y += rnd.uniform(1.0, 1.6)
after = rnd.getstate()
rnd.setstate(state)
for i in range(16):
    y, x = -8 + i * .3875, -XW + rnd.uniform(-1.5, 0)
    while x < XW:
        d = rnd.uniform(1.3, 2.4)
        a, b = max(x, -XW), min(x + d, XW)
        if b - a > .05:
            p.box((b - a - .002, .375, .06), ((a + b) / 2, y + .194, G - .03))
        x += d
rnd.setstate(after)
p.done()
st, ca, rod = Part("段", "marble", .018), Part("段の絨毯", "carpet", .012), Part("絨毯の押さえ", "gold", .004)
for i in range(NST):
    y, top = -12 + run * i, B + rise * (i + 1)
    st.box((2 * side(y), run + .12, rise + .03), (0, y + run / 2, top - (rise + .03) / 2))
    ca.box((2.1, run + .1, .03), (0, y + run / 2 - .04, top + .006))
    ca.box((2.1, .03, rise), (0, y - .075, top - rise / 2))
    rod.cone(.013, .013, 2.2, (0, y - .10, top - rise + .035), (0, math.pi / 2, 0), 16)
ca.box((2.1, 6.1, .035), (0, -4.95, G + .018))
st.done(); ca.done(); rod.done()
p = Part("絨毯の縁", "gold", .003)
for s in (-1, 1):
    p.box((.05, 6.1, .039), (s * .95, -4.95, G + .018))
p.done()

# 絨毯の織り柄(ひし形の格子)
p = Part("絨毯の柄", "weave", .001, 1)
for i in range(13):
    for k in range(4):
        x, y = -.675 + .45 * k, -7.75 + .45 * i
        for s in (-1, 1):
            for q in (-1, 1):
                p.box((.31, .018, .006), (x + s * .1125, y + q * .1125, G + .0355), (0, 0, -s * q * math.pi / 4))
        p.box((.07, .07, .006), (x, y, G + .0355), (0, 0, math.pi / 4))
p.done()

# テラスの腰壁と手すり(階段の両脇)
wall, trim, bal = Part("腰壁", "wood", .02), Part("腰壁の鏡板", "dark", .02), Part("手すり子", "marble", .012, 2)
for s in (-1, 1):
    wd, cx = XW - 1.95, s * (XW + 1.95) / 2
    wall.box((wd, .25, G - B + .6), (cx, -7.95, (G + B - .6) / 2))
    wall.box((wd, .34, .09), (cx, -7.97, G + .02))
    wall.box((wd, .36, .1), (cx, -7.95, G + .86))
    wall.box((wd, .34, .2), (cx, -7.99, B + .1))
    for k in range(8):
        trim.box((.72, .06, 1.0), (s * (2.45 + .92 * k), -8.08, (G + B) / 2 + .05))
    for k in range(34):
        x = s * (2.4 + .2 * k)
        bal.cone(.035, .062, .3, (x, -7.95, G + .25), seg=16)
        bal.cone(.062, .03, .42, (x, -7.95, G + .6), seg=16)
    # 親柱
    wall.box((.36, .42, 2.75), (s * 2.1, -7.98, G - .35))
    wall.box((.46, .52, .1), (s * 2.1, -7.98, G + 1.07))
    wall.box((.30, .34, 1.0), (s * 2.45, -11.85, B + .4))
    wall.box((.40, .44, .09), (s * 2.45, -11.85, B + .93))
wall.done(); trim.done(); bal.done()
# 斜めの手すり: 側桁の上に手すり子、その上に木の笠木。両端は親柱に差し込む
nose = lambda y: B + rise * ((y + 12) / run + 1)  # 段鼻を結ぶ線の高さ
rail = lambda y: B + .80 + (G + .86 - B - .80) * (y + 11.85) / 3.85
p, q, t = Part("側桁", "marble", .02), Part("笠木", "dark", .03), Part("斜めの手すり子", "marble", .012, 2)
for s in (-1, 1):
    ring = lambda y, w, z0_, z1_: [(s * side(y) - w, y, z0_), (s * side(y) + w, y, z0_), (s * side(y) + w, y, z1_), (s * side(y) - w, y, z1_)]
    p.prism([ring(y, .10, B - .1, nose(y) + .06) for y in (-11.85, -7.95)])
    q.prism([ring(y, .085, rail(y) - .05, rail(y) + .05) for y in (-11.85, -7.95)])
    for k in range(13):
        y = -11.5 + .27 * k
        a, b = nose(y) + .05, rail(y) - .03
        t.cone(.034, .052, (b - a) * .42, (s * side(y), y, a + (b - a) * .21), seg=16)
        t.cone(.052, .026, (b - a) * .58, (s * side(y), y, a + (b - a) * .71), seg=16)
p.done(); q.done(); t.done()

# ---------- 本棚の壁 ----------
EDGE = [(AW, G - .3)] + [(AW, G + (SP - G) * k / 6) for k in range(7)] \
    + [(AW * math.cos(math.pi * k / 48), SP + AW * math.sin(math.pi * k / 48)) for k in range(1, 48)] \
    + [(-AW, SP - (SP - G) * k / 6) for k in range(7)] + [(-AW, G - .3)]


def arch_band(name, mat, r0, r1, y0, y1, bev=.015):
    """アーチに沿う帯。r は開口からの張り出し"""
    rings = []
    for x, z in EDGE:
        d = Vector((x, 0, max(0, z - SP))).normalized()
        a, b = Vector((x, 0, z)) + d * r0, Vector((x, 0, z)) + d * r1
        rings.append([(a.x, y0, a.z), (b.x, y0, b.z), (b.x, y1, b.z), (a.x, y1, a.z)])
    Part(name, mat, bev).prism(rings).done()


vs, fs = [], []  # 背板: 開口の縁と外枠を結ぶ
for x, z in EDGE:
    k = min(XW / abs(x) if abs(x) > 1e-6 else 1e9, (ZT - SP) / (z - SP) if z > SP + 1e-6 else 1e9)
    vs += [(x, WY + .32, z), (x * k, WY + .32, z if z <= SP else SP + (z - SP) * k)]
fs = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(EDGE) - 1)]
for s in (-1, 1):  # 外枠の角を埋める
    i = len(vs)
    vs += [(s * XW, WY + .33, SP), (s * XW, WY + .33, ZT), (s * AW * .9, WY + .33, ZT), (s * (AW + .9), WY + .33, SP + 1.2)]
    fs.append((i, i + 1, i + 2, i + 3))
me = bpy.data.meshes.new("背板")
me.from_pydata(vs, [], fs)
link("背板", me, "dark")

arch_band("アーチの内張り", "wood", -.02, .16, WY - .16, WY + .4)
arch_band("アーチの金縁", "gold", .16, .21, WY - .2, WY)
arch_band("アーチの飾り枠", "dark", .21, .44, WY - .14, WY + .3)
Part("要石", "gold", .03).prism([[(x, y, z) for x, z in ((-.13, SP + AW - .06), (.13, SP + AW - .06), (.2, SP + AW + .5), (-.2, SP + AW + .5))] for y in (WY - .28, WY)]).done()

GAP, H = .46, .47  # 棚が始まる開口からの余白、棚の高さ
board, post = Part("棚板", "wood", .008, 2), Part("棚の柱", "wood", .012, 2)
rows = [G + .12 + H * k for k in range(int((ZT - G) / H))]
for z in rows:
    for a, b in runs(-XW, XW, lambda x: in_arch(x, z, GAP)):
        board.box((b - a, .34, .04), ((a + b) / 2, WY + .14, z))
bays = [-XW + .6 + 1.2 * k for k in range(16)]
for x in bays:
    for a, b in runs(G, ZT, lambda z: in_arch(x, z, GAP)):
        post.box((.09, .4, b - a), (x, WY + .12, (a + b) / 2))
board.done(); post.done()

books = [Part(f"本{i}", f"b{i}", .006, 1) for i in range(len(BOOKS))]
band, page = Part("背表紙の金", "gold", .001, 1), Part("横積みの本の紙", "page", .002, 1)
plants, spots, urns = [], [], Part("棚の壺", "gold", .01, 2)
for z in rows:
    x, hue = -XW, 0
    while x < XW:
        near = min(bays, key=lambda q: abs(q - x))
        w = rnd.uniform(.032, .075)
        if abs(x + w / 2 - near) < .06 + w / 2:  # 棚の柱をまたぐ
            x, hue = near + .062, rnd.randrange(len(BOOKS))
            if rnd.random() < .09 and not any(in_arch(x + .25, z + q, GAP + .3) for q in (0, H)) \
                    and all(abs(x - a) > 1.5 or abs(z - b) > 1.9 for a, b in spots):  # 棚の一部を飾りに使う。縦に並べない
                c = Vector((x + .22, WY + .02, z + .02))
                spots.append((x, z))
                urns.cone(.06, .1, .12, c + Vector((0, 0, .06)), seg=24)
                if rnd.random() < .7:
                    plants += [(c + Vector((0, -.04, .2)), .14), (c + Vector((.08, -.12, .06)), .1)]
                x += .46
            continue
        if rnd.random() < .035:
            x += rnd.uniform(.06, .16)
            continue
        h, d = rnd.uniform(.27, .40), rnd.uniform(.2, .27)
        if not any(in_arch(u, v, GAP - .03) for u in (x, x + w) for v in (z, z + h)):
            i = hue if rnd.random() < .62 else rnd.randrange(len(BOOKS))
            tilt = rnd.choice((0,) * 9 + (.16,))
            y = WY + .2 - d / 2
            books[i].box((w - .003, d, h), (x + w / 2 + tilt * h / 2, y, z + .02 + h / 2), (0, tilt, 0))
            if not tilt and rnd.random() < .5:
                for q in (.18, .8):
                    band.box((w - .001, .006, .014), (x + w / 2, y - d / 2 - .001, z + .02 + h * q))
            x += tilt * h
        x += w
urns.done()
foliage("棚の緑", "leaf", plants, 9000, .045, 1)


def contact():
    m = bpy.data.materials.new("接地影")
    m.use_nodes = True
    m.node_tree.nodes.clear()
    N, L = m.node_tree.nodes.new, m.node_tree.links.new
    tc, gr, k, tr, df, mx, o = (N(f"ShaderNode{t}") for t in ("TexCoord", "TexGradient", "Math", "BsdfTransparent", "BsdfDiffuse", "MixShader", "OutputMaterial"))
    gr.gradient_type, k.operation, k.inputs[1].default_value = "SPHERICAL", "MULTIPLY", 1.6
    k.use_clamp, df.inputs[0].default_value = True, (.004, .002, .001, 1)
    for a, b in ((tc.outputs["Object"], gr.inputs[0]), (gr.outputs["Fac"], k.inputs[0]), (k.outputs[0], mx.inputs[0]), (tr.outputs[0], mx.inputs[1]), (df.outputs[0], mx.inputs[2]), (mx.outputs[0], o.inputs[0])):
        L(a, b)
    return m


M["contact"] = contact()


def pile(cx, cy, z, n, s=1.0):
    """横積みの本"""
    me = bpy.data.meshes.new("接地影")
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    ob = link("接地影", me, "contact")
    ob.location, ob.scale, ob.visible_shadow = (cx + .03 * s, cy, z + .003), (.46 * s, .26 if s < .7 else .19, 1), False  # 段の上では踏み面からはみ出さない幅
    z -= .004  # 床に沈めて接地させる
    for k in range(n):  # 下ほど大きい
        w, d, h, a = s * (.52 - .16 * k / n) * rnd.uniform(.94, 1), s * (.36 - .09 * k / n), s * rnd.uniform(.05, .1), rnd.uniform(-.3, .3) * (k > 0)
        b = books[rnd.randrange(len(BOOKS))]
        for q in (0, h - .012 * s):
            b.box((w, d, .012 * s), (cx, cy, z + q + .006 * s), (0, 0, a))
        page.box((w * .95, d * .94, h - .02 * s), (cx, cy, z + h / 2), (0, 0, a))
        z += h


for s in (-1, 1):
    for i, n in ((1, 3), (4, 5), (7, 2), (8, 4)):
        if (i + (s > 0)) % 2:
            pile(s * 1.45, -12 + run * (i + .5), B + rise * (i + 1), n, .8)
    pile(s * 1.5, -7.45, G, 4 + 3 * (s > 0), .62)  # アーチの手前の脇。奥の階段とは並べない
for b in books:
    b.done()
band.done(); page.done()

# 中2階の廊下とはしご
zg = rows[8] + .02
p, rail = Part("中2階の床", "wood", .015), Part("中2階の手すり", "gold", .006, 2)
p.box((2 * XW, .85, .1), (0, WY - .45, zg))
p.box((2 * XW, .06, .2), (0, WY - .9, zg - .02))
rail.cone(.028, .028, 2 * XW, (0, WY - .86, zg + .78), (0, math.pi / 2, 0), 16)
rail.cone(.014, .014, 2 * XW, (0, WY - .86, zg + .2), (0, math.pi / 2, 0), 12)
for k in range(93):
    rail.cone(.011, .011, .78, (-XW + .2 * k, WY - .86, zg + .4), seg=10)
for x in bays:
    if abs(x) > .7:
        p.box((.1, .7, .12), (x, WY - .3, zg - .1))
p.done(); rail.done()
lad = []
for x in (-3.0, 5.4):
    a, b = Vector((x, WY - .75, G)), Vector((x, WY - .35, zg - .2))
    for d in (-.2, .2):
        lad.append([(a + Vector((d, 0, 0)), .025), (b + Vector((d, 0, 0)), .025)])
    for k in range(1, 12):
        c = a.lerp(b, k / 12)
        lad.append([(c - Vector((.2, 0, 0)), .016), (c + Vector((.2, 0, 0)), .016)])
tube("はしご", "wood", lad)

# 時計(1ループで長針が1周)。中2階の手すりの前に掛ける
CLY, cz, UP = WY - .98, zg + .42, (math.pi / 2, 0, 0)
Part("時計の裏板", "dark", .02).cone(.45, .45, .08, (0, CLY, cz), UP, 64).done()
Part("時計の枠", "gold", .02).cone(.36, .33, .1, (0, CLY - .06, cz), UP, 64).done()
Part("文字盤", "face", .004).cone(.3, .3, .03, (0, CLY - .115, cz), UP, 64).done()
p = Part("時の刻み", "dark", .002)
for k in range(12):
    a = k * math.tau / 12
    p.box((.016, .012, .05), (.25 * math.sin(a), CLY - .135, cz + .25 * math.cos(a)), (0, a, 0))
p.done()
for nm, ln, w, y in (("短針", .15, .02, CLY - .145), ("長針", .22, .013, CLY - .155)):
    ob = Part(nm, "dark", .002).box((w, .008, ln), (0, y, cz + ln / 2 - .02)).done((0, y, cz))
    if nm == "長針":
        drive(ob, "rotation_euler", 1, W)
    else:
        ob.rotation_euler[1] = math.pi / 2

# ---------- 灯り ----------
lamps = []
li, br = Part("灯りの玉", "lamp", .002, 1), Part("灯りの金具", "gold", .006, 2)


def globe(x, y, z, r, n=16):
    lamps.append(((x, y, z), r))
    li.prism([[(x + r * math.sin(t) * math.cos(a), y + r * math.sin(t) * math.sin(a), z - r * math.cos(t)) for a in [k * math.tau / 24 for k in range(24)]]
              for t in [.12 + (math.pi - .24) * j / n for j in range(n + 1)]])


for s in (-1, 1):
    for x, y, z, r in ((2.1, -7.98, G + 1.12, .15), (2.45, -11.85, B + .98, .13)):  # 親柱の上
        br.cone(.1, .05, .12, (s * x, y, z + .06), seg=24)
        globe(s * x, y, z + .12 + r, r)
    for x, z in ((2.65, 1.75), (5.1, 1.2), (7.5, 1.2), (3.9, 6.0), (6.3, 6.0), (2.0, 8.2), (5.1, 8.8), (7.5, 9.2), (3.4, 10.8)):  # 壁の腕木
        br.cone(.05, .05, .03, (s * x, WY - .1, z - .1), UP, 24)
        br.cone(.012, .012, .3, (s * x, WY - .22, z - .13), UP, 12)
        br.cone(.03, .07, .06, (s * x, WY - .34, z - .12), seg=24)
        globe(s * x, WY - .34, z, .105)
br.done()
li.done(lamps=lamps)

# アーチの頂から吊るランプ(ゆれる)
o = (0, WY - .02, SP + AW)
for q in (Part("吊りランプの鎖", "gold", .004).cone(.012, .012, .3, (0, o[1], o[2] - .13), seg=12).cone(.1, .02, .07, (0, o[1], o[2] - .28), seg=32).cone(.02, .07, .05, (0, o[1], o[2] - .63), seg=32),
          Part("吊りランプ", "lamp", .004, 1).prism([[(r * math.cos(a), o[1] + r * math.sin(a), o[2] - z) for a in [k * math.tau / 32 for k in range(32)]]
                                                for r, z in [(.045 + .085 * math.sin(math.pi * k / 20) ** .8, .31 + .30 * k / 20) for k in range(21)]])):
    ob = q.done(o, [((0, 0, -.46), .17)] if q.mat == "lamp" else None)
    drive(ob, "rotation_euler", 1, f"0.05*sin({W})")

# 手前の組の吊りランプは、画面ではこの壁の中央上に重なる。そこを照らす光(カメラには映さない)
ob = Part("光だまり", "pool", .001, 1).cone(.35, .35, .02, (0, WY - 1.7, 5.5), UP, 32).done()
ob.visible_camera = ob.visible_glossy = False

# 鉢植え
pots, green = Part("鉢", "gold", .015), []
for s in (-1, 1):
    for x, y, k in ((2.75, -7.45, 1),):
        pots.cone(.15 * k, .23 * k, .36 * k, (s * x, y, G + .18 * k), seg=40)
        for _ in range(9):
            green.append((Vector((s * x, y, G + .62 * k)) + Vector([rnd.uniform(-.2, .2) * k for _ in range(3)]), rnd.uniform(.14, .24) * k))
pots.done()
foliage("鉢の緑", "leaf", green, 5200, .085, 1)

# 舞う紙
me = bpy.data.meshes.new("紙")
me.from_pydata([(u * .7, v, .13 * math.sin(v * 2.2) + .05 * u * v) for v in [-1 + j / 16 for j in range(33)] for u in [-1 + i / 8 for i in range(17)]], [],
               [(17 * j + i, 17 * j + i + 1, 17 * j + i + 18, 17 * j + i + 17) for j in range(32) for i in range(16)])
me.shade_smooth()
me.materials.append(M["sheet"])
fly, spots = random.Random(11), [(.06, -1.19), (-.55, -1.65)]  # 画面での位置(横, 高さ)。先頭の2枚は、寄ったとき絨毯の前を横切る


def clear(x, h):
    """灯り・時計・アーチの脚・手すり子・石段の前を避け、ほかの紙とも離す"""
    ok = (.6 < x < 1.4 and -.1 < h < 1.0) or (.85 < x < 4.6 and 2.6 < h < 3.4) or (2.6 < x < 4.6 and 1.3 < h < 3.4) \
        or (3.35 < x < 4.4 and -.4 < h < 1.3) or (3.2 < x < 4.7 and -3.2 < h < -2.4)
    return ok and all(math.hypot(x * side - p, h - q) > .75 for p, q in spots)


while len(spots) < 32:
    side = 1 if len(spots) % 2 else -1
    x, h = fly.uniform(.6, 4.7), fly.uniform(-3.2, 3.4)
    if clear(x, h):
        spots.append((x * side, h))
for i, (x, h) in enumerate(spots):
    ob = bpy.data.objects.new("紙", me)
    UNIT.objects.link(ob)
    ob.hide_render = i > 1 and h > -.9 and abs(x) < (1.45 if h < 1.1 else 1.25)  # 奥の広間のランプや本の山を隠す位置は描かない(ほかの紙の並びは変えない)
    y = fly.uniform(-11, -8.6) if i > 1 else (-9.2, -9.6)[i]
    c = (x, y, (h - y * .174) / .985)
    ob.scale = (fly.uniform(.07, .13) if i > 1 else .10,) * 3
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    ob.rotation_euler = ph
    for ax, amp in enumerate((.25 if i else .10, .15, .3)):
        drive(ob, "location", ax, f"{c[ax]:.4f}+{amp}*sin({W}+{ph[ax]:.3f})")
    drive(ob, "rotation_euler", 2, f"{ph[2]:.3f}+{rnd.choice((-1, 1))}*{W}")

bpy.context.scene.cycles.sample_clamp_direct, bpy.context.scene.cycles.sample_clamp_indirect = 2, 1  # 間接光の粒を抑える
bpy.context.scene.cycles.caustics_reflective = False  # 金具の照り返しが1コマだけの白い点になる
finish("zoom_library", [
    ("手前の広間からの光", (.02, 1, -.16), (1.0, .80, .58), 1.15, .06),
    ("補い", (-.2, 1, -.45), (1.0, .74, .55), .22, .5, False),
], (.55, .36, .28), .17, [(0, HAZE), (.5, HAZE)], pitch=math.radians(10))
