# walk.blend に「何も持たない手の軽い握り」と基本の表情シェイプキーを足して out/walk.blend に保存し、確認画像を描画する。
# walk.py で walk.blend を作り直したら、続けてこれを流す。顔は -y が前、L = +x。
import bpy, os, math, numpy as np
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
os.makedirs("out", exist_ok=True); HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "pose_fist2.py"), encoding="utf-8").read())
JAW_RGB = (249, 235, 227)                                     # 明るい面の肌の色(描画した画素から)
RELAX = 0.30                                                  # 0=開く、1=握りこぶし
SRC = bpy.data.filepath
sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]; O = bpy.data.objects
def use(a):
    rig.animation_data.action = a
    if a: rig.animation_data.action_slot = a.slots[0]
def rest():
    use(None)
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()
FINGERS = [f"{n}{i}.{s}" for n in ("index", "middle", "ring", "pinky", "thumb") for i in (1, 2, 3) for s in "LR"]
O["N_eyes"].hide_render = O["N_eyes"].hide_viewport = True   # 旧い目の板。表示するとまぶたの手前に出る
PADS = [o for o in bpy.data.objects if o.name.replace("OL_", "").startswith("CL_gl_pad")]   # メガネの鼻当てと支え。鼻の穴に見えるので描かない
assert len(PADS) >= 4, [o.name for o in PADS]
for o in PADS: o.hide_render = o.hide_viewport = True
print("PADS", [o.name for o in PADS], flush=True)
FACES_ONLY = os.environ.get("FRAMES") == "faces"
# ---------- 手: 歩きの2アクションに、指の固定キーを打つ ----------
for name in ("walk_move", "walk_loop"):
    rest(); a = bpy.data.actions[name]; use(a); sc.frame_set(1)
    for s in "LR": fist(rig, s, RELAX)
    for b in FINGERS:
        pb = rig.pose.bones[b]; pb.keyframe_insert("rotation_quaternion", frame=1, group=b); pb.keyframe_insert("location", frame=1, group=b)
    n = sum(any(f'"{b}"' in fc.data_path for b in FINGERS) for fc in a.layers[0].strips[0].channelbags[0].fcurves)
    assert n == len(FINGERS) * 7, (name, n)
