"""終わらない参道（無限ズーム）。

blender --background --python-exit-code 1 --python scripts/zoom_sando.py -- <出力先> <コマ 例 0,15,90> <サンプル> <解像度%>

仕組み: 参道1組(UNIT)を、原点を中心に 1/4 ずつ縮めて入れ子に並べる。原点を見る平行投影カメラの
表示範囲を LOOP コマで 1/4 にすると、LOOPコマ目が0コマ目と同じ絵になる。
石段の下端(y=-12, z=B)は、1段手前の踊り場の奥端(y=-3, z=G)のちょうど4倍なので、階段が地続きになる。
ループを壊さない決まり: 光は太陽と発光面だけ(点光源は縮尺で明るさが変わる)、凹凸の深さは縮尺 scl を掛ける、
模様は部品の座標で決める(Object Info の乱数は段ごとに変わるので使わない)。
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector, noise

out, frames, samples, pct = sys.argv[sys.argv.index("--") + 1:][:4]
LOOP, S, LEVELS, PITCH = 90, 0.25, range(-5, 6), math.radians(14)
HAZE = (1.0, 0.52, 0.42)
rnd = random.Random(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
UNIT = bpy.data.collections.new("参道1組")  # シーンには直接置かず、インスタンスだけ映す


# ---------- 材質 ----------
def material(name, col, rough=0.6, var=0.25, scale=3.0, bump=0.0, top=None, glow=0.0, translucent=0.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new

    def attr(a):
        n = N("ShaderNodeAttribute")
        n.attribute_type, n.attribute_name = "INSTANCER", a
        return n.outputs["Fac"]

    def math_(op, a, b):
        n = N("ShaderNodeMath")
        n.operation = op
        for s, v in zip(n.inputs, (a, b)):
            if isinstance(v, (int, float)):
                s.default_value = v
            else:
                L(v, s)
        return n.outputs[0]

    def mix(fac, a, b):
        n = N("ShaderNodeMix")
        n.data_type = "RGBA"
        L(fac, n.inputs[0])
        for s, v in ((n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, tuple):
                s.default_value = (*v, 1)
            else:
                L(v, s)
        return n.outputs[2]

    tc = N("ShaderNodeTexCoord").outputs["Object"]
    nz = N("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = scale, 6
    L(tc, nz.inputs["Vector"])
    ramp = N("ShaderNodeMapRange")
    ramp.inputs[1].default_value, ramp.inputs[2].default_value = 0.35, 0.65
    L(nz.outputs[0], ramp.inputs[0])
    color = mix(ramp.outputs[0], tuple(c * (1 - var) for c in col), tuple(min(1, c * (1 + var)) for c in col))
    if top:  # 上を向いた面だけ苔
        sep = N("ShaderNodeSeparateXYZ")
        L(N("ShaderNodeNewGeometry").outputs["Normal"], sep.inputs[0])
        up = N("ShaderNodeMapRange")
        up.inputs[1].default_value, up.inputs[2].default_value = 0.45, 0.8
        L(math_("ADD", sep.outputs[2], math_("MULTIPLY", math_("SUBTRACT", nz.outputs[0], 0.5), 0.9)), up.inputs[0])
        color = mix(up.outputs[0], color, top)
    bsdf = N("ShaderNodeBsdfPrincipled")
    L(color, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if glow:
        bsdf.inputs["Emission Color"].default_value = (*col, 1)
        bsdf.inputs["Emission Strength"].default_value = glow
    if bump:
        nb = N("ShaderNodeTexNoise")
        nb.inputs["Scale"].default_value, nb.inputs["Detail"].default_value = scale * 5, 8
        L(tc, nb.inputs["Vector"])
        b = N("ShaderNodeBump")
        L(nb.outputs[0], b.inputs["Height"])
        L(math_("MULTIPLY", attr("scl"), bump), b.inputs["Distance"])
        L(b.outputs[0], bsdf.inputs["Normal"])
    sh = bsdf.outputs[0]
    if translucent:
        t, mx = N("ShaderNodeBsdfTranslucent"), N("ShaderNodeMixShader")
        L(color, t.inputs[0])
        mx.inputs[0].default_value = translucent
        L(sh, mx.inputs[1]); L(t.outputs[0], mx.inputs[2])
        sh = mx.outputs[0]
    # 奥の段ほど光に溶ける(dep = 段の番号 - ズームの進み)
    fac = N("ShaderNodeMapRange")
    fac.inputs[1].default_value, fac.inputs[2].default_value, fac.inputs[4].default_value = 0.0, 4.6, 1.0
    L(attr("dep"), fac.inputs[0])
    em, mx = N("ShaderNodeEmission"), N("ShaderNodeMixShader")
    em.inputs[0].default_value = (*HAZE, 1)
    L(math_("MULTIPLY", fac.outputs[0], N("ShaderNodeLightPath").outputs["Is Camera Ray"]), mx.inputs[0])
    L(sh, mx.inputs[1]); L(em.outputs[0], mx.inputs[2])
    L(mx.outputs[0], N("ShaderNodeOutputMaterial").inputs[0])
    return m


M = dict(
    red=material("朱", (0.80, 0.060, 0.018), 0.38, 0.15, 2.5, 0.004),
    black=material("黒漆", (0.018, 0.016, 0.022), 0.3, 0.3, 4, 0.002),
    gold=material("金", (0.9, 0.55, 0.16), 0.3, 0.1, 6, metal=1.0),
    stone=material("石", (0.23, 0.20, 0.28), 0.85, 0.25, 2.2, 0.02),
    step=material("石段", (0.58, 0.53, 0.56), 0.8, 0.18, 1.7, 0.015),
    rock=material("岩", (0.15, 0.13, 0.21), 0.9, 0.4, 1.3, 0.05, top=(0.17, 0.34, 0.12)),
    moss=material("苔", (0.17, 0.33, 0.11), 0.95, 0.45, 2.5, 0.05),
    bark=material("幹", (0.085, 0.05, 0.05), 0.9, 0.4, 5, 0.03),
    sakura=material("桜", (1.0, 0.66, 0.73), 0.7, 0.08, 1.2, translucent=0.4),
    sakura_in=material("桜の奥", (0.85, 0.36, 0.48), 0.9, 0.15, 2.0),
    leaf=material("葉", (0.13, 0.32, 0.13), 0.6, 0.4, 2.0, translucent=0.25),
    straw=material("縄", (0.62, 0.45, 0.22), 0.9, 0.25, 14, 0.01),
    paper=material("紙垂", (0.9, 0.88, 0.86), 0.8, 0.03),
    lamp=material("灯り", (1.0, 0.50, 0.16), 0.6, 0.05, glow=5.0),
)


# ---------- 形 ----------
def link(name, me, mat):
    ob = bpy.data.objects.new(name, me)
    me.materials.append(M[mat])
    UNIT.objects.link(ob)
    return ob


class Part:
    """同じ材質の部品を1メッシュにまとめ、角を全部丸める。頂点はUNITの座標で持つ。"""

    def __init__(self, name, mat, bevel=0.02):
        self.name, self.mat, self.bevel, self.bm = name, mat, bevel, bmesh.new()

    def box(self, size, loc, rot=(0, 0, 0)):
        bmesh.ops.create_cube(self.bm, size=1, matrix=Matrix.LocRotScale(Vector(loc), _e(rot), Vector(size)))
        return self

    def cone(self, r1, r2, h, loc, rot=(0, 0, 0), seg=40):
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h,
                              matrix=Matrix.LocRotScale(Vector(loc), _e(rot), None))
        return self

    def prism(self, rings):
        """同じ点数の断面を順につなぐ。"""
        vs = [[self.bm.verts.new(p) for p in r] for r in rings]
        n = len(rings[0])
        for a, b in zip(vs, vs[1:]):
            for i in range(n):
                self.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        self.bm.faces.new(vs[0][::-1])
        self.bm.faces.new(vs[-1])
        return self

    def done(self, origin=None):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        if origin:
            bmesh.ops.translate(self.bm, verts=self.bm.verts, vec=-Vector(origin))
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        me.shade_smooth()
        ob = link(self.name, me, self.mat)
        ob.location = origin or (0, 0, 0)
        b = ob.modifiers.new("R", "BEVEL")
        b.width, b.segments, b.limit_method, b.angle_limit, b.harden_normals = self.bevel, 4, "ANGLE", 0.6, True
        return ob


def _e(rot):
    return Euler(rot).to_quaternion()


def tube(name, mat, lines):
    """lines = [[(点, 半径), ...], ...]"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1.0, 4, True
    for ln in lines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(ln) - 1)
        for p, (co, r) in zip(sp.points, ln):
            p.co, p.radius = (*co, 1), r
        sp.use_smooth = True
    return link(name, cu, mat)


