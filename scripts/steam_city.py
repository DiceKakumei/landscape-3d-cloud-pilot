"""
スチームパンクの谷の街。参考画像(1211x908の画面で見た画素位置)から、奥行きを決めて3D座標を逆算して置く。
使い方: blender --background --python steam_city.py -- <out.png> <幅px> <サンプル> <ref|alt> [保存する.blend]
外部素材なし(すべてbpyの手続き生成)。仕上げはアドオン illust_look。
"""
import bpy, math, random, sys, time
from contextlib import contextmanager
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, WIDTH, SAMPLES, CAM = argv[0], int(argv[1]), int(argv[2]), argv[3]
BLEND = argv[4] if len(argv) > 4 else ""
T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------- 参考画像の画素 → 3D ----------
CX, CY, F, EYE, PITCH = 605.0, 452.0, 621.0, Vector((0, 0, 40)), math.radians(11)


def ray(px, py):
    x, y = (px - CX) / F, (CY - py) / F
    return Vector((x, math.cos(PITCH) + y * math.sin(PITCH), -math.sin(PITCH) + y * math.cos(PITCH)))


def P(px, py, Y):
    """画素(px,py)に見える、奥行きYの点"""
    d = ray(px, py)
    return EYE + d * (Y / d.y)


def G(px, py, z):
    """画素(px,py)に見える、高さzの点(地平線より下だけ)"""
    d = ray(px, py)
    assert d.z < 0, (px, py)
    return EYE + d * ((z - EYE.z) / d.z)


# 逆算が正しいかの自己検査: 3D点を画素に戻して一致するか
def to_px(p):
    r = p - EYE
    f = r.y * math.cos(PITCH) - r.z * math.sin(PITCH)
    u = r.y * math.sin(PITCH) + r.z * math.cos(PITCH)
    return CX + F * r.x / f, CY - F * u / f


for _q in ((410, 248, 230), (890, 700, 30)):
    _r = to_px(P(*_q))
    assert abs(_r[0] - _q[0]) < .01 and abs(_r[1] - _q[1]) < .01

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
    pts = [Vector(p) for p in pts]; out = [pts[0]]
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
def window(u, z, w, h, R, lit=.3, arch=False, lod=0):
    g = "lit" if R.random() < (lit if lit > .5 else lit * .5) else R.choice(("glass", "glass", "glass_t"))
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


def facade(W, H, R, lod=0, lit=.22, fh=3.3, skip_top=0.0):
    nf = max(1, int((H - skip_top) / fh)); fh = (H - skip_top) / nf
    nb = max(1, int(W / (2.7 if lod < 2 else 3.6))); bw = W / nb
    for f in range(nf):
        z = f * fh
        d = R.choice((.18, .25, .5))
        box("trim" if R.random() < .6 else "wall_c", -.1, W + .1, -d, 0, z - .14, z + .1)
        arch = R.random() < .22; bal = lod < 2 and R.random() < .2
        if bal:
            box("wall_c", 0, W, -1.3, 0, z - .12, z + .06)
            rail((0, -1.25, z + .06), (W, -1.25, z + .06), 1.0, gap=.8 if lod == 0 else 1.4)
            for i in range(nb + 1):
                add("iron", [(i * bw - .06, 0, z - 1.0), (i * bw + .06, 0, z - 1.0), (i * bw - .06, -1.1, z - .1), (i * bw + .06, -1.1, z - .1), (i * bw - .06, 0, z - .1), (i * bw + .06, 0, z - .1)],
                    [(0, 1, 3, 2), (0, 2, 4), (1, 5, 3), (2, 3, 5, 4)])
        for b in range(nb):
            u, k = (b + .5) * bw, R.random()
            if lod == 2:
                if k < .75:
                    window(u, z + fh * .3, bw * R.uniform(.35, .65), fh * .42, R, lit, False, 2)
                continue
            if k < .56:
                window(u, z + fh * .26, bw * R.choice((.42, .55, .7)), fh * R.choice((.45, .55)), R, lit, arch, lod)
            elif k < .68:   # 張り出し
                w, h, o = bw * .8, fh * .8, R.uniform(.5, 1.3)
                box(R.choice(("wall_a", "wall_b", "wall_c")), u - w / 2, u + w / 2, -o, 0, z + .2, z + .2 + h)
                with at(Matrix.Translation((u - w / 2, -o, z + .2))):
                    window(w / 2, h * .28, w * .6, h * .5, R, .5, False, lod)
                    s = [(-.2, -.3, h), (w + .2, -.3, h), (w + .2, o, h + .6), (-.2, o, h + .6)]
                    add("copper", s + [(x, y, q + .1) for x, y, q in s], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7)])
            elif k < .78:   # 機械の箱と管
                a = R.uniform(.7, 1.2)
                box("iron", u - a / 2, u + a / 2, -.6, 0, z + .8, z + .8 + a * .8)
                for i in range(4):
                    box("trim", u - a * .4, u + a * .4, -.64, -.6, z + .9 + i * a * .17, z + .95 + i * a * .17)
                pipe("copper", [(u + a * .3, -.3, z + .8 + a * .8), (u + a * .3, -.3, z + fh * .85), (u + bw * .45, -.3, z + fh * .85), (u + bw * .45, 0, z + fh * .85)], .08, 6)
            elif k < .9:    # 羽目板
                w, h = bw * .7, fh * .6
                box("wall_c", u - w / 2, u + w / 2, -.12, 0, z + .6, z + .6 + h)
                for i in range(5):
                    box("trim", u - w / 2 + w * i / 4 - .03, u - w / 2 + w * i / 4 + .03, -.17, 0, z + .6, z + .6 + h)
        if lod == 0 and R.random() < .5:   # ひさし
            z1 = z + fh * .86; s = [(0, -1.2, z1 - .5), (W, -1.2, z1 - .5), (W, 0, z1), (0, 0, z1)]
            add("cloth_r" if R.random() < .5 else "tin", s + [(x, y, q + .07) for x, y, q in s], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7)])
    for b in range(nb + 1):
        if R.random() < .45:
            box("wall_c", b * bw - .18, b * bw + .18, -.28, 0, 0, H - skip_top)
    if lod < 2:
        for _ in range(max(1, int(W / 5))):   # 縦の管
            u, r = R.uniform(.3, W - .3), R.uniform(.09, .24); z0, z1 = R.uniform(0, H * .3), R.uniform(H * .5, H)
            u2 = min(W - .2, u + R.uniform(1, 3)); zm = (z0 + z1) / 2
            pipe(R.choice(("pipe", "copper", "iron")), [(u, 0, z0), (u, -.45, z0), (u, -.45, zm), (u2, -.45, zm), (u2, -.45, z1), (u2, 0, z1)], r, 8, "brass", 4)


def frame(A, B, z):
    """見る側から左端A→右端B の壁の座標系(u=右, v=奥, z=上)"""
    u = Vector((B[0] - A[0], B[1] - A[1], 0)); L = u.length; u /= L
    return Matrix(((u.x, -u.y, 0, A[0]), (u.y, u.x, 0, A[1]), (0, 0, 1, z), (0, 0, 0, 1))), L


def block(A, B, D, z0, z1, R, wall="wall_a", lod=0, roof="flat", lit=.22, front=True, skip_top=0.0, roof_m="copper", rh=None):
    X, W = frame(A, B, z0); H = z1 - z0
    with at(X):
        box(wall, 0, W, 0, D, 0, H)
        if front:
            facade(W, H, R, lod, lit, skip_top=skip_top)
        for a in (Matrix(((0, 1, 0, 0), (-1, 0, 0, D), (0, 0, 1, 0), (0, 0, 0, 1))), Matrix(((0, -1, 0, W), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))):
            with at(a):
                facade(D, H, R, max(lod, 1), lit)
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


