"""
霧に沈む深い谷のスチームパンクの街(オリジナルの配置。動画の背景用、16:9)。
使い方: blender --background --python steam_city.py -- <out.png> <幅px> <サンプル> <ref|alt> [保存する.blend]
外部素材なし(すべてbpyの手続き生成)。仕上げはアドオン illust_look。もやは線画の上から重ねるので、輪郭線ごと消える。
"""
import bpy, json, math, os, random, sys, time
from contextlib import contextmanager
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, WIDTH, SAMPLES, CAM = argv[0], int(argv[1]), int(argv[2]), argv[3]
BLEND = argv[4] if len(argv) > 4 else ""
T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

EYE, PITCH, LENS = Vector((0, 0, 52)), math.radians(19), 22.0      # カメラの位置・見下ろす角度・焦点距離(mm)

# ---------- 形をためる ----------
GEO, XF, LAYER = {}, [Matrix()], ["mid"]


@contextmanager
def at(m):
    XF.append(XF[-1] @ m)
    yield
    XF.pop()


@contextmanager
def layer(n):
    LAYER.append(n)
    yield
    LAYER.pop()


def add(m, vs, fs):
    V, Fc = GEO.setdefault((LAYER[-1], m), ([], []))
    o, X = len(V), XF[-1]
    V.extend(tuple(X @ Vector(v)) for v in vs)
    Fc.extend(tuple(i + o for i in f) for f in fs)


SOLID, WAIT, TALLY = [], [], {"pipe": 0}


def solid(a, b, r, hard=True):
    """窓が避ける物(太さrの線分)。hard=Falseは扉が避けなくてよい物"""
    SOLID.append((XF[-1] @ Vector(a), XF[-1] @ Vector(b), r, hard))


def later(name, first, more, door=False):
    """管などが全部そろってから置く。first=(箱, 描く関数)。当たるときは more() の中から、当たらない最初の案にする"""
    WAIT.append((name, XF[-1].copy(), LAYER[-1], first, more, door))


def settle():
    import numpy as np
    for door in (True, False):
        S = [q for q in SOLID if q[3] or not door]; A, B = (np.array([q[i][:] for q in S]) for i in (0, 1)); r_ = np.array([q[2] for q in S]); D = B - A; DD = np.maximum((D * D).sum(1), 1e-9)
        for name, X, lay, first, more, dr in WAIT:
            if dr != door:
                continue
            b = first[0]; c = np.array((X @ Vector([(b[i] + b[i + 3]) / 2 for i in range(3)]))[:]); reach = math.dist(b[:3], b[3:]) / 2 + (30 if door else 3)
            t = np.clip(((c - A) * D).sum(1) / DD, 0, 1); near = np.where(((A + D * t[:, None] - c) ** 2).sum(1) < (reach + r_) ** 2)[0]; pick = first; moved = "kept"
            if len(near):
                M = np.array(X.inverted()); P, Q = (V[near] @ M[:3, :3].T + M[:3, 3] for V in (A, B)); d = Q - P; d[np.abs(d) < 1e-9] = 1e-9; rr = r_[near][:, None]

                def hit(b):
                    u, v = (np.array(b[:3]) - rr - P) / d, (np.array(b[3:]) + rr - P) / d
                    return bool((np.maximum(np.minimum(u, v).max(1), 0) <= np.minimum(np.maximum(u, v).min(1), 1)).any())
                if hit(first[0]):
                    pick = next((q for q in more() if not hit(q[0])), None); moved = "moved" if pick else "dropped"
            TALLY[f"{name} {moved}"] = TALLY.get(f"{name} {moved}", 0) + 1
            if pick:
                XF.append(X); LAYER.append(lay); pick[1](); XF.pop(); LAYER.pop()
    print("settle", dict(sorted(TALLY.items())), flush=True)


CUBE = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]