def blob(name, mat, items, amp, freq, sub=5):
    """items = [(中心, 半径xyz), ...] ノイズで崩した球"""
    bm = bmesh.new()
    for c, r in items:
        c, r = Vector(c), Vector(r)
        new = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)["verts"]
        for v in new:
            q = v.co * freq + c * 3.1
            k = 1 + amp * (noise.fractal(q, 0.9, 2.1, 5) + 0.7 * abs(noise.noise(q * 0.8)) - 0.2)
            v.co = c + Vector((v.co.x * r.x, v.co.y * r.y, v.co.z * r.z)) * k
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    me.shade_smooth()
    return link(name, me, mat)


def foliage(name, mat, balls, density, size, petals):
    """球のまわりに花(花びら5枚)か葉(1枚)をまく。"""
    vs, fs = [], []
    for c, r in balls:
        c = Vector(c)
        for _ in range(int(density * r * r)):
            d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
            k = 0.82 + 0.25 * noise.noise(d * 2.2 + c * 2) + rnd.uniform(-0.12, 0.16)
            p = c + Vector((d.x, d.y, d.z * 0.8)) * r * k
            nrm = (d + Vector((rnd.uniform(-.7, .7), rnd.uniform(-.7, .7), rnd.uniform(-.7, .7)))).normalized()
            a = nrm.orthogonal().normalized()
            b = nrm.cross(a)
            s, ph = size * rnd.uniform(0.7, 1.25), rnd.uniform(0, 6.28)
            for j in range(petals):
                t = ph + j * math.tau / petals
                u, w = a * math.cos(t) + b * math.sin(t), -a * math.sin(t) + b * math.cos(t)
                i = len(vs)
                vs += [p, p + (u * .6 + w * .36 + nrm * .18) * s, p + (u + nrm * .3) * s,
                       p + (u * .6 - w * .36 + nrm * .18) * s]
                fs.append((i, i + 1, i + 2, i + 3))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    return link(name, me, mat)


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
Part("地面", "moss", 0.08).prism([[(x, y, z) for x, y in ring] for z in (G - .7, G - 0.03)]).done()
p = Part("石畳", "step", 0.02)
for i, y in enumerate([-8, -7.2, -6.15, -5.1, -4.05]):
    hw, d = (1.9, .8) if i == 0 else (1.25, 1.05)
    cuts = [-hw, -hw * (.1 if i % 2 else .45), hw * (.5 if i % 2 else .2), hw]
    for a, b in zip(cuts, cuts[1:]):
        p.box((b - a - .014, d - .014, .2), ((a + b) / 2, y + d / 2, G - .1 + rnd.uniform(0, .01)))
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

