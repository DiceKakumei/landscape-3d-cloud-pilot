# 日常動作の共通エンジン(銀髪メガネ少女の walk.blend 用)。前=-Y、左=+X、上=+Z。
# 時間は秒。姿勢は「項目ごとのキー列」で書き、毎コマ解いて全骨にキーを打つ。腕は手首の目標位置から2骨IKを解析的に解く。
import bpy, os, json, math, random
from mathutils import Vector, Matrix, Quaternion
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "pose_fist2.py"), encoding="utf-8").read())
FPS = 30
rig = bpy.data.objects["BD_rig"]; sc = bpy.context.scene
exec(open(os.path.join(HERE, "rig_thumb.py"), encoding="utf-8").read())
B = rig.data.bones; L3 = {b.name: b.matrix_local.to_3x3() for b in B}; HEAD = {b.name: b.head_local.copy() for b in B}
V = lambda *a: Vector(a)
RX = lambda d: Matrix.Rotation(math.radians(d), 3, "X"); RY = lambda d: Matrix.Rotation(math.radians(d), 3, "Y"); RZ = lambda d: Matrix.Rotation(math.radians(d), 3, "Z")
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
UA = (HEAD["forearm.L"] - HEAD["upper_arm.L"]).length; FA = (HEAD["hand.L"] - HEAD["forearm.L"]).length
LEG = (HEAD["shin.L"] - HEAD["thigh.L"]).length + (HEAD["foot.L"] - HEAD["shin.L"]).length
ANK = HEAD["foot.L"].copy(); ARM = UA + FA

# ---------- 補間 ----------
def pchip(ts, ys, t):                                 # 単調3次。同じ値が続く区間は完全に止まる(足すべりが出ない)
    n = len(ts)
    if t <= ts[0]: return ys[0]
    if t >= ts[-1]: return ys[-1]
    i = 0
    while ts[i + 1] < t: i += 1
    def d(j): return (ys[j + 1] - ys[j]) / (ts[j + 1] - ts[j])
    def slope(j):
        if j == 0 or j == n - 1: return 0.0
        a, b = d(j - 1), d(j)
        return 0.0 if a * b <= 0 else 2 * a * b / (a + b)
    h = ts[i + 1] - ts[i]; u = (t - ts[i]) / h; u2, u3 = u * u, u * u * u
    return (2*u3 - 3*u2 + 1) * ys[i] + (u3 - 2*u2 + u) * h * slope(i) + (-2*u3 + 3*u2) * ys[i+1] + (u3 - u2) * h * slope(i+1)
def vchip(ts, vs, t): return Vector([pchip(ts, [v[k] for v in vs], t) for k in range(len(vs[0]))])

# ---------- 動作の記述 ----------
HANG_L = ("s", (0.2, -0.05, -0.98)); HANG_R = ("s", (-0.2, -0.05, -0.98))
DEFAULT = dict(
    pos=(0, 0, 0), yaw=0.0, hrot=(0, 0, 0),          # 腰: 位置のずれ(世界)、向き、(前傾, 横, ひねり)
    bend=0.0, side=0.0, twist=0.0,                   # 背と胸(合計の角度)
    look=(0, 0, 0),                                  # 首+頭 (うつむき, 左向き, 左かしげ)
    hL=HANG_L, hR=HANG_R, eL=(0.3, 0.9, -0.3), eR=(-0.3, 0.9, -0.3),   # 手首の目標、肘が向く方向(胸基準)
    oL=None, oR=None,                                # 手の向き (座標系, 指の向き, 手のひらの向き)
    gL=0.30, gR=0.30, iL=None, iR=None, sL=0.0, sR=0.0,              # 握り 0..1、人差し指だけ別の値
    fL=(0.054, 0.03, 0.14), fR=(-0.054, 0.03, 0.14), fpL=0.0, fpR=0.0, fyL=3.0, fyR=-3.0, toeL=0.0, toeR=0.0,
    kL=(0.0, -1.0, 0.0), kR=(0.0, -1.0, 0.0))        # 膝が向く方向(足の向き基準)
