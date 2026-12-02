import bpy, os, json, math
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True); rig = bpy.data.objects["BD_rig"]; S = "L"; B = rig.data.bones
if rig.animation_data: rig.animation_data.action = None
def L3(n): return B[n].matrix_local.to_3x3()
def setR(name, R): rig.pose.bones[name].rotation_quaternion = (L3(name).inverted() @ R @ L3(name)).to_quaternion()
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
def meshinfo(tag):
    dg = bpy.context.evaluated_depsgraph_get(); res = {}
    for o in bpy.data.objects:
        if o.type != "MESH" or o.name.startswith(("OL_", "_orig")): continue
        gi = {g.name: g.index for g in o.vertex_groups}
        if not any(n.startswith("thumb") and n.endswith("." + S) for n in gi): continue
        eo = o.evaluated_get(dg); me = eo.to_mesh(); pts = []
        for v, vo in zip(me.vertices, o.data.vertices):
            w = sum(g.weight for g in vo.groups if o.vertex_groups[g.group].name in ("thumb3." + S, "thumb2." + S))
            if w > 0.5: pts.append(eo.matrix_world @ v.co)
        eo.to_mesh_clear()
        if pts: res[o.name] = {"n": len(pts), "centroid": [round(c, 4) for c in sum(pts, Vector()) / len(pts)], "min_y": round(min(p.y for p in pts), 4), "min_z": round(min(p.z for p in pts), 4), "max_x": round(max(p.x for p in pts), 4)}
    res["bones"] = {n: [round(c, 4) for c in rig.matrix_world @ getattr(rig.pose.bones[n], t)] for n in (f"thumb1.{S}", f"thumb2.{S}", f"thumb3.{S}") for t in ("head",)}
    res["tail3"] = [round(c, 4) for c in rig.matrix_world @ rig.pose.bones[f"thumb3.{S}"].tail]
    return res
bpy.context.view_layer.update(); out = {"rest": meshinfo("rest")}
p = [63.8, -13.4, 50.1, 1.9, -3.7, -1.4, -5.3, 10.4, 3.5]
for i, nm in enumerate((f"thumb1.{S}", f"thumb2.{S}", f"thumb3.{S}")):
    x, y, z = [math.radians(v) for v in p[3 * i:3 * i + 3]]; setR(nm, Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(x, 3, "X"))
bpy.context.view_layer.update(); out["posed"] = meshinfo("posed")
out["thumb_vgroups_sample"] = sorted({g.name for o in bpy.data.objects if o.type == "MESH" for g in o.vertex_groups if g.name.startswith("thumb")})
out["mesh_names"] = [o.name for o in bpy.data.objects if o.type == "MESH" and any(g.name.startswith("thumb") for g in o.vertex_groups)]
json.dump(out, open("out/fist_dbg.json", "w"), indent=1)
