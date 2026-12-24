"""顔・耳・首・髪"""
from body import *


def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def ell(p, c, r): q = (p - np.array(c)) / np.array(r); l = np.linalg.norm(q, axis=1); return l * (l - 1) / (np.linalg.norm(q / np.array(r), axis=1) + 1e-9)
def cap_(p, a, b, ra, rb): a, b = np.array(a), np.array(b); d = b - a; t = np.clip((p - a) @ d / (d @ d), 0, 1); return np.linalg.norm(p - a - t[:, None] * d, axis=1) - ra - (rb - ra) * t


FZ = np.linspace(-.125, .095, 221)                                             # 1mm刻み
def curve(*q): from scipy.interpolate import PchipInterpolator as I; return gaussian_filter1d(I(*zip(*q))(FZ), 5, mode='nearest')
PW = curve((-.125, .003), (-.114, .012), (-.107, .0255), (-.097, .0375), (-.082, .0498), (-.063, .0602), (-.040, .0668), (-.015, .0702), (.015, .0715), (.040, .0690), (.065, .0590), (.095, .030))
PF = curve((-.125, .054), (-.113, .071), (-.103, .0820), (-.093, .0858), (-.079, .0860), (-.062, .0868), (-.040, .0856), (-.015, .0830), (.010, .0830), (.035, .0820), (.060, .072), (.095, .040))
PC = curve((-.125, .058), (-.105, .044), (-.085, .024), (-.065, .010), (-.040, .002), (.095, -.005))
PB = curve((-.125, .040), (-.105, .020), (-.085, -.004), (-.065, -.026), (-.040, -.045), (0, -.060), (.095, -.060))


class Face:
    """頭の形。単位は頭高0.235mの頭。目の高さ z=0、前=+Y。f の値で顔立ちを変える"""
    C0 = np.array((0, -.004, .004))
    def __init__(s, sex, f):
        m = sex == 'm'; d = dict(w=1., jaw=1. if m else .84, chin=1. if m else .85, nose=1. if m else .84, nosew=1. if m else .86, bridge=1. if m else .55, eye=1. if m else 1.12, tilt=.0012 if m else .0020, sp=1., brow=1. if m else .45, bt=0., bw=1., lip=.68 if m else .76, mouth=.88 if m else .82, cheek=1., age=0., long=0., smile=1.); d.update(f); s.f = d; s.m = m
        d['long'] = .6 * d['long'] - (1.15 if m else 1.3)                       # イラスト調: 鼻の下からあご先までを短くする
        s.ex = (.0325 if m else .0335) * d['sp'] * (.5 + .5 * d['w']); s.er = .0260; s.ec = np.array((s.ex, .0520, 0)); s.ew = (.0184 if m else .0198) * (.85 + .15 * d['eye']) * (1 - .06 * d['age']); s.eh = (.0083 if m else .0097) * (.45 + .55 * d['eye']) * (1 - .20 * d['age'])

        lo = 1 - .5 * (1 - d['jaw']) * ss(-.025, -.085, FZ); lo = lo * (1 + .05 * d['age'] * gs(FZ, -.085, .022)); ch = 1 - .4 * (1 - d['chin']) * ss(-.085, -.108, FZ); s.tab = np.stack((PW * lo * ch, PF, PC, PB)); s.n = 2.55 if m else 2.45

    def base(s, p, w):
        """顔の土台。高さごとの半幅・前・中心・後ろをなだらかな曲線で決めた1枚の面。頬骨やあごの玉を足さないので継ぎ目もくぼみも出ない"""
        z = p[:, 2]; W, F, C, K = (np.interp(z, FZ, q) for q in s.tab); y = p[:, 1] - C; r = (np.abs(p[:, 0] / (W * w)) ** s.n + np.abs(y / np.where(y > 0, F - C, C - K)) ** s.n) ** (1 / s.n) + 1e-9
        return np.maximum(np.hypot(p[:, 0], y) * (1 - 1 / r), np.maximum(-.1145 - z, z - .085))

    def sdf(s, p, lids=True):
        f = s.f; p = p.copy(); p[:, 0] = np.abs(p[:, 0]); lo = ss(-.02, -.11, p[:, 2]); p[:, 2] += lo * f['long'] * .012; w = f['w']
        d = smin(ell(p, (0, -.013, .030), (.0745 * w, .096, .087)), s.base(p, w), .010); d = smin(d, ell(p, (.022, .068, .020), (.034, .0150 + .0022 * f['brow'], .014)), .018)
        d = -smin(-d, ell(p, (s.ex - .003, .1000, .0070), (.0200, .0165, .0100)), .014); n = f['nose']; b = f['bridge']
        d = smin(d, cap_(p, (0, .079 + .0045 * b, .008), (0, .0872 + .0034 * n, -.0305), .0044, .0056), .016); d = smin(d, ell(p, (0, .0882 + .0042 * n, -.0308), (.0066 * f['nosew'], .0072, .0060)), .008); d = smin(d, ell(p, (.0080 * f['nosew'], .0850, -.0338), (.0046, .0072, .0046)), .009)
        L = f['lip']; d = smin(d, ell(p, (0, .0838, -.0597), (.0200 * f['mouth'], .0062, .0044 * L)), .008); d = smin(d, ell(p, (0, .0828, -.0682), (.0170 * f['mouth'], .0070, .0054 * L)), .008); d = -smin(-d, cap_(p, (0, .0918, -.0635), (.0200 * f['mouth'], .0868, -.0635 + .0028 * f['smile']), .0014, .0004), .004); d = -smin(-d, ell(p, (0, .0945, -.080), (.016, .008, .0050)), .010)
        if lids: d = smin(d, np.linalg.norm((p - s.ec) * (1, 1, 1.16), axis=1) - s.er - .0017, .0110)
        return d

    def cast(s, D, off=0., lids=True):
        """中心から方向 D へ進んで表面までの距離"""
        D = unit_rows(np.asarray(D, float)); lo, hi = np.zeros(len(D)), np.full(len(D), .19)
        t = np.linspace(.04, .16, 40); val = np.stack([s.sdf(s.C0 + D * q, lids) - off for q in t]); k = val.shape[0] - 1 - np.argmax((val < 0)[::-1], 0); lo = t[k]; hi = lo + (t[1] - t[0])
        for _ in range(16): mid = (lo + hi) / 2; i = s.sdf(s.C0 + D * mid[:, None], lids) - off < 0; lo = np.where(i, mid, lo); hi = np.where(i, hi, mid)
        return s.C0 + D * ((lo + hi) / 2)[:, None]

    def front(s, x, z, lids=True):
        """正面から見た (x,z) の表面"""
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float)); sh = x.shape; x, z = x.ravel(), z.ravel(); lo, hi = np.zeros(len(x)), np.full(len(x), .13); t = np.linspace(.0, .13, 53); v = np.stack([s.sdf(np.stack((x, 0 * x + q, z), 1), lids) for q in t]); k = len(t) - 1 - np.argmax((v < 0)[::-1], 0); lo = t[k]; hi = lo + .0025
        for _ in range(12): m = (lo + hi) / 2; i = s.sdf(np.stack((x, m, z), 1), lids) < 0; lo = np.where(i, m, lo); hi = np.where(i, hi, m)
        return np.stack((x, np.where((v < 0).any(0), (lo + hi) / 2, -1.), z), 1).reshape(sh + (3,))

    def lid(s, n=13):
        """目の開きの輪郭(右目、中心からの相対 x,z)。前半=上まぶた 目頭→目尻"""
        t = np.linspace(0, 1, n); up = np.stack((-s.ew + 2 * s.ew * t, s.eh * np.sin(math.pi * t ** .86) ** .78 + s.f['tilt'] * (2 * t - 1)), 1); t = t[1:-1][::-1]; dn = np.stack((-s.ew + 2 * s.ew * t, -s.eh * .82 * np.sin(math.pi * t ** 1.12) ** .85 + s.f['tilt'] * (2 * t - 1)), 1); return up, dn


