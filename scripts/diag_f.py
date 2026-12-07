import bpy, os, json, hashlib, subprocess
subprocess.run(["gh","release","download","mannequin-f-user1","-p","orig.blend","-R",os.environ.get("GITHUB_REPOSITORY","DiceKakumei/landscape-3d-cloud-pilot"),"--clobber"],check=True)
os.makedirs("out", exist_ok=True)
def dump():
    r = {}
    for o in bpy.data.objects:
        e = {"type": o.type, "loc": [round(v, 4) for v in o.location], "rot": [round(v, 4) for v in o.rotation_euler],
             "rq": [round(v, 4) for v in o.rotation_quaternion], "scale": [round(v, 4) for v in o.scale], "parent": o.parent.name if o.parent else None,
             "mods": []}
        for m in o.modifiers:
            d = {"name": m.name, "type": m.type, "show": m.show_viewport}
            if m.type == "NODES":
                d["ng"] = m.node_group.name if m.node_group else None
                d["in"] = {k: (round(m[k], 4) if isinstance(m[k], float) else str(m[k])) for k in m.keys() if not k.endswith("_use_attribute") and not k.endswith("_attribute_name")}
            if m.type == "SUBSURF": d["lv"] = (m.levels, m.render_levels)
            e["mods"].append(d)
        if o.type == "MESH":
            co = [round(c, 5) for v in o.data.vertices for c in v.co]
            e["nv"] = len(o.data.vertices); e["hash"] = hashlib.md5(json.dumps(co).encode()).hexdigest()[:10]
        if o.type == "ARMATURE":
            e["pose"] = {pb.name: [round(v, 3) for v in pb.rotation_quaternion] + [round(v, 3) for v in pb.location] for pb in o.pose.bones
                         if any(abs(v) > 1e-4 for v in pb.location) or abs(pb.rotation_quaternion.w - 1) > 1e-4}
        r[o.name] = e
    ng = {}
    for t in bpy.data.node_groups:
        ng[t.name] = {"nodes": len(t.nodes), "links": len(t.links),
                      "vals": {n.name: [(i.name, round(i.default_value, 5) if isinstance(i.default_value, float) else None) for i in n.inputs if hasattr(i, "default_value") and not i.is_linked and isinstance(i.default_value, float)] for n in t.nodes},
                      "ops": {n.name: getattr(n, "operation", "") for n in t.nodes}}
        ng[t.name]["iface"] = [(it.name, getattr(it, "default_value", None) if isinstance(getattr(it, "default_value", None), float) else None, getattr(it, "min_value", None), getattr(it, "max_value", None)) for it in t.interface.items_tree]
    return {"objs": r, "ng": ng}
u = dump(); bpy.ops.wm.open_mainfile(filepath=os.path.abspath("orig.blend")); o = dump()
out = []
for n in sorted(set(u["objs"]) | set(o["objs"])):
    a, b = u["objs"].get(n), o["objs"].get(n)
    if a != b: out.append({"obj": n, "user": a, "orig": b})
for n in sorted(set(u["ng"]) | set(o["ng"])):
    a, b = u["ng"].get(n), o["ng"].get(n)
    if a != b:
        if a and b:
            dv = {k: (a["vals"].get(k), b["vals"].get(k)) for k in set(a["vals"]) | set(b["vals"]) if a["vals"].get(k) != b["vals"].get(k)}
            out.append({"ng": n, "nodes": (a["nodes"], b["nodes"]), "links": (a["links"], b["links"]), "valdiff": dv, "iface": (a["iface"], b["iface"]),
                        "opsdiff": {k: (a["ops"].get(k), b["ops"].get(k)) for k in set(a["ops"]) | set(b["ops"]) if a["ops"].get(k) != b["ops"].get(k)}})
        else: out.append({"ng": n, "user": bool(a), "orig": bool(b)})
open("out/diag.json", "w").write(json.dumps(out, ensure_ascii=False, indent=1))
print("DIFFS", len(out))
