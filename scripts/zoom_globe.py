"""スノードームの家（無限ズーム）。使い方は zoom_sando.py と同じ。1ループ150コマ(5秒)以上で使う。

ドームの中の家 → 窓の中の部屋 → 机の上のスノードーム → ... と 1/12 ずつ入れ子になる。
ドームの中心は y=-0.3 で、次のドーム(1/12)は y=-0.025 = 家の部屋の中に来る。窓は家の正面中央、中心の高さ。
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zoom_lib import C, M, UNIT, Part, blob, drive, finish, foliage, link, material, rnd, tube, wave

HAZE = (1.0, .60, .28)
C.update(s=1 / 12, haze=HAZE, haze_depth=7.0, haze_pow=2.0)
W = wave()
WARM = ((1.0, .30, .05), (1.0, .80, .42))
M.update(
    snow=material("雪", (.80, .87, .98), .8, .05, 4, .006),
    roofsnow=material("軒の雪", (.50, .75, 1.0), .85, .03, 1.5, glow=.1, lamp=((0, .03, .14), (0, .03, .14))),
    topsnow=material("屋根の雪", (.46, .76, 1.0), .85, .03, 1.5, glow=.1, lamp=((0, .06, .33), (0, .06, .33))),  # 真上から暖色が当たり砂に見えるので、青みを足す
    ice=material("氷", (.70, .85, 1.0), .15, .05),
    log=material("丸太", (.30, .135, .055), .7, .35, 7, .008, stretch=(.12, 1, 1)),
    wood=material("木", (.36, .17, .07), .5, .3, 8, .003, stretch=(.15, 1, 1)),
    dark=material("濃い木", (.10, .04, .02), .65, .3, 8, .002, stretch=(.15, 1, 1)),
    red=material("赤", (.55, .03, .025), .55, .15, 5, .002),
    green=material("壁紙", (.085, .17, .125), .85, .12, 6),
    plaster=material("漆喰", (.62, .46, .30), .9, .12, 5, .004),
    fir=material("もみの木", (.03, .12, .06), .7, .4, 5, translucent=.1),
    stone=material("石", (.30, .28, .30), .85, .3, 6, .01),
    gold=material("金", (.95, .60, .20), .25, .1, 6, metal=1.0),
    stripe=material("壁紙の縞", (.60, .40, .15), .7, .1, 6),
    cream=material("陶器", (.85, .78, .66), .25, .04),
    cocoa=material("ココア", (.16, .06, .025), .3, .1),
    page=material("紙", (.85, .76, .58), .85, .1, 9),
    blue=material("青い本", (.04, .09, .20), .6, .2, 7),
    coal=material("炭", (.02, .02, .025), .7, .2),
    carrot=material("人参", (.95, .30, .03), .6, .1),
    lamp=material("灯り", (.4, .2, .06), .6, .05, glow=14.0, lamp=WARM),
    flame=material("炎", (.4, .2, .06), .6, 0, glow=110.0, lamp=((1.0, .34, .05), (1.0, .88, .55))),
    moonlight=material("月明かり", (.1, .1, .1), .9, 0, glow=2.7, lamp=((.66, .80, 1.0), (.66, .80, 1.0))),
    wax=material("ろう", (.90, .80, .64), .55, .04, translucent=.35, glow=.8, lamp=((0, 0, 0), (.70, .38, .14))),
    glaze=material("釉薬", (.07, .17, .22), .10, .12, 5),
    ceiling=material("天井の灯り", (.8, .6, .4), .6, 0, glow=3.4, lamp=WARM),
    bulbs=material("豆電球", (.4, .2, .06), .6, 0, glow=10.0, lamp=WARM),
)


def custom(name, build):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    build(m.node_tree.nodes.new, m.node_tree.links.new)
    return m


def glass(N, L):
    """中は素通し、縁だけ白く光る。屈折はさせない(中の景色がずれて入れ子が合わなくなる)"""
    lw, pw, tr, gl, em, a, b, o = (N(f"ShaderNode{t}") for t in ("LayerWeight", "Math", "BsdfTransparent", "BsdfGlossy", "Emission", "MixShader", "MixShader", "OutputMaterial"))
    pw.operation, pw.inputs[1].default_value = "POWER", 5.0
    gl.inputs["Roughness"].default_value = .05
    em.inputs[0].default_value, em.inputs[1].default_value = (.75, .88, 1, 1), .75
    a.inputs[0].default_value = .7
    for x, y in ((lw.outputs["Facing"], pw.inputs[0]), (gl.outputs[0], a.inputs[1]), (em.outputs[0], a.inputs[2]),
                 (pw.outputs[0], b.inputs[0]), (tr.outputs[0], b.inputs[1]), (a.outputs[0], b.inputs[2]), (b.outputs[0], o.inputs[0])):
        L(x, y)


def night(N, L):
    """ドームの奥に描かれた夜空"""
    tc, sp, mr, cr, em, o = (N(f"ShaderNode{t}") for t in ("TexCoord", "SeparateXYZ", "MapRange", "ValToRGB", "Emission", "OutputMaterial"))
    mr.inputs[1].default_value, mr.inputs[2].default_value = -1.2, 2.5
    for i, (p_, c) in enumerate(((0, (.16, .26, .42)), (.35, (.055, .12, .28)), (1, (.012, .022, .085)))):
        el = cr.color_ramp.elements[i] if i < 2 else cr.color_ramp.elements.new(p_)
        el.position, el.color = p_, (*c, 1)
    for x, y in ((tc.outputs["Object"], sp.inputs[0]), (sp.outputs[2], mr.inputs[0]), (mr.outputs[0], cr.inputs[0]), (cr.outputs[0], em.inputs[0]), (em.outputs[0], o.inputs[0])):
        L(x, y)


def flake(N, L):
    """縁へ行くほど透ける雪片"""
    lw, sb, pw, tr, em, mx, o = (N(f"ShaderNode{t}") for t in ("LayerWeight", "Math", "Math", "BsdfTransparent", "Emission", "MixShader", "OutputMaterial"))
    sb.operation, sb.inputs[0].default_value = "SUBTRACT", 1.0
    pw.operation, pw.inputs[1].default_value = "POWER", 1.4
    em.inputs[0].default_value = (.82, .90, 1, 1)
    for x, y in ((lw.outputs["Facing"], sb.inputs[1]), (sb.outputs[0], pw.inputs[0]), (pw.outputs[0], mx.inputs[0]),
                 (tr.outputs[0], mx.inputs[1]), (em.outputs[0], mx.inputs[2]), (mx.outputs[0], o.inputs[0])):
        L(x, y)


M["glass"], M["night"], M["flake"] = custom("ガラス", glass), custom("夜空", night), custom("雪片", flake)
Y0, R = -.3, 2.5  # ドームの中心と半径
GZ = -1.0  # 雪の地面
UP = (math.pi / 2, 0, 0)


def ball(part, c, r, n=16, tall=1.0):
    part.prism([[(c[0] + r * math.sin(t) * math.cos(a), c[1] + r * math.sin(t) * math.sin(a), c[2] - tall * r * math.cos(t)) for a in [k * math.tau / (n + 8) for k in range(n + 8)]]
                for t in [.06 + (math.pi - .12) * j / n for j in range(n + 1)]])


def grid_mesh(name, mat, vs, fs):
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.shade_smooth()
    return link(name, me, mat)


# ---------- ドーム ----------
def dome(name, mat, r, keep):
    n, m = 96, 128
    vs = [(r * math.sin(t) * math.cos(a), Y0 + r * math.sin(t) * math.sin(a), r * math.cos(t)) for t in [math.pi * .835 * j / n for j in range(n + 1)] for a in [k * math.tau / m for k in range(m)]]
    fs = [(j * m + k, j * m + (k + 1) % m, (j + 1) * m + (k + 1) % m, (j + 1) * m + k) for j in range(n) for k in range(m)]
    ob = grid_mesh(name, mat, vs, [f for f in fs if keep(sum(vs[i][1] for i in f) / 4)])
    ob.visible_shadow = ob.visible_diffuse = False


dome("ガラス", "glass", R, lambda y: y < Y0)
dome("奥の夜空", "night", R * .985, lambda y: y > Y0)
for _ in range(150):  # 星は止まった雪に見えるので置かない。ほかの物の並びを変えないよう乱数だけ進める
    a, t = rnd.uniform(.5, math.pi - .5), rnd.uniform(.12, 1.5)
    if math.sin(t) * math.sin(a) * R * .94 > .6:
        rnd.choice((.006, .009, .015))
# 台座
z0 = -R * .835
prof = [(1.62, .10), (1.72, .02), (1.80, -.10), (1.80, -.22), (1.94, -.34), (2.0, -.50), (2.0, -.86), (2.12, -.95), (2.12, -1.08)]
Part("台座", "dark", .025).prism([[(r * math.cos(a), Y0 + r * math.sin(a), z0 + z) for a in [k * math.tau / 128 for k in range(128)]] for r, z in prof]).done()
TZ = z0 - 1.08  # 机の面
p = Part("台座の金の輪", "gold", .012)
for r, z, h in ((1.83, -.13, .05), (2.03, -.48, .035), (2.03, -.84, .035)):
    p.cone(r, r, h, (0, Y0, z0 + z), seg=128)
p.done()
p = Part("台座の雪の紋", "gold", .004, 2)
for q in range(-2, 3):
    b = -math.pi / 2 + q * .42
    for k in range(6):
        a = k * math.pi / 3
        for ln, w, off in ((.12, .016, 0), (.045, .012, .6), (.045, .012, -.6)):
            o = .075 if off else 0
            cx, cz = o * math.sin(a) + ln / 2 * math.sin(a + off), o * math.cos(a) + ln / 2 * math.cos(a + off)
            p.box((w, .02, ln), (2.005 * math.cos(b) - math.sin(b) * cx, Y0 + 2.005 * math.sin(b) + math.cos(b) * cx, z0 - .66 + cz), (0, a + off, b + math.pi / 2))
p.done()

# ---------- 雪の地面 ----------
n, vs, fs = 60, [], []
for j in range(n + 1):
    for k in range(120):
        r, a = 2.2 * j / n, k * math.tau / 120
        x, y = r * math.cos(a), Y0 + r * math.sin(a)
        path = math.exp(-((x + .98 - .25 * (y + 1.2)) / .16) ** 2) * (y < -1.0)
        vs.append((x, y, GZ + .05 * math.sin(x * 2.1 + 1) * math.cos(y * 1.7) + .10 * max(0, y + .2) - .035 * path))
for j in range(1, 13):  # 雪はガラスの底まで詰まっている
    for k in range(120):
        x, y, z = vs[n * 120 + k]
        z += (z0 + .02 - z) * j / 12
        q = math.sqrt((R * .975) ** 2 - z * z) / math.hypot(x, y - Y0)
        vs.append((x * q, Y0 + (y - Y0) * q, z))
fs = [(j * 120 + k, j * 120 + (k + 1) % 120, (j + 1) * 120 + (k + 1) % 120, (j + 1) * 120 + k) for j in range(n + 12) for k in range(120)]
grid_mesh("雪の地面", "snow", vs, fs)

# ---------- 家 ----------
HX, FY, BY, EZ, RZ, EW = 1.25, -1.12, .95, .72, 1.62, 1.42  # 半幅、正面、背面、軒の高さ、棟の高さ、屋根の半幅
WX, WZ0, WZ1 = .40, -.42, .50  # 窓
logs, r = [], .062
for k in range(int((EZ - GZ + .1) / (2 * r * .93))):
    z = GZ - .02 + r + 2 * r * .93 * k
    hole = WZ0 - r * .6 < z < WZ1 + r * .6
    for a, b in (((-HX - .1, -WX - .02), (WX + .02, HX + .1)) if hole else ((-HX - .1, HX + .1),)):
        logs.append([((a + (b - a) * q / 6, FY + .02, z), r) for q in range(7)])
    for s in (-1, 1):
        logs.append([((s * HX, FY - .16 + (BY - FY + .26) * q / 4, z + r * .9), r) for q in range(5)])
tube("丸太の壁", "log", logs)
p = Part("妻壁", "wood", .006, 2)
for k in range(21):
    x = -1.2 + .12 * k
    h = (RZ - EZ) * (1 - abs(x) / EW)
    p.box((.112, .06, h), (x, FY + .03, EZ + h / 2 - .02))
p.done()
Part("妻壁の裏板", "dark", .004, 1).prism([[(-EW + .1, y, EZ - .05), (EW - .1, y, EZ - .05), (EW - .1, y, EZ + .093), (0, y, RZ + .03), (-EW + .1, y, EZ + .093)] for y in (FY + .055, FY + .085)]).done()
# 部屋の内側: 正面は窓のまわりだけ壁にする
iy, zc, zh = FY + .11, (EZ + GZ + .3) / 2, EZ - GZ + .3
p = Part("部屋の正面の壁", "plaster", .004, 2)
for a, b, c, d in ((-HX, -WX, GZ, EZ + .3), (WX, HX, GZ, EZ + .3), (-WX, WX, GZ, WZ0), (-WX, WX, WZ1, EZ + .3)):
    p.box((b - a, .04, d - c), ((a + b) / 2, iy, (c + d) / 2))
p.done()
p = Part("部屋の壁紙", "green", .004, 2).box((2 * HX, .04, zh), (0, BY, zc))
for s in (-1, 1):
    p.box((.04, BY - iy, zh), (s * (HX - .07), (BY + iy) / 2, zc))
p.done()
p = Part("壁紙の縞", "stripe", .0005, 1)
for k in range(41):
    p.box((.004, .003, 1.3), (-.6 + .03 * k, BY - .021, .1))
p.done()
p = Part("部屋の床と天井", "wood", .004, 2)
for z in (GZ + .03, EZ + .28):
    p.box((2 * HX, BY - FY - .12, .04), (0, (BY + FY) / 2 + .06, z))
p.done()
Part("天井の灯り", "ceiling", .004, 1).box((1.5, .9, .02), (0, -.35, EZ + .24)).done()
# 窓枠・雨戸・カーテン
wz, wh = (WZ0 + WZ1) / 2, WZ1 - WZ0
p = Part("窓枠", "dark", .010)
p.box((2 * WX + .16, .16, .06), (0, FY - .04, WZ1 + .03)).box((2 * WX + .24, .24, .055), (0, FY - .07, WZ0 - .03))
for s in (-1, 1):
    p.box((.06, .16, wh + .12), (s * (WX + .02), FY - .04, wz))
p.done()
blob("窓台の雪", "snow", [((s * .24, FY - .12, WZ0 - .004), (.25, .075, .022)) for s in (-1, 0, 1)], .08, 2, 4)
p = Part("雨戸", "red", .008)
for s in (-1, 1):
    for q in range(3):
        p.box((.075, .03, wh + .04), (s * (WX + .115 + .08 * q), FY - .075, wz))
    for z in (WZ0 + .15, WZ1 - .15):
        p.box((.235, .02, .045), (s * (WX + .195), FY - .1, z))
p.done()
for s in (-1, 1):  # ひだのあるカーテン。まん中を留めてある
    vs, n = [], 60
    for j in range(25):
        z = WZ1 + .02 - (wh + .08) * j / 24
        tie = .55 + .45 * min(1, abs(z + .16) / .34) ** 1.3
        vs += [(s * (WX + .03 - .165 * k / n * tie), FY + .155 + .010 * math.sin(k / n * 34) * tie, z) for k in range(n + 1)]
    grid_mesh("カーテン", "red", vs, [(j * (n + 1) + k, j * (n + 1) + k + 1, (j + 1) * (n + 1) + k + 1, (j + 1) * (n + 1) + k) for j in range(24) for k in range(n)])
    Part("カーテンの留め", "gold", .003).box((.10, .03, .018), (s * (WX - .02), FY + .155, -.16)).done()

# 窓の上の緑の飾り(寄ったときに板だけの絵にならないように)
sag = lambda x: WZ1 + .075 - .05 * math.sin(abs(x) / (WX + .10) * math.pi)
gar = [x * (WX + .10) / 16 for x in range(-16, 17)]
foliage("窓の飾り", "fir", [(Vector((x, FY - .15, sag(x))), .038) for x in gar], 90000, .020, 1)
p, q = Part("窓の飾りの実", "red", .001, 1), Part("窓の飾りの電球", "bulbs", .0005, 1)
lamps = []
for k, x in enumerate(gar):
    if k % 4 == 2:
        ball(p, (x, FY - .192, sag(x) + .006), .014, 10)
    if k % 4 == 0:
        ball(q, (x, FY - .196, sag(x) - .012), .012, 8, 1.3)
        lamps.append(((x, FY - .196, sag(x) - .012), .018))
p.done()
q.done(lamps=lamps).visible_glossy = False  # 豆電球はガラスの上縁に点線のように映るので、映り込みから外す

# 屋根・雪・つらら
ang = math.atan2(RZ - EZ, EW)
ln = math.hypot(EW, RZ - EZ) + .17  # 屋根の雪の端(1.575)からはみ出さない長さ


def eave(x):
    """屋根の正面の縁の高さ"""
    return RZ - abs(x) * (RZ - EZ) / EW


for nm, mat, off, th, bev, ex in (("屋根", "dark", 0, .07, .012, 0),):
    p = Part(nm, mat, bev)
    for s in (-1, 1):
        c = Vector((s * EW / 2, (FY + BY) / 2 - .06, (RZ + EZ) / 2 + .04)) + Vector((s * math.sin(ang), 0, math.cos(ang))) * off + Vector((s * math.cos(ang), 0, -math.sin(ang))) * .09
        p.box((ln + ex, BY - FY + .42 + ex, th), c, (0, s * ang, 0))
    p.done()
nx, ny, vs = 140, 80, []
edge = lambda d: math.sqrt(max(0, 1 - (1 - min(1, d / .13)) ** 2))
for j in range(ny + 1):
    for k in range(nx + 1):
        x, y = 1.575 * math.sin((k / nx - .5) * math.pi), -.145 + 1.26 * math.sin((j / ny - .5) * math.pi)
        hill = .030 * math.sin(3.1 * x + 1.3 * y + .6) + .022 * math.sin(5.3 * x - 2.7 * y + 2) + .014 * math.sin(8.7 * x + 4.1 * y)
        e = edge(1.575 - abs(x)) * edge(1.26 - abs(y + .145))
        top = RZ + .07 - (RZ - EZ) / EW * (abs(x) * (1 - e) + math.hypot(x, .14) * e)
        vs.append((x, y, top + e * (.20 + hill)))
grid_mesh("屋根の雪", "topsnow", vs, [(j * (nx + 1) + k, j * (nx + 1) + k + 1, (j + 1) * (nx + 1) + k + 1, (j + 1) * (nx + 1) + k) for j in range(ny) for k in range(nx)])
tube("棟木", "dark", [[((0, FY - .25, RZ + .03), .05), ((0, BY + .13, RZ + .03), .05)]])
lump, er = [], random.Random(23)
for s in (-1, 1):  # 大きさと間隔をばらし、重ねてつなげる
    x = .04
    while x < 1.50:
        rx = er.uniform(.09, .25)
        cx = min(x + rx * .5, 1.60 - rx)
        lump.append(((s * cx, FY - .25, eave(cx) + er.uniform(.105, .14)), (rx, .085, (.065 + .16 * rx) * er.uniform(.8, 1.25))))
        x += rx * er.uniform(.55, .95)
    lump += [((s * 1.40, FY - .25, eave(1.40) + .11), (.17, .085, .10)), ((s * 1.50, FY - .25, eave(1.50) + .085), (.13, .085, .085))]  # 屋根板の角を丸く包み、上の雪とつなぐ
blob("軒の雪だまり", "roofsnow", lump, .06, 2.0, 4)
p = Part("つらら", "ice", .002, 1)
for s in (-1, 1):
    for k in range(15):
        x, h = .12 + .1 * k, rnd.uniform(.05, .17)
        p.cone(.001, .014, h, (s * x, FY - .25, eave(x) + .02 - h / 2), seg=10)
p.done()
Part("煙突の芯", "coal", .004, 1).box((.35, .33, .68), (.62, 0, 1.44)).done()
p = Part("煙突", "stone", .012, 2)
for k in range(7):
    for q in (-1, 0, 1):
        p.box((.118 if q else (.16 if k % 2 else .09), .36, .088), ((.62 + .125 * q * (1.1 if k % 2 else .9)), 0, 1.16 + .096 * k))
p.done()
blob("煙突の雪", "roofsnow", [((.62, 0, 1.83), (.24, .22, .06))], .15, 2, 4)
# 妻の丸窓
Part("丸窓の枠", "dark", .01).cone(.17, .17, .07, (0, FY - .02, 1.06), UP, 48).done()
Part("丸窓", "lamp", .002, 1).cone(.125, .125, .03, (0, FY - .055, 1.06), UP, 48).done(lamps=[((0, FY - .05, 1.0), .22)])
Part("丸窓の桟", "dark", .004).box((.016, .02, .27), (0, FY - .075, 1.06)).box((.27, .02, .016), (0, FY - .075, 1.06)).done()
# 扉(左)とリース
dx = -.98
DH = 1.04
Part("扉", "red", .01).box((.38, .05, DH), (dx, FY - .065, GZ + DH / 2 + .03)).done()
Part("扉の鏡板", "red", .012).box((.27, .02, .36), (dx, FY - .092, GZ + .27)).box((.27, .02, .44), (dx, FY - .092, GZ + .76)).done()
Part("扉の枠", "dark", .01).box((.05, .07, DH + .06), (dx - .21, FY - .06, GZ + DH / 2 + .03)).box((.05, .07, DH + .06), (dx + .21, FY - .06, GZ + DH / 2 + .03)).box((.48, .07, .05), (dx, FY - .06, GZ + DH + .06)).done()
Part("扉の取っ手", "gold", .003).cone(.02, .02, .03, (dx + .155, FY - .10, GZ + .50), UP, 20).done()
foliage("リース", "fir", [(Vector((dx + .095 * math.cos(a), FY - .125, GZ + .78 + .095 * math.sin(a))), .032) for a in [k * math.tau / 18 for k in range(18)]], 160000, .014, 1)
p = Part("リースの実", "red", .002, 1)
for a in [k * math.tau / 9 + .2 for k in range(9)]:
    ball(p, (dx + .095 * math.cos(a), FY - .155, GZ + .78 + .095 * math.sin(a)), .011, 8)
p.done()
# 軒の豆電球
lamps, p = [], Part("軒の豆電球", "bulbs", .0005, 1)
for s in (-1, 1):
    for k in range(13):
        x = .06 + .12 * k
        c = (s * x, FY - .29, eave(x) - .05 - .025 * (k % 2))
        ball(p, c, .018, 8, 1.35)
        lamps.append((c, .026))
p.done(lamps=lamps).visible_glossy = False
tube("軒の電線", "coal", [[((c[0], c[1], c[2] + .022), .004) for c in sorted(q[0] for q in lamps)]])


# ---------- 庭 ----------
def tree(x, y, h, w):
    z = GZ - .05
    Part("幹", "log", .005).cone(.05 * w, .035 * w, .3, (x, y, z + .13), seg=20).done()
    leaves, snow = [], []
    for k in range(6):
        f = k / 5
        rr, zz = w * (.40 * (1 - f) + .07), z + .14 + (h - .19) * f
        for q in range(int(22 * (1 - f) + 7)):
            a, d = q * math.tau / int(22 * (1 - f) + 7) + k, rnd.uniform(.72, 1)
            at = lambda m, up: Vector((x + rr * m * math.cos(a), y + rr * m * math.sin(a), zz + up))
            leaves += [(at(d, -.03), .085 * w + .02), (at(.5, .06), .08 * w + .02)]
            if q % 2:
                snow.append((at(d * .95, .035), (.075 * w, .075 * w, .03)))
    snow.append(((x, y, z + h + .02), (.05, .05, .05)))
    foliage("枝葉", "fir", leaves, 22000, .034, 1)
    blob("枝の雪", "snow", snow, .2, 3, 2)


for t in ((1.62, -.75, 1.45, 1.0), (-1.68, -.35, 1.75, 1.05), (1.36, -1.38, .85, .75), (-1.62, .75, 1.5, 1.0), (1.70, .7, 1.8, 1.0)):
    tree(*t)
# 雪だるま
sx, sy, gz = .62, -1.85, GZ - .07
blob("雪だるま", "snow", [((sx, sy, gz + .14), (.18, .18, .165)), ((sx, sy, gz + .385), (.13, .13, .12)), ((sx, sy, gz + .575), (.095, .095, .09))], .02, 2, 4)
p = Part("雪だるまの炭", "coal", .001, 1)
for x, y, z in ((-.032, .088, .60), (.032, .088, .60), (0, .126, .34), (0, .131, .39), (0, .122, .44)):
    ball(p, (sx + x, sy - y, gz + z), .0115, 8)
p.done()
Part("雪だるまの鼻", "carrot", .001, 1).cone(.015, .002, .09, (sx, sy - .13, gz + .572), UP, 14).done()
Part("雪だるまの帽子", "dark", .004, 2).cone(.10, .10, .014, (sx, sy, gz + .645), seg=32).cone(.065, .06, .11, (sx, sy, gz + .70), seg=32).done()
tube("雪だるまのマフラー", "red", [[((sx + .095 * math.cos(a), sy + .095 * math.sin(a), gz + .495), .022) for a in [k * math.tau / 24 for k in range(25)]],
                             [((sx + .05, sy - .09, gz + .49), .02), ((sx + .075, sy - .13, gz + .42), .02), ((sx + .07, sy - .135, gz + .34), .018)]])
tube("雪だるまの腕", "dark", [[((sx + s * .11, sy, gz + .41), .009), ((sx + s * .22, sy - .02, gz + .48), .007), ((sx + s * .27, sy - .03, gz + .55), .004)] for s in (-1, 1)])
# 街灯
lx, ly = -.70, -1.75
Part("街灯", "coal", .004, 2).cone(.048, .028, .10, (lx, ly, GZ + .03), seg=20).cone(.014, .012, .72, (lx, ly, GZ + .3), seg=16) \
    .cone(.03, .055, .03, (lx, ly, GZ + .67), seg=6).cone(.07, .012, .06, (lx, ly, GZ + .85), seg=6).done()
Part("街灯の火", "lamp", .002, 1).lantern(.048, 6, .13, (lx, ly, GZ + .75)).done(lamps=[((lx, ly, GZ + .75), .08)])
blob("街灯の雪", "snow", [((lx, ly, GZ + .885), (.06, .06, .022))], .1, 2, 3)

# 物の根元に寄った雪
drift = []
for x, y, r, h in ((lx, ly, .12, .12), (sx, sy, .22, .055), (1.62, -.75, .32, .10), (-1.68, -.35, .32, .10), (1.36, -1.38, .24, .09), (-1.62, .75, .30, .10), (1.70, .7, .30, .10)):
    drift.append(((x, y, GZ - .02), (r, r, h)))
for k in range(13):
    x = -1.3 + 2.6 * k / 12
    if abs(x - dx) > .26:
        drift.append(((x, FY - .06, GZ - .01), (.16, .10, .05 + .02 * math.sin(k * 2.7))))
blob("根元の雪", "snow", drift, .12, 2.5, 3)
# 月明かり: ドームの内側から照らし、影を落とす(カメラには映さない)
ob = Part("月明かり", "moonlight", .001, 1).cone(.5, .5, .01, (-.75, -2.05, 1.15), Vector((-.55, -.75, .9)).to_track_quat("Z", "Y").to_euler(), 32).done()
ob.visible_camera = ob.visible_glossy = ob.visible_transmission = False

# 降る雪: 1ループで上から下へ1回。端で大きさが0になるので継ぎ目が出ない
flakes = []
for k in range(3):
    me = bpy.data.meshes.new("雪片")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
    for v in bm.verts:
        v.co *= 1 + .28 * math.sin(2.3 * v.co.x + 1.7 * k) * math.cos(2.9 * v.co.z + k) + .12 * math.sin(5 * v.co.z + 4 * v.co.x + 2 * k)
    bm.to_mesh(me)
    me.shade_smooth()
    me.materials.append(M["flake"])
    flakes.append(me)
back, sway = random.Random(5), random.Random(9)
for _ in range(450):
    if _ < 330:
        a, q = rnd.uniform(0, math.tau), 2.2 * math.sqrt(rnd.random())
        x, y = q * math.cos(a), Y0 + q * math.sin(a)
    else:  # 屋根の上の空。屋根に降りて消える
        x, y, a = -1.55 + 3.1 * (_ * .618034 % 1), back.uniform(-1.0, .6), back.uniform(0, math.tau)
        q = math.hypot(x, y - Y0)
    if _ >= 330:
        pass
    elif FY - .35 < y < BY + .2 and abs(x) < HX + .3:  # 家の中には降らせない
        continue
    elif y < FY and abs(x) < 1.25:  # ズームの正面は空ける(大写しの雪玉が横切らない)
        continue
    top, f0, s = math.sqrt((R * .975) ** 2 - q * q), rnd.random(), rnd.choice((.006, .009, .012, .017)) * rnd.uniform(.85, 1.15)
    ob = bpy.data.objects.new("雪片", flakes[_ % 3])
    ob.rotation_euler, ob.visible_shadow = (a, 2 * a, 3 * a), False
    UNIT.objects.link(ob)
    low = GZ if _ < 330 else RZ + .18 - (RZ - EZ) / EW * abs(x)
    turns = max(1, round(3.2 / (top - low))) + (_ >= 330 and sway.random() < .35)  # 落ちる距離が短い粒は、その分だけ何度も降らせて速さをそろえる
    u = f"({f0:.3f}+{turns}*frame/{C['loop']}-floor({f0:.3f}+{turns}*frame/{C['loop']}))"
    drive(ob, "location", 0, f"{x:.4f}+{sway.uniform(.03, .13):.3f}*sin({W}+{a:.3f})")
    ob.location[1] = y
    drive(ob, "location", 2, f"{top:.4f}-{top - low:.4f}*{u}")
    for ax in range(3):
        drive(ob, "scale", ax, f"{s:.4f}*min(1,12*{u},12*(1-{u}))")

# ---------- 部屋の中(次のドームが乗る机のまわり)。寸法は家の縮尺 ----------
tz = TZ / 12
Part("机", "wood", .006).box((1.9, 1.05, .05), (0, -.12, tz - .025)).done()
p = Part("机の引き出し", "wood", .005)
Part("机の胴", "dark", .004).box((1.5, .7, .72), (0, -.10, tz - .41)).done()
for k in (-2, -1, 0, 1, 2):
    for q in (0, 1):
        p.box((.285, .02, .17), (.30 * k, -.455, tz - .15 - .19 * q))
p.done()
p = Part("引き出しのつまみ", "gold", .001, 1)
for k in (-2, -1, 0, 1, 2):
    for q in (0, 1):
        ball(p, (.30 * k, -.475, tz - .15 - .19 * q), .011, 10)
p.done()
p = Part("机の板目", "dark", .0003, 1)
for k in range(8):
    p.box((1.9, .0012, .001), (0, -.60 + .14 * k, tz + .0002))
p.done()
z = tz
for w, d, h, c, a in ((.19, .14, .030, "red", .1), (.175, .13, .026, "blue", -.12), (.16, .12, .034, "dark", .2)):
    x, y = -.285, .05
    Part("机の本", c, .0015).box((w, d, .004), (x, y, z + .002), (0, 0, a)).box((w, d, .004), (x, y, z + h - .002), (0, 0, a)).done()
    Part("机の本の紙", "page", .001).box((w * .96, d * .94, h - .006), (x, y, z + h / 2), (0, 0, a)).done()
    z += h
# マグカップ
mx, my = .312, -.12
Part("マグ", "glaze", .001, 2).prism([[(mx + q * math.cos(a), my + q * math.sin(a), tz + h) for a in [k * math.tau / 48 for k in range(48)]] for q, h in ((.034, 0), (.040, .004), (.041, .085), (.0375, .086), (.0365, .075))]).done()
Part("ココア", "cocoa", .0005, 1).cone(.0366, .0366, .002, (mx, my, tz + .0775), seg=48).done()
p = Part("マシュマロ", "cream", .002)
for q in range(4):
    p.box((.014, .014, .012), (mx + .017 * math.cos(q * 1.7), my + .017 * math.sin(q * 1.7), tz + .081), (0, .2, q))
p.done()
tube("マグの取っ手", "glaze", [[((mx - .038 - .030 * math.sin(t), my - .015, tz + .045 + .026 * math.cos(t)), .006) for t in [math.pi * k / 14 for k in range(15)]]])
# ろうそく
lamps, fl = [], Part("炎", "flame", .0005, 1)
for x, y, h, up in ((-.265, .04, .09, .09), (.236, .20, .17, 0)):
    z = tz + up
    Part("燭台", "gold", .002).cone(.030, .034, .008, (x, y, z + .004), seg=40).done()
    Part("ろうそく", "wax", .0015).lantern(.0157, 32, h, (x, y, z + .008 + h / 2)).done(lamps=[((x, y, z + .008 + h), .05)])  # 火に近いほど明るい
    c = (x, y, z + h + .030)
    fl.prism([[(x + q * math.cos(a), y + q * math.sin(a), c[2] + d) for a in [k * math.tau / 16 for k in range(16)]] for q, d in ((.002, -.02), (.0075, -.010), (.0082, 0), (.005, .014), (.001, .027))])
    lamps.append(((c[0], c[1], c[2] - .004), .026))
fl.done(lamps=lamps)
# 机の上のもみの枝と赤い実
twig = [(Vector((s * (.10 + .022 * k), -.27 + .010 * k + rnd.uniform(-.01, .01), tz + .012)), .022) for s in (-1, 1) for k in range(7)]
foliage("机の枝", "fir", twig, 130000, .016, 1)
p = Part("机の赤い実", "red", .0005, 1)
for k, dy, r in ((0, .046, .0078), (1, .039, .0070), (4, .045, .0082), (6, .040, .0068), (7, .046, .0074), (9, .039, .0070), (10, .047, .0080), (13, .041, .0072)):
    c = twig[k][0]
    ball(p, (c.x + .006, c.y - dy, tz + r), r, 8)
p.done()
# 奥の壁の電飾
lamps, p, wires = [], Part("部屋の電飾", "bulbs", .0003, 1), []
for zz in (.475, .13):
    wires.append([])
    for k in range(37):
        x = -.54 + .03 * k
        z = zz - .045 * abs(math.sin((x + .54) / .27 * math.pi))
        wires[-1].append(((x, BY - .06, z), .0022))
        if k % 2 == 0:
            ball(p, (x, BY - .065, z - .012), .0085, 8, 1.3)
            lamps.append(((x, BY - .065, z - .012), .013))
tube("電飾の線", "dark", wires)
p.done(lamps=lamps).visible_glossy = False

cy = bpy.context.scene.cycles
cy.sample_clamp_direct, cy.sample_clamp_indirect = 4, 2  # 間接光の粒を抑える
cy.caustics_reflective = cy.caustics_refractive = False  # 照り返しの筋がコマごとに形を変えるので出さない
finish("zoom_globe", [
    ("窓辺の光", (.5, .9, -.8), (1.0, .82, .66), 1.2, .08, False),
    ("雪明かり", (-.6, .7, -.5), (.45, .62, 1.0), .6, .3, False),
], (.45, .50, .75), .35, [(0, HAZE), (.5, HAZE)], levels=range(-3, 5), pitch=math.radians(7))