rest()
# ---------- 表情 ----------
hd = O["N_head"]; me = hd.data; KB = me.shape_keys.key_blocks
def arr(kb): return np.array([d.co[:] for d in kb.data])
B0 = arr(KB["Basis"]); BLINK = arr(KB["まばたき"]) - B0
OPEN = arr(KB["open"]) - B0; OH = arr(KB["お"]) - B0
def sm(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
MZ, MW = 1.4971, 0.0105
# 目の外形(face_edit.py と同じ求め方)
eco = np.array([v.co[:] for v in O["N_eyes"].data.vertices]); EYE = {}
for side, sx in (("L", 1), ("R", -1)):
    P = eco[eco[:, 0] * sx > 0]; x0, x1 = P[:, 0].min(), P[:, 0].max(); xs = np.linspace(x0, x1, 28); w = (x1 - x0) / 27
    hi = np.array([P[np.abs(P[:, 0] - x) < w, 2].max() for x in xs]); lo = np.array([P[np.abs(P[:, 0] - x) < w, 2].min() for x in xs])
    for _ in range(3): hi[1:-1] = (hi[:-2] + 2 * hi[1:-1] + hi[2:]) / 4; lo[1:-1] = (lo[:-2] + 2 * lo[1:-1] + lo[2:]) / 4
    EYE[side] = dict(xs=xs, hi=hi + 0.0006, lo=lo)
# 肌の前面を2次曲面で近似(z を動かした時の奥行きの追従)
skin = {i for p in me.polygons if p.material_index == 0 for i in p.vertices}
S = B0[[i for i in skin if B0[i, 1] < -0.05]]
Q = lambda x, z: np.array([1.0, x, z, x * x, z * z, x * z, abs(x), abs(x) ** 3])
def fit(xlo, xhi, zlo, zhi):
    m = (np.abs(S[:, 0]) >= xlo) & (np.abs(S[:, 0]) <= xhi) & (S[:, 2] >= zlo) & (S[:, 2] <= zhi); P = S[m]; assert len(P) > 30, len(P)
    X = np.array([Q((p[0]) * 30, (p[2] - 1.54) * 30) for p in P]); return np.linalg.lstsq(X, P[:, 1], rcond=None)[0]
QE = fit(0.008, 0.085, 1.520, 1.610); QM = fit(0.0, 0.035, 1.480, 1.515)
def depth(q, x0, z0, x1, z1): return float((Q(x1 * 30, (z1 - 1.54) * 30) - Q(x0 * 30, (z0 - 1.54) * 30)) @ q)
def mouth_field(c, smile):
    """c: 座標。smile>0 口角が上がる、<0 下がる。戻り値は移動量"""
    x, y, z = c
    if y > -0.04: return np.zeros(3)
    w = sm((1 - math.hypot(x / 0.028, (z - MZ) / 0.016)) / 0.6)
    if w <= 0: return np.zeros(3)
    k = min(abs(x) / MW, 1.2) ** 2
    dz = (smile * (0.0032 * k - 0.0008) if smile > 0 else -smile * (-0.0027 * k + 0.0009)) * w
    nx = x * (1 + 0.12 * max(smile, 0) * w); nz = z + dz
    return np.array((nx - x, depth(QM, x, z, nx, nz), dz))
def side_of(x): return "L" if x > 0 else "R"
def eye_info(x):
    E = EYE[side_of(x)]; xs = E["xs"]; cx = min(max(x, xs[0]), xs[-1])
    h = float(np.interp(cx, xs, E["hi"])); l = float(np.interp(cx, xs, E["lo"])); u = (cx - xs[0]) / (xs[-1] - xs[0])
    t_out = u if x > 0 else 1 - u                              # 0=目頭、1=目尻
    return h, l, u, t_out
def eye_delta(c, bl, P, upper):
    """c: 元の座標、bl: まばたきの移動量、upper: 上まぶた側か"""
    x, y, z = c
    if y > -0.05 or not np.any(np.abs(bl) > 1e-7): return np.zeros(3)
    s = side_of(x)
    if s in P.get("happy", ""):                                # ^ ^ の閉じ目: 閉じた線を上に反らせる
        h, l, u, _ = eye_info(x); line = l + 0.22 * (h - l); zb = z + bl[2]
        dz = sm(1 - max(0.0, abs(zb - line) - 0.003) / 0.010) * (0.0080 * math.sin(math.pi * u) - 0.0008)
        return bl + np.array((0, depth(QE, x, zb, x, zb + dz), dz))
    if s in P.get("wink", ""): return bl.copy()
    if "lid" in P and upper:
        _, _, _, t = eye_info(x); a, b = P["lid"]; return bl * (a + (b - a) * t)
    return np.zeros(3)
def brow_delta(c, P):
    x, y, z = c; t = max(0.0, min(1.0, (abs(x) - 0.028) / 0.040))
    a, b, arch = P.get("brow", (0, 0, 0)); dz = a + (b - a) * t + arch * math.sin(math.pi * t)
    return np.array((0, depth(QE, x, z, x, z + dz), dz))
# brow=(目頭側, 目尻側, 中央の反り) m、lid=上まぶたを閉じる割合(目頭側, 目尻側)
EXPR = {
    "微笑み": dict(brow=(0.0010, 0.0010, 0.0005), lid=(0.10, 0.10), smile=0.85),
    "笑顔": dict(brow=(0.0020, 0.0015, 0.0012), happy="LR", smile=1.0, open=0.55),
    "怒り": dict(brow=(-0.0065, 0.0018, 0.0), lid=(0.42, 0.10), smile=-0.8, open=0.10),
    "悲しみ": dict(brow=(0.0050, -0.0025, 0.0), lid=(0.10, 0.34), smile=-0.85),
    "驚き": dict(brow=(0.0060, 0.0050, 0.0015), lid=(-0.14, -0.14), oh=0.75),
    "ウインク左": dict(brow=(0.0008, 0.0008, 0.0), wink="L", smile=0.8, open=0.25),
    "ウインク右": dict(brow=(0.0008, 0.0008, 0.0), wink="R", smile=0.8, open=0.25),
}
def components(m):
    adj = [[] for _ in m.vertices]
    for e in m.edges:
        a, b = e.vertices; adj[a].append(b); adj[b].append(a)
    seen = set()
    for s in range(len(m.vertices)):
        if s in seen: continue
        comp = [s]; seen.add(s)
        for a in comp:
            for b in adj[a]:
                if b not in seen: seen.add(b); comp.append(b)
        yield comp
def add_key(o, name, co):
    kb = o.shape_key_add(name=name, from_mix=False)
    for i, d in enumerate(kb.data): d.co = Vector(co[i])
    kb.value = 0.0
    if o != hd:                                                # 顔の本体の値に連動
        fc = kb.driver_add("value"); dr = fc.driver; dr.type = "AVERAGE"; v = dr.variables.new(); v.type = "SINGLE_PROP"
        v.targets[0].id_type = "KEY"; v.targets[0].id = me.shape_keys; v.targets[0].data_path = 'key_blocks["%s"].value' % name
ol = O["OL_N_head"]; kd = KDTree(len(B0))
for i, c in enumerate(B0): kd.insert(c, i)
kd.balance()
OB = arr(ol.data.shape_keys.key_blocks["Basis"]); OMAP = [kd.find(Vector(c))[1] for c in OB]
assert max((Vector(OB[i]) - Vector(B0[j])).length for i, j in enumerate(OMAP)) < 1e-5
# ---------- 顎の線を稜線に沿って耳の手前まで延ばす(元は |x|=64mm で細く消える)。点の数は変えず、既存の口の形のキーも置き直す ----------
from mathutils.bvhtree import BVHTree
JAWP = [(0.0, 1.4642), (0.005, 1.4642), (0.01, 1.4658), (0.015, 1.4678), (0.02, 1.4702), (0.025, 1.4732), (0.03, 1.4762), (0.04, 1.4832),   # toon.py の稜線 + 耳の手前まで
        (0.05, 1.4897), (0.06, 1.4962), (0.065, 1.5007), (0.07, 1.5108), (0.0735, 1.5200), (0.0760, 1.5300), (0.0775, 1.5380)]
JX = 0.0775
dg_ = bpy.context.evaluated_depsgraph_get(); bv_ = BVHTree.FromObject(hd, dg_)
jo = O["OL_jaw"]; sp_ = jo.data.splines[0]; N_ = len(sp_.points); jkb = jo.data.shape_keys.key_blocks
old = arr(jkb["Basis"]); order = np.argsort(old[:, 0]); deltas = {k.name: arr(k) - old for k in jkb}
u_ = np.linspace(-1, 1, N_); xs_ = JX * np.sin(u_ * math.pi / 2 * 0.85) / math.sin(math.pi / 2 * 0.85)          # 端ほど点を細かく
zs_ = np.interp(np.abs(xs_), [q[0] for q in JAWP], [q[1] for q in JAWP]) + 0.0007; ys_ = []
for x_, z_ in zip(xs_, zs_):
    h_ = bv_.ray_cast(Vector((x_, -0.5, z_)), Vector((0, 1, 0)), 1.0)
    loc_ = h_[0] if h_[0] is not None else bv_.find_nearest(Vector((x_, -0.04, z_)))[0]; ys_.append(loc_.y)
pts_ = np.stack([xs_, np.array(ys_), zs_], 1)
for _ in range(12): pts_[1:-1] = (pts_[:-2] + 2 * pts_[1:-1] + pts_[2:]) / 4
new = []
for k, q in enumerate(pts_):
    loc_, nrm_, _, _ = bv_.find_nearest(Vector(q)); new.append((loc_ + nrm_ * jo.data.bevel_depth * 0.75)[:])
    sp_.points[k].radius = 0.30 + 0.65 * sm((JX - abs(xs_[k])) / 0.012)       # 耳の手前でだけ細くする
new = np.array(new)
for kb_ in jkb:
    d_ = np.stack([np.interp(new[:, 0], old[order, 0], deltas[kb_.name][order, c]) for c in range(3)], 1)
    for k, pt in enumerate(kb_.data): pt.co = Vector(new[k] + d_[k])
for k in range(N_): sp_.points[k].co = (*new[k], 1)
print("JAWLINE", N_, "end", [round(float(v), 4) for v in new[0]], [round(float(v), 4) for v in new[-1]], flush=True)
LINES = {}
for n in ("N_lines", "N_lash"):
    o = O[n]; kb = o.data.shape_keys.key_blocks; b = arr(kb["Basis"]); kind = [None] * len(b)
    for comp in components(o.data):
        z = b[comp, 2]
        if n == "N_lash": k = "upper" if z.max() > 1.55 else "lower"
        else: k = "brow" if z.min() > 1.58 else ("crease" if z.min() > 1.555 else None)
        for i in comp: kind[i] = k
    LINES[n] = (o, b, arr(kb["まばたき"]) - b, kind)
assert LINES["N_lines"][3].count("brow") == 576, LINES["N_lines"][3].count("brow")
for name, P in EXPR.items():
    mix = B0 + P.get("open", 0) * OPEN + P.get("oh", 0) * OH
    D = mix - B0
    for i in range(len(B0)):
        h, l = eye_info(B0[i, 0])[:2]
        D[i] += mouth_field(mix[i], P.get("smile", 0)) + eye_delta(B0[i], BLINK[i], P, B0[i, 2] >= (h + l) / 2)
    add_key(hd, name, B0 + D)
    add_key(ol, name, OB + D[OMAP])
    for n, (o, b, bl, kind) in LINES.items():
        co = b.copy()
        for i, k in enumerate(kind):
            if k == "brow": co[i] += brow_delta(b[i], P)
            elif k in ("upper", "lower", "crease"): co[i] += eye_delta(b[i], bl[i], P, k != "lower")
        add_key(o, name, co)
    for n in ("FC_teeth_up", "FC_teeth_low", "FC_tongue"):
        o = O[n]; kb = o.data.shape_keys.key_blocks; b = arr(kb["Basis"])
        co = b + P.get("open", 0) * (arr(kb["open"]) - b) + P.get("oh", 0) * (arr(kb["お"]) - b)
        add_key(o, name, co)
    jl = O["OL_jaw"]; kb = jl.data.shape_keys.key_blocks; b = arr(kb["Basis"])
    add_key(jl, name, b + P.get("open", 0) * (arr(kb["open"]) - b) + P.get("oh", 0) * (arr(kb["お"]) - b))
    co = B0 + D; bad = 0
    for p in me.polygons:
        if p.material_index == 2 or P.get("happy"): continue   # 閉じ目はまぶたが重なるので数えない
        i = list(p.vertices)
        n0 = np.cross(B0[i[2]] - B0[i[0]], B0[i[3]] - B0[i[1]]); n1 = np.cross(co[i[2]] - co[i[0]], co[i[3]] - co[i[1]]); bad += n0 @ n1 < 0
    print("EXPR", name, "moved", int((np.linalg.norm(D, axis=1) > 1e-5).sum()), "max_mm", round(float(np.linalg.norm(D, axis=1).max()) * 1000, 2), "flipped", int(bad), flush=True)
# ---------- 部品ごとのキー: 値 0〜1 を自由に混ぜて表情を作る(左右はキャラクターから見た向き) ----------
ZERO = np.zeros_like(B0)
for name, sx in (("左目閉じ", 1), ("右目閉じ", -1)):
    D = BLINK * ((B0[:, 0] * sx > 0)[:, None]); add_key(hd, name, B0 + D); add_key(ol, name, OB + D[OMAP])
    for n, (o, b, bl, kind) in LINES.items(): add_key(o, name, b + bl * ((b[:, 0] * sx > 0)[:, None]))
add_key(hd, "口開き", B0 + OPEN); add_key(ol, "口開き", OB + OPEN[OMAP])
for n in ("FC_teeth_up", "FC_teeth_low", "FC_tongue", "OL_jaw"):
    o = O[n]; add_key(o, "口開き", arr(o.data.shape_keys.key_blocks["open"]))
# 舌出し: 舌だけが動く。口開き 0.75 と合わせた時に、下唇の上から外へ出て長く垂れる(参考画像に合わせた長さ)
TONGUE_OPEN = 0.75
add_key(hd, "舌出し", B0 + ZERO)
o = O["FC_tongue"]; kb = o.data.shape_keys.key_blocks; b = arr(kb["Basis"]); assert len(b) == 15 * 11, len(b)
base = b + TONGUE_OPEN * (arr(kb["open"]) - b); out_ = base.copy(); MY = b[:, 1].min() - 0.0048
# 輪ごとの (前後, 高さ, 半幅, 端の持ち上げ)。j=8..7 は口の中の根元、j=6 は下唇の上、j=5..0 は外。先の3輪は半円に沿わせて丸くする
# 根元から先まで下唇の「上」を通す(下を通ると唇で途切れて見える)。幅は唇とほぼ同じ(唇の半幅 10.5mm)
TIP = {8: (0.0062, -0.0036, 0.0078, 0.0010), 7: (0.0024, -0.0030, 0.0087, 0.0014), 6: (-0.0008, -0.0043, 0.0091, 0.0017),
       5: (-0.0032, -0.0064, 0.0096, 0.0014), 4: (-0.0046, -0.0099, 0.0101, 0.0006), 3: (-0.0046, -0.0142, 0.0099, 0.0005),
       2: (-0.0043, -0.0183, 0.0079, 0.0005), 1: (-0.0041, -0.0204, 0.0049, 0.0005), 0: (-0.0040, -0.0212, 0.0018, 0.0005)}
for i in range(len(b)):
    u = (i // 11) / 14 * 2 - 1; k = i % 11
    if k not in TIP: continue
    dy, dz, hw, lift = TIP[k]
    out_[i] = (u * hw, MY + dy + 0.0008 * u * u, MZ + dz + lift * u * u)
add_key(o, "舌出し", b + (out_ - base))
# 舌短く: 舌先だけを下唇の少し下まで出す。口開き 0.5 と合わせて使う。舌出しとは同時に使わない
SHORT_OPEN = 0.5
TIP_S = {8: (0.0062, -0.0030, 0.0066, 0.0008), 7: (0.0024, -0.0022, 0.0074, 0.0010), 6: (-0.0006, -0.0030, 0.0078, 0.0012),
         5: (-0.0024, -0.0045, 0.0080, 0.0010), 4: (-0.0034, -0.0060, 0.0078, 0.0006), 3: (-0.0035, -0.0072, 0.0072, 0.0005),
         2: (-0.0034, -0.0083, 0.0058, 0.0005), 1: (-0.0033, -0.0090, 0.0037, 0.0005), 0: (-0.0032, -0.0093, 0.0013, 0.0005)}
base_s = b + SHORT_OPEN * (arr(kb["open"]) - b); out_s = base_s.copy()
for i in range(len(b)):
    u = (i // 11) / 14 * 2 - 1; k = i % 11
    if k not in TIP_S: continue
    dy, dz, hw, lift = TIP_S[k]
    out_s[i] = (u * hw, MY + dy + 0.0008 * u * u, MZ + dz + lift * u * u)
add_key(hd, "舌短く", B0 + ZERO); add_key(o, "舌短く", b + (out_s - base_s))
o = O["FC_teeth_low"]; add_key(o, "舌短く", arr(o.data.shape_keys.key_blocks["Basis"]) + np.array((0.0, 0.006, -0.004)))
add_key(o, "舌出し", arr(o.data.shape_keys.key_blocks["Basis"]) + np.array((0.0, 0.006, -0.004)))   # 下の歯は舌の脇に出るので奥へ隠す
# 舌のふちの線と中央の筋: 値0では幅0(見えない)。舌と同じ動きに幅が付く
def strip_(src, idx, w):
    P = src[idx]; c = np.array((0.0, 0.0, src[idx][:, 2].mean())); V = []
    for k in range(len(P)):
        d = P[min(k + 1, len(P) - 1)] - P[max(k - 1, 0)]; n = np.array((d[2], 0.0, -d[0])); n /= max(np.linalg.norm(n), 1e-9)
        if n @ (P[k] - c) < 0: n = -n
        q = P[k] + np.array((0.0, -0.0003, 0.0))
        V += [q - n * w * 0.3, q + n * w * 0.7]
    return np.array(V)
def ribbon(name, idx, width, mat):
    strip = lambda src, w: strip_(src, idx, w)
    zero = strip(b, 0.0); m = bpy.data.meshes.new(name)
    m.from_pydata([tuple(v) for v in zero], [], [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(idx) - 1)]); m.materials.append(mat)
    t_ = O["FC_tongue"]; r = t_.copy(); r.name = name; r.data = m
    for c_ in t_.users_collection: c_.objects.link(r)
    r.shape_key_add(name="Basis", from_mix=False)
    add_key(r, "口開き", strip(arr(kb["open"]), 0.0))
    add_key(r, "舌出し", zero + (strip(out_, width) - strip(base, 0.0)))
    add_key(r, "舌短く", zero + (strip(out_s, width) - strip(base_s, 0.0)))
    return r
edge = [0 * 11 + j for j in range(6, -1, -1)] + [i * 11 for i in range(1, 15)] + [14 * 11 + j for j in range(1, 7)]   # 線は下唇から先だけ
ribbon("FC_tongue_line", edge, 0.0006, bpy.data.materials["T_mouth_line"])
gm = bpy.data.materials["T_tongue"].copy(); gm.name = "T_tongue_groove"
em = next(n for n in gm.node_tree.nodes if n.type == "EMISSION")
assert not em.inputs["Color"].is_linked; c_ = em.inputs["Color"].default_value; em.inputs["Color"].default_value = (c_[0] * .72, c_[1] * .62, c_[2] * .64, 1)
ribbon("FC_tongue_groove", [7 * 11 + j for j in range(8, 1, -1)], 0.0004, gm)
# 舌を出し入れする途中(舌出し 0.5 前後)も下唇の上を通るように、値に合わせて自動で効く補正キー
des = out_s.copy()
for i in range(len(b)):
    if i % 11 in TIP_S: des[i][2] -= 0.0017                                  # 口開き 0.75 の下唇の位置に合わせる
def mid_key(o, delta):
    kb_ = o.shape_key_add(name="舌の途中(自動)", from_mix=False); ref = arr(o.data.shape_keys.key_blocks["Basis"])
    for i, d in enumerate(kb_.data): d.co = Vector(ref[i] + delta[i])
    kb_.value = 0.0; fc = kb_.driver_add("value"); dr = fc.driver; dr.type = "SCRIPTED"; dr.expression = "4*v*(1-v)"
    v = dr.variables.new(); v.name = "v"; v.type = "SINGLE_PROP"; v.targets[0].id_type = "KEY"; v.targets[0].id = me.shape_keys; v.targets[0].data_path = 'key_blocks["舌出し"].value'
mid_key(O["FC_tongue"], des - (base + 0.5 * (out_ - base)))
for n_, idx_, w_ in (("FC_tongue_line", edge, 0.0006), ("FC_tongue_groove", [7 * 11 + j for j in range(8, 1, -1)], 0.0004)):
    r = O[n_]; R = arr(r.data.shape_keys.key_blocks["Basis"]); Ro = arr(r.data.shape_keys.key_blocks["口開き"]); Rt = arr(r.data.shape_keys.key_blocks["舌出し"])
    mid_key(r, strip_(des, idx_, w_) - (R + TONGUE_OPEN * (Ro - R) + 0.5 * (Rt - R)))
# 視線: 瞳を白目の上で動かす。量は目の骨で決めた自然な範囲(横5mm、上4.5mm、下3.6mm)まで。下を大きくすると瞳の縁が下まぶたの下に透ける。斜めは2つを混ぜる
GAZE = {"視線上": (0.0, 0.0045), "視線下": (0.0, -0.0036), "視線左": (0.0050, 0.0), "視線右": (-0.0050, 0.0)}
for name, (dx, dz) in GAZE.items():
    add_key(hd, name, B0 + ZERO)
    for n in ("FC_iris_L", "FC_iris_R"):
        o = O[n]
        if not o.data.shape_keys: o.shape_key_add(name="Basis", from_mix=False)
        add_key(o, name, arr(o.data.shape_keys.key_blocks["Basis"]) + np.array((dx, 0.0, dz)))
PARTS = ["左目閉じ", "右目閉じ", "口開き", "舌出し", "舌短く", *GAZE]
# ---------- 横髪を流す: 頬と顎の輪郭(フェイスライン)にかぶる毛束を、根元を固定して後ろ・外へ流す。値0で元の髪型 ----------
from mathutils.bvhtree import BVHTree
HAIRKEY = "横髪を流す"; rest()
def evald(o):
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); m = ev.to_mesh()
    V = np.array([v.co[:] for v in m.vertices]); N = np.array([v.normal[:] for v in m.vertices]); F = [list(p.vertices) for p in m.polygons]; ev.to_mesh_clear(); return V, N, F
HV_, HN_, HF_ = evald(hd); HB = BVHTree.FromPolygons([Vector(v) for v in HV_], HF_)
VIEWD = [Vector((0, -1, 0)), Vector((-.6, -.8, .05)).normalized(), Vector((.6, -.8, .05)).normalized()]
SAMP = []
for p_, n_ in zip(HV_, HN_):
    if not (1.462 < p_[2] < 1.535 and abs(p_[0]) > 0.025 and p_[1] < -0.01): continue
    for d in VIEWD:
        q = Vector(p_)
        if Vector(n_) @ d > 0.1 and HB.ray_cast(q + d * 0.002, d, 1.0)[0] is None: SAMP.append((q, d))
assert len(SAMP) > 100, len(SAMP)
def hits(co, faces):
    t = BVHTree.FromPolygons([Vector(v) for v in co], faces)
    return [k for k, (q, d) in enumerate(SAMP) if t.ray_cast(q + d * 0.001, d, 1.0)[0] is not None]
SWEPT = ("HR_frame", "HR_small")                                                   # HR_volume は大きな1枚なので動かさない
SV, SF = [], []
for o in bpy.data.objects:                                                             # 動かさない髪の表面(流した毛束はこの上に乗せる)
    if o.name.startswith("HR_") and o.name not in SWEPT and o.type == "MESH" and not o.hide_render:
        V_, _, F_ = evald(o); n0 = len(SV); SV += [Vector(v) for v in V_]; SF += [[i + n0 for i in f] for f in F_]
SB = BVHTree.FromPolygons(SV, SF)
def ride(v, t):                                                                        # 外側から内向きに見て、いちばん外の髪より 2.5mm 外へ
    r = Vector((v.x, v.y - 0.0, 0.0)).normalized(); o_ = v + r * 0.045
    h = SB.ray_cast(o_, -r, 0.075)[0]
    if h is None or (h - v).dot(r) < -0.0025: return v
    return v.lerp(h + r * 0.0025, min(1.0, t * 3))
def sweep_(P, D, sx):
    zr = min(P[:, 2].max(), 1.60); out_ = P.copy()
    for k in range(len(P)):
        t = sm((zr - P[k, 2]) / max(zr - 1.50, 0.03))
        if t <= 0: continue
        v = Vector(P[k]) + Vector((sx * 0.35, 1.0, 0.0)) * (D * t)
        h, n, _, dist = HB.find_nearest(v)
        if h is not None and dist < 0.03 and (v - h) @ n < 0.002: v = h + n * 0.002     # 頭にめり込ませない
        v = ride(v, t)
        out_[k] = v[:]
    return out_
add_key(hd, HAIRKEY, B0 + ZERO)
before = set(); after = set(); MOVED = {}
for o in sorted((o for o in bpy.data.objects if o.name.startswith("HR_") and o.name != "HR_cap" and o.type == "MESH" and not o.hide_render), key=lambda o: o.name):
    if o.name not in SWEPT: continue
    assert max(abs(v) for r in (o.matrix_world - Matrix.Identity(4)) for v in r) < 1e-4, (o.name, o.matrix_world)
    m = o.data; V = np.array([v.co[:] for v in m.vertices]); co = V.copy()
    for comp in components(m):
        idx = {v: i for i, v in enumerate(comp)}; faces = [[idx[v] for v in p.vertices] for p in m.polygons if p.vertices[0] in idx]
        P = V[comp]
        if P[:, 2].min() > 1.545 or not faces: continue
        h0 = hits(P, faces)
        if len(h0) <= 2: after.update(h0); before.update(h0); continue
        sx = 1.0 if P[:, 0].mean() > 0 else -1.0; best = (len(h0), 0.0, P, h0)
        for D in (0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09):
            Q_ = sweep_(P, D, sx); h = hits(Q_, faces)
            if len(h) < best[0]: best = (len(h), D, Q_, h)
            if len(h) <= 2: break
        before.update(h0); after.update(best[3]); co[comp] = best[2]
        print("LOCK", o.name, len(comp), "hits", len(h0), "->", best[0], "D_mm", int(best[1] * 1000), flush=True)
    if np.abs(co - V).max() > 1e-5:
        if not m.shape_keys: o.shape_key_add(name="Basis", from_mix=False)
        add_key(o, HAIRKEY, co); MOVED[o.name] = float(np.linalg.norm(co - V, axis=1).max())
print("HAIR samples", len(SAMP), "covered", len(before), "->", len(after), {k: round(v * 1000) for k, v in MOVED.items()}, flush=True)
assert MOVED and len(after) < len(before) * 0.4, (len(before), len(after))
for n in MOVED:                                                # 輪郭線(別メッシュ)は、細分後の髪の移動量を近い点から写す
    o = O[n]; ol_ = O.get("OL_" + n)
    if ol_ is None: continue
    arms = [m for m in o.modifiers if m.type == "ARMATURE"]
    assert o.name in SWEPT
    for m in arms: m.show_viewport = False
    subs = [(m, m.levels) for m in o.modifiers if m.type == "SUBSURF"]                 # 輪郭線は描画の細かさで作ってあるので、同じ細かさで移動量を取る(粗いと線が表に出て黒い縞になる)
    for m, _ in subs: m.levels = m.render_levels
    E = {}
    for val in (0.0, 1.0):
        KB[HAIRKEY].value = val; me.shape_keys.update_tag(); sc.frame_set(1); E[val] = evald(o)[0]
    KB[HAIRKEY].value = 0.0
    for m in arms: m.show_viewport = True
    for m, v_ in subs: m.levels = v_
    print("OLMAP", n, "eval", len(E[0.0]), "outline", len(ol_.data.vertices), flush=True)
    d_ = E[1.0] - E[0.0]; assert np.abs(d_).max() > 1e-4, n
    if not ol_.data.shape_keys: ol_.shape_key_add(name="Basis", from_mix=False)
    ob = arr(ol_.data.shape_keys.key_blocks["Basis"])
    if len(ob) == len(E[0.0]) and np.linalg.norm(ob - E[0.0], axis=1).max() < 0.004: add_key(ol_, HAIRKEY, ob + d_)      # 同じ並びなら番号で対応(別の毛束と取り違えない)
    else:
        print("OLNEAR", n, flush=True); t = KDTree(len(E[0.0]))
        for i, c in enumerate(E[0.0]): t.insert(c, i)
        t.balance(); add_key(ol_, HAIRKEY, ob + d_[[t.find(Vector(c))[1] for c in ob]])
KB[HAIRKEY].value = 1.0; me.shape_keys.update_tag()           # 保存する状態は「流した髪」
# ---------- 横髪を流すと見える所の仕上げ: 耳の下のピンクの影のかたまりを消し、顎の線を途切れないようにする ----------
sm_ = bpy.data.materials.new("T_skin_jaw"); sm_.use_nodes = True; nt = sm_.node_tree; nt.nodes.clear()
em = nt.nodes.new("ShaderNodeEmission"); mo = nt.nodes.new("ShaderNodeOutputMaterial")
lin_ = lambda c: ((c / 255) / 12.92 if c / 255 <= 0.04045 else (((c / 255) + 0.055) / 1.055) ** 2.4)
em.inputs["Color"].default_value = (*[lin_(c) for c in JAW_RGB], 1.0); nt.links.new(em.outputs[0], mo.inputs[0])
me.materials.append(sm_); mi_ = len(me.materials) - 1; nj = 0
for pl in me.polygons:
    c = pl.center
    if pl.material_index == 0 and 1.476 < c.z < 1.516 and -0.050 < c.y < 0.008 and abs(c.x) > 0.030: pl.material_index = mi_; nj += 1
assert nj > 10, nj
print("JAWSKIN", nj, flush=True)
use(bpy.data.actions["walk_move"]); sc.frame_set(1)
out = os.path.abspath("out/walk.blend")
bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=out, copy=True, compress=True)
# ---------- 確認描画(保存した後なので、照明とカメラは .blend に残らない) ----------
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 8; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
VIEWS = {"side": (1, 0, 0), "front": (0, -1, 0), "q45": (-.7, -.7, .12)}
def shoot(d, center, path, scale, res):
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cd.ortho_scale = scale; cam.location = Vector(center) + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x = sc.render.resolution_y = res; sc.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True)
rest()
SHOTS = {n: {n: 1.0} for n in ["通常", "まばたき", *EXPR, *PARTS]}
SHOTS["真顔で舌出し"] = {"口開き": TONGUE_OPEN, "舌出し": 1.0}
SHOTS["真顔で舌を短く出す"] = {"口開き": SHORT_OPEN, "舌短く": 1.0}
for v_ in (0.0, 0.25, 0.5, 0.75): SHOTS[f"舌{int(v_ * 100):02d}"] = {"口開き": TONGUE_OPEN, "舌出し": v_}
SHOTS["左目閉じ+口半開き"] = {"左目閉じ": 1.0, "口開き": 0.5}
SHOTS["両目半分"] = {"左目閉じ": 0.5, "右目閉じ": 0.5}
SHOTS["視線左上"] = {"視線左": 1.0, "視線上": 1.0}
SHOTS["視線右下"] = {"視線右": 1.0, "視線下": 1.0}
for name, vals in SHOTS.items():
    for kb in KB[1:]: kb.value = vals.get(kb.name, 1.0 if kb.name == HAIRKEY else 0.0)
    me.shape_keys.update_tag(); bpy.context.view_layer.update(); sc.frame_set(1)
    shoot((0, -1, 0), (0, 0, 1.54), f"out/face_{name}_front.png", .26, 600)
    shoot((-.6, -.8, .05), (0, -.03, 1.54), f"out/face_{name}_q45.png", .28, 600)
    shoot((0, -1, 0), (0, 0, 1.4955), f"out/mouth_{name}_front.png", .07, 400)
    shoot((-.8, -.6, .05), (0, -.06, 1.4955), f"out/mouth_{name}_q45.png", .08, 400)
    print("face", name, flush=True)
