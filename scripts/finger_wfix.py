# 指の骨の重みが、関節(骨の根元)より手首側へ広がっていると、握った時に手のひらの縁・甲が一緒に動いてふくらむ/裂ける。
# 根元より手首側の頂点は、距離に応じて重みを親の骨へ戻す。BD_body と輪郭 OL_BD_body(最近点)の両方。
import bpy, os, json, math
from mathutils import Vector, kdtree
os.makedirs("out", exist_ok=True); rig = bpy.data.objects["BD_rig"]; B = rig.data.bones
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
FADE = {1: 0.012, 2: 0.008, 3: 0.008}
ob = bpy.data.objects["BD_body"]; M = ob.matrix_world; stats = {}
for s in "LR":
    for nm in ("index", "middle", "ring", "pinky"):
        for k in (1, 2, 3):
            bn = f"{nm}{k}.{s}"; b = B[bn]; head = rig.matrix_world @ b.head_local; d = (rig.matrix_world.to_3x3() @ (b.tail_local - b.head_local)).normalized()
            parent = f"{nm}{k-1}.{s}" if k > 1 else f"hand.{s}"
            gi, gp = ob.vertex_groups.get(bn), ob.vertex_groups.get(parent)
            if not gi or not gp: continue
            n = 0
            for v in ob.data.vertices:
                w = next((g.weight for g in v.groups if g.group == gi.index), 0.0)
                if w < 1e-4: continue
                t = (M @ v.co - head).dot(d)
                if t >= 0: continue
                g_ = sm((t + FADE[k]) / FADE[k]); lost = w * (1 - g_)
                if lost < 1e-4: continue
                wp = next((g.weight for g in v.groups if g.group == gp.index), 0.0)
                gi.add([v.index], w - lost, "REPLACE"); gp.add([v.index], wp + lost, "REPLACE"); n += 1
            stats[bn] = n
# 輪郭へ(最近点の元頂点から、指・手の重みを写す)
ol = bpy.data.objects.get("OL_BD_body"); copied = 0
if ol:
    kd = kdtree.KDTree(len(ob.data.vertices))
    for v in ob.data.vertices: kd.insert(M @ v.co, v.index)
    kd.balance(); names = [g.name for g in ob.vertex_groups if g.name.split(".")[0].rstrip("123") in ("index", "middle", "ring", "pinky", "hand")]
    for g in names:
        if g not in ol.vertex_groups: ol.vertex_groups.new(name=g)
    for ov in ol.data.vertices:
        _, idx, dist = kd.find(ol.matrix_world @ ov.co); sv = ob.data.vertices[idx]
        w = {ob.vertex_groups[g.group].name: g.weight for g in sv.groups}
        for g in names: ol.vertex_groups[g].add([ov.index], w.get(g, 0.0), "REPLACE")
        copied += 1
json.dump({"modified": stats, "outline_verts_copied": copied}, open("out/finger_wfix.json", "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_grip2.blend"), copy=True)
exec(open("scripts/fist_check.py", encoding="utf-8").read())
