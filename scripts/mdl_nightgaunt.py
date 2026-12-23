"""
ナイトゴーント(夜鬼、ラヴクラフト「未知なるカダスを夢に求めて」)。元絵・Meshyなしで手で組む。
要点(原文): なめらかで油っぽい、クジラのような黒い肌 / 内側へ曲がり向かい合う角 / コウモリの翼、とげのある尾、つかむ手 / 顔がない。
座標: 足元が z=0、+Z=上、正面は-Y。頭の高さ約1.0。管・玉・色塗りは mdl_great_race.py の部品を使う。
実行: gh workflow run model.yml -f script=mdl_nightgaunt -f tag=nightgaunt-v1
"""
import bpy, bmesh, sys, os, math
import numpy as np
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
import mdl_great_race as G
from mathutils import Vector as V, noise, kdtree
tube, ball, part, paint_obj, mix = G.tube, G.ball, G.part, G.paint_obj, G.mix
SX, SY, SZ = (1, 0, 0), (0, 1, 0), (0, 0, 1)
TEX = 2048
prof = lambda *r: (lambda t: float(np.interp(t, np.linspace(0, 1, len(r)), r)))


def tb(bm, pts, rad, **kw):
    tube(bm, pts, rad, **kw)
    for i, t in ((0, 0), (-1, 1)): ball(bm, pts[i], rad(t))


def torso(bm):
    tb(bm, [(0, .03, .50), (0, .03, .59), (0, .0, .69), (0, -.03, .77), (0, -.05, .82)], prof(.062, .044, .070, .082, .045), n=80, segs=28, flat=.8, side=SX)
    ball(bm, (0, .035, .49), .064, (1.2, .9, .85))
    tb(bm, [(-.120, -.025, .785), (0, -.03, .805), (.120, -.025, .785)], prof(.040, .056, .040), n=40, segs=20, side=SZ)
    for s in (-1, 1): ball(bm, (s * .042, -.075, .755), .046, (1.15, .7, .95)); ball(bm, (s * .050, .035, .74), .045, (1, .7, 1.4))   # 胸と肩甲骨
    tb(bm, [(0, -.04, .81), (0, -.085, .875), (0, -.11, .92)], prof(.040, .030, .032), n=30, segs=20, side=SX)


def head(bm):   # 目も鼻も口もない、つるりとした卵形
    ball(bm, (0, -.125, .955), .068, (.88, 1.0, 1.22)); ball(bm, (0, -.145, .915), .045, (.85, .9, 1.1))


def horns(bm):   # 外へ出てから内へ曲がり、先が向かい合う
    for s in (-1, 1): tube(bm, [(s * .035, -.11, 1.00), (s * .085, -.105, 1.05), (s * .105, -.11, 1.115), (s * .075, -.12, 1.17), (s * .022, -.13, 1.185)], lambda t: .019 * (1 - t) ** .8 + .002, n=60, segs=16, side=SY)


ARM = {1: [(.125, -.03, .79), (.225, .02, .64), (.235, -.12, .50)], -1: [(-.125, -.03, .79), (-.245, -.03, .67), (-.235, -.215, .735)]}   # 左は下げ、右は前へ伸ばしてつかみかかる


def arms(bm):
    for P in ARM.values(): tb(bm, P, prof(.036, .022, .017), n=70, segs=20, side=SX)


def hands(bm, claw):
    for s, P in ARM.items():
        w = V(P[2]); d = (w - V(P[1])).normalized(); a = (V(SX) - d * d.x).normalized(); c = d.cross(a) * (1 if d.cross(a).z < 0 else -1)   # a=指の並び、c=曲げる向き(下)
        if not claw: ball(bm, w + d * .022, .025, (1.05, 1, .9))
        for dx in (-.027, -.009, .009, .027, None):
            if dx is None: p, q, r = w + d * .015 - a * s * .02, w + d * .05 - a * s * .048 + c * .018, w + d * .085 - a * s * .042 + c * .055
            else: p, q, r = w + d * .03 + a * dx, w + d * .105 + a * dx * 1.7 - c * .008, w + d * .150 + a * dx * 1.9 + c * .045
            e = r + (r - q).normalized() * .038 + c * .012
            if not claw: tube(bm, [p, q, r], prof(.0105, .0085, .0075), n=24, segs=12, side=tuple(a))
            else: tube(bm, [r - (r - q) * .1, r.lerp(e, .5), e], prof(.0078, .005, .001), n=16, segs=12, side=tuple(a))


