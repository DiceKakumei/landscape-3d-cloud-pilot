"""
深きものども(Meshy製 assets/deep_one_meshy.glb)を、色直し → 四角形にリメッシュ → 色を焼き付け → 骨を入れる。
ユーザー指定(2026-12-18): Meshyの形で良い。テクスチャだけ直し、リメッシュとリギングをする。
色: 元絵(灰緑色・白い腹・ぬめる肌)に寄せて、Meshyの白っぽい色を暗い灰緑へ。明るい所(腹)は明るいまま残す。
リメッシュ: voxel(穴ふさぎ) → 重複点の除去 → QuadriFlow(retopo_quadriflow.py と同じ落とし穴の対策) → Cyclesで元の色を焼く。
骨: 体の断面の重心から関節の位置を求めて置き、自動の重み(ARMATURE_AUTO)。腕を上げる・ひざを曲げる・頭を回すポーズで撮って確かめる。
座標: 足元の中心が原点、+Z=上、顔は-Y、キャラの右手は-X。身長1.75m。
実行: gh workflow run model.yml -f script=rig_deep_one -f tag=deepone-rig-v1
出力: six.png(6方向) extra_pose_*.png(ポーズ) model.glb(骨付き) model.blend
"""
import bpy, bmesh, sys, os, math
import numpy as np
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector as V

PI = math.pi
TARGET_FACES = 24000
TEX = 2048


def load():
    bpy.ops.import_scene.gltf(filepath=os.path.join(os.path.dirname(__file__), "..", "assets", "deep_one_meshy.glb"))
    ms = [o for o in L.sc().objects if o.type == "MESH"]
    for o in L.sc().objects: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    for o in L.sc().objects:
        if o.type != "MESH": bpy.data.objects.remove(o)
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    if len(ms) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = "meshy_src"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    lo, hi = L.bounds([o]); k = 1.75 / (hi.z - lo.z)
    o.scale = (k, k, k); bpy.ops.object.transform_apply(scale=True)
    lo, hi = L.bounds([o]); o.location = (-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)
    bpy.ops.object.transform_apply(location=True)
    return o


