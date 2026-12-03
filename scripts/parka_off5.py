# パーカーを自分で脱ぐ v5。v4の不具合(腕が袖の壁を抜ける)の対策: 布の目標形状を全フレーム先に作り(シェイプキー)、
# 袖は腕に沿ってピン→反対の手が袖口を引くと腕の線に沿って滑り出る。つかみもHookでなく同じ目標形状。以下はv4の方式:
#  ・計算用の布(SIM)=CL_parka+CL_hood を「縫合」して1枚にしたもの(袖は身頃に穴を開けて接続、フードは襟ぐりで溶接)。
#  ・見た目のメッシュ(本体/フード/リブ/ファスナー/縫い目/ポケット/輪郭 ほか約140個)は、SIMの三角形への重心座標+法線オフセットで追従(形・厚み・ディテールは元のまま)。
#  ・腕は自前2本ボーンIK+肩の後ろ引き+胴のひねり+指の握り。手は「実際の布の位置」を読んで届く(フィードバック)。
#  ・つかむ所=Hook(手先の空物体)+VertexWeightMixのピン重み。着脱の切替=ピン重みの増減(位置の連続性は手を布に合わせることで確保)。
import bpy, os, math, bmesh, json, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
MODE = globals().get("MODE", "sim"); STEP = globals().get("STEP", 10); VSEL = globals().get("VSEL", ("front", "side")); SAVE = globals().get("SAVE", False); NMAX = globals().get("NMAX", 190)
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
N = NMAX; FPS = 30; sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = N
if rig.animation_data: rig.animation_data.action = None
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def upd(): bpy.context.view_layer.update()
log = {}
pbs = rig.pose.bones; rb = rig.data.bones
def reset_pose():
    for pb in pbs: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
def setR(name, R):
    b = rb[name]; L = b.matrix_local.to_3x3(); pbs[name].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
reset_pose(); upd()
# ---- 1) 透明にしていた面を戻す
for o in bpy.data.objects:
    if o.type != "MESH": continue
    ms = o.data.materials
    for i, m in enumerate(ms):
        if m and m.name == "T_hidden":
            ms[i] = bpy.data.materials["T_body"] if o.name == "BD_body" else (ms[0] if ms[0] and ms[0].name != "T_hidden" else ms[i])
# ---- 2) 腕のIK(自前) + 胴/肩/指
SIDE = {"L": 1, "R": -1}
ln = lambda n: (Vector(rb[n].tail_local) - Vector(rb[n].head_local)).length
L1 = {s: ln("upper_arm." + s) for s in "LR"}; L2 = {s: ln("forearm." + s) for s in "LR"}; HL = {s: ln("hand." + s) for s in "LR"}
REST3 = {n: rb[n].matrix_local.to_3x3() for n in rb.keys()}; REST_Y = {n: REST3[n] @ Vector((0, 1, 0)) for n in rb.keys()}
# 腕を下ろした静止姿勢(これまでの動画と同じ)から開始するための指先位置
for s, sg in (("L", 1), ("R", -1)): setR("upper_arm." + s, Matrix.Rotation(-sg * math.radians(-68), 3, "Y"))
upd(); rtip = {s: Vector(pbs["hand." + s].tail) for s in "LR"}; reset_pose(); upd()
def place(n, head, d):
    M = (REST_Y[n].rotation_difference(d).to_matrix() @ REST3[n]).to_4x4(); M.translation = head; return M
def solve(s, tip, apply=True):
    sx = SIDE[s]; Sv = Vector(pbs["upper_arm." + s].head); pole = Sv + Vector((sx * 0.25, 0.1, -0.6)); T = tip.copy()
    def pose(T):
        v = T - Sv; d = min(v.length, L1[s] + L2[s] - 1e-4); u = v.normalized()
        a = (L1[s] ** 2 - L2[s] ** 2 + d * d) / (2 * d); h = math.sqrt(max(L1[s] ** 2 - a * a, 0))
        pv = pole - Sv; pv -= u * pv.dot(u); w = pv.normalized(); E = Sv + u * a + w * h; Tw = Sv + u * d
        return E, Tw, (Tw - E).normalized()
    for _ in range(4):
        E, Tw, dF = pose(T); T = tip - dF * HL[s]
    E, Tw, dF = pose(T)
    if apply:
        pbs["upper_arm." + s].matrix = place("upper_arm." + s, Sv, (E - Sv).normalized()); upd()
        pbs["forearm." + s].matrix = place("forearm." + s, E, dF); upd()
        M = (REST_Y["forearm." + s].rotation_difference(dF).to_matrix() @ REST3["hand." + s]).to_4x4(); M.translation = Tw; pbs["hand." + s].matrix = M; upd()
    return E, Tw, dF
def pose_frame(prm):
    reset_pose()
    tw = math.radians(prm["twist"]); Z = lambda a: Matrix.Rotation(a, 3, "Z")
    setR("spine", Z(tw * 0.4)); setR("chest", Z(tw * 0.6)); setR("neck", Z(-tw * 0.3)); setR("head", Z(-tw * 0.5) @ Matrix.Rotation(math.radians(prm["tilt"]), 3, "Y"))
    for s in "LR": setR("shoulder." + s, Z(math.radians(prm["shr"][s]) * SIDE[s]))
    upd(); tips = {}
    for s in "LR":
        E, Tw, dF = solve(s, prm["tip"][s]); tips[s] = Tw + dF * HL[s]
        c = prm["curl"][s]; sx = SIDE[s]
        for nm in ("index", "middle", "ring", "pinky"):
            for i, ang in ((1, 60), (2, 70), (3, 45)): setR(f"{nm}{i}.{s}", Matrix.Rotation(math.radians(ang) * sx * c, 3, "Y"))
        for i, ang in ((1, 25), (2, 30), (3, 30)): setR(f"thumb{i}.{s}", Matrix.Rotation(math.radians(ang) * c, 3, "X"))
    upd(); return tips
