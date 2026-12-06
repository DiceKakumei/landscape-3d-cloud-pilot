# 物ごとの持ち方。出典は リサーチ/2026-12-06_物の持ち方_手と指の位置.md。daily_grasp.py の後に exec する。
# 座標 (u, t, p) = (指先の方向, 親指側, 手のひら側)。原点は手首。指先を置く点を指ごとに指定し、関節角は数値探索で解く。
def H(side, v): return Vector(((1 if side == "L" else -1) * v[0], -v[1], -v[2]))

class Grip:
    """pos: 物の原点。axes: 物の軸 x/y/z のうち2つが手のどちらを向くか。tips: {指: 指先を置く点}。loose: {指: 点を持たない指の握り量}"""
    def __init__(s, name, side, pos, axes, tips, loose=None, w=None, phys=(), pose=None):
        s.name, s.side, s.tips, s.loose, s.w, s.phys, s.pose = name, side, tips, loose or {}, w or {}, phys, pose or {}; s.pos = H(side, pos); s.sol = None     # pose: 探索せず角度(度)を直接指定 {指: [付け根の曲げ, 横振り, 第2関節]} 親指は5つ。phys: 目標点なしで物に当たるまで閉じる指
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
            angles = {}
            for m in ("middle", "index", "ring", "pinky", "thumb"):
                tip = H(s.side, s.tips[m]) if m in s.tips else None
                if m in s.pose: best = (0.0, list(s.pose[m])); tip = None
                elif m in s.phys: best = (0, _close(m, s.side, objs)); tip = None
                elif tip is None: continue
                else: best = _search(m, s.side, tip, objs, rnd, s.w.get(m, .25), angles.get(LEAD.get(m)))
                angles[m] = best[1]
                rots, pts = _fk(m, s.side, best[1])
                sh, Mi = objs[0]; s.err[m] = (round(max(0.0, -depth(sh, Mi @ pts[-1], FR)) * 1000, 1), round(max(0.0, touch(objs, pts)) * 1000, 1))
                for n, R in rots:
                    L = L3[n]; s.sol[n] = (L.inverted() @ R @ L).to_quaternion()
            for m, x in s.loose.items():
                for j, (q, loc) in enumerate(CURL[(m, s.side)][round(x * STEPS)]): s.sol[f"{m}{j+1}.{s.side}"] = q.copy()
                if m == "thumb": s.sol["thumb0." + s.side] = CURL0[s.side][round(x * STEPS)].copy()
            GRIPS[s.name] = s.err
        return s.sol
GRIPS = {}                                                # {持ち方: {指: (指先と物のすき間mm, 食い込みmm)}}