class Act:
    def __init__(s, name, title, dur):
        s.name, s.title, s.dur = name, title, dur
        s.tr = {k: [(0.0, v)] for k, v in DEFAULT.items()}; s.face = {}; s.props = []; s.grips = []; s.blink = True; s.fk = ""      # fk: 関節の角度で補間する腕 ("L" "R" "LR")
        s.cam = dict(center=(0, 0, .86), scale=1.9)
    def k(s, t, **kw):
        for n, v in kw.items():
            assert n in DEFAULT, n
            tr = [x for x in s.tr[n] if abs(x[0] - t) > 1e-6]; tr.append((t, v)); s.tr[n] = sorted(tr, key=lambda x: x[0])
    def hold(s, t, *names):                          # t の時点の直前の値をそのまま打つ(区間を止める)
        for n in names:
            prev = [x for x in s.tr[n] if x[0] <= t][-1][1]; s.k(t, **{n: prev})
    def f(s, t, **kw):                               # 表情。キー名は N_head のシェイプキー
        for n, v in kw.items():
            tr = s.face.setdefault(n, [(0.0, 0.0)]); s.face[n] = sorted([x for x in tr if abs(x[0] - t) > 1e-6] + [(t, v)])
    def step(s, side, t0, t1, to, yaw=None, lift=.07):   # 片足を to へ運ぶ
        fk, yk, pk = "f" + side, "fy" + side, "fp" + side
        s.hold(t0, fk, yk, pk); a = Vector([x for x in s.tr[fk] if x[0] <= t0][-1][1]); b = Vector(to); m = (a + b) / 2
        m.z = max(a.z, b.z) + lift
        s.k((t0 + t1) / 2, **{fk: tuple(m), pk: 10.0}); s.k(t1, **{fk: tuple(b), pk: 0.0})
        if yaw is not None: s.k(t1, **{yk: yaw})
    def prop(s, p): s.props.append(p); return p
    def grip(s, g, t0, t1, parts): s.grips.append((t0, t1, g, parts))   # 手に追従させない物(柄・ノブ)の指の形

# ---------- 持つ位置 ----------
def grip(side, d=.072, palm=.032): return ((1 if side == "L" else -1) * d, 0.0, -palm)
def wrist(side, target, f, n, off=None):
    """物の位置 target(世界) を指の向き f・手のひら n で持つ時の手首の目標"""
    R = orient_world(None, ("w", f, n), side).to_matrix(); return ("w", tuple(Vector(target) - R @ Vector(off or grip(side))))
# ---------- 小道具 ----------
def toon(name, rgb):
    m = bpy.data.materials.get(name)
    if m: return m
    lin = lambda c: ((c/255)/12.92 if c/255 <= .04045 else (((c/255)+.055)/1.055) ** 2.4)
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new
    g = N("ShaderNodeNewGeometry"); d = N("ShaderNodeVectorMath"); d.operation = "DOT_PRODUCT"; nt.links.new(g.outputs["Normal"], d.inputs[0]); d.inputs[1].default_value = Vector((-.35, -.6, .72)).normalized()
    mr = N("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; nt.links.new(d.outputs["Value"], mr.inputs["Value"])
    for k, v in (("From Min", -.15), ("From Max", .55), ("To Min", .62), ("To Max", 1.0)): mr.inputs[k].default_value = v
    c = N("ShaderNodeMix"); c.data_type = "RGBA"; c.blend_type = "MULTIPLY"; c.inputs["Factor"].default_value = 1.0; c.inputs["A"].default_value = (*[lin(x) for x in rgb], 1)
    nt.links.new(mr.outputs["Result"], c.inputs["B"]); e = N("ShaderNodeEmission"); o = N("ShaderNodeOutputMaterial")
    nt.links.new(c.outputs["Result"], e.inputs["Color"]); nt.links.new(e.outputs[0], o.inputs[0]); return m
COL = dict(wood=(188, 140, 96), dark=(74, 66, 68), white=(240, 238, 234), metal=(168, 176, 186), blue=(104, 142, 196), red=(204, 92, 88),
           green=(120, 168, 118), yellow=(232, 196, 92), cream=(236, 220, 188), black=(44, 44, 50), pink=(228, 164, 168), glass=(176, 214, 232))
class Prop:
    """部品の寄せ集め。原点まわりに部品を置き、姿勢は at()(世界に置く)と grab()(手に持つ)で書く。"""
    def __init__(s, name, parts, loc=(0, 0, 0), rot=(0, 0, 0)):
        s.name, s.parts = name, parts; s.keys = [(0.0, Vector(loc), Vector(rot))]; s.holds = []; s.grips = {}; s.vis = None; s.solid = True
    def at(s, t, loc, rot=(0, 0, 0)):
        s.keys = sorted([k for k in s.keys if abs(k[0] - t) > 1e-6] + [(t, Vector(loc), Vector(rot))], key=lambda k: k[0]); return s
    def grab(s, t0, t1, side, off=None, g=None):
        """t0〜t1 は手に追従(持った瞬間の向きのまま手と一緒に回る)。off は T ポーズの手の座標(x=指先方向(右手は-x)、-y=親指側、-z=手のひら側)"""
        if g: s.grips[len(s.holds)] = g; off, side = g.pos, g.side        # 持ち方(daily_grip.py)があれば位置も向きも固定
        s.holds.append((t0, t1, side, Vector(off or grip(side)))); return s
    def show(s, t0, t1): s.vis = (t0, t1); return s
    def build(s, col):
        root = bpy.data.objects.new("P_%s" % s.name, None); col.objects.link(root); root.empty_display_size = .05; objs = [root]
        for i, p in enumerate(s.parts):
            kind, size, loc, color = p[:4]; rot = p[4] if len(p) > 4 else (0, 0, 0)
            if kind == "box": bpy.ops.mesh.primitive_cube_add(size=1)
            elif kind == "cyl": bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=.5, depth=1)
            elif kind == "tube": bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=.5, depth=1, end_fill_type="NOTHING")
            elif kind == "cone": bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=.5, radius2=0, depth=1, end_fill_type="NOTHING")
            elif kind == "ball": bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=.5)
            o = bpy.context.active_object; o.data.transform(Matrix.Diagonal((*size, 1)))
            if kind != "ball":
                bm = o.modifiers.new("bevel", "BEVEL"); bm.width = min(.006, min(size) * .25); bm.segments = 2; bm.limit_method = "ANGLE"
            if kind in ("tube", "cone"): so = o.modifiers.new("solid", "SOLIDIFY"); so.thickness = .004; so.offset = 0
            for pl in o.data.polygons: pl.use_smooth = kind == "ball"
            o.data.materials.append(toon("PM_" + color, COL[color])); o.name = "P_%s_%d" % (s.name, i)
            for c in list(o.users_collection): c.objects.unlink(o)
            col.objects.link(o); o.parent = root; o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]; objs.append(o)
        s.objs = objs; return root

