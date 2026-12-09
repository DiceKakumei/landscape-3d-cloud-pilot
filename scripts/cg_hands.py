"""接地の直し: 手を膝・缶・口に合わせて置き(腕の2関節IK)、顔の上下の向きをそろえる。
座標はリグ座標(前=-Y、人物の左=+X)。W=骨ごとの休止からの回転、P=関節の位置。
時間割の区間に書く: "pitch":[[秒,度]…] 顔の上向き角、"hands":{"R":[[秒,置き場]…],"L":[…]}
置き場: mocap(元の動きのまま) lap(膝の上) can_lap(缶を膝で持つ) can_mouth(缶を口へ) tab(缶のふたに指)"""
import math
from mathutils import Vector, Quaternion, Matrix

UP, FWD = Vector((0, 0, 1)), Vector((0, -1, 0))
FINGER = ("index", "middle", "ring", "pinky")
CURL = dict(lap=(14, 20, 14), tab=(25, 30, 20), can_lap=(32, 44, 30), can_mouth=(32, 44, 30), can=(40, 52, 38), phone1=(28, 40, 30), phone=(22, 30, 22))


def keys(ks, t):
    """[[秒,値]…] の t秒の (前の値, 次の値, 混ぜる割合)"""
    if t <= ks[0][0]: return ks[0][1], ks[0][1], 0.0
    for (a, x), (b, y) in zip(ks, ks[1:]):
        if a <= t < b:
            u = (t - a) / (b - a)
            return x, y, u * u * (3 - 2 * u)
    return ks[-1][1], ks[-1][1], 0.0


def subtree(R, n):
    out = [n]
    for b in R.order:
        if R.parent[b] in out: out.append(b)
    return out


def turn(R, W, P, n, q):
    """骨nから先を、nの付け根を中心に回す"""
    for b in subtree(R, n):
        W[b] = q @ W[b]
        if b != n: P[b] = P[R.parent[b]] + W[R.parent[b]] @ (R.head[b] - R.head[R.parent[b]])


def level_head(R, W, P, deg):
    f = W["head"] @ FWD
    axis = f.cross(UP)
    if axis.length > 1e-4: turn(R, W, P, "head", Quaternion(axis.normalized(), math.radians(deg) - math.asin(max(-1, min(1, f.z)))))


def frame(along, palm):
    a = along.normalized(); p = (palm - a * palm.dot(a)).normalized()
    return Matrix((a, p, a.cross(p))).transposed()


def hand_rot(R, s, along, palm):
    a0 = R.head["middle1." + s] - R.head["hand." + s]
    return (frame(along, palm) @ frame(a0, -UP).transposed()).to_quaternion()


def target(R, W, P, s, name, mouth):
    """置き場 → (手首の位置, 手の回転)"""
    side = 1 if s == "L" else -1
    grip = (R.head["middle1." + s] - R.head["hand." + s]).length - .012
    thigh = lambda q, u: P["thigh." + q].lerp(P["shin." + q], u)
    if name == "lap":
        along = (P["shin." + s] - P["thigh." + s]).normalized() + Vector((-.25 * side, 0, -.1))
        at = thigh(s, .62) + UP * .085 - along.normalized() * .05
        return at, hand_rot(R, s, along, -UP)
    can_rest = thigh("R", .6) + UP * (.052 + .062)
    if name == "tab":
        along = Vector((-1, -.15, -.35)).normalized()
        return can_rest + UP * .075 - along * .12, hand_rot(R, s, along, -UP)
    if name == "can_lap":
        palm = Vector((1, 0, 0)); along = FWD
        return can_rest - along * grip - palm * .036, hand_rot(R, s, along, palm)
    f = W["head"] @ FWD
    level = Vector((f.x, f.y, 0)).normalized()
    z = (-level * .9 - UP * .43).normalized()               # 缶の底→口の向き(口へ向かって25度下がる)
    n = (UP - z * z.z).normalized()
    center = mouth - UP * .029 + n * .023 + f * .003 - z * .053   # 取った口の点は唇より約3cm上(真横の描画で実測)
    palm = Vector((1, 0, 0)); palm = (palm - z * palm.dot(z)).normalized()
    along = palm.cross(z).normalized()
    return center - along * grip - palm * .036, hand_rot(R, s, along, palm)


def arm(R, W, P, s, wrist, q_hand, pole):
    up_, fore, hand = (f"{n}.{s}" for n in ("upper_arm", "forearm", "hand"))
    a = (R.head[fore] - R.head[up_]).length; b = (R.head[hand] - R.head[fore]).length
    S = P[up_]; v = wrist - S
    d = max(abs(a - b) + 1e-3, min(v.length, a + b - 1e-3)); u = v.normalized()
    c = (a * a + d * d - b * b) / (2 * a * d)
    perp = (pole - u * pole.dot(u)).normalized()
    elbow = S + u * (a * c) + perp * (a * math.sqrt(max(0.0, 1 - c * c)))
    turn(R, W, P, up_, (P[fore] - S).rotation_difference(elbow - S))
    turn(R, W, P, fore, (P[hand] - P[fore]).rotation_difference(S + u * d - P[fore]))
    turn(R, W, P, hand, q_hand @ W[hand].inverted())


def fingers(R, W, P, s, curl, w):
    axis = Vector((0, 1 if s == "L" else -1, 0))
    for fi, f in enumerate(FINGER):
        total = 0
        k = (.85, 1.0, 1.12, 1.25)[fi]   # 人差し指から小指へ曲がりを少しずつ変える(全部同じ角度に見えない)
        for i, deg in zip((1, 2, 3), [d_ * k for d_ in curl]):
            n = f"{f}{i}.{s}"
            if n not in R.map: continue
            total += deg
            want = W["hand." + s] @ Quaternion(axis, math.radians(total))
            turn(R, W, P, n, W[n].slerp(want, w) @ W[n].inverted())


def apply(R, W, P, seg, t, mouth_rest):
    if "pitch" in seg:
        x, y, w = keys(seg["pitch"], t)
        level_head(R, W, P, x + (y - x) * w)
    mouth = P["head"] + W["head"] @ (mouth_rest - R.head["head"])
    # 小物を持つ手は、指をその物に回す(元の動きの手は開いたまま)。時間割の hands で置き場を決めている手は除く
    if seg.get("prop"):
        kind, side_ = seg["prop"].split(".")
        sides = "LR" if kind == "phone" else side_
        for s_ in sides:
            if s_ not in seg.get("hands", {}):
                fingers(R, W, P, s_, CURL[kind], 1.0)
    for s, ks in seg.get("hands", {}).items():
        x, y, w = keys(ks, t)
        now = (P["hand." + s].copy(), W["hand." + s].copy())
        A = now if x == "mocap" else target(R, W, P, s, x, mouth)
        B = now if y == "mocap" else target(R, W, P, s, y, mouth)
        amount = (0 if x == "mocap" else 1 - w) + (0 if y == "mocap" else w)
        if amount < 1e-3: continue
        side = 1 if s == "L" else -1
        pole = Vector((.35 * side, .2, -.9))
        arm(R, W, P, s, A[0].lerp(B[0], w), A[1].slerp(B[1], w), pole)
        cx, cy = CURL.get(x, CURL["lap"]), CURL.get(y, CURL["lap"])
        fingers(R, W, P, s, [a + (b - a) * w for a, b in zip(cx, cy)], amount)