def box(m, x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    add(m, [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], CUBE)


def lathe(m, c, prof, seg=20, a0=0.0):
    """prof=[(半径, 高さ)…] を下から上へ。両端は塞ぐ"""
    c = Vector(c); vs = []; fs = []; n = len(prof)
    for r, z in prof:
        vs += [(c.x + max(r, 1e-3) * math.cos(a0 + 2 * math.pi * j / seg), c.y + max(r, 1e-3) * math.sin(a0 + 2 * math.pi * j / seg), c.z + z) for j in range(seg)]
    for i in range(n - 1):
        for j in range(seg):
            k = (j + 1) % seg
            fs.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    fs.append(tuple(range(seg))[::-1]); fs.append(tuple((n - 1) * seg + j for j in range(seg)))
    add(m, vs, fs)


def tube(m, pts, r, seg=8, r1=None):
    pts = [Vector(p) for p in pts]; n = len(pts); vs = []; fs = []; u = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if u is None:
            u = t.cross(Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((1, 0, 0)))
        u = (u - t * u.dot(t)).normalized(); w = t.cross(u)
        rr = r if r1 is None else r + (r1 - r) * i / (n - 1)
        vs += [p + (u * math.cos(2 * math.pi * j / seg) + w * math.sin(2 * math.pi * j / seg)) * rr for j in range(seg)]
    for i in range(n - 1):
        for j in range(seg):
            k = (j + 1) % seg
            fs.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    fs.append(tuple(range(seg))[::-1]); fs.append(tuple((n - 1) * seg + j for j in range(seg)))
    add(m, vs, fs)


def pipe(m, pts, r, seg=10, flange=None, step=6.0):
    """折れ線の管。角は必ずエルボにする。flange=継手の材質"""
    pts = [Vector(p) for p in pts]; out = [pts[0]]; TALLY["pipe"] += 1
    for a, b in zip(pts, pts[1:]):
        solid(a, b, r * (1.32 if flange else 1))
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        d1, d2 = (b - a), (c - b)
        R = min(r * 2.2, d1.length * .45, d2.length * .45)
        s, e = b - d1.normalized() * R, b + d2.normalized() * R
        out += [(s * (1 - t) ** 2 + b * 2 * t * (1 - t) + e * t * t) for t in (0, .2, .4, .6, .8, 1)]
    out.append(pts[-1])
    tube(m, out, r, seg)
    if flange:
        for a, b in zip(pts, pts[1:]):
            L = (b - a).length; d = (b - a).normalized(); k = max(1, int(L / step))
            for i in range(k):
                q = a + d * (L * (i + .5) / k)
                tube(flange, [q - d * r * .22, q + d * r * .22], r * 1.32, seg)


def ball(m, c, r, s=(1, 1, 1), seg=12):
    with at(Matrix.Translation(c) @ Matrix.Diagonal((*s, 1))):
        lathe(m, (0, 0, 0), [(r * math.sin(math.pi * i / 8), -r * math.cos(math.pi * i / 8)) for i in range(9)], seg)


def rail(p0, p1, h=1.1, m="iron", gap=.7, t=.05):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; n = max(1, int(d.length / gap)); up = Vector((0, 0, 1))
    tube(m, [p0 + up * h, p1 + up * h], t * 1.5, 6)
    tube(m, [p0 + up * h * .18, p1 + up * h * .18], t, 5)
    for i in range(n + 1):
        q = p0 + d * i / n; k = 1.7 if i % 5 == 0 else .8
        tube(m, [q, q + up * h * (1.12 if i % 5 == 0 else 1)], t * k, 5)


def person(p, R, h=1.72):
    p = Vector(p); m = R.choice(("cloth_a", "cloth_b", "cloth_c")); k = h / 1.72
    lathe(m, p, [(.24 * k, 0), (.27 * k, .5 * k), (.2 * k, .95 * k), (.27 * k, 1.32 * k), (.1 * k, 1.46 * k)], 8)
    ball("skin", p + Vector((0, 0, 1.6 * k)), .13 * k, seg=8)
    if R.random() < .5:
        lathe("cloth_c", p + Vector((0, 0, 1.66 * k)), [(.24 * k, 0), (.13 * k, .04 * k), (.12 * k, .2 * k)], 8)
    a = R.uniform(0, 6.28); d = Vector((math.cos(a), math.sin(a), 0))
    for s in (-1, 1):
        q = p + d * .27 * s * k
        tube(m, [q + Vector((0, 0, 1.28 * k)), q + d * .1 * s + Vector((.05, -.06, .85 * k))], .07 * k, 5)


# ---------- 屋根 ----------
def spire(c, r, h, m="copper", seg=16, ribs=8, flare=1.12, finial=True):
    """すそが反り上がり、先が細く伸びる屋根"""
    c = Vector(c)
    prof = [(r * flare, 0), (r * flare, .03 * h)] + [(r * ((1 - t) ** 2.7 * .95 + .05 * (1 - t)), h * (.03 + .97 * t)) for t in [i / 14 for i in range(1, 15)]]
    lathe(m, c, prof, seg)
    lathe("brass", c + Vector((0, 0, -.05 * r)), [(r * flare * 1.04, 0), (r * flare * 1.04, .09 * r)], seg)
    for i in range(ribs):
        a = 2 * math.pi * i / ribs
        tube("copper_d", [c + Vector((math.cos(a) * q, math.sin(a) * q, z)) for q, z in prof[1:11]], r * .025, 5)
    if finial:
        ball("brass", c + Vector((0, 0, h)), r * .06, seg=8)
        tube("iron", [c + Vector((0, 0, h * .97)), c + Vector((0, 0, h * 1.13))], r * .018, 5)


def gable(W, D, h, m, over=.5, ridge_u=True, ribs=.7):
    """現在の座標系の (0..W, 0..D) に切妻屋根。ridge_u=棟がu方向"""
    with at(Matrix() if ridge_u else Matrix(((0, -1, 0, W), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))):
        if not ridge_u:
            W, D = D, W
        o = over; t = .18; c = D / 2; e = -h * o / c
        for s in (-1, 1):
            ya = c + s * (c + o)
            q = [(-o, ya, e), (W + o, ya, e), (W + o, c, h), (-o, c, h)]
            f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
            add(m, q + [(x, y, z + t) for x, y, z in q], [k[::-1] for k in f] if s < 0 else f)
            n = max(2, int((W + 2 * o) / ribs))
            for i in range(n + 1):
                x = -o + (W + 2 * o) * i / n
                tube(m, [(x, ya, e + t), (x, c, h + t)], .07, 5)
        tube("copper_d", [(-o, c, h + t), (W + o, c, h + t)], .16, 7)
        add("wall_b", [(0, 0, 0), (0, D, 0), (0, c, h)], [(0, 2, 1)])
        add("wall_b", [(W, 0, 0), (W, D, 0), (W, c, h)], [(0, 1, 2)])


def barrel(W, D, h, m, ribs=6):
    """かまぼこ屋根(棟はu方向)。帯と丸窓つき"""
    N = 12; pts = [(D / 2 - D / 2 * math.cos(math.pi * i / N), h * math.sin(math.pi * i / N)) for i in range(N + 1)]
    vs = [(x, y, z) for x in (0, W) for y, z in pts]; k = N + 1
    add(m, vs, [(i, i + k, i + k + 1, i + 1) for i in range(N)] + [tuple(range(k)), tuple(range(k, 2 * k))[::-1]])
    for j in range(ribs + 1):
        tube("copper_d", [(W * j / ribs, y, z) for y, z in pts], .13, 6)


def clutter(W, D, R, n, m="iron"):
    """屋上の箱・タンク・煙突・管"""
    for _ in range(n):
        x, y, k = R.uniform(.8, max(.9, W - 1)), R.uniform(.6, max(.7, D - 1)), R.random()
        if k < .3:
            a, b, h = R.uniform(.5, 1.6), R.uniform(.5, 1.3), R.uniform(.5, 1.6)
            box(R.choice(("wall_b", "iron", "wall_c")), x - a / 2, x + a / 2, y - b / 2, y + b / 2, 0, h)
            box("trim", x - a / 2 - .06, x + a / 2 + .06, y - b / 2 - .06, y + b / 2 + .06, h, h + .1)
        elif k < .55:
            r, h = R.uniform(.35, .8), R.uniform(1, 2.4)
            lathe(R.choice(("copper", "iron", "pipe")), (x, y, 0), [(r, 0), (r, h), (r * .8, h + r * .35), (.05, h + r * .5)], 12)
            lathe("brass", (x, y, h * .5), [(r * 1.05, 0), (r * 1.05, .12)], 12)
        elif k < .8:
            r, h = R.uniform(.12, .28), R.uniform(1.6, 4)
            lathe("iron", (x, y, 0), [(r, 0), (r, h), (r * 1.7, h), (r * 1.7, h + .25), (.02, h + .7)], 9)
        else:
            z = R.uniform(.3, .8); x2, y2 = R.uniform(0, W), R.uniform(0, D)
            pipe(R.choice(("pipe", "copper")), [(x, y, 0), (x, y, z), (x2, y, z), (x2, y2, z), (x2, y2, 0)], R.uniform(.1, .2), 8, "brass", 3)


# ---------- 壁 ----------
def glass(R, lit):
    return "lit" if R.random() < (lit if lit > .5 else lit * .5) else R.choice(("glass", "glass", "glass_t"))


def windows(u, z, w, h, g, arch, lod, cell):
    """窓の案。元の場所から近く、元の大きさに近い順。cell=動かしてよい範囲(左, 右, 下, 上)"""
    out = []
    for sw in (1, .75, .55, .4):
        for sh in (1, .65):
            W, H = w * sw, h * sh
            if W < .5 or arch and H < W / 2 + .2:
                continue
            for i in range(-9, 10):
                for j in range(-5, 6):
                    a, b = u + i * .25, z + j * .35
                    if (i == 0 or cell[0] <= a - W / 2 - .2 and a + W / 2 + .2 <= cell[1]) and (j == 0 or cell[2] <= b - .15 and b + H + .15 <= cell[3]):
                        out.append((abs(a - u) + .7 * abs(b - z) + 1.2 * (w - W) + .8 * (h - H), a, b, W, H))
    return [((a - W / 2 - .2, -.36, b - .16, a + W / 2 + .2, .25, b + H + .16), lambda a=a, b=b, W=W, H=H: pane(a, b, W, H, g, arch, lod)) for _, a, b, W, H in sorted(out)]


def window(u, z, w, h, R, lit=.3, arch=False, lod=0, cell=(0, 0, 0, 0)):
    g = glass(R, lit)
    later("window", ((u - w / 2 - .2, -.36, z - .16, u + w / 2 + .2, .25, z + h + .16), lambda: pane(u, z, w, h, g, arch, lod)), lambda: windows(u, z, w, h, g, arch, lod, cell))


def pane(u, z, w, h, g, arch, lod):
    if arch:
        n = 8; pts = [(u + w / 2 * math.cos(math.pi * i / n), z + h - w / 2 + w / 2 * math.sin(math.pi * i / n)) for i in range(n + 1)]
        ol = [(u - w / 2, z), (u + w / 2, z)] + pts
        add(g, [(x, -.05, q) for x, q in ol], [tuple(range(len(ol)))])
        tube("trim", [(x, -.08, q) for x, q in [(u + w / 2, z)] + pts + [(u - w / 2, z)]], .1, 5)
        box("trim", u - w / 2 - .15, u + w / 2 + .15, -.3, 0, z - .14, z)
    else:
        add(g, [(u - w / 2, -.05, z), (u + w / 2, -.05, z), (u + w / 2, -.05, z + h), (u - w / 2, -.05, z + h)], [(0, 1, 2, 3)])
        for a, b in ((u - w / 2 - .1, u - w / 2), (u + w / 2, u + w / 2 + .1)):
            box("trim", a, b, -.2, 0, z, z + h)
        box("trim", u - w / 2 - .18, u + w / 2 + .18, -.34, 0, z - .14, z)
        box("trim", u - w / 2 - .18, u + w / 2 + .18, -.28, 0, z + h, z + h + .14)
    if lod == 0:
        for i in range(1, 3):
            box("iron", u - w / 2 + w * i / 3 - .03, u - w / 2 + w * i / 3 + .03, -.1, -.04, z, z + h * .93)
        box("iron", u - w / 2, u + w / 2, -.1, -.04, z + h * .52, z + h * .52 + .06)


def door(u, z):
    """人が出入りする扉。上に小窓の明かり、足元に踏み石"""
    box("trim", u - .72, u + .72, -.3, 0, z, z + 2.75); box("cloth_r", u - .52, u + .52, -.36, -.28, z + .08, z + 2.1); box("lit", u - .5, u + .5, -.35, -.28, z + 2.2, z + 2.6)
    ball("brass", (u + .36, -.4, z + 1.05), .06, seg=6); box("wall_c", u - .85, u + .85, -.75, 0, z - .1, z + .08)


def cliff_door(u, z, W):
    """歩廊に出る扉。管や階段に当たるときは、横へずらす"""
    def put(u):
        door(u, z); solid((u, -.1, z + .7), (u, -.1, z + 2.1), .9)
    opts = lambda: [((a - .9, -.8, z + .15, a + .9, .1, z + 2.8), lambda a=a: put(a)) for a in sorted([1.1 + i * .3 for i in range(int((W - 2.2) / .3) + 1)], key=lambda a: abs(a - u))]
    later("door", ((u - .9, -.8, z + .15, u + .9, .1, z + 2.8), lambda: put(u)), opts, True)


def bays(name, nb, bw, z0, z1, out, draw):
    """横に長い物(ベランダ・ひさし)。管が通る所を避けて、いちばん長く残る区間に付ける"""
    o = [((i * bw, -out, z0, j * bw, 0, z1), lambda i=i, j=j: draw(i, j)) for i in range(nb) for j in range(i + 1, nb + 1)]
    o.sort(key=lambda q: q[0][0] - q[0][3]); later(name, o[0], lambda: o[1:])


def facade(W, H, R, lod=0, lit=.22, fh=3.3, skip_top=0.0, street=False, plain=False):
    nf = max(1, int((H - skip_top) / fh)); fh = (H - skip_top) / nf
    nb = max(1, int(W / (2.7 if lod < 2 else 3.6))); bw = W / nb
    for f in range(nf):
        z = f * fh
        d = R.choice((.18, .25, .5))
        box("trim" if R.random() < .6 else "wall_c", -.1, W + .1, -d, 0, z - .14, z + .1)
        arch = R.random() < .22; bal = lod < 2 and R.random() < .2 and not plain and not (street and f == 0)
        entry = R.randrange(nb)
        def balcony(i0, i1, z=z):
            box("wall_c", i0 * bw, i1 * bw, -1.3, 0, z - .12, z + .06)
            rail((i0 * bw, -1.25, z + .06), (i1 * bw, -1.25, z + .06), 1.0, gap=.8 if lod == 0 else 1.4)
            for i in range(i0, i1 + 1):
                add("iron", [(i * bw - .06, 0, z - 1.0), (i * bw + .06, 0, z - 1.0), (i * bw - .06, -1.1, z - .1), (i * bw + .06, -1.1, z - .1), (i * bw - .06, 0, z - .1), (i * bw + .06, 0, z - .1)],
                    [(0, 1, 3, 2), (0, 2, 4), (1, 5, 3), (2, 3, 5, 4)])
        if bal:
            bays("balcony", nb, bw, z - .15, z + 1.15, 1.35, balcony)
        for b in range(nb):
            u, k = (b + .5) * bw, R.random(); cell = (b * bw + .2, (b + 1) * bw - .2, z + .3, z + fh - .3)
            if street and f == 0 and lod < 2:
                if b == entry:
                    door(u, z)
                else:
                    window(u, z + .75, bw * .72, fh * .5, R, .6, False, lod, cell)
                continue
            if plain and .56 <= k < .78:
                k = .5
            if lod == 2:
                if k < .75:
                    window(u, z + fh * .3, bw * R.uniform(.35, .65), fh * .42, R, lit, False, 2, cell)
                continue
            if k < .56:
                window(u, z + fh * .26, bw * R.choice((.42, .55, .7)), fh * R.choice((.45, .55)), R, lit, arch, lod, cell)
            elif k < .68:   # 張り出し
                w, h, o = bw * .8, fh * .8, R.uniform(.5, 1.3); m = R.choice(("wall_a", "wall_b", "wall_c")); g = glass(R, .5)

                def oriel(u=u, z=z, w=w, h=h, o=o, m=m, g=g):
                    box(m, u - w / 2, u + w / 2, -o, 0, z + .2, z + .2 + h)
                    with at(Matrix.Translation((u - w / 2, -o, z + .2))):
                        pane(w / 2, h * .28, w * .6, h * .5, g, False, lod)
                        q = [(-.2, -.3, h), (w + .2, -.3, h), (w + .2, o, h + .6), (-.2, o, h + .6)]
                        add("copper", q + [(x, y, c + .1) for x, y, c in q], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7)])
                later("oriel", ((u - w / 2 - .2, -o - .35, z + .2, u + w / 2 + .2, .1, z + h + .9), oriel), lambda u=u, z=z, g=g, cell=cell: windows(u, z + fh * .26, bw * .6, fh * .5, g, False, lod, cell))
            elif k < .78:   # 機械の箱と管
                a = R.uniform(.7, 1.2)
                box("iron", u - a / 2, u + a / 2, -.6, 0, z + .8, z + .8 + a * .8)
                for i in range(4):
                    box("trim", u - a * .4, u + a * .4, -.64, -.6, z + .9 + i * a * .17, z + .95 + i * a * .17)
                pipe("copper", [(u + a * .3, -.3, z + .8 + a * .8), (u + a * .3, -.3, z + fh * .85), (u + bw * .45, -.3, z + fh * .85), (u + bw * .45, 0, z + fh * .85)], .08, 6)
            elif k < .9:    # 羽目板
                def boards(a, w, z=z, h=fh * .6):
                    n = max(2, round(w / (bw * .7) * 4)); box("wall_c", a - w / 2, a + w / 2, -.12, 0, z + .6, z + .6 + h)
                    for i in range(n + 1):
                        box("trim", a - w / 2 + w * i / n - .03, a - w / 2 + w * i / n + .03, -.17, 0, z + .6, z + .6 + h)
                o = [((a - w / 2 - .1, -.36, z + .5, a + w / 2 + .1, .1, z + .7 + fh * .6), lambda a=a, w=w, f=boards: f(a, w)) for w in (bw * q for q in (.7, .5, .35, .22)) for a in sorted((u + i * .2 for i in range(-9, 10) if abs(i * .2) <= (bw - .4 - w) / 2 + 1e-6), key=lambda a: abs(a - u))]
                later("boards", o[0], lambda o=o: o[1:])
        if lod == 0 and not plain and R.random() < .5:   # ひさし
            z1 = z + fh * .86; m = "cloth_r" if R.random() < .5 else "tin"

            def awning(i0, i1, z1=z1, m=m):
                a, b = i0 * bw, i1 * bw; q = [(a, -1.2, z1 - .5), (b, -1.2, z1 - .5), (b, 0, z1), (a, 0, z1)]
                add(m, q + [(x, y, c + .07) for x, y, c in q], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7)])
            bays("awning", nb, bw, z1 - .5, z1 + .07, 1.2, awning)
    for b in range(nb + 1):
        if R.random() < .45:
            box("wall_c", b * bw - .18, b * bw + .18, -.28, 0, 0, H - skip_top)
    if lod < 2:
        for _ in range(max(1, int(W / 5))):   # 縦の管
            u, r = R.uniform(.3, W - .3), R.uniform(.09, .24); z0, z1 = R.uniform(0, H * .3), R.uniform(H * .5, H)
            if street:                        # 扉と店の窓の前は通さない
                z0 = max(z0, min(fh, 3.3) + .7); z1 = max(z1, z0 + 1)
            u2 = min(W - .2, u + R.uniform(1, 3)); zm = (z0 + z1) / 2
            pipe(R.choice(("pipe", "copper", "iron")), [(u, 0, z0), (u, -.45, z0), (u, -.45, zm), (u2, -.45, zm), (u2, -.45, z1), (u2, 0, z1)], r, 8, "brass", 4)


