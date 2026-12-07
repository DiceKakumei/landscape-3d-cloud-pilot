import bpy, json, sys
out = sys.argv[sys.argv.index("--") + 1]
def props(idb):
    r = {}
    if idb is None: return None
    for p in idb.bl_rna.properties:
        k = p.identifier
        if k == "rna_type" or p.type in ("POINTER", "COLLECTION"): continue
        try:
            v = getattr(idb, k)
            if hasattr(v, "__len__") and not isinstance(v, str): v = [round(x, 4) if isinstance(x, float) else x for x in v]
            elif isinstance(v, float): v = round(v, 4)
            r[k] = v
        except Exception: pass
    return r
def nodes(nt):
    if not nt: return None
    r = {}
    for n in nt.nodes:
        r[n.name] = {"type": n.bl_idname, "props": props(n), "in": {i.identifier: (props_v(i.default_value)) for i in n.inputs if hasattr(i, "default_value") and not i.is_linked}}
    r["_links"] = sorted(f"{l.from_node.name}.{l.from_socket.identifier}>{l.to_node.name}.{l.to_socket.identifier}" for l in nt.links)
    return r
def props_v(v):
    if hasattr(v, "__len__") and not isinstance(v, str): return [round(x, 4) if isinstance(x, float) else x for x in v]
    return round(v, 4) if isinstance(v, float) else (v if isinstance(v, (int, str, bool)) else str(v))
D = {}
for s in bpy.data.scenes:
    d = {"render": props(s.render), "eevee": props(s.eevee), "view": props(s.view_settings), "camera": s.camera.name if s.camera else None,
         "world": s.world.name if s.world else None, "comp": nodes(getattr(s, "compositing_node_group", None)),
         "vl": {v.name: {"use": v.use, "override": v.material_override.name if v.material_override else None} for v in s.view_layers},
         "frames": [s.frame_start, s.frame_end, s.render.fps]}
    D["scene:" + s.name] = d
for w in bpy.data.worlds: D["world:" + w.name] = {"p": props(w), "nodes": nodes(w.node_tree)}
for o in bpy.data.objects:
    e = {"type": o.type, "loc": props_v(o.location), "rot": props_v(o.rotation_euler), "scale": props_v(o.scale), "hide_render": o.hide_render,
         "parent": o.parent.name if o.parent else None, "scenes": [x.name for x in o.users_scene], "nverts": len(o.data.vertices) if o.type == "MESH" else None}
    if o.type == "LIGHT": e["data"] = props(o.data); e["lnodes"] = nodes(o.data.node_tree) if o.data.use_nodes else None
    if o.type == "CAMERA": e["data"] = props(o.data)
    if o.animation_data and o.animation_data.action:
        e["fcurves"] = sorted(f"{c.data_path}[{c.array_index}]:" + ",".join(f"{k.co[0]:g}/{k.co[1]:.4f}" for k in c.keyframe_points) for c in getattr(o.animation_data.action, "fcurves", []))
    if o.type == "ARMATURE": e["pose"] = {b.name: props_v(b.rotation_quaternion) + props_v(b.location) for b in o.pose.bones}
    D["obj:" + o.name] = e
for m in bpy.data.materials: D["mat:" + m.name] = {"p": props(m), "nodes": nodes(m.node_tree)}
json.dump(D, open(out, "w"), ensure_ascii=False, default=str, indent=0)
