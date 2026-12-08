"""振り付け: motions.json → fight.json(24fpsの2人の関節位置)。A=アビスベル(+Y向き)、B=相手(-Y向き)"""
import json, math
from PIL import Image, ImageDraw
C = json.load(open("motions.json"))
FPS, DUR, SCALE = 24, 27.0, dict(A=1.0, B=1.18)
LOOP = ("idle", "idle (4)", "run", "walk", "crouch idle", "block idle")
add = lambda a, b: [x + y for x, y in zip(a, b)]
sub = lambda a, b: [x - y for x, y in zip(a, b)]
mul = lambda a, k: [x * k for x in a]
mix = lambda a, b, u: [x + (y - x) * u for x, y in zip(a, b)]
unit = lambda a: mul(a, 1 / (math.sqrt(sum(x * x for x in a)) or 1))

# (開始秒, クリップ, オプション) hit=(当たる秒, クリップ内の秒, 当てる部位) 部位: sword=相手の体 / guard=相手の剣 / foot
def atk(T, clip, th, kind="sword", speed=1.0):
    return (T - th / speed, clip, dict(hit=(T, kind), speed=speed))
A = [(0, "idle (4)", {}), (5.0, "run", {}), atk(6.0, "attack (2)", 0.63, "guard"), (6.95, "block (2)", {}),
     atk(8.55, "slash (3)", 0.83, "guard"), (9.65, "jump (2)", {}), atk(11.2, "kick", 0.55, "foot"), (11.95, "idle (4)", {}),
     (13.25, "impact (2)", dict(push=-2.0, lift=0.45)), (14.2, "crouch idle", {}), (15.4, "power up", {}),
     atk(18.4, "attack (3)", 0.77), atk(19.8, "slash", 0.60), atk(21.9, "attack", 1.15), (23.2, "idle (4)", {}), (24.4, "sheath sword 1", {}), (25.7, "idle (4)", {})]
B = [(0, "idle (4)", {}), (2.0, "power up", {}), (4.9, "run", {}), (5.75, "block", {}), atk(7.2, "slash", 0.60, "guard"),
     (8.3, "block (2)", {}), atk(10.05, "slash (5)", 0.60), (11.2, "impact (3)", dict(push=-1.9, lift=0.3)), (11.9, "idle (4)", {}),
     atk(13.25, "slash (4)", 1.33), (14.9, "idle (4)", {}), (16.3, "walk", dict(speed=0.8)), (17.3, "idle (4)", {}),
     (18.4, "impact (2)", dict(push=-1.1, lift=0.15)), (19.8, "impact", dict(push=-1.0, lift=0.15)), (21.9, "death", dict(push=-1.8, lift=0.5))]

OFF, LOCK, LAT = 5.5, 2.8, 8.7   # 冒頭の抜刀の長さ、鍔ぜり合いの長さ、それを挟む元の時刻
def warp(segs):
    out = [(0, "idle (4)", {})]
    for start, clip, o in segs:
        sh = OFF + (LOCK if (o["hit"][0] if "hit" in o else start) > LAT else 0)
        o2 = dict(o)
        if "hit" in o: o2["hit"] = (o["hit"][0] + sh, o["hit"][1])
        out.append((start + sh, clip, o2))
    out.append((LAT + OFF, "block idle", {}))
    return sorted(out, key=lambda s: s[0])
A, B = warp(A), warp(B)
DUR += OFF + LOCK

def fill(segs):
    """単発の動きが終わって次まで間があくと固まるので、構え(idle)を挟む"""
    out = []
    for i, (start, clip, o) in enumerate(segs):
        out.append((start, clip, o))
        if clip in LOOP or clip.startswith("death") or i + 1 == len(segs): continue
        end = start + (len(C[clip]["frames"]) - 1) / C[clip]["fps"] / o.get("speed", 1.0)
        if segs[i + 1][0] - end > 0.2: out.append((end, "idle (4)", {}))
    return out
A, B = fill(A), fill(B)


def rot(p, who):   # クリップの前は-Y。Aは+Yを向かせる
    return [-p[0], -p[1], p[2]] if who == "A" else list(p)