def recolor(o):
    """色の画像を、暗い灰緑へ塗り直す(明るさの細部は残す)"""
    img = next(n.image for m in o.data.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
    w, h = img.size; px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    c = px[..., :3]; lum = (c @ np.array([0.3, 0.59, 0.11], np.float32))[..., None]
    t = np.clip((lum - 0.55) / 0.3, 0, 1); t = t * t * (3 - 2 * t)                 # 明るい所(腹)ほど1
    dark = np.array([0.10, 0.15, 0.11], np.float32); pale = np.array([0.50, 0.52, 0.42], np.float32)
    base = dark * (1 - t) + pale * t
    detail = 0.55 + 0.9 * (lum / max(float(lum.mean()), 1e-3))                     # うろこの濃淡は残す
    keep = c / np.maximum(lum, 1e-3)                                                 # 元の色み(えらの赤など)を少し残す
    out = np.clip(base * detail * (0.75 + 0.25 * keep), 0, 1)
    px[..., :3] = out; img.pixels[:] = px.ravel(); img.update()
    for m in o.data.materials:
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b: b.inputs["Roughness"].default_value = 0.35; b.inputs["Coat Weight"].default_value = 0.5; b.inputs["Coat Roughness"].default_value = 0.1
    print("RECOLOR", img.name, w, h)


def remesh(src):
    o = src.copy(); o.data = src.data.copy(); L.sc().collection.objects.link(o); o.name = "deep_one"
    for x in L.sc().objects: x.select_set(x == o)
    bpy.context.view_layer.objects.active = o
    o.data.remesh_voxel_size = 0.006; bpy.ops.object.voxel_remesh()
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0001); bpy.ops.mesh.dissolve_degenerate(threshold=0.0001)
    for i in range(4):   # 細い爪・水かきが触れ合う所の非多様体を消して穴をふさぐ(QuadriFlowは非多様体を受け付けない)
        bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.mesh.select_non_manifold()
        bm = bmesh.from_edit_mesh(o.data); bad = sum(1 for v in bm.verts if v.select); print("NONMANIFOLD", i, bad)
        if not bad: break
        bpy.ops.mesh.delete(type="VERT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.fill_holes(sides=0)
        bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.mesh.remove_doubles(threshold=0.0001)
    bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.separate(type="LOOSE"); bpy.ops.object.mode_set(mode="OBJECT")
    parts = [x for x in L.sc().objects if x.type == "MESH" and x.name.startswith("deep_one")]
    o = max(parts, key=lambda x: len(x.data.polygons))
    for x in parts:   # 小さな切れ端は捨て、残りは1つに
        if x is not o and len(x.data.polygons) < 300: bpy.data.objects.remove(x)
    keep = [x for x in L.sc().objects if x.type == "MESH" and x.name.startswith("deep_one")]
    for x in L.sc().objects: x.select_set(x in keep)
    bpy.context.view_layer.objects.active = o
    if len(keep) > 1: bpy.ops.object.join()
    o.name = "deep_one"
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.mesh.select_non_manifold()
    print("NONMANIFOLD left", sum(1 for v in bmesh.from_edit_mesh(o.data).verts if v.select)); bpy.ops.object.mode_set(mode="OBJECT")
    nv = len(o.data.polygons)
    bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=TARGET_FACES, use_mesh_symmetry=False, use_preserve_sharp=False,
                                     use_preserve_boundary=False, smooth_normals=True)
    nq = len(o.data.polygons); print("REMESH voxel", nv, "quadriflow", nq)
    assert nq != nv, "QuadriFlowが動かなかった"
    for p in o.data.polygons: p.use_smooth = True
    # UVを作り、元の色を焼き付ける
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003); bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("deep_one_col", TEX, TEX); o.data.materials.clear()
    m = bpy.data.materials.new("deep_one_skin"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.links.new(tn.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35; b.inputs["Coat Weight"].default_value = 0.5; b.inputs["Coat Roughness"].default_value = 0.1
    o.data.materials.append(m); nt.nodes.active = tn
    s = L.sc(); s.render.engine = "CYCLES"; s.cycles.samples = 1; s.cycles.device = "CPU"
    bk = s.render.bake; bk.use_selected_to_active = True; bk.cage_extrusion = 0.02; bk.max_ray_distance = 0.05; bk.margin = 8
    for x in s.objects: x.select_set(x in (o, src))
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})
    img.pack(); print("BAKED", TEX)
    return o


def joints(o):
    """断面の重心から関節を求める。顔は-Y、右手は-X(s=-1)"""
    P = np.array([v.co[:] for v in o.data.vertices])
    def cen(mask):
        q = P[mask]; assert len(q) > 10, "関節の推定に失敗"; return V(q.mean(0))
    band = lambda z, d=0.02: np.abs(P[:, 2] - z) < d
    torso = lambda z: cen(band(z) & (np.abs(P[:, 0]) < 0.13))
    J = {"hips": torso(0.95), "spine": torso(1.12), "chest": torso(1.3), "neck": torso(1.44), "head": torso(1.5)}
    J["top"] = V((0, J["head"].y - 0.04, 1.75))
    for s, n in ((-1, "R"), (1, "L")):
        arm = s * P[:, 0] > 0.22
        J[f"sh.{n}"] = V((s * 0.17, J["chest"].y, 1.37))
        J[f"el.{n}"] = cen(arm & band(1.08, 0.03))
        J[f"wr.{n}"] = cen(arm & band(0.86, 0.03))
        zmin = P[arm, 2].min(); J[f"ft.{n}"] = cen(arm & (P[:, 2] < zmin + 0.03))   # 指先
        leg = (s * P[:, 0] > 0.0) & (s * P[:, 0] < 0.25)
        J[f"hip.{n}"] = V((s * 0.09, J["hips"].y, 0.9))
        J[f"kn.{n}"] = cen(leg & band(0.5)); J[f"an.{n}"] = cen(leg & band(0.1))
        foot = leg & (P[:, 2] < 0.05); ymin = P[foot, 1].min(); J[f"toe.{n}"] = cen(foot & (P[:, 1] < ymin + 0.02))
    for k, v in J.items(): print("JOINT", k, [round(x, 3) for x in v])
    return J


