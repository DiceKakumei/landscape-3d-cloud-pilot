# 破片化の原因調査: パーカー各メッシュの連結成分・境界・非多様体・重複頂点・法線・スケール・頂点グループ・モディファイア・付属品
import bpy, bmesh, json, os
from mathutils import Vector
os.makedirs("out", exist_ok=True); r = {}
def comps(bm):
    seen = set(); out = []
    for v in bm.verts:
        if v.index in seen: continue
        st = [v]; seen.add(v.index); vs = []
        while st:
            a = st.pop(); vs.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen: seen.add(b.index); st.append(b)
        zs = [x.co.z for x in vs]; xs = [x.co.x for x in vs]
        out.append({"n": len(vs), "z": [round(min(zs), 3), round(max(zs), 3)], "x": [round(min(xs), 3), round(max(xs), 3)]})
    return sorted(out, key=lambda c: -c["n"])
def info(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); bm.verts.index_update()
    c = comps(bm)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    bd = sum(1 for e in bm.edges if e.is_boundary)
    import mathutils.kdtree as kd
    t = kd.KDTree(len(bm.verts)); [t.insert(v.co, v.index) for v in bm.verts]; t.balance()
    dup = sum(1 for v in bm.verts if len([1 for p in t.find_range(v.co, 1e-5)]) > 1)
    d = {"verts": len(bm.verts), "faces": len(bm.faces), "components": len(c), "top_components": c[:8], "nonmanifold_edges": nm, "boundary_edges": bd, "dup_verts": dup,
         "scale": [round(x, 3) for x in o.scale], "parent": o.parent.name if o.parent else None, "mods": [(m.name, m.type) for m in o.modifiers],
         "vgroups": [g.name for g in o.vertex_groups][:30], "hide_render": o.hide_render, "mats": [m.name if m else None for m in o.data.materials]}
    bm.free(); return d
for n in ("CL_parka", "CL_hood", "CL_hood_neck", "CL_hood_under", "CL_shirt", "CL_pants"):
    o = bpy.data.objects.get(n); r[n] = info(o) if o else None
r["accessory_meshes"] = {o.name: {"verts": len(o.data.vertices), "parent": o.parent.name if o.parent else None, "parent_type": o.parent_type, "parent_bone": o.parent_bone, "mods": [(m.name, m.type) for m in o.modifiers], "vgroups": len(o.vertex_groups)}
    for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("CL_zip", "CL_rib", "CL_cuffrib", "CL_facing", "CL_kpocket", "CL_ktop", "CL_hole", "CL_string", "CL_cord", "CL_tag", "CL_hem"))}
r["all_CL_names"] = sorted(o.name for o in bpy.data.objects if o.name.startswith("CL_"))
# 袖の骨ウェイト(CL_parka): 骨ごとの頂点数
o = bpy.data.objects["CL_parka"]; gi = {g.index: g.name for g in o.vertex_groups}; cnt = {}
for v in o.data.vertices:
    for g in v.groups:
        if g.weight > 0.5: cnt[gi[g.group]] = cnt.get(gi[g.group], 0) + 1
r["parka_dominant_bone_counts"] = cnt
rig = bpy.data.objects["BD_rig"]; r["rig_scale"] = [round(x, 3) for x in rig.scale]; r["rig_loc"] = [round(x, 3) for x in rig.location]
r["finger_bones_L"] = [b.name for b in rig.data.bones if b.name.endswith(".L") and b.name.startswith(("f_", "thumb", "index", "middle", "ring", "pinky"))][:30]
r["spine_chain"] = [b.name for b in rig.data.bones if b.name in ("hips", "spine", "chest", "neck", "head", "shoulder.L", "shoulder.R")]
json.dump(r, open("out/parka_diag3.json", "w"), ensure_ascii=False, indent=1)