def flip_edges(P, T, hold, rounds=6):
    """展開図でのDelaunayは鼻や唇の急な面で細長い三角になる。向かい合う角の和が180度を超える辺を立体のまま入れ替えて、陰影の筋を消す"""
    T = [list(t) for t in T]; ang = lambda a, b, c: math.acos(max(-1, min(1, float(np.dot(P[a] - P[c], P[b] - P[c]) / (np.linalg.norm(P[a] - P[c]) * np.linalg.norm(P[b] - P[c]) + 1e-15)))))
    nrm = lambda t: np.cross(P[t[1]] - P[t[0]], P[t[2]] - P[t[0]])
    for _ in range(rounds):
        E = {}; [E.setdefault((min(t[k], t[k - 1]), max(t[k], t[k - 1])), []).append(i) for i, t in enumerate(T) for k in range(3)]; used = set(); n = 0
        for (a, b), q in E.items():
            if hold[a] and hold[b] or len(q) != 2 or q[0] in used or q[1] in used: continue
            c, d = ([v for v in T[i] if v != a and v != b][0] for i in q)
            if (min(c, d), max(c, d)) in E or ang(a, b, c) + ang(a, b, d) < math.pi + .02: continue
            t = T[q[0]]; k = t.index(a); fw = t[(k + 1) % 3] == b; u, w = ([a, d, c], [d, b, c]) if fw else ([b, d, c], [d, a, c]); N0 = nrm(T[q[0]]) + nrm(T[q[1]])
            if np.dot(nrm(u), N0) <= 0 or np.dot(nrm(w), N0) <= 0: continue
            T[q[0]], T[q[1]] = u, w; used.update(q); n += 1
        if not n: break
    return np.array(T)


