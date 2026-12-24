"""体・袖・脚・靴・手(素の Python。Blender 不要)。焼くのは cast.py
体・服・靴・髪・小物は輪を積んだ筒と帯、顔は滑らかにつないだ立体(距離関数)へ点を投影した面。前=+Y、右=+X、単位m"""
import os, sys, json, math
import numpy as np
from scipy.spatial import Delaunay, cKDTree
from scipy.ndimage import maximum_filter1d, gaussian_filter1d
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import people as pp
from people import B, unit
SKIN, CLOTH, HAIR, EYE, SCREEN = range(5)
TILES = {k: i for i, k in enumerate(('plain', 'sleeve', 'sleeve_down', 'coat', 'down', 'knit', 'jeans', 'slacks', 'rib', 'skirt', 'leather', 'hair'))}   # wrinkle.png の升目(横4×縦3)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
gs = lambda x, c, w: np.exp(-((np.asarray(x, float) - c) / w) ** 2)
hexc = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


class Body:
    """部品をためて1つの面データにする"""
    def __init__(s): s.v, s.f, s.m, s.uv, s.col, s.w, s.c, s.n = [], [], [], [], [], [], [], 0; s.lay, s.y = 0., []      # lay=重ね着の順(m)。裾を押し出しても内と外が入れ替わらない

    def add(s, V, F, mat, col, W, uv=None, tile='plain', rough=.85, coll=0., flip=None, lay=0.):
        """V 頂点、F 四角(三角は4つ目が-1)、col=1色/頂点ごと/('f',面ごと)、W=骨の重み(頂点×骨)、uv=角ごと"""
        V = np.asarray(V, float).reshape(-1, 3); F = np.asarray(F, int).reshape(-1, 4); n = len(V)
        if flip: F = np.where((F[:, 3] < 0)[:, None], F[:, [2, 1, 0, 3]], F[:, ::-1]); uv = None if uv is None else np.where((F[:, 3] < 0)[:, None, None], uv[:, [2, 1, 0, 3]], uv[:, ::-1])
        ok = F >= 0; uv = np.full(F.shape + (2,), .5) if uv is None else uv; t = TILES[tile]; uv = (np.array((t % 4, t // 4)) + .004 + .992 * np.clip(uv, 0, 1)) / (4, 3)
        if isinstance(col, tuple) and isinstance(col[0], str): C = np.repeat(np.asarray(col[1], float)[:, None], 4, 1)
        else: col = np.asarray(col, float); C = np.broadcast_to(col, F.shape + (3,)) if col.ndim == 1 else col[np.where(ok, F, 0)]
        r = np.asarray(rough, float); r = np.broadcast_to(r, F.shape) if r.ndim == 0 else r[np.where(ok, F, 0)]
        s.v.append(V); s.f.append(np.where(ok, F + s.n, -1)); s.m.append(np.full(len(F), mat)); s.uv.append(uv[ok]); s.col.append(np.concatenate((C, r[..., None]), -1)[ok]); s.w.append(np.broadcast_to(W, (n, len(pp.BONES)))); s.c.append(np.broadcast_to(np.asarray(coll, float), (n,))); s.y.append(np.broadcast_to(np.asarray(s.lay + np.asarray(lay, float)), (n,))); s.n += n

    def done(s):
        W = np.concatenate(s.w); I = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, I, 1); w /= w.sum(1, keepdims=True)
        return dict(v=np.concatenate(s.v).astype(np.float32), f=np.concatenate(s.f).astype(np.int32), m=np.concatenate(s.m).astype(np.uint8), uv=(np.concatenate(s.uv) * 65535).round().astype(np.uint16), col=(np.clip(np.concatenate(s.col), 0, 1) * 255).round().astype(np.uint8), w=(w * 255).round().astype(np.uint8), i=I.astype(np.uint8), c=(np.clip(np.concatenate(s.c), 0, 1) * 255).round().astype(np.uint8), y=(np.concatenate(s.y) * 1000).round().astype(np.int8))


def bone(n=1, **k):
    W = np.zeros((n, len(pp.BONES))); [W.__setitem__((slice(None), B[b]), x) for b, x in k.items()]; return W


def grid(P, close=False, u=None, v=None):
    """P[行, 列, 3] → 頂点, 面, uv"""
    r, c = P.shape[:2]; cc = c if close else c - 1; j = np.arange(cc); F = np.concatenate([np.stack((i * c + j, i * c + (j + 1) % c, (i + 1) * c + (j + 1) % c, (i + 1) * c + j), 1) for i in range(r - 1)]); u = np.linspace(0, 1, cc + 1) if u is None else u; v = np.linspace(0, 1, r) if v is None else v
    UV = np.concatenate([np.stack((np.stack((u[j], np.full(cc, v[i])), 1), np.stack((u[j + 1], np.full(cc, v[i])), 1), np.stack((u[j + 1], np.full(cc, v[i + 1])), 1), np.stack((u[j], np.full(cc, v[i + 1])), 1)), 1) for i in range(r - 1)]); return P.reshape(-1, 3), F, UV


def cap(V, F, UV, ring, up):
    """輪をふさぐ"""
    ring = np.asarray(ring); c = len(V); V = np.concatenate((V, V[ring].mean(0)[None])); a, b = ring, np.roll(ring, -1); T = np.stack((a, b, np.full(len(a), c), np.full(len(a), -1)), 1); T = T if up else T[:, [1, 0, 2, 3]]; return V, np.concatenate((F, T)), np.concatenate((UV, np.full((len(T), 4, 2), .02)))


def spline(P, n):
    """Catmull-Rom で n 点に"""
    P = np.asarray(P, float); Q = np.concatenate((2 * P[:1] - P[1:2], P, 2 * P[-1:] - P[-2:-1])); L = np.concatenate(((0,), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1)))); s = np.interp((np.linspace(0, 1, n) if np.ndim(n) == 0 else n) * L[-1], L, np.arange(len(P))); i = np.minimum(s.astype(int), len(P) - 2); t = (s - i)[:, None]; a, b, c, d = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]; return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)