# ---------- 解く ----------
def body(v):
    """胴の世界変換 {骨: (回転, 骨の根元の位置)}。脚が届くように腰の高さを下げる"""
    W = {}; Rh = RZ(v["yaw"]) @ RX(v["hrot"][0]) @ RY(v["hrot"][1]) @ RZ(v["hrot"][2])
    off = Vector(v["pos"])
    for side, sx in (("L", 1), ("R", -1)):
        foot = Vector(v["f" + side]); hj = HEAD["hips"] + off + Rh @ (HEAD["thigh." + side] - HEAD["hips"]); d = hj - foot
        hor = math.hypot(d.x, d.y); top = math.sqrt(max((LEG * .999) ** 2 - hor ** 2, 0))
        if d.z > top: off.z -= d.z - top
    W["hips"] = (Rh, HEAD["hips"] + off)
    part = RZ(v["twist"] / 2) @ RY(v["side"] / 2) @ RX(v["bend"] / 2)
    def child(n, parent, R):
        Rp, Pp = W[parent]; W[n] = (Rp @ R, Pp + Rp @ (HEAD[n] - HEAD[parent]))
    child("spine", "hips", part); child("chest", "spine", part)
    lk = RZ(v["look"][1] / 2) @ RY(v["look"][2] / 2) @ RX(v["look"][0] / 2)
    child("neck", "chest", lk); child("head", "neck", lk)
    return W, off
def resolve(W, spec, side):
    fr, p = spec; p = Vector(p)
    if fr == "w": return p
    if fr == "s":
        Rc, Pc = W["chest"]; sh = Pc + Rc @ (HEAD["upper_arm." + side] - HEAD["chest"]); return sh + Rc @ p.normalized() * ARM * .975
    bone = {"c": "chest", "h": "head", "p": "hips"}[fr]; R, P = W[bone]; return P + R @ (p - HEAD[bone])
def hand_basis(f, n):                                  # 指の向き f、手のひらの向き n
    f = f.normalized(); n = (n - f * n.dot(f)).normalized(); return Matrix((f, n, f.cross(n))).transposed()
def orient_world(W, o, side):
    if o is None: return None
    fr, f, n = o; R = Matrix.Identity(3) if fr == "w" else W[{"c": "chest", "h": "head", "p": "hips"}[fr]][0]
    rf = Vector((1 if side == "L" else -1, 0, 0)); rn = Vector((0, 0, -1))
    return (hand_basis(R @ Vector(f), R @ Vector(n)) @ hand_basis(rf, rn).inverted()).to_quaternion()
