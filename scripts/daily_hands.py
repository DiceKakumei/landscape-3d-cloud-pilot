# 手の解き方。daily_lib.py の末尾から exec する(その名前を使う)。
# 肘のひねりは「肘の曲がる面」から決め、手首は可動域で止め、手が胴・脚・頭・置いてある物に入らないように押し出す。
TWIST_MAX, SWING_MAX, FA_SHARE = 100.0, 75.0, .75      # 手首の曲げは伸展70°・屈曲80°程度
HAND_PTS = ((0.0, .022), (.045, .027), (.085, .022), (.135, .010))   # (手首から指先方向の距離, 太さの半分)
PHIS = list(range(-75, 80, 5))
REACH = 25.0                                         # 届かない時に鎖骨を追加で出せる角度

def _profile():
    """パーカーの胴の断面(静止姿勢)。2cm ごとの 半幅・前・後"""
    o = bpy.data.objects["CL_parka"]; vs = [o.matrix_world @ v.co for v in o.data.vertices]; out = []
    z = .84
    while z < 1.21:                                   # これより上は水平な袖が混ざる
        s = [p for p in vs if z - .015 <= p.z < z + .035]
        out.append((z, max(abs(p.x) for p in s), min(p.y for p in s), max(p.y for p in s))); z += .02
    return out
TORSO = _profile()
assert all(.08 < a < .26 and f < 0 < b for _, a, f, b in TORSO), TORSO

def push_torso(W, q, r):
    for bone, lo, hi in (("hips", .84, 1.10), ("chest", 1.10, 1.36)):
        R, P = W[bone]; l = R.inverted() @ (q - P) + HEAD[bone]
        if not lo <= l.z < hi: continue
        _, a, f, b = TORSO[min(max(int((l.z - .84) / .02), 0), len(TORSO) - 1)]
        cy = (f + b) / 2; ax = a + r; ay = (b - f) / 2 + r
        e = (abs(l.x / ax) ** 2.5 + abs((l.y - cy) / ay) ** 2.5) ** .4
        if 1e-6 < e < 1: return R @ Vector((l.x / e - l.x, cy + (l.y - cy) / e - l.y, 0))
    return None
def push_capsule(a, b, ra, rb, q, r):
    ab = b - a; t = max(0.0, min(1.0, (q - a).dot(ab) / ab.length_squared)); d = q - (a + ab * t); m = ra + (rb - ra) * t + r
    return d.normalized() * (m - d.length) if 1e-6 < d.length < m else None
def push_head(W, q, r):
    R, P = W["head"]; l = R.inverted() @ (q - P) + HEAD["head"]; c = Vector((0, .004, 1.575)); d = l - c
    rad = Vector((.092 + r, .098 + r, .125 + r)); e = Vector((d.x / rad.x, d.y / rad.y, d.z / rad.z)).length
    return R @ (d / e - d) if 1e-6 < e < 1 else None
def push_box(box, q, r):
    M, Mi, half = box; l = Mi @ q
    dep = [half[i] + r - abs(l[i]) for i in range(3)]
    if min(dep) <= 0: return None
    up = half.z + r - l.z
    if l.z > -half.z and up < .075 and abs(M[2][2]) > .9: return Vector((0, 0, up))   # 天板や縁は上へ越える
    i = dep.index(min(dep)); v = Vector((0, 0, 0)); v[i] = math.copysign(dep[i], l[i]); return M.to_3x3() @ v
THIGH = (HEAD["shin.L"] - HEAD["thigh.L"]).length; SHIN = LEG - THIGH
def legs(v, W):
    out = []; Rh, Ph = W["hips"]
    for s in "LR":
        hj = Ph + Rh @ (HEAD["thigh." + s] - HEAD["hips"]); foot = Vector(v["f" + s]); d = foot - hj; L = min(max(d.length, .05), LEG * .999); d.normalize()
        ca = max(-1.0, min(1.0, (THIGH ** 2 + L * L - SHIN ** 2) / (2 * THIGH * L))); pole = RZ(v["fy" + s]) @ v["k" + s]; pole = (pole - d * pole.dot(d)).normalized()
        out.append((hj, hj + (d * ca + pole * math.sqrt(1 - ca * ca)) * THIGH))
    return out