def tube(C, rad, n=8, ref=(0, 1, 0), close=False):
    """中心線 C に沿う筒。rad=(行, 2) か スカラー"""
    C = np.asarray(C, float); T = np.roll(C, -1, 0) - np.roll(C, 1, 0) if close else np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; ref = np.broadcast_to(np.asarray(ref, float), C.shape); X = np.cross(ref, T); X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9; Y = np.cross(T, X); rad = np.broadcast_to(np.asarray(rad, float), (len(C), 2)); a = np.arange(n) / n * math.tau
    return C[:, None] + X[:, None] * (np.cos(a)[None, :, None] * rad[:, None, :1]) + Y[:, None] * (np.sin(a)[None, :, None] * rad[:, None, 1:])


def se(a, n=2.): return np.sign(a) * np.abs(a) ** (2 / n)


# ---------------------------------------------------------------- 骨格と体の寸法(身長比は Drillis & Contini、男女差は AIST 2003 の平均比)
BZ = np.array((.30, .47, .515, .615, .665, .72, .76, .795, .815, .830, .845, .862))
BM = np.array(((.170, .10, .115), (.165, .100, .115), (.166, .103, .120), (.146, .106, .088), (.152, .112, .100), (.163, .118, .110), (.172, .108, .110), (.183, .090, .100), (.158, .076, .088), (.112, .065, .074), (.072, .060, .064), (.060, .056, .058)))
BF = np.array(((.170, .095, .115), (.166, .095, .115), (.170, .094, .124), (.126, .088, .080), (.132, .100, .088), (.144, .120, .094), (.150, .104, .096), (.160, .082, .088), (.136, .068, .078), (.094, .058, .066), (.060, .053, .058), (.050, .050, .052)))
BC = np.array((0, 0, 0, .008, .002, -.004, -.010, -.014, -.014, -.010, -.004, .002))


