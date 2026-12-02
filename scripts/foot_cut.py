# 足首の切り離し位置の調査: 左脚(x>0.005)の頂点を z 別に数え、切る高さでの輪(辺)の数を調べる
import bpy, os, json, bmesh
os.makedirs("out", exist_ok=True)
b = bpy.data.objects["BD_body"]; bm = bmesh.new(); bm.from_mesh(b.data); bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()
L = [v for v in bm.verts if 0.005 < v.co.x < 0.2 and v.co.z < 0.40]
res = {"n_left_low": len(L)}
bands = {}
for k in range(0, 40):
    z0 = k * 0.01; sl = [v for v in L if z0 <= v.co.z < z0 + 0.01]
    if sl: bands[f"{z0:.2f}"] = {"n": len(sl), "x": [round(min(v.co.x for v in sl), 3), round(max(v.co.x for v in sl), 3)], "y": [round(min(v.co.y for v in sl), 3), round(max(v.co.y for v in sl), 3)]}
res["bands"] = bands
for zc in (0.10, 0.12, 0.14, 0.16, 0.18):
    cut = [e for e in bm.edges if e.verts[0].co.x > 0.005 and e.verts[1].co.x > 0.005 and e.verts[0].co.z < 0.4 and (e.verts[0].co.z - zc) * (e.verts[1].co.z - zc) < 0]
    res[f"cut_edges_z{zc}"] = len(cut)
res["verts_total"] = len(bm.verts); res["faces_total"] = len(bm.faces)
json.dump(res, open("out/foot_cut.json", "w"), indent=0)