def make_head(M, tone, lipc, browc, irisc, f, stubble=0., makeup=0., browt=1.):
    s = Face(M.g['sex'], f); M.face = s; k = M.hh / .235; org = np.array((0, M.cy, M.cz)); M.org, M.k = org, k; to = lambda P: org + np.asarray(P) * k; tone = np.asarray(tone); H = lambda n: bone(n, head=1.)
    dist = lambda p, a, b: np.linalg.norm(p - a - np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)[:, None] * (b - a), axis=1)
    up, dn = s.lid(); ring = np.concatenate((up, dn)); nl = len(ring); cen = ring.mean(0); pts, kind = [], []
    for sx in (1, -1):
        for j, o in enumerate((0, .0012, .0030, .0056, .0092)):
            d = unit_rows(ring - cen); q = ring + d * o; q = q[:: 1 if j < 3 else 2]; P = np.stack(((s.ex + q[:, 0]) * sx, 0 * q[:, 0], q[:, 1]), 1)
            if j == 0: P[:, 1] = np.maximum(s.ec[1] + np.sqrt((s.er + .0011) ** 2 - q[:, 0] ** 2 - q[:, 1] ** 2), s.front(P[:, 0], P[:, 2])[:, 1] - .0030); rim = P if sx > 0 else rim      # 目頭・目尻が奥へ落ち込まないようにする
            else: P = s.front(P[:, 0], P[:, 2])
            pts.append(P); kind += [10 + j] * len(P)
    t = np.linspace(-1, 1, 17); mw = .0225 * s.f['mouth']; L = s.f['lip']; mz = -.0635 + .0028 * s.f['smile'] * np.abs(t) ** 2 - .0006 * np.cos(t * 9) * (np.abs(t) < .5); env = np.sqrt(np.maximum(1 - t ** 2, 0)); unw = lambda z: z - ss(-.02, -.11, z) * s.f['long'] * .012      # 顔の長さの補正に口の輪郭も合わせる
    bow = 1 - .20 * gs(t, 0, .13)
    for o, kd in ((0 * t, 20), (.0036 * L * env ** .8 * bow, 21), (.0074 * L * env ** .9 * bow, 22), (.0092 * L * env ** .9 * bow + .0012, 23), (-.0045 * L * env, 21), (-.0098 * L * env, 22), (-.0118 * L * env - .0012, 23)):
        if kd == 20: tt = np.linspace(-1, 1, 41); P = s.front(tt * mw, unw(np.interp(tt, t, mz))); pts.append(P); kind += [20] * 41; continue
        q = slice(None) if kd == 23 else slice(1, -1); P = s.front(t[q] * mw, unw((mz + o)[q])); pts.append(P); kind += [kd] * len(P)
    P0 = np.concatenate(pts); g = []
    for i, e in enumerate(np.linspace(-1.45, 1.52, 27)):                         # 地の点: 顔の前面は細かく、後ろは粗く
        z = math.sin(e); n = max(4, int(math.tau * math.cos(e) / .108)); a = (np.arange(n) + .5 * (i % 2)) / n * math.tau; g.append(np.stack((np.cos(a) * math.cos(e), np.sin(a) * math.cos(e), np.full(n, z)), 1))
    G = np.concatenate(g); G = s.cast(G); G = G[(G[:, 1] < .045) | (np.abs(G[:, 0]) > .06) | (G[:, 2] > .055) | (G[:, 2] < -.116)]
    x, z = np.meshgrid(np.arange(-.063, .0631, .0052), np.arange(-.114, .056, .0052)); x = x + .0026 * (np.arange(len(x))[:, None] % 2); Fp = s.front(x.ravel(), z.ravel()); Fp = Fp[Fp[:, 1] > .040]; nx, nz = np.meshgrid(np.arange(-.0299, .0300, .0023), np.arange(-.0770, -.0180, .0023)); ux, uz = np.meshgrid(np.arange(-.0138, .0139, .0023), np.arange(-.0157, .0090, .0023)); Np = s.front(np.concatenate((nx.ravel(), ux.ravel())), np.concatenate((nz.ravel(), uz.ravel()))); Fp = Fp[~((np.abs(Fp[:, 0]) < .0320) & (Fp[:, 2] > -.0790) & (Fp[:, 2] < -.0160) | (np.abs(Fp[:, 0]) < .0155) & (np.abs(Fp[:, 2] + .004) < .0135))]
    keep = lambda A, Bk, r: A[cKDTree(Bk).query(A)[0] > r]; G = keep(G, Fp, .007); Fp = np.concatenate((Fp, Np)); Fp = keep(Fp, P0, .0026); inside = np.zeros(len(Fp), bool)
    from matplotlib.path import Path
    for sx in (1, -1): inside |= Path(ring * (1, 1)).contains_points(np.stack((Fp[:, 0] * sx - s.ex, Fp[:, 2]), 1))
    Fp = Fp[~inside]; P = np.concatenate((P0, Fp, G)); kind = np.array(kind + [0] * (len(Fp) + len(G)))
    d = unit_rows(P - s.C0); psi = np.arccos(np.clip(d[:, 1], -1, 1)); r = np.hypot(d[:, 0], d[:, 2]) + 1e-9; q = np.stack((d[:, 0] / r * psi, d[:, 2] / r * psi), 1); T = Delaunay(q).simplices; ctr = P[T].mean(1); bad = np.zeros(len(T), bool)
    for sx in (1, -1): bad |= Path(ring).contains_points(np.stack((ctr[:, 0] * sx - s.ex, ctr[:, 2]), 1)) & (ctr[:, 1] > 0)
    bad |= np.ptp(psi[T], axis=1) > 1.2; T = T[~bad]; T = flip_edges(P, T, kind == 20); V = P; F = np.concatenate((T, np.full((len(T), 1), -1)), 1)
    fr = V[:, 1] > .03; X, Y, Z = V.T; Z = Z + ss(-.02, -.11, Z) * s.f['long'] * .012; ax = np.abs(X); red = np.array((.90, .52, .47)); C = np.tile(tone, (len(V), 1)); mix = lambda c, w: C.__setitem__(slice(None), C * (1 - w[:, None]) + np.asarray(c) * w[:, None])
    mix(tone * (1.0, .84, .80), (.30 + .30 * makeup) * gs(ax, .040, .026) * gs(Z, -.030, .024) * fr); mix(tone * (1., .82, .78), .45 * gs(ax, 0, .012) * gs(Z, -.032, .010) * (Y > .085)); mix(tone * (.80, .64, .60), .20 * gs(np.hypot(ax - s.ex, (Z - .003) * 1.5), 0, .020) * fr); mix(tone * (.86, .72, .68), .35 * ss(-.095, -.118, Z)); mix(tone * (.62, .44, .40), gs(np.hypot(ax - .0050 * s.f['nosew'], (Z + .0388) * 1.2), 0, .0026) * (Y > .080)); mix(tone * (.80, .66, .62), .12 * gs(Z, -.0420, .003) * gs(ax, 0, .012) * (Y > .08))
    if stubble: mix(tone * (.70, .70, .72), stubble * (ss(-.040, -.056, Z) * (1 - gs(ax, 0, .012) * gs(Z, -.052, .004) * .3)) * (Y > .0))
    if s.f['age'] > .5: mix(tone * (.80, .68, .62), s.f['age'] * .38 * gs(dist(np.stack((ax, Z), 1), np.array((.0195, -.043)), np.array((.0295, -.062))), 0, .0030) * fr)
    if s.f['age']: mix(tone * (.78, .66, .60), s.f['age'] * .3 * gs(np.hypot(ax - .034, (Z + .0180) * 2), 0, .012) * fr)
    lip = np.asarray(lipc); kd = kind; C[kd == 21] = lip; C[kd == 22] = lip * .6 + C[kd == 22] * .4; w20 = ss(1., .72, np.abs(X[kd == 20]) / mw)[:, None]; C[kd == 20] = lip * (.42, .30, .30) * w20 + (lip * .5 + tone * .35) * (1 - w20)
    ey = np.nonzero(kd == 10)[0]; iu = np.tile(np.arange(nl) < 13, 2); C[ey[iu]] = tone * (.30, .22, .20); C[ey[~iu]] = tone * (.90, .76, .72); e1 = np.nonzero(kd == 11)[0]; C[e1[iu]] = tone * (.80, .67, .63); e2 = np.nonzero(kd == 12)[0]; C[e2[iu]] = tone * ((.86, .75, .72) if makeup else (.90, .82, .79))
    M.b.add(to(V), F, SKIN, C, H(len(V)), None, 'plain', .52, flip=vol(V, F) < 0); M.tone = tone
    for sx in (1, -1):
        e0 = s.ec * (sx, 1, 1); exc = rim[:13, 1] - s.ec[1] - np.sqrt((s.er + .0011) ** 2 - (up ** 2).sum(1)); lift = lambda x: np.interp(x * sx, up[:, 0], exc)[:, None] * (0, 1, 0)      # 白目を縁に沿わせ、目頭に黒いすき間を作らない
        inn = np.stack(((ring[:, 0] * .97) * sx, np.sqrt(np.maximum((s.er - .0008) ** 2 - ring[:, 0] ** 2 * .94 - ring[:, 1] ** 2, 0)), ring[:, 1] * .9), 1) + e0 + lift(ring[:, 0] * sx); edge = rim * (sx, 1, 1)
        W_, F_, U_ = grid(np.stack((edge, inn)), True); M.b.add(to(W_), F_, SKIN, np.concatenate([np.where(((np.arange(nl) > 3) & (np.arange(nl) < 13))[:, None], tone * (.30, .21, .20), tone * (.90, .72, .68))] * 2), H(len(W_)), None, 'plain', .4)
        n = 16; a = np.arange(n) / n * math.tau; look = np.array((0, 0, .0010)); ir = (.0094 if s.m else .0110) * (.6 + .4 * s.f['eye']) * (1 - .10 * s.f['age']); rad = np.array((.00001, ir * .42, ir * .47, ir * .86, ir, ir * 1.07, .0165, .0235)); cols = np.array(((.02, .02, .02), (.02, .02, .02), np.asarray(irisc) * .75, np.asarray(irisc) * 1.1, np.asarray(irisc) * .30, (.80, .77, .75), (.88, .86, .84), (.78, .68, .66))); R = []
        for r_ in rad: x = np.cos(a) * r_; z = np.sin(a) * r_; R.append(np.stack((x, np.sqrt(np.maximum(s.er ** 2 - x * x - z * z, 0)), z), 1) + e0 + look + lift(x))
        V_, F_, U_ = grid(np.stack(R), True); C_ = np.repeat(cols, n, 0); hh = V_[:, 2]; C_ = C_ * (1 - .55 * ss(s.eh * .35, s.eh * 1.05, hh))[:, None]; C_ = np.clip(C_ * (1 + .5 * (np.repeat(rad, n) < ir * .9)[:, None] * ss(.001, -.005, hh)[:, None]), 0, 1); M.b.add(to(V_), F_, EYE, C_, H(len(V_)), None, 'plain', .12)
        hx, hz = -.0030, .0032; a6 = np.arange(6) / 6 * math.tau; h = np.stack((hx + np.cos(a6) * .0016, 0 * a6, hz + np.sin(a6) * .0020), 1); h[:, 1] = np.sqrt((s.er + .0002) ** 2 - h[:, 0] ** 2 - h[:, 2] ** 2); V_, F_, U_ = cap(h + e0 + lift(h[:, 0]), np.zeros((0, 4), int), np.zeros((0, 4, 2)), range(6), True); M.b.add(to(V_), F_, SCREEN, (.95, .95, .95), H(7), None, 'plain', .3)
        t = np.linspace(0, 1, 13); ln = (.0020 + .0013 * makeup) * np.interp(t, (0, .2, .75, 1), (.4, .8, 1.25, 1.1)) * (1. if not s.m else .65); b0 = rim[:13] * (sx, 1, 1) + (0, .0002, 0); tipx = np.interp(t, (0, .5, 1), (-.0002, .0003, .0022)) * sx * (.5 + makeup); b1 = b0 + np.stack((tipx, .0018 + ln * .8, ln * (.75 + .3 * t)), 1); b2 = b0 + np.stack((0 * t, .0012 + 0 * t, .0006 + ln * .6), 1); V_, F_, U_ = grid(np.stack((b0 - (0, .0004, .0003), b1, b2))); M.b.add(to(V_), F_, SKIN, (.055, .042, .040), H(len(V_)), None, 'plain', .6)   # まつ毛
        t = np.linspace(0, 1, 10); bz = .0188 + (.0018 if not s.m else 0) + .0008 * s.f['brow']; bx = np.interp(t, (0, 1), (.0135, .0500)) * (.35 + .65 * s.f['w'] * s.f['sp']); arch = (.0030 + .0030 * (1 - s.f['brow'])) * np.sin(math.pi * np.minimum(t * .78, 1)) * (.8 if s.m else 1.1) - .0050 * ss(.62, 1, t) + s.f['bt'] * .006 * (.5 - t); wd = (.0068 if s.m else .0038) * browt * s.f['bw'] * np.interp(t, (0, .08, .35, .7, 1), (.45, .85, 1., .72, .12)); c = np.stack([s.front(bx * sx, bz + arch + o * wd) + (0, .0009 * (1 - abs(o * 1.9)) + .0002, 0) for o in (-.5, 0, .5)]); V_, F_, U_ = grid(c); bc = np.asarray(browc); C_ = np.tile(np.interp(t, (0, .15, 1), (.35, .85, .9))[:, None] * bc + np.interp(t, (0, .15, 1), (.65, .15, .10))[:, None] * tone, (3, 1)); M.b.add(to(V_), F_, SKIN, C_, H(len(V_)), None, 'plain', .75)
        # 耳
        a = np.arange(14) / 14 * math.tau; rr = np.interp(a, (0, .9, 1.57, 2.4, 3.14, 4.0, 4.71, 5.4, 6.28), (.0165, .0190, .0195, .0165, .0115, .0125, .0245, .0165, .0165)); oy = -np.cos(a) * rr; oz = np.sin(a) * rr * 1.45 - .001; base = np.array((.0735 * (.4 + .6 * s.f['w']), -.004, -.012)); Rg = []
        for q, o in ((.98, -.006), (1., .0060), (.92, .0095), (.80, .0080), (.62, .0030), (.28, .0015)): Rg.append(np.stack((base[0] + o + .006 * ss(.004, -.018, oy * q) * (o > 0), base[1] + oy * q - .003 * (o > 0), base[2] + oz * q), 1) * (sx, 1, 1))
        V_, F_, U_ = grid(np.stack(Rg), True); V_, F_, U_ = cap(V_, F_, U_, range(70, 84), True); C_ = np.tile(tone * (1., .96, .945), (len(V_), 1)); C_[56:] = tone * (.86, .70, .64); M.b.add(to(V_), F_, SKIN, C_, H(len(V_)), None, 'plain', .5, flip=sx < 0)
    # 首
    n = 16; a = np.arange(n) / n * math.tau; H_ = M.H; nk = .0585 if M.m else .0490; zt = M.cz - .062 * k; z = np.linspace(.815 * H_, zt, 7); R = []
    for q in z: t = (q - z[0]) / (zt - z[0]); r = nk * (1 + .5 * M.fat) * np.interp(t, (0, .25, .6, 1), (1.28, 1.05, 1., 1.04)); R.append(np.stack((np.cos(a) * r, np.interp(t, (0, 1), (-.012, .008)) + np.sin(a) * r * 1.05, np.full(n, q)), 1))
    V_, F_, U_ = grid(np.stack(R), True); t = np.repeat(np.linspace(0, 1, 7), n)[:, None]; w = H(len(V_)) * ss(.5, 1, t) + bone(len(V_), neck=1.) * (1 - ss(.5, 1, t)) * ss(0, .35, t) + bone(len(V_), chest=1.) * (1 - ss(0, .35, t)); M.b.add(V_, F_, SKIN, tone * (.97, .935, .92) * (1 - .10 * t * (V_[:, 1:2] > .02)), w, None, 'plain', .55)


