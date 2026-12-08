"""fight.json(fight_choreo.pyの出力=2人の関節位置)をマネキン2体に移して描く。
引数: -- <fight.json> <出力フォルダ> <分割番号(総数は環境変数PARTS)> <コマ指定(空=分割ぶん)> <samples>"""
import bpy, sys, os, json, math
sys.path.append(os.path.dirname(__file__))
import anim_abys as A
import numpy as np
import fight_swords as S
import fight_props as P
from mathutils import Vector, Quaternion

M, X, Y, Z = A.M, A.X, A.Y, A.Z
perp = lambda v, a: v - a * (v.dot(a) / a.length_squared)
UPR = lambda up, r: (A.frame(up, r) @ A.frame(Z, X).transposed()).to_quaternion()


def pose(rig, j, scale, gaze=None):
    J, arm = rig.J, rig.arm
    mid = lambda k: (j[k + "L"] + j[k + "R"]) / 2
    up = mid("sh") - mid("hip")
    Qp = rig.put("pelvis", Quaternion(), UPR(up, j["hipR"] - j["hipL"]))
    Qs = rig.put("spine", Qp, UPR(up, j["shR"] - j["shL"]))
    look = UPR(j["top"] - j["head"], j["shR"] - j["shL"])
    if gaze:   # (相手の頭, 混ぜ具合): 顔を相手に向ける
        ahead = (gaze[0] - j["head"]).normalized()
        gup = perp(Z, ahead).normalized()
        look = look.slerp(UPR(gup, ahead.cross(gup)), gaze[1])
    Qn = rig.put("neck", Qs, Qs.slerp(look, 0.5))
    rig.put("head", Qn, look)
    for s, sx in (("L", -1), ("R", 1)):
        a, k, b, t = (j[n + s] for n in ("hip", "kn", "an", "toe"))
        bend = perp(k - a, b - a) / 0.05 + (t - b).normalized() * 0.5
        Qt = rig.seg(f"thigh.{s}", Qp, f"hip.{s}", f"kn.{s}", k - a, Y, perp(bend, k - a))
        Qsh = rig.seg(f"shin.{s}", Qt, f"kn.{s}", f"an.{s}", b - k, Y, perp(bend, b - k))
        rig.seg(f"foot.{s}", Qsh, f"an.{s}", f"toe.{s}", t - b, Z, perp(k - b, t - b))
        a, k, b = (j[n + s] for n in ("sh", "el", "wr"))
        bend = perp(k - a, b - a) / 0.05 + Qs @ Vector((0.25 * sx, -0.5, -0.2))
        Qu = rig.seg(f"upper_arm.{s}", Qs, f"sh.{s}", f"el.{s}", k - a, -Y, perp(bend, k - a))
        fore = (b - k).normalized()
        hd = (j["mid" + s] - b).normalized()
        side = perp(j["idx" + s] - j["pky" + s], hd).normalized()   # 親指側(右手は剣先の向き)
        rest_f, rest_h = J[f"wr.{s}"] - J[f"el.{s}"], A.hand_axes(J, s)[0]
        Qf = (A.frame(fore, side) @ A.frame(rest_f, Y).transposed()).to_quaternion()
        rig.put(f"forearm.{s}", Qu, Qf)
        Qh = rig.put(f"hand.{s}", Qf, (A.frame(hd, side) @ A.frame(rest_h, Y).transposed()).to_quaternion())
        M.curl(arm, s, 70, thumb=31)
        if s == "R":
            for name, gq in rig.grip.items(): arm.pose.bones[name].rotation_quaternion = gq
            held = Qh, side
    bpy.context.view_layer.update()
    # 腰を元の位置(水平)に置き、高さは「いちばん低い所」を床に合わせる(跳んでいる分は元の高さを足す)
    pb = arm.pose.bones
    low = min([min(pb[f"foot.{s}"].head.z - A.ANK, pb[f"foot.{s}"].tail.z - 0.02) for s in "LR"]
              + [pb[n].head.z - 0.08 for n in ("pelvis", "head", "hand.L", "hand.R", "shin.L", "shin.R")])
    air = max(0.0, min([j["an" + s].z - 0.1 * scale for s in "LR"] + [j["toe" + s].z - 0.03 * scale for s in "LR"]
                       + [j[n].z - 0.12 * scale for n in ("hips", "head", "wrL", "wrR", "knL", "knR")]))
    hips = pb["pelvis"].head
    arm.location = (j["hips"].x - hips.x * scale, j["hips"].y - hips.y * scale, -low * scale + air)
    Qh, side = held
    rest_h, n = A.hand_axes(J, "R")[:2]
    w = lambda v: Vector(arm.location) + v * scale
    snap = dict(pelvis=w(pb["pelvis"].head), chest=w(pb["spine"].head), neck=w(pb["neck"].head), head=w(pb["head"].head), top=w(pb["head"].tail))
    for s in "LR":
        for key, bone in (("sh", "upper_arm"), ("el", "forearm"), ("wr", "hand"), ("hip", "thigh"), ("kn", "shin"), ("an", "foot")):
            snap[key + s] = w(pb[f"{bone}.{s}"].head)
        snap["toe" + s] = w(pb[f"foot.{s}"].tail)
    grip = w(pb["hand.R"].head + Qh @ (rest_h * A.GRIP_D + n * A.GRIP_N))
    core = w(pb["spine"].head + Qs @ (Vector((0, 0.108, 1.32)) - J["waist"]))
    return dict(snap=snap, grip=grip, dir=(Qh @ Y).normalized(), edge=Qh @ rest_h, core=core, Qs=Qs.copy())


