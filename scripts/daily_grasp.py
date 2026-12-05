# 指と小道具の当たり。daily_hands.py の後に exec する。指は物の表面に触れた関節から先に止まり、残りの関節だけ曲げ続ける。
FR, PR, STEPS = .0075, .011, 20                     # 指の太さの半分、手のひらの厚さの半分、曲げの刻み
NEG = 4                                             # 反らせる側の刻み数(握り量 -0.2 まで)
NAMES = tuple(RELAX)

def _curls():
    """握り量 0..1 を刻んだ指の姿勢表 {(指, 左右): [刻み][関節] = (回転, 位置)}"""
    out = {}
    for s in "LR":
        for i in range(-NEG, STEPS + 1):
            fist(rig, s, i / STEPS)
            for n in NAMES:
                out.setdefault((n, s), []).append([(rig.pose.bones[f"{n}{j}.{s}"].rotation_quaternion.copy(), rig.pose.bones[f"{n}{j}.{s}"].location.copy()) for j in (1, 2, 3)])
        fist(rig, s, 0.0)
    return {k: v[NEG:] + v[:NEG] for k, v in out.items()}        # 負の添字がそのまま反りになる並び
CURL = _curls()
def _curl0():                                        # 親指の付け根(thumb0)の回転表。CURL と同じ添字
    out = {}
    for s in "LR":
        v = []
        for i in range(-NEG, STEPS + 1): fist(rig, s, i / STEPS); v.append(rig.pose.bones["thumb0." + s].rotation_quaternion.copy())
        fist(rig, s, 0.0); out[s] = v[NEG:] + v[:NEG]
    return out
CURL0 = _curl0()

def shapes(p):
    """小道具の部品を (種類, 小道具座標→部品座標, 半寸法) にする。筒は握る相手として中身の詰まった円柱とみなす"""
    out = []
    for kind, size, loc, color, *rot in p.parts:
        if kind == "cone": continue
        rr = rot[0] if rot else (0, 0, 0)
        M = Matrix.Translation(Vector(loc)) @ (RZ(rr[2]) @ RY(rr[1]) @ RX(rr[0])).to_4x4()
        out.append((kind, M.inverted(), Vector(size) / 2))
    return out
def depth(sh, q, r):
    """小道具座標の点 q を中心とする半径 r の球が、どれだけ食い込むか(m)。触れていなければ 0 以下"""
    best = -1.0
    for kind, Mi, h in sh:
        l = Mi @ q
        if kind == "box": d = Vector([abs(l[i]) - h[i] for i in range(3)])
        elif kind == "ball": best = max(best, r - (l.length - sum(h) / 3)); continue
        else: d = Vector((math.hypot(l.x / h.x, l.y / h.y) * min(h.x, h.y) - min(h.x, h.y), abs(l.z) - h.z, -1.0))
        outside = Vector([max(x, 0) for x in d]).length
        best = max(best, r - (outside if outside > 0 else max(d)))
    return best

def finger_pts(n, side, Hw, Tm, amt):
    """関節ごとの曲げ量 amt(刻み番号3つ)の指の、節ごとの点 [[中ほど, 先], ...](世界)"""
    names = [f"{n}{j}.{side}" for j in (1, 2, 3)]
    R = Hw.copy(); P = Tm + Hw @ (HEAD[names[0]] - HEAD["hand." + side]); out = []
    if n == "thumb":
        L0 = L3["thumb0." + side]; P = Tm + Hw @ (HEAD["thumb0." + side] - HEAD["hand." + side]); R = Hw @ (L0 @ CURL0[side][amt[0]].to_matrix() @ L0.inverted()); P = P + R @ (HEAD[names[0]] - HEAD["thumb0." + side])
    for j in range(3):
        q, loc = CURL[(n, side)][amt[j]][j]; L = L3[names[j]]
        if j == 0: P = P + Hw @ (L @ loc)
        R = R @ (L @ q.to_matrix() @ L.inverted())
        end = (HEAD[names[j + 1]] if j < 2 else B[names[2]].tail_local) - HEAD[names[j]]
        P2 = P + R @ end; out.append([P.lerp(P2, .5), P2]); P = P2
    return out