def frame_at(clip, t):
    c = C[clip]; F = c["frames"]; x = t * c["fps"]
    if clip in LOOP: x %= len(F) - 1
    x = max(0, min(x, len(F) - 1.001)); i = int(x)
    return {k: mix(F[i][k], F[i + 1][k], x - i) for k in F[0]}

def pose(who, seg, t):
    """腰からの相対姿勢と、クリップ開始からの腰の移動"""
    start, clip, o = seg
    f = frame_at(clip, (t - start) * o.get("speed", 1.0)); f0 = C[clip]["frames"][0]
    h = f["hips"]
    rel = {k: rot(sub(v, [h[0], h[1], 0]), who) for k, v in f.items()}
    move = sub(h, f0["hips"])
    if clip in LOOP and clip in ("run", "walk"):
        c = C[clip]; n = len(c["frames"]) - 1
        laps = int((t - start) * o.get("speed", 1.0) * c["fps"] / n)
        move = add(move, mul(sub(c["frames"][-1]["hips"], f0["hips"]), laps))
    return rel, rot([move[0], move[1], 0], who)

def simulate(who, segs, offs):
    s = SCALE[who]
    pos = [0, 0, 0] if who == "A" else [0, 8.0, 0]
    fwd = 1 if who == "A" else -1
    out = []; k = -1; base = pos; prev = None
    for n in range(int(DUR * FPS)):
        t = n / FPS
        while k + 1 < len(segs) and segs[k + 1][0] <= t:
            if k >= 0: base = out[-1]["root"]
            prev = segs[k] if k >= 0 else None
            k += 1
        seg = segs[k]; start, clip, o = seg
        rel, move = pose(who, seg, t)
        root = add(base, mul(move, s))
        root[0] *= 0.9   # 闘いの軸(x=0)から離れすぎないように寄せる
        u = min(1.0, (t - start) / 0.5)
        root[1] += fwd * o.get("push", 0) * (u * (2 - u))
        if k in offs:
            T = o["hit"][0]; v = max(0.0, min(1.0, (t - start) / max(T - start, 0.2)))
            root[1] += offs[k] * v * v * (3 - 2 * v)
            root[0] += side[who].get(k, 0) * v * v * (3 - 2 * v)
        if prev and t - start < 0.22:
            w = (t - start) / 0.22
            old, _ = pose(who, prev, t)
            rel = {j: mix(old[j], rel[j], w) for j in rel}
        h = o.get("lift", 0) * 4 * u * (1 - u)   # 吹っ飛ぶ高さ
        out.append(dict(root=root, seg=k, p={j: [v[0] * s + root[0], v[1] * s + root[1], v[2] * s + h] for j, v in rel.items()}))
    return out

def blade(p, s, d):   # 握りからd(m)の点
    return add(p["midR"], mul(unit(sub(p["idxR"], p["pkyR"])), d * s))

offs = dict(A={}, B={})
side = dict(A={}, B={})   # 蹴りは横のずれも合わせる
SEGS = dict(A=A, B=B)
events = sorted((o["hit"][0], w, k) for w in "AB" for k, (_, _, o) in enumerate(SEGS[w]) if "hit" in o)
run = lambda: {w: simulate(w, SEGS[w], offs[w]) for w in "AB"}
for T, w, k in events:   # 時刻順に1つずつ間合いを合わせる(前の結果が後に効くため)
    other = "B" if w == "A" else "A"; fwd = 1 if w == "A" else -1; kind = SEGS[w][k][2]["hit"][1]; n = int(T * FPS)
    for _ in range(4):
        sim = run(); me, you = sim[w][n]["p"], sim[other][n]["p"]
        if kind == "foot":
            c = max((me["toeL"], me["toeR"]), key=lambda q: q[2]); target = you["hips"][1] - fwd * 0.05
            side[w][k] = side[w].get(k, 0) + (you["hips"][0] - c[0])
        else:
            c = blade(me, SCALE[w], 0.75)
            target = blade(you, SCALE[other], 0.45)[1] if kind == "guard" else you["hips"][1]
        err = (target - c[1]) * fwd
        gap = (you["hips"][1] - me["hips"][1]) * fwd
        offs[w][k] = offs[w].get(k, 0) + fwd * min(err, gap - (0.45 if kind == "foot" else 0.75))   # 体は75cmより近づけない
