import bpy, json, os
os.makedirs("out", exist_ok=True)
b = bpy.data.objects["BD_body"]; r = {"objs": [(o.name, o.type, o.hide_render) for o in bpy.data.objects if o.type in ("MESH", "CURVES", "CURVE")], "mods": {o.name: [(m.name, m.type) for m in o.modifiers] for o in (b, bpy.data.objects["OL_BD_body"])}, "mats": []}
for m in b.data.materials:
    d = {"name": m.name, "nodes": []}
    if m.node_tree:
        for n in m.node_tree.nodes:
            d["nodes"].append({"n": n.name, "t": n.bl_idname, "in": [(i.name, list(i.default_value) if hasattr(i.default_value, "__len__") else i.default_value, i.is_linked) for i in n.inputs if hasattr(i, "default_value") and i.type in ("RGBA", "VALUE")][:8]})
    r["mats"].append(d)
r["mat_index_counts"] = {}
for p in b.data.polygons: r["mat_index_counts"][p.material_index] = r["mat_index_counts"].get(p.material_index, 0) + 1
json.dump(r, open("out/under_diag.json", "w"), ensure_ascii=False, indent=1)