def frame(A, B, z):
    """見る側から左端A→右端B の壁の座標系(u=右, v=奥, z=上)"""
    u = Vector((B[0] - A[0], B[1] - A[1], 0)); L = u.length; u /= L
    return Matrix(((u.x, -u.y, 0, A[0]), (u.y, u.x, 0, A[1]), (0, 0, 1, z), (0, 0, 0, 1))), L


def block(A, B, D, z0, z1, R, wall="wall_a", lod=0, roof="flat", lit=.22, front=True, skip_top=0.0, roof_m="copper", rh=None, street=False):
    X, W = frame(A, B, z0); H = z1 - z0
    with at(X):
        box(wall, 0, W, 0, D, 0, H)
        if front:
            facade(W, H, R, lod, lit, skip_top=skip_top, street=street)
        for a in (Matrix(((0, 1, 0, 0), (-1, 0, 0, D), (0, 0, 1, 0), (0, 0, 0, 1))), Matrix(((0, -1, 0, W), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))):
            with at(a):
                facade(D, H, R, max(lod, 1), lit, plain=True)
        with at(Matrix.Translation((0, 0, H))):
            if roof == "flat":
                box("trim", -.35, W + .35, -.35, D + .35, 0, .3)
                if lod < 2:
                    rail((0, 0, .3), (W, 0, .3), gap=.8 if lod == 0 else 1.5)
                    rail((0, D, .3), (0, 0, .3), gap=1.5)
                    rail((W, 0, .3), (W, D, .3), gap=1.5)
                with at(Matrix.Translation((0, 0, .3))):
                    clutter(W, D, R, int(W * D / (14 if lod < 2 else 40)) + 1)
            elif roof == "gable":
                gable(W, D, rh or D * .45, roof_m, ridge_u=W >= D)
            elif roof == "barrel":
                box("trim", -.2, W + .2, -.2, D + .2, 0, .25)
                with at(Matrix.Translation((0, 0, .25))):
                    barrel(W, D, rh or D * .4, roof_m, max(3, int(W / 1.8)))
            elif roof == "spire":
                spire((W / 2, D / 2, 0), max(W, D) * .56, rh or W * 1.5, roof_m)


def dial(c, r, face, R, m="brass", hands=True):
    """カメラ側(-y)を向いた文字盤"""
    c = Vector(c)
    with at(Matrix.Translation(c)):
        n = 40; ring = lambda q, y: [(q * math.cos(2 * math.pi * j / n), y, q * math.sin(2 * math.pi * j / n)) for j in range(n)]
        add(face, ring(r, -.1), [tuple(range(n))])
        for q, t in ((r, .07), (r * .78, .025), (r * .3, .02)):
            p = ring(q, -.15); tube(m, p + p[:2], r * t, 6)
        for i in range(12):
            a = math.pi * i / 6; d = Vector((math.cos(a), 0, math.sin(a)))
            tube("iron", [d * r * .82 + Vector((0, -.2, 0)), d * r * .95 + Vector((0, -.2, 0))], r * (.035 if i % 3 else .055), 5)
        if hands:
            for a, l, t in ((2.3, .5, .045), (.6, .74, .03)):
                tube("iron", [(0, -.3, 0), (math.cos(a) * r * l, -.3, math.sin(a) * r * l)], r * t, 5, r * t * .4)
            ball(m, (0, -.3, 0), r * .07, seg=8)


# ============================================================ 街(オリジナルの配置)
# 谷: 中心線 cx(y) と半幅 hw(y)。両岸の崖は BOTTOM まで続き、下は霧で見えない
BOTTOM, STREET = -115.0, 18.0
YS = [20, 34, 48, 62, 78, 95, 112, 129, 147, 167, 190]
WIDTHS = [(0, 29), (34, 28), (78, 22), (112, 29), (147, 18), (190, 13), (900, 13)]
TOWER = (10.0, 112.0)


def cx(y):
    return 7 * math.sin((y - 20) / 38)


def hw(y):
    for (a, p), (b, q) in zip(WIDTHS, WIDTHS[1:]):
        if a <= y <= b:
            return p + (q - p) * (y - a) / (b - a)


def wall(side, y):
    """岸のx。崖は節の間がまっすぐなので、同じ折れ線で求める"""
    y = min(max(y, YS[0]), YS[-1])
    for a, b in zip(YS, YS[1:]):
        if a <= y <= b:
            t = (y - a) / (b - a); return (cx(a) + side * hw(a)) * (1 - t) + (cx(b) + side * hw(b)) * t


# 道の高さ(YS の区間ごと)。橋がかかる区間は、両岸と橋の高さをそろえる
LEVEL = {-1: [21, 21, 19, 17.5, 17.5, 18, 18, 19.5, 19, 19], 1: [18.5, 18.5, 16.5, 17.5, 17.5, 18, 18, 19, 19, 19]}
STONE = [(68, 5, 17.5), (109.5, 5, 18), (152, 5, 19)]               # 道の高さの橋: 手前のy, 幅, 高さ(2本目は時計塔へ)
WALKS = (6, -6, -19)                                                  # 崖の歩廊の高さ。両岸で共通
TRUSS = [(58, 3, 6), (90, 3, -6), (66, 3, -19)]                      # 歩廊どうしを結ぶ鉄の橋
DECKS = [(-1, 47, 6, 9, 9), (1, 56, -6, 10, 10), (-1, 70, -6, 9, 13), (1, 80, 6, 7, 9), (-1, 95, -6, 10, 10), (1, 72, -19, 12, 10), (-1, 52, -19, 13, 10), (-1, 120, 6, 9, 9), (1, 134, -6, 8, 11), (-1, 105, -19, 14, 6)]      # 機械の床: 岸, y, 高さ, 張り出し, 奥行き
WALK_W, STREET_W = 2.6, 6.4
CROWD = []


def miter(side, i, v):
    """区間の境目iの、岸からv離れた点。隣の区間とすき間なくつながる"""
    P = [Vector((wall(side, y), y, 0)) for y in YS]
    n = [Vector(((q - p).y * side, -(q - p).x * side, 0)).normalized() for p, q in zip(P, P[1:])]
    a, b = n[max(i - 1, 0)], n[min(i, len(n) - 1)]
    return P[i] + (a + b) * (v / (1 + a.dot(b)))


def seg_len(side, k):
    return (miter(side, k + 1, 0) - miter(side, k, 0)).length


def spot(side, k, d, v, z=0.0):
    """区間kを手前からd進み、岸からv入った点"""
    return miter(side, k, v).lerp(miter(side, k + 1, v), d / seg_len(side, k)) + Vector((0, 0, z))


def xat(side, y, v):
    """岸からv離れた線の、奥行きyでのx"""
    for k in range(len(YS) - 1):
        a, b = miter(side, k, v), miter(side, k + 1, v)
        if a.y <= y <= b.y:
            return a.lerp(b, (y - a.y) / (b.y - a.y)).x


def span(side, k, y0, y1, v):
    """奥行きy0〜y1が、区間kのどこからどこまでか"""
    a, b, L = miter(side, k, v).y, miter(side, k + 1, v).y, seg_len(side, k)
    return (y0 - a) / (b - a) * L, (y1 - a) / (b - a) * L


def prism(m, side, k, d0, d1, v0, v1, zb, z0, z1):
    """岸に沿う板。上面は z0→z1 に傾けられる"""
    q = [(spot(side, k, d, v), z) for v in (v0, v1) for d, z in ((d0, z0), (d1, z1))]
    if (q[1][0] - q[0][0]).cross(q[2][0] - q[0][0]).z < 0:
        q = [q[0], q[2], q[1], q[3]]
    add(m, [(a.x, a.y, zb) for a, _ in q] + [(a.x, a.y, z) for a, z in q], CUBE)


def run(dz):
    """段差をつなぐ長さ。1.2mを超えたら階段(蹴上げ約17cm・踏面30cm)、以下はスロープ(1/6)"""
    return round(dz / .17) * .3 if dz > 1.2 else dz * 6