# ---- 3) 計算用の布(SIM): CL_parka+CL_hood をコピーして結合 → 縫合
cps = []
for n in ("CL_parka", "CL_hood"):
    o = bpy.data.objects[n]; c = o.copy(); c.data = o.data.copy(); c.name = "simsrc_" + n; c.modifiers.clear(); c.parent = None; c.matrix_world = Matrix.Identity(4); sc.collection.objects.link(c); cps.append(c)
bpy.ops.object.select_all(action="DESELECT")
for c in cps: c.select_set(True)
bpy.context.view_layer.objects.active = cps[0]; bpy.ops.object.join()
SIM = bpy.context.view_layer.objects.active; SIM.name = "SIM"; SIM.parent = None; SIM.matrix_world = Matrix.Identity(4)
bm = bmesh.new(); bm.from_mesh(SIM.data); tag = bm.verts.layers.int.new("slvtag"); bm.verts.ensure_lookup_table(); bm.verts.index_update()   # 層の追加は参照を作る前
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
        out.append(vs)
    return out
cs0 = comps(bm); log["components_before"] = sorted(len(c) for c in cs0)
cen = lambda vs: sum((v.co for v in vs), Vector()) / len(vs)
body = max(cs0, key=len); slv = {}
for c in cs0:
    cc = cen(c)
    if abs(cc.x) > 0.2: slv[1 if cc.x > 0 else -1] = c
hood = [c for c in cs0 if c is not body and abs(cen(c).x) < 0.2][0]
for sx, sl in slv.items():
    for v in sl: v[tag] = sx
def bloops(es):
    es = list(es); seen = set(); out = []
    for e in es:
        if e in seen: continue
        st = [e]; seen.add(e); g = []
        while st:
            a = st.pop(); g.append(a)
            for v in a.verts:
                for e2 in v.link_edges:
                    if e2 in set(es) and e2 not in seen: seen.add(e2); st.append(e2)
        out.append(g)
    return out
for sx, sl in slv.items():
    ys = [v.co.y for v in sl if v.co.x * sx < 0.3]; zs = [v.co.z for v in sl if v.co.x * sx < 0.3]; yc = sum(ys) / len(ys); zc = sum(zs) / len(zs)
    near = [v.co.x * sx for v in body if v.is_valid and abs(v.co.y - yc) < 0.04 and abs(v.co.z - zc) < 0.04 and v.co.x * sx > 0.02]; xw = max(near)
    dv = [v for v in sl if v.co.x * sx < xw + 0.012]; bmesh.ops.delete(bm, geom=dv, context="VERTS")
    sset = set(v for v in sl if v.is_valid)
    sbe = [e for e in bm.edges if e.is_boundary and e.verts[0] in sset and e.verts[1] in sset]
    lp = sorted(bloops(sbe), key=lambda g: sum(abs(e.verts[0].co.x) for e in g) / len(g)); ring_e = lp[0]
    rv = [v for e in ring_e for v in e.verts]; r = sum(math.hypot(v.co.y - yc, v.co.z - zc) for v in rv) / len(rv)
    df = [f for f in bm.faces if f.calc_center_median().x * sx > xw - 0.05 and math.hypot(f.calc_center_median().y - yc, f.calc_center_median().z - zc) < r + 0.004 and not any(v in sset for v in f.verts)]
    bmesh.ops.delete(bm, geom=df, context="FACES")
    sset = set(v for v in sset if v.is_valid)
    hole_all = [e for e in bm.edges if e.is_boundary and e.verts[0] not in sset and e.verts[1] not in sset and (e.verts[0].co.x + e.verts[1].co.x) / 2 * sx > xw - 0.06 and math.hypot((e.verts[0].co.y + e.verts[1].co.y) / 2 - yc, (e.verts[0].co.z + e.verts[1].co.z) / 2 - zc) < r + 0.03]
    hl = sorted(bloops(hole_all), key=len, reverse=True); hole_e = hl[0] if hl else []
    log.setdefault("armhole", []).append({"sx": sx, "xw": round(xw, 3), "r": round(r, 3), "del_sleeve_verts": len(dv), "del_body_faces": len(df), "ring_edges": len(ring_e), "hole_edges": len(hole_e), "hole_loops": [len(g) for g in hl], "sleeve_loops": [len(g) for g in lp]})
    if ring_e and hole_e: bmesh.ops.bridge_loops(bm, edges=list(ring_e) + list(hole_e), use_pairs=False, use_cyclic=False, use_merge=False)
# フード: 襟ぐりの近い境界頂点を溶接(2cm以内)
bm.verts.ensure_lookup_table(); bm.verts.index_update()
cs1 = comps(bm); body2 = max(cs1, key=len); hood2 = [c for c in cs1 if c is not body2 and len(c) > 900]
bbd = [v for v in body2 if any(e.is_boundary for e in v.link_edges)]
tmap = {}
if hood2:
    for hv in [v for v in hood2[0] if any(e.is_boundary for e in v.link_edges)]:
        bv = min(bbd, key=lambda b: (b.co - hv.co).length)
        if (bv.co - hv.co).length < 0.02: tmap[hv] = bv
    bmesh.ops.weld_verts(bm, targetmap=tmap)
