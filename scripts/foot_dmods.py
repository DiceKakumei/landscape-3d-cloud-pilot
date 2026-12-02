import bpy, json, os
os.makedirs("out", exist_ok=True)
b = bpy.data.objects["BD_body"]; res = {"vgroups": [g.name for g in b.vertex_groups], "mods": []}
for m in b.modifiers:
    d = {"name": m.name, "type": m.type}
    for k in ("strength", "mid_level", "direction", "vertex_group", "invert_vertex_group", "texture_coords", "levels", "render_levels", "show_viewport", "show_render", "use_vertex_groups", "use_bone_envelopes"):
        if hasattr(m, k): d[k] = getattr(m, k)
    if hasattr(m, "texture") and m.texture: d["texture"] = m.texture.name; d["tex_type"] = m.texture.type
    res["mods"].append(d)
json.dump(res, open("out/dmods.json", "w"), ensure_ascii=False, indent=1)
