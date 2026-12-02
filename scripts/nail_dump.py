import bpy, json
d = {}
for o in bpy.data.objects:
    if o.type == "MESH" and ("nail" in o.name or "crease" in o.name or "soft" in o.name):
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        d[o.name] = {"verts": len(vs), "faces": len(o.data.polygons), "mods": [(m.type, getattr(m, "target", None) and m.target.name) for m in o.modifiers], "min": [round(min(v[i] for v in vs), 4) for i in range(3)] if vs else None, "max": [round(max(v[i] for v in vs), 4) for i in range(3)] if vs else None, "parent": str(o.parent), "mats": [m.name for m in o.data.materials]}
import os; os.makedirs("out", exist_ok=True); json.dump(d, open("out/nail_dump.json", "w"), indent=1)