# 植え込み
bush = [((s * x, y, z), r) for s in (-1, 1) for x, y, z, r in
        ((2.8, -11.3, slope(-11.3) + .1, .42), (3.0, -10.1, slope(-10.1) + .1, .48), (2.85, -8.9, slope(-8.9) + .1, .42), (3.75, -9.6, slope(-9.6) - .1, .55), (3.9, -7.3, G + .15, .45), (1.95, -4.0, G + .1, .24), (3.1, -4.8, G + .15, .36),
         (2.75, -10.7, slope(-10.7) + .05, .36), (2.7, -9.5, slope(-9.5) + .1, .36), (3.5, -10.9, slope(-10.9), .5), (3.55, -8.6, slope(-8.6) + .1, .48), (4.4, -9.0, slope(-9.0) - .1, .5), (4.3, -10.2, slope(-10.2) - .2, .5), (2.75, -8.1, G + .1, .34), (4.6, -6.6, G + .1, .45))]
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
Part("額の枠", "black", .02).box((.62, .12, .86), (0, GY - .27, G + 4.55), (-.14, 0, 0)).done()
Part("額の縁", "gold", .012).box((.54, .03, .78), (0, GY - .34, G + 4.56), (-.14, 0, 0)).done()
Part("額の面", "black", .01).box((.46, .03, .70), (0, GY - .36, G + 4.56), (-.14, 0, 0)).done()
p = Part("額の紋", "gold", .008)  # 桜の紋
for j in range(5):
    t = j * math.tau / 5
    p.cone(.06, .05, .03, (math.sin(t) * .085, GY - .385, G + 4.565 + math.cos(t) * .085), (math.pi / 2, 0, 0), 24)
p.done()

# しめ縄と紙垂
def rope_at(x):
    return Vector((x, GY - .3, G + 3.85 - .17 * (1 - (x / 2.1) ** 2)))


tube("しめ縄", "straw", [[(rope_at(x) + Vector((0, math.cos(a), math.sin(a))) * .038 * th, .04 * th)
     for i in range(241) for x in [-2.1 + 4.2 * i / 240] for th in [1.35 - .6 * abs(x) / 2.1]
     for a in [x * 9 + k * math.tau / 3]] for k in range(3)])