FOOT = lambda s: V((s * .115, .035, .055))


def legs(bm):
    for s in (-1, 1): tb(bm, [(s * .055, .03, .49), (s * .115, -.085, .31), (s * .115, .07, .14), FOOT(s)], prof(.050, .033, .021, .020), n=80, segs=20, side=SX)


def feet(bm, claw):
    for s in (-1, 1):
        if not claw: ball(bm, FOOT(s) + V((0, -.015, -.025)), .028, (1, 1.2, .85))
        for dx, ly in ((-.034, -.085), (0, -.105), (.034, -.085), (0, .055)):
            p, q = FOOT(s) + V((dx * .4, -.02 if ly < 0 else 0, -.032)), FOOT(s) + V((dx * 1.3, ly, -.040))
            if not claw: tube(bm, [p, p.lerp(q, .5) + V((0, 0, .012)), q], prof(.016, .012, .010), n=20, segs=12, side=SX)
            else: tube(bm, [q, q + V((dx * .2, math.copysign(.022, ly), .002)), q + V((dx * .3, math.copysign(.042, ly), -.012))], prof(.010, .006, .001), n=16, segs=12, side=SX)


def tail(bm):
    P = [(0, .07, .49), (.03, .20, .36), (.16, .27, .20), (.33, .16, .10), (.47, -.02, .11), (.53, -.10, .22), (.50, -.13, .36)]
    tube(bm, P, prof(.030, .021, .017, .014, .012, .010, .009), n=160, segs=18, side=SZ)
    a, d = V(P[-1]), (V(P[-1]) - V(P[-2])).normalized()
    tube(bm, [a - d * .012, a + d * .02, a + d * .05, a + d * .10], prof(.008, .034, .020, .001), n=36, segs=20, flat=.38, side=SX)   # とげ(やじり形)
    for q in (-1, 1): tube(bm, [a + d * .018 + V((q * .018, 0, 0)), a - d * .004 + V((q * .040, 0, 0)), a - d * .030 + V((q * .050, 0, 0))], prof(.012, .008, .001), n=16, segs=12, side=SY)


# —— 翼: 骨(管)と、骨のあいだの一枚の膜 ——
def wing_curves(s):
    W = V((s * .335, .13, 1.16)); c = lambda *p: L.catmull([V((s * x, y, z)) for x, y, z in p], 24); w = tuple((s * W.x, W.y, W.z))
    return [c(w, (.50, .10, 1.12), (.62, .07, .93)), c(w, (.50, .14, .97), (.585, .12, .68)), c(w, (.41, .17, .86), (.44, .15, .50)), c(w, (.20, .15, 1.00), (.055, .055, .78), (.045, .075, .56))]


def bones(bm):
    for s in (-1, 1):
        C = wing_curves(s)
        for k, c in enumerate(C): tube(bm, [c[i] for i in (0, 6, 12, 18, 23)][:5 if k < 3 else 4], prof(.0125, .009, .006, .003) if k < 3 else prof(.0125, .017, .021), n=50, segs=12, side=SY)
        ball(bm, C[0][0], .016); tube(bm, [C[0][0], C[0][0] + V((s * .006, -.012, .035)), C[0][0] + V((-s * .012, -.03, .06))], prof(.011, .006, .001), n=14, segs=12, side=SX)   # 親指の爪