# ---------------------------------------------------------------- 髪
def dirs(az, el): az, el = np.broadcast_arrays(np.radians(az), np.radians(el)); return np.stack((np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)), -1)
HL = ((0, 25, 40, 55, 66, 76, 84, 92, 104, 116, 135, 160, 180), (39, 39, 37, 31, 18, -4, -8, 12, 14, -14, -34, -42, -44))   # 生え際: 方位(前=0)→仰角


class Hair:
    def __init__(s, M, col, thick=1.):
        s.M, s.F, s.col, s.th = M, M.face, np.asarray(col), thick; s.L = []; s.r = np.random.default_rng(M.g['seed'])

    def cap(s, off, line=None, nr=9, nc=30, low=None):
        """頭皮を覆う地の髪。off(方位, 0..1)=厚み"""
        M = s.M; az = np.arange(nc) / nc * 360 - 180; h = np.interp(np.abs(az), *(line or HL)); t = np.linspace(0, 1, nr); El = 88 + (h - 88) * t[:, None]; Az = np.broadcast_to(az, El.shape); D = dirs(Az, El).reshape(-1, 3); P = s.F.cast(D, 0., False); o = off(np.abs(Az), np.broadcast_to(t[:, None], El.shape)).ravel() * (.25 if getattr(M, 'hat', False) else 1); P = P + unit_rows(P - s.F.C0) * o[:, None]; V, F, UV = grid(P.reshape(nr, nc, 3), True); V, F, UV = cap(V, F, UV, range(nc), False); UV[:, :, 0] = UV[:, :, 0] * .97; M.b.add(M.org + V * M.k, F, HAIR, np.concatenate((s.col * np.repeat(np.linspace(1.05, .84, nr), nc)[:, None], s.col[None])), bone(len(V), head=1.), UV, 'hair', .42, flip=vol(V, F) < 0)

    def lock(s, a0, e0, a1, e1, w, th=.0045, o0=.004, o1=.008, drop=0., flick=0., sway=0., tip=.12, mid=0., side=0., n=8, tone=None, clump=.35):
        """毛束1本: (方位a0,仰角e0) から (a1,e1) へ頭に沿い、drop だけ下へ垂れる"""
        s.L.append((a0, e0, a1, e1, w, th, o0, o1, drop, flick, sway, tip, mid, side, n, s.r.uniform(.80, 1.18) if tone is None else tone))

    def flush(s, back=None):
        """back(P)=背中や肩の外へ押し出す関数"""
        M, r = s.M, s.r; hat = getattr(M, 'hat', False)
        for (a0, e0, a1, e1, w, th, o0, o1, drop, flick, sway, tip, mid, side, n, tone) in s.L:
            if hat: e0 = min(e0, 36 - 20 * ss(30, 100, abs(a0))); o0, mid, o1 = .003, 0., min(o1, .008); e1 = min(e1, e0 - 6)
            A, C = dirs(a0, e0), dirs(a1, e1); om = math.acos(np.clip(A @ C, -1, 1)) + 1e-6; arc = om * .1; ns = max(3, int(round(n * arc / (arc + drop)))) if drop > .012 else n; t = np.linspace(0, 1, ns); D = (np.sin((1 - t) * om)[:, None] * A + np.sin(t * om)[:, None] * C) / math.sin(om); sd = unit(np.cross(A, C)); D = unit_rows(D + sd * (sway * np.sin(t * math.pi))[:, None]); P = s.F.cast(D, 0., False); off = o0 + (o1 - o0) * t + mid * np.sin(math.pi * t); P = P + D * off[:, None]; ear = np.exp(-(((P[:, 1] + .004) / .026) ** 2 + ((P[:, 2] + .010) / .036) ** 2)); P[:, 0] += np.sign(P[:, 0]) * .013 * ear * (np.abs(P[:, 0]) > .04)
            if ns < n:
                m = n - ns; tg = unit(P[-1] - P[-2]); q = np.arange(1, m + 1) / m; out = unit(D[-1] * (1, 1, 0)); f = P[-1] + (tg * .3 * (1 - np.exp(-3 * q))[:, None] + np.array((0, 0, -1.)) * q[:, None]) * drop + out * (flick * q ** 2.2)[:, None] + sd * (side * np.sin(q * 5.2))[:, None]; P = np.concatenate((P, f)); D = np.concatenate((D, np.repeat(out[None], m, 0)))
            elif flick: P = P + D * (flick * np.linspace(0, 1, n) ** 3)[:, None]
            t = np.linspace(0, 1, len(P)); T = unit_rows(np.gradient(P, axis=0)); X = unit_rows(np.cross(T, D)); Nn = np.cross(X, T); Nn *= np.sign((Nn * D).sum(1))[:, None]; wd = w * (.55 + .45 * ss(0, .3, t)) * (tip + (1 - tip) * (1 - np.clip((t - .35) / .65, 0, 1) ** 2.0)); h = th * (.6 + .4 * ss(0, .3, t)) * (1 - .65 * t ** 3); c = np.linspace(-1, 1, 5); G = P[:, None] + X[:, None] * (wd[:, None] * c / 2)[..., None] + Nn[:, None] * (h[:, None] * (1 - c ** 2 * 1.35))[..., None]; Q = M.org + G * M.k
            if back is not None: Q = back(Q, abs(a1) < 84)
            u0 = r.uniform(0, .75); V, F, UV = grid(Q, False, u0 + np.linspace(0, .22, 5), t); wt = bone(len(V), head=1.); zz = (Q[..., 2].ravel() - (M.cz - .13)) / .16; k = 1 - ss(0, 1, zz) if drop > .06 else 0 * zz; wt = wt * (1 - k[:, None]) + bone(len(V), chest=1.) * k[:, None]
            M.b.add(V, F, HAIR, np.clip(s.col * tone * np.repeat(.82 + .30 * t, 5)[:, None], 0, 1), wt, UV, 'hair', .38)
        s.L = []


