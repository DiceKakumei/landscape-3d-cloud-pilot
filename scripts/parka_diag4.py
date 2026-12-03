# 継ぎ目調査: 6つの連結成分の境界リング同士の距離と、パーカーに付く付属品の判定
import bpy, bmesh, json, os
from mathutils import Vector
from mathutils.kdtree import KDTree
os.makedirs("out", exist_ok=True); r = {}
rig = bpy.data.objects["BD_rig"]
for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
bpy.context.view_layer.update()
SRC = ["CL_parka", "CL_hood", "CL_hood_neck", "CL_hood_under"]
comp_list = []   # (name, verts[list of co], boundary verts)
for n in SRC:
    o = bpy.data.objects[n]; bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    seen = set()
    for v in bm.verts:
        if v.index in seen: continue
        st = [v]; seen.add(v.index); vs = []
        while st:
            a = st.pop(); vs.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen: seen.add(b.index); st.append(b)
        bd = [x for x in vs if any(e.is_boundary for e in x.link_edges)]
        c = sum((x.co for x in vs), Vector()) / len(vs)
        comp_list.append({"src": n, "n": len(vs), "center": [round(x, 3) for x in c], "bd": [x.co.copy() for x in bd], "bd_idx": [x.index for x in bd]})
    bm.free()
out = []
for i, a in enumerate(comp_list):
    d = {"i": i, "src": a["src"], "n": a["n"], "center": a["center"], "boundary_verts": len(a["bd"]), "nearest": []}
    for j, b in enumerate(comp_list):
        if i == j or not a["bd"] or not b["bd"]: continue
        kd = KDTree(len(b["bd"])); [kd.insert(p, k) for k, p in enumerate(b["bd"])]; kd.balance()
        ds = sorted(kd.find(p)[2] for p in a["bd"])
        d["nearest"].append({"to": j, "min": round(ds[0], 4), "median": round(ds[len(ds) // 2], 4), "within_1cm": sum(1 for x in ds if x < 0.01), "within_2cm": sum(1 for x in ds if x < 0.02)})
    out.append(d)
r["components"] = out
# 付属品の判定: パーカー/シャツ/パンツの頂点への最近距離
def tree(name):
    o = bpy.data.objects[name]; t = KDTree(len(o.data.vertices)); [t.insert(v.co, v.index) for v in o.data.vertices]; t.balance(); return t
T = {n: tree(n) for n in ("CL_parka", "CL_hood", "CL_shirt", "CL_pants")}
acc = {}
for o in bpy.data.objects:
    if o.type != "MESH" or not o.name.startswith(("CL_", "OL_CL_")) or o.name in ("CL_parka", "CL_hood", "CL_hood_neck", "CL_hood_under", "CL_shirt", "CL_pants"): continue
    vs = list(o.data.vertices)
    if not vs: continue
    c = sum((v.co for v in vs), Vector()) / len(vs)
    m = o.matrix_world
    d = {k: round(min(t.find(v.co)[2] for v in vs[:: max(1, len(vs) // 12)]), 4) for k, t in T.items()}
    acc[o.name] = {"n": len(vs), "c": [round(x, 3) for x in c], "d": d, "mods": [m_.type for m_ in o.modifiers], "mats": [x.name for x in o.data.materials if x][:2], "vg": [g.name for g in o.vertex_groups][:3]}
r["acc"] = acc
json.dump(r, open("out/parka_diag4.json", "w"), ensure_ascii=False)