class Man:
    def __init__(s, g):
        s.g = g; s.H = H = g['height']; s.m = g['sex'] == 'm'; s.fat = g.get('fat', 0.); T = (BM if s.m else BF).copy(); k = H / (1.72 if s.m else 1.59)
        T *= k ** .6; T[:, 0] *= 1 + s.fat * .5; T[:, 1] += s.fat * .30 * np.array((.05, .10, .14, .25, .22, .12, .08, .04, .02, .02, .02, .02)); T[:, 2] *= 1 + s.fat * .35; s.T = T; s.shx = T[7, 0] * .90
        J = np.zeros((len(pp.BONES), 3)); J[B['pelvis']] = 0, 0, .54 * H; J[B['spine']] = 0, 0, .60 * H; J[B['chest']] = 0, 0, .68 * H; J[B['neck']] = 0, -.012, .845 * H; J[B['head']] = 0, .004, .885 * H
        sole = g.get('sole', .025); s.ank = .040 * H + sole; s.sole = sole
        for q, sx in (('R', 1), ('L', -1)):
            sh = np.array((sx * s.shx, -.012, .800 * H)); ab = g.get('abd', 0.); el = sh + np.array((sx * (.048 + ab), -.012, -.170 * H)); wr = el + np.array((sx * (.018 + ab * .4), .022, -.145 * H)); hip = np.array((sx * .050 * H, 0, .515 * H)); an = np.array((sx * .047 * H, -.004, s.ank)); kn = np.array((sx * .049 * H, .012, s.ank + .247 * H))
            for b, p in (('sh', sh), ('uarm', sh), ('elb', el), ('farm', el), ('hand', wr), ('f1', wr + (sx * .002, .004, -.050 * H)), ('f2', wr + (sx * -.002, .004, -.074 * H)), ('th', wr + (0, .022, -.014 * H)), ('thigh', hip), ('knee', kn), ('shin', kn), ('foot', an), ('toe', (an[0], .078 * H * g.get('foot', 1.), .008))): J[B[b + q]] = p
        s.J = J; s.hh = (.236 if s.m else .223) * (.55 + .45 * k); s.cz = H - s.hh * .505 - .012; s.J[B['head']][2] = s.cz - .045; s.hh *= 1.04; s.cz = H - s.hh * .505 - .012; s.b = Body(); s.cy = .022
        s.legr = (.098, .068, .052)

    # ---- 体の断面(高さ z)
    def sec(s, z): q = np.asarray(z) / s.H; return [np.interp(q, BZ, s.T[:, i]) for i in range(3)] + [np.interp(q, BZ, BC)]

    def torso_w(s, V):
        z = V[:, 2] / s.H; W = np.zeros((len(V), len(pp.BONES))); a = ss(.555, .625, z); b = ss(.64, .72, z); W[:, 0] = 1 - a; W[:, 1] = a * (1 - b); W[:, 2] = b; n = ss(.845, .88, z) * .5; W *= 1 - n[:, None]; W[:, 3] = n
        k = (1 - ss(.40, .53, z)) * .55; sd = ss(-.08, .08, V[:, 0]); W *= 1 - k[:, None]; W[:, B['thighR']] = k * sd; W[:, B['thighL']] = k * (1 - sd)
        for q, sx in (('R', 1), ('L', -1)): e = ss(s.shx - .035, s.shx + .015, sx * V[:, 0]) * ss(.715, .775, z) * .55; W *= 1 - e[:, None]; W[:, B['sh' + q]] += e
        return W

    def coll(s, z): return 1 - ss(.49, .56, np.asarray(z) / s.H)

    def garment(s, z, th, ez, eb=None):
        """服の表面。ez(z/H)=ゆとり(m)、eb=ふくらみの追加"""
        a, f, k, c = s.sec(z); e = ez(z / s.H); a = a + e; f = f + e * .9; k = k + e * .9
        if eb is not None: d = eb(z, th); a = a + d; f = f + d; k = k + d
        C, S = np.cos(th), np.sin(th); n = np.interp(z / s.H, (.6, .76, .83), (2.25, 2.5, 2.1)); x = a * np.sign(C) * np.abs(C) ** (2 / n); y = c + np.where(S > 0, f, k) * np.sign(S) * np.abs(S) ** (2 / n)
        if s.m is False: y = y + np.where(S > 0, 1, 0) * .010 * gs(z / s.H, .725, .03) * (gs(np.abs(x), .065, .045)) * S
        return np.stack((x, y, np.broadcast_to(z, x.shape)), -1)

    def rows(s, z0, z1, n, extra=()):
        z = np.linspace(z0, min(z1, .765 * s.H), n); t = np.array([q for q in (.785, .800, .811, .820, .829, .838, .847, .856, .866, .876) if q * s.H < z1 - .004]) * s.H; return np.unique(np.concatenate((z, t[t > z[-1] + .01], (z1,), extra)))

    def shell(s, z0, z1, ez, col, tile='coat', nr=12, nc=34, op=None, eb=None, rough=.85, drape=0., front=None, trim=None, zs=None, thick=.012, tilev=None):
        """胴を包む布。op(z)=前の開きの半幅。front=前だけ(角度)。戻り値は表面を引ける情報"""
        H = s.H; z = s.rows(z0, z1, nr) if zs is None else zs; t = np.linspace(0, 1, nc); ow = np.zeros(len(z)) if op is None else np.array([op(q) for q in z]); a = s.sec(z)[0] + ez(z / H); n = np.interp(z / H, (.6, .76, .83), (2.25, 2.5, 2.1)); dl = np.arccos(np.clip((np.clip(ow / a, 0, .98)) ** (n / 2), 0, 1)); dl = math.pi / 2 - dl
        if front: th = math.pi / 2 - front + 2 * front * t[None, :].repeat(len(z), 0); th = th[:, ::-1]
        else: th = math.pi / 2 - dl[:, None] - t[None] * (math.tau - 2 * dl[:, None])
        Z = np.repeat(z[:, None], nc, 1); P = s.garment(Z, th, ez, eb)
        if drape: k = drape * (1 - ss(z0 / H, .60, Z / H)); w = k * (np.sin(5 * th + 1.) + .6 * np.sin(8 * th + 2.6)); P[..., 0] += np.cos(th) * w; P[..., 1] += np.sin(th) * w
        G, u, v = P, np.linspace(0, 1, nc), np.linspace(0, 1, len(z)) if tilev is None else tilev(z / H)
        if op is not None: i = P - np.stack((np.cos(th), np.sin(th), 0 * th), -1) * thick; i[..., 0] *= .8; G = np.concatenate((i[:, :1], G, i[:, -1:]), 1); th = np.pad(th, ((0, 0), (1, 1)), 'edge'); u = np.pad(u, 1, 'edge')      # 前端の折り返し(厚み)
        if not front: d = np.stack((np.cos(th[0]), np.sin(th[0]), 0 * th[0]), -1); G = np.concatenate(((G[0] - d * thick + (0, 0, .035))[None], (G[0] - d * thick * .8 + (0, 0, .002))[None], G)); v = np.concatenate(((v[0],) * 2, v))              # 裾の折り返し
        V, F, UV = grid(G, False, u, v); W = s.torso_w(V); C = np.broadcast_to(col, (len(V), 3)).copy()
        if trim: C = np.where(((V[:, 2] < trim[0]) | (V[:, 2] > trim[1]))[:, None], trim[2], C)
        s.b.add(V, F, CLOTH, C, W, UV, tile, rough, s.coll(V[:, 2]), lay=0. if front else np.where(np.arange(len(V)) < 2 * G.shape[1], -.010, 0.)); fr = P.reshape(-1, 3); fz = fr[fr[:, 1] > s.sec(fr[:, 2])[3]]
        from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
        L = LinearNDInterpolator(fz[:, [0, 2]] * (1, .8), fz[:, 1]); Nn = NearestNDInterpolator(fz[:, [0, 2]] * (1, .8), fz[:, 1])
        def surf(x, z_): q = np.stack((np.asarray(x, float), np.asarray(z_, float) * .8), -1); y = L(q); return np.where(np.isnan(y), Nn(q), y)
        return dict(P=P, z=z, surf=surf, ez=ez, eb=eb, op=op, z0=z0, z1=z1)

    def on(s, G, x, z, off=0.): x, z = np.broadcast_arrays(np.atleast_1d(np.asarray(x, float)), np.asarray(z, float)); return np.stack((x, G['surf'](x, z) + off, z), -1)

    def plate(s, G, x, z, off, col, tile='plain', rough=.85, uv=None, w=None, flat=0):
        """胴の前面に貼る、縁の丸い当て布。x,z = [行, 列] の格子"""
        P = s.on(G, x, z, off); off = float(np.max(off));
        if flat: P[..., 1] = gaussian_filter1d(maximum_filter1d(P[..., 1], flat, axis=0, mode='nearest'), flat / 3, axis=0, mode='nearest')      # 段の山をならして渡す
        r, c = P.shape[:2]; Q = np.empty((r + 2, c + 2, 3)); Q[1:-1, 1:-1] = P; Q[0, 1:-1] = P[0]; Q[-1, 1:-1] = P[-1]; Q[:, 0] = Q[:, 1]; Q[:, -1] = Q[:, -2]; dd = off + .012; Q[0, :, 1] -= dd; Q[-1, :, 1] -= dd; Q[1:-1, 0, 1] -= dd; Q[1:-1, -1, 1] -= dd
        V, F, UV = grid(Q); n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 0]])[:, 1].sum(); s.b.add(V, F, CLOTH, col, s.torso_w(V) if w is None else w, UV if uv is None else uv, tile, rough, s.coll(V[:, 2]), flip=n < 0, lay=off)

    def button(s, G, x, z, r, col, off=.006, rough=.35):
        a = np.arange(8) / 8 * math.tau; c = s.on(G, x, z, off).reshape(3); R = np.stack([c + np.stack((np.cos(a) * q, np.full(8, o), np.sin(a) * q), 1) for q, o in ((r, -.006), (r, .001), (r * .72, .0025), (r * .55, .0012))]); V, F, UV = grid(R, True); V, F, UV = cap(V, F, UV, range(24, 32), True); s.b.add(V, F, CLOTH, col, np.repeat(s.torso_w(c[None]), len(V), 0), None, 'plain', rough, s.coll(np.full(len(V), z)), lay=off + V[:, 1] - c[1])

    # ---- 袖・手
    def sleeve(s, q, ease, col, tile='sleeve', nr=15, nc=14, bulge=None, cuff=None, rough=.85, end=0., thick=.008):
        sx = 1 if q == 'R' else -1; J = s.J; S, E, W = J[B['uarm' + q]], J[B['farm' + q]], J[B['hand' + q]]; k = (1. if s.m else .84) * (1 + .5 * s.fat); A = spline([S + (-sx * .055, 0, -.024), S + (-sx * .020, 0, -.026), S + (sx * .008, 0, -.060), S + (E - S) * .48, E, E + (W - E) * .5, W + (W - E) * end], nr); L = np.concatenate(((0,), np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1)))); t = L / L[-1]
        r = np.interp(t, (0, .10, .22, .40, .58, .72, .9, 1), (.049, .056, .058, .054, .049, .047, .038, .035)) * k; e = ease(t) if callable(ease) else ease; r = r + e; r = r + (0 if bulge is None else bulge(t))
        T = np.gradient(A, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); sn = np.interp(t, (0, .12, .3), (.55, .35, 0)); T = unit_rows(T * (1 - sn[:, None]) + np.array((sx, 0, -.9)) * sn[:, None]); a = np.arange(nc) / nc * math.tau; Y = np.array((0, 1., 0)); X = np.cross(Y, T); X /= np.linalg.norm(X, axis=1, keepdims=True); Yy = np.cross(T, X)
        P = A[:, None] + X[:, None] * (np.cos(a)[None, :, None] * r[:, None, None]) + Yy[:, None] * (np.sin(a)[None, :, None] * r[:, None, None] * np.interp(t, (0, .15, 1), (1.12, 1.06, 1.0))[:, None, None]); f = lambda R_, d, dz: R_ + (A[-1] - R_) * d + (0, 0, dz)
        P = np.concatenate((P, f(P[-1:], .22, .002), f(P[-1:], .25, .035))); V, F, UV = grid(P, True, None, np.concatenate((t, (1, 1)))); tv = np.repeat(np.concatenate((t, (1, 1))), nc); el = np.linalg.norm(E - S) / L[-1] + .01; Wt = np.zeros((len(V), len(pp.BONES))); a1 = ss(.02, .13, tv); a2 = ss(.13, .26, tv); a3 = ss(el - .10, el - .015, tv); a4 = ss(el + .015, el + .10, tv)
        Wt[:, 2] = 1 - a1; Wt[:, B['sh' + q]] = a1 - a2; Wt[:, B['uarm' + q]] = a2 - a3; Wt[:, B['elb' + q]] = a3 - a4; Wt[:, B['farm' + q]] = a4; C = np.broadcast_to(col, (len(V), 3)).copy()
        if cuff: C = np.where((tv > cuff[0])[:, None], cuff[1], C)
        s.b.add(V, F, CLOTH, C, Wt, UV, tile, rough, flip=vol(V, F) < 0)

    def hand(s, q, col, rough=.55, tile='plain'):
        sx = 1 if q == 'R' else -1; W = s.J[B['hand' + q]]; k = s.H / 1.70 * (1.06 if s.m else .92); mat = SKIN if rough == .55 else CLOTH; w = lambda n, **e: bone(n, **{a + q: b for a, b in e.items()}); dark = np.asarray(col) * (.93, .84, .82)
        Z = np.array((.05, .015, -.012, -.040, -.066, -.088)) * k; rx = np.array((.021, .020, .016, .0155, .0145, .011)) * k; ry = np.array((.026, .026, .031, .040, .042, .040)) * k; a = np.arange(10) / 10 * math.tau; P = np.stack([W + np.stack((np.cos(a) * x * np.where(np.cos(a) * sx > 0, .85, 1.1), .004 + se(np.sin(a), 2.6) * y, np.full(10, z)), 1) for z, x, y in zip(Z, rx, ry)]); V, F, UV = grid(P, True); V, F, UV = cap(V, F, UV, range(50, 60), True); wt = w(len(V), hand=1.); low = np.arange(len(V)) >= 50; wt[low] = w(1, hand=.6, f1=.4); wt[:10] = w(1, farm=1.); s.b.add(V, F, mat, col, wt, None, tile, rough, flip=vol(V, F) < 0)
        for i, (y, l, r) in enumerate(((.030, .068, .0092), (.0105, .076, .0095), (-.009, .071, .0090), (-.0275, .055, .0080))):
            t = np.array((0, .22, .50, .74, .93, 1.)); C = W + np.stack((-sx * .020 * t ** 2 * l / .07 - 0 * t, y + .004 + 0 * t, -.080 - t * l), 1) * k; P = tube(C, (r * k * np.array((1.05, 1.02, .98, .9, .72, .25)))[:, None].repeat(2, 1), 6); V, F, UV = grid(P, True); tt = np.repeat(t, 6); b = ss(.38, .62, tt)[:, None]; s.b.add(V, F, mat, np.where((tt > .85)[:, None], dark * 1.03, col), w(len(V), f1=1.) * (1 - b) + w(len(V), f2=1.) * b, None, tile, rough, flip=vol(V, F) < 0)
        t = np.array((0, .3, .6, .88, 1.)); C = W + np.array(((-.002, .020, -.012), (-.006, .040, -.036), (-.010, .050, -.060), (-.013, .054, -.083), (-.014, .054, -.089))) * (sx, 1, 1) * k; P = tube(C, (np.array((.014, .0135, .0108, .0088, .003)) * k)[:, None].repeat(2, 1), 6, (1, 0, 0)); V, F, UV = grid(P, True); s.b.add(V, F, mat, col, w(len(V), th=1.), None, tile, rough, flip=vol(V, F) < 0)

    # ---- 脚・靴
    def legs(s, ease, col, tile='jeans', mat=CLOTH, rough=.85, z1=.61, z0=None, nr=17, nc=18, colf=None, hem=True):
        """ease(z/H) = 体からのゆとり。股より上は左右の半分ずつの腰"""
        H = s.H; J = s.J; z0 = s.ank - .012 if z0 is None else z0; z1 = min(z1, getattr(s, 'hem', 9) + .05); k = (1. if s.m else .96) * (1 + .55 * s.fat); zc = .468 * H; z = np.unique(np.concatenate((np.linspace(z0, zc - .02, nr - 5), np.linspace(zc, z1 * H, 6)))) if z1 * H > zc + .02 else np.linspace(z0, z1 * H, nr); q = z / H; e = ease(q); a = np.arange(nc) / nc * math.tau - math.pi / 2
        an = s.ank / H; rx = np.interp(q, (an, .09, .18, .23, an + .247, .33, .40, .47), (.038, .040, .053, .054, .054, .060, .072, .082)) * k + e; ry = np.interp(q, (an, .09, .18, .23, an + .247, .33, .40, .47), (.045, .048, .057, .057, .058, .068, .082, .094)) * k + e; oy = np.interp(q, (an, .18, .24, an + .247, .40, .5), (-.006, -.016, -.010, .006, .004, 0)); A, Fr, Bk, cy = s.sec(z); eb = np.minimum(e * .8, .004) + .002; A, Fr, Bk = A + eb, Fr + eb - .004, Bk + eb
        for sd, sx in (('R', 1), ('L', -1)):
            c = np.array([np.interp(z, (J[B['foot' + sd]][2], J[B['shin' + sd]][2], zc), (abs(J[B['foot' + sd]][0]), abs(J[B['shin' + sd]][0]), .049 * H)), oy]).T; C, S = np.cos(a), np.sin(a); E = np.stack((np.maximum(c[:, :1] + rx[:, None] * se(C, 2.2), .002 + 0 * C), c[:, 1:] + ry[:, None] * se(S, 2.2)), -1)
            th = np.where(C >= 0, a, 0); D = np.stack((np.where(C >= -1e-6, A[:, None] * np.abs(se(np.cos(a), 2.3)), .001), np.where(C >= 0, 1, np.abs(S) ** .8) * np.where(S > 0, Fr[:, None], Bk[:, None]) * se(S, 2.3) + cy[:, None]), -1); D[..., 1] += .012 * gs(q, .50, .035)[:, None] * np.where(S < 0, 1, 0) * gs(D[..., 0], 0, .028); m = ss(.455, .505, q)[:, None, None]; Q = E * (1 - m) + D * m
            P = np.concatenate((Q * (sx, 1), np.repeat(z[:, None, None], nc, 1)), -1)
            if hem: i = P[:1] * (1, 1, 1); ctr = i.mean(1, keepdims=True); P = np.concatenate((ctr + (i - ctr) * .86 + (0, 0, .03), ctr + (i - ctr) * .9 + (0, 0, .002), P))
            v = np.concatenate(((0, 0), (z - z0) / (z[-1] - z0))) if hem else (z - z0) / (z[-1] - z0); V, F, UV = grid(P, True, None, v); zz = V[:, 2]; W = np.zeros((len(V), len(pp.BONES))); kz, az = J[B['shin' + sd]][2], s.ank; up = ss(.445, .545, zz / H + .03 * ss(.06, .16, np.abs(V[:, 0])) - .02 * ss(.0, .05, V[:, 1]) + .02 * ss(0, .06, -V[:, 1])); a1 = 1 - ss(kz + .010, kz + .065, zz); a2 = 1 - ss(kz - .065, kz - .010, zz); a3 = (1 - ss(az - .005, az + .04, zz)) * (.7 if not hem else .25)
            W[:, 0] = up; W[:, B['thigh' + sd]] = (1 - up) * (1 - a1); W[:, B['knee' + sd]] = a1 - a2; W[:, B['shin' + sd]] = a2 * (1 - a3); W[:, B['foot' + sd]] = a2 * a3; s.b.add(V, F, mat, col if colf is None else colf(V), W, UV, tile, rough, flip=vol(V, F) < 0)
        s.over = mat != CLOTH or not hem; s.calf = lambda z_: (np.interp(z_, z, rx), np.interp(z_, z, ry), np.interp(z_, z, oy)); s.legr = tuple(float(np.interp(x, q, np.maximum(rx, ry))) + .008 for x in (.46, an + .247, .10))

    def girl_boots(s, col, sole_col):
        """アセット庫の girl_boots(自作)を足の長さに合わせて履かせる。色と筒の太さだけ直す"""
        S0, F, g = (PARTS['girl_boots_' + k] for k in 'vfc'); L = .147 * s.H + .012; q = L / .254; hl = .255 * L; col = np.asarray(col); c = np.stack((sole_col, col, col * .55 + .10, (.62, .60, .56)))[g]
        for sd, sx in (('R', 1), ('L', -1)):
            A = s.J[B['foot' + sd]]; x, y, z = (.0585 - S0[:, 0]) * q, (.127 - S0[:, 1]) * q - hl, (S0[:, 2] - .006) * q; w = ss(.06 * q, .11 * q, z); rx, ry, oy = s.calf(np.maximum(z, s.ank))
            x = x * (1 + w * (np.maximum((rx + .009) / (.039 * q), 1) - 1)); yc = (.127 - .058) * q - hl; y = y + w * ((y - yc) * (np.maximum((ry + .010) / (.056 * q), 1) - 1) + (oy + A[1] - .006 - yc) * .5); V = np.stack((A[0] - sx * x, y, z), 1)
            t = ss(s.J[B['toe' + sd]][1] - .012, s.J[B['toe' + sd]][1] + .018, y); up = ss(s.ank + .01, s.ank + .06, z); W = np.zeros((len(V), len(pp.BONES))); W[:, B['toe' + sd]] = t * (1 - up); W[:, B['foot' + sd]] = (1 - t) * (1 - up); W[:, B['shin' + sd]] = up
            Q = np.concatenate((F, np.full((len(F), 1), -1)), 1); s.b.add(V, Q, CLOTH, ('f', c), W, None, 'plain', .34, flip=sx > 0)
        s.legr = (s.legr[0], s.legr[1] + .014, .075); s.foot = dict(ank=float(s.ank), heel=float(hl), ball=float(s.J[B['toeR']][1] + .004), toe=float(L - hl))

    def shoes(s, kind, col, sole_col, col2=None):
        if kind == 'boot' and getattr(s, 'over', False): return s.girl_boots(col, sole_col)
        H = s.H; L = .147 * H * s.g.get('foot', 1.) + .010; hl = .255 * L; tl = L - hl; so = s.sole; col2 = col if col2 is None else col2; boot = {'boot': .165 if getattr(s, 'over', False) else .088, 'long': .255}.get(kind, 0) * H; w = (.0275 if s.m else .0258) * H
        lev = [(.0, .94, .93, .95), (.004, 1., 1., 1.), (so * .75, 1.01, 1., 1.), (so, 1., .99, 1.), (so + .002, .965, .955, .95), (so + .018, .97, .97, .98), (so + .036, .90, .97, .95), (so + .052, .68, .95, .88), (so + .068, .42, .93, .80), (so + .085, .20, .92, .72)] + ([] if boot else [(so + (.098 if kind == 'sneaker' else .088), .15, .93, .70), (so + .075, .10, .85, .60)])
        pt = {'leather': 2.05, 'pump': 1.9}.get(kind, 2.5); nc = 22; a = np.arange(nc) / nc * math.tau
        for sd, sx in (('R', 1), ('L', -1)):
            A = s.J[B['foot' + sd]]; R = []
            for z, fr, bk, wd in lev:
                C, S = np.cos(a), np.sin(a); y = np.where(S > 0, tl * fr, hl * bk) * se(S, pt); yy = y / tl; ww = w * wd * np.where(S > 0, np.interp(yy, (0, .45, .8, 1), (.86, 1.06, .92, .7)), .82); x = ww * se(C, 2.3) * np.where(C * 1 < 0, .92, 1.03); tw = .07; R.append(np.stack((A[0] + sx * (x + .012 * np.maximum(yy, 0) ** 2 * -1 + y * tw), y, np.full(nc, z) + .008 * ss(.55, 1., yy) * (z > .001) * (z < so + .01)), 1))
            if boot: [R.append(np.stack((A[0] + rx * np.cos(a), A[1] - .006 + oy + ry * np.sin(a), np.full(nc, z)), 1)) for z, rx, ry, oy in [(so + .105, .040, .052, .006)] + ([(z, float(s.calf(z)[0]) + .010, float(s.calf(z)[1]) + .012, float(s.calf(z)[2]) - A[1] + .006) for z in list(np.linspace(s.ank + .07, boot, 3 if kind == 'boot' else 5)) + [boot - .010]] if boot > .1 * H else [(so + .125, .036, .044, .0)])]
            P = np.stack(R); V, F, UV = grid(P, True); C = np.where((V[:, 2] <= so + .0005)[:, None], sole_col, col); C = np.repeat(C[:, None], 1, 1).reshape(-1, 3); fc = C[F[:, 0]].copy(); fz = V[F].mean(1); fc[(fz[:, 2] > so) & (fz[:, 1] < -hl * .55) & (kind == 'sneaker')] = col2; V, F, UV = cap(V, F, UV, range(nc), False); fc = np.concatenate((fc, np.broadcast_to(sole_col, (nc, 3)))); W = np.zeros((len(V), len(pp.BONES))); t = ss(s.J[B['toe' + sd]][1] - .012, s.J[B['toe' + sd]][1] + .018, V[:, 1]); up = ss(s.ank + .01, s.ank + .06, V[:, 2]) if boot else 0 * t
            W[:, B['toe' + sd]] = t; W[:, B['foot' + sd]] = (1 - t) * (1 - up); W[:, B['shin' + sd]] = (1 - t) * up; s.b.add(V, F, CLOTH, ('f', fc), W, UV, 'leather' if kind != 'sneaker' else 'plain', .62 if kind == 'sneaker' else .32, flip=vol(V, F) < 0)
            if kind in ('sneaker', 'leather', 'boot') and s.g.get('lace', 1):
                for i in range(4 if kind != 'leather' else 3):                        # ひも
                    y = tl * (.50 - .115 * i); zt = so + np.interp(y / tl, (.10, .15, .20, .42, .68, .9), (.098, .098, .085, .068, .052, .036)) + .0035; q = np.array(((-.022, y - .004, zt - .007), (-.012, y, zt), (0, y + .001, zt + .003), (.012, y, zt), (.022, y - .004, zt - .007))); q[:, 0] = A[0] + q[:, 0] + sx * y * .07; V, F, UV = grid(tube(q, (.0030, .0022), 4, (0, 0, 1)), True); s.b.add(V, F, CLOTH, s.g.get('lacec', (.85, .84, .82) if kind == 'sneaker' else col * .7), bone(5, **{'foot' + sd: 1.})[:1], None, 'plain', .8, flip=vol(V, F) < 0)
        if boot > .1 * H: s.legr = (s.legr[0], s.legr[1] + .014, .075)
        s.foot = dict(ank=float(s.ank), heel=float(hl), ball=float(s.J[B['toeR']][1] + .004), toe=float(tl))


PARTS = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reuse', 'parts.npz'))
def unit_rows(v): return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)


def vol(V, F): a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; o = V.mean(0); return np.einsum('ij,ij->i', np.cross(a - o, b - o), c - o).sum()