def pxblock(x0, x1, top, Y, D, R, z0=0.0, **kw):
    """画素の左右と上端から建物を置く(正面は画面と平行)"""
    a, b = P(x0, top, Y), P(x1, top, Y)
    block((a.x, Y), (b.x, Y), D, z0, a.z, R, **kw)
    return a, b


def stack(x0, x1, top, Y, D, R, z0=0.0, lod=1, roof="flat", seg=11, rh=None):
    """段ごとに張り出し・引っ込みのある塔"""
    a, b = P(x0, top, Y), P(x1, top, Y); z = z0; W = b.x - a.x
    while z < a.z - .5:
        h = min(seg * R.uniform(.7, 1.3), a.z - z)
        if a.z - z - h < 4:
            h = a.z - z
        j, k, o = R.uniform(-.09, .05) * W, R.uniform(-.09, .05) * W, R.uniform(-1.6, 1.2)
        last = z + h >= a.z - .5
        block((a.x - j, Y + o), (b.x + k, Y + o), D, z, z + h, R, wall=R.choice(("wall_a", "wall_b", "wall_c")), lod=lod, roof=roof if last else "flat", rh=rh)
        z += h


def rings(u, z, r, cols, v=-.1):
    """同心円の壁画"""
    for i, m in enumerate(cols):
        q = r * (1 - i / len(cols)); n = 28
        add(m, [(u + q * math.cos(2 * math.pi * j / n), v - .02 * i, z + q * math.sin(2 * math.pi * j / n)) for j in range(n)], [tuple(range(n))])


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


# ============================================================ 街
def canal_tile(x0, x1, y0, y1, R):
    """床板1枚。すき間から暗い下地が見えて継ぎ目の線になる"""
    g = .09; x0 += g; x1 -= g; y0 += g; y1 -= g; w, d = x1 - x0, y1 - y0; h = R.choice((.2, .2, .3, .45, .8)); k = R.random()
    m = R.choice(("canal_t1", "canal_t1", "canal_t2", "canal_t3"))
    box(m, x0, x1, y0, y1, 0, h)
    if k < .22:                                                  # 細かい格子ぶた
        n = max(3, int(d / .38))
        box("canal", x0 + .25, x1 - .25, y0 + .25, y1 - .25, h, h + .02)
        for i in range(n):
            y = y0 + .3 + (d - .6) * i / (n - 1); box("canal_f", x0 + .25, x1 - .25, y - .07, y + .07, h, h + .1)
    elif k < .40:                                                # 一段高い板
        box(R.choice(("canal_t2", "canal_t3", "canal_f")), x0 + w * .18, x1 - w * .2, y0 + d * .15, y1 - d * .25, h, h + .35)
        box("canal_f", x0 + w * .3, x0 + w * .5, y0 + d * .3, y0 + d * .55, h + .35, h + .6)
    elif k < .54:                                                # 丸ぶた
        q = min(w, d) * .3; lathe("canal_f", ((x0 + x1) / 2, (y0 + y1) / 2, h), [(q, 0), (q, .2), (q * .8, .2), (q * .8, .12), (q * .3, .12), (q * .3, .3)], 18)
    elif k < .74:                                                # 細い管の束
        n = R.randint(2, 4); t = .13
        for i in range(n):
            u = x0 + w * .25 + i * .42
            if u < x1 - .3:
                pipe("canal_p", [(u, y0 + .3, h), (u, y0 + .3, h + .35), (u, y1 - .3 - i * .3, h + .35), (x1 - .2, y1 - .3 - i * .3, h + .35)], t, 7, "canal_f", 2.2)
    elif k < .84:
        lathe("canal_p", (x0 + w * .4, y0 + d * .5, h), [(.42, 0), (.42, .7), (.6, .7), (.6, .9), (.3, 1.15), (.05, 1.2)], 14)


def canal_split(x0, x1, y0, y1, R):
    w, d = x1 - x0, y1 - y0
    if max(w, d) > 4.6 or (max(w, d) > 2.6 and R.random() < .6):
        t = R.uniform(.35, .65)
        if w > d:
            canal_split(x0, x0 + w * t, y0, y1, R); canal_split(x0 + w * t, x1, y0, y1, R)
        else:
            canal_split(x0, x1, y0, y0 + d * t, R); canal_split(x0, x1, y0 + d * t, y1, R)
    else:
        canal_tile(x0, x1, y0, y1, R)


def duct(px, py, z, w, d, h, mouth=True, m="canal_o"):
    """画素(px,py)を手前下の中央に置くダクトの箱。手前の面にアーチの口"""
    c = G(px, py, z)
    with at(Matrix.Translation(c) @ Matrix.Rotation(AXIS, 4, "Z")):
        box(m, -w / 2, w / 2, 0, d, -z, h)
        box("canal_f", -w / 2 - .12, w / 2 + .12, -.12, d + .12, h, h + .22)
        for k in range(1, max(2, int(d / 2))):
            box("canal_f", -w / 2 - .08, w / 2 + .08, k * 2 - .08, k * 2 + .08, -z, h + .34)
        for k in range(int(d / 2)):
            x = -w * .3 if k % 2 else w * .02
            box("canal_p", x, x + w * .28, k * 2 + .45, k * 2 + 1.5, h + .2, h + .42 + .25 * (k % 3 == 0))
            box("canal", x + w * .06, x + w * .22, k * 2 + .7, k * 2 + 1.25, h + .4, h + .44 + .25 * (k % 3 == 0))
        if mouth:
            q = min(w * .34, h * .42); n = 14; a = [(q * math.cos(math.pi * i / n), h * .42 + q * math.sin(math.pi * i / n)) for i in range(n + 1)]
            o = [(-q, .15), (q, .15)] + a
            add("canal", [(x, -.04, y) for x, y in o], [tuple(range(len(o)))])
            for e, t in ((1.0, .13), (.7, .07)):
                tube("canal_p", [(x * e, -.12, y * e + .1) for x, y in [(q, .15)] + a + [(-q, .15)]], t, 7)


AXIS = math.radians(13)                                         # 谷底の板と管の向き(元絵の主管の向きに合わせた)


