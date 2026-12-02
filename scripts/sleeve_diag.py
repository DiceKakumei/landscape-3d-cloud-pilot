import bpy, os, json
from mathutils import Vector
os.makedirs("out", exist_ok=True); rig = bpy.data.objects["BD_rig"]
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
rows = {}
for o in bpy.data.objects:
    if o.type == "MESH" and (o.name.startswith("CL_") or o.name.startswith("OL_CL_")) and "hood" not in o.name and "rib" not in o.name and "zip" not in o.name and "bar" not in o.name:
        w = [o.matrix_world @ v.co for v in o.data.vertices]
        rows[o.name] = {"v": len(w), "min": [round(min(c[i] for c in w), 3) for i in range(3)], "max": [round(max(c[i] for c in w), 3) for i in range(3)], "vg": [g for g in o.vertex_groups.keys() if g in ("hem_sw", "hood_sw", "zip_hang")], "mods": [m.type for m in o.modifiers], "parent": o.parent_type}
ribs = [o.name for o in bpy.data.objects if "rib" in o.name and o.name.startswith(("CL_", "OL_CL_"))]
rows["_ribs_count"] = len(ribs); rows["_ribs_sample"] = ribs[:4] + [r for r in ribs if "cuff" in r][:6]
rows["_cuffs"] = [o.name for o in bpy.data.objects if "cuff" in o.name.lower()][:20]
rows["_bones"] = {b.name: [round(x, 3) for x in list(b.head_local) + list(b.tail_local)] for b in rig.data.bones if b.name.split(".")[0] in ("upper_arm", "forearm", "hand", "shoulder")}
json.dump(rows, open("out/sleeve_diag.json", "w"), ensure_ascii=False, indent=1)