def rig(o, J):
    ad = bpy.data.armatures.new("rig"); arm = bpy.data.objects.new("rig", ad); L.sc().collection.objects.link(arm)
    for x in L.sc().objects: x.select_set(x == arm)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT"); eb = ad.edit_bones
    def bone(n, h, t, p=None, conn=False):
        b = eb.new(n); b.head = J[h] if isinstance(h, str) else h; b.tail = J[t] if isinstance(t, str) else t
        if p: b.parent = eb[p]; b.use_connect = conn
        b.roll = 0.0
        return b
    bone("hips", "hips", "spine"); bone("spine", "spine", "chest", "hips", True); bone("chest", "chest", "neck", "spine", True)
    bone("neck", "neck", "head", "chest", True); bone("head", "head", "top", "neck", True)
    for n in ("R", "L"):
        bone(f"upper_arm.{n}", f"sh.{n}", f"el.{n}", "chest"); bone(f"forearm.{n}", f"el.{n}", f"wr.{n}", f"upper_arm.{n}", True)
        bone(f"hand.{n}", f"wr.{n}", f"ft.{n}", f"forearm.{n}", True)
        bone(f"thigh.{n}", f"hip.{n}", f"kn.{n}", "hips"); bone(f"shin.{n}", f"kn.{n}", f"an.{n}", f"thigh.{n}", True)
        bone(f"foot.{n}", f"an.{n}", f"toe.{n}", f"shin.{n}", True)
    bpy.ops.object.mode_set(mode="OBJECT")
    for x in L.sc().objects: x.select_set(x in (o, arm))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    unweighted = sum(1 for v in o.data.vertices if not any(e.weight > 0.01 for e in v.groups))
    print("WEIGHTS groups", len(o.vertex_groups), "verts without weight", unweighted, "of", len(o.data.vertices))
    assert unweighted < len(o.data.vertices) * 0.02, "自動の重み付けに失敗(重みの無い点が多い)"
    return arm


POSE = [("upper_arm.L", "X", -70), ("forearm.L", "X", -40), ("upper_arm.R", "Z", -50), ("thigh.L", "X", -45), ("shin.L", "X", 70),
        ("head", "Z", 35), ("spine", "X", 12)]


def pose_shots(objs, arm, outdir, samples, width):
    s = L.sc(); lo, hi = L.studio(objs, face=(0, -1, 0)); c = (lo + hi) / 2; size = max(hi - lo)
    s.render.engine = "CYCLES"; s.cycles.samples = samples; s.cycles.use_denoising = True; s.view_settings.view_transform = "Standard"
    for name, d in (("extra_pose_front", (0.25, -1, 0.15)), ("extra_pose_side", (1, -0.3, 0.12))):
        for pb in arm.pose.bones: pb.rotation_mode = "XYZ"; pb.rotation_euler = (0, 0, 0)
        for b, ax, deg in POSE:
            pb = arm.pose.bones[b]; e = [0, 0, 0]; e["XYZ".index(ax)] = math.radians(deg); pb.rotation_euler = e
        L.aim_lights(c, d)
        L.shoot(L.camera(name, c + V(d).normalized() * size * 3.2, c, lens=85), f"{outdir}/{name}.png", (width, int(width * 4 / 3)))
    for pb in arm.pose.bones: pb.rotation_euler = (0, 0, 0)
    for x in list(s.objects):
        if x.name in ("backdrop", "key", "fill", "rim", "extra_pose_front", "extra_pose_side"): bpy.data.objects.remove(x)


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = load(); recolor(src)
    o = remesh(src); bpy.data.objects.remove(src)
    J = joints(o); arm = rig(o, J)
    pose_shots([o], arm, outdir, samples, width)
    L.render_six([o], outdir, samples, width, flip=True, aspect=4 / 3, dist=3.2)
    for x in L.sc().objects: x.select_set(x in (o, arm))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(filepath=f"{outdir}/model.glb", use_selection=True, export_skins=True, export_animations=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend"))
    print("DONE")