def canal():
    R = random.Random(5)
    box("canal", -260, 260, 20, 700, -1, 0)
    with at(Matrix.Translation((-12, 60, 0)) @ Matrix.Rotation(AXIS, 4, "Z")):
        canal_split(-34, 34, -34, 66, R)
        for _ in range(17):                                      # 中くらいの管: 2〜3本の平行な束で、板の向きに沿う
            x, y = R.uniform(-24, 20), R.uniform(-28, 44); a, b = R.uniform(6, 14), R.uniform(4, 9) * R.choice((-1, 1)); q = R.choice((.24, .32, .42)); n = R.randint(1, 3)
            for i in range(n):
                o = i * q * 2.7; o2 = o if b < 0 else -o
                pipe("canal_p", [(x + o, y, 0), (x + o, y, 1 + q), (x + o, y + a + o2, 1 + q), (x + b, y + a + o2, 1 + q), (x + b, y + a + o2, 0)], q, 12, "canal_f", 3)
    g = lambda *q: [G(*k) for k in q]
    dn = lambda v: Vector((v.x, v.y, 0))
    # ---- 元絵で見える位置に置く管 ----
    a, b, c = g((540, 611, 3.6), (497, 616, 3.6), (524, 716, 3.6))
    pipe("canal_p", [a, b, c, dn(c)], 1.05, 20, "canal_f", 3.4)                                            # 太い主管
    a, b, c, d, e = g((486, 646, 2.2), (453, 650, 2.2), (461, 703, 2.2), (433, 713, 2.2), (434, 750, 2.2))
    pipe("canal_p", [a, b, c, d, e, dn(e)], .55, 16, "canal_f", 2.4)                                       # クランク状の管
    a, b, c = g((434, 654, 1.5), (452, 652, 1.5), (500, 645, 1.5)); pipe("canal_p", [dn(a), a, c, dn(c)], .42, 14, "canal_f", 2)
    a, b, c = g((458, 700, 1.4), (464, 677, 1.6), (506, 667, 1.6)); pipe("canal_p", [dn(a), a + Vector((0, 0, .2)), b, c, dn(c)], .8, 16, "canal_f", 2.6)
    for k in (0, 1, 2):                                                                                       # 重なる弧
        a, b, c = g((462 + k * 5, 640, 1.2), (482 + k * 3, 638 - k * 2, 1.2), (484 + k * 4, 618, 1.2)); tube("canal_p", [(a * (1 - t) ** 2 + b * 2 * t * (1 - t) + c * t * t) for t in [i / 14 for i in range(15)]], .34, 10)
    a, b, c = g((398, 794, 2), (425, 792, 2), (428, 838, 2)); pipe("canal_p", [dn(a), a, b, c, dn(c)], .72, 18, "canal_f", 2)   # 手前の太い肘管
    a, b = g((445, 802, 1.4), (447, 842, 1.4)); pipe("canal_p", [dn(a), a, b, dn(b)], .3, 12, "canal_f", 1.5)
    a, b = g((408, 852, 3), (452, 842, 3))                                                                  # じゃばらの管
    tube("canal_o", [a, b], .8, 18)
    for k in range(9):
        q = a.lerp(b, k / 8); f = (b - a).normalized() * .13; tube("canal_f", [q - f, q + f], .95, 18)
    for y0, x1 in ((880, 470), (893, 478)):
        a, b, c = g((420, y0, 1.6), (x1, y0 - 4, 1.6), (x1 + 6, y0 + 45, 1.6)); pipe("canal_p", [dn(a), a, b, c], .4, 14, "canal_f", 1.6)
    a, b, c = g((604, 738, 2), (621, 741, 2), (632, 800, 2)); pipe("canal_p", [dn(a), a, b, c, dn(c)], .75, 18, "canal_f", 2.2)  # 右岸側
    a, b = g((606, 829, 2.2), (646, 822, 2.2)); pipe("canal_p", [dn(a), a, b, dn(b)], .6, 16, "canal_f", 1.6)
    for x0, x1, y in ((556, 588, 719), (566, 600, 735), (580, 610, 754)):                                # 橙屋根の家の裏の3本
        a, b = g((x0, y, 5), (x1, y - 3, 5)); pipe("canal_o", [a, b, dn(b)], .85, 18, "brass_d", 1.6)
    for px, py, q in ((420, 588, 1.0), (428, 612, .8)):                                                    # 床から立つ丸い頭の管
        c = G(px, py, 0); lathe("canal_p", c, [(q * 1.25, 0), (q * 1.25, .3), (q, .3), (q, 2.6), (q * .86, 3.1), (q * .5, 3.5), (.05, 3.65)], 18)
    # ---- ダクトの箱 ----
    duct(480, 640, 0, 4.6, 26, 4.2, False)
    duct(497, 612, 2.0, 4.0, 6.5, 3.6); duct(524, 605, 2.0, 3.8, 6.5, 3.6)
    duct(520, 572, 0, 4.4, 12, 5.0); duct(452, 676, 0, 2.6, 3.4, 1.8, False)
    # ---- 渡り橋: 手すりと人 ----
    for p0, p1, z in (((402, 600), (468, 588), 3.2), ((408, 768), (470, 757), 4.0), ((450, 851), (506, 842), 3.4)):
        u, v = G(*p0, z), G(*p1, z); X, W = frame(u, v, z)
        with at(X):
            box("canal_o", 0, W, 0, 1.5, -.35, 0); rail((0, 0, 0), (W, 0, 0), gap=.5); rail((0, 1.5, 0), (W, 1.5, 0), gap=.5)
            n = int(W / .45)
            for k in range(n):
                box("iron", k * .45, k * .45 + .14, -.06, 0, -.34, -.04)
            for k in (.12, .88):
                tube("iron", [(W * k, .75, 0), (W * k, .75, -z)], .2, 8)
            person((W * .4, .7, 0), R)


def clock_tower():
    Y = 230; R = random.Random(2); c = P(408, 248, Y); s = Y / 621 * 1.02      # s=1画素の実寸(m)
    X = lambda px: P(px, 300, Y).x
    Z = lambda py: P(408, py, Y).z
    block((X(382), Y), (X(436), Y), 20, 0, Z(338), R, lod=1, roof="flat")
    box("wall_c", X(376), X(442), Y - 3, Y + 22, Z(346), Z(336))
    for px in (386, 430):                                                    # 腰の柱と、間に見える振り子
        lathe("wall_a", (X(px), Y + 6, Z(336)), [(3.4, 0), (2.4, 3), (2.4, 10), (3.6, 13), (3.6, Z(290) - Z(336))], 14)
        ball("copper", (X(px), Y + 2, Z(300)), 2.8)
    tube("brass", [(c.x, Y + 2, Z(286)), (c.x, Y + 2, Z(322))], .5, 6); ball("brass", (c.x, Y + 2, Z(324)), 2.6, (1, .4, 1))
    for sx in (-1, 1):                                                       # 腰のアーチ
        tube("trim", [(c.x + sx * 15 * s * math.cos(t), Y + 1, Z(318) + 26 * s * math.sin(t)) for t in [i * math.pi / 16 for i in range(9)]], 1.0, 7)
    # 頭: 赤い円盤と大きな輪
    r = 34 * s
    with at(Matrix.Translation((c.x, Y + 7, c.z)) @ Matrix.Rotation(math.pi / 2, 4, "X")):
        lathe("copper", (0, 0, -7), [(r * .92, 0), (r, 2), (r, 12), (r * .92, 14)], 40)
    dial((c.x, Y - 1.2, c.z), r * .93, "red_c", R, hands=False)
    for i in range(14):
        a = 2 * math.pi * i / 14
        ball("copper", (c.x + r * .64 * math.cos(a), Y - 1.5, c.z + r * .64 * math.sin(a)), r * .1, (1, .3, 1), 10)
    dial((c.x, Y - 2.2, c.z - r * .08), r * .46, "cream_c", R)
    # 屋根と2本の角
    lathe("copper_d", (c.x, Y + 7, Z(222)), [(41 * s, 0), (42 * s, 1), (30 * s, 6 * s), (20 * s, 14 * s), (15 * s, 26 * s), (9 * s, 32 * s)], 28)
    for dx, tip in ((-13, 160), (6, 132)):
        spire((c.x + dx * s, Y + 7, Z(196)), 7 * s, Z(tip) - Z(196), "copper_d", 12, 0, 1.0)
    # 左右に広がる腕と指
    for sx in (-1, 1):
        q = lambda a, b: Vector((c.x + sx * a * s, Y + 3, c.z - b * s))
        tube("copper", [q(30, 12), q(42, 20), q(54, 18), q(60, 8)], 4 * s, 9, 2.6 * s)
        for e in ((74, 24), (70, 10), (63, -10), (54, -24), (46, -14)):
            m = q(56, 12); e = q(*e); tube("copper", [m, m.lerp(e, .5) + Vector((sx * 1.4, 0, -1.2)), e], 2.3 * s, 7, .5 * s)


def far_city():
    R = random.Random(11)
    for _ in range(150):
        Y = R.uniform(165, 430); px = R.uniform(255, 640)
        lo = 372 if 340 < px < 480 else 325
        top = R.uniform(lo, 420) + (Y - 165) * -.12
        w = R.uniform(16, 40)
        a = P(px, top, Y); W = w * Y / 621
        if abs(px - 408) < 45 and Y < 245:
            top = max(top, 400); a = P(px, top, Y)
        block((a.x - W / 2, Y), (a.x + W / 2, Y), W * .8, 0, max(4, a.z), R, wall=R.choice(("wall_a", "wall_b")), lod=2, roof=R.choice(("flat", "flat", "gable", "barrel", "spire")), lit=.12)
    for x0, x1, top, Y in ((272, 330, 262, 200), (318, 356, 306, 215), (250, 285, 236, 170), (590, 640, 210, 210), (522, 556, 188, 215), (556, 600, 175, 180)):
        stack(x0, x1, top, Y, 18, R, lod=2, roof="spire" if x0 == 522 else "barrel" if x0 == 272 else "flat", rh=20 if x0 == 522 else None)


