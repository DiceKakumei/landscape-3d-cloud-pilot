"""
食屍鬼(グール、ラヴクラフト「ピックマンのモデル」1927年)。元絵・Meshyなしで手で組む(codexの画像生成が使えなかった回)。
要点: 犬のような鼻づらの頭、前かがみでゴム状の灰緑の肌、ひづめのような足先・長い爪の手。目は赤(item.jsで光らせる)。
座標: 足元が z=0、+Z=上、正面は-Y。高さ約1.0。管・玉・色塗り・焼き付けは mdl_great_race.py の部品を使う。
実行: gh workflow run model.yml -f script=mdl_ghoul -f tag=ghoul-v1
"""
import bpy, sys, os, math
import numpy as np
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
import mdl_great_race as G
from mathutils import Vector as V, noise, kdtree
tube, ball, part, paint_obj, lin, mix = G.tube, G.ball, G.part, G.paint_obj, G.lin, G.mix
SX, SZ = (1, 0, 0), (0, 0, 1)
TEX = 2048


def prof(*r):   # 区分線形の半径 rad(t)
    return lambda t: np.interp(t, np.linspace(0, 1, len(r)), r)


def tb(bm, pts, rad, **kw):   # 管の両端を玉で丸める(平らな切り口で筒の寄せ集めに見えた、v1)
    tube(bm, pts, rad, **kw)
    for i, t in ((0, 0), (-1, 1)): ball(bm, pts[i], float(rad(t)))


EYE = [V((s * .030, -.338, .903)) for s in (-1, 1)]


def torso(bm):
    tb(bm, [(0, .02, .50), (0, .0, .60), (0, -.05, .71), (0, -.11, .79), (0, -.15, .83)], prof(.085, .07, .10, .10, .05), n=80, segs=28, flat=.75, side=SX)
    ball(bm, (0, -.06, .78), .085, (1.35, 1, .8)); ball(bm, (0, .02, .49), .09, (1.15, .9, .75))   # 骨盤                                       # 丸まった背中
    tb(bm, [(-.15, -.11, .78), (0, -.09, .80), (.15, -.11, .78)], prof(.045, .055, .045), n=40, segs=20, side=SZ)   # 肩
    tb(bm, [(0, -.12, .80), (0, -.20, .85), (0, -.25, .875)], prof(.05, .045, .042), n=30, segs=20, side=SX)        # 首


def head(bm):
    ball(bm, (0, -.27, .885), .065, (1, 1.15, .95))
    ball(bm, (0, -.312, .922), .028, (2.1, 1, .55))                                    # 眉の張り
    tb(bm, [(0, -.30, .878), (0, -.37, .864), (0, -.43, .852)], prof(.042, .033, .024), n=36, segs=24, flat=.85, side=SX)   # 鼻づら(上あご)
    tb(bm, [(0, -.29, .848), (0, -.35, .836), (0, -.405, .830)], prof(.032, .024, .016), n=30, segs=20, flat=.7, side=SX)   # 下あご
    ball(bm, (0, -.436, .858), .016, (1.2, 1, .8))                                     # 鼻先
    for s in (-1, 1): tube(bm, [(s * .042, -.25, .915), (s * .065, -.235, .955), (s * .085, -.215, .995)], lambda t: .02 * (1 - t) + .002, n=24, segs=14, flat=.35, side=SX)   # とがった耳


def arms(bm):
    for s in (-1, 1): tb(bm, [(s * .15, -.11, .78), (s * .21, -.17, .60), (s * .22, -.25, .42)], prof(.042, .030, .024), n=70, segs=20, side=SX)


def hands(bm, claw):
    for s in (-1, 1):
        if not claw: ball(bm, (s * .222, -.268, .385), .030, (1, .75, 1.25))
        for k, dx in enumerate((-.024, -.008, .008, .024, None)):
            if dx is None: a, b, c = V((s * .198, -.285, .395)), V((s * .186, -.315, .365)), V((s * .182, -.335, .320))   # 親指
            else: x = s * (.222 + dx); a, b, c = V((x, -.28, .36)), V((x + s * dx * .5, -.30, .30)), V((x + s * dx * .8, -.325, .20 - abs(dx) * .6))
            if not claw: tube(bm, [a, b, a.lerp(b, 1.6)], prof(.010, .009, .007), n=20, segs=10, side=SX)
            else: d = b + (b - a) * .6; tube(bm, [d, d.lerp(c, .5) + V((0, -.006, 0)), c], prof(.007, .004, .001), n=20, segs=10, side=SX)


def legs(bm):
    for s in (-1, 1): tb(bm, [(s * .075, .02, .48), (s * .09, -.07, .30), (s * .085, .05, .13), (s * .085, .005, .055)], prof(.065, .042, .030, .024), n=80, segs=20, side=SX)


