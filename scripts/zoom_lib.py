"""無限ズームの共通部品。zoom_<題材>.py から読む。

1組の景色(UNIT)を、原点を中心に S 倍ずつ縮めて入れ子に並べる。原点を見る平行投影カメラの表示範囲を
loop コマで S 倍にすると、loop コマ目が 0 コマ目と同じ絵になる。
ループを壊さない決まり: 光は太陽と発光面だけ、凹凸の深さは縮尺 scl を掛ける、模様は部品の座標で決める
(Object Info の乱数は段ごとに変わるので使わない)。

題材のスクリプトは C を書き換えてから material() を呼び、最後に finish() を呼ぶ。
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector, noise

out, frames, samples, pct, LOOP, ASPECT = sys.argv[sys.argv.index("--") + 1:][:6]
WIDE = ASPECT == "16:9"
VIEW = 12.8 if WIDE else 10  # 画面の長辺に入る範囲
C = dict(loop=int(LOOP), s=0.25, haze=(1, 1, 1), haze_depth=4.6, haze_along=False, haze_pow=1.0)  # haze_pow > 1: 手前は澄んだまま、奥で急に溶ける
M = {}
rnd = random.Random(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
UNIT = bpy.data.collections.new("1組")  # シーンには直接置かず、インスタンスだけ映す


# ---------- 材質 ----------
def material(name, col, rough=0.6, var=0.25, scale=3.0, bump=0.0, top=None, glow=0.0, translucent=0.0, metal=0.0, stretch=None, lamp=((.95, .27, .04), (1.0, .78, .40)), pulse=False):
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
    if stretch:
        vm = N("ShaderNodeVectorMath")
        vm.operation, vm.inputs[1].default_value = "MULTIPLY", stretch
        L(tc, vm.inputs[0])
        tc = vm.outputs[0]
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
        # 見た目は中心が明るく縁が橙。周りを照らす強さは別に決める
        g = N("ShaderNodeAttribute")
        g.attribute_name = "g"
        L(mix(g.outputs["Fac"], *lamp), bsdf.inputs["Emission Color"])
        seen = math_("ADD", math_("MULTIPLY", g.outputs["Fac"], .55), .75)
        cam_ray = N("ShaderNodeLightPath").outputs["Is Camera Ray"]
        power = math_("ADD", math_("MULTIPLY", cam_ray, seen), math_("MULTIPLY", math_("SUBTRACT", 1.0, cam_ray), glow))
        if pulse:  # 明るい所が軸のまわりを流れる(2か所、1ループで半周=同じ絵に戻る)
            xyz = N("ShaderNodeSeparateXYZ")
            L(N("ShaderNodeNewGeometry").outputs["Position"], xyz.inputs[0])
            turn = math_("MULTIPLY", math_("ARCTAN2", xyz.outputs[2], xyz.outputs[0]), 2.0)
            swing = math_("SINE", math_("ADD", turn, math_("MULTIPLY", attr("dep"), math.tau)), 0.0)
            power = math_("MULTIPLY", power, math_("ADD", math_("MULTIPLY", math_("POWER", math_("MAXIMUM", swing, 0.0), 2.0), 1.2), .22))
            far = N("ShaderNodeMapRange")  # 奥の線は1画素より細く、コマごとに明滅するので、段 1→3 で消す
            far.inputs[1].default_value, far.inputs[2].default_value, far.inputs[3].default_value, far.inputs[4].default_value = 1.0, 3.0, 1.0, 0.0
            L(attr("dep"), far.inputs[0])
            power = math_("MULTIPLY", power, far.outputs[0])
        L(power, bsdf.inputs["Emission Strength"])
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
    fac.inputs[1].default_value, fac.inputs[2].default_value, fac.inputs[4].default_value = 0.0, C["haze_depth"], 1.0
    dep = attr("dep")
    if C["haze_along"]:  # 奥行きに沿って連続に溶かす(組の境目で段にしない)。y=-12 が組の手前の端
        xyz = N("ShaderNodeSeparateXYZ")
        L(N("ShaderNodeNewGeometry").outputs["Position"], xyz.inputs[0])
        dep = math_("ADD", dep, math_("LOGARITHM", math_("DIVIDE", math_("MULTIPLY", attr("scl"), -12.0), xyz.outputs[1]), 1 / C["s"]))
    L(dep, fac.inputs[0])
    em, mx = N("ShaderNodeEmission"), N("ShaderNodeMixShader")
    em.inputs[0].default_value = (*C["haze"], 1)
    L(math_("MULTIPLY", math_("POWER", fac.outputs[0], C["haze_pow"]), N("ShaderNodeLightPath").outputs["Is Camera Ray"]), mx.inputs[0])
    L(sh, mx.inputs[1]); L(em.outputs[0], mx.inputs[2])
    L(mx.outputs[0], N("ShaderNodeOutputMaterial").inputs[0])
    return m


# ---------- 形 ----------
def link(name, me, mat):
    ob = bpy.data.objects.new(name, me)
    me.materials.append(M[mat])
    UNIT.objects.link(ob)
    return ob


class Part:
    """同じ材質の部品を1メッシュにまとめ、角を全部丸める。頂点はUNITの座標で持つ。"""

    def __init__(self, name, mat, bevel=0.02, seg=4):
        self.name, self.mat, self.bevel, self.seg, self.bm = name, mat, bevel, seg, bmesh.new()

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

    def lantern(self, r, n, h, loc, rot=0.0):
        """縦に割った角柱(明るさの濃淡を付けるため)"""
        x, y, z = loc
        return self.prism([[(x + r * math.cos(rot + k * math.tau / n), y + r * math.sin(rot + k * math.tau / n), z + h * (j / 8 - .5)) for k in range(n)] for j in range(9)])

    def done(self, origin=None, lamps=None):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        if origin:
            bmesh.ops.translate(self.bm, verts=self.bm.verts, vec=-Vector(origin))
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        me.shade_smooth()
        if lamps:  # [(中心, 高さの半分), ...]
            at = me.attributes.new("g", "FLOAT", "POINT")
            for v in me.vertices:
                c, h = min(lamps, key=lambda q: (Vector(q[0]) - v.co).length)
                at.data[v.index].value = max(0, 1 - ((v.co.z - c[2]) / h) ** 2)
        ob = link(self.name, me, self.mat)
        ob.location = origin or (0, 0, 0)
        b = ob.modifiers.new("R", "BEVEL")
        b.width, b.segments, b.limit_method, b.angle_limit, b.harden_normals = self.bevel, self.seg, "ANGLE", 0.6, True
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


def foliage(name, mat, balls, density, size, petals, skip=None):
    """球のまわりに花(花びら5枚)か葉(1枚)をまく。skip(点) が真の所には置かない"""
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
            if skip and skip(p):
                continue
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


def drive(ob, path, idx, expr):
    d = ob.driver_add(path, idx) if idx is not None else ob.driver_add(path)
    d.driver.type, d.driver.expression = "SCRIPTED", expr


def wave():
    """1ループで1周する位相"""
    return f"frame*{math.tau / C['loop']:.9f}"


def sun(name, direction, col, power, angle, shadow=True):
    li = bpy.data.lights.new(name, "SUN")
    li.color, li.energy, li.angle, li.use_shadow = col, power, angle, shadow
    ob = bpy.data.objects.new(name, li)
    ob.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(ob)


# ---------- 仕上げ ----------
def finish(name, suns, world, power, sky, levels=range(-5, 6), pitch=0.0):
    """入れ子・光・カメラ・空を組み、.blend を保存して指定コマを描く。sky = [(中心からの距離, 色), ...]"""
    loop, S, stops = C["loop"], C["s"], sky
    for n in levels:
        e = bpy.data.objects.new(f"段{n:+d}", None)
        e.instance_type, e.instance_collection = "COLLECTION", UNIT
        e.scale = (S ** n,) * 3
        e["scl"], e["dep"] = float(S ** n), float(n)
        sc.collection.objects.link(e)
        drive(e, '["dep"]', None, f"{n}-frame/{loop}")


    for a in suns:
        sun(*a)
    sc.world = bpy.data.worlds.new("空の光")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (*world, 1), power

    cam = bpy.data.cameras.new("カメラ")
    cam.type, cam.clip_end = "ORTHO", 1000
    co = bpy.data.objects.new("カメラ", cam)
    co.location = Vector((0, -math.cos(pitch), math.sin(pitch))) * 70
    co.rotation_euler = (math.pi / 2 - pitch, 0, 0)
    sc.collection.objects.link(co)
    sc.camera = co
    drive(cam, "ortho_scale", None, f"{VIEW}*pow({S},frame/{loop})")

    me = bpy.data.meshes.new("空")
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    sky = bpy.data.objects.new("空", me)
    sky.parent, sky.location = co, (0, 0, -300)
    for a in ("diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
        setattr(sky, f"visible_{a}", False)
    for ax in (0, 1):
        drive(sky, "scale", ax, f"10*pow({S},frame/{loop})")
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
    for i, (pos, c) in enumerate(stops):
        el = cr.color_ramp.elements[i] if i < 2 else cr.color_ramp.elements.new(pos)
        el.position, el.color = pos, (*c, 1)
    me.materials.append(m)

    # ---------- 描画 ----------
    r = sc.render
    r.engine = C.get("engine", "CYCLES")
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", int(samples), True
    sc.cycles.seed = 3  # 全コマ同じ種。ループの継ぎ目でノイズの出方もそろう
    sc.cycles.max_bounces = 4
    r.resolution_x, r.resolution_y = (1920, C.get("height", 1080)) if WIDE else (1080, 1920)
    r.resolution_percentage, r.fps = int(pct), 30
    r.image_settings.file_format, r.dither_intensity = "PNG", 1.0
    sc.view_settings.view_transform = "Standard"
    sc.frame_start, sc.frame_end = 0, loop - 1

    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(out, "..", f"{name}.blend")), compress=True)
    for f in map(int, frames.split(",")):
        sc.frame_set(f)
        assert math.isclose(cam.ortho_scale, VIEW * S ** (f / loop), rel_tol=1e-4), "ドライバーが動いていない"
        r.filepath = os.path.abspath(os.path.join(out, f"{f:04d}.png"))
        bpy.ops.render.render(write_still=True)