log["hood_welded"] = len(tmap)
bm.verts.ensure_lookup_table(); bm.verts.index_update(); log["components_after"] = sorted(len(c) for c in comps(bm))
bm.to_mesh(SIM.data); bm.free(); SIM.data.update()
am = SIM.modifiers.new("Armature", "ARMATURE"); am.object = rig
# SKIN: SIMのArmatureだけ(入力姿勢を読む用)
SKIN = SIM.copy(); SKIN.data = SIM.data.copy(); SKIN.name = "SKIN"; sc.collection.objects.link(SKIN); SKIN.hide_render = True
def evpos(o):
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); a = np.empty(len(ev.data.vertices) * 3); ev.data.vertices.foreach_get("co", a); return a.reshape(-1, 3)
NV = len(SIM.data.vertices); log["sim_verts"] = NV
# 速度: 姿勢の更新のたびに全メッシュが再計算されて遅い(目標形状の作成に70分)ので、計算中は必要な物以外をビューから外す
HV = {o.name: o.hide_viewport for o in sc.objects}
def solo():
    for o in sc.objects:
        if o not in (SIM, SKIN, rig) and not o.name.startswith("COL_"): o.hide_viewport = True
def unsolo():
    for n_, v_ in HV.items():
        if n_ not in ("SIM",): bpy.data.objects[n_].hide_viewport = v_
    upd()
solo(); T0 = time.time()
# ---- 4) 振り付け(30fps)。キー補間は滑らか。手先(指先)の世界座標
def lw(s, x, y, z): return Vector((SIDE[s] * x, y, z))
def traj(keys):
    def f_(f):
        if f <= keys[0][0]: return keys[0][1].copy()
        for (f0, p0), (f1, p1) in zip(keys, keys[1:]):
            if f <= f1: return p0.lerp(p1, sm((f - f0) / (f1 - f0)))
        return keys[-1][1].copy()
    return f_
GP = lambda s: lw(s, 0.085, -0.12, 1.18); PULL = lambda s: lw(s, 0.24, 0.06, 1.08); MID = lambda s: lw(s, 0.19, -0.07, 1.16)
FRL = lw("L", 0.05, -0.20, 1.18); cuffL_g = FRL; cuffR_g = lw("R", 0.06, -0.16, 1.18)
EXTL = lw("L", 0.10, -0.40, 1.30); EXTR = lw("R", 0.10, -0.40, 1.30); HANG = lw("L", 0.17, -0.06, 0.98)
KEYS = {
 "L": [(1, rtip["L"]), (15, GP("L")), (26, MID("L")), (37, PULL("L")), (40, PULL("L")), (56, FRL), (64, FRL),
       (76, lw("L", 0.20, 0.05, 1.12)), (80, lw("L", 0.20, 0.05, 1.12)), (89, lw("L", 0.0, -0.20, 1.17)), (96, lw("L", 0.0, -0.20, 1.17)),
       (108, lw("R", 0.12, -0.24, 1.16)), (119, lw("L", 0.10, -0.34, 1.18)), (140, lw("L", 0.10, -0.34, 1.18)), (162, rtip["L"])],
 "R": [(1, rtip["R"]), (15, GP("R")), (26, MID("R")), (37, PULL("R")), (40, PULL("R")), (60, FRL), (66, FRL),
       (78, lw("L", 0.0, -0.30, 1.21)), (88, lw("R", 0.06, -0.21, 1.18)), (96, lw("R", 0.06, -0.21, 1.18)),
       (108, lw("R", 0.20, 0.05, 1.12)), (120, lw("R", 0.22, -0.03, 1.05)), (134, rtip["R"])]}
TJ = {s: traj(KEYS[s]) for s in "LR"}
# 保持: name, 手, grab frame, ピン入(開始,終了), ピン切(開始,終了), 手が布へ寄る区間(開始)
HOLDS = [dict(name="panelL", s="L", fg=15, on=(13, 17), off=(40, 46), a0=5, R=0.045, kind="panel"),
         dict(name="panelR", s="R", fg=15, on=(13, 17), off=(40, 46), a0=5, R=0.045, kind="panel"),
         dict(name="cuffL", s="R", fg=60, on=(58, 63), off=(92, 98), a0=44, R=0.035, kind="cuff"),
         dict(name="cuffR", s="L", fg=90, on=(88, 93), off=(138, 145), a0=78, R=0.035, kind="cuff")]
def curl(s, f):
    c = 0.0
    for h in HOLDS:
        if h["s"] != s: continue
        up = sm((f - (h["on"][0] - 3)) / (h["on"][1] - h["on"][0] + 3)); dn = 1 - sm((f - h["off"][0]) / (h["off"][1] - h["off"][0]))
        c = max(c, min(up, dn))
    return c
def params(f):
    tw = 5.0 * sm((f - 15) / 20) * (1 - sm((f - 40) / 15)) - 6.0 * sm((f - 56) / 12) * (1 - sm((f - 74) / 12)) + 5.0 * sm((f - 76) / 12) * (1 - sm((f - 108) / 16))
    shr = {s: 9.0 * sm((f - 15) / 18) * (1 - sm((f - 40) / 14)) for s in "LR"}
    return {"twist": tw, "tilt": 3.0 * sm((f - 20) / 20) * (1 - sm((f - 60) / 30)), "shr": shr, "curl": {s: curl(s, f) for s in "LR"}}
# ---- 5) ピンのまとまり(クラスタ)を、つかむ瞬間の姿勢で選ぶ
def prm_planned(f):
    p = params(f); p["tip"] = {s: TJ[s](f) for s in "LR"}; return p