vs, fs = [], []
for x in (-1.35, -.45, .45, 1.35):
    o = rope_at(x) + Vector((0, -.06, -.05))
    for j in range(4):
        a, i = o + Vector((.045 * j - .07, -.012 * j, -.095 * j)), len(vs)
        vs += [a, a + Vector((.12, 0, 0)), a + Vector((.135, .01, -.12)), a + Vector((.015, .01, -.12))]
        fs.append((i, i + 1, i + 2, i + 3))
me = bpy.data.meshes.new("紙垂")
me.from_pydata(vs, [], fs)
link("紙垂", me, "paper")


def drive(ob, path, idx, expr):
    d = ob.driver_add(path, idx) if idx is not None else ob.driver_add(path)
    d.driver.type, d.driver.expression = "SCRIPTED", expr


W = f"frame*{math.tau / LOOP:.9f}"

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
        ob = q.done(o)
        drive(ob, "rotation_euler", 1, f"0.07*sin({W}+{s})")

# 石段のあんどん
fr, li = Part("あんどんの枠", "black", .006), Part("あんどんの紙", "lamp", .01)
for s in (-1, 1):
    for i in (0, 3, 6, 9):
        x, y = s * 2.09, -12 + run * (i + .5)
        z = slope(y) + .24
        li.box((.17, .17, .28), (x, y, z + .2))
        for dx in (-.095, .095):
            for dy in (-.095, .095):
                fr.box((.025, .025, .38), (x + dx, y + dy, z + .19))
        for h in (.04, .37):
            fr.box((.24, .24, .03), (x, y, z + h))
        fr.cone(.17, .05, .09, (x, y, z + .42), (0, 0, math.pi / 4), 4)
fr.done()
li.done()

# 石灯籠
st, li = Part("石灯籠", "stone", .025), Part("石灯籠の火", "lamp", .01)
H6 = math.pi / 6
for s in (-1, 1):
    x, y = s * 3.2, -7.7
    for r1, r2, h, z in ((.34, .3, .16, .08), (.15, .13, .75, .5), (.2, .3, .14, .95), (.46, .12, .28, 1.58), (.09, .03, .2, 1.8)):
        st.cone(r1, r2, h, (x, y, G + z), (0, 0, H6), 6)
    for k in range(6):
        t = k * math.tau / 6 + H6
        st.box((.06, .06, .42), (x + .23 * math.cos(t), y + .23 * math.sin(t), G + 1.23))
    li.cone(.2, .2, .38, (x, y, G + 1.22), (0, 0, H6), 6)
st.done()
li.done()

# 桜
lines, balls = [], []
for s in (-1, 1):
    base = Vector((s * 4.05, -5.6, G - .1))
    crown = [Vector((s * x, y, z)) for x, y, z in
             ((3.3, -6.0, 4.75), (4.5, -6.2, 4.2), (5.0, -5.4, 2.9), (3.9, -5.2, 5.5), (2.5, -5.5, 5.35), (4.6, -6.8, 3.2), (3.45, -5.4, 3.35))]
    crown = [c + Vector([rnd.uniform(-.22, .22) for _ in range(3)]) for c in crown]
    fork = base + Vector((-s * .25, .05, 2.0))
    lines.append([(base.lerp(fork, t) + Vector((s * .16 * math.sin(t * 5), .1 * math.sin(t * 4), 0)), .34 - .15 * t + .12 * max(0, .2 - t) * 5) for t in [i / 12 for i in range(13)]])
    end = lines[-1][-1][0]
    for c in crown:
        bend = Vector((rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), .35))
        lines.append([(end.lerp(c, t) + bend * math.sin(math.pi * t), .15 * (1 - t) + .03) for t in [i / 12 for i in range(13)]])
        r = rnd.uniform(.85, 1.1)
        balls.append((c, r))
        for _ in range(4):
            d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, .7))).normalized()
            balls.append((c + d * r * .85, r * rnd.uniform(.42, .6)))
tube("幹", "bark", lines)
blob("花の奥", "sakura_in", [(c, (r * .68, r * .68, r * .55)) for c, r in balls], .2, 1.6, 3)
foliage("桜", "sakura", balls, 1500, .075, 5)

