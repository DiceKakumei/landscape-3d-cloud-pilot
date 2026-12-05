# 物ごとの持ち方。出典は リサーチ/2026-12-06_物の持ち方_手と指の位置.md。daily_grasp.py の後に exec する。
# 座標 (u, t, p) = (指先の方向, 親指側, 手のひら側)。原点は手首。指先を置く点を指ごとに指定し、関節角は数値探索で解く。
def H(side, v): return Vector(((1 if side == "L" else -1) * v[0], -v[1], -v[2]))

class Grip:
    """pos: 物の原点。axes: 物の軸 x/y/z のうち2つが手のどちらを向くか。tips: {指: 指先を置く点}。loose: {指: 点を持たない指の握り量}"""
    def __init__(s, name, side, pos, axes, tips, loose=None):
        s.name, s.side, s.tips, s.loose = name, side, tips, loose or {}; s.pos = H(side, pos); s.sol = None
        v = {k: H(side, x).normalized() for k, x in axes.items()}
        a, b = sorted(v); v[b] = (v[b] - v[a] * v[a].dot(v[b])).normalized()
        for k, i, j in (("x", "y", "z"), ("y", "z", "x"), ("z", "x", "y")):
            if k not in v: v[k] = v[i].cross(v[j])
        s.R = Matrix((v["x"], v["y"], v["z"])).transposed()
    def key(s, fr, at, rot=None):
        """物を座標系 fr の位置 at・向き rot(行列)に置く手首のキー。a.k(t, **G.key(...)) で使う"""
        Rh = (rot or Matrix.Identity(3)) @ s.R.inverted(); rf = Vector((1 if s.side == "L" else -1, 0, 0))
        return {"h" + s.side: (fr, tuple(Vector(at) - Rh @ s.pos)), "o" + s.side: (fr, tuple(Rh @ rf), tuple(Rh @ Vector((0, 0, -1))))}
    def hand(s, fr, at, f, n):
        """手の向き(指の向き f、手のひら n)を決めて、物の原点を at に置く手首のキー"""
        rf = Vector((1 if s.side == "L" else -1, 0, 0)); Rh = hand_basis(Vector(f), Vector(n)) @ hand_basis(rf, Vector((0, 0, -1))).inverted()
        return s.key(fr, at, Rh @ s.R)
    def solve(s, parts):
        if s.sol is None:
            p = Prop("_g", parts); objs = [(shapes(p), (Matrix.Translation(s.pos) @ s.R.to_4x4()).inverted())]
            s.sol, s.err = {}, {}; rnd = random.Random(s.name)
            for m in NAMES:
                tip = H(s.side, s.tips[m]) if m in s.tips else None
                if tip is None: continue
                best = _search(m, s.side, tip, objs, rnd)
                rots, pts = _fk(m, s.side, best[1])
                s.err[m] = (round((pts[-1] - tip).length * 1000, 1), round(max(0.0, touch(objs, pts)) * 1000, 1))
                for j, R in enumerate(rots):
                    L = L3[f"{m}{j+1}.{s.side}"]; s.sol[f"{m}{j+1}.{s.side}"] = (L.inverted() @ R @ L).to_quaternion()
            for m, x in s.loose.items():
                for j, (q, loc) in enumerate(CURL[(m, s.side)][round(x * STEPS)]): s.sol[f"{m}{j+1}.{s.side}"] = q.copy()
            GRIPS[s.name] = s.err
        return s.sol
GRIPS = {}                                                # {持ち方: {指: (指先のずれmm, 食い込みmm)}}