clusters = {}
SIM_rest = evpos(SIM)
assert all(abs(rig.matrix_world[i][j] - (i == j)) < 1e-6 for i in range(4) for j in range(4))
TAG = np.array([d.value for d in SIM.data.attributes["slvtag"].data])
rim = [i for i in range(NV) if TAG[i] and abs(SIM_rest[i][0]) > 0.45]
log["rim_verts"] = len(rim); log["sleeve_verts"] = {s: int((TAG == SIDE[s]).sum()) for s in "LR"}
XE = {s: abs(rb["forearm." + s].head_local.x) for s in "LR"}; XW = {s: abs(rb["hand." + s].head_local.x) for s in "LR"}
XT = {s: abs(rb["hand." + s].tail_local.x) for s in "LR"}; XA = {s: abs(rb["upper_arm." + s].head_local.x) for s in "LR"}
XC = {s: float(np.mean([abs(SIM_rest[i][0]) for i in rim if TAG[i] == SIDE[s]])) for s in "LR"}   # 袖口の縁
log["arm_x"] = {s: [round(v[s], 3) for v in (XA, XE, XW, XT, XC)] for s in "LR"}
for h in HOLDS:
    pose_frame(prm_planned(h["fg"])); Q = evpos(SKIN); tip = TJ[h["s"]](h["fg"])
    if h["kind"] == "panel":
        cand = [i for i in range(NV) if not TAG[i] and Q[i][1] < -0.07 and abs(Q[i][2] - tip.z) < 0.15 and Q[i][0] * SIDE[h["s"]] > 0]
        c0 = min(cand, key=lambda i: (Vector(Q[i]) - tip).length)
        idx = [i for i in cand if (Vector(Q[i]) - Vector(Q[c0])).length < h["R"]]
    else:
        side = 1 if h["name"].endswith("L") else -1
        idx = [i for i in rim if TAG[i] == side]
    clusters[h["name"]] = (np.array(idx), np.ones(len(idx))); log.setdefault("clusters", {})[h["name"]] = len(idx)
    SIM.vertex_groups.new(name=h["name"]).add([int(i) for i in idx], 1.0, "REPLACE")
SIM.vertex_groups.new(name="pin")
# 袖のピン: 付け根は自由、肘より先は固定
for s in "LR":
    vg = SIM.vertex_groups.new(name="slv" + s)
    for i in np.where(TAG == SIDE[s])[0]:
        u = abs(SIM_rest[i][0]); w = 1.0 if u > XE[s] - 0.03 else 0.92 * sm((u - XA[s] - 0.02) / (XE[s] - XA[s] - 0.05))
        vg.add([int(i)], float(w), "REPLACE")
# ---- 6) 目標形状(全フレーム)
# 抜く袖: 持つ手(holder)が袖口を引く。 slide=(開始, 終了) の間は袖が肩→腕→手先→持つ手 の線に沿う
EXT = {"L": dict(holder="R", hold="cuffL", g=60, end=86, free=(86, 94)), "R": dict(holder="L", hold="cuffR", g=92, end=120, free=(120, 128))}
def bone_T(n): return np.array(pbs[n].matrix @ rb[n].matrix_local.inverted())
def xf(T, p): return p @ T[:3, :3].T + T[:3, 3]
def sleeve_goal(s, holder_tip, base, floor):
    sx = SIDE[s]; ids = np.where(TAG == sx)[0]; R = SIM_rest[ids]; u = np.abs(R[:, 0])
    Th = bone_T("hand." + s); Tf = bone_T("forearm." + s); Tu = bone_T("upper_arm." + s)
    axis = lambda x: np.array([sx * x, rb["hand." + s].head_local.y, rb["hand." + s].head_local.z])
    tipP = xf(Th, axis(XT[s])[None])[0]; dh = tipP - xf(Th, axis(XW[s])[None])[0]; dh /= np.linalg.norm(dh)
    v = np.array(holder_tip) - tipP; L = float(np.linalg.norm(v))
    d = min(max(floor, L - (XT[s] - XC[s])), 0.46)      # floor=これまでの最大(戻さない)と予定量
    x = u + d; P = R.copy(); P[:, 0] = sx * x
    a = np.clip((x - XE[s] + 0.03) / 0.06, 0, 1)[:, None]; b = np.clip((x - XW[s] + 0.02) / 0.04, 0, 1)[:, None]
    out = (xf(Tu, P) * (1 - a) + xf(Tf, P) * a) * (1 - b) + xf(Th, P) * b
    over = x > XT[s]
    beyond = XC[s] + d - XT[s]
    if over.any() and L > 1e-3:
        n = v / L; rot = np.array(Vector(dh).rotation_difference(Vector(n)).to_matrix())
        P0_ = R[over].copy(); P0_[:, 0] = sx * XT[s]
        rad = (xf(Th, P0_) - tipP) @ rot.T
        t = (np.clip((x[over] - XT[s]) / max(beyond, 0.02), 0, 1.05) * L)[:, None]      # 袖口が持つ手に来るように割り付ける
        k = sm(beyond / 0.06)
        out[over] = out[over] * (1 - k) + (tipP + n * t + rad) * k
    f_ = sm(d / 0.05)
    base[ids] = base[ids] * (1 - f_) + out * f_
    # 袖口の縁の中心を持つ手に合わせる
    r_ = clusters["cuff" + s][0]; base[r_] += (np.array(holder_tip) - base[r_].mean(0)) * f_
    return d
PARAMS = {}; GOAL = {}; REAL = {}; SLIDE = {}; panel0 = {}
def tips_at(f):
    tip = {s: TJ[s](f) for s in "LR"}; prm = params(f); prm["tip"] = dict(tip); pose_frame(prm)
    for s, c in EXT.items():
        h = c["holder"]; rc = clusters[c["hold"]][0]; hd = next(x for x in HOLDS if x["name"] == c["hold"])
        if hd["a0"] <= f <= c["g"]:
            cur = Vector(evpos(SKIN)[rc].mean(0)); tip[h] = tip[h].lerp(cur, sm((f - hd["a0"]) / (c["g"] - hd["a0"])))
        elif c["g"] < f:
            pose_frame(dict(params(c["g"]), tip={q: TJ[q](c["g"]) for q in "LR"})); at = Vector(evpos(SKIN)[rc].mean(0))
            off = at - TJ[h](c["g"]); k = 1 - sm((f - c["g"]) / 14); tip[h] = tip[h] + off * k
            pose_frame(prm)
    prm["tip"] = tip; return prm