# 散り敷いた花びら
vs, fs = [], []
for _ in range(2600):
    y = rnd.uniform(-12, -3.1)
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
    c = (rnd.choice((-1, 1)) * rnd.uniform(.9, 5), rnd.uniform(-12, -4), rnd.uniform(-1.5, 6))
    ob.scale = (rnd.uniform(.026, .045),) * 3
    ob.rotation_euler = [rnd.uniform(0, 6.28) for _ in range(3)]
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    for ax, amp in enumerate((.35, .2, .22)):
        drive(ob, "location", ax, f"{c[ax]:.4f}+{amp}*sin({W}+{ph[ax]:.3f})")
    drive(ob, "rotation_euler", 0, f"{ph[0]:.3f}+{rnd.choice((-1, 1))}*{W}")

# ---------- 入れ子・光・カメラ ----------
for n in LEVELS:
    e = bpy.data.objects.new(f"段{n:+d}", None)
    e.instance_type, e.instance_collection = "COLLECTION", UNIT
    e.scale = (S ** n,) * 3
    e["scl"], e["dep"] = float(S ** n), float(n)
    sc.collection.objects.link(e)
    drive(e, '["dep"]', None, f"{n}-frame/{LOOP}")


def sun(name, direction, col, power, angle, shadow=True):
    li = bpy.data.lights.new(name, "SUN")
    li.color, li.energy, li.angle, li.use_shadow = col, power, angle, shadow
    ob = bpy.data.objects.new(name, li)
    ob.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(ob)


sun("主光", (.45, .8, -.85), (1.0, .80, .68), 4.2, .12)
sun("逆光", (-.35, -.8, -.5), (1.0, .42, .40), 3.0, .2)
sun("正面の補い", (-.2, 1, -.15), (.80, .70, 1.0), 1.1, .5, False)
sc.world = bpy.data.worlds.new("空の光")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (.30, .22, .55, 1), .55

cam = bpy.data.cameras.new("カメラ")
cam.type, cam.clip_end = "ORTHO", 1000
co = bpy.data.objects.new("カメラ", cam)
co.location = Vector((0, -math.cos(PITCH), math.sin(PITCH))) * 70
co.rotation_euler = (math.pi / 2 - PITCH, 0, 0)
sc.collection.objects.link(co)
sc.camera = co
drive(cam, "ortho_scale", None, f"10*pow({S},frame/{LOOP})")

me = bpy.data.meshes.new("空")
me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
sky = bpy.data.objects.new("空", me)
sky.parent, sky.location = co, (0, 0, -300)
for a in ("diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
    setattr(sky, f"visible_{a}", False)
for ax in (0, 1):
    drive(sky, "scale", ax, f"10*pow({S},frame/{LOOP})")
sc.collection.objects.link(sky)
m = bpy.data.materials.new("空")
m.use_nodes = True
nt = m.node_tree
nt.nodes.clear()
tc, ln, cr, em, mo = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeVectorMath", "ShaderNodeValToRGB", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
ln.operation = "LENGTH"
nt.links.new(tc.outputs["Object"], ln.inputs[0])
nt.links.new(ln.outputs["Value"], cr.inputs[0])
nt.links.new(cr.outputs[0], em.inputs[0])
nt.links.new(em.outputs[0], mo.inputs[0])
stops = [(0, HAZE), (.06, HAZE), (.17, (.72, .20, .27)), (.32, (.20, .07, .25)), (.55, (.035, .022, .12))]
for i, (pos, c) in enumerate(stops):
    el = cr.color_ramp.elements[i] if i < 2 else cr.color_ramp.elements.new(pos)
    el.position, el.color = pos, (*c, 1)
me.materials.append(m)

# ---------- 描画 ----------
r = sc.render
r.engine = "CYCLES"
sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", int(samples), True
sc.cycles.seed = 3  # 全コマ同じ種。ループの継ぎ目でノイズの出方もそろう
sc.cycles.max_bounces = 4
r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = 1080, 1920, int(pct), 30
r.image_settings.file_format, r.dither_intensity = "PNG", 1.0
sc.view_settings.view_transform = "Standard"
sc.frame_start, sc.frame_end = 0, LOOP - 1

os.makedirs(out, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(out, "..", "zoom_sando.blend")), compress=True)
# 石段の地続きの検査: 下端が、1段手前の踊り場の奥端と重なること
assert math.isclose(slope(-12) * S, slope(-8)) and -12 * S == -3
for f in map(int, frames.split(",")):
    sc.frame_set(f)
    assert math.isclose(cam.ortho_scale, 10 * S ** (f / LOOP), rel_tol=1e-4), "ドライバーが動いていない"
    r.filepath = os.path.abspath(os.path.join(out, f"{f:04d}.png"))
    bpy.ops.render.render(write_still=True)