def profile(side, k):
    """区間kの道の (距離, 高さ)。段差は低いほうの区間の中で下りきる"""
    lv = LEVEL[side]; z, L = lv[k], seg_len(side, k); pts = [(0, z)]
    if k and lv[k - 1] > z:
        h = lv[k - 1]; pts = [(0, h), (.6, h), (.6 + run(h - z), z)]
    if k + 1 < len(lv) and lv[k + 1] > z:
        h = lv[k + 1]; pts += [(L - .6 - run(h - z), z), (L - .6, h), (L, h)]
    else:
        pts.append((L, z))
    assert all(a[0] <= b[0] for a, b in zip(pts, pts[1:])), (side, k, pts)
    return pts


def flat(side, k, d, m=.6):
    """道のdの前後mが平らなら、その高さ"""
    for (a, p), (b, q) in zip(profile(side, k), profile(side, k)[1:]):
        if p == q and a + m <= d <= b - m:
            return p


def pieces(L, gaps):
    """0〜L から、すき間を除いた残り"""
    out, c = [], 0.0
    for a, b in sorted(gaps):
        if a > c:
            out.append((c, min(a, L)))
        c = max(c, b)
    return [(a, b) for a, b in out + [(c, L)] if b - a > .15]


def stand(q, R, gap=1.4):
    """人を立たせる。ほかの人や街灯と重なる所には置かない"""
    if all((q - o).length > gap for o in CROWD):
        CROWD.append(q); person(q, R)


def clear(z, r):
    """横の管の高さ。歩廊と鉄の橋を歩く人の通り道を避ける"""
    for w in WALKS:
        lo, hi = w - 3.2 - r, w + 2.6 + r
        if lo < z < hi:
            return lo if z - lo < hi - z else hi
    return z


def drops_on(y, z, r):
    """yで真下へ落ちる管が、鉄の橋を貫くか"""
    return any(a - 1 - r < y < a + D + 1 + r and z > h for a, D, h in TRUSS)


for y0_, D_, z_ in STONE:                                             # 橋の両端は、道と同じ高さで平ら
    for s_ in (-1, 1):
        for y_ in (y0_, y0_ + D_):
            k_ = next(k for k in range(len(YS) - 1) if YS[k] <= y_ <= YS[k + 1]); assert flat(s_, k_, span(s_, k_, y_, y_, 0)[0], 0) == z_, (s_, y_)


# 折り返し階段: 岸, 区間, 区間の手前からの距離, 上の高さ, 下の高さ, 岸からの位置(0=道から歩廊へ。-WALK_W=歩廊の外側に付けて、さらに下の歩廊へ)
STAIRS = [(-1, 2, 5.2, 19, 6, 0), (1, 4, 2, 17.5, 6, 0), (-1, 5, 2, 18, 6, 0), (1, 7, 3, 19, 6, 0),
          (-1, 3, .3, 6, -6, -WALK_W), (1, 3, 5, 6, -6, -WALK_W), (-1, 6, 1.5, -6, -19, -WALK_W), (1, 4, 3.65, -6, -19, -WALK_W)]
LAND = 1.3                                                             # 踊り場の奥行き


def flight(za, zb):
    """4つに折り返す階段の (1つの段数, 全体の長さ)。蹴上げ約17cm・踏面28cm"""
    n = round((za - zb) / 4 / .17); return n, n * .28 + 2 * LAND


def stair_y(t):
    side, k, d0, za, zb, v0 = t; q = [spot(side, k, d, v0 + v).y for d in (d0, d0 + flight(za, zb)[1]) for v in (0, -2.6)]; return min(q), max(q)


def openings(side, k, z):
    """高さzの床で、階段へ出るために手すりを空ける所"""
    return [(d0, d0 + LAND) for s, j, d0, za, zb, v0 in STAIRS if (s, j) == (side, k) and (z == za or v0 and z == zb)]


for t_ in STAIRS:                                                      # 橋・機械の床・区間の端とぶつからない
    a_, b_ = stair_y(t_); assert t_[2] + flight(*t_[3:5])[1] < seg_len(*t_[:2]) - .9, t_
    assert t_[5] or flat(t_[0], t_[1], t_[2] + LAND / 2) == t_[3], t_
    for y_, D_, z_ in (TRUSS if t_[5] else STONE):
        assert not (y_ < b_ and y_ + D_ > a_ and t_[4] - 1 < z_ < t_[3] + 4), (t_, a_, b_, y_)
    for s_, y_, z_, w_, D_ in DECKS:
        assert not (t_[5] and s_ == t_[0] and y_ < b_ - .3 and y_ + D_ > a_ + .3 and t_[4] <= z_ <= t_[3]), (t_, a_, b_, y_)


def dodge(y, offs, z, r):
    """谷を渡る管が階段を貫かないように、奥行きをずらす"""
    zone = [(*stair_y(t), t[4] - .5, t[3] + 2.2) for t in STAIRS]
    for d in sorted((i * .5 for i in range(-80, 81)), key=abs):
        if 34 <= y + d <= 185 and not any(a - 1.35 * r - .2 < y + d + o < b + 1.35 * r + .2 and lo - r < z < hi + r for a, b, lo, hi in zone for o in offs):
            return y + d
    raise AssertionError((y, z, r))


def lod_at(y):
    return 0 if y < 66 else 1 if y < 135 else 2


def tiles(x0, x1, y0, y1, R):
    """機械の床を大小の板に割る"""
    w, d = x1 - x0, y1 - y0
    if max(w, d) > 4.2 or (max(w, d) > 2.6 and R.random() < .6):
        t = R.uniform(.35, .65)
        if w > d:
            tiles(x0, x0 + w * t, y0, y1, R); tiles(x0 + w * t, x1, y0, y1, R)
        else:
            tiles(x0, x1, y0, y0 + d * t, R); tiles(x0, x1, y0 + d * t, y1, R)
        return
    g = .09; x0 += g; x1 -= g; y0 += g; y1 -= g; w, d = x1 - x0, y1 - y0; h = R.choice((.2, .3, .45, .8)); k = R.random()
    box(R.choice(("canal_t1", "canal_t2", "canal_t3")), x0, x1, y0, y1, 0, h)
    if min(w, d) < 1:
        return
    if k < .3:
        n = max(3, int(d / .38))
        for i in range(n):
            y = y0 + .3 + (d - .6) * i / (n - 1); box("canal_f", x0 + .25, x1 - .25, y - .07, y + .07, h, h + .1)
    elif k < .5:
        q = min(w, d) * .3; lathe("canal_f", ((x0 + x1) / 2, (y0 + y1) / 2, h), [(q, 0), (q, .2), (q * .8, .2), (q * .8, .12), (q * .3, .12), (q * .3, .3)], 16)
    elif k < .75:
        q = min(w, d) * R.uniform(.25, .4); a = R.uniform(1, 2.6)
        lathe(R.choice(("canal_p", "canal_o", "copper")), ((x0 + x1) / 2, (y0 + y1) / 2, h), [(q, 0), (q, a), (q * .8, a + q * .4), (.05, a + q * .55)], 14)


def mouth(u, z, r, R):
    """崖から突き出した太い管の口(壁の座標系)"""
    L = R.uniform(1.2, 3); solid((u, 0, z), (u, -L, z), r * 1.25)
    with at(Matrix.Translation((u, 0, z)) @ Matrix.Rotation(math.pi / 2, 4, "X")):
        lathe("canal_o", (0, 0, 0), [(r * 1.25, 0), (r * 1.25, .3), (r, .3), (r, L - .3), (r * 1.18, L - .3), (r * 1.18, L), (r * .86, L), (r * .86, L - .25), (.02, L - .3)], 20)
        lathe("canal", (0, 0, L - .24), [(r * .84, 0), (.01, .01)], 20)


def street(side, k, R, wall_m):
    """道: 平らな面、階段・スロープ、岸側の縁石と手すり(橋の入口は空ける)"""
    z = LEVEL[side][k]; pts = profile(side, k); gaps = [span(side, k, y, y + D, 0) for y, D, _ in STONE] + openings(side, k, z)
    prism(wall_m, side, k, 0, seg_len(side, k), 0, 14, BOTTOM, z, z)
    for (d0, z0), (d1, z1) in zip(pts, pts[1:]):
        dz = abs(z1 - z0)
        if dz > 1.2:
            n = round(dz / .17)
            for j in range(n):
                h = max(z0, z1) - dz * (j if z0 > z1 else n - 1 - j) / n - dz / n; h = max(h, z + .02)
                prism("trim" if j % 2 else "wall_a", side, k, d0 + (d1 - d0) * j / n, d0 + (d1 - d0) * (j + 1) / n, 0, STREET_W, z - .5, h, h)
            for v in (2.6, 5.0):
                rail(spot(side, k, d0, v, z0), spot(side, k, d1, v, z1), 1.0, "brass_d", 1.2)
        elif dz or z0 > z:
            prism("wall_a", side, k, d0, d1, 0, STREET_W, z - .5, z0, z1)
        if d1 - d0 < .01:
            continue
        for a, b in pieces(d1 - d0, [(g - d0, h - d0) for g, h in gaps if h > d0 and g < d1]):
            za, zb = z0 + (z1 - z0) * a / (d1 - d0), z0 + (z1 - z0) * b / (d1 - d0)
            prism("trim", side, k, d0 + a, d0 + b, -.4, .4, z - 1, za + .12, zb + .12)
            rail(spot(side, k, d0 + a, -.1, za + .1), spot(side, k, d0 + b, -.1, zb + .1), 1.05, "brass_d", .55 if YS[k] < 130 else 1.2)


def walkway(side, k, z, R):
    """崖の歩廊。鉄の橋と機械の床へ出る所は、手すりを空ける"""
    L = seg_len(side, k); prism("wall_c", side, k, 0, L, -WALK_W, 0, z - .3, z, z)
    gaps = [span(side, k, y, y + D, -WALK_W) for y, D, h in TRUSS if h == z] + [span(side, k, y, y + d, -WALK_W) for s, y, h, w, d in DECKS if s == side and h == z] + openings(side, k, z)
    for a, b in pieces(L, [g for g in gaps if g[1] > 0 and g[0] < L]):
        rail(spot(side, k, a, -WALK_W + .1, z), spot(side, k, b, -WALK_W + .1, z), gap=.8 if YS[k] < 130 else 1.6)
    for i in range(int(L / 3) + 1):
        q = spot(side, k, i * 3, -WALK_W + .2, z - .3), spot(side, k, i * 3, 0, z - 2.6); tube("iron", q, .1, 5); solid(*q, .1)
    solid(spot(side, k, 0, -.2, z - .15), spot(side, k, L, -.2, z - .15), .3, False); solid(spot(side, k, 0, -1.6, z + 1.2), spot(side, k, L, -1.6, z + 1.2), 1.15, False)      # 床と、人が通る所
    for _ in range(R.randint(0, 2)):
        d = R.uniform(1, L - 1)
        for s, j, d0, za, zb, v0 in STAIRS:                                      # 階段の足元には立たせない
            d1 = d0 + flight(za, zb)[1]
            if (s, j, zb, v0) == (side, k, z, 0) and d0 - 1 < d < d1 + 1:
                d = d1 + 1.2 if d1 + 1.2 < L - .5 else d0 - 1.2
        stand(spot(side, k, d, -1.7, z), R)