def touch(objs, pts):
    return max([depth(sh, Mi @ p, FR) for sh, Mi in objs for p in pts] or [-1.0])
def close_finger(n, side, Hw, Tm, objs, limit):
    """開いた指を limit(刻み番号)まで閉じる。当たった節より根元の関節は止める。戻り値 (関節ごとの刻み, 当たったか)"""
    amt = [0, 0, 0]; frozen = 0; hit = False
    for j in range(3):                                  # 伸ばしても入る節は、その関節を反らせて逃がす
        while amt[j] > -NEG and touch(objs, finger_pts(n, side, Hw, Tm, amt)[j]) > .0015: amt[j] -= 1; hit = True
    while frozen < 3:
        new = amt[:frozen] + [a + 1 if a < limit else a for a in amt[frozen:]]
        if new == amt: break
        pts = finger_pts(n, side, Hw, Tm, new)
        bad = [j for j in range(frozen, 3) if touch(objs, pts[j]) > .0015]
        if bad: hit = True; frozen = max(bad) + 1
        else: amt = new
    return amt, hit

def palm_clearance(a, frames):
    """持つ物が手のひらにめり込む分だけ、物を手のひら側へ離し、手を甲側へ引く(物の位置は変わらない)"""
    for p in a.props:
        sh = shapes(p); ts = [x[0] for x in p.keys]
        for hi, (t0, t1, side, off) in enumerate(p.holds):
            k0 = min(int(round(t0 * FPS)), len(frames) - 1); ow = frames[k0][0]["ow" + side]
            if ow is None: continue
            e = vchip(ts, [x[2] for x in p.keys], t0); rel = (ow[0].to_matrix().inverted() @ (RZ(e.z) @ RY(e.y) @ RX(e.x))).inverted()
            sx = 1 if side == "L" else -1; palm = [Vector((sx * d, y, 0)) for d in (.03, .05, .07) for y in (-.012, .012)]
            new = off.copy()
            while hi not in p.grips and off.z - new.z < .035 and max(depth(sh, rel @ (q - new), PR) for q in palm) > .001: new.z -= .003
            # 持つ前と離した後は、手のひらと反対の側へふくらむ道を通る(物を突き抜けない)
            for k, f in enumerate(frames):
                t = k / FPS; o = f[0]["ow" + side]
                u = (t - (t0 - 1.0)) / 1.0 if t0 > 0 and t < t0 else (t - t1) / .45 if t > t1 else -1
                if 0 < u < 1 and o is not None: f[3][side] -= (o[0].to_matrix() @ new).normalized() * .045 * math.sin(math.pi * u)
            if off.z == new.z: continue
            p.holds[hi] = (t0, t1, side, new)
            for k, f in enumerate(frames):
                t = k / FPS; w = (sm((t - t0 + .3) / .3) if t0 > 0 else 1.0) * (1 - sm((t - t1) / .3)); o = f[0]["ow" + side]
                if w > 0 and o is not None: f[3][side] += o[0].to_matrix() @ Vector((0, 0, off.z - new.z)) * w