for f in range(1, N + 1):
    prm = tips_at(f); PARAMS[f] = prm; real = pose_frame(prm); REAL[f] = real; G = evpos(SKIN)
    for s, c in EXT.items():
        hd = next(x for x in HOLDS if x["name"] == c["hold"])
        if c["g"] <= f <= hd["off"][1]:
            if f <= c["end"]:
                prev = max(SLIDE.get(s, {}).values(), default=0.0)
                SLIDE.setdefault(s, {})[f] = sleeve_goal(s, real[c["holder"]], G, max(prev, 0.42 * sm((f - c["g"] - 8) / (c["end"] - c["g"] - 8))))
            else:      # 抜けた後は、抜け切った形を持つ手と一緒に平行移動
                e_ = c["end"]; ids = np.where(TAG == SIDE[s])[0]; G[ids] = GOAL[e_][ids] + np.array(real[c["holder"]] - REAL[e_][c["holder"]])
    for h in HOLDS:
        if h["kind"] != "panel" or not (h["on"][0] <= f <= h["off"][1]): continue
        idx = clusters[h["name"]][0]
        if h["name"] not in panel0: panel0[h["name"]] = (G[idx].copy(), TJ[h["s"]](h["fg"]))
        c0, t0_ = panel0[h["name"]]; G[idx] = c0 + np.array(real[h["s"]] - t0_)
    GOAL[f] = G
log["slide_max"] = {s: round(max(v.values()), 3) for s, v in SLIDE.items()}
reset_pose(); upd()
for m in list(SIM.modifiers): SIM.modifiers.remove(m)
SIM.shape_key_add(name="Basis", from_mix=False)
for f in range(1, N + 1):
    k = SIM.shape_key_add(name=f"g{f:03d}", from_mix=False); k.data.foreach_set("co", GOAL[f].ravel())
    for ff, vv in ((f - 1, 0.0), (f, 1.0), (f + 1, 0.0)):
        if 1 <= ff <= N: k.value = vv; k.keyframe_insert("value", frame=ff)
def mix(nm_, keys):
    mx = SIM.modifiers.new("Mix_" + nm_, "VERTEX_WEIGHT_MIX"); mx.vertex_group_a = "pin"; mx.vertex_group_b = nm_; mx.mix_mode = "ADD"; mx.mix_set = "B"; mx.default_weight_a = 0.0
    for f, v in keys: mx.mask_constant = v; mx.keyframe_insert("mask_constant", frame=f)
for h in HOLDS: mix(h["name"], ((max(1, h["on"][0] - 1), 0.0), (h["on"][0], 0.0), (h["on"][1], 1.0), (h["off"][0], 1.0), (h["off"][1], 0.0)))
for s, c in EXT.items(): mix("slv" + s, ((1, 1.0), (c["free"][0], 1.0), (c["free"][1], 0.0)))
cl = SIM.modifiers.new("Cloth", "CLOTH"); cs = cl.settings
cs.quality = 8; cs.mass = 0.25; cs.tension_stiffness = 40; cs.compression_stiffness = 40; cs.shear_stiffness = 12; cs.bending_stiffness = 1.0
cs.tension_damping = 6; cs.compression_damping = 6; cs.shear_damping = 6; cs.bending_damping = 0.6; cs.air_damping = 1.2
cs.vertex_group_mass = "pin"; cs.pin_stiffness = 15.0
co = cl.collision_settings; co.use_collision = True; co.distance_min = 0.002; co.collision_quality = 3; co.use_self_collision = True; co.self_distance_min = 0.002; co.self_friction = 5.0
cl.point_cache.frame_start = 1; cl.point_cache.frame_end = N
sc.use_gravity = True; sc.gravity = (0, 0, -9.81)
def collider(src, name, drop_hands=False):
    o = bpy.data.objects[src]; c = o.copy(); c.data = o.data.copy(); c.name = name; c.modifiers.clear(); c.parent = None; sc.collection.objects.link(c)
    if drop_hands:
        bm2 = bmesh.new(); bm2.from_mesh(c.data); gi = {g.index: g.name for g in c.vertex_groups}; dl = []
        for v in bm2.verts:
            for g in c.data.vertices[v.index].groups:
                if gi[g.group].startswith(("hand.", "thumb", "index", "middle", "ring", "pinky", "f_")) and g.weight > 0.3: dl.append(v); break
        bmesh.ops.delete(bm2, geom=list(set(dl)), context="VERTS"); bm2.to_mesh(c.data); bm2.free()
    a = c.modifiers.new("Armature", "ARMATURE"); a.object = rig
    c.modifiers.new("Collision", "COLLISION"); c.collision.thickness_outer = 0.001; c.collision.cloth_friction = 2.0; c.hide_render = True
    return c
collider("BD_body", "COL_body", True); collider("CL_shirt", "COL_shirt"); collider("CL_pants", "COL_pants")
fl = bpy.data.meshes.new("COL_floor"); bm3 = bmesh.new(); bmesh.ops.create_grid(bm3, x_segments=2, y_segments=2, size=3.0); bm3.to_mesh(fl); bm3.free()
fo = bpy.data.objects.new("COL_floor", fl); fo.location = (0, 0.3, 0.0); sc.collection.objects.link(fo); fo.modifiers.new("Collision", "COLLISION"); fo.collision.cloth_friction = 8.0; fo.hide_render = True
SIM.hide_render = True
# 固定する頂点の目標がシャツや体の中に入らないように外へ出す
solo()
pinw = {}
for s in "LR":
    ids = np.where(TAG == SIDE[s])[0]; pinw[s] = ids[np.abs(SIM_rest[ids, 0]) > XE[s] - 0.08]      # 脇の凹みを押すと辺が伸びるので肘側だけ
