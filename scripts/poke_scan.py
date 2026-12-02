# 腕の皮膚が袖の外へ出ているコマを探す。腕の軸からの距離で、皮膚の頂点が同じ向き・同じ位置の袖の頂点より外にあるかを数える
import bpy, os, json, math
import numpy as np
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
body = bpy.data.objects["BD_body"]; parka = bpy.data.objects["CL_parka"]
brest = np.array([v.co[:] for v in body.data.vertices]); prest = np.array([v.co[:] for v in parka.data.vertices])
def segs(side):
    a = rig.matrix_world @ rig.pose.bones["upper_arm." + side].head; b = rig.matrix_world @ rig.pose.bones["forearm." + side].head; c = rig.matrix_world @ rig.pose.bones["hand." + side].head
    return {"up": (np.array(a), np.array(b)), "fo": (np.array(b), np.array(c))}
def part(x):          # 腕の部位を基本姿勢の x で決める(上腕 0.2〜0.291、前腕 0.291〜0.40)
    ax = abs(x); return np.where(ax < 0.2, "", np.where(ax < 0.291, "up", np.where(ax < 0.40, "fo", "")))
bp = part(brest[:, 0]); pp = part(prest[:, 0]); bs = np.sign(brest[:, 0]); ps = np.sign(prest[:, 0])
def scan():
    dg = bpy.context.evaluated_depsgraph_get(); be = body.evaluated_get(dg); pe = parka.evaluated_get(dg); bm = be.to_mesh(); pm = pe.to_mesh()
    B = np.array([(be.matrix_world @ v.co)[:] for v in bm.vertices]); P = np.array([(pe.matrix_world @ v.co)[:] for v in pm.vertices]); be.to_mesh_clear(); pe.to_mesh_clear()
    out = {}
    for s, sg in (("L", 1), ("R", -1)):
        S = segs(s); n = 0; worst = 0.0
        for pn in ("up", "fo"):
            a, b = S[pn]; ax = b - a; L = np.linalg.norm(ax); ax = ax / L
            bi = np.where((bp == pn) & (bs == sg))[0]; qi = np.where((pp == pn) & (ps == sg))[0]
            if len(bi) == 0 or len(qi) == 0: continue
            def tr(X): d = X - a; t = d @ ax; r = d - np.outer(t, ax); rl = np.linalg.norm(r, axis=1); return t, r, rl
            tb, rb, rlb = tr(B[bi]); tq, rq, rlq = tr(P[qi])
            for k in range(len(bi)):
                m = np.abs(tq - tb[k]) < 0.02
                if not m.any(): continue
                cs = (rq[m] @ rb[k]) / (rlq[m] * rlb[k] + 1e-9); mm = cs > 0.85
                if not mm.any(): continue
                rmax = rlq[m][mm].max(); depth = rlb[k] - rmax
                if depth > -0.001: n += 1; worst = max(worst, depth)
        out[s] = [n, round(worst * 1000, 1)]
    return out
res = {}
for f in [1] + list(range(11, sc.frame_end + 1, 10)):
    sc.frame_set(f); bpy.context.view_layer.update(); res[f] = scan()
json.dump(res, open("out/poke.json", "w"))