def two_hand(j, f, d, scale, J, q):
    """左手を、解いた剣の柄に添える関節に差し替える(qは混ぜ具合)"""
    S0 = f["snap"]["shL"]
    d = Vector(d).normalized()
    G = f["grip"] - d * 0.09 * scale
    hd = perp(G - S0, d).normalized()
    W = G - hd * 0.08 * scale
    a, b = (J["el.L"] - J["sh.L"]).length * scale, (J["wr.L"] - J["el.L"]).length * scale
    v = W - S0; n = v.normalized()
    L = max(abs(a - b) + 1e-3, min(v.length, a + b - 1e-3))
    x = (a * a - b * b + L * L) / (2 * L)
    pole = perp(Vector((0, 0, -1)) + (f["snap"]["shL"] - f["snap"]["shR"]) * 1.5, n).normalized()
    E = S0 + n * x + pole * math.sqrt(max(a * a - x * x, 0))
    j = dict(j)
    upper = (j["elL"] - j["shL"]).normalized().lerp((E - S0).normalized(), q).normalized() * a
    fore = (j["wrL"] - j["elL"]).normalized().lerp((S0 + n * L - E).normalized(), q).normalized() * b
    hand = (j["midL"] - j["wrL"]).normalized().lerp(hd, q).normalized() * 0.08
    thumb = (j["idxL"] - j["pkyL"]).normalized().lerp(d, q).normalized() * 0.04
    j["elL"] = j["shL"] + upper; j["wrL"] = j["elL"] + fore; j["midL"] = j["wrL"] + hand
    j["idxL"] = j["midL"] + thumb; j["pkyL"] = j["midL"] - thumb
    return j