def low_roofs():
    """谷の奥に詰まった低い家並み"""
    R = random.Random(21)
    for row in range(5):
        Y = 100 + row * 13
        x = -50 + R.uniform(0, 4)
        while x < 14:
            w = R.uniform(5, 10); z = R.uniform(6, 13) + row * 1.8
            if not (-26 < x + w / 2 < -12 and row < 2):          # 橋の向こうの谷を少し空ける
                block((x, Y + R.uniform(-2, 2)), (x + w, Y + R.uniform(-2, 2)), 8, 0, z, R, wall=R.choice(("wall_a", "wall_b", "wall_c")), lod=1, roof=R.choice(("gable", "flat", "barrel", "gable")), roof_m=R.choice(("copper", "tin", "copper_d")), lit=.3, rh=2.4)
            x += w + R.uniform(.3, 1.5)


def second_tower():
    R = random.Random(31); Y = 128
    stack(458, 562, 345, Y, 20, R, lod=1, seg=9)
    a, b = P(470, 345, Y + 2), P(545, 345, Y + 2)
    block((a.x, Y + 2), (b.x, Y + 2), 13, a.z, P(500, 292, Y).z, R, lod=1, roof="flat")
    c = P(497, 296, Y + 8); spire((c.x, Y + 8, c.z), 8.2, P(497, 198, Y + 8).z - c.z, "copper_d", 18, 10)
    c2 = P(488, 285, Y + 5); spire((c2.x, Y + 5, c2.z), 3, 15, "copper_d", 12, 6)
    for px, r in ((462, 3.4), (556, 2.8)):                      # 張り出した丸い部屋
        q = P(px, 372, Y - 1)
        lathe("wall_b", (q.x, Y - 1, q.z), [(.4, -4), (r, -1), (r, 4.6), (r * 1.2, 4.8)], 14); spire((q.x, Y - 1, q.z + 4.8), r * 1.1, 6, "copper", 14, 8)


def right_cluster():
    R = random.Random(41)
    stack(612, 700, 72, 112, 20, R, lod=1, seg=12)
    stack(690, 765, 92, 104, 18, R, lod=0, seg=11)
    stack(566, 618, 118, 145, 18, R, lod=1, seg=13)
    stack(768, 850, 262, 92, 14, R, lod=0, seg=9)
    a, b = P(752, 160, 110), P(850, 160, 110)                    # 高い所の渡り廊下とアーチ
    box("wall_c", a.x, b.x, 108, 116, a.z - 3.5, a.z); rail((a.x, 108, a.z), (b.x, 108, a.z))
    m = (a.x + b.x) / 2; w = (b.x - a.x) / 2
    tube("trim", [(m + w * math.cos(t), 108, a.z - 14 + 11 * math.sin(t)) for t in [i * math.pi / 14 for i in range(15)]], .8, 8)
    # 橙の時計のある塔
    Y = 80; c = P(832, 193, Y)
    lathe("wall_b", (c.x, Y + 4, 30), [(3.6, 0), (3.6, c.z - 34), (5.2, c.z - 33), (5.2, c.z - 26)], 16)
    with at(Matrix.Translation((c.x, Y + 4, c.z)) @ Matrix.Rotation(math.pi / 2, 4, "X")):
        lathe("copper", (0, 0, 0), [(3.2, 0), (3.4, 4.6)], 28)
    dial((c.x, Y - .9, c.z), 2.6, "amber", R, hands=False); spire((c.x, Y + 4, c.z + 2.2), 5.6, 13, "copper", 18, 10)
    # 赤い瓦の家(段々)
    for x0, x1, top, Y in ((850, 950, 205, 70), (868, 960, 168, 78), (842, 900, 238, 66)):
        pxblock(x0, x1, top, Y, 8, R, 29.6, lod=0, roof="gable", roof_m="red_tile", rh=4, lit=.35)
    c = P(880, 150, 80); spire((c.x, 82, c.z - 2), 3.4, 9, "red_tile", 14, 8)


def pavilion():
    R = random.Random(43); Y = 53; c = P(889, 360, Y); r = 4.1; h = P(889, 300, Y).z - c.z
    lathe("trim", (c.x, Y, c.z - 1.2), [(r * .6, 0), (r * 1.12, .9), (r * 1.12, 1.2)], 8, math.pi / 8)
    lathe("teal", (c.x, Y, c.z), [(r, 0), (r, h)], 8, math.pi / 8)
    for i in range(8):
        a = math.pi / 8 + i * math.pi / 4; b = a + math.pi / 4
        A, B = (c.x + r * math.cos(a), Y + r * math.sin(a)), (c.x + r * math.cos(b), Y + r * math.sin(b))
        X, W = frame(A, B, c.z)
        # 外を向くように u を A→B、奥が中心側
        with at(X):
            for u in (W * .3, W * .7):
                window(u, .5, W * .24, h * .5, R, .15, True)
            box("brass", 0, W, -.12, 0, h * .66, h * .7)
            with at(Matrix.Translation((W / 2, -.1, h * .84))):
                rings(0, 0, h * .13, ("brass", "glass_t", "brass", "teal"))
        tube("brass", [(*A, c.z), (*A, c.z + h)], .16, 7)
    spire((c.x, Y, c.z + h), r * 1.05, P(889, 205, Y).z - c.z - h, "copper", 24, 12)
    box("wall_b", c.x - 2.4, c.x + 2.4, Y - 1.5, Y + 3, 29.6, c.z - 1)