for val, tag in ((1.0, "after"), (0.0, "before")):
    for kb in KB[1:]: kb.value = val if kb.name == HAIRKEY else 0.0
    me.shape_keys.update_tag(); sc.frame_set(1)
    for vn, d in (("front", (0, -1, 0)), ("q45", (-.6, -.8, .05)), ("q45L", (.6, -.8, .05)), ("sideR", (-1, 0, 0)), ("sideL", (1, 0, 0)), ("back", (0, 1, 0))):
        shoot(d, (0, 0, 1.54), f"out/hair_{tag}_{vn}.png", .30, 600)
for kb in KB[1:]: kb.value = 1.0 if kb.name == HAIRKEY else 0.0
loop = bpy.data.actions["walk_loop"]
HV = {"front": (0, -1, 0), "out": (1, 0, 0), "in": (-1, 0, 0), "q": (.7, -.7, .2)}
def hands(tag):
    c = rig.matrix_world @ ((rig.pose.bones["hand.L"].head + rig.pose.bones["middle3.L"].tail) / 2)
    body = [o for o in sc.objects if o.type in ("MESH", "CURVE") and not o.hide_render and o.name.startswith("CL_")]
    for vn, d in HV.items():
        cd.clip_start = 3.9 if vn == "in" else 0.1; cd.clip_end = 4.1 if vn == "in" else 100   # 体の側から見る時は手の周りだけ写す
        shoot(d, c, f"out/hand_{tag}_{vn}.png", .24, 500)
    cd.clip_start, cd.clip_end = 0.1, 100