def solve(R, hits, SB, W, lock):
    """剣の向きと鞭のしなりを、相手の体を避けて解く。当たる瞬間だけは刃が届く"""
    F = len(R["A"])
    caps = {w: S.capsules([f["snap"] for f in R[w]], s) for w, s in (("A", 1.0), ("B", SB))}
    own = {w: (c[0][:, :S.OWN], c[1][:, :S.OWN], c[2][:S.OWN]) for w, c in caps.items()}
    grip = {w: np.array([f["grip"] for f in R[w]]) for w in "AB"}
    margin = {w: np.full(F, 0.07) for w in "AB"}
    reach = {w: np.zeros(F, bool) for w in "AB"}
    for h in hits:
        if h["kind"] != "sword" or (h["who"] == "B" and abs(h["t"] - W(10.05)) < 0.01): continue   # この一撃は跳んでかわす
        n = round(h["t"] * A.FPS); w = h["who"]
        margin[w][n - 1:n + 2] = -0.03; reach[w][n - 1:n + 2] = True
    other = dict(A="B", B="A")
    d = {"B": S.solve_dirs(grip["B"], np.array([f["dir"] for f in R["B"]]), caps["A"], own["B"], 1.40 * SB, margin["B"], reach["B"])}
    red0, red1 = grip["B"] + d["B"] * 0.2, grip["B"] + d["B"] * 1.4 * SB
    # 鍔ぜり合いの瞬間は、脊椎剣を相手の大剣に届かせる
    to = (caps["B"][0].copy(), caps["B"][1].copy(), np.full(len(caps["B"][2]), 0.03))
    for h in hits:
        if h["kind"] != "guard": continue
        n = round(h["t"] * A.FPS)
        to[0][n - 1:n + 2], to[1][n - 1:n + 2] = red0[n - 1:n + 2, None], red1[n - 1:n + 2, None]
        reach["A"][n - 1:n + 2] = True
    guard = reach["A"] & (margin["A"] > 0)
    to_all = (np.where((guard)[:, None, None], to[0], caps["B"][0]), np.where(guard[:, None, None], to[1], caps["B"][1]), np.where(True, caps["B"][2], 0))
    d["A"] = S.solve_dirs(grip["A"], np.array([f["dir"] for f in R["A"]]), caps["B"], own["A"], 1.55, margin["A"], reach["A"], to_all)
    # 鍔ぜり合い: 2本が胸の上で交差するように向きを固定する
    for i in range(len(grip["A"])):
        q = lock[i]
        if q <= 0: continue
        meet = (grip["A"][i] + grip["B"][i]) / 2 + (0, 0, 0.55)
        for w in "AB":
            goal = meet + ((0.035, 0, 0) if w == "A" else (-0.035, 0, 0)) - grip[w][i]; goal /= np.linalg.norm(goal)
            v = d[w][i] * (1 - q) + goal * q; d[w][i] = v / np.linalg.norm(v)
        reach["A"][i] = reach["A"][i] or q > 0.5
    red0, red1 = grip["B"] + d["B"] * 0.2, grip["B"] + d["B"] * 1.4 * SB
    # 鞭は相手の大剣にも当たって止まる
    foe = (np.concatenate([caps["B"][0], red0[:, None]], 1), np.concatenate([caps["B"][1], red1[:, None]], 1), np.append(caps["B"][2], 0.03))
    chain = S.whip(grip["A"], d["A"], foe, own["A"], np.where(reach["A"], -0.03, 0.04), stiffen=reach["A"])
    return caps, grip, d, chain


def report(R, hits, caps, grip, d, chain, SB, W):
    """当たりの位置を決め、剣のめり込みを数える"""
    F = len(chain)
    red = grip["B"][:, None, :] + d["B"][:, None, :] * np.linspace(0.12, 1.40 * SB, 16)[None, :, None]
    foot = {w: np.array([[f["snap"][k] for k in ("toeL", "toeR", "anL", "anR")] for f in R[w]]) for w in "AB"}
    out = []
    for h in hits:
        n = round(h["t"] * A.FPS); w = h["who"]; v = "B" if w == "A" else "A"
        if h["kind"] == "guard":
            best = min((float(np.linalg.norm(chain[f][i] - red[f][j])), f, i, j) for f in range(n - 2, n + 3) for i in range(3, S.NODES) for j in range(16))
            gap, f, i, j = best; at = (chain[f][i] + red[f][j]) / 2
        else:
            pts = foot[w] if h["kind"] == "foot" else (chain if w == "A" else red)
            if h["kind"] == "foot":
                c = S.clearance(pts[n - 3:n + 4], (caps[v][0][n][None], caps[v][1][n][None], caps[v][2]))
                k, i = np.unravel_index(c.argmin(), c.shape); gap, at = float(c[k, i]), pts[n - 3 + k, i]
            else:
                _, at, gap = S.contact(pts, caps[v], n, 1)
        dodge = w == "B" and abs(h["t"] - W(10.05)) < 0.01
        print(f"HIT {w} {h['kind']:5s} t={h['t']:5.2f} gap={gap:+.2f}{' (dodge)' if dodge else ''}")
        if not dodge: out.append(dict(h, frame=n, at=[float(x) for x in at], gap=gap))
    for name, blade, v in (("A-spine", chain[:, 3:], "B"), ("B-sword", red, "A")):
        deep = [(f, float(S.clearance(blade[f], (caps[v][0][f], caps[v][1][f], caps[v][2])).min())) for f in range(F)]
        bad = [f for f, c in deep if c < -0.05]
        print(f"PEN {name}: frames deeper than 5cm = {len(bad)} worst={min(c for _, c in deep):+.2f} {bad[:40]}")
    return out, red