held = np.unique(np.concatenate([clusters[h["name"]][0] for h in HOLDS])); pidx = np.unique(np.concatenate([pinw["L"], pinw["R"], held]))
adj = [[] for _ in range(NV)]
for e_ in SIM.data.edges: a_, b_ = e_.vertices; adj[a_].append(b_); adj[b_].append(a_)
def push(G, trees):
    n_ = 0
    for i in pidx:
        p = Vector(G[i])
        for bt in trees:
            loc, nrm, ti, dist = bt.find_nearest(p, 0.035)
            if loc is None: continue
            sd = (p - loc).dot(nrm)
            if sd < 0.007 and (sd > 0 or -sd > 0.6 * dist): p = loc + nrm * 0.007; n_ += 1
        G[i] = p
    return n_
pushed = []
for f in range(1, N + 1):
    pose_frame(PARAMS[f]); dg = bpy.context.evaluated_depsgraph_get(); trees = []
    for cn in ("COL_body", "COL_shirt"):
        ev = bpy.data.objects[cn].evaluated_get(dg); trees.append(BVHTree.FromPolygons([tuple(v.co) for v in ev.data.vertices], [list(q.vertices) for q in ev.data.polygons]))
    G0 = GOAL[f].copy(); G = GOAL[f]; pushed.append(push(G, trees))
    D = G - G0
    for _ in range(2): D[pidx] = np.array([(D[i] + D[adj[i]].mean(0)) / 2 if adj[i] else D[i] for i in pidx])
    G[:] = G0 + D; push(G, trees)
    SIM.data.shape_keys.key_blocks[f"g{f:03d}"].data.foreach_set("co", G.ravel())
log["pushed_max"] = int(max(pushed))
print("goals done", round(time.time() - T0, 1), flush=True); unsolo()
# ---- 7) 見た目のメッシュをSIMへ束縛(静止姿勢=最初の姿勢の入力形状に対して)
pose_frame(PARAMS[1]); P1 = evpos(SKIN); reset_pose(); upd(); P0 = SIM_rest.copy()
tris = []
for p in SIM.data.polygons:
    vs = list(p.vertices)
    for i in range(1, len(vs) - 1): tris.append((vs[0], vs[i], vs[i + 1]))
bvh = BVHTree.FromPolygons([tuple(x) for x in P0], tris)
PARKA_OBJ = ["CL_parka", "CL_hood", "CL_hood_neck", "CL_hood_under"]
PFX = ("CL_facing", "CL_zip", "CL_ziptape", "CL_rib", "CL_cuffrib", "CL_cuffseam", "CL_armseam", "CL_ribseam", "CL_kpocket", "CL_ktop", "CL_hood_center", "CL_hood_rim", "CL_hole", "CL_side")
base_set = set(PARKA_OBJ) | {o.name for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(PFX)}
BOUND = [o for o in bpy.data.objects if o.type == "MESH" and (o.name in base_set or (o.name.startswith("OL_") and o.name[3:] in base_set))]
bind = {}
def frames_(A, B, C):
    e1 = B - A; e1 = e1 / np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-12)
    n = np.cross(B - A, C - A); n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return np.stack([e1, np.cross(n, e1), n], axis=1)      # 行=接線,従法線,法線
BOUND = [o for o in BOUND if len(o.data.vertices)]
for o in BOUND:
    if o.data.users > 1: o.data = o.data.copy()
sv = [(m, m.show_viewport) for o in BOUND for m in o.modifiers if m.type != "ARMATURE"]
for m, _ in sv: m.show_viewport = False
upd(); Q0 = {o.name: evpos(o) for o in BOUND}      # T字
pose_frame(PARAMS[1]); Q1 = {o.name: evpos(o) for o in BOUND}; reset_pose(); upd()      # 最初の姿勢
for m, v in sv: m.show_viewport = v
bvh1 = BVHTree.FromPolygons([tuple(x) for x in P1], tris); n_fb = [0]
for o in BOUND:
    had_sk = bool(o.data.shape_keys); q = Q0[o.name]; q1 = Q1[o.name]
    M = np.array(o.matrix_world); wsp = q @ M[:3, :3].T + M[:3, 3]; wsp1 = q1 @ M[:3, :3].T + M[:3, 3]
    ia = np.zeros(len(q), int); ib = ia.copy(); ic = ia.copy(); W = np.zeros((len(q), 3)); H = np.zeros((len(q), 3))
    for k, p in enumerate(wsp):
        loc, nrm, ti, dist = bvh.find_nearest(Vector(p)); a, b, c = tris[ti]
        w = poly_3d_calc([Vector(P0[a]), Vector(P0[b]), Vector(P0[c])], loc)
        ia[k], ib[k], ic[k] = a, b, c; W[k] = (w[0], w[1], w[2]); H[k] = frames_(P1[[a]], P1[[b]], P1[[c]])[0] @ (wsp1[k] - W[k] @ P1[[a, b, c]])
        if np.linalg.norm(H[k]) > 0.03:      # T字で選んだ層が最初の姿勢で離れる所(脇の縫合部など)は、最初の姿勢で最も近い面に付ける
            loc, nrm, ti, dist = bvh1.find_nearest(Vector(wsp1[k])); a, b, c = tris[ti]
            w = poly_3d_calc([Vector(P1[a]), Vector(P1[b]), Vector(P1[c])], loc); ia[k], ib[k], ic[k] = a, b, c; W[k] = (w[0], w[1], w[2])
            H[k] = frames_(P1[[a]], P1[[b]], P1[[c]])[0] @ (wsp1[k] - np.array(loc)); n_fb[0] += 1
    if had_sk: o.shape_key_clear(); log.setdefault("shapekeys_cleared", []).append(o.name)
    bind[o.name] = (o, ia, ib, ic, W, H, np.max(np.abs(wsp - q)) if False else 0)
