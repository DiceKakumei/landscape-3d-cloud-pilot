import bpy, bmesh, json, os
os.makedirs("out", exist_ok=True); r = {}
o = bpy.data.objects["CL_parka"]; bm = bmesh.new(); bm.from_mesh(o.data)
# 前中心(x≈0, 前側 y<0)の頂点と、そこを通る辺・境界辺
fc = [v for v in bm.verts if abs(v.co.x) < 0.003 and v.co.y < -0.05]
r["front_center_verts"] = len(fc); r["front_center_z"] = sorted(round(v.co.z, 3) for v in fc)[:60]
bd = [e for e in bm.edges if e.is_boundary]
import collections
groups = collections.Counter()
for e in bd:
    c = (e.verts[0].co + e.verts[1].co) / 2
    key = "neck" if c.z > 1.38 and abs(c.x) < 0.12 else ("hem" if c.z < 0.99 and abs(c.x) < 0.2 else ("cuffL" if c.x > 0.35 else ("cuffR" if c.x < -0.35 else ("front" if abs(c.x) < 0.02 and c.y < 0 else "other"))))
    groups[key] += 1
r["boundary_groups"] = dict(groups)
r["other_samples"] = [[round(x, 3) for x in ((e.verts[0].co + e.verts[1].co) / 2)] for e in bd if abs((e.verts[0].co + e.verts[1].co).x) / 2 < 0.35 and not (((e.verts[0].co + e.verts[1].co) / 2).z > 1.38 or ((e.verts[0].co + e.verts[1].co) / 2).z < 0.99)][:20]
# 前の x 方向の隙間: 前面(y<-0.09)の頂点の |x| 最小値
fv = sorted(abs(v.co.x) for v in bm.verts if v.co.y < -0.09 and 1.0 < v.co.z < 1.3)
r["front_min_absx"] = fv[:6]
r["arm_axis_hint"] = [round(v.co.z, 3) for v in bm.verts if v.co.x > 0.44][:4]
dp = bpy.data.objects["BD_body"]
r["body_verts"] = len(dp.data.vertices)
import mathutils
rig = bpy.data.objects["BD_rig"]; r["rest"] = {b.name: [round(x, 3) for x in b.head_local] + [round(x, 3) for x in b.tail_local] for b in rig.data.bones if b.name in ("upper_arm.L", "forearm.L", "hand.L", "shoulder.L", "chest", "neck", "spine")}
json.dump(r, open("out/parka_diag.json", "w"), ensure_ascii=False, indent=0)