def static_boxes(a, n):
    """手に持たない小道具の、8cm 以上ある部品を箱として毎コマ返す"""
    out = [[] for _ in range(n)]
    for p in a.props:
        if p.holds or not p.solid: continue
        ts = [x[0] for x in p.keys]
        for kind, size, loc, color, *rot in p.parts:
            if kind == "cone" or sorted(size)[1] < .05: continue       # 細い棒は握る物
            rr = rot[0] if rot else (0, 0, 0)
            Lm = Matrix.Translation(Vector(loc)) @ (RZ(rr[2]) @ RY(rr[1]) @ RX(rr[0])).to_4x4()
            for k in range(n):
                t = k / FPS
                if p.vis and not p.vis[0] <= t <= p.vis[1]: continue
                e = vchip(ts, [x[2] for x in p.keys], t)
                M = Matrix.Translation(vchip(ts, [x[1] for x in p.keys], t)) @ (RZ(e.z) @ RY(e.y) @ RX(e.x)).to_4x4() @ Lm
                out[k].append((M, M.inverted(), Vector(size) / 2))
    return out
WHY = {}
def pushes(W, lg, boxes, q, r):
    yield push_torso(W, q, r)
    for a, b in lg: yield push_capsule(a, b, .066, .045, q, r)
    for bx in boxes: yield push_box(bx, q, r)
    yield push_head(W, q, max(r - .02, 0))

def arm_geom(W, v, side, T, phi):
    sx = 1 if side == "L" else -1; Rc, Pc = W["chest"]
    shp = Pc + Rc @ (HEAD["shoulder." + side] - HEAD["chest"])
    u0 = (Rc.inverted() @ (T - shp)).normalized(); lift = 30 * sm((u0.z + .20) / 1.15); Ps = RY(-lift * sx)
    clav = HEAD["upper_arm." + side] - HEAD["shoulder." + side]; want = Rc.inverted() @ (T - shp)
    short = lambda R: (want - R @ clav).length - ARM * .975
    if short(Ps) > 0:                                  # 届かない: 鎖骨を最大 REACH 度まで目標へ向ける(届く角度で止める)
        ax = (Ps @ clav).cross(want).normalized(); lo, hi = 0.0, REACH
        for _ in range(12):
            mid = (lo + hi) / 2
            if short(Matrix.Rotation(math.radians(mid), 3, ax) @ Ps) > 0: lo = mid
            else: hi = mid
        Ps = Matrix.Rotation(math.radians(hi), 3, ax) @ Ps
    S = shp + Rc @ Ps @ clav
    d = T - S; L = min(max(d.length, abs(UA - FA) + .012), ARM * .999); d.normalize()
    ca = (UA * UA + L * L - FA * FA) / (2 * UA * L); pole = Rc @ Vector(v["e" + side]); pole = (pole - d * pole.dot(d)).normalized()
    if phi: pole = Matrix.Rotation(math.radians(phi * sx), 3, d) @ pole
    u = d * ca + pole * math.sqrt(max(1 - ca * ca, 0)); E = S + u * UA; Tm = S + d * L; fdir = (Tm - E).normalized()
    Rsh = Rc @ Ps; ru = (HEAD["forearm." + side] - HEAD["upper_arm." + side]).normalized(); rf = (HEAD["hand." + side] - HEAD["forearm." + side]).normalized()
    # 静止姿勢(Tポーズ、手のひら下)は肘が前へ曲がる向き = 前腕の中間位。肘の曲がる面をそのまま上腕のひねりにする
    Aw = hand_basis(u, pole.cross(d)) @ hand_basis(ru, Vector((0, 0, -sx))).inverted()
    Fw = (Aw @ rf).rotation_difference(fdir).to_matrix() @ Aw
    return Ps, Rsh, Aw, Fw, E, Tm, fdir
