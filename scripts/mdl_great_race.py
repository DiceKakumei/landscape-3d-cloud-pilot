"""
イスの大いなる種族(ラヴクラフト「超時間の影」1936年)。原文の寸法から手で組む(元絵・Meshyなし)。
高さ・底の直径とも約3mのしわのある円錐、頂から4本の肢(はさみ2、赤いラッパ4つ、黄色い球の頭=目3つ・灰色の茎4本・緑の触手)。
座標: 底の中心が原点、+Z=上、正面は-Y。1.0 = 円錐の高さ。
実行: gh workflow run model.yml -f script=mdl_great_race -f tag=great-race-v1
"""
import bpy, bmesh, sys, os, math
import numpy as np
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector as V, noise, kdtree
PI = math.pi
TEX = 2048
lin = lambda c: tuple((x / 255 / 12.92) if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c)
mix = lambda a, b, k: tuple(x + (y - x) * max(0, min(1, k)) for x, y in zip(a, b))


def tube(bm, pts, rad, n=40, segs=20, flat=1.0, side=None):
    """道に沿う管。rad(t)=半径、flat=断面の厚みの比。両端は扇で閉じる"""
    P = L.catmull(pts, n); up = V(side) if side else V((0, 1, .01)); rings = []
    for i, p in enumerate(P):
        T = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized(); X = (up - T * up.dot(T)).normalized(); Y = T.cross(X); up = X; r = rad(i / (n - 1))
        rings.append([bm.verts.new(p + X * (r * math.cos(2 * PI * k / segs)) + Y * (r * flat * math.sin(2 * PI * k / segs))) for k in range(segs)])
    for a, b in zip(rings, rings[1:]):
        for k in range(segs): bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    for r, p, s in ((rings[0], P[0], 1), (rings[-1], P[-1], -1)):
        c = bm.verts.new(p)
        for k in range(segs): bm.faces.new((r[(k + 1) % segs], r[k], c) if s > 0 else (r[k], r[(k + 1) % segs], c))


def ball(bm, c, r, sc=(1, 1, 1)):
    q = bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=r)["verts"]
    for v in q: v.co = V((v.co.x * sc[0], v.co.y * sc[1], v.co.z * sc[2])) + V(c)


def part(name, f):
    bm = bmesh.new(); f(bm); return L.obj_from_bm(name, bm, subsurf=0)


ring = lambda r, n, a=.17: (lambda t: r * (1 + a * abs(math.sin(PI * n * t)) - a / 2))   # 環状のしわ
HEAD = V((0, -.10, 1.50))


def cone(bm):
    prof = [(.50, .0), (.545, .025), (.55, .06), (.515, .10), (.475, .15), (.42, .25), (.36, .37), (.30, .50), (.245, .63), (.20, .75), (.165, .86), (.14, .95), (.11, 1.0), (.05, 1.02)]
    segs = 96; P = L.catmull([(r, 0, z) for r, z in prof], 90); R = []
    for p in P:
        k = max(0, 1 - p.z / .16)
        R.append([bm.verts.new((p.x * (1 + .045 * k * math.sin(11 * a + 1.3 * math.sin(3 * a))) * math.cos(a), p.x * (1 + .045 * k * math.sin(11 * a + 1.3 * math.sin(3 * a))) * math.sin(a), p.z)) for a in (2 * PI * i / segs for i in range(segs))])
    for a, b in zip(R, R[1:]):
        for k in range(segs): bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    bm.faces.new(R[0][::-1]); bm.faces.new(R[-1])


def limbs(bm):
    tube(bm, [(0, .02, .92), (0, .10, 1.10), (0, .09, 1.28), (0, -.02, 1.42), HEAD], ring(.060, 15), n=140)          # 首
    for s in (-1, 1): tube(bm, [(s * .04, 0, .92), (s * .17, -.02, 1.10), (s * .36, -.07, 1.16), (s * .50, -.15, 1.04), (s * .53, -.23, .90)], ring(.056, 18), n=160)   # はさみの肢
    tube(bm, [(.0, -.03, .90), (.05, -.16, 1.04), (.09, -.30, 1.02), (.10, -.40, .90)], ring(.053, 12), n=120)       # ラッパの肢


def claws(bm):
    for s in (-1, 1):
        p = V((s * .53, -.24, .88)); d = V((s * .10, -.42, -.90)).normalized(); w = V((s, 0, 0)); w = (w - d * w.dot(d)).normalized(); n = d.cross(w)
        ball(bm, p + d * .02, .068, (1, .85, 1))
        for q, g, l in ((1, 1.0, 1.0), (-1, .8, .9)):
            tube(bm, [p, p + d * .07 * l + w * q * .085, p + d * .19 * l + w * q * .105, p + d * .29 * l + w * q * .05, p + d * .335 * l + w * q * .004],
                 lambda t, g=g: g * (.048 * (1 - t) ** .75 + .004) * (1 + .5 * math.exp(-((t - .35) / .2) ** 2)), n=60, flat=.72, side=tuple(w))