# カメラ: (開始秒, 基準(mid/A/B), 位置始, 位置終, 注視の高さ, レンズ)。柱がx=±8にあるのでx<7.6
CAMS = [(0.0, "mid", (7.4, -1.0, 1.8), (7.4, 0.0, 1.5), 1.0, 28),
        (2.0, "B", (3.0, -4.2, 0.7), (2.4, -3.6, 0.8), 1.3, 34),
        (4.9, "mid", (7.4, 0.0, 1.2), (6.4, 0.0, 1.2), 1.05, 30),
        (6.5, "mid", (5.4, -2.4, 1.5), (5.8, -1.0, 1.4), 1.1, 38),
        (9.3, "mid", (6.0, 1.8, 0.7), (6.0, 0.8, 0.8), 1.05, 38),
        (11.9, "mid", (7.4, -1.5, 1.8), (7.0, -0.5, 1.5), 1.05, 32),
        (14.2, "A", (3.4, 1.0, 0.7), (2.9, 0.7, 1.0), 1.0, 42),
        (17.6, "mid", (5.6, -2.8, 1.7), (6.0, -1.6, 1.5), 1.05, 36),
        (20.75, "mid", (6.8, -0.8, 0.55), (6.4, 0.6, 0.7), 1.15, 32),
        (23.2, "mid", (4.4, -3.4, 2.4), (3.0, -4.2, 1.8), 0.7, 36)]


def cameras(W, ls, le):
    """元の時刻のカメラをずらし、抜刀と鍔ぜり合いのカットを足す"""
    out = [(0.0, "A", (1.0, 2.7, 1.35), (0.5, 2.2, 1.35), 1.25, 45),
           (2.4, "A", (2.2, 2.4, 1.1), (3.4, 1.4, 0.8), 1.15, 34)]
    out += [(W(c[0]) if c[0] else 5.5,) + c[1:] for c in CAMS]
    out += [(ls, "mid", (3.3, -0.9, 1.5), (3.0, 0.7, 1.45), 1.3, 45),
            (ls + 1.4, "mid", (2.7, 1.4, 0.7), (2.5, 0.0, 0.9), 1.35, 40),
            (le, "mid", (5.8, -1.6, 1.4), (6.0, -1.0, 1.4), 1.1, 38)]
    return sorted(out, key=lambda c: c[0])


