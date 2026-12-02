# 握った時の指先が、手の甲側へ突き抜けていないか/手のひらにめり込みすぎていないかを数値で測る。
# 手の厚み: 手(hand.L重み>0.7)の頂点から、指先の(x,y)付近の 甲側z(最大)・手のひら側z(最小) を取り、指先の z と比べる。
import bpy, os, json, math
from mathutils import Vector, Matrix
src = open("scripts/pose_fist2.py", encoding="utf-8").read(); exec(src)
rig = bpy.data.objects["BD_rig"]; S = "L"
if rig.animation_data: rig.animation_data.action = None
def reset():
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
reset(); bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get(); pts = []
ob = bpy.data.objects["BD_body"]; eo = ob.evaluated_get(dg); me = eo.to_mesh()
for v, vo in zip(me.vertices, ob.data.vertices):
    w = sum(g.weight for g in vo.groups if ob.vertex_groups[g.group].name == "hand." + S)
    if w > 0.7: pts.append(eo.matrix_world @ v.co)
eo.to_mesh_clear()
def slab(p, r=0.014):
    near = [q.z for q in pts if (q.x - p.x) ** 2 + (q.y - p.y) ** 2 < r * r]
    if len(near) < 3: near = [q.z for q in pts if (q.x - p.x) ** 2 + (q.y - p.y) ** 2 < (2 * r) ** 2]
    return (min(near), max(near)) if near else (None, None)
info = {"hand_verts": len(pts), "rows": []}
import itertools
for spip, sdip in itertools.product((1.0, .85, .7, .55), (1.0, .7, .45, .2)):
    reset()
    old = (dict(FING["pip"]) if False else FING["pip"], FING["dip"])
    FING["pip"] = tuple(v * spip for v in old[0]); FING["dip"] = tuple(v * sdip for v in old[1])
    fist(rig, S, 1.0); bpy.context.view_layer.update(); row = {"pip_scale": spip, "dip_scale": sdip}
    for nm in ("index", "middle", "ring", "pinky"):
        tip = rig.matrix_world @ rig.pose.bones[f"{nm}3.{S}"].tail; zb, zt = slab(tip)
        row[nm] = None if zb is None else {"x": round(tip.x, 3), "z": round(tip.z, 4), "palm_z": round(zb, 4), "back_z": round(zt, 4), "above_palm_mm": round((tip.z - zb) * 1000, 1), "above_back_mm": round((tip.z - zt) * 1000, 1)}
    info["rows"].append(row); FING["pip"], FING["dip"] = old
os.makedirs("out", exist_ok=True); json.dump(info, open("out/fist_pen.json", "w"), indent=1)