def globe(bm):
    ball(bm, HEAD, .118, (1.05, 1, .95))
    for a in (-52, 0, 52):   # まぶたの輪
        c = HEAD + V((math.sin(math.radians(a)) * 1.05, -math.cos(math.radians(a)), .05)) * .108; d = (c - HEAD).normalized(); u = V((0, 0, 1)); x = d.cross(u).normalized(); y = x.cross(d)
        ys = 1 if y.z > 0 else -1
        pts = [c + (x * math.cos(t) + y * ys * math.sin(t) * (.62 if math.sin(t) > 0 else .9)) * .040 + d * (.012 if math.sin(t) > 0 else 0) for t in (2 * PI * i / 12 for i in range(13))]
        tube(bm, pts, lambda t: .013 + .010 * max(0, math.sin(2 * PI * t)), n=48, segs=10, side=tuple(d))


def trumpets(bm):   # 薄いので、ボクセルに通さない
    o = V((.10, -.41, .885)); d0 = V((.05, -.80, -.45)).normalized(); x = d0.cross(V((0, 0, 1))).normalized(); y = x.cross(d0)
    for k in range(4):
        a = PI / 4 + k * PI / 2; d = (d0 + (x * math.cos(a) + y * math.sin(a)) * .52).normalized(); X = d.cross(V((0, 0, 1))).normalized(); Y = X.cross(d); R = []
        for l, r in ((-.02, .020), (.03, .020), (.07, .023), (.105, .031), (.13, .045), (.145, .062), (.146, .064), (.142, .060), (.125, .040), (.10, .026), (.06, .016), (.02, .006)):
            R.append([bm.verts.new(o + d * l + (X * math.cos(t) + Y * math.sin(t)) * r) for t in (2 * PI * i / 24 for i in range(24))])
        for p, q in zip(R, R[1:]):
            for i in range(24): bm.faces.new((p[i], p[(i + 1) % 24], q[(i + 1) % 24], q[i]))


def stalks(bm, tip):
    for i, (x, y, h) in enumerate(((-.075, .01, .17), (-.028, -.03, .21), (.028, .0, .20), (.075, -.02, .16))):
        b = HEAD + V((x * .8, y, .09)); e = HEAD + V((x * 1.9, y * 2 - .02, .09 + h))
        if not tip: tube(bm, [b, b.lerp(e, .5) + V((x * .25, 0, .02)), e], lambda t: .010 - .004 * t, n=24, segs=10)
        else:   # 花のような先: 花びら6枚の杯
            R = []
            for l, r in ((-.01, .006), (.008, .016), (.022, .030), (.026, .038), (.022, .028), (.010, .010)):
                R.append([bm.verts.new(e + V((r * (1 + .22 * math.cos(6 * t)) * math.cos(t), r * (1 + .22 * math.cos(6 * t)) * math.sin(t), l + .3 * r * math.cos(6 * t) * (r > .02)))) for t in (2 * PI * j / 24 for j in range(24))])
            for p, q in zip(R, R[1:]):
                for j in range(24): bm.faces.new((p[j], p[(j + 1) % 24], q[(j + 1) % 24], q[j]))


def feelers(bm):   # 球の下から垂れる緑の触手8本
    for i in range(8):
        a = 2 * PI * (i + .5) / 8; c, s = math.cos(a), math.sin(a); b = HEAD + V((c * .075, s * .075, -.075)); j = .02 * math.sin(i * 2.3)
        tube(bm, [b, b + V((c * .05, s * .05, -.05)), b + V((c * .055 + j, s * .055, -.13)), b + V((c * .085 + j, s * .085, -.19 - j))], lambda t: .011 * (1 - t) + .003, n=30, segs=10)


def eyes(bm):
    for a in (-52, 0, 52): ball(bm, HEAD + V((math.sin(math.radians(a)) * 1.05, -math.cos(math.radians(a)), .05)) * .098, .038)


def paint_obj(o, f):
    at = o.data.color_attributes.new("col", "FLOAT_COLOR", "POINT")
    for i, v in enumerate(o.data.vertices): at.data[i].color = (*lin(f(v.co, i)), 1)