def stairs():
    """岸の壁に沿って折り返しながら下りる鉄の階段。踊り場と手すりつき"""
    R = random.Random(31)
    for side, k, d0, za, zb, v0 in STAIRS:
        n, L = flight(za, zb); h = (za - zb) / 4; d1 = d0 + L; a, b = d0 + LAND, d1 - LAND
        P = lambda d, v, z: spot(side, k, d, v0 + v, z)
        for i in range(4):
            z0 = za - h * i; da, db = (a, b) if i % 2 == 0 else (b, a); vs = (-1.45, -.4) if i % 2 == 0 else (-2.55, -1.5)
            for j in range(n):
                e0, e1 = sorted((da + (db - da) * j / n, da + (db - da) * (j + 1) / n)); z = z0 - h * (j + 1) / n
                prism("trim" if j % 2 else "wall_a", side, k, e0, e1, v0 + vs[0], v0 + vs[1], z - .1, z, z)
            for v in vs:
                tube("iron", [P(da, v, z0 - .2), P(db, v, z0 - h - .2)], .13, 5); rail(P(da, v, z0), P(db, v, z0 - h), 1.0, "brass_d", .9)
            for u in (0, 1.2):
                solid(P(da, sum(vs) / 2, z0 + u), P(db, sum(vs) / 2, z0 - h + u), .5)
            if i < 3 and R.random() < .6:                                         # 上り下りする人
                j = R.randrange(3, n - 3); stand(P(da + (db - da) * (j + .5) / n, sum(vs) / 2, z0 - h * (j + 1) / n), R)
        for i in range(5 if v0 else 4):                                          # 踊り場。偶数=上り口の側
            z = za - h * i; e0, e1, end = (d0, a, d0 + .05) if i % 2 == 0 else (b, d1, d1 - .05)
            prism("wall_c", side, k, e0, e1, v0 - 2.6, v0, z - .25, z, z); solid(P(e0 + .2, -.2, z - .12), P(e1 - .2, -.2, z - .12), .3)
            rail(P(e0, -2.5, z), P(e1, -2.5, z), 1.05, "brass_d", .6); rail(P(end, -.1, z), P(end, -2.5, z), 1.05, "brass_d", .6)
            if i == 0:
                rail(P(a, -1.5, z), P(a, -2.5, z), 1.05, "brass_d", .5)
            elif i == 4:
                rail(P(a, -.4, z), P(a, -1.45, z), 1.05, "brass_d", .5)
            elif v0:
                rail(P(e0, -.1, z), P(e1, -.1, z), 1.05, "brass_d", .6)
        for d in (d0 + .1, a, b, d1 - .1):                                       # 柱。向こう側は、1つ下の踊り場の手すりまで
            tube("iron", [P(d, -2.5, za + 1.05 if d < (a + b) / 2 else za - h + 1.05), P(d, -2.5, zb)], .1, 6)
        if v0:
            for d in (d0 + .1, d1 - .1):
                tube("iron", [P(d, -.1, za - .3), P(d, -.1, zb)], .1, 6); tube("iron", [P(d, -2.5, zb), spot(side, k, d, 0, zb - 4)], .12, 6)


def lamps(side):
    """街灯は岸に沿って約15mおき。階段と橋の入口には立てない"""
    todo, last = 5.0 if side < 0 else 12.0, None; base = 0.0
    for k in range(len(YS) - 1):
        L = seg_len(side, k); gaps = [span(side, k, y, y + D, 0) for y, D, _ in STONE] + openings(side, k, LEVEL[side][k])
        while todo < base + L:
            d = todo - base; z = flat(side, k, d)
            if z is None or any(a - 1 < d < b + 1 for a, b in gaps):
                todo += .5; continue
            q = spot(side, k, d, .75, z); CROWD.append(q); assert last is None or todo - last >= 15; last = todo; todo += 15
            tube("iron", [q, q + Vector((0, 0, 3.6))], .08, 6); lathe("iron", q, [(.2, 0), (.2, .3), (.09, .55)], 8); ball("amber", q + Vector((0, 0, 3.8)), .26, seg=8); lathe("iron", q + Vector((0, 0, 4.0)), [(.36, 0), (.05, .3)], 8)
        base += L


def cliff(side, k, R):
    """谷の壁1区間: 窓・控え壁・歩廊・縦管・管の口。上は道と建物"""
    a, b, top = YS[k], YS[k + 1], LEVEL[side][k]; pa, pb = (wall(side, a), a), (wall(side, b), b)
    A, B = (pb, pa) if side > 0 else (pa, pb)
    X, W = frame(A, B, 0); y = (a + b) / 2; lod = max(1, lod_at(y)); inv = X.inverted()
    street(side, k, R, R.choice(("wall_a", "wall_b", "wall_c")))
    for z in WALKS:
        walkway(side, k, z, R)
    rng = [((d0, d0 + flight(za, zb)[1]) if side < 0 else (W - d0 - flight(za, zb)[1], W - d0), v0) for s, j, d0, za, zb, v0 in STAIRS if (s, j) == (side, k)]
    with at(X):
        box("wall_b", -3, W + 3, 14, 170, BOTTOM, top - .1)
        with at(Matrix.Translation((0, 0, -46))):
            facade(W, top + 45, R, lod, .3, fh=4.2)
        for u in (0, W * R.uniform(.35, .65)):                                   # 控え壁
            for (lo, hi), v0 in rng:
                if not v0 and lo - 1 < u < hi + 1:
                    u = lo - 1.1 if lo > 3 else hi + 1.1
            solid((u, -.4, BOTTOM), (u, -.4, top - 2.5), .95)
            box("wall_c", u - .7, u + .7, -1.1, .2, BOTTOM, top - 2.5); box("trim", u - .95, u + .95, -1.4, .2, top - 2.9, top - 2.4)
        for z in WALKS:                                                         # 歩廊に出る扉
            cliff_door(W * R.uniform(.12, .28), z, W); cliff_door(W * R.uniform(.72, .88), z, W)
        used = []
        for _ in range(200):                                                     # 縦の太い管。歩廊の外側を通し、鉄の橋の入口は避ける
            u, r_, z = R.uniform(1, W - 1), R.uniform(.35, 1.0), clear(R.uniform(-22, 3), 1); u2 = u + (3.2 * r_ + R.uniform(0, 2)) * (1 if u < W / 2 else -1) * (R.random() < .4); v = -WALK_W - r_ * 1.4 - .3; zt = top - R.uniform(3.2, 4.6)
            lo, hi = min(u, u2) - r_ * 1.35, max(u, u2) + r_ * 1.35
            if len(used) == 6 or any(lo < q and p < hi for p, q in used) or any(drops_on((X @ Vector((q, v, 0))).y, 20, r_) for q in (u, u2)):
                continue
            used.append((lo, hi))
            for (p, q), v0 in rng:
                if lo < q + .3 and p - .3 < hi:
                    if v0:                                                       # 歩廊の外の階段の、さらに外を通す
                        v = min(v, v0 - 2.6 - r_ * 1.4 - .3)
                    else:                                                        # 階段の前をふさがないよう、歩廊の下から出す
                        zt = WALKS[0] - 3.4 - 1.4 * r_; z = min(z, clear(zt - 3, 1))
            pipe(R.choice(("canal_p", "canal_p", "copper", "pipe")), [(u, 1.5, zt), (u, v, zt)] + ([(u, v, z), (u2, v, z)] if u2 != u else []) + [(u2, v, BOTTOM)], r_, 12, "canal_f", 5)
        for _ in range(3):
            q = R.uniform(.9, 1.9); u, z = R.uniform(2, W - 2), clear(R.uniform(-32, 8), q * 1.25)
            if z > WALKS[0] and any(not v0 and lo - q * 1.3 < u < hi + q * 1.3 for (lo, hi), v0 in rng):
                z = WALKS[0] - 3.2 - q * 1.25
            if any(v0 and lo - q * 1.3 < u < hi + q * 1.3 for (lo, hi), v0 in rng):      # 階段に吹きつけない所へ
                u = max((2, W - 2), key=lambda e: min(abs(e - x) for (lo, hi), v0 in rng if v0 for x in (lo, hi)) * (1 if not any(v0 and lo < e < hi for (lo, hi), v0 in rng) else -1))
            mouth(u, z, q, R)
        # 建物の列: 奥ほど高い。角では隣の区間の建物とぶつからないように幅を詰める
        for v0, D, lo, hi in ((5.6, 8, 6, 13), (15, 10, 13, 24), (28, 13, 20, 38)):
            e = [[(inv @ miter(side, i, v)).x for v in (v0, v0 + D)] for i in ((k + 1, k) if side > 0 else (k, k + 1))]
            u, end = max(-2.5, min(2.5, max(e[0]))) + R.uniform(0, .4), W + max(-2.5, min(2.5, min(e[1]) - W))
            while u < end - 3:
                w = min(R.uniform(5, 9.5) * (1 + v0 / 60), end - u - .2); h = R.uniform(lo, hi)
                if end - u - w < 3.4:                                           # 半端なすき間を残さない
                    w = end - u - .2
                rf = R.choice(("flat", "gable", "barrel", "gable", "spire" if v0 > 10 else "flat")); j = R.uniform(-.3, .5)
                block((u, v0 + j), (u + w, v0 + j), D, top, top + h, R, wall=R.choice(("wall_a", "wall_b", "wall_c", "cream_w")), lod=lod_at(y) if v0 < 10 else max(1, lod_at(y)),
                      roof=rf, roof_m=R.choice(("copper", "orange", "tin", "red_tile", "copper_d")), rh=w * R.uniform(1, 1.6) if rf == "spire" else R.uniform(2, 3.6), lit=.4, street=v0 < 10)
                u += w + R.uniform(.2, 1.4)
    L = seg_len(side, k)
    for _ in range(6 if y < 130 else 2):
        d = R.uniform(.5, L - .5); z = flat(side, k, d, .3)
        if z is not None:
            stand(spot(side, k, d, R.uniform(1.5, 4.2), z), R)