def jit(r, a): return r.uniform(-a, a)


def hair(M, style, col, back=None, **o):
    h = Hair(M, col); r = h.r; L = h.lock; hl = lambda a: np.interp(abs(a), *HL); rng = lambda a, b, n: a + (b - a) * (np.arange(n) + .5) / n
    if style in ('short', 'side', 'crop', 'mash', 'center', 'two', 'spiky', 'thin'):                          # 男性の短い髪
        top = o.get('top', dict(short=.013, side=.013, crop=.007, mash=.017, center=.015, two=.016, spiky=.015, thin=.005)[style]); sd = o.get('sides', dict(short=.007, side=.005, crop=.003, mash=.012, center=.010, two=.004, spiky=.006, thin=.004)[style])
        h.cap(lambda a, t: (top + (sd - top) * ss(.45, .80, t)) * (1 - .82 * ss(.80, 1., t)) * .80, o.get('line'))
        for a in rng(-180, 180, 30):                                                 # 横と後ろ
            if abs(a) < 62: continue
            e = hl(a); L(a + jit(r, 5), 52 + jit(r, 8), a + jit(r, 6), e + 7 + jit(r, 3) - (10 if style in ('mash', 'center') and abs(a) > 100 else 0), .030, .003, top * .62, sd * .55 + .0015, n=6, tip=.35)
        if style in ('mash', 'center', 'two'):
            for a in rng(-172, 172, 26 if style != 'two' else 20):                          # つむじから広がる長めの束
                if abs(a) < 58: continue
                L(a * .7 + jit(r, 10), 82, a + jit(r, 5), (14 if style != 'two' else 32) + jit(r, 7) - (12 if abs(a) > 110 else 0), .032, .005, top * .8, top * .72, mid=.004, tip=.25, n=7)
        if style == 'mash':
            for a in rng(-62, 62, 14): L(a * .5 + jit(r, 6) + 8, 80, a + jit(r, 3), 17 + abs(a) * -.14 + jit(r, 3.5), .024, .0045, top * .9, .010, mid=.005, sway=jit(r, .05), n=8)
        elif style in ('center', 'two'):
            for a in rng(3, 64, 7):
                for q in (1, -1): L(q * a * .25, 66 - a * .1, q * (a * .8 + 24), 26 - a * .30 + jit(r, 4), .025, .0045, top * .9, .009, mid=.010, sway=q * .10, tip=.2, n=8)
        else:
            f = {'side': 1, 'thin': 1}.get(style, 0)
            for i, a in enumerate(rng(-66, 66, 15)):                                 # 前髪〜頭頂
                for lay in range(2 if style != 'thin' else 1):
                    e0 = 80 - lay * 14
                    if style == 'spiky': L(a * .8 + jit(r, 14), e0 - 10, a + jit(r, 12), 47 + lay * 9 + jit(r, 5), .021, .006, top * .7, top * 1.0, flick=.016 + jit(r, .006), tip=.08, n=6)
                    elif style == 'short': L(a * .6 + 25 + jit(r, 8), e0, a + jit(r, 8), 40 + jit(r, 6) + lay * 9 - 6 * (abs(a) < 45), .024, .005, top * .75, top * .8, mid=.003, sway=.10, tip=.15, n=7)
                    elif style == 'crop': L(a * .7 + jit(r, 8), e0, a + jit(r, 5), 45 + lay * 12 + jit(r, 3), .024, .003, top * .7, top * .75, n=5, tip=.3)
                    else: L(-38 + a * .35, 50 + lay * 12 + jit(r, 4), 45 + a * .75, 50 - lay * 8 - a * .10 + jit(r, 4), .026, .0045, .004, top * .75, mid=top * .45, sway=.16, tip=.3, n=7)
    elif style == 'bald':
        h.cap(lambda a, t: .0045 * ss(70, 95, a) + 0 * t - .003 * (a < 70), ((0, 60, 72, 80, 88, 96, 104, 116, 135, 160, 180), (86, 80, 30, -2, -8, 12, 14, -14, -34, -42, -44)))
        for lay in range(2):
            for a in rng(-180, 180, 30):
                if abs(a) > 74: L(a + jit(r, 4), 34 - lay * 14, a + jit(r, 5), hl(a) + 5 - lay * 2 + jit(r, 3), .028, .003, .003, .005, n=5, tip=.35)
    else:                                                                             # 女性
        vol_ = o.get('vol', .014); part = o.get('part', 12); ln = dict(bob=.030, long=.27, wave=.24, semi=.13, pony=0, bun=0, pixie=0, perm=.0, twin=0, half=.25)[style] if 'ln' not in o else o['ln']; tied = style in ('pony', 'bun', 'twin'); v = vol_ * (.55 if tied else 1)
        h.cap(lambda a, t: (v * .85) * (1 - .75 * ss(.80, 1., t)))
        if tied:
            T = {'pony': [(180, 14)], 'bun': [(180, 22)], 'twin': [(140, -22), (-140, -22)]}[style]
            for a in rng(-180, 180, 40):
                ta, te = T[0] if style != 'twin' else T[0 if a > 0 else 1]; e = hl(a); e = max(e, -30); L(a, e + 2 + (abs(a) < 40) * jit(r, 2), ta + jit(r, 7) if a > 0 or style == 'twin' else -ta - jit(r, 7), te + jit(r, 5), .028, .0032, .003, v + .002, mid=.006, n=7, tip=.6)
                if style != 'twin' and abs(a) < 120 and abs(a) > 5: L(np.sign(a) * (abs(a) * .5 + 5), 80 - abs(a) * .12, np.sign(a) * (150 + jit(r, 10)), te + 10 + jit(r, 5), .030, .0035, v * .8, v + .002, mid=.004, n=7, tip=.6)
        else:
            for lay in range(2):
                for a in rng(-180, 180, 26 if ln > .05 else 24):
                    if abs(a) < 52: continue
                    q = np.sign(a) if a else 1; low = -12 if abs(a) > 60 else 0; fl = o.get('flick', -.012); wv = .010 if style in ('wave', 'perm') else .002; d = ln * r.uniform(.86, 1.04) * (1 - .10 * lay) + (.0 if abs(a) > 100 else -.01) * (ln > .05)
                    if style == 'pixie': L(q * (abs(a) * .55 + part * .2), 82, a + jit(r, 6), hl(a) + 6 + lay * 16 + jit(r, 5), .028, .0045, v * .85, .007 + lay * .003, mid=.004, tip=.2, n=7)
                    elif style == 'perm': [L(a + jit(r, 9), 70 - 26 * j + jit(r, 6), a + jit(r, 16), 44 - 28 * j + jit(r, 6) - 8 * (abs(a) > 100), .032, .008, v * .8, v * 1.05, mid=.009, sway=jit(r, .25), tip=.35, n=6) for j in range(3 if lay == 0 else 1)]
                    else: L(q * (abs(a) * .62 + part * .2) + jit(r, 4), 80 - lay * 6, a + jit(r, 4), low - lay * 4, .036, .005, v * .85, v * (1.0 - .25 * lay) + .003, drop=d + (.05 if style in ('bob', 'semi') and abs(a) > 0 else .04), flick=fl * (1 + .4 * r.uniform()), side=wv * (1 if lay else -1), mid=.003, tip=.08 if ln > .1 else .30, n=11 if ln > .1 else 9)
        b = o.get('bang', 'full')
        if b in ('full', 'see'):
            for a in rng(-60, 60, 17 if b == 'full' else 13): L(a * .45 + jit(r, 3), 74, a + jit(r, 2.5), 15.5 - .045 * abs(a) + jit(r, 2.0 if b == 'full' else 4.), .021 if b == 'full' else .012, .004, v * .85, .010, mid=.005, sway=jit(r, .03), tip=.35 if b == 'full' else .1, n=8)
        elif b in ('side', 'part'):
            p0 = part if b == 'side' else 0
            for a in rng(0, 1, 8):
                for q in (1, -1): L(p0 + q * 4 * a, 60 + 16 * a, q * (50 + 24 * a) + p0 * .3, 14 - 26 * a + (10 if q * p0 > 0 else 0) + jit(r, 3), .028, .0045, .006, .010, drop=.03 + min(ln, .10) * .7 if not tied else .0, mid=.010, sway=q * .12, flick=.004, tip=.2, n=9)
        if style in ('pony', 'twin'):
            for (ta, te) in T:
                for i in range(12): L(ta + jit(r, 6), te + 4, ta + jit(r, 9) + (0 if style == 'pony' else np.sign(ta) * 4), te - 14 + jit(r, 5), .026, .008, .010, .030 if style == 'pony' else .012, drop=o.get('ln', .19) * r.uniform(.8, 1.05), flick=-.012 + jit(r, .012), side=jit(r, .008), tip=.05, n=10)
        if style == 'bun':
            c = h.F.cast(dirs(np.array((180.,)), np.array((26.,))), 0., False)[0] + np.array((0, -.022, .010))
            for i in range(9): a = np.linspace(0, math.tau, 9); t0 = i / 9 * math.pi; ax = np.array((math.cos(t0), .35 * math.sin(t0 * 2), math.sin(t0))); u_ = unit(np.cross(ax, (0, 1, .2))); w_ = np.cross(ax, u_); P = tube((c + .021 * (np.cos(a)[:, None] * u_ + np.sin(a)[:, None] * w_))[:-1], (.012, .009), 6, ax, True); V, F, UV = grid(np.concatenate((P, P[:1])), True); M.b.add(M.org + V * M.k, F, HAIR, np.clip(h.col * r.uniform(.8, 1.15), 0, 1), bone(len(V), head=1.), UV, 'hair', .4, flip=vol(V, F) < 0)
    h.flush(back)