# 探索する角度(度)の範囲。人差し指〜小指: 付け根の曲げ、付け根の横振り、第2関節(指先は第2関節の .65 倍)。親指: 付け根 X,Y,Z と先2関節の曲げ倍率
LIM = ((-15, 90), (-20, 20), (0, 105)); LIM_T = ((-10, 85), (-45, 30), (-20, 80), (-.5, 3.0))
def _fk(m, side, v):
    """角度 v の指の、各関節の回転(骨格空間)と、節の点(手首原点の手の座標、最後が指先)"""
    names = [f"{m}{j}.{side}" for j in (1, 2, 3)]; mir = (lambda R: R) if side == "L" else (lambda R: MX @ R @ MX)
    if m == "thumb":
        x, y, z = [math.radians(a) for a in v[:3]]
        rots = [Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(x, 3, "X")]
        for i in (1, 2):
            x, y, z = [math.radians(a * v[3]) for a in THUMB[3 * i:3 * i + 3]]
            rots.append(Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(x, 3, "X"))
    else:
        d = B[f"{m}3.{side}"].tail_local - HEAD[names[0]]; d.x *= (1 if side == "L" else -1); d.z = 0
        ax = Vector((0, 0, 1)).cross(d).normalized(); a, b, c = [math.radians(a) for a in v]
        rots = [Matrix.Rotation(a, 3, ax) @ Matrix.Rotation(b, 3, "Z"), Matrix.Rotation(c, 3, ax), Matrix.Rotation(c * .65, 3, ax)]
    rots = [mir(R) for R in rots]
    P = HEAD[names[0]] - HEAD["hand." + side]; R = Matrix.Identity(3); pts = []
    for j in range(3):
        R = R @ rots[j]; end = (HEAD[names[j + 1]] if j < 2 else B[names[2]].tail_local) - HEAD[names[j]]
        P2 = P + R @ end
        pts += [P.lerp(P2, u) for u in ((.5, 1.0) if j == 0 else (.25, .5, .75, 1.0))]; P = P2
    return rots, pts
def _search(m, side, tip, objs, rnd):
    lim = LIM_T if m == "thumb" else LIM
    def cost(v):
        pts = _fk(m, side, v)[1]
        pen = sum(max(0.0, depth(sh, Mi @ p, FR - .0015)) for sh, Mi in objs for p in pts)
        natural = sum(((x - (lo + hi) / 2) / (hi - lo)) ** 2 for x, (lo, hi) in zip(v, lim))
        return (pts[-1] - tip).length + 2.0 * pen + .001 * natural
    pool = sorted(((cost(v), v) for v in ([rnd.uniform(*r) for r in lim] for _ in range(500))), key=lambda x: x[0])[:4]
    out = []
    for c, v in pool:
        step = .12
        while step > .004:
            moved = False
            for i, (lo, hi) in enumerate(lim):
                for d in (step, -step):
                    w = list(v); w[i] = min(hi, max(lo, w[i] + d * (hi - lo))); cw = cost(w)
                    if cw < c: c, v, moved = cw, w, True; break
            if not moved: step /= 2
        out.append((c, v))
    return min(out, key=lambda x: x[0])

def grip_blend(a, side, t):
    """時刻 t にその手が使う持ち方と強さ (0..1)。持つ少し前から指を形にする"""
    uses = [(p.holds[i][0], p.holds[i][1], g, p.parts) for p in a.props for i, g in p.grips.items()] + a.grips
    best = (0.0, None)
    for t0, t1, g, parts in uses:
        if g.side != side: continue
        w = (1.0 if t0 <= 0 else sm((t - t0 + .35) / .4)) if t <= t1 else 1 - sm((t - t1) / .25)
        if w > best[0]: best = (w, g.solve(parts))
    return best

# 自己点検: 手のひらの先に置いた筒の裏側の点へ、中指は食い込まずに届く
_t = Grip("selftest", "R", (.062, 0, .043), {"x": (1, 0, 0), "z": (0, 1, 0)}, {"middle": (.095, 0, .063)})
_t.solve([("cyl", (.062, .062, .095), (0, 0, 0), "white")])
assert _t.err["middle"][0] < 12 and _t.err["middle"][1] < 3, _t.err
GRIPS.clear()

import json
_n = ["hand"] + [f"{m}{j}" for m in NAMES for j in (1, 2, 3)]
print("BONES " + json.dumps({"head": {f"{b}.{s}": list(HEAD[f"{b}.{s}"]) for b in _n for s in "LR"}, "tail": {f"{m}3.{s}": list(B[f"{m}3.{s}"].tail_local) for m in NAMES for s in "LR"}, "NAMES": list(NAMES)}), flush=True)