if not FACES_ONLY:
  use(loop); sc.frame_set(9); hands("after")
  for b in FINGERS: rig.pose.bones[b].location = (0, 0, 0); rig.pose.bones[b].rotation_quaternion = (1, 0, 0, 0)
  use(None); bpy.context.view_layer.update(); hands("before")
  use(loop)
  for f in range(1, 33):
      sc.frame_set(f)
      for vn, d in VIEWS.items(): shoot(d, (0, 0, .83), f"out/{vn}_{f:03d}.png", 1.9, 720)
      print("rendered", f, flush=True)
# ---------- 保存物の確認 ----------
bpy.ops.wm.open_mainfile(filepath=out)
assert bpy.data.objects["N_eyes"].hide_render
assert all(o.hide_render for o in bpy.data.objects if o.name.replace("OL_", "").startswith("CL_gl_pad"))
k = bpy.data.objects["N_head"].data.shape_keys.key_blocks
assert k["横髪を流す"].value == 1
assert all(n in k and k[n].value == 0 for n in [*EXPR, *PARTS]), [(n.name, n.value) for n in k]
for n, obj in (("左目閉じ", "N_lash"), ("右目閉じ", "N_lash"), ("口開き", "FC_teeth_low"), ("舌出し", "FC_tongue"), ("舌出し", "FC_tongue_line"), ("舌短く", "FC_tongue"), ("視線上", "FC_iris_L"), ("視線左", "FC_iris_R")):   # 顔の本体の値に他の部品が連動するか
    k[n].value = 0.7; bpy.context.view_layer.update(); bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    got = bpy.data.objects[obj].evaluated_get(bpy.context.evaluated_depsgraph_get()).data.shape_keys.key_blocks[n].value
    assert abs(got - 0.7) < 1e-4, (n, obj, got); k[n].value = 0.0
assert {"walk_move", "walk_loop"} <= set(bpy.data.actions.keys())
print("DONE", [n.name for n in k], flush=True)