def cliffs():
    R = random.Random(204)
    for side in (-1, 1):
        lamps(side)
        for k in range(len(YS) - 1):
            cliff(side, k, R)
    box("wall_b", -300, 300, 190, 700, BOTTOM, STREET - 1)                        # 谷の突き当たり
    box("canal", -80, 80, 0, 200, BOTTOM - 1, BOTTOM)                             # 霧の下(見えない)


def machinery():
    """谷の中に何層も詰めた配管。下の層ほど本数が多い"""
    R = random.Random(77)
    for z0, nx, ny in ((8, 5, 2), (2, 12, 3), (-5, 18, 4), (-12, 23, 5), (-20, 27, 6), (-29, 30, 7), (-39, 32, 8), (-50, 34, 8)):
        top = z0 > -3; mats = ("copper", "pipe", "canal_o", "canal_p") if top else ("canal_p", "canal_p", "canal_o")
        for _ in range(nx):                                                      # 岸から岸へ
            r = R.choice((.35, .5, .7, .95, 1.3)); z = clear(z0 + R.uniform(-2.5, 2.5), r); y = 36 + 146 * R.random() ** 1.35
            s = R.choice((-1, 1)); m = R.choice(mats); k = R.random()
            n = 1 if r > .9 else R.randint(1, 3); y = dodge(y, [i * r * 2.8 for i in range(n)], z, r)
            for i in range(n):
                o = i * r * 2.8; yy = y + o; a, b = wall(s, yy) + s, wall(-s, yy) - s; mid = a + (b - a) * R.uniform(.3, .7) if i == 0 else mid - s * o
                if k < .4:
                    pts = [(a, yy, z), (b, yy, z)]
                elif k < .75:                                                    # 途中で曲がって下へ
                    pts = [(a, yy, z), (mid, yy, z), (mid, yy, BOTTOM)]
                else:                                                            # 谷に沿って折れてから下へ
                    y2 = yy + R.choice((-1, 1)) * R.uniform(7, 15); pts = [(a, yy, z), (mid, yy, z), (mid, y2, z), (mid, y2, BOTTOM)]
                if pts[-1][2] == BOTTOM and drops_on(pts[-1][1], z, r):              # 鉄の橋を貫くなら、向こう岸まで渡す
                    pts = [(a, yy, z), (b, yy, z)]
                pipe(m, pts, r, 14 if y < 80 else 9, "canal_f" if not top else "brass_d", 3.4)
        for i in range(ny):                                                      # 谷に沿う太い管
            t = -.8 + 1.6 * (i + R.uniform(.2, .8)) / ny; r = R.uniform(.7, 1.7); z = clear(z0 - 3 + R.uniform(-1.5, 1.5), r); y0 = next(q for q in iter(lambda: R.uniform(36, 80), None) if not drops_on(q, z, r))
            for q in STAIRS:                                                     # 歩廊の外の階段から離す
                if q[5] and q[0] * t > 0 and q[4] - 1 - r < z < q[3] + 2 + r and y0 < stair_y(q)[1] + 2:
                    t = q[0] * min(abs(t), 1 - (5.9 + 1.4 * r) / min(hw(e) for e in stair_y(q)))
            ys = [y0] + [q for q in YS if q > y0 + 6]; pts = [Vector((cx(q) + t * hw(q), q, z)) for q in ys]
            pipe(R.choice(("canal_p", "canal_o")), [Vector((pts[0].x, pts[0].y, BOTTOM))] + pts, r, 16, "canal_f", 4)
    # 機械の床。歩廊と同じ高さで、そのまま歩いて出られる
    for s, y, z, w, d in DECKS:
        x = min((xat(s, y, -WALK_W), xat(s, y + d, -WALK_W)), key=lambda q: s * q); x0, x1 = sorted((max((xat(s, y, -WALK_W), xat(s, y + d, -WALK_W)), key=lambda q: s * q) + s * .3, x - s * w))
        with at(Matrix.Translation((0, 0, z))):
            e = x - s * w; box("canal_o", x0, x1, y, y + d, -.6, -.02); tiles(*sorted((x - s * 2, e)), y, y + d, R)
            rail((e, y, .2), (e, y + d, .2), gap=.6); rail((x0, y, .2), (x1, y, .2), gap=.6)
            for v in (y + .6, y + d - .6):
                tube("canal_o", [(e + s * .6, v, -.6), (e + s * .6, v, BOTTOM - z)], .38, 9); tube("iron", [(e + s * .6, v, -6), (x, v, -.6)], .16, 6)
            person((x - s, y + d * .5, 0), R)
    # アーチの口が並ぶダクトの箱
    for x, y, z, w, d, h, a in ((-7, 62, -9, 5, 20, 5, .25), (6, 88, -15.5, 5, 14, 5, -.2), (-4, 76, -30, 7, 26, 6, .1), (9, 50, -30, 6, 18, 6, -.15)):
        with at(Matrix.Translation((x + cx(y), y, z)) @ Matrix.Rotation(a, 4, "Z")):
            box("canal_o", -w / 2, w / 2, 0, d, 0, h); box("canal_f", -w / 2 - .15, w / 2 + .15, -.15, d + .15, h, h + .25)
            for k in range(1, int(d / 2.5) + 1):
                box("canal_f", -w / 2 - .1, w / 2 + .1, k * 2.5 - .1, k * 2.5 + .1, 0, h + .4); box("canal_p", -w * .28, w * .1, k * 2.5 - 1.9, k * 2.5 - .7, h, h + .7)
            q = w * .33; pts = [(q * math.cos(math.pi * i / 14), h * .4 + q * math.sin(math.pi * i / 14)) for i in range(15)]
            add("canal", [(u, -.05, v) for u, v in [(-q, .2), (q, .2)] + pts], [tuple(range(17))]); tube("canal_p", [(u, -.12, v) for u, v in [(q, .2)] + pts + [(-q, .2)]], .16, 7)
            for u in (-w / 2 + .5, w / 2 - .5):
                for v in (1, d - 1):
                    tube("canal_o", [(u, v, 0), (u, v, BOTTOM - z)], .4, 9)


def arch_bridge(y, D, z, R, n=14, truss=False):
    """岸から岸への橋。truss=歩廊どうしを結ぶ鉄骨、そうでなければ道どうしを結ぶ石のアーチ。手すりは岸の端で止める"""
    v0 = -WALK_W if truss else 0; ends = [(xat(-1, v, v0), xat(1, v, v0)) for v in (y, y + D)]
    a, b = min(e[0] for e in ends) - .4, max(e[1] for e in ends) + .4
    box("iron" if truss else "wall_a", a, b, y, y + D, z - .7, z - .02)
    for v, (a, b) in zip((y, y + D), ends):
        L = b - a; rail((a, v, z), (b, v, z), 1.2, "iron" if truss else "brass_d", .6, .06)
        if truss:
            k = int(L / 2.2)
            tube("iron", [(a, v, z - 2.6), (b, v, z - 2.6)], .16, 6)
            for i in range(k):
                u, w = a + L * i / k, a + L * (i + 1) / k; tube("iron", [(u, v, z - 2.6), (w, v, z - .4)], .1, 5); tube("iron", [(u, v, z - .4), (u, v, z - 2.6)], .1, 5)
        else:
            f = lambda t: Vector((a + L * t, v, z - 9.5 + 8.4 * math.sin(math.pi * t)))
            pts = [f(i / 22) for i in range(23)]; tube("trim", pts, .5, 8)
            for p in pts[1:-1]:
                tube("wall_c", [p, (p.x, v, z - .6)], .2, 6)
    for _ in range(n):
        stand(Vector((R.uniform(a + 2, b - 2), y + R.uniform(.7, D - .7), z)), R)