def right_terrace():
    R = random.Random(47); A, B, z = P(725, 425, 70), P(948, 490, 40), 29.6
    X, W = frame(A, B, 0)
    with layer("near"):
        with at(X):
            box("cream_w", 0, W + 14, 0, 40, 0, z)                 # 壁画の建物
            for q, d in ((z - .7, .5), (z - 8.6, .35), (19, .3)):
                box("trim", -.2, W + 14, -d, 0, q, q + .55)
            n = int((W + 14) / .8)
            for i in range(n):                                       # 軒の歯形
                box("cream_w", i * .8, i * .8 + .4, -.4, 0, z - 1.3, z - .7)
            for u in (.4, 10.6, 21.6, 30.6):
                box("trim", u - .35, u + .35, -.35, 0, 0, z - .7)
            with at(Matrix.Translation((0, 0, z - 4.9))):
                for u, w in ((5.5, 4.4), (16, 5)):
                    box("mural_bg", u - w, u + w, -.08, 0, -3.1, 3.1)
                    for p, q in (((-w, -3.1), (w, -3.1)), ((w, -3.1), (w, 3.1)), ((w, 3.1), (-w, 3.1)), ((-w, 3.1), (-w, -3.1))):
                        tube("trim", [(u + p[0], -.12, p[1]), (u + q[0], -.12, q[1])], .1, 5)
                C = ("mural_o", "mural_c", "mural_t", "mural_c", "mural_o")
                rings(5.5, -1.0, 2.0, C); rings(5.5, 1.7, 1.1, C[1:])
                for u, q, r in ((13.3, 1, 1.9), (17.4, 1.4, 1.5), (15.2, -1.5, 1.45), (19, -1.2, 1.7)):
                    rings(u, q, r, C, -.1 - .03 * u / 10)
                for u in (24, 26.4, 28.8):
                    rings(u, .6, 1.0, ("trim", "cream", "mural_o", "cream"))
            for u in (3.5, 7.5, 13, 18.5, 24.5, 28.5):               # 壁画の下の窓
                window(u, 20.3 - 8.6 + 7.4, 2.6, 2.2, R, .15)
            with at(Matrix.Translation((0, 0, 0))):
                facade(W, 18.6, R, 0, .3)
            box("wall_c", -2, W + 14, -3.8, 0, 14.2, 14.7); rail((-2, -3.7, 14.7), (W + 10, -3.7, 14.7))
            rail((0, .2, z), (W + 10, .2, z), 1.1, "brass_d", .5)
            for _ in range(15):
                person((R.uniform(1, W), R.uniform(1, 7), z), R)
            for _ in range(8):
                person((R.uniform(0, W), R.uniform(-3.3, -1), 14.7), R)
            with at(Matrix.Translation((2, 4, z))):
                clutter(14, 5, R, 7)
        # 屋上の小屋(緑の庇、丸い看板)
        a, b = P(842, 400, 53), P(945, 400, 53)
        block((a.x, 53), (b.x, 50), 7, z, z + 4.4, R, wall="wall_b", lod=0, roof="gable", roof_m="tin", rh=1.6, lit=.4)
        for i in range(3):
            q = P(918 + i * 13, 393, 48.8); ball("red" if i % 2 else "amber", q, .5, (1, .3, 1))
        # 階段
        for i in range(11):
            q = P(800, 425, 60); box("trim", q.x + i * .45, q.x + i * .45 + .5, 60, 62, z + i * .35, z + i * .35 + .12)
        tube("iron", [(q.x, 60, z + 1), (q.x + 5, 60, z + 4.9)], .06, 5)
    # 奥の列: かまぼこ屋根の長屋と売店
    for x0, x1, top, Y, rf, rm in ((652, 760, 372, 90, "barrel", "copper"), (752, 838, 352, 84, "gable", "copper"), (594, 652, 378, 88, "gable", "tin"), (720, 800, 308, 98, "gable", "copper_d")):
        pxblock(x0, x1, top, Y, 9, R, 0, lod=0, roof=rf, roof_m=rm, rh=3, lit=.35)
    # 橋の右から壁画の建物へ下りる段々の岸
    for x0, x1, top, Y in ((598, 660, 425, 82), (640, 705, 452, 76), (680, 735, 486, 70)):
        a, b = pxblock(x0, x1, top, Y, 14, R, 0, lod=0, wall="wall_b", lit=.3)
        for _ in range(5):
            person((R.uniform(a.x + .5, b.x - .5), Y + R.uniform(.6, 2), a.z + .3), R)
    for i in range(4):
        q = P(655 + i * 14, 505, 73); lathe("iron", (q.x, 68, q.z - 4), [(.9, 0), (.9, 4), (.6, 4.6), (.05, 4.8)], 12)


def bridge():
    R = random.Random(51); Y, z = 80, 13.2; a, b = P(286, 535, Y), P(640, 535, Y)
    box("wall_c", a.x - 6, b.x + 6, Y, Y + 6, z - 1.2, z)
    for q in (z - 1.5, z - .2):
        box("trim", a.x - 6, b.x + 6, Y - .3, Y + 6.3, q, q + .3)
    n = 26; L = b.x - a.x
    for i in range(n):                                             # 桁の筋交い
        x = a.x + L * i / n
        tube("iron", [(x, Y - .1, z - 1.4), (x + L / n, Y - .1, z - .1)], .08, 5); tube("iron", [(x, Y - .1, z - .1), (x + L / n, Y - .1, z - 1.4)], .08, 5)
    p, q = P(392, 535, Y).x, P(536, 535, Y).x
    for y in (Y, Y + 6):
        rail((p, y, z), (q, y, z), 1.5, "brass_d", .6, .06)
    for _ in range(26):
        person((R.uniform(p + .3, q - .3), Y + R.uniform(.5, 5), z), R)
    for x0, x1 in ((288, 392), (536, 636)):
        A, B = P(x0, 500, Y - 1), P(x1, 500, Y - 1)
        block((A.x, Y - 1), (B.x, Y - 1), 8, z, z + 5, R, wall="wall_b", lod=0, roof="barrel", roof_m="tin", rh=3, lit=.75)
        for k in (.18, .34, .5):
            with at(Matrix.Translation((0, Y - 1.35, 0))):
                window(A.x + (B.x - A.x) * k, z + 1, 1.3, 3.1, R, 1, True)
    for px in (300, 372, 548, 625):                                 # 橋脚とアーチ
        x = P(px, 560, Y).x; box("wall_b", x - 1.3, x + 1.3, Y + .6, Y + 5.4, 0, z - 1.4)
        for k in (3, 7, 10.6):
            box("trim", x - 1.6, x + 1.6, Y + .3, Y + 5.7, k, k + .4)
    for x0, x1 in ((300, 372), (548, 625)):
        u, v = P(x0, 560, Y).x + 1.3, P(x1, 560, Y).x - 1.3
        tube("trim", [((u + v) / 2 + (v - u) / 2 * math.cos(t), Y + .5, 6 + 5 * math.sin(t)) for t in [i * math.pi / 14 for i in range(15)]], .4, 7)
    pipe("copper", [(a.x - 4, Y - .8, z - 2.6), (b.x + 4, Y - .8, z - 2.6)], .45, 10, "brass", 5)


def left_side():
    R = random.Random(61); A, B, z = P(150, 392, 29), P(302, 345, 76), 37.6
    X, W = frame(A, B, 0)
    with layer("near"):
        with at(X):
            box("cream_w", -6, W, 0, 30, 0, z)
            for q in (z - .6, z - 9.2, 19.6):
                box("trim", -6, W + .3, -.5, 0, q, q + .6)
            for u in range(-4, int(W), 6):
                box("trim", u - .3, u + .3, -.35, 0, 0, z)
            with at(Matrix.Translation((0, 0, z - 5))):
                C = ("mural_o", "mural_c", "red", "mural_c", "mural_t")
                box("mural_bg", W - 23, W - 3, -.08, 0, -3.6, 3.6)
                for u, q, r in ((W - 19, -1, 2.3), (W - 14.4, 1.2, 2.2), (W - 10, -.6, 2.4), (W - 5.8, 1, 1.9)):
                    rings(u, q, r, C)
                box("cloth_a", 2, 15, -.08, 0, -3.6, 3.6)
                for u in (5, 8.6, 12.2):
                    rings(u, 0, 1.6, ("red_d", "cloth_a", "red_d", "cloth_a"))
            facade(W, z - 10, R, 0, .3)
            box("teal", W - 22, W - 20.6, -2.4, -.3, 19, 27.6)      # 緑の縦看板
            for k in (21, 23.4, 25.8):
                with at(Matrix.Translation((W - 21.3, -2.4, k))):
                    rings(0, 0, .55, ("cream", "teal"))
            rail((-6, -.2, z), (W, -.2, z), 1.1, "brass_d", .55)
            for _ in range(13):
                person((R.uniform(4, W - 1), R.uniform(.6, 4), z), R)
            box("wall_c", -4, W, -3.2, 0, 20, 20.5); rail((-4, -3.1, 20.5), (W, -3.1, 20.5))
            for _ in range(8):
                person((R.uniform(4, W), R.uniform(-2.8, -1), 20.5), R)
            # 下の通り
            box("cream_w", 0, W, -9, 0, 0, 8); rail((0, -8.8, 8), (W, -8.8, 8))
            for _ in range(38):
                person((R.uniform(6, 32), R.uniform(-8, -1.6), 8), R)
        # 屋上の奥の家と太い管
        U = X.to_3x3() @ Vector((0, 1, 0)); D = X.to_3x3() @ Vector((1, 0, 0)); O = Vector((A.x, A.y, 0))
        for s0, s1, h, rf, rm in ((6, 20, 9, "gable", "tin"), (20.5, 33, 15, "flat", "copper"), (33.5, 45, 8, "gable", "copper")):
            p, q = O + D * s0 + U * 5, O + D * s1 + U * 5
            block((p.x, p.y), (q.x, q.y), 10, z, z + h, R, wall=R.choice(("wall_a", "cream_w")), lod=0, roof=rf, roof_m=rm, rh=3, lit=.3)
        for k in range(3):
            p = O + D * (21 + k * 4) + U * (4.2 - k * .2)
            pipe("copper" if k else "pipe", [p + Vector((0, 0, z)), p + Vector((0, 0, z + 6 + k)), p + D * 2.4 + Vector((0, 0, z + 6 + k)), p + D * 2.4 + Vector((0, 0, z + 14))], .6 - k * .1, 12, "brass", 3)
    stack(205, 268, 205, 105, 14, R, lod=1, seg=10)
    pxblock(296, 332, 372, 92, 12, R, 0, lod=0, roof="gable", roof_m="tin", rh=3)