def wrist_turn(Fw, fdir, orient, prev=0.0):
    """目標の手の向きを 前腕のひねり + 手首の曲げ に分けて可動域で止める。戻り値 (前腕, 手, ひねり度, 超過度)"""
    if orient is None: return Fw, Fw, 0.0, 0.0
    q, w = orient; dq = (Fw.to_quaternion().slerp(q, w) @ Fw.to_quaternion().inverted())
    ang = math.degrees(2 * math.atan2(Vector((dq.x, dq.y, dq.z)).dot(fdir), dq.w))
    ang = prev + (ang - prev + 180) % 360 - 180                       # 前のコマと同じ回り方を選ぶ
    if abs(ang) > 220: ang -= math.copysign(360, ang)
    sw = dq @ Quaternion(fdir, math.radians(ang)).inverted(); sw.normalize()
    if sw.w < 0: sw.negate()
    s = math.degrees(sw.angle); over = max(0.0, abs(ang) - TWIST_MAX) + max(0.0, s - SWING_MAX)
    if s > SWING_MAX: sw = Quaternion().slerp(sw, SWING_MAX / s)
    c = max(-TWIST_MAX, min(TWIST_MAX, ang))
    Fn = Matrix.Rotation(math.radians(c * FA_SHARE), 3, fdir) @ Fw
    Hw = sw.to_matrix() @ Matrix.Rotation(math.radians(c), 3, fdir) @ Fw
    return Fn, Hw, ang, over
def hand_pen(W, v, lg, boxes, side, T, orient):
    """手を T に置いた時、最も深く入っている点の押し出し(無ければ 0)"""
    _, _, _, Fw, E, Tm, fdir = arm_geom(W, v, side, T, 0)
    _, Hw, _, _ = wrist_turn(Fw, fdir, orient)
    ax = Hw @ Vector((1 if side == "L" else -1, 0, 0)); curl = 1 - .45 * v["g" + side]; best = Vector((0, 0, 0))
    for dist, r in HAND_PTS:
        q = Tm + ax * dist * (curl if dist > .1 else 1)
        for i, p in enumerate(pushes(W, lg, boxes, q, r)):
            if p is not None and p.length > best.length:
                best = p; hand_pen.why = "胴" if i == 0 else "脚" if i < 3 else "頭" if i == 3 + len(boxes) else "物%d(%s)" % (i - 3, ",".join("%.2f" % x for x in boxes[i - 3][0].translation))
    return best
def avoid(frames, boxes, side):
    n = len(frames); T = [f[3][side].copy() for f in frames]; off = [Vector((0, 0, 0)) for _ in range(n)]; before = 0
    for k, (v, W, _, _) in enumerate(frames):
        lg = legs(v, W)
        for it in range(6):
            p = hand_pen(W, v, lg, boxes[k], side, T[k] + off[k], v["ow" + side])
            if it == 0 and p.length > .008: before += 1
            if p.length < .002: break
            WHY[hand_pen.why] = max(WHY.get(hand_pen.why, 0), round((off[k] + p).length * 1000))
            off[k] += p * 1.05
    # 急に跳ねないように、前後の大きい押し出しを先取りしてから平均する
    big = [max(off[max(k - 4, 0):k + 5], key=lambda o: o.length) for k in range(n)]
    sm_ = [sum(big[max(k - 4, 0):k + 5], Vector((0, 0, 0))) / len(big[max(k - 4, 0):k + 5]) for k in range(n)]
    after = 0; out = []
    for k, (v, W, _, _) in enumerate(frames):
        t = T[k] + sm_[k]; lg = legs(v, W)
        p = hand_pen(W, v, lg, boxes[k], side, t, v["ow" + side])
        if p.length > .008: after += 1
        out.append(t)
    return out, before, after, max(o.length for o in sm_)
def swivel(frames, boxes, side, T):
    """肘の回し角をコマ列全体で選ぶ(手首の無理と、肘・前腕のめり込みを減らし、急に動かさない)"""
    cost = []
    for k, (v, W, _, _) in enumerate(frames):
        row = []
        for phi in PHIS:
            _, _, _, Fw, E, Tm, fdir = arm_geom(W, v, side, T[k], phi)
            c = wrist_turn(Fw, fdir, v["ow" + side])[3] / 12 + (phi / 45) ** 2 * .6
            for q, r in ((E, .036), ((E + Tm) / 2, .028)):
                for p in (push_torso(W, q, r), *[push_box(b, q, r) for b in boxes[k]]):
                    if p is not None: c += p.length / .008
            row.append(c)
        cost.append(row)
    m = len(PHIS); acc = cost[0][:]; back = []
    for row in cost[1:]:
        new = []; bk = []
        for j in range(m):
            i = min(range(max(j - 2, 0), min(j + 3, m)), key=lambda i: acc[i] + .25 * (i - j) ** 2)
            new.append(acc[i] + .25 * (i - j) ** 2 + row[j]); bk.append(i)
        acc = new; back.append(bk)
    j = min(range(m), key=lambda j: acc[j]); path = [j]
    for bk in reversed(back): j = bk[j]; path.append(j)
    path = [PHIS[j] for j in reversed(path)]
    return [sum(path[max(k - 3, 0):k + 4]) / len(path[max(k - 3, 0):k + 4]) for k in range(len(path))]
