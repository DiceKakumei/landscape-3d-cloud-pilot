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
json.dump(dict(hits=hits, **{w: [f["p"] for f in sim[w]] for w in "AB"}), open("fight.json", "w"), separators=(",", ":"))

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
sheet([1.0, 3.0, 5.3, 6.0, 7.2, 8.55, 10.05, 10.4, 11.2, 11.6, 13.25, 13.8, 16.0, 18.4, 19.8, 20.8, 21.9, 22.4, 23.5, 26.0], "fight.png")
import sys
if "dbg" in sys.argv:
    for w in "AB":
        for k, (start, clip, o) in enumerate(SEGS[w]):
            n0 = max(0, int(math.ceil(start * FPS))); n1 = int(math.ceil(SEGS[w][k+1][0] * FPS)) - 1 if k + 1 < len(SEGS[w]) else int(DUR * FPS) - 1
            a, b = sim[w][n0]["p"]["hips"], sim[w][n1]["p"]["hips"]
            print(w, f"{start:5.2f} {clip:14s} y {a[1]:+6.2f} -> {b[1]:+6.2f}  x {b[0]:+5.2f} z {b[2]:.2f} off {offs[w].get(k,0):+.2f}")