WORST = {}
def grasp(a, frames, hands):
    """毎コマの指の曲げを決めてキーを打つ。戻り値 (直す前に指が物に入っていたコマ数, 直した後)"""
    n = len(frames); props = [(p, shapes(p)) for p in a.props]; before = after = 0; WORST.clear()
    for side in "LR":
        want = []; got = []; objs_k = []
        for k, (v, _, _, _) in enumerate(frames):
            t = k / FPS; Hw, Tm = hands[k][side]; centre = Tm + Hw @ Vector((.08 if side == "L" else -.08, 0, 0))
            near = []; held = 0.0
            for p, sh in props:
                if p.vis and not p.vis[0] <= t <= p.vis[1]: continue
                loc, q = p.world[k]; M = Matrix.Translation(loc) @ q.to_matrix().to_4x4(); Mi = M.inverted()
                s2 = [s for s in sh if ((M @ s[1].inverted()).translation - centre).length < s[2].length + .11]
                if s2: near.append((s2, Mi))
                for t0, t1, s, _ in p.holds:
                    if s == side: held = max(held, (1.0 if t0 <= 0 else sm((t - t0 + .15) / .25)) if t <= t1 else 1 - sm((t - t1) / .2))
            g = v["g" + side]; soft = max(0.0, 1 - abs(g - .3) / .3)
            amt = {m: min(1.0, g * (1 + (r - 1) * soft)) for m, r in RELAX.items()}
            if v["i" + side] is not None: amt["index"] = v["i" + side]
            w_, g_ = {}, {}
            for m, x in amt.items():
                base = round(x * STEPS); res = [base] * 3
                if near:
                    lim = round(min(1.0, x + .45 * held) * STEPS)
                    r, hit = close_finger(m, side, Hw, Tm, near, lim)
                    if hit: res = [round(base + (r[j] - base) * (1.0 if r[j] < base else held)) for j in range(3)]
                w_[m] = [base] * 3; g_[m] = res
            want.append(w_); got.append(g_); objs_k.append(near)
        for k in range(n):
            Hw, Tm = hands[k][side]; sm_ = {}
            for m in NAMES:                                           # 前後1コマの小さい方を取ってから均す(急な開閉を防ぐ)
                low = [[min(got[i][m][j] for i in range(max(h - 1, 0), min(h + 2, n))) for j in range(3)] for h in range(max(k - 1, 0), min(k + 2, n))]
                sm_[m] = [round(sum(x[j] for x in low) / len(low)) for j in range(3)]
            gw, gsol = grip_blend(a, side, k / FPS)
            if objs_k[k] and gw < .9:
                before += any(touch(objs_k[k], sum(finger_pts(m, side, Hw, Tm, want[k][m]), [])) > .003 for m in NAMES)
                bad = False
                for m in NAMES:
                    for j, pts in enumerate(finger_pts(m, side, Hw, Tm, sm_[m])):
                        d = touch(objs_k[k], pts)
                        if d <= .003: continue
                        bad = True
                        if d * 1000 > WORST.get(side + m + str(j), (0,))[0]: WORST[side + m + str(j)] = (round(d * 1000, 1), round(k / FPS, 2), sm_[m], want[k][m])
                after += bad
            for m in NAMES:
                for j in range(3):
                    pb = rig.pose.bones[f"{m}{j+1}.{side}"]; q, loc = CURL[(m, side)][sm_[m][j]][j]; pb.rotation_quaternion = q; pb.location = loc
            if frames[k][0]["s" + side]: spread(rig, side, frames[k][0]["s" + side])
            rig.pose.bones["thumb0." + side].rotation_quaternion = CURL0[side][sm_["thumb"][0]]
            for b, q in (gsol or {}).items():
                pb = rig.pose.bones[b]; pb.rotation_quaternion = pb.rotation_quaternion.slerp(q, gw); pb.location = pb.location * (1 - gw)
            for b in FINGERS:
                if b.endswith("." + side):
                    pb = rig.pose.bones[b]; pb.keyframe_insert("rotation_quaternion", frame=k + 1, group=b); pb.keyframe_insert("location", frame=k + 1, group=b)
    return before, after

# 自己点検: 開いた手の中指の付け根の先に置いた円柱は、指を閉じると当たる
_Hw, _T = Matrix.Identity(3), HEAD["hand.L"].copy()
_c = Matrix.Translation(HEAD["middle1.L"] + Vector((.012, 0, -.040))) @ RX(90).to_4x4()
_r = close_finger("middle", "L", _Hw, _T, [([("cyl", Matrix.Identity(4), Vector((.025, .025, .05)))], _c.inverted())], STEPS)
assert _r[1] and sum(_r[0]) < 3 * STEPS, _r