def sample(a, t):
    v = {}
    for n, tr in a.tr.items():
        ts = [x[0] for x in tr]; ys = [x[1] for x in tr]
        if n[0] in "ho" and n != "hrot": continue
        if n in ("iL", "iR"): continue
        v[n] = pchip(ts, ys, t) if isinstance(ys[0], (int, float)) else vchip(ts, ys, t)
    W, off = body(v); targets = {}
    for side in "LR":
        tr = a.tr["h" + side]; targets[side] = vchip([x[0] for x in tr], [resolve(W, x[1], side) for x in tr], t)
        tr = a.tr["o" + side]; ts = [x[0] for x in tr]; i = max([j for j in range(len(ts)) if ts[j] <= t] or [0]); j = min(i + 1, len(ts) - 1)
        u = sm((t - ts[i]) / (ts[j] - ts[i])) if j > i else 0.0; qa = orient_world(W, tr[i][1], side); qb = orient_world(W, tr[j][1], side)
        if qa is None and qb is None: v["ow" + side] = None
        elif qa is None: v["ow" + side] = (qb, u)
        elif qb is None: v["ow" + side] = (qa, 1 - u)
        else: v["ow" + side] = (qa.slerp(qb, u), 1.0)
        tr = a.tr["i" + side]; ts = [x[0] for x in tr]
        v["i" + side] = pchip(ts, [x[1] if x[1] is not None else pchip([y[0] for y in a.tr["g" + side]], [y[1] for y in a.tr["g" + side]], x[0]) for x in tr], t) if any(x[1] is not None for x in tr) else None
    return v, W, off, targets

# ---------- 骨に反映 ----------
PREV = {}
def setR(n, R):
    q = (L3[n].inverted() @ R @ L3[n]).to_quaternion()
    if n in PREV: q.make_compatible(PREV[n])
    PREV[n] = q; rig.pose.bones[n].rotation_quaternion = q
def setL(n, w): rig.pose.bones[n].location = L3[n].inverted() @ w
FINGERS = [f"{n}{i}.{s}" for n in ("index", "middle", "ring", "pinky", "thumb") for i in (1, 2, 3) for s in "LR"] + ["thumb0.L", "thumb0.R"]
GRAVS = [("tag_hang", "tag_aim", (0, -0.060, 1.385), "chest", .20, .15), ("hood_sw", "hood_aim", (0, .056, 1.418), "chest", .14, .25),
         ("zip_hang", "zip_aim", tuple(HEAD["zip_hang"]), "hips", .045, .5), ("hem_sw", "hem_aim", (0, 0, .97), "hips", .15, .3)]
for b, l, z in (("hair_back", .15, .3), ("hair_sideL", .12, .3), ("hair_sideR", .12, .3), ("hair_bangs", .06, .3)):
    GRAVS.append((b, b + "_aim", tuple(HEAD[b]), "head", l, z))
ANIM = ["root", "hips", "spine", "chest", "neck", "head"] + [f"{n}.{s}" for n in ("shoulder", "upper_arm", "forearm", "hand", "ik_foot", "toe", "knee") for s in "LR"] + [g[1] for g in GRAVS] + FINGERS
def rest():
    if rig.animation_data: rig.animation_data.action = None
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
    for s in "LR": rig.pose.bones["shin." + s].constraints["leg_ik"].influence = 1; rig.pose.bones["foot." + s].constraints["leg_rot"].influence = 1
def pendulum(piv, l, zt):
    n = len(piv); ph = [0.0, 0.0]; vel = [0.0, 0.0]; cd = 2 * zt * math.sqrt(9.8 / l); out = []
    acc = [(piv[min(k + 1, n - 1)] - 2 * piv[k] + piv[max(k - 1, 0)]) * FPS * FPS if 0 < k < n - 1 else Vector((0, 0, 0)) for k in range(n)]
    for k in range(n):
        out.append(tuple(ph)); a0, a1 = acc[k], acc[min(k + 1, n - 1)]
        for i in range(16):
            a = a0.lerp(a1, i / 16); dt = 1 / FPS / 16
            for j in (0, 1):
                vel[j] += (-(9.8 / l) * ph[j] - max(-15, min(15, a[j])) / l - cd * vel[j]) * dt; ph[j] = max(-1.0, min(1.0, ph[j] + vel[j] * dt))
    return out