def hooves(bm):
    for s in (-1, 1): tube(bm, [(s * .085, .005, .065), (s * .085, -.008, .03), (s * .085, -.018, .0)], prof(.024, .032, .037), n=16, segs=20, side=SX)


def eyes(bm):
    for e in EYE: ball(bm, e, .013)


def body():
    src = [part(n, f) for n, f in (("torso", torso), ("head", head), ("arm", arms), ("hand", lambda b: hands(b, 0)), ("claw", lambda b: hands(b, 1)), ("leg", legs), ("hoof", hooves))]
    P = [(o.name, o.matrix_world @ v.co) for o in src for v in o.data.vertices]; kd = kdtree.KDTree(len(P))
    for i, (_, p) in enumerate(P): kd.insert(p, i)
    kd.balance()
    for x in L.sc().objects: x.select_set(x in src)
    bpy.context.view_layer.objects.active = src[0]; bpy.ops.object.join(); o = src[0]; o.name = "ghoul"
    o.data.remesh_voxel_size = .0042; bpy.ops.object.voxel_remesh()
    m = o.modifiers.new("s", "SMOOTH"); m.factor = .5; m.iterations = 3; bpy.ops.object.modifier_apply(modifier="s")
    names = [P[kd.find(v.co)[1]][0].split(".")[0] for v in o.data.vertices]; N = [v.normal.copy() for v in o.data.vertices]
    for v, n, nm in zip(o.data.vertices, N, names):   # ゴムのような肌: ゆるい起伏と細かいしわ。胸に肋骨の筋
        p = v.co; f = noise.noise(p * 22); s = noise.noise(p * 70)
        rib = .0035 * max(0, math.sin(p.z * 95)) if nm == "torso" and .62 < p.z < .76 else 0
        v.co = p + n * ((.0022 * f + .0009 * s + rib) if nm not in ("claw", "hoof") else .0006 * f)

    def col(p, i):
        n = names[i]; k = noise.noise(p * 5 + V((3, 1, 7))) * .9 + .5; q = noise.noise(p * 14) * .5 + .5; sp = noise.noise(p * 55)
        c = mix(mix((92, 106, 86), (58, 72, 60), k), (104, 112, 82), q * q * .6)
        if n in ("claw", "hoof"): c = mix((58, 50, 40), (20, 17, 15), q + (.4 - p.z) * .5 if n == "claw" else q)
        if n == "head": c = mix(c, (40, 34, 32), max(0, 1 - min((p - e).length for e in EYE) / .03) * .8)   # 目のまわりのくぼみ
        if n == "head" and p.y < -.39: c = mix(c, (44, 36, 36), .6)                                          # 鼻先
        if n == "head" and abs(p.z - .842) < .006 and p.y < -.30: c = (28, 14, 14)                             # 口の割れ目
        if n in ("arm", "leg", "torso"): c = mix(c, (66, 76, 62), max(0, .45 - p.z) * 1.5)
        return mix(c, (150, 156, 130) if sp > 0 else (14, 16, 12), abs(sp) * .22)
    paint_obj(o, col); print("BODY", len(o.data.polygons)); return o


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True)
    o = body(); o.data.materials.clear()
    for p in o.data.polygons: p.use_smooth = True
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002); bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("ghoul_col", TEX, TEX); m, b = L.principled("ghoul_skin", (1, 1, 1), rough=.5, coat=.35, coat_rough=.35); nt = m.node_tree; o.data.materials.append(m)
    a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "col"; tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.links.new(a.outputs["Color"], b.inputs["Base Color"]); nt.nodes.active = tn
    s = L.sc(); s.render.engine = "CYCLES"; s.cycles.samples = 1; s.cycles.device = "CPU"; s.render.bake.margin = 6
    for x in s.objects: x.select_set(x is o)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}); nt.links.new(tn.outputs["Color"], b.inputs["Base Color"]); img.pack()
    while o.data.color_attributes: o.data.color_attributes.remove(o.data.color_attributes[0])
    px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]; assert px.max() > .2, "色の焼き付けに失敗"
    e = part("eyes", eyes); e.data.materials.append(L.principled("eye", lin((150, 12, 8)), rough=.08, coat=1)[0])
    lo, hi = L.bounds([o, e]); print("DIMS", [round(x, 3) for x in hi - lo], "low", round(lo.z, 3), "faces", len(o.data.polygons))
    assert abs(lo.z) < .02, "足元が z=0 にない"
    s.view_settings.exposure = -1.0
    L.render_six([o, e], outdir, samples, width, flip=True, aspect=4 / 3, dist=3.2)
    for x in s.objects: x.select_set(x in (o, e))
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=f"{outdir}/model.glb", use_selection=True, export_animations=False); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend")); print("DONE")