def bridges():
    R = random.Random(52)
    for i in (0, 2):
        arch_bridge(*STONE[i], R, (12, 5)[i // 2])
    for i, t in enumerate(TRUSS):
        arch_bridge(*t, R, 2 - i, True)
    y, D, z = STONE[1]
    for s in (-1, 1):                                                            # 塔へ渡る橋
        q = [xat(s, v, 0) for v in (y, y + D)]; x0, x1 = sorted((max(q, key=lambda x: s * x) + s * .4, TOWER[0] + s * 8)); box("wall_a", x0, x1, y, y + D, z - 1, z - .02)
        for v, x in zip((y, y + D), q):
            rail((x, v, z), (TOWER[0] + s * 10.9, v, z), 1.2, "brass_d", .7)
        tube("trim", [Vector((x0, y, z - 8)).lerp(Vector((x1, y, z - 8)), i / 14) + Vector((0, 0, 6.6 * math.sin(math.pi * i / 14))) for i in range(15)], .45, 8)
        for _ in range(3):
            stand(Vector((R.uniform(x0 + 1, x1 - 1), R.uniform(y + .8, y + D - .8), z)), R)


def gear(c, r, m, n, w, t=.8):
    """カメラ側を向いた歯車の輪。w=輪の幅、t=厚み"""
    with at(Matrix.Translation(c) @ Matrix.Rotation(math.pi / 2, 4, "X")):
        k = 60; prof = [(r - w, 0), (r, 0), (r, t), (r - w, t)]
        vs = [(q * math.cos(2 * math.pi * j / k), q * math.sin(2 * math.pi * j / k), h) for q, h in prof for j in range(k)]
        add(m, vs, [(i * k + j, i * k + (j + 1) % k, ((i + 1) % 4) * k + (j + 1) % k, ((i + 1) % 4) * k + j) for i in range(4) for j in range(k)])
        for j in range(n):
            with at(Matrix.Rotation(2 * math.pi * j / n, 4, "Z")):
                p = 2 * math.pi * r / n; a, b, h = p * .27, p * .17, r * .11
                add(m, [(r - .1, -a, 0), (r - .1, a, 0), (r + h, b, 0), (r + h, -b, 0), (r - .1, -a, t), (r - .1, a, t), (r + h, b, t), (r + h, -b, t)], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def clock_tower():
    """谷の中から立つ時計塔: 太い柱脚、四隅の煙突、歯車の文字盤、鐘楼、玉ねぎ形の銅屋根"""
    R = random.Random(9); x, y = TOWER; z = STREET
    lathe("wall_b", (x, y, 0), [(10.5, BOTTOM), (9.2, -30), (8.6, 0), (8.6, z - 6), (10.5, z - 2), (11.5, z - .6), (11.5, z)], 16)
    for k in (-34, -22, -10, 2, 10):
        lathe("trim", (x, y, k), [(9.8, 0), (9.8, .8)], 16)
    for i in range(16):
        t = 2 * math.pi * i / 16; d = Vector((math.cos(t), math.sin(t), 0)); q = Vector((x, y, 0))
        tube("canal_p" if i % 2 else "canal_o", [q + d * 9.6 + Vector((0, 0, z - 6)), q + d * 10.6 + Vector((0, 0, BOTTOM))], .5 if i % 2 else .3, 9)
        if i not in (0, 7, 8, 15):                                               # 橋の入口は空ける
            rail(q + d * 11.2 + Vector((0, 0, z)), q + Vector((math.cos(t + math.pi / 8), math.sin(t + math.pi / 8), 0)) * 11.2 + Vector((0, 0, z)), 1.2, "brass_d", .8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            rail((x + sx * 10.9, y + sy * 2.5, z), (x + sx * 11.2 * math.cos(math.pi / 8), y + sy * 11.2 * math.sin(math.pi / 8), z), 1.2, "brass_d", .8)
    w = 6.6; block((x - w, y - w), (x + w, y - w), 2 * w, z, 31, R, wall="wall_a", lod=1, roof="none", lit=.5, street=True)
    box("trim", x - w - .6, x + w + .6, y - w - .6, y + w + .6, 30.6, 31.6)
    c = Vector((x, y - w - .3, 39)); box("wall_b", x - w + .3, x + w - .3, y - w + .3, y + w - .3, 31.6, 47.4)
    dial(c, 5.6, "amber", R, hands=False); gear(c + Vector((0, -.35, 0)), 6.7, "brass", 28, 1.2, 1.0)
    for i in range(12):                                                          # 透かしの骨と目盛り
        t = math.pi * i / 6; d = Vector((math.cos(t), 0, math.sin(t))); tube("iron", [c + d * 4.1 + Vector((0, -.4, 0)), c + d * 5.4 + Vector((0, -.4, 0))], .24 if i % 3 == 0 else .13, 6)
    gear(c + Vector((-1.7, -.5, -1.6)), 2.0, "copper", 16, .6, .4); gear(c + Vector((1.5, -.5, -2.4)), 1.3, "copper_d", 12, .45, .4)
    for a, l, t in ((2.1, 3.0, .2), (.95, 4.5, .14)):
        tube("iron", [c + Vector((0, -1.1, 0)), c + Vector((math.cos(a) * l, -1.1, math.sin(a) * l))], t, 6, t * .4)
    ball("brass", c + Vector((0, -1.1, 0)), .5)
    gear(Vector((x + 9.3, y - w - .2, 33.4)), 2.9, "copper", 16, .9, .9); tube("iron", [(x + 9.3, y - w - 1.4, 33.4), (x + 9.3, y, 33.4)], .5, 9)   # 横の大歯車
    for a in range(3):
        t = a * math.pi / 3; d = Vector((math.cos(t), 0, math.sin(t))) * 2.3; o = Vector((x + 9.3, y - w - .6, 33.4)); tube("copper_d", [o - d, o + d], .22, 6)
    for sx in (-1, 1):                                                           # 四隅の煙突
        for sy in (-1, 1):
            p = (x + sx * (w + .6), y + sy * (w + .6), z)
            lathe("copper_d", p, [(1.2, 0), (1.0, 6), (.8, 26), (1.15, 26.3), (1.15, 27.2), (.75, 27.4), (.7, 31.5), (1.0, 31.8), (1.0, 32.6)], 14)
            for k in (5, 12, 19):
                lathe("brass", (p[0], p[1], z + k), [(1.15, 0), (1.15, .5)], 14)
    box("trim", x - w - .5, x + w + .5, y - w - .5, y + w + .5, 47.2, 48.2)
    for i in range(8):                                                           # 鐘楼
        t = math.pi / 8 + i * math.pi / 4; lathe("wall_a", (x + 4 * math.cos(t), y + 4 * math.sin(t), 48.2), [(.45, 0), (.4, 4)], 8)
    lathe("brass", (x, y, 49), [(1.7, 0), (1.3, .5), (1.0, 1.7), (.3, 2.4), (.1, 3)], 16)
    lathe("copper", (x, y, 52.2), [(5.2, 0), (5.2, .5), (4.2, .8), (4.7, 1.8), (4.4, 3), (3.1, 4.3), (1.4, 5.3), (.5, 6.2), (.15, 8)], 24)


def far_city():
    R = random.Random(12)
    for _ in range(170):
        Y = R.uniform(200, 430); X = R.uniform(-.95, .95) * Y; gap = abs(X / Y - TOWER[0] / TOWER[1] + .02)
        top = 52 + Y * math.tan(math.radians(R.uniform(-5, 4.3 if gap > .16 else -2))); W = R.uniform(12, 26)       # 塔の後ろは空ける
        block((X - W / 2, Y), (X + W / 2, Y), W * .8, STREET - 2, max(28, top), R, wall=R.choice(("wall_a", "wall_b")), lod=2, roof=R.choice(("flat", "gable", "barrel", "spire")), rh=W * R.uniform(.4, .8), lit=.2)


def airship():
    c = Vector((-13, 186, 63)); ball("copper", c, 5, (2.6, 1, 1), 20)
    for k in (-7, -3, 1, 5):
        r = 5 * math.sqrt(1 - (k / 13) ** 2) * 1.02; tube("brass", [c + Vector((k, r * math.cos(t), r * math.sin(t))) for t in [i * math.pi / 12 for i in range(26)]], .16, 6)
    box("wall_c", c.x - 4, c.x + 3, c.y - 1, c.y + 1, c.z - 7.4, c.z - 5.6)
    for i in range(5):
        add("lit", [(c.x - 3.4 + i * 1.3 + a, c.y - 1.05, c.z + b) for a, b in ((0, -6.8), (.7, -6.8), (.7, -6.1), (0, -6.1))], [(0, 1, 2, 3)])
    for d in ((0, 1), (0, -1), (-1, 0), (1, 0)):
        o = c + Vector((-10, 0, 0)); e = Vector((0, d[0], d[1])); add("copper_d", [o + e * 2, o + e * 6 + Vector((-4, 0, 0)), o + e * 6 + Vector((-6, 0, 0)), o + e * .5 + Vector((-3, 0, 0))], [(0, 1, 2, 3)])


# ============================================================ 手前の額縁(暗い影)。左に太い管とバルブ、右上に吊りランプ
def V(u, v, d):
    """画面の位置(左右・上下とも-1〜1)に見える、奥行きdの点"""
    k = 18 / LENS; x, y = u * k * d, v * k * d * 9 / 16
    return EYE + Vector((x, d * math.cos(PITCH) + y * math.sin(PITCH), -d * math.sin(PITCH) + y * math.cos(PITCH)))


def foreground():
    with layer("fg"):
        pipe("dark", [V(-.955, -1.3, 4), V(-.955, .86, 4), V(-.52, .93, 4), V(-.52, 1.4, 4)], .13, 24)
        for v in (-.72, -.2, .42):
            a, b = V(-.955, v - .02, 4), V(-.955, v + .02, 4); tube("dark_l", [a, b], .175, 24)
            for i in range(10):
                t = 2 * math.pi * i / 10; ball("dark_l", b + Vector((.15 * math.cos(t), .15 * math.sin(t), .015)), .014, seg=8)
        pipe("dark_l", [V(-1.2, -.5, 3.9), V(-.875, -.5, 3.9), V(-.875, -1.3, 3.9)], .05, 16)
        o = V(-.955, .1, 3.72); tube("dark_l", [V(-.955, .1, 4), o], .03, 10)                                      # バルブの輪
        tube("dark_l", [o + Vector((.2 * math.cos(t), 0, .2 * math.sin(t))) for t in [k * math.pi / 20 for k in range(42)]], .017, 10)
        for i in range(5):
            t = .3 + 2 * math.pi * i / 5; tube("dark_l", [o, o + Vector((.2 * math.cos(t), 0, .2 * math.sin(t)))], .012, 8)
        a = V(1.1, .86, 4); b = V(.76, .86, 4); tube("dark", [a, b], .03, 10); tube("dark_l", [V(1.1, .5, 4), a.lerp(b, .55)], .02, 8)   # 腕木とランプ
        tube("dark_l", [b + Vector((.08 * math.sin(t), 0, -.08 + .08 * math.cos(t))) for t in [k * math.pi / 12 for k in range(20)]], .012, 8)
        q = b + Vector((0, 0, -.2)); tube("dark_l", [b, q], .008, 6)
        lathe("dark", q, [(.15, -.13), (.13, -.09), (.05, -.02), (.03, 0)], 20); lathe("amber", q, [(.062, -.36), (.085, -.3), (.085, -.18), (.06, -.13)], 16); lathe("dark", q, [(.05, -.44), (.11, -.41), (.12, -.38), (.12, -.36)], 20)
        for i in range(6):
            t = math.pi * i / 3; tube("dark_l", [q + Vector((.115 * math.cos(t), .115 * math.sin(t), h)) for h in (-.37, -.12)], .007, 6)


# ============================================================ 材質
HAZE, TEAL, MIST = (.50, .41, .15), (.034, .145, .105), (.235, .265, .125)      # 遠くのもや、谷の深い所、霧の上のほう
FOG_TOP, FOG_DEPTH = 6.0, 22.0      # この高さから下が霧。FOG_DEPTH m ごとに見える量が1/2.7になる
assert math.exp(-(FOG_TOP + 60) / FOG_DEPTH) < .06 < .5 < math.exp(-(FOG_TOP + 6) / FOG_DEPTH)      # 60m下は見えず、上の層は見える
COL = {   # 名前: (色, 金属, 粗さ)
    "wall_a": ((.40, .27, .13), 0, .8), "wall_b": ((.23, .135, .07), 0, .8), "wall_c": ((.17, .115, .07), 0, .7), "cream_w": ((.56, .42, .21), 0, .8),
    "trim": ((.33, .22, .11), .0, .6), "iron": ((.075, .06, .05), .2, .5), "tin": ((.27, .25, .17), .2, .5), "pipe": ((.20, .17, .11), .2, .45),
    "copper": ((.46, .175, .085), .2, .45), "copper_d": ((.25, .12, .07), .2, .5), "brass": ((.50, .33, .12), .3, .4), "brass_d": ((.24, .17, .08), .3, .5),
    "orange": ((.72, .27, .11), 0, .6), "red_tile": ((.45, .13, .075), 0, .6), "red": ((.48, .07, .045), 0, .5), "red_c": ((.55, .06, .035), 0, .5), "cream_c": ((.80, .62, .34), 0, .6), "red_d": ((.10, .045, .05), 0, .7),
    "teal": ((.10, .20, .16), .1, .5), "cream": ((.75, .62, .36), 0, .6), "mural_bg": ((.42, .32, .17), 0, .8), "mural_o": ((.66, .20, .09), 0, .8),
    "mural_c": ((.74, .58, .33), 0, .8), "mural_t": ((.19, .35, .28), 0, .8), "canal": ((.012, .045, .038), 0, .6), "canal_t1": ((.09, .34, .27), 0, .6), "canal_t2": ((.14, .36, .25), 0, .6), "canal_t3": ((.07, .25, .22), 0, .6),
    "canal_p": ((.25, .42, .29), 0, .45), "canal_f": ((.33, .44, .26), 0, .5), "canal_o": ((.40, .40, .21), 0, .6),
    "cloth_a": ((.10, .075, .07), 0, .9), "cloth_b": ((.24, .15, .09), 0, .9), "cloth_c": ((.05, .05, .05), 0, .9), "cloth_r": ((.42, .15, .08), 0, .9), "skin": ((.52, .30, .18), 0, .7),
    "glass": ((.05, .065, .055), .0, .2), "glass_t": ((.10, .22, .18), 0, .2),
    "dark": ((.030, .044, .046), 0, .7), "dark_l": ((.050, .068, .068), 0, .6), "sheet": ((.085, .10, .092), 0, .9), "banner": ((.075, .036, .042), 0, .9), "banner_l": ((.12, .058, .058), 0, .9), "bird": ((.032, .034, .034), 0, .6),
}
GLOW = {"lit": ((1.0, .38, .07), .75), "amber": ((1.0, .45, .10), .9), "lamp": ((.80, .85, .55), .9)}
MATS = {}


def material(name):
    if name in MATS:
        return MATS[name]
    m = MATS[name] = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial")

    def math_(op, a, b=0.0, clamp=False):
        n = N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def emission(col, k=1.0):
        e = N.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*col, 1); e.inputs["Strength"].default_value = k
        return e.outputs[0]

    if name in GLOW:
        surf = emission(*GLOW[name])
    else:
        col, metal, rough = COL[name]
        b = N.new("ShaderNodeBsdfPrincipled"); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
        geo = N.new("ShaderNodeNewGeometry"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, .28)   # 縦に垂れる汚れ
        L.new(geo.outputs["Position"], mp.inputs["Vector"])
        dirt = None
        for sc_, w in ((.35, .5), (2.6, .5)):
            t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = sc_; t.inputs["Detail"].default_value = 4
            L.new(mp.outputs[0], t.inputs["Vector"]); v = math_("MULTIPLY", t.outputs[0], w); dirt = v if dirt is None else math_("ADD", dirt, v)
        gain = math_("ADD", math_("MULTIPLY", dirt, 1.7), .15)
        mul = N.new("ShaderNodeVectorMath"); mul.operation = "SCALE"; mul.inputs[0].default_value = col; L.new(gain, mul.inputs["Scale"])
        L.new(mul.outputs[0], b.inputs["Base Color"]); surf = b.outputs[0]
    # もやの量は別パスに書き出し、輪郭線を引いた後に重ねる
    g2 = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(g2.outputs["Position"], sep.inputs[0])
    wisp = N.new("ShaderNodeTexNoise"); wisp.inputs["Scale"].default_value = .034; wisp.inputs["Detail"].default_value = 3; L.new(g2.outputs["Position"], wisp.inputs["Vector"])
    z = math_("ADD", sep.outputs[2], math_("MULTIPLY", math_("SUBTRACT", wisp.outputs[0], .5), 46.0))
    low = math_("SUBTRACT", 1.0, math_("EXPONENT", math_("DIVIDE", math_("MINIMUM", math_("SUBTRACT", z, FOG_TOP), 0.0), FOG_DEPTH)))
    dist = N.new("ShaderNodeCameraData").outputs["View Distance"]
    far = math_("MULTIPLY", math_("SUBTRACT", 1.0, math_("EXPONENT", math_("DIVIDE", math_("MINIMUM", math_("SUBTRACT", 62.0, dist), 0.0), 200.0))), .92)
    deep = N.new("ShaderNodeValToRGB"); L.new(low, deep.inputs[0]); e = deep.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .25, (*MIST, 1), .92, (*TEAL, 1)
    tone = N.new("ShaderNodeVectorMath"); tone.operation = "SCALE"; L.new(deep.outputs["Color"], tone.inputs[0]); L.new(math_("ADD", math_("MULTIPLY", wisp.outputs[0], 1.1), .45), tone.inputs["Scale"])
    for k, sock, inp in (("fog_a", low, "Value"), ("haze_a", far, "Value"), ("fog_c", tone.outputs[0], "Color")):
        a = N.new("ShaderNodeOutputAOV"); a.aov_name = k; L.new(sock, a.inputs[inp])
    L.new(surf, out.inputs["Surface"])
    return m


def build_meshes():
    total = 0
    for (lay, name), (V, Fc) in GEO.items():
        me = bpy.data.meshes.new(f"{lay}_{name}"); me.from_pydata(V, [], Fc); me.materials.append(material(name))
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update(); me.set_sharp_from_angle(angle=math.radians(38))
        o = bpy.data.objects.new(me.name, me); bpy.context.collection.objects.link(o); total += len(Fc)
        if lay == "fg":                                              # 近くで見える角だけ丸める(遠景の丸みは1画素未満)
            b = o.modifiers.new("R", "BEVEL"); b.width = .012; b.segments = 3; b.limit_method = "ANGLE"; b.angle_limit = math.radians(50)
    print(f"faces {total} objects {len(GEO)} build {time.time() - T0:.1f}s", flush=True)


# ============================================================ 空・光・カメラ
def sky():
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; N, L = nt.nodes, nt.links; N.clear()
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Window"], sep.inputs[0])
    ramp = N.new("ShaderNodeValToRGB"); e = ramp.color_ramp.elements
    stops = [(.843, (.80, .66, .28)), (.885, (1.0, .87, .50)), (.92, (.66, .47, .20)), (.95, (.34, .23, .105)), (.98, (.17, .12, .065)), (1.0, (.07, .058, .042))]
    e[0].position, e[0].color = stops[0][0], (*stops[0][1], 1); e[1].position, e[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        x = e.new(p); x.color = (*c, 1)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.2, 9, 1); L.new(tc.outputs["Window"], mp.inputs["Vector"])
    no = N.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1.6; no.inputs["Detail"].default_value = 7; no.inputs["Distortion"].default_value = .6; L.new(mp.outputs[0], no.inputs["Vector"])
    # 雲: 高さをノイズでずらし、明暗の帯を作る
    a = N.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"; L.new(no.outputs[0], a.inputs[0]); a.inputs[1].default_value = .06; a.inputs[2].default_value = -.03
    b = N.new("ShaderNodeMath"); b.operation = "ADD"; L.new(sep.outputs[1], b.inputs[0]); L.new(a.outputs[0], b.inputs[1]); L.new(b.outputs[0], ramp.inputs[0])
    cam, amb, mix, out, lp = (N.new("ShaderNode" + k) for k in ("Background", "Background", "MixShader", "OutputWorld", "LightPath"))
    L.new(ramp.outputs[0], cam.inputs["Color"]); amb.inputs["Color"].default_value = (.50, .43, .27, 1); amb.inputs["Strength"].default_value = .62
    L.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); L.new(amb.outputs[0], mix.inputs[1]); L.new(cam.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs[0])


def lights():
    ld = bpy.data.lights.new("sun", "SUN"); ld.energy = 2.3; ld.color = (1, .80, .48); ld.angle = math.radians(5)
    o = bpy.data.objects.new("sun", ld); bpy.context.collection.objects.link(o)
    o.rotation_euler = Vector((.34, .46, -.82)).to_track_quat("-Z", "Y").to_euler()      # 左手前の上から


def camera():
    cd = bpy.data.cameras.new("cam"); cd.sensor_width = 36; cd.sensor_fit = "HORIZONTAL"; cd.lens = LENS; cd.clip_start = .1; cd.clip_end = 2000
    o = bpy.data.objects.new("cam", cd); bpy.context.collection.objects.link(o); sc.camera = o
    if CAM == "ref":
        o.location = EYE; o.rotation_euler = (math.pi / 2 - PITCH, 0, 0)
    elif CAM == "street":                                       # 確認用: 左岸の階段・扉・街灯を寄りで見る
        o.location = (-6, 36, 29); o.rotation_euler = (Vector((-25, 62, 18)) - o.location).to_track_quat("-Z", "Y").to_euler()
    elif CAM == "stairs":                                       # 確認用: 右岸の、道→歩廊→下の歩廊の階段
        o.location = (-8, 58, 13); o.rotation_euler = (Vector((26, 80, 6)) - o.location).to_track_quat("-Z", "Y").to_euler()
    else:                                                       # 谷の縁から、霧の底をのぞき込む
        o.location = (-13, 34, 40); o.rotation_euler = (Vector((5, 82, -8)) - o.location).to_track_quat("-Z", "Y").to_euler()


for f in (cliffs, stairs, machinery, bridges, clock_tower, far_city, airship, foreground, settle):
    f(); print(f.__name__, f"{time.time() - T0:.1f}s", flush=True)
build_meshes(); sky(); lights(); camera()

r = sc.render; r.engine = "CYCLES"; r.resolution_x = WIDTH; r.resolution_y = round(WIDTH * 9 / 16); r.filepath = OUT; r.image_settings.file_format = "PNG"
c = sc.cycles; c.samples = SAMPLES; c.use_adaptive_sampling = True; c.adaptive_threshold = .03; c.use_denoising = True; c.max_bounces = 4; c.device = "CPU"
sc.view_settings.view_transform = "Standard"
for k, t in (("fog_a", "VALUE"), ("haze_a", "VALUE"), ("fog_c", "COLOR")):
    a = sc.view_layers[0].aovs.add(); a.name = k; a.type = t
import illust_look
look = illust_look.enable(sc, **{"線の色": (.022, .014, .008, 1), "線の太さ": 0.0, "細い線の濃さ": .45, "線のゆれ": 5.0, "太い線の段差": .05, "細い線の段差": .012, "角の線": 1.9, "影の濃さ": .46, "影の範囲": .62, "筆の大きさ": 4.0, "絵の具のむら": .35, "彩度": 1.02, **json.loads(os.environ.get("LOOK") or "{}")})
t = sc.compositing_node_group; rl = next(n for n in t.nodes if n.type == "R_LAYERS"); img = look.outputs["Image"]
for fac, col in (("fog_a", rl.outputs["fog_c"]), ("haze_a", (*HAZE, 1))):          # 線画の上に 谷の霧 → 遠くのもや
    m = t.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; t.links.new(rl.outputs[fac], m.inputs[0]); t.links.new(img, m.inputs[6]); img = m.outputs[2]
    if isinstance(col, tuple):
        m.inputs[7].default_value = col
    else:
        t.links.new(col, m.inputs[7])
t.links.new(img, next(n for n in t.nodes if n.type == "GROUP_OUTPUT").inputs[0])
if BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
bpy.ops.render.render(write_still=True)
print(f"done {time.time() - T0:.1f}s", flush=True)