def main():
    path, outdir, part, frames, samples = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(outdir, exist_ok=True)
    raw = json.load(open(path)); hits, two, marks = raw.pop("hits"), raw.pop("two"), raw.pop("marks")
    W = lambda t: t + marks["off"] + (marks["lockLen"] if t > marks["lockAt"] else 0)
    ls = marks["lockAt"] + marks["off"]; le = ls + marks["lockLen"]
    cams = cameras(W, ls, le)
    pull0, pull1 = (round(x * A.FPS) for x in marks["pull"])
    data = {w: [{k: Vector(v) for k, v in f.items()} for f in fr] for w, fr in raw.items()}
    total = len(data["A"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    objs, arm = M.build()
    A.stage()
    core = A.make_core()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    rig = A.Rig(arm)
    foe_base, foe_arm = A.make_foe()
    foe_arm.parent = None; bpy.data.objects.remove(foe_base)
    foe_rig = A.Rig(foe_arm)
    SB = 1.18
    nodes, foe_sword, crack = P.spine_sword(), P.great_sword(), P.chest_crack()
    foe_arm.scale = (SB,) * 3; foe_sword.scale = (SB,) * 3

    def anchor(kind, i):   # 前後0.4秒の平均でカメラの揺れを抑える
        win = range(max(i - 10, 0), min(i + 11, total))
        whos = "AB" if kind == "mid" else kind
        p = sum((data[w][k]["hips"] for k in win for w in whos), Vector()) / (len(win) * len(whos))
        return Vector((p.x, p.y, 0))

    R = dict(A=[], B=[])
    for i in range(total):
        f, t = i + 1, i / A.FPS
        R["A"].append(pose(rig, data["A"][i], 1.0))
        R["B"].append(pose(foe_rig, data["B"][i], SB))
        core.location = R["A"][i]["core"]
        surge = max(0.0, min((t - W(15.4)) / 1.0, 1.0, (W(19.0) - t) / 1.5))
        drawing = max(0.0, min((t - 0.3) / 0.8, 1.0, (4.8 - t) / 0.8))
        core.scale = (0.6 + 2.8 * surge + 1.6 * drawing,) * 3
        opened = max(0.12, min((t - 0.2) / 0.9, 1.0)) if t < 4.3 else max(0.55, 1.0 - (t - 4.3))
        crack.location, crack.rotation_quaternion = R["A"][i]["core"], R["A"][i]["Qs"]
        crack.scale = (opened * (1 + 0.5 * drawing + 0.4 * surge), 1.0, 0.6 + 0.4 * opened + 0.2 * drawing)
        for p in ("location", "rotation_quaternion", "scale"): crack.keyframe_insert(p, frame=f)
        for o in (arm, foe_arm):
            for pb in o.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=f)
            o.keyframe_insert("location", frame=f)
        for p in ("location", "scale"): core.keyframe_insert(p, frame=f)
        k = max(n for n, c in enumerate(cams) if c[0] <= t)
        t0, kind, p0, p1, h, lens = cams[k]
        t1 = cams[k + 1][0] if k + 1 < len(cams) else total / A.FPS
        u = (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u)
        base = anchor(kind, i)
        pos = base + Vector(p0).lerp(Vector(p1), u)
        pos.x = min(pos.x, 7.6)
        cam.location = pos
        cam.rotation_euler = (base + Vector((0, 0, h)) - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        for p in ("location", "rotation_euler"): cam.keyframe_insert(p, frame=f)
        cam.data.keyframe_insert("lens", frame=f)

    lock = [max(0.0, min((i / A.FPS - ls + 0.2) / 0.25, 1.0, (le + 0.1 - i / A.FPS) / 0.25)) for i in range(total)]
    caps, grip, d, chain = solve(R, hits, SB, W, lock)
    # 受けと鍔ぜり合いは左手も柄へ(剣の向きが決まってから腕を置き直す)
    for w, rg, sc_, ob in (("A", rig, 1.0, arm), ("B", foe_rig, SB, foe_arm)):
        gaps = []
        for i in range(total):
            if two[w][i] <= 0.01: continue
            other = data["B" if w == "A" else "A"][i]
            res = pose(rg, two_hand(data[w][i], R[w][i], d[w][i], sc_, rg.J, two[w][i]), sc_, gaze=(other["head"], two[w][i]))
            if two[w][i] > 0.95: gaps.append(((res["snap"]["wrL"] - R[w][i]["grip"]).length / sc_, i))
            for pb in ob.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=i + 1)
        print(f"TWO {w}: frames={len(gaps)} worst={max(gaps)[0]:.2f}m at {max(gaps)[1]} far={[i for g, i in gaps if g > 0.2][:30]}")
    # 抜刀: 手と胸の割れ目の間に出ている分だけ見せ、最後に残りが胸の前を回って抜け出る
    seg = S.LEN / (S.NODES - 1)
    shown = np.ones((total, S.NODES), bool)
    shown[:pull0] = False
    along = np.arange(S.NODES) * seg
    release = 11
    for i in range(pull0, min(pull1 + release, total)):
        g, core_at = grip["A"][i], np.array(R["A"][i]["core"])
        D = max(float(np.linalg.norm(core_at - g)), 1e-3)
        u = (core_at - g) / D
        q = 0.0 if i < pull1 else (i - pull1) / release
        q = q * q * (3 - 2 * q)
        t = np.diff(chain[i], axis=0) / seg
        front = np.array(R["A"][i]["Qs"] @ Y)
        t = u * (1 - q) ** 2 + front * 2 * q * (1 - q) + t * q ** 2
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-6)[:, None]
        chain[i] = np.concatenate([g[None], g + np.cumsum(t * seg, axis=0)])
        shown[i] = along < D + 0.03 + (S.LEN - D) * min(1.0, q * 1.5)
    own_a = (caps["A"][0][:, :S.OWN], caps["A"][1][:, :S.OWN], caps["A"][2][:S.OWN])
    chain = S.unstick(chain, caps["B"], own_a, pull1 + release)
    hits, red = report(R, hits, caps, grip, d, chain, SB, W)
    # 肋骨: 各節の向きを出してから、体にかからないひねりと畳み具合を解く
    tans = np.zeros((total, S.NODES, 3)); sides = np.zeros((total, S.NODES, 3))
    for i in range(total):
        pts = [Vector(p) for p in chain[i]]
        side = R["A"][i]["edge"]
        if lock[i]:   # 鍔ぜり合い中は肋骨を相手の顔と反対・カメラの奥へ向ける
            dv = Vector(d["A"][i])
            side = side.normalized().lerp(Vector((-1.0, -dv.z * 0.5, dv.y * 0.5)).normalized(), lock[i])
        for n in range(S.NODES):
            tan = pts[min(n + 1, S.NODES - 1)] - pts[max(n - 1, 0)]
            if tan.length < 1e-4: tan = Vector(R["A"][i]["dir"])
            side = perp(side, tan).normalized()   # 前の節の向きを引き継いで、肋骨がねじれないように
            tans[i][n], sides[i][n] = tan.normalized(), side
    drawn_until = pull1 + release
    judged = shown.copy(); judged[:drawn_until] = False   # 抜刀中は胸から出てくるので数えない
    count = lambda sd, fold: [i for i in range(drawn_until, total)
                              if S.rib_depth(S.rib_points(chain[i], tans[i], sd[i], fold[i]), i, caps["B"], own_a)[judged[i]].min() < -0.02]
    raw = count(sides, np.ones((total, S.NODES)))
    # 手元で当たりを調べて直せるように、解く前の材料を書き出す
    np.savez_compressed("debug.npz", chain=chain, tans=tans, sides=sides, judged=judged,
                        fa=caps["B"][0], fb=caps["B"][1], fr=caps["B"][2], oa=own_a[0], ob=own_a[1], orad=own_a[2], start=drawn_until)
    sides, fold = S.ribs(chain, tans, sides, caps["B"], own_a, judged)
    left = count(sides, fold)
    print(f"RIB: frames deeper than 2cm before={len(raw)} after={len(left)} {left[:30]} folded_node_frames={int((fold[judged] < 0.7).sum())}")
    for i in range(total):
        for n, o in enumerate(nodes):
            q = P.aim(Vector(tans[i][n]), Vector(sides[i][n]))
            if i: q.make_compatible(o.rotation_quaternion)
            o.location, o.rotation_quaternion = Vector(chain[i][n]), q
            o.scale = (float(fold[i][n]), 1, 1) if shown[i][n] else (0, 0, 0)
            for p in ("location", "rotation_quaternion", "scale"): o.keyframe_insert(p, frame=i + 1)
        foe_sword.location = Vector(grip["B"][i])
        q = P.aim(Vector(d["B"][i]), R["B"][i]["edge"])
        if i: q.make_compatible(foe_sword.rotation_quaternion)
        foe_sword.rotation_quaternion = q
        for p in ("location", "rotation_quaternion"): foe_sword.keyframe_insert(p, frame=i + 1)

    # 効果の材料と、効果音の時刻表
    tipA = [Vector(c[-1]) for c in chain]; midA = [Vector(c[17]) for c in chain]
    tipB = [Vector(p[-1]) for p in red]; midB = [Vector(p[9]) for p in red]
    toes = {w: {s: [f["snap"]["toe" + s] for f in R[w]] for s in "LR"} for w in "AB"}
    ankles = {w: {s: [f["snap"]["an" + s] for f in R[w]] for s in "LR"} for w in "AB"}
    kicks = []
    for h in hits:
        if h["kind"] != "foot": continue
        w, n = h["who"], h["frame"]
        leg = max("LR", key=lambda s: sum((toes[w][s][k] - toes[w][s][k - 1]).length for k in range(n - 6, n + 1)))
        kicks.append((w, leg, n))

    sfx = [dict(t=W(2.1), kind="roar"), dict(t=W(15.5), kind="aura"), dict(t=W(13.8), kind="thud"), dict(t=W(22.7), kind="thud"),
           dict(t=0.3, kind="aura"), dict(t=1.0, kind="flesh_tear"), dict(t=1.45, kind="bone"), dict(t=2.6, kind="bone"), dict(t=3.4, kind="swing_whip"),
           dict(t=3.8, kind="draw"), dict(t=ls, kind="grind", dur=marks["lockLen"]), dict(t=le - 0.05, kind="clash")]
    for tip, swing in ((tipA, "swing_whip"), (tipB, "swing")):
        sp = [0.0] + [(tip[k] - tip[k - 1]).length for k in range(1, total)]
        last = -99
        for k in range(pull1 + 8, total - 1):
            if ls - 0.1 < k / A.FPS < le: continue
            if sp[k] > 0.2 and sp[k] == max(sp[max(k - 5, 0):k + 6]) and k - last > 7:
                sfx.append(dict(t=k / A.FPS, kind=swing, gain=min(1.0, sp[k] / 0.6))); last = k
    sfx += [dict(t=h["frame"] / A.FPS, kind=dict(guard="clash", sword="slash", foot="kick")[h["kind"]]) for h in hits]
    sfx += [dict(t=n / A.FPS - 0.15, kind="swing", gain=1.0) for _, _, n in kicks]
    json.dump(sfx, open("events.json", "w"))

    def effects(i):
        P.clear()
        if i > pull1 + 6 and not lock[i]: P.trail(midA, tipA, i, (0.55, 0.22, 1.0), 2.4)
        if not lock[i]: P.trail(midB, tipB, i, (1.0, 0.30, 0.04), 2.4)
        if lock[i] > 0.6:   # 刃がこすれる火花
            meet = Vector((grip["A"][i] + grip["B"][i]) / 2) + Vector((0, 0, 0.55))
            for back in (0, 3, 6):
                n = (i - back) // 3 * 3
                P.burst(meet, i - n, 900 + n, (1.0, 0.65, 0.2), cam.location, size=0.38)
        if pull0 <= i <= pull1:   # 胸の割れ目から噴く光の粒
            for back in (0, 5):
                n = (i - back) // 5 * 5
                P.burst(R["A"][i]["core"], i - n, 700 + n, (0.55, 0.2, 1.0), cam.location, size=0.28)
        for w, leg, n in kicks:
            if n - 7 <= i <= n + 3: P.trail(ankles[w][leg], toes[w][leg], i, (0.55, 0.80, 1.0), 4.0, length=7, force=1.0)
        for k, h in enumerate(hits):
            color = (0.65, 0.35, 1.0) if h["who"] == "A" else (1.0, 0.45, 0.08)
            if h["kind"] == "guard": color = (1.0, 0.75, 0.30)
            P.burst(Vector(h["at"]), i - h["frame"], 100 + k, color, cam.location,
                    size=dict(guard=0.7, sword=1.1, foot=1.5)[h["kind"]], slash=h["kind"] == "sword")

    sc.render.fps = A.FPS; sc.frame_start = 1; sc.frame_end = total
    print("TOTAL", total)
    r = sc.render
    r.engine = "CYCLES"; sc.cycles.transparent_max_bounces = 32; sc.cycles.samples = int(samples); sc.cycles.use_denoising = True; r.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    r.resolution_x, r.resolution_y = 960, 540
    part = int(part)
    N = int(os.environ.get("PARTS", "16"))
    for n in ([int(x) for x in frames.split(",")] if frames else range(total * part // N + 1, total * (part + 1) // N + 1)):
        sc.frame_set(n)
        effects(n - 1)
        r.filepath = os.path.abspath(f"{outdir}/f{n:04d}.png")
        bpy.ops.render.render(write_still=True)


main()