sim = run()

# ---- 後から腕と上体を作り込む: 抜刀、受けの両手持ち、鍔ぜり合い ----
UPPER = ["head", "top"] + [n + s for s in "LR" for n in ("sh", "el", "wr", "mid", "idx", "pky")]
dot = lambda a, b: sum(x * y for x, y in zip(a, b))
cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
smooth = lambda x: (lambda u: u * u * (3 - 2 * u))(max(0.0, min(1.0, x)))
ramp = lambda t, a, b, e: smooth((t - a) / e) * smooth((b - t) / e)

def basis(p):
    r = sub(p["shR"], p["shL"]); r = unit([r[0], r[1], 0])
    return r, cross([0, 0, 1], r), [0, 0, 1]   # 右, 前, 上

def at(o, r, f, u, a, b, c):
    return [o[i] + r[i] * a + f[i] * b + u[i] * c for i in range(3)]

def lean(p, fwd, th):
    h = p["hips"]; c, s = math.cos(th), math.sin(th) * fwd
    for k in UPPER:
        d = sub(p[k], h)
        p[k] = add(h, [d[0], d[1] * c + d[2] * s, -d[1] * s + d[2] * c])

def arm(p, s, wrist, blade, hand, pole, w):
    sh = p["sh" + s]
    a, b = math.dist(sh, p["el" + s]), math.dist(p["el" + s], p["wr" + s])
    d = sub(wrist, sh); n = unit(d)
    L = max(abs(a - b) + 1e-3, min(math.dist(wrist, sh), a + b - 1e-3))
    x = (a * a - b * b + L * L) / (2 * L)
    pp = unit(sub(pole, mul(n, dot(pole, n))))
    el = add(sh, add(mul(n, x), mul(pp, math.sqrt(max(a * a - x * x, 0)))))
    wr = add(sh, mul(n, L)); mid = add(wr, mul(unit(hand), 0.08)); bl = unit(blade)
    for k, v in (("el", el), ("wr", wr), ("mid", mid), ("idx", add(mid, mul(bl, 0.035))), ("pky", sub(mid, mul(bl, 0.035)))):
        p[k + s] = mix(p[k + s], v, w)

def guard_arm(p, w):
    """剣を体の正面で立てて構える(左手は描画側で柄に添える)"""
    r, f, u = basis(p); m = mix(p["shL"], p["shR"], 0.5)
    arm(p, "R", at(m, r, f, u, 0.04, 0.36, -0.22), at(u, r, f, u, 0, 0.45, 0), at([0, 0, 0], r, f, u, -0.8, 0.3, 0), at([0, 0, 0], r, f, u, 0.6, -0.2, -1), w)

# 抜刀: (秒, 右手の握り(胸の割れ目から 右,前,上), 前傾度)
DRAW = [(0.9, (0.05, 0.05, 0.0), 8), (1.4, (0.02, 0.05, 0.0), 18), (2.5, (0.06, 0.30, 0.0), 20), (3.0, (0.20, 0.46, 0.02), 12),
        (3.4, (0.60, 0.22, -0.04), 2), (3.75, (0.62, -0.08, 0.14), -4), (4.1, (0.50, -0.05, 0.46), -6), (5.5, (0.52, 0.10, 0.20), 0)]
PULL = [1.4, 3.45]
def draw_key(t):
    if t <= DRAW[0][0]: return DRAW[0]
    for a, b in zip(DRAW, DRAW[1:]):
        if t <= b[0]:
            u = smooth((t - a[0]) / (b[0] - a[0]))
            return (t, mix(a[1], b[1], u), a[2] + (b[2] - a[2]) * u)
    return DRAW[-1]