def membrane(bm):
    nu, nv = 24, 16
    for s in (-1, 1):
        C = wing_curves(s)
        for a, b in zip(C, C[1:]):
            R = []
            for j in range(nv + 1):
                v = j / nv; sc = 1 - .17 * math.sin(math.pi * v)   # ふちは骨のあいだで内へえぐれる
                row = []
                for i in range(nu):
                    f = i * sc; i0 = min(int(f), nu - 2); t = f - i0; p = a[i0].lerp(a[i0 + 1], t).lerp(b[i0].lerp(b[i0 + 1], t), v)
                    row.append(bm.verts.new(p + V((0, .055 * math.sin(math.pi * v) * (i / nu), 0))))
                R.append(row)
            for p, q in zip(R, R[1:]):
                for i in range(nu - 1): bm.faces.new((p[i], p[i + 1], q[i + 1], q[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0004)


def body():
    src = [part(n, f) for n, f in (("torso", torso), ("head", head), ("horn", horns), ("arm", arms), ("hand", lambda b: hands(b, 0)), ("claw", lambda b: hands(b, 1)), ("leg", legs), ("foot", lambda b: feet(b, 0)), ("claw", lambda b: feet(b, 1)), ("tail", tail), ("bone", bones))]
    P = [(o.name, o.matrix_world @ v.co) for o in src for v in o.data.vertices]; kd = kdtree.KDTree(len(P))
    for i, (_, p) in enumerate(P): kd.insert(p, i)
    kd.balance()
    for x in L.sc().objects: x.select_set(x in src)
    bpy.context.view_layer.objects.active = src[0]; bpy.ops.object.join(); o = src[0]; o.name = "nightgaunt"
    o.data.remesh_voxel_size = .0038; bpy.ops.object.voxel_remesh()
    m = o.modifiers.new("s", "SMOOTH"); m.factor = .5; m.iterations = 9; bpy.ops.object.modifier_apply(modifier="s")
    names = [P[kd.find(v.co)[1]][0].split(".")[0] for v in o.data.vertices]; N = [v.normal.copy() for v in o.data.vertices]
    for v, n, nm in zip(o.data.vertices, N, names):   # なめらかな肌。胸にだけ、うすく肋骨
        p = v.co; rib = .0022 * max(0, math.sin((p.z + abs(p.x) * .7) * 150)) * min(1, abs(p.x) / .03) if nm == "torso" and .63 < p.z < .73 and p.y < 0 else 0
        v.co = p + n * (.0012 * noise.noise(p * 24) + rib)

    def col(p, i):
        n = names[i]; k = noise.noise(p * 5 + V((3, 1, 7))) * .8 + .5
        c = mix((44, 48, 66), (24, 26, 40), k)
        if n in ("claw", "horn"): c = mix((96, 90, 88), (40, 36, 42), .5 + .5 * noise.noise(p * 30))
        if n == "torso": c = mix(c, (62, 66, 84), max(0, -p.y - .02) * 4)
        return c
    paint_obj(o, col)
    w = part("wing", membrane); bone = [q for s in (-1, 1) for c in wing_curves(s) for q in c]
    paint_obj(w, lambda p, i: mix((34, 28, 50), (62, 42, 74), min((p - q).length for q in bone) * 9 + .5 * noise.noise(p * 16) + (.35 if abs(noise.noise(p * 9)) < .035 else 0)))   # 膜は少し明るい紫、うすい血管
    for x in L.sc().objects: x.select_set(x in (o, w))
    bpy.context.view_layer.objects.active = o; bpy.ops.object.join(); print("BODY", len(o.data.polygons)); return o


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True)
    o = body(); o.data.materials.clear()
    for p in o.data.polygons: p.use_smooth = True
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002); bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("nightgaunt_col", TEX, TEX); m, b = L.principled("nightgaunt_skin", (1, 1, 1), rough=.42, coat=.3, coat_rough=.3); nt = m.node_tree; o.data.materials.append(m)
    a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "col"; tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.links.new(a.outputs["Color"], b.inputs["Base Color"]); nt.nodes.active = tn
    s = L.sc(); s.render.engine = "CYCLES"; s.cycles.samples = 1; s.cycles.device = "CPU"; s.render.bake.margin = 6
    for x in s.objects: x.select_set(x is o)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}); nt.links.new(tn.outputs["Color"], b.inputs["Base Color"]); img.pack()
    while o.data.color_attributes: o.data.color_attributes.remove(o.data.color_attributes[0])
    px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]; assert px.max() > .15, "色の焼き付けに失敗"
    lo, hi = L.bounds([o]); print("DIMS", [round(x, 3) for x in hi - lo], "low", round(lo.z, 3), "faces", len(o.data.polygons))
    assert abs(lo.z) < .03, "足元が z=0 にない"
    s.view_settings.exposure = -.3
    L.render_six([o], outdir, samples, width, flip=True, aspect=1, dist=3.2)
    for x in s.objects: x.select_set(x is o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=f"{outdir}/model.glb", use_selection=True, export_animations=False); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend")); print("DONE")
