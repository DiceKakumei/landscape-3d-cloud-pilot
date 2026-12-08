"""戦闘の小道具と効果: 脊椎の鞭剣(節ごとのオブジェクト)、相手の大剣、剣や蹴りの軌跡、当たりの火花"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
import anim_abys as A
import fight_swords as S

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def link(name, me):
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def mesh_obj(name, bm, *mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    return link(name, me)


def tube(bm, pts, radii, sides=7, mat=0):
    """折れ線に沿った先細りの管"""
    rings = []
    for i, (p, r) in enumerate(zip(pts, radii)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = t.orthogonal().normalized()
        if rings:   # 前の輪の向きを引き継いでねじれを防ぐ
            u = (prev - t * prev.dot(t)).normalized()
        prev, v = u, t.cross(u)
        rings.append([bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * r) for a in (k * math.tau / sides for k in range(sides))])
    faces = [bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k])) for a, b in zip(rings, rings[1:]) for k in range(sides)]
    faces += [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])]
    for f in faces: f.material_index = mat


def spine_sword():
    """節ごとの椎骨。局所Z=切っ先側、+X=肋骨の側"""
    bone = A.mat("spine_bone", (0.42, 0.27, 0.14), rough=0.5, glow=0.12)
    dark = A.mat("spine_disc", (0.12, 0.06, 0.04), rough=0.7)
    seg = S.LEN / (S.NODES - 1)
    nodes = []
    for i in range(S.NODES):
        k = 1 - 0.5 * i / S.NODES
        V = lambda x, y, z: Vector((x, y, z))
        bm = bmesh.new()
        tube(bm, [V(0, 0, z * seg) for z in (-0.40, -0.25, 0.05, 0.35, 0.50)], [r * k for r in (0.026, 0.040, 0.027, 0.040, 0.026)], 9)
        tube(bm, [V(0, 0, 0.50 * seg), V(0, 0, 0.66 * seg)], [0.022 * k] * 2, 8, 1)   # 椎間板
        for sy in (-1, 1):   # 横突起
            tube(bm, [V(0, sy * 0.025 * k, 0), V(-0.01, sy * 0.062 * k, 0.015)], [0.011 * k, 0.004 * k], 6)
        if 3 <= i < S.NODES - 1:
            n = 0.55 + 0.45 * math.sin(math.pi * (i - 2) / (S.NODES - 2))
            tube(bm, [V(0.025, 0, 0), V(0.12 * n, 0, 0.000), V(0.22 * n, 0, 0.030), V(0.27 * n, 0, 0.095), V(0.28 * n, 0, 0.160)],
                 [r * k for r in (0.018, 0.015, 0.012, 0.008, 0.001)])   # 切っ先へ反る肋骨
            tube(bm, [V(-0.025, 0, 0), V(-0.065 * n, 0, 0.012), V(-0.085 * n, 0, 0.055)], [r * k for r in (0.013, 0.008, 0.001)])
        if i == 2:   # 根元の長いトゲ
            tube(bm, [V(-0.02, 0, 0), V(-0.11, 0, -0.01), V(-0.20, 0, 0.03)], [0.020, 0.012, 0.001])
        if i == S.NODES - 1:
            tube(bm, [V(0, 0, 0), V(0, 0, 0.07), V(0.01, 0, 0.15)], [0.024, 0.014, 0.001])
        if i == 0:   # 柄尻の輪
            tube(bm, [V(0.055 * math.sin(a), 0, -0.085 + 0.055 * math.cos(a)) for a in (j * math.tau / 20 for j in range(21))], [0.012] * 21, 6)
        o = mesh_obj(f"vert{i:02d}", bm, bone, dark)
        o.rotation_mode = "QUATERNION"
        nodes.append(o)
    return nodes


def great_sword():
    """相手の剣: 硬い幅広の大剣。局所Z=切っ先、X=刃の幅"""
    steel = A.mat("g_steel", (0.09, 0.07, 0.07), rough=0.28)
    next(n for n in steel.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Metallic"].default_value = 0.9
    edge = A.mat("g_edge", (1.0, 0.25, 0.03), rough=0.3, glow=1.6)
    bm = bmesh.new()
    def plate(outline, th, mat):
        a = [bm.verts.new((x, -th / 2, z)) for x, z in outline]
        b = [bm.verts.new((x, th / 2, z)) for x, z in outline]
        fs = [bm.faces.new(a), bm.faces.new(b[::-1])]
        fs += [bm.faces.new((a[i], b[i], b[(i + 1) % len(a)], a[(i + 1) % len(a)])) for i in range(len(a))]
        for f in fs: f.material_index = mat
    blade = [(-0.045, 0.12), (-0.07, 1.12), (0, 1.40), (0.07, 1.12), (0.045, 0.12)]
    plate(blade, 0.010, 1)
    plate([(x * 0.72, 0.12 + (z - 0.12) * 0.95) for x, z in blade], 0.026, 0)
    plate([(-0.17, 0.09), (-0.19, 0.16), (-0.06, 0.13), (0.06, 0.13), (0.19, 0.16), (0.17, 0.09), (0, 0.075)], 0.045, 0)
    tube(bm, [Vector((0, 0, -0.11)), Vector((0, 0, 0.09))], [0.021, 0.021], 8)
    tube(bm, [Vector((0, 0, -0.17)), Vector((0, 0, -0.14)), Vector((0, 0, -0.11))], [0.004, 0.038, 0.02], 8)
    o = mesh_obj("great_sword", bm, steel, edge)
    o.rotation_mode = "QUATERNION"
    return o


def chest_crack():
    """胸の割れ目: 紫に光るぎざぎざの裂け目。局所Y=胸の正面"""
    glow_m = A.mat("crack", (0.55, 0.15, 1.0), glow=4.0)
    dark = A.mat("crack_dark", (0.01, 0.0, 0.02), rough=0.9)
    bm = bmesh.new()
    main = [(0.004, 0.13), (-0.022, 0.09), (0.012, 0.055), (-0.016, 0.015), (0.020, -0.02), (-0.012, -0.06), (0.010, -0.095), (-0.004, -0.14)]
    V = lambda x, z, y=0.012: Vector((x, y, z))
    tube(bm, [V(x, z, 0.004) for x, z in main], [0.002, 0.012, 0.018, 0.022, 0.022, 0.016, 0.010, 0.002], 6, 1)
    tube(bm, [V(x, z, 0.022) for x, z in main], [0.001, 0.004, 0.006, 0.008, 0.008, 0.006, 0.004, 0.001], 6)
    for i, side, dz in ((1, -1, 0.035), (2, 1, 0.025), (3, -1, -0.01), (4, 1, 0.02), (5, -1, -0.04), (6, 1, -0.02)):
        x, z = main[i]
        tube(bm, [V(x, z), V(x + side * 0.04, z + dz * 0.3), V(x + side * 0.075, z + dz)], [0.005, 0.0035, 0.0005], 5)
    o = mesh_obj("chest_crack", bm, glow_m, dark)
    o.rotation_mode = "QUATERNION"
    return o


def aim(z, x):
    """局所Z=z、局所X≒x の回転"""
    z = z.normalized(); x = (x - z * x.dot(z)).normalized()
    return Matrix((x, z.cross(x), z)).transposed().to_quaternion()


# ---- 効果(描くコマごとに作り直す) ----
_mats, _live = {}, []


def glow(color, power):
    """頂点色 a で透け具合を決める光る材質"""
    if (color, power) not in _mats:
        m = bpy.data.materials.new("fx"); m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new
        at = N("ShaderNodeAttribute"); at.attribute_name = "a"
        em = N("ShaderNodeEmission"); em.inputs[0].default_value = (*color, 1); em.inputs[1].default_value = power
        tr = N("ShaderNodeBsdfTransparent"); mx = N("ShaderNodeMixShader"); out = N("ShaderNodeOutputMaterial")
        L = nt.links.new
        L(at.outputs["Fac"], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(em.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
        _mats[(color, power)] = m
    return _mats[(color, power)]


def sheet(quads, color, power):
    """quads = [([4点], [4つの濃さ])]"""
    if not quads: return
    me = bpy.data.meshes.new("fx")
    me.from_pydata([p for q, _ in quads for p in q], [], [[i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 3] for i in range(len(quads))])
    at = me.attributes.new("a", "FLOAT", "POINT")
    at.data.foreach_set("value", [max(0.0, min(1.0, a)) for _, al in quads for a in al])
    me.materials.append(glow(color, power))
    o = link("fx", me); o.visible_shadow = False
    _live.append(o)


def light(at, color, energy):
    l = bpy.data.lights.new("fx", "POINT"); l.color = color; l.energy = energy
    o = bpy.data.objects.new("fx", l); bpy.context.scene.collection.objects.link(o); o.location = at
    _live.append(o)


def clear():
    while _live:
        o = _live.pop(); d = o.data
        bpy.data.objects.remove(o)
        (bpy.data.meshes if isinstance(d, bpy.types.Mesh) else bpy.data.lights).remove(d)


def trail(inner, outer, i, color, power, length=4, thresh=0.11, force=0.0):
    """軌跡の帯。inner/outer = コマごとの点。速く振ったコマだけ出る"""
    if i < 2: return
    speed = max((outer[k] - outer[k - 1]).length for k in range(max(i - 1, 1), i + 1))
    strong = max(force, min(1.0, (speed - thresh) / 0.18))
    if strong <= 0: return
    def at(path, t):   # Catmull-Rom
        k = min(int(t), len(path) - 2); u = t - k
        p0, p1, p2, p3 = path[max(k - 1, 0)], path[k], path[k + 1], path[min(k + 2, len(path) - 1)]
        return 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)
    first = max(i - length, 0)
    ts = [first + (i - first) * k / 24 for k in range(25)]
    quads = []
    for n, (a, b) in enumerate(zip(ts, ts[1:])):
        f0, f1 = (n / 24) ** 2 * strong, ((n + 1) / 24) ** 2 * strong
        quads.append(([at(inner, a), at(outer, a), at(outer, b), at(inner, b)], [0.0, f0 * 0.6, f1 * 0.6, 0.0]))
    sheet(quads, color, power)


def streak(p, q, width, cam, a0, a1):
    side = (q - p).cross(cam - p).normalized() * width
    return ([p - side * 0.2, q - side, q + side, p + side * 0.2], [a0, a1, a1, a0])


def burst(c, age, seed, color, cam, size=1.0, slash=False):
    """当たった所の火花・衝撃の輪・閃光。age=当たってからのコマ数(0〜9)"""
    if not 0 <= age < 10: return
    rnd = random.Random(seed); t = age / 24; fade = 1 - age / 10
    quads = []
    for _ in range(int(34 * size)):
        v = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.5, 1))).normalized() * rnd.uniform(1.8, 5.5) * size
        p = c + v * (t + 0.02) + Vector((0, 0, -4.9 * t * t))
        quads.append(streak(p - v * 0.045 * fade, p, 0.007 * size, cam, 0.0, fade))
    sheet(quads, color, 7.0)
    w = (cam - c).normalized(); u = w.orthogonal().normalized(); v = w.cross(u)
    r0, r1 = (0.05 + 0.075 * age) * size, (0.07 + 0.095 * age) * size
    ring = []
    for k in range(28):
        d0, d1 = (u * math.cos(a) + v * math.sin(a) for a in (k * math.tau / 28, (k + 1) * math.tau / 28))
        ring.append(([c + d0 * r0, c + d0 * r1, c + d1 * r1, c + d1 * r0], [0.0, fade ** 2 * 0.5, fade ** 2 * 0.5, 0.0]))
    sheet(ring, color, 3.0)
    if age < 5:   # 閃光の十字と、斬り跡の一本線
        k = (1 - age / 5) * size
        rays = [streak(c, c + d * 0.55 * k, 0.035 * k, cam, 1.0, 0.0) for d in (u, -u, v, -v)]
        if slash:
            d = (u * 0.8 + v * rnd.choice((-0.6, 0.6))).normalized()
            rays += [streak(c, c + d * s * (0.5 + 0.2 * age) * size, 0.04 * k, cam, 1.0, 0.0) for s in (1, -1)]
        sheet(rays, (1.0, 0.92, 0.85), 9.0)
    light(c + w * 0.25, color, 160 * size * size * fade ** 2)