def house(px0, px1, eave, Y, D, z0, R, yaw=0.0, wall="wall_b", roof_m="copper", rh=3.0, lit=.55, stilts=True, roof="gable"):
    a, b = P(px0, eave, Y), P(px1, eave, Y); W = b.x - a.x; c = math.cos(yaw); s = math.sin(yaw)
    block((a.x, Y), (a.x + W * c, Y + W * s), D, z0, a.z, R, wall=wall, lod=0, roof=roof, roof_m=roof_m, rh=rh, lit=lit)
    if stilts:
        X, _ = frame((a.x, Y), (a.x + W * c, Y + W * s), 0)
        with at(X):
            box("wall_c", -.8, W + .8, -.9, D + .8, z0 - .4, z0); rail((-.8, -.8, z0), (W + .8, -.8, z0))
            for u in (0, W / 2, W):
                for v in (0, D):
                    tube("iron", [(u, v, 0), (u, v, z0)], .3, 8)
                tube("iron", [(u, 0, .5), (u, D, z0 - .6)], .12, 6)
            for u in (W * .25, W * .75):
                pipe("copper", [(u, -.6, 0), (u, -.6, z0 + 2), (u + .9, -.6, z0 + 2), (u + .9, 0, z0 + 2)], .2, 8, "brass", 3)
    return a, b


def huts():
    R = random.Random(71)
    with layer("near"):
        house(302, 374, 690, 47, 8, 3.0, R, -.12, roof_m="tin", rh=2.4)
        a, b = house(520, 604, 768, 37, 7.5, 3.4, R, .2, roof_m="orange", rh=3.4, lit=.7)
        # 丸い小塔
        q = P(492, 772, 39); lathe("wall_b", (q.x, 39, 2.5), [(.6, -1), (2.0, 0), (2.0, q.z - 2.5), (2.3, q.z - 2.3)], 16)
        for i in range(9):
            t = math.pi * (1 + i / 8); X, W = frame((q.x + 2.02 * math.cos(t - .14), 39 + 2.02 * math.sin(t - .14)), (q.x + 2.02 * math.cos(t + .14), 39 + 2.02 * math.sin(t + .14)), q.z - 3.2)
            with at(X):
                window(W / 2, .3, W * .72, 2.2, R, 1, True, 1)
        spire((q.x, 39, q.z), 2.2, 3.6, "copper", 16, 8); spire((q.x - 1.5, 39.8, q.z), 1.1, 4, "copper", 12, 6)
        house(522, 606, 638, 60, 8, 3.0, R, .1, roof_m="orange", rh=2.6)
        house(560, 640, 566, 74, 9, 0.5, R, 0, wall="teal", roof_m="tin", rh=2, stilts=False, roof="barrel")
        # 丸屋根の家(左)
        c = P(396, 640, 64); lathe("wall_b", (c.x, 64, 0), [(2.2, 0), (2.2, c.z + 2)], 16)
        lathe("copper", (c.x, 64, c.z + 1), [(3.5, 0), (3.6, .4), (2.9, 1.5), (2.5, 2.7), (1.6, 3.8), (1.4, 5), (1.9, 5.3), (1.2, 6.4), (.2, 7.6)], 18)
        for i in range(6):
            t = math.pi * (1 + i / 5); ball("lit", (c.x + 2.3 * math.cos(t), 64 + 2.3 * math.sin(t), c.z - 1), .55, (.8, .8, 1.3), 8)


def spire_house():
    R = random.Random(81); Y, z = 50, 6.0
    with layer("near"):
        c = P(700, 610, Y + 4); a, b = P(655, 610, Y), P(762, 610, Y)
        box("cream_w", P(628, 720, 44).x, 34, 43, 60, 0, z); rail((P(628, 720, 44).x, 43.1, z), (17, 43.1, z))
        block((a.x, Y), (b.x, Y - 1), 8, z, a.z, R, wall="wall_b", lod=0, roof="flat", lit=.45)
        e = a.z + .3
        lathe("copper", (c.x, Y + 4, e), [(5.0, -.3), (5.1, .2), (4.5, 1.1), (4.0, 1.9), (3.2, 2.5), (2.6, 2.8)], 24)
        spire((c.x, Y + 4, e + 2.5), 2.9, P(700, 512, Y + 4).z - e - 2.5, "copper", 20, 10)
        for i in range(12):
            t = 2 * math.pi * i / 12; tube("copper_d", [(c.x + r * math.cos(t), Y + 4 + r * math.sin(t), e + h) for r, h in ((5.1, .2), (4.55, 1.1), (4.05, 1.9), (3.25, 2.5), (2.6, 2.8))], .12, 6)
        # 目のような出窓
        for dx in (-1.6, 1.8):
            with at(Matrix.Translation((c.x + dx, Y - .4, e + .9))):
                rings(0, 0, .8, ("copper_d", "lit", "copper_d", "lit"), -.4); ball("copper", (0, .5, .1), 1.0, (1, 1, .9))
        # 橙の切妻の離れ
        p, q = P(612, 648, 48), P(668, 648, 48)
        block((p.x, 48.5), (q.x, 47), 7, 0, p.z, R, wall="wall_b", lod=0, roof="gable", roof_m="orange", rh=2.8, lit=.4)
        pipe("copper", [(q.x + 1, 46.6, z), (q.x + 1, 46.6, 14), (q.x + 4, 46.6, 14), (q.x + 4, 49, 14)], .45, 12, "brass", 3)
        pipe("pipe", [(q.x + 2.2, 46.2, z), (q.x + 2.2, 46.2, 11.5), (q.x + 6.2, 46.2, 11.5), (q.x + 6.2, 46.2, z)], .32, 12, "brass", 3)
        for i in range(3):
            lathe("iron", (q.x + 6 + i * 1.6, 47.6, z), [(.65, 0), (.65, 3), (.4, 3.5), (.05, 3.7)], 12)
        for _ in range(9):
            person((R.uniform(q.x + 1, 14), R.uniform(43.8, 46), z), R)
        # 岸に沿う太い管
        u, v = G(603, 660, 7), G(712, 822, 7)
        pipe("cream_w", [u + Vector((0, 0, -7)), u, v, v + Vector((0, 0, -7))], .95, 16, "brass_d", 3.2)
        w = Vector((1.9, .4, -.6)); pipe("pipe", [u + w, v + w], .5, 12, "brass", 4)