def solve_arm(W, v, side, T, orient, phi, prev):
    Ps, Rsh, Aw, Fw, E, Tm, fdir = arm_geom(W, v, side, T, phi)
    Fn, Hw, ang, over = wrist_turn(Fw, fdir, orient, prev)
    loc = {"shoulder": Ps, "upper_arm": Rsh.inverted() @ Aw, "forearm": Aw.inverted() @ Fn, "hand": Fn.inverted() @ Hw}
    W["hand." + side] = (Hw, Tm)
    return loc, (Tm - T).length, ang, over

# 腕のFK: キーの時刻だけ手の位置から関節の角度を解き、間は角度のまま補間する(手は関節を中心にした弧を通る)
ARM_BONES = ("shoulder", "upper_arm", "forearm", "hand")
def fk_keys(a, frames, side, arm):
    n = len(frames); ks = sorted({0, n - 1} | {min(int(round(t * FPS)), n - 1) for c in "ho" for t, _ in a.tr[c + side]})
    qs = []; tw = 0.0
    for k in ks:
        v, W = frames[k][0], dict(frames[k][1])
        loc, _, tw, _ = solve_arm(W, v, side, arm[0][k], v["ow" + side], arm[1][k], tw)
        q = {b: loc[b].to_quaternion() for b in ARM_BONES}
        if qs:
            for b in ARM_BONES: q[b].make_compatible(qs[-1][b])
        qs.append(q)
        _, Tm = fk_pose(frames[k][1], side, {b: q[b].to_matrix() for b in ARM_BONES})
        assert (Tm - W["hand." + side][1]).length < .001, ("fk", side, k, (Tm - W["hand." + side][1]).length)
    return [k / FPS for k in ks], qs
def fk_at(keys, t):
    ts, qs = keys
    return {b: Quaternion([pchip(ts, [q[b][i] for q in qs], t) for i in range(4)]).normalized().to_matrix() for b in ARM_BONES}
def fk_pose(W, side, loc):
    """関節の回転から、手の向きと手首の位置(世界)"""
    Rc, Pc = W["chest"]; sh = Pc + Rc @ (HEAD["shoulder." + side] - HEAD["chest"]); Rsh = Rc @ loc["shoulder"]
    S = sh + Rsh @ (HEAD["upper_arm." + side] - HEAD["shoulder." + side]); A = Rsh @ loc["upper_arm"]
    E = S + A @ (HEAD["forearm." + side] - HEAD["upper_arm." + side]); F = A @ loc["forearm"]
    return F @ loc["hand"], E + F @ (HEAD["hand." + side] - HEAD["forearm." + side])

RELAX = dict(index=.65, middle=.95, ring=1.2, pinky=1.4, thumb=.6)
def fingers(side, g, i, sp=0.0):
    """力を抜いた手(握り .3 前後)は指ごとに曲がりを変える。人差し指側ほど伸びる"""
    soft = max(0.0, 1 - abs(g - .3) / .3); amt = {n: min(1.0, g * (1 + (m - 1) * soft)) for n, m in RELAX.items()}
    if i is not None: amt["index"] = i
    keep = {}
    for n, x in amt.items():
        fist(rig, side, x)
        for j in (1, 2, 3):
            pb = rig.pose.bones[f"{n}{j}.{side}"]; keep[pb.name] = (pb.rotation_quaternion.copy(), pb.location.copy())
    for b, (q, l) in keep.items(): rig.pose.bones[b].rotation_quaternion = q; rig.pose.bones[b].location = l
    if sp: spread(rig, side, sp)