two = {w: [0.0] * len(sim["A"]) for w in "AB"}
for n in range(int(OFF * FPS)):
    t = n / FPS; p = sim["A"][n]["p"]
    w = ramp(t, 0.35, 5.45, 0.55)
    _, hand, deg = draw_key(t)
    lean(p, 1, math.radians(deg) * w)
    r, f, u = basis(p); m = mix(p["shL"], p["shR"], 0.5)
    chest = at(m, r, f, u, 0, 0.13, -0.12)
    grip = at(chest, r, f, u, *hand)
    before = at(chest, r, f, u, *draw_key(t - 0.2)[1]) if t > 1.55 else chest
    bdir = sub(before, grip) if math.dist(before, grip) > 0.02 else mul(f, -1)
    palm = mul(r, -1) if t < 3.1 else f
    bdir = mix(unit(bdir), unit(at([0, 0, 0], r, f, u, 0.55, 0.35, 0.75)), smooth((t - 3.3) / 0.6))   # 抜けたら切っ先を外上へ
    palm = sub(palm, mul(unit(bdir), dot(palm, unit(bdir))))
    arm(p, "R", sub(grip, mul(unit(palm), 0.08)), bdir, palm, at([0, 0, 0], r, f, u, 0.8, -0.3, -0.6), w)
    arm(p, "L", at(p["shL"], r, f, u, -0.28, 0.12, -0.40), f, [0, 0, -1], at([0, 0, 0], r, f, u, -0.8, -0.5, 0), w)

# 受ける間は両手: 防御の動きの間と、相手の剣が来る前後(自分の次の攻撃が始まるまで)
def next_attack(w, t):
    return min([st for st, _, o in SEGS[w] if "hit" in o and st > t] + [DUR])
receive = {"A": [], "B": []}
for w in "AB":
    for start, clip, o in SEGS[w]:
        if clip.startswith("block") and clip != "block idle":
            receive[w].append((start - 0.2, min(next_attack(w, start), start + 1.5)))
for T, w, k in events:
    if SEGS[w][k][2]["hit"][1] != "guard": continue
    v = "B" if w == "A" else "A"
    receive[v].append((T - 0.6, min(next_attack(v, T - 0.2), T + 0.7)))
for w in "AB":
    print("両手", w, [(round(a, 2), round(b, 2)) for a, b in sorted(receive[w])])
    for n in range(len(sim["A"])):
        q = max([ramp(n / FPS, a, b + 0.05, 0.16) for a, b in receive[w]] + [0.0])
        if q > 0:
            guard_arm(sim[w][n]["p"], q); two[w][n] = q

ls, le = LAT + OFF, LAT + OFF + LOCK
mid0 = mix(sim["A"][int(ls * FPS)]["p"]["hips"], sim["B"][int(ls * FPS)]["p"]["hips"], 0.5)
for n in range(int((ls - 0.3) * FPS), int((le + 0.8) * FPS)):
    t = n / FPS
    q = smooth((t - ls + 0.3) / 0.35) * smooth((le + 0.8 - t) / 0.8)
    inlock = ramp(t, ls - 0.2, le + 0.1, 0.25)
    push = 0.17 * math.sin(math.tau * (t - ls) / 1.35) * inlock + 0.02 * math.sin(math.tau * t * 7) * inlock   # 押し合いと震え
    for who, fwd in (("A", 1), ("B", -1)):
        p = sim[who][n]["p"]
        goal = [mid0[0], mid0[1] - fwd * 0.62 + push]
        d = [goal[0] - p["hips"][0], goal[1] - p["hips"][1]]
        for v in p.values(): v[0] += d[0] * q; v[1] += d[1] * q
        lean(p, fwd, (0.24 + 0.5 * push * fwd) * inlock)
        guard_arm(p, inlock); two[who][n] = max(two[who][n], inlock)

# 体どうしが重ならないように、近すぎるコマは前後に離す(なめらかに)
need = [max(0.0, 0.7 - math.dist(sim["A"][n]["p"]["hips"][:2], sim["B"][n]["p"]["hips"][:2])) for n in range(len(sim["A"]))]
peak = [max(need[max(n - 4, 0):n + 5]) for n in range(len(need))]
for n in range(len(need)):
    d = sum(peak[max(n - 4, 0):n + 5]) / len(peak[max(n - 4, 0):n + 5]) / 2
    for w, sg in (("A", -d), ("B", d)):
        for v in sim[w][n]["p"].values(): v[1] += sg