def body():
    src = [part(n, f) for n, f in (("cone", cone), ("limb", limbs), ("claw", claws), ("globe", globe))]
    P = [(o.name, o.matrix_world @ v.co) for o in src for v in o.data.vertices]; kd = kdtree.KDTree(len(P))
    for i, (_, p) in enumerate(P): kd.insert(p, i)
    kd.balance()
    for x in L.sc().objects: x.select_set(x in src)
    bpy.context.view_layer.objects.active = src[0]; bpy.ops.object.join(); o = src[0]; o.name = "great_race"
    o.data.remesh_voxel_size = .0065; bpy.ops.object.voxel_remesh()
    m = o.modifiers.new("s", "SMOOTH"); m.factor = .5; m.iterations = 4; bpy.ops.object.modifier_apply(modifier="s")
    names = [P[kd.find(v.co)[1]][0] for v in o.data.vertices]; N = [v.normal.copy() for v in o.data.vertices]; G = []
    for v, n, nm in zip(o.data.vertices, N, names):   # しわ: 円錐は横に走る不規則なひだ、ほかは細かいうろこ
        p = v.co; f = noise.noise(p * 26) ; s = noise.noise(p * 60)
        if nm == "cone":
            w = 1 - abs(math.sin(PI * (p.z * 21 + 2.0 * noise.noise(p * 3.2) + .9 * noise.noise(p * 8)))) ** .6
            cr = max(0, 1 - abs(noise.noise(V((p.x * 9, p.y * 9, p.z * 2.2)))) * 7); g = -max(w, cr * .8); d = (-.015 * w * (.5 + noise.noise(p * 5) + .5) - .010 * cr) * min(1, p.z / .10 + .3) + .008 * f + .003 * s
        elif nm == "globe": cr = max(0, 1 - abs(noise.noise(p * 13)) * 6); g = -cr; d = .022 * noise.noise(p * 7) + .006 * f - .006 * cr
        else: g = f * .6; d = .0025 * f + .0014 * s if nm != "claw" else .0012 * f
        G.append(g); v.co = p + n * d

    def col(p, i):
        n, g = names[i], G[i]; k = noise.noise(p * 4.5 + V((3, 1, 7))) * .9 + .5; q = noise.noise(p * 11) * .5 + .5; sp = noise.noise(p * 48)
        c = mix(mix((66, 78, 62), (74, 54, 82), k), (44, 80, 84), q * q * .7)
        if n == "cone": c = mix(c, (14, 13, 20), max(0, -g) ** 1.2 * .9); c = mix(c, (96, 78, 66), max(0, .14 - p.z) * 4)
        if n == "limb": c = mix(c, (98, 86, 84), .25); c = mix(c, (18, 16, 24), max(0, -g) * .7)
        if n == "claw": c = mix((96, 66, 44), (30, 18, 20), max(0, min(1, (.82 - p.z) / .22)) + g * .3)
        if n == "globe": c = mix((158, 128, 58), (58, 34, 22), .15 - g * .8 + .9 * (q - .5))
        return mix(c, (170, 170, 150) if sp > 0 else (8, 8, 12), abs(sp) * .28)
    paint_obj(o, col); print("BODY", len(o.data.polygons)); return o


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True)
    o = body(); thin = []
    for n, f, c in (("trumpet", trumpets, (130, 18, 20)), ("stalk", lambda b: stalks(b, 0), (92, 92, 98)), ("flower", lambda b: stalks(b, 1), (120, 98, 112)), ("feeler", feelers, (52, 82, 46))):
        x = part(n, f); paint_obj(x, lambda p, i, c=c: mix(c, (30, 14, 20), .25 + .6 * noise.noise(p * 30))); thin.append(x)
    for x in L.sc().objects: x.select_set(x is o or x in thin)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.join(); o.data.materials.clear()
    for p in o.data.polygons: p.use_smooth = True; p.material_index = 0
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002); bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("yith_col", TEX, TEX); m, b = L.principled("yith_skin", (1, 1, 1), rough=.42, coat=.3, coat_rough=.3); nt = m.node_tree; o.data.materials.append(m)
    a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "col"; tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.links.new(a.outputs["Color"], b.inputs["Base Color"]); nt.nodes.active = tn
    s = L.sc(); s.render.engine = "CYCLES"; s.cycles.samples = 1; s.cycles.device = "CPU"; s.render.bake.margin = 6
    for x in s.objects: x.select_set(x is o)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}); nt.links.new(tn.outputs["Color"], b.inputs["Base Color"]); img.pack()
    while o.data.color_attributes: o.data.color_attributes.remove(o.data.color_attributes[0])
    px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]; assert px.max() > .2, "色の焼き付けに失敗"
    e = part("eyes", eyes); e.data.materials.append(L.principled("eye", lin((14, 10, 16)), rough=.08, coat=1)[0])
    lo, hi = L.bounds([o, e]); print("DIMS", [round(x, 3) for x in hi - lo], "low", round(lo.z, 3), "faces", len(o.data.polygons))
    s.view_settings.exposure = -1.3
    L.render_six([o, e], outdir, samples, width, flip=True, aspect=4 / 3, dist=3.2)
    for x in s.objects: x.select_set(x in (o, e))
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=f"{outdir}/model.glb", use_selection=True, export_animations=False); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend")); print("DONE")
