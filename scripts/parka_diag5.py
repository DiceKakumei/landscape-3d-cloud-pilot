# 縫合設計: 各連結成分の境界ループ(辺の連結成分)の中心・頂点数・範囲
import bpy, bmesh, json, os
from mathutils import Vector
os.makedirs("out", exist_ok=True); r = {}
rig = bpy.data.objects["BD_rig"]
for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
bpy.context.view_layer.update()
for n in ("CL_parka", "CL_hood"):
    o = bpy.data.objects[n]; bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    be = [e for e in bm.edges if e.is_boundary]; seen = set(); loops = []
    for e in be:
        if e.index in seen: continue
        st = [e]; seen.add(e.index); es = []
        while st:
            a = st.pop(); es.append(a)
            for v in a.verts:
                for e2 in v.link_edges:
                    if e2.is_boundary and e2.index not in seen: seen.add(e2.index); st.append(e2)
        vs = {v.index for x in es for v in x.verts}; co = [bm.verts[i].co for i in vs]
        c = sum(co, Vector()) / len(co)
        # 近い連結成分(面の連結)の中心
        loops.append({"edges": len(es), "verts": len(vs), "center": [round(x, 3) for x in c], "x": [round(min(p.x for p in co), 3), round(max(p.x for p in co), 3)], "y": [round(min(p.y for p in co), 3), round(max(p.y for p in co), 3)], "z": [round(min(p.z for p in co), 3), round(max(p.z for p in co), 3)], "closed": all(len([e3 for e3 in bm.verts[i].link_edges if e3.is_boundary]) == 2 for i in vs)})
    r[n] = sorted(loops, key=lambda l: -l["verts"]); bm.free()
json.dump(r, open("out/parka_diag5.json", "w"), ensure_ascii=False, indent=1)