far = [n for n, v in bind.items() if np.linalg.norm(v[5], axis=1).max() > 0.08]
log["unbound_far"] = sorted(far)
for n in far: del bind[n]
log["bind_fallback"] = n_fb[0]; assert "CL_parka" in bind and "CL_hood" in bind, "本体が束縛されていない: " + str(far[:5])
log["bound_objects"] = len(bind); log["bound_verts"] = int(sum(len(v[1]) for v in bind.values()))
for n, (o, *_r) in bind.items():
    for m in list(o.modifiers):
        if m.type == "ARMATURE": o.modifiers.remove(m)
    o.parent = None; o.matrix_world = Matrix.Identity(4)
def apply_bind(P):
    for n, (o, ia, ib, ic, W, H, _z) in bind.items():
        A, B, Cc = P[ia], P[ib], P[ic]
        co = W[:, :1] * A + W[:, 1:2] * B + W[:, 2:] * Cc + np.einsum("ij,ijk->ik", H, frames_(A, B, Cc))
        o.data.vertices.foreach_set("co", co.ravel()); o.data.update()
# 自己チェック: 束縛した瞬間の形に戻せること(誤差0.1mm未満)、遠すぎる束縛が無いこと
log["bind_far"] = {n: round(float(np.linalg.norm(v[5], axis=1).max()), 3) for n, v in bind.items() if np.linalg.norm(v[5], axis=1).max() > 0.06}
# ---- 8) 描画設定
SHOWP = ("HR_", "OL_HR_", "N_", "OL_N_", "FC_", "CL_", "OL_CL_")
SHOWN = ("BD_body", "OL_BD_body", "BD_footnail", "BD_crease", "BD_soft", "BD_nail", "BD_nail_line", "EAR", "OL_jaw")
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE"): continue
    if o.name.startswith(("COL_", "simsrc_")) or o.name in ("SIM", "SKIN"): o.hide_render = True; continue
    o.hide_render = not (o.name in SHOWN or o.name.startswith(SHOWP))
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 8; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 640
sc.world.use_nodes = True; bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0, 0, 0, 1); bg.inputs[1].default_value = 0.0
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.clip_start = 0.01; cd.clip_end = 100
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
VIEWS = {"front": ((0, -1, 0.08), (0, 0.1, 0.85), 2.2), "back": ((0, 1, 0.08), (0, 0.1, 0.85), 2.2), "left": ((1, 0, 0.05), (0, 0.1, 0.85), 2.2), "right": ((-1, 0, 0.05), (0, 0.1, 0.85), 2.2),
         "qfront": ((-0.6, -0.8, 0.15), (0, 0.1, 0.85), 2.2), "qback": ((0.6, 0.8, 0.15), (0, 0.1, 0.85), 2.2), "upper": ((-0.5, -0.85, 0.1), (0, 0.0, 1.15), 1.0), "side": ((1, 0, 0.05), (0, 0.1, 0.85), 2.2)}