# 探索する角度(度)の範囲。人差し指〜小指: 付け根の曲げ、付け根の横振り、第2関節(指先は第2関節の .65 倍)
# 親指: CM の屈曲、外転、回旋(Cooney 1981 の可動域 53/42/17度)、MP の曲げ、IP の曲げ
LIM = ((-15, 90), (-8, 8), (0, 105)); LIM_T = ((-23, 30), (-10, 32), (-12, 12), (-10, 60), (-10, 80))
ADDUCT = .65
LEAD = {"index": "middle", "ring": "middle", "pinky": "ring"}       # 隣の指と曲げをそろえる(指が1本ずつばらけない)
def _fk(m, side, v):
    """角度 v の指の、各関節の回転(骨格空間)と、節の点(手首原点の手の座標、最後が指先)"""
    mir = (lambda R: R) if side == "L" else (lambda R: MX @ R @ MX)
    rot = lambda a, ax: Matrix.Rotation(math.radians(a), 3, ax.normalized())
    if m == "thumb":
        names = ["thumb0." + side, "thumb1." + side, "thumb2." + side, "thumb3." + side]
        mc = HEAD["thumb1.L"] - HEAD["thumb0.L"]; palm = Vector((0, 0, -1)); ulnar = Vector((0, 1, 0))
        rots = [rot(v[1], mc.cross(palm)) @ rot(v[0], mc.cross(ulnar)) @ rot(v[2], mc)]
        for k, ang in ((1, v[3]), (2, v[4]), (3, v[4] * .65)):       # MP は v[3]、先の2節はまとめて IP
            d = B[f"thumb{k}.L"].tail_local - HEAD[f"thumb{k}.L"]; rots.append(rot(ang, d.cross(Vector((0, .7, -.7)))))
    else:
        names = [f"{m}{j}.{side}" for j in (1, 2, 3)]
        d = B[f"{m}3.L"].tail_local - HEAD[f"{m}1.L"]; d.z = 0; ax = Vector((0, 0, 1)).cross(d)
        dm = B["middle3.L"].tail_local - HEAD["middle1.L"]
        close = math.degrees(math.atan2(dm.y, dm.x) - math.atan2(d.y, d.x)) * ADDUCT     # 物を持つ指は中指へ寄る(指どうしが隣り合う)
        rots = [rot(close, Vector((0, 0, 1))) @ rot(v[0], ax) @ rot(v[1], Vector((0, 0, 1))), rot(v[2], ax), rot(v[3] if len(v) > 3 else v[2] * .65, ax)]
    rots = [mir(R) for R in rots]
    P = HEAD[names[0]] - HEAD["hand." + side]; R = Matrix.Identity(3); pts = []
    for j, n in enumerate(names):
        R = R @ rots[j]; end = (HEAD[names[j + 1]] if j + 1 < len(names) else B[n].tail_local) - HEAD[n]
        P2 = P + R @ end
        pts += [P.lerp(P2, u) for u in ((.5, 1.0) if j == 0 else (.25, .5, .75, 1.0))]; P = P2
    return list(zip(names, rots)), pts
def _close(m, side, objs, rates=(.25, .3, .2), lim=(90, 105, 70)):
    """案C: 腱で引くように MCP・PIP・DIP を同時に曲げ、節が物に当たったら、その関節と根元側を止める。指先の目標点は要らない。戻り値は _fk 用の角度 [MCP, 横振り, PIP, DIP]"""
    v = [0.0, 0.0, 0.0]; frozen = [False] * 3; cut = (0, 2, 6, 10)
    for _ in range(600):
        pts = _fk(m, side, [v[0], 0.0, v[1], v[2]])[1]
        for j in range(3):
            if any(depth(sh, Mi @ p, FR) > .0015 for sh, Mi in objs for p in pts[cut[j]:cut[j + 1]]): frozen[:j + 1] = [True] * (j + 1)
        free = [j for j in range(3) if not frozen[j] and v[j] < lim[j]]
        if not free: break
        for j in free: v[j] = min(lim[j], v[j] + rates[j])
    return [v[0], 0.0, v[1], v[2]]
def _search(m, side, tip, objs, rnd, wt, lead=None):      # 指先は必ず物の表面へ。tip はどの面かの目安
    lim = LIM_T if m == "thumb" else LIM
    def cost(v):
        pts = _fk(m, side, v)[1]; body = pts[2:] if m == "thumb" else pts            # 親指の中手骨は手のひらの中
        pen = sum(max(0.0, depth(sh, Mi @ p, FR - .0015)) for sh, Mi in objs for p in body)
        natural = sum(((x - (lo + hi) / 2) / (hi - lo)) ** 2 for x, (lo, hi) in zip(v, lim))
        near = sum(((v[i] - lead[i]) / (lim[i][1] - lim[i][0])) ** 2 for i in range(len(lim))) if lead else 0.0
        sh, Mi = objs[0]
        return abs(depth(sh, Mi @ pts[-1], FR)) + wt * (pts[-1] - tip).length + 2.0 * pen + .001 * natural + .006 * near
    pool = sorted(((cost(v), v) for v in ([rnd.uniform(*r) for r in lim] for _ in range(500))), key=lambda x: x[0])[:4]
    if lead: pool.append((cost(list(lead)), list(lead)))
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
assert _t.err["middle"][0] < 3 and _t.err["middle"][1] < 3, _t.err
GRIPS.clear()