def corner_building():
    R = random.Random(91)
    with layer("near"):
        A, B, z = P(716, 752, 31), P(985, 868, 21), 17.0; X, W = frame(A, B, 0)
        with at(X):
            box("wall_c", 0, W, 0, 14, 0, z); box("trim", -.5, W, -.5, 14.4, z - .5, z + .06)
            facade(W, z - 4, R, 0, .12)
            for i in range(3):                                       # 角の丸い灯り
                ball("lamp", (-.62, .9 + i * 1.7, z - 1.4), .62, (.35, 1, 1), 16)
                with at(Matrix.Translation((-.5, .9 + i * 1.7, z - 1.4)) @ Matrix.Rotation(math.pi / 2, 4, "Z")):
                    tube("brass", [(.66 * math.cos(t), 0, .66 * math.sin(t)) for t in [k * math.pi / 10 for k in range(22)]], .09, 6)
            # 屋上: 天窓の列、曲がった管、タンク
            with at(Matrix.Translation((3.6, 5.5, z))):
                box("trim", 0, 12, 0, 6, 0, .5)
                with at(Matrix.Translation((.2, .2, .5))):
                    barrel(11.6, 5.6, 1.9, "tin", 7)
            for k in range(3):
                pipe("cream_w", [(1 + k * .9, 1, z), (1 + k * .9, 1, z + .7 + k * .2), (1 + k * .9, 4 + k, z + .7 + k * .2), (3.8, 4 + k, z + .7 + k * .2)], .32, 12, "brass_d", 2)
            for u in (2.2, 3.6):
                lathe("cream_w", (u, 12.4, z), [(.62, 0), (.62, 1.4), (.72, 1.4), (.72, 1.6)], 14)
            box("trim", 0, W, 0, .35, z, z + .5)
        # 下の踊り場・階段・人と小さな動物
        p = G(700, 880, 10); box("cream_w", p.x - 1.5, p.x + 3.5, p.y - 5, p.y + 3, 0, 10)
        for i in range(13):
            box("trim", p.x - 1.5 - (i + 1) * .5, p.x - 1.5 - i * .5, p.y - 4, p.y - .5, 9.6 - i * .4 - .4, 9.7 - i * .4)
        rail((p.x - 1.4, p.y + 2.8, 10), (p.x + 3.4, p.y + 2.8, 10)); rail((p.x - 1.5, p.y - .4, 10), (p.x - 8, p.y - .4, 4.8))
        person((p.x - .9, p.y + 1.3, 10), R, 1.8)
        q = Vector((p.x - .5, p.y + .3, 10.42)); ball("skin", q, .3, (1.6, .8, .85)); ball("skin", q + Vector((-.55, -.05, .12)), .19)
        for dx in (-.3, .3):
            for dy in (-.12, .12):
                tube("skin", [q + Vector((dx, dy, -.1)), q + Vector((dx, dy, -.42))], .06, 5)


# ============================================================ 手前の額縁(暗い影)
def foreground():
    R = random.Random(101)
    with layer("fg"):
        # 右の柱: 画面と平行な板に、縁取りと円・アーチ
        Y = 4.0; s = Y / 621; X = lambda px: P(px, 452, Y).x; Z = lambda py: P(990, py, Y).z
        box("dark", X(958), X(1100), Y, Y + .1, Z(1100), Z(-150)); box("dark", X(944), X(964), Y - .03, Y + .1, Z(1100), Z(-150))
        for y0, y1 in ((-60, 205), (225, 300), (318, 740)):
            for a, b, c, d, e in ((984, 1100, y0, y0 + 7, .035), (984, 1100, y1 - 7, y1, .035), (976, 985, y0 - 1, y1 + 1, .042)):
                box("dark_l", X(a), X(b), Y - e, Y, Z(d), Z(c))
        for y0 in (212, 306, 750):
            box("dark_l", X(960), X(1100), Y - .07, Y, Z(y0 + 9), Z(y0))
        for r in (26, 19):
            tube("dark_l", [(X(1012) + r * s * math.cos(t), Y - .02, Z(262) + r * s * math.sin(t)) for t in [k * math.pi / 16 for k in range(34)]], 2.2 * s, 6)
        for r in (34, 26):
            tube("dark_l", [(X(1030) + r * s * math.cos(t) * 1.1, Y - .02, Z(70) + 1.5 * r * s * math.sin(t)) for t in [k * math.pi / 16 for k in range(17)]] + [(X(1030) - 1.1 * r * s, Y - .02, Z(190))], 2.2 * s, 6)
        # 左上の張り出し
        Y = 9.0; X = lambda px: P(px, 100, Y).x; Z = lambda py: P(280, py, Y).z; s = Y / 621
        box("dark", X(60), X(384), Y, Y + .5, Z(132), Z(96)); box("dark_l", X(60), X(392), Y - .15, Y + .6, Z(104), Z(92))
        box("dark", X(60), X(372), Y + .5, Y + .6, Z(96), Z(-120))
        rail((X(60), Y, Z(92)), (X(384), Y, Z(92)), 44 * s, "dark_l", .13, .012)
        for px in (196, 262, 330, 382):
            box("dark_l", X(px) - .05, X(px) + .05, Y - .02, Y + .1, Z(92), Z(-120))
        box("dark_l", X(60), X(392), Y - .1, Y + .6, Z(8), Z(-6))
        for px in (225, 300, 350):                                  # 奥の人影
            person((X(px), Y + .3, Z(92)), R, 1.05)
        arc = lambda r: [(X(385) - (1 - math.cos(t)) * r[0] * s * 0 - r[0] * s * math.sin(t), Y + .3, Z(132) - r[1] * s * (1 - math.cos(t))) for t in [k * math.pi / 24 for k in range(13)]]
        for d, m, t in ((0, "dark_l", 5), (9, "dark", 7), (18, "dark_l", 3)):
            tube(m, [(x - d * s * .5, y, z + d * s * .6) for x, y, z in arc((225, 185))], t * s, 8)
        # 物干しの綱と布
        Y = 7.0; X = lambda px: P(px, 40, Y).x; Z = lambda py: P(640, py, Y).z; s = Y / 621
        for y0, sag, dy in ((6, 26, 0), (-14, 30, .5), (28, 18, 1.0)):
            tube("dark_l", [(X(380 + 580 * k / 20), Y + dy, Z(y0) - sag * s * math.sin(math.pi * k / 20)) for k in range(21)], 1.3 * s, 6)
        for x0, x1, yb, f, sk in ((452, 528, 122, 1.3, .10), (520, 602, 100, 1.1, -.06), (628, 702, 104, 1.4, .05), (722, 806, 134, 1.5, .10), (796, 884, 130, 1.2, -.05)):
            nu, nv = 40, 16; vs = []
            ph = R.uniform(0, 6)
            for j in range(nv + 1):
                v = j / nv
                for i in range(nu + 1):
                    u = i / nu; w = (1 - .16 * v * (1 - v) * 2)
                    px = (x0 + x1) / 2 + (u - .5) * (x1 - x0) * w + sk * 60 * v
                    py = -30 + (yb + 30) * v + 3 * math.sin(u * math.pi * 2 * f + ph) * v + 14 * abs(u - .5) * v
                    vs.append((X(px), Y + .3 + (.02 + .07 * v) * math.sin(u * math.pi * 2 * f + ph) + .012 * math.sin(u * 17 + v * 3), Z(py)))
            fs = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
            add("sheet", vs, fs)
            tube("dark_l", [vs[nv * (nu + 1) + i] for i in range(nu + 1)], .9 * s, 5)
        # 縦長の幕
        Y = 6.0; X = lambda px: P(px, 140, Y).x; Z = lambda py: P(920, py, Y).z
        box("banner", X(905), X(936), Y, Y + .03, Z(282), Z(-60)); box("dark_l", X(901), X(940), Y - .03, Y + .06, Z(286), Z(279))
        for k in range(7):
            u, q = (X(905) + X(936)) / 2, Z(20 + k * 40); w = .1
            add("banner_l", [(u - w, Y - .01, q), (u, Y - .01, q - .16), (u + w, Y - .01, q), (u, Y - .01, q + .16)], [(0, 1, 2, 3)])
        # 左下の丸屋根・飾り・鳥
        Y = 5.0; s = Y / 621 * 1.2; c = P(232, 985, Y)
        lathe("dark", c, [(200 * s * math.cos(t), 190 * s * math.sin(t)) for t in [k * math.pi / 24 for k in range(13)]], 40)
        for i in range(16):
            a = 2 * math.pi * i / 16
            tube("dark_l", [c + Vector((201 * s * math.cos(t) * math.cos(a), 201 * s * math.cos(t) * math.sin(a), 191 * s * math.sin(t))) for t in [k * math.pi / 24 for k in range(12)]], 1.8 * s, 6)
        o = P(200, 768, Y); up = Vector((0, 0, 1))
        lathe("dark_l", (o.x, o.y, o.z - 112 * s), [(26 * s, 0), (30 * s, 8 * s), (20 * s, 22 * s), (7 * s, 32 * s), (4 * s, 40 * s)], 18)
        tube("dark_l", [o - up * 80 * s, o + up * 46 * s], 2.6 * s, 7)
        for r, a0, a1 in ((38, -.6, 3.6), (25, 2.6, 6.6), (13, -.4, 4.4)):
            pts = [o + Vector((r * s * math.cos(a0 + (a1 - a0) * k / 24), -.01, r * s * math.sin(a0 + (a1 - a0) * k / 24))) for k in range(25)]
            tube("dark_l", pts, 3.6 * s, 8); ball("dark_l", pts[0], 5.6 * s, seg=10); ball("dark_l", pts[-1], 5.6 * s, seg=10)
        for px, py, k in ((292, 838, 1.0), (330, 838, 1.05), (362, 852, 1.1)):   # 鳥3羽
            q = P(px, py, Y - .25); h = 30 * s * k; d = Vector((.55, -.1, .84))
            with at(Matrix.Translation(q) @ Matrix.Rotation(math.radians(32), 4, "Y")):
                lathe("bird", (0, 0, 0), [(h * .08, -h * 1.15), (h * .22, -h * .85), (h * .42, -h * .4), (h * .47, 0), (h * .38, h * .5), (h * .22, h * .85), (h * .2, h * 1.05), (h * .1, h * 1.25)], 14)
            hd = q + d.normalized() * h * 1.12; ball("bird", hd, h * .31)
            tube("bird", [hd, hd + Vector((h * .85, -.01, -h * .03))], h * .15, 7, h * .015)
            for dx in (-.06, .06):
                tube("dark_l", [q + Vector((dx * .6, 0, -h * .3)), q + Vector((dx * .6, 0, -h * 1.1))], h * .035, 5)