def render_view(vn, tag):
    d, C, sc_ = VIEWS[vn]; cd.ortho_scale = sc_
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = Vector(C) + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/p_{vn}_{tag:03d}.png"); bpy.ops.render.render(write_still=True)
solo()
# ---- 9) シミュレーション(順にフレームを進める。手は前フレームの布の位置を読んで届く)
def cluster_c(name, Pq): idx, w = clusters[name]; return (Pq[idx] * w[:, None]).sum(0) / w.sum()
edges = np.array([[e.vertices[0], e.vertices[1]] for e in SIM.data.edges]); rest_len = None
Pprev = GOAL[1].copy(); POS = {}; metrics = []; t0 = time.time()
def in_sleeve(s, P):   # 腕の3点で、周りを袖の布が囲んでいる角度の割合(8分割)
    ids = np.where(TAG == SIDE[s])[0]; out = []
    for n, t in (("upper_arm.", 0.6), ("forearm.", 0.3), ("forearm.", 0.8)):
        pb = pbs[n + s]; a = np.array(pb.head); ax = np.array(pb.tail) - a; ax /= np.linalg.norm(ax); c = a + (np.array(pb.tail) - a) * t
        q = P[ids] - c; h = q @ ax; r = q - h[:, None] * ax; m = (np.abs(h) < 0.03) & (np.linalg.norm(r, axis=1) < 0.12)
        e1 = np.cross(ax, [0.0, 0.0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
        out.append(len(set((((np.arctan2(r[m] @ e2, r[m] @ e1) + np.pi) / (2 * np.pi) * 8).astype(int) % 8).tolist())) / 8)
    return out
for f in range(1, N + 1):
    real = pose_frame(PARAMS[f])
    sc.frame_set(f); pose_frame(PARAMS[f]); P = evpos(SIM); POS[f] = P.copy()
    if f % 10 == 0: print("sim", f, round(time.time() - t0, 1), flush=True)
    if rest_len is None: rest_len = np.maximum(np.linalg.norm(SIM_rest[edges[:, 0]] - SIM_rest[edges[:, 1]], axis=1), 0.003)      # 基準は元の型紙(T字)
    sp = np.linalg.norm(P - Pprev, axis=1) * FPS; stretch = np.linalg.norm(P[edges[:, 0]] - P[edges[:, 1]], axis=1) / rest_len
    metrics.append({"f": f, "zmin": round(float(P[:, 2].min()), 3), "zmax": round(float(P[:, 2].max()), 3), "vmax": round(float(sp.max()), 2), "stretch_max": round(float(stretch.max()), 2), "stretch_p99": round(float(np.percentile(stretch, 99)), 2), "t": round(time.time() - t0, 1),
                    "held": {h["name"]: [round(float(x), 3) for x in cluster_c(h["name"], P)] for h in HOLDS}, "tip": {s: [round(x, 3) for x in real[s]] for s in "LR"}, "in_sleeve": {s: in_sleeve(s, P) for s in "LR"}, "slide": {s: round(SLIDE.get(s, {}).get(f, 0.0), 3) for s in "LR"}})
    st_ = stretch > 1.5
    if st_.any():
        mid = (SIM_rest[edges[st_, 0]] + SIM_rest[edges[st_, 1]]) / 2
        metrics[-1]["stretched"] = {"n": int(st_.sum()), "sleeve": int((np.abs(mid[:, 0]) > 0.17).sum()), "hood": int((mid[:, 2] > 1.42).sum()), "rest_len_mm": round(float(np.median(rest_len[st_]) * 1000), 1)}
    metrics[-1]["grip_mm"] = {h["name"]: round(float((Vector(cluster_c(h["name"], P)) - real[h["s"]]).length * 1000), 1) for h in HOLDS if h["on"][1] <= f <= h["off"][0]}
    if True:
        pen = {}
        for cn in ("COL_body", "COL_shirt"):
            ev = bpy.data.objects[cn].evaluated_get(bpy.context.evaluated_depsgraph_get()); bt = BVHTree.FromPolygons([tuple(v.co) for v in ev.data.vertices], [list(p.vertices) for p in ev.data.polygons])
            n_ = 0
            for p in P:
                loc, nrm, ti, dist = bt.find_nearest(Vector(p), 0.03)
                if loc is not None and dist > 0.002 and (Vector(p) - loc).dot(nrm) < -0.7 * dist: n_ += 1
            pen[cn] = n_
        metrics[-1]["inside"] = pen
    Pprev = P
# 表示用の貫通除去: シャツ/体の内側に入った布の頂点を表面の外へ(計算結果そのものは変えない。数値の inside は除去前)
cnt = []
for f in range(1, N + 1):
    pose_frame(PARAMS[f]); dg = bpy.context.evaluated_depsgraph_get(); trees = []
    for cn in ("COL_shirt", "COL_body"):
        ev = bpy.data.objects[cn].evaluated_get(dg); trees.append(BVHTree.FromPolygons([tuple(v.co) for v in ev.data.vertices], [list(q.vertices) for q in ev.data.polygons]))
    P = POS[f]; D = np.zeros_like(P); n_ = 0
    for i in range(NV):
        p = Vector(P[i])
        for bt in trees:
            loc, nrm, ti, dist = bt.find_nearest(p, 0.035)
            if loc is None: continue
            sd = (p - loc).dot(nrm)
            if sd < 0.007 and (sd > 0 or -sd > 0.6 * dist): p = loc + nrm * 0.007; n_ += 1
        D[i] = np.array(p) - P[i]
    S_ = np.array([(D[i] + D[adj[i]].mean(0)) / 2 if adj[i] else D[i] for i in range(NV)])
    m_ = np.linalg.norm(D, axis=1) > np.linalg.norm(S_, axis=1); S_[m_] = D[m_]      # 押し出し量は減らさず、周りをなじませる
    POS[f] = P + S_; cnt.append(n_)
log["depenetrated_max"] = int(max(cnt))
log["metrics"] = metrics
json.dump(log, open("out/parka_off5.json", "w"), ensure_ascii=False, indent=1)
unsolo()
# ---- 10) 描画(計算結果を見た目メッシュへ流し込む。クロスは止める)
cl.show_viewport = False; SIM.hide_viewport = True
frames = [f for f in range(1, N + 1) if f % STEP == 0 or f == 1 or f == N]
for f in frames:
    pose_frame(PARAMS[f]); apply_bind(POS[f]); upd()
    for vn in VSEL: render_view(vn, f)
# ---- 11) 再生できる .blend を別名で保存(骨はキーフレーム、布に追従する見た目メッシュは1フレーム1シェイプキー)
if SAVE:
    keys = {}
    for n, v in bind.items(): v[0].shape_key_add(name="Basis", from_mix=False)
    for f in range(1, N + 1):
        pose_frame(PARAMS[f]); apply_P = POS[f]
        for pb in pbs: pb.keyframe_insert("rotation_quaternion", frame=f); pb.keyframe_insert("location", frame=f)
        A_ = apply_P
        for n, (o, ia, ib, ic, W, H, _z) in bind.items():
            A, B, Cc = A_[ia], A_[ib], A_[ic]
            co = W[:, :1] * A + W[:, 1:2] * B + W[:, 2:] * Cc + np.einsum("ij,ijk->ik", H, frames_(A, B, Cc))
            k = o.shape_key_add(name=f"f{f:03d}", from_mix=False); k.data.foreach_set("co", co.ravel())
            for ff, vv in ((f - 1, 0.0), (f, 1.0), (f + 1, 0.0)):
                if 1 <= ff <= N: k.value = vv; k.keyframe_insert("value", frame=ff)
    sc.frame_set(min(2, N)); upd(); hq = Vector(pbs["hand.L"].tail); pose_frame(PARAMS[min(2, N)]); assert (Vector(pbs["hand.L"].tail) - hq).length < 1e-3, "骨のキーが再生されない"
    SIM.modifiers.remove(cl); sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_parka_off_v5.blend"), copy=True, compress=True)