def blinks(a, n):
    rnd = random.Random(a.name); t = .9 + rnd.random(); out = []
    while t < a.dur - .3: out.append(t); t += 2.2 + rnd.random() * 1.8
    w = [0.0] * n
    for t in out:
        for k in range(n):
            d = k / FPS - t
            if -.09 <= d <= .15: w[k] = max(w[k], sm(1 + d / .09) if d < 0 else sm(1 - d / .15))
    return w
def bake(a):
    n = int(round(a.dur * FPS)) + 1; frames = [sample(a, k / FPS) for k in range(n)]
    sw = {}
    for hang, aim, pv, bone, l, zt in GRAVS:
        piv = [W[bone][1] + W[bone][0] @ (Vector(pv) - HEAD[bone]) for _, W, _, _ in frames]; sw[hang] = (piv, pendulum(piv, l, zt))
    palm_clearance(a, frames); boxes = static_boxes(a, n); arm = {}; stat = {}; WHY.clear()
    for side in "LR":
        T, before, after, moved = avoid(frames, boxes, side); arm[side] = (T, swivel(frames, boxes, side, T)); stat[side] = (before, after, moved)
    fkk = {s: fk_keys(a, frames, s, arm[s]) for s in a.fk}; fk_pen = 0
    rest(); PREV.clear()
    twist = dict(L=0.0, R=0.0); over_max = 0.0
    act = bpy.data.actions.new("day_" + a.name); act.use_fake_user = True
    if not rig.animation_data: rig.animation_data_create()
    rig.animation_data.action = act; miss = 0.0; worst = None; hands = []
    for k, (v, W, off, tg) in enumerate(frames):
        Rh = W["hips"][0]; setR("hips", Rh); setL("hips", off)
        part = RZ(v["twist"] / 2) @ RY(v["side"] / 2) @ RX(v["bend"] / 2); setR("spine", part); setR("chest", part)
        lk = RZ(v["look"][1] / 2) @ RY(v["look"][2] / 2) @ RX(v["look"][0] / 2); setR("neck", lk); setR("head", lk)
        for side, sx in (("L", 1), ("R", -1)):
            loc, m, twist[side], over = solve_arm(W, v, side, arm[side][0][k], v["ow" + side], arm[side][1][k], twist[side]); over_max = max(over_max, over)
            if m > miss: miss, worst = m, (round(k / FPS, 2), side)
            if side in fkk:
                loc = fk_at(fkk[side], k / FPS); Hw, Tm = W["hand." + side] = fk_pose(W, side, loc)
                ow = None if v["ow" + side] is None else (Hw.to_quaternion(), 1.0)
                fk_pen += hand_pen(W, v, legs(v, W), boxes[k], side, Tm, ow).length > .008
            for b, R in loc.items(): setR(f"{b}.{side}", R)
            foot = v["f" + side]; Rf = RZ(v["fy" + side] - 3 * sx) @ RX(v["fp" + side])
            setL("ik_foot." + side, foot - HEAD["ik_foot." + side]); setR("ik_foot." + side, Rf); setR("toe." + side, RX(v["toe" + side]))
            kd = RZ(v["fy" + side]) @ v["k" + side].normalized(); hj = W["hips"][1] + Rh @ (HEAD["thigh." + side] - HEAD["hips"])
            setL("knee." + side, (hj + foot) / 2 + kd * .6 - HEAD["knee." + side])
        for hang, aim, pv, bone, l, zt in GRAVS:
            piv, ph = sw[hang]; d = Vector((*ph[k], -1.0)).normalized() * .12; setL(aim, piv[k] + d - HEAD[aim])
        for b in (x for x in ANIM if x not in FINGERS):
            pb = rig.pose.bones[b]; pb.keyframe_insert("rotation_quaternion", frame=k + 1, group=b); pb.keyframe_insert("location", frame=k + 1, group=b)
        hands.append({s: W["hand." + s] for s in "LR"})
    # 表情
    hd = bpy.data.objects["N_head"].data.shape_keys; saved = {kb.name: kb.value for kb in hd.key_blocks}
    if hd.animation_data: hd.animation_data.action = None
    else: hd.animation_data_create()
    face = bpy.data.actions.new("face_" + a.name); face.use_fake_user = True; hd.animation_data.action = face
    bw = blinks(a, n) if a.blink else [0.0] * n
    names = set(a.face) | {"まばたき"}
    for k in range(n):
        for nm in names:
            val = 0.0
            if nm in a.face:
                tr = sorted(a.face[nm]); val = pchip([x[0] for x in tr], [x[1] for x in tr], k / FPS) if len(tr) > 1 else tr[0][1]
            if nm == "まばたき": val = max(val, bw[k])
            hd.key_blocks[nm].value = val; hd.key_blocks[nm].keyframe_insert("value", frame=k + 1)
    # 小道具
    pacts = []
    if a.props:
        col = bpy.data.collections.new("PROP_" + a.name); sc.collection.children.link(col)
    for p in a.props:
        p.name = a.name + "_" + p.name; root = p.build(col); root.rotation_mode = "QUATERNION"; p.world = []
        ts = [x[0] for x in p.keys]; held = {}; prevq = None
        for k in range(n):
            t = k / FPS; loc = vchip(ts, [x[1] for x in p.keys], t); rot = vchip(ts, [x[2] for x in p.keys], t)
            q = (RZ(rot.z) @ RY(rot.y) @ RX(rot.x)).to_quaternion()
            for hi, (t0, t1, side, off) in enumerate(p.holds):
                if t < t0 - 1e-6: continue
                Hw, P = hands[min(k, int(round(t1 * FPS)))][side]
                if hi not in held:
                    k0 = int(round(t0 * FPS)); held[hi] = p.grips[hi].R.to_quaternion() if hi in p.grips else hands[k0][side][0].to_quaternion().inverted() @ q
                hq = Hw.to_quaternion() @ held[hi]; hl = P + Hw @ off
                w = (1.0 if t0 <= 0 else sm((t - t0) / .12)) if t <= t1 else 1 - sm((t - t1) / .2)
                loc = loc.lerp(hl, w); q = q.slerp(hq, w)
            if prevq: q.make_compatible(prevq)
            prevq = q; root.location = loc; root.rotation_quaternion = q; p.world.append((loc.copy(), q.copy()))
            root.keyframe_insert("location", frame=k + 1); root.keyframe_insert("rotation_quaternion", frame=k + 1)
            if p.vis:
                hidden = not (p.vis[0] <= t <= p.vis[1])
                for o in p.objs[1:]: o.hide_render = o.hide_viewport = hidden; o.keyframe_insert("hide_render", frame=k + 1); o.keyframe_insert("hide_viewport", frame=k + 1)
    GRIPS.clear(); fpen = grasp(a, frames, hands)
    # 検査: 足のIKの届かなさ、接地した足のすべり、靴の最下点
    solo = [o for o in sc.objects if o.type != "ARMATURE" and not o.hide_viewport and not o.name.startswith("P_")]
    for o in solo: o.hide_viewport = True
    ikm = 0.0
    for k in range(0, n, 2):
        sc.frame_set(k + 1)
        for s in "LR": ikm = max(ikm, (rig.pose.bones["foot." + s].matrix.translation - rig.pose.bones["ik_foot." + s].matrix.translation).length)
    for o in solo: o.hide_viewport = False
    res = {"title": a.title, "frames": n, "seconds": a.dur, "hand_miss_mm": round(miss * 1000, 1), "hand_miss_at": worst, "foot_ik_miss_mm": round(ikm * 1000, 1),
           "pen_frames_before": stat["L"][0] + stat["R"][0], "pen_frames_after": stat["L"][1] + stat["R"][1],
           "pushed_mm": round(max(stat["L"][2], stat["R"][2]) * 1000, 1), "wrist_clamped_deg": round(over_max, 1), "finger_pen_before": fpen[0], "finger_pen_after": fpen[1], "finger_worst": dict(sorted(WORST.items(), key=lambda x: -x[1][0])[:4]), "grips": dict(GRIPS), "push_by": dict(sorted(WHY.items(), key=lambda x: -x[1])[:4])}
    if fkk:      # 持っている物の傾き(度、0.2秒ごと)。こぼれ方の確認用
        res["fk_pen_frames"] = int(fk_pen)
        res["tilt"] = {p.name: [(round(k / FPS, 1), round(math.degrees((p.world[k][1] @ Vector((0, 0, 1))).angle(Vector((0, 0, 1)))))) for k in range(0, n, 6) if any(h[0] <= k / FPS <= h[1] for h in p.holds)] for p in a.props if p.holds}
    rig.animation_data.action = None; hd.animation_data.action = None
    for kb in hd.key_blocks: kb.value = saved[kb.name]
    return act, face, res
exec(open(os.path.join(HERE, "daily_hands.py"), encoding="utf-8").read())
exec(open(os.path.join(HERE, "daily_grasp.py"), encoding="utf-8").read())
exec(open(os.path.join(HERE, "daily_grip.py"), encoding="utf-8").read())