# ============================================================ 材質
HAZE, TEAL = (.50, .41, .15), (.035, .26, .19)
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
    if not name.startswith(("dark", "sheet", "banner", "bird")):
        def over(under, top, fac):
            x = N.new("ShaderNodeMixShader"); L.new(fac, x.inputs[0]); L.new(under, x.inputs[1]); L.new(top, x.inputs[2]); return x.outputs[0]
        g2 = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(g2.outputs["Position"], sep.inputs[0])
        low = math_("SUBTRACT", 1.0, math_("DIVIDE", sep.outputs[2], 11.0), True)                      # 谷底ほど青緑のもや
        surf = over(surf, emission(TEAL, .75), math_("MULTIPLY", low, 0.0 if name == "canal" else .34 if name.startswith("canal_t") else .12 if name.startswith("canal") else .3))
        dist = N.new("ShaderNodeCameraData").outputs["View Distance"]                                     # 遠いほど黄色いもや
        d = math_("DIVIDE", math_("MAXIMUM", math_("SUBTRACT", dist, 72.0), 0.0), 215.0)
        surf = over(surf, emission(HAZE), math_("MULTIPLY", math_("SUBTRACT", 1.0, math_("EXPONENT", math_("MULTIPLY", d, -1.0))), .4 if name.endswith("_c") and name.startswith(("red", "cream")) else .92))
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
    stops = [(.55, (.80, .66, .28)), (.66, (1.0, .87, .50)), (.725, (.62, .44, .18)), (.80, (.19, .125, .058)), (.90, (.085, .064, .040)), (1.0, (.045, .040, .032))]
    e[0].position, e[0].color = stops[0][0], (*stops[0][1], 1); e[1].position, e[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        x = e.new(p); x.color = (*c, 1)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.2, 9, 1); L.new(tc.outputs["Window"], mp.inputs["Vector"])
    no = N.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1.6; no.inputs["Detail"].default_value = 7; no.inputs["Distortion"].default_value = .6; L.new(mp.outputs[0], no.inputs["Vector"])
    # 雲: 高さをノイズでずらし、明暗の帯を作る
    a = N.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"; L.new(no.outputs[0], a.inputs[0]); a.inputs[1].default_value = .16; a.inputs[2].default_value = -.08
    b = N.new("ShaderNodeMath"); b.operation = "ADD"; L.new(sep.outputs[1], b.inputs[0]); L.new(a.outputs[0], b.inputs[1]); L.new(b.outputs[0], ramp.inputs[0])
    cam, amb, mix, out, lp = (N.new("ShaderNode" + k) for k in ("Background", "Background", "MixShader", "OutputWorld", "LightPath"))
    L.new(ramp.outputs[0], cam.inputs["Color"]); amb.inputs["Color"].default_value = (.50, .43, .27, 1); amb.inputs["Strength"].default_value = .62
    L.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); L.new(amb.outputs[0], mix.inputs[1]); L.new(cam.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs[0])


def lights():
    ld = bpy.data.lights.new("sun", "SUN"); ld.energy = 2.3; ld.color = (1, .80, .48); ld.angle = math.radians(5)
    o = bpy.data.objects.new("sun", ld); bpy.context.collection.objects.link(o)
    o.rotation_euler = Vector((.34, .46, -.82)).to_track_quat("-Z", "Y").to_euler()      # 左手前の上から


def camera():
    cd = bpy.data.cameras.new("cam"); cd.sensor_width = 36; cd.sensor_fit = "HORIZONTAL"; cd.lens = F / 870 * 36; cd.clip_start = .1; cd.clip_end = 2000
    o = bpy.data.objects.new("cam", cd); bpy.context.collection.objects.link(o); sc.camera = o
    if CAM == "ref":
        o.location = EYE; o.rotation_euler = (math.pi / 2 - PITCH, 0, 0)
    else:                                                       # 立体の確認用: 谷の中へ進み、左上から見る
        o.location = (-16, 14, 58); o.rotation_euler = (Vector((2, 80, 12)) - o.location).to_track_quat("-Z", "Y").to_euler()


for f in (canal, clock_tower, far_city, low_roofs, second_tower, right_cluster, pavilion, right_terrace, bridge, left_side, huts, spire_house, corner_building, foreground):
    f(); print(f.__name__, f"{time.time() - T0:.1f}s", flush=True)
build_meshes(); sky(); lights(); camera()

r = sc.render; r.engine = "CYCLES"; r.resolution_x = WIDTH; r.resolution_y = round(WIDTH * 905 / 870); r.filepath = OUT; r.image_settings.file_format = "PNG"
c = sc.cycles; c.samples = SAMPLES; c.use_adaptive_sampling = True; c.adaptive_threshold = .03; c.use_denoising = True; c.max_bounces = 4; c.device = "CPU"
sc.view_settings.view_transform = "Standard"
import illust_look
illust_look.enable(sc, **{"線の色": (.022, .014, .008, 1), "線の太さ": 0.0, "細い線の濃さ": .45, "線のゆれ": 5.0, "太い線の段差": .05, "細い線の段差": .012, "角の線": 1.9, "影の濃さ": .46, "影の範囲": .62, "筆の大きさ": 4.0, "絵の具のむら": .35, "彩度": 1.02})
if BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
bpy.ops.render.render(write_still=True)
print(f"done {time.time() - T0:.1f}s", flush=True)