# 点検: 当たる瞬間の剣(足)と相手の体の最短距離、2人の最小間隔
def dist(a, b): return math.dist(a, b)
for w, other in (("A", "B"), ("B", "A")):
    for k, (start, clip, o) in enumerate(SEGS[w]):
        if "hit" not in o: continue
        T, kind = o["hit"]; best = 9
        for n in range(int((T - 0.15) * FPS), int((T + 0.2) * FPS)):
            me, you = sim[w][n]["p"], sim[other][n]["p"]
            pts = [me["toeL"], me["toeR"]] if kind == "foot" else [blade(me, SCALE[w], d / 10) for d in range(2, 16)]
            if kind == "guard": tg = [blade(you, SCALE[other], d / 10) for d in range(0, 16)]
            else: tg = [mix(you["hips"], you["head"], i / 6) for i in range(7)] + [you[j] for j in ("knL", "knR")]
            best = min(best, min(dist(a, b) for a in pts for b in tg))
        print(f"{w} {clip:12s} T={T:5.2f} {kind:5s} 最短{best:.2f}m 寄せ{offs[w][k]:+.2f}")
gaps = [(sim["B"][n]["p"]["hips"][1] - sim["A"][n]["p"]["hips"][1], n / FPS) for n in range(len(sim["A"]))]
print("最小の前後間隔 %.2f (t=%.1f)  最大 %.2f (t=%.1f)" % (min(gaps) + max(gaps)))
hits = [dict(t=T, who=w, kind=SEGS[w][k][2]["hit"][1]) for T, w, k in events]
json.dump(dict(hits=hits, two=two, marks=dict(off=OFF, lockAt=LAT, lockLen=LOCK, pull=PULL), **{w: [f["p"] for f in sim[w]] for w in "AB"}), open("fight.json", "w"), separators=(",", ":"))

# 横から見た棒人間の一覧
LINKS = [("hips","knL"),("knL","anL"),("anL","toeL"),("hips","knR"),("knR","anR"),("anR","toeR"),("hips","shL"),("hips","shR"),
         ("shL","elL"),("elL","wrL"),("shR","elR"),("elR","wrR"),("head","top"),("shL","head"),("shR","head")]
def sheet(times, out):
    S = Image.new("RGB", (1600, 200 * ((len(times) + 3) // 4)), "white"); d = ImageDraw.Draw(S)
    for i, t in enumerate(times):
        n = int(t * FPS); ox, oy = (i % 4) * 400, (i // 4) * 200
        mid = (sim["A"][n]["p"]["hips"][1] + sim["B"][n]["p"]["hips"][1]) / 2
        d.text((ox + 4, oy + 4), f"{t:.2f}", fill="black"); d.rectangle([ox, oy, ox + 399, oy + 199], outline="gray")
        for w, col in (("A", (60, 60, 60)), ("B", (200, 30, 30))):
            p = sim[w][n]["p"]
            pt = lambda q: (ox + 200 + (q[1] - mid) * 65, oy + 190 - q[2] * 65)
            for a, b in LINKS: d.line([pt(p[a]), pt(p[b])], fill=col, width=3)
            d.line([pt(blade(p, SCALE[w], 0)), pt(blade(p, SCALE[w], 1.4))], fill=(0, 120, 255) if w == "A" else (255, 150, 0), width=2)
    S.save(out)
sheet([0.5, 1.2, 2.2, 3.0, 3.5, 4.2, 5.4, 11.5, 12.7, 14.05, 15.0, 16.2, 16.9, 19.5, 21.5, 26.7, 28.1, 30.2, 33.0, 35.0], "fight.png")
import sys
if "dbg" in sys.argv:
    for w in "AB":
        for k, (start, clip, o) in enumerate(SEGS[w]):
            n0 = max(0, int(math.ceil(start * FPS))); n1 = int(math.ceil(SEGS[w][k+1][0] * FPS)) - 1 if k + 1 < len(SEGS[w]) else int(DUR * FPS) - 1
            a, b = sim[w][n0]["p"]["hips"], sim[w][n1]["p"]["hips"]
            print(w, f"{start:5.2f} {clip:14s} y {a[1]:+6.2f} -> {b[1]:+6.2f}  x {b[0]:+5.2f} z {b[2]:.2f} off {offs[w].get(k,0):+.2f}")
