# パーカーを脱ぐ設計用: 腕を下ろした姿の骨の位置、袖口・襟前・肩のパーカー頂点の位置を測る
import bpy, os, json, math, bmesh
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True); rig = bpy.data.objects["BD_rig"]; r = {}
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
def setR(name, R):
    b = rig.data.bones[name]; L = b.matrix_local.to_3x3(); rig.pose.bones[name].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
for s, sg in (("L", 1), ("R", -1)): setR("upper_arm." + s, Matrix.Rotation(-sg * math.radians(-68), 3, "Y"))
bpy.context.view_layer.update()
r["bones"] = {b.name: [round(x, 3) for x in (rig.matrix_world @ rig.pose.bones[b.name].head)] + [round(x, 3) for x in (rig.matrix_world @ rig.pose.bones[b.name].tail)] + [b.parent.name if b.parent else None, [c.type for c in rig.pose.bones[b.name].constraints]] for b in rig.data.bones if not b.name.startswith(("f_", "thumb", "index", "middle", "ring", "pinky", "big", "t2", "t3", "t4", "t5", "toe"))}
o = bpy.data.objects["CL_parka"]; vs = [v.co.copy() for v in o.data.vertices]
r["parka_bbox"] = [[round(min(v[i] for v in vs), 3) for i in range(3)], [round(max(v[i] for v in vs), 3) for i in range(3)]]
# 腕は下ろした姿の骨に付いて動く(CL_parkaはArmature変形)。評価後の頂点で測る
ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); em = ev.to_mesh(); ws = [v.co.copy() for v in em.vertices]
r["n_verts_eval"] = len(ws); r["modifiers"] = [(m.name, m.type) for m in o.modifiers]
def sel(f): return [v for v in ws if f(v)]
for side, sx in (("L", 1), ("R", -1)):
    cuff = sel(lambda v: v.x * sx > 0.20 and v.z < 0.9)
    if cuff:
        zmin = min(v.z for v in cuff); low = [v for v in cuff if v.z < zmin + 0.03]
        r["cuff_" + side] = {"n": len(low), "center": [round(sum(v[i] for v in low) / len(low), 3) for i in range(3)], "zmin": round(zmin, 3), "xrange": [round(min(v.x for v in low), 3), round(max(v.x for v in low), 3)]}
    r["sleeve_xmax_" + side] = round(max(v.x * sx for v in ws), 3)
    edge = sel(lambda v: 0.0 < v.x * sx < 0.11 and 1.12 < v.z < 1.25 and v.y < -0.08)
    r["collar_front_" + side] = {"n": len(edge), "center": [round(sum(v[i] for v in edge) / max(1, len(edge)), 3) for i in range(3)]} if edge else None
    sh = sel(lambda v: 0.10 < v.x * sx < 0.24 and v.z > 1.2)
    r["shoulder_" + side] = {"n": len(sh), "zmax": round(max(v.z for v in sh), 3) if sh else None}
# 前の開き(x≈0、y<-0.08)付近のz範囲
fr = sel(lambda v: abs(v.x) < 0.03 and v.y < -0.08); r["front_open_z"] = [round(min(v.z for v in fr), 3), round(max(v.z for v in fr), 3)] if fr else None
json.dump(r, open("out/parka_diag2.json", "w"), ensure_ascii=False, indent=0)
