"""渋谷駅前の街。 背景の街ビルダー(city_kit.build_city)で街全体を作り、交差点・目印の建物・線路・首都高・看板・人・車を足す。
  blender --background --factory-startup --python shibuya_scene.py -- OUT day|night [samples] [view,view] [幅]
座標: 原点=スクランブル交差点の中心、X=東、Y=北、Z=上、m。 地面は平ら(実際の谷の高低差は入れていない)。 地図データ: © OpenStreetMap contributors(ODbL)"""
import bpy, bmesh, json, math, os, random, sys, time
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import city_kit as ck
import building_kit as bk
import real as rl, rooms, walk, people as ppl

ARG = sys.argv[sys.argv.index('--') + 1:]
OUT, MODE = os.path.abspath(ARG[0]), ARG[1]
SAMPLES = int(ARG[2]) if len(ARG) > 2 else 48
ONLY = [v for v in ARG[3].split(',') if v] if len(ARG) > 3 else []
WIDTH = int(ARG[4]) if len(ARG) > 4 else 1600
NIGHT = MODE == 'night'; HOUR = 20.0 if NIGHT else 14.0
os.makedirs(OUT, exist_ok=True); rl.NIGHT = NIGHT
ck.leaf_material = rl.leaf_material; ck.make_tree_protos = rl.tree_protos          # 木は葉のある形に差し替える
R = random.Random(20261224)
C = json.load(open(os.path.join(HERE, 'shibuya_city.json'), encoding='utf-8'))
BLD = {}
for b in C['buildings']:
    BLD.setdefault(b['id'], b)


def log(*a):
    try: import resource; g = '%.1fGB' % (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576)
    except ImportError: g = ''
    print('SHIBUYA', *a, g, flush=True)


# ---------------------------------------------------------------- 材質
MATS = {}


def mat(name, col=(.5, .5, .5), rough=.7, metal=0., emit=0., ecol=None):
    if name not in MATS:
        MATS[name] = ck.plain_mat('sb_' + name, col, rough, metal, ecol or col if emit else None, emit)
    return MATS[name]


def imat(name, file, day=0.25, night=1.3):
    """絵を貼る材質(看板・ビジョン)。夜は光る"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('sb_' + name); t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(os.path.join(HERE, 'tex', file), check_existing=True); t.image.pack()
    b = bk.principled(nt, **{'Roughness': .35, 'Emission Strength': night if NIGHT else day})
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); nt.links.new(t.outputs['Color'], b.inputs['Emission Color']); nt.links.new(b.outputs[0], out.inputs['Surface'])
    MATS[name] = m; return m


def styles():
    """外壁の様式。割り付け・窓の形・色は Google マップのストリートビューで見た実物に合わせた"""
    W, G = rl.wall, rl.glass; al = mat('alu', (.42, .43, .44), .38, .8); dk = mat('sash', (.045, .046, .05), .4, .6); wh = mat('sash_w', (.62, .63, .63), .45, .2)
    clear = G('clear', 1.6, 2.2); office = G('office', 3., 2.4, (.70, .80, .80), .16, .55, (3900, 5600), blind=.45); tower = G('tower', 2.4, 4., (.55, .72, .82), .42, .50, (3600, 5200), blind=.25); green = G('green', 3., 3., (.58, .74, .70), .26, .5); store = G('store', 3.6, 4., (.95, .97, .95), .05, .96, (3900, 6000), 1.5, 7., True, 0., .10)
    A = lambda wall, frame=dk, glass=clear, **k: dict(dict(wall=wall, frame=frame, glass=glass, bay=2.8, floor=3.6, win=(.2, .8, .27, .80), d=.16, bars=(1, 0), sill=.05), **k)
    r = dict(
        white=A(W('tile_white', (.66, .66, .62), 'tile'), al), grey=A(W('conc_grey', (.40, .41, .41)), dk, office, bay=3.4, win=(.06, .94, .28, .80), bars=(2, 0)), beige=A(W('tile_beige', (.52, .43, .32), 'tile'), dk, win=(.24, .76, .26, .78), d=.2),
        dark=A(W('panel_dark', (.07, .073, .078), 'panel', .4, .4), dk, green, bay=1.7, win=(.04, .96, .10, .90), bars=(0, 1), sill=0.), brick=A(W('brick', (.30, .145, .085), 'brick'), wh, office, bay=3.2, win=(0., 1., .34, .84), bars=(1, 0)), band=A(W('panel_white', (.64, .65, .65), 'panel', .5), al, office, bay=3., win=(0., 1., .36, .82), bars=(1, 0), d=.10, sill=.08),
        balcony=A(W('tile_grey', (.46, .46, .44), 'tile'), dk, clear, bay=5.6, floor=3.3, win=(.08, .92, .34, .93), d=1.1, bars=(3, 0), sill=.04), old=A(W('conc_old', (.36, .35, .33), 'conc', .85, 0., 1.8), al, clear, bay=2.2, win=(.08, .92, .32, .82), bars=(1, 1), d=.12), curtain=A(W('panel_steel', (.24, .26, .28), 'panel', .35, .6), al, green, bay=1.5, win=(.025, .975, .03, .97), d=.05, bars=(0, 1), sill=0.),
        q=A(W('q', (.50, .52, .53), 'panel', .35, .5), al, G('q', 1.5, 3., (.72, .78, .80), .30, .30, (3000, 4200), .7, 6., blind=.12), bay=1.5, floor=3., win=(.03, .97, .02, .98), d=.09, bars=(0, 0), sill=0.),
        silver=A(W('p109', (.68, .69, .71), 'panel', .36, .55, .7), al, p=0.), seibu=A(W('seibu', (.56, .56, .54), 'conc', .75, 0., 1.7), dk, clear, bay=1.75, floor=3.55, win=(.13, .87, .10, .90), d=.62, cham=.26, bars=(1, 0), sill=0.),
        magnet=A(W('magnet', (.70, .71, .71), 'panel', .42, .15, 1.2), dk, clear, bay=4.6, floor=4.4, win=(.14, .86, .44, .60), d=.35, bars=(3, 0), p=.30), ekimae=A(W('ekimae', (.74, .72, .69), 'conc', .7, 0., .8), mat('red', (.42, .035, .045), .5), clear, bay=2.5, floor=3.3, win=(.12, .88, .12, .88), d=.42, bars=(1, 1), sill=0., extra=[('x', .12, .88, .12, .40, -.24)], x=mat('red', (.42, .035, .045), .5)),
        sss=A(W('sss', (.34, .41, .46), 'panel', .3, .7), al, tower, bay=1.55, floor=4.4, win=(.02, .98, .015, .985), d=.05, bars=(0, 0), sill=0., fin=.16), hikarie=A(W('hikarie', (.60, .62, .63), 'panel', .4, .2), al, tower, bay=1.6, floor=4.3, win=(.03, .97, .26, .98), d=.10, bars=(0, 0), sill=0.),
        hotel=A(W('hotel', (.62, .61, .58), 'conc', .7, 0., .8), al, clear, bay=3.3, floor=3.3, win=(.27, .73, .25, .82), d=.55, extra=[('w', 0., .10, 0., 1., .55)]), cerulean=A(W('cerulean', (.43, .38, .33), 'panel', .6), dk, clear, bay=2.6, floor=3.5, win=(.18, .82, .22, .84), d=.22),
        shop=A(W('shopw', (.22, .22, .22), 'panel', .5), dk, store, bay=3.6, floor=4.8, win=(.04, .96, .03, .72), d=.35, bars=(1, 0), sill=0.), station=A(W('station', (.55, .56, .57), 'panel', .5, .2), al, green, bay=6., floor=5., win=(.05, .95, .45, .75), bars=(3, 0)))
    for k, u in {'white': 'mix', 'grey': 'office', 'beige': 'mix', 'dark': 'office', 'brick': 'food', 'band': 'office', 'balcony': 'hotel', 'old': 'mix', 'curtain': 'office', 'q': 'qfront', 'seibu': 'depart', 'magnet': 'depart', 'ekimae': 'mix', 'sss': 'office', 'hikarie': 'office', 'hotel': 'hotel', 'cerulean': 'hotel', 'shop': 'shop'}.items(): r[k]['use'] = u      # 窓の奥に並べる内装の業種
    r['magnet']['x'] = dk; r['ekimae']['frame'] = al; return r


F_ = {}


def fac(n):
    if not F_: F_.update(styles())
    return F_[n]


ROOF = lambda: rl.roofmat('roof', (.25, .24, .22))
CONC = lambda: rl.wall('conc', (.42, .42, .40), 'conc', .9)

# ---------------------------------------------------------------- 形をためる(材質ごとに1メッシュ)
ACC = rl.ACC


def quad(m, P, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    P, uv = [tuple(p) for p in P], [tuple(q) for q in uv]
    if len(P) == 3: P.append(P[2]); uv = uv[:3] + [uv[2]]
    if isinstance(m, dict): m = m['wall']
    rl.quads(m, [P], [uv[:4]])


def flat(m, poly, z):
    """水平な多角形(へこみがあってもよい)"""
    from mathutils.geometry import tessellate_polygon
    P = [Vector((p[0], p[1], 0)) for p in poly]
    for t in tessellate_polygon([P]):
        q = [P[i] for i in t]
        if (q[1] - q[0]).cross(q[2] - q[0]).z < 0: q = q[::-1]
        quad(m, [(p.x, p.y, z) for p in q], [(p.x, p.y) for p in q])


def ccw(P):
    P = [tuple(p[:2]) for p in P]; a = sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P)))
    return P if a > 0 else P[::-1]


def rounded(P, r=.07, n=4):
    """反時計回りの多角形の角を半径 r で丸める -> [(点, 外向き, 元の角の番号)]"""
    out = []; N = len(P)
    for i in range(N):
        a, p, b = (np.array(P[k % N], float) for k in (i - 1, i, i + 1)); u, v = p - a, b - p; lu, lv = np.hypot(*u), np.hypot(*v)
        if min(lu, lv) < 1e-6: continue
        u, v = u / lu, v / lv; nu, nv = np.array([u[1], -u[0]]), np.array([v[1], -v[0]]); m = nu + nv; m /= np.hypot(*m) + 1e-9
        if u @ v > .98 or min(lu, lv) < 4 * r: out.append((p, m, i)); continue
        for t in np.linspace(0, 1, n): q = nu * (1 - t) + nv * t; out.append(((1 - t) ** 2 * (p - u * r) + 2 * t * (1 - t) * p + t * t * (p + v * r), q / (np.hypot(*q) + 1e-9), i))
    return out


def prism(poly, z0, z1, wall, roof=None, v0=None, parapet=0.):
    """多角形を立ち上げる。縦の角と笠木は丸める。壁のUVは m 単位"""
    P = ccw(poly); CUR[:] = [P]; K = rounded(P); s = 0.; w = wall['wall'] if isinstance(wall, dict) else wall; N = len(P); mit = []
    for i in range(N):                                                        # 元の角ごとの内向きの留め
        a, p, b = (np.array(P[k % N], float) for k in (i - 1, i, i + 1)); u, v = (p - a) / (math.dist(a, p) + 1e-9), (b - p) / (math.dist(b, p) + 1e-9); m = np.array([-u[1], u[0]]) + np.array([-v[1], v[0]]); mit.append(m / max(m @ m / 2, .5))
    at = lambda k, o: K[k][0] - K[k][1] * o if o < .1 else np.array(P[K[k][2]], float) + mit[K[k][2]] * o
    for k in range(len(K)):
        k2 = (k + 1) % len(K); a, b = K[k][0], K[k2][0]; L = math.dist(a, b)
        if isinstance(wall, dict): relief(a, b, z0, z1, wall)
        else: quad(wall, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], [(s, z0), (s + L, z0), (s + L, z1), (s, z1)])
        if parapet:                                                          # 手すり壁: 外・笠木(角を落とす)・内
            t = z1 + parapet; cap = mat('cap', (.52, .53, .53), .45, .6)
            for m, pr in ((w, [(0, z1), (0, t - .1)]), (cap, [(0, t - .1), (-.035, t - .1), (-.035, t - .02), (-.015, t), (.265, t), (.285, t - .02), (.285, t - .1)]), (w, [(.28, t - .1), (.28, z1)])):
                for (o, h), (o2, h2) in zip(pr, pr[1:]): quad(m, [(*at(k, o), h), (*at(k2, o), h), (*at(k2, o2), h2), (*at(k, o2), h2)], [(s, h + o), (s + L, h + o), (s + L, h2 + o2), (s, h2 + o2)])
        s += L
    flat(roof or ROOF(), P, z1 + (.02 if z1 > 2 else 0))                      # 最上階の部屋の天井と同じ高さにしない


FOOT = []; CUR = []


def room_of(a, b, st):
    """この壁の奥に置く内装の情報。交差点から 230m より遠い建物は、計算で描く窓のまま"""
    P = np.array(CUR[0]); c = P.mean(0); L = math.dist(a, b)
    if 'use' not in st or L < 1.3 or math.hypot(*c) > 230: return None
    m = (np.array(a) + b) / 2; d = (np.array(b) - a) / L; i = np.array([-d[1], d[0]]); t = [40.]
    for p, q in zip(P, np.roll(P, -1, 0)):                                     # 向かいの壁までの距離
        e = q - p; k = i[0] * e[1] - i[1] * e[0]
        if abs(k) > 1e-9: w = p - m; x, y = (w[0] * e[1] - w[1] * e[0]) / k, (w[0] * i[1] - w[1] * i[0]) / k; t += [x] if x > .3 and 0 <= y <= 1 else []
    return dict(bid=int(abs(c[0] * 131 + c[1] * 17)), use=st['use'], depth=min(t), poly=P)


def relief(a, b, z0, z1, st):
    """隣の建物に向いた壁は窓なしにする"""
    if not FOOT:
        for r in C['buildings']:
            P = np.array(r['p'])
            if math.hypot(*P.mean(0)) < 420: FOOT.append((P, P.min(0), P.max(0), r['h']))
    m = np.mean([a, b], 0); L = max(math.dist(a, b), 1e-6); q = m + np.array([b[1] - a[1], a[0] - b[0]]) / L * 1.6
    i = 2 * m - q                                                             # 壁の内側の点。これも含む輪郭は自分自身なので除く
    hid = max([h for P, lo, hi, h in FOOT if (lo < q).all() and (q < hi).all() and ck.points_in_poly(P, q[:1], q[1:])[0] and not ck.points_in_poly(P, i[:1], i[1:])[0]], default=0) if z0 < 60 else 0
    if hid > z0 + 1: t = min(z1, hid); rl.relief(a, b, z0, t, dict(st, blank=True)); z0 = t
    rl.relief(a, b, z0, z1, dict(st, room=room_of(a, b, st)))


def bar(m, p, q, r=.12):
    """2点を結ぶ角材(鉄骨)"""
    p, q = np.array(p, float), np.array(q, float); d = q - p; d /= np.linalg.norm(d) + 1e-9; a = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)); a /= np.linalg.norm(a); b = np.cross(d, a); K = [a * r + b * r, -a * r + b * r, -a * r - b * r, a * r - b * r]
    for x, y in zip(K, K[1:] + K[:1]): quad(m, [p + x, p + y, q + y, q + x])


def box(m, c, u, sx, sy, z0, z1):
    """中心 c、向き u(単位)の箱。UVは面ごとに m 単位"""
    u = np.array(u, float); v = np.array([-u[1], u[0]]); c = np.array(c, float)
    P = [c - u * sx / 2 - v * sy / 2, c + u * sx / 2 - v * sy / 2, c + u * sx / 2 + v * sy / 2, c - u * sx / 2 + v * sy / 2]
    e = min(.03, .1 * min(sx, sy, z1 - z0)) if min(sx, sy, z1 - z0) > .2 else 0.
    if not e:
        for a, b in zip(P, P[1:] + P[:1]):
            L = float(np.hypot(*(b - a))); quad(m, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], [(0, z0), (L, z0), (L, z1), (0, z1)])
        quad(m, [(*p, z1) for p in P], [(0, 0)] * 4); quad(m, [(*p, z0) for p in P[::-1]], [(0, 0)] * 4); return
    S = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; I = [p - u * a * e - v * b * e for p, (a, b) in zip(P, S)]                 # 角を落とした箱
    for k in range(4):
        k2 = (k + 1) % 4; d = P[k2] - P[k]; L = float(np.hypot(*d)); d = d / L; o = np.array([d[1], -d[0]]); a, b = P[k] + d * e, P[k2] - d * e; c2 = P[k2] - o * e
        quad(m, [(*a, z0), (*b, z0), (*b, z1 - e), (*a, z1 - e)], [(0, z0), (L, z0), (L, z1), (0, z1)]); quad(m, [(*b, z0), (*c2, z0), (*c2, z1 - e), (*b, z1 - e)], [(L, z0), (L + e, z0), (L + e, z1), (L, z1)])
        quad(m, [(*a, z1 - e), (*b, z1 - e), (*I[k2], z1), (*I[k], z1)], [(0, z1), (L, z1), (L, z1 + e), (0, z1 + e)]); quad(m, [(*b, z1 - e), (*c2, z1 - e), (*I[k2], z1)], [(L, z1)] * 3)
    quad(m, [(*p, z1) for p in I], [(0, 0), (sx, 0), (sx, sy), (0, sy)]); quad(m, [(*p, z0) for p in P[::-1]], [(0, 0)] * 4)


def ngon(c, r, n=40): return [(c[0] + r * math.cos(i / n * math.tau), c[1] + r * math.sin(i / n * math.tau)) for i in range(n)]


def inset(poly, k):
    c, u, v, eu, ev = ck.obb(poly); r = ck.inscribed_rect(np.array(poly), c, u, v, eu, ev, 1.5)
    return ck.rect_poly(r[0], u, v, r[1] * k, r[2] * k).tolist()


def ribbon(m, line, w, z0, z1, off=0., side=None, zf=None):
    """折れ線に沿う帯(厚み z0〜z1)。 zf(点番号)=高さの加算"""
    P = np.array(line, float); t = np.gradient(P, axis=0); t /= np.hypot(*t.T)[:, None] + 1e-9; n = np.stack([-t[:, 1], t[:, 0]], 1); P = P + n * off
    L, Rr = P + n * w / 2, P - n * w / 2; s = 0.; h = zf or (lambda i: 0.)
    for i in range(len(P) - 1):
        d = math.dist(P[i], P[i + 1]); a, b = h(i), h(i + 1)
        if d < .01: continue
        quad(m, [(*Rr[i], z1 + a), (*Rr[i + 1], z1 + b), (*L[i + 1], z1 + b), (*L[i], z1 + a)], [(0, s), (0, s + d), (w, s + d), (w, s)])
        if z1 - z0 > .02:
            sm = side or m
            quad(sm, [(*L[i], z1 + a), (*L[i + 1], z1 + b), (*L[i + 1], z0 + b), (*L[i], z0 + a)], [(s, z1), (s + d, z1), (s + d, z0), (s, z0)])
            quad(sm, [(*Rr[i + 1], z1 + b), (*Rr[i], z1 + a), (*Rr[i], z0 + a), (*Rr[i + 1], z0 + b)], [(s + d, z1), (s, z1), (s, z0), (s + d, z0)])
            quad(sm, [(*L[i], z0 + a), (*L[i + 1], z0 + b), (*Rr[i + 1], z0 + b), (*Rr[i], z0 + a)])
        s += d


flush = rl.flush


# ---------------------------------------------------------------- 看板
def tile(sheet, i):
    nx, ny = {'v': (16, 1), 'h': (4, 6), 's': (3, 2)}[sheet]; x, y = i % nx, ny - 1 - i // nx % ny
    return [(x / nx, y / ny), ((x + 1) / nx, y / ny), ((x + 1) / nx, (y + 1) / ny), (x / nx, (y + 1) / ny)]


SM = {'v': lambda: imat('sign_v', 'sign_v.png', .08, 1.3), 'h': lambda: imat('sign_h', 'sign_h.png', .08, 1.2), 's': lambda: imat('screen', 'screen.png', .45, 2.0)}


def panel(sheet, i, a, b, z0, z1, out=.25, back=True):
    """壁の a→b(反時計回りの壁の向き)に、外へ out 離して絵を貼る"""
    a, b = np.array(a, float), np.array(b, float); d = (b - a) / math.dist(a, b); n = np.array([d[1], -d[0]]); A, B = a + n * out, b + n * out
    quad(SM[sheet](), [(*A, z0), (*B, z0), (*B, z1), (*A, z1)], tile(sheet, i))
    if back:
        m = mat('frame', (.06, .06, .065), .6, .3); e = .02; A2, B2 = a + n * .02, b + n * .02
        quad(m, [(*B2, z0), (*A2, z0), (*A2, z1), (*B2, z1)]); quad(m, [(*A, z1), (*B, z1), (*B2, z1), (*A2, z1)]); quad(m, [(*A2, z0), (*A, z0), (*A, z1), (*A2, z1)]); quad(m, [(*B, z0), (*B2, z0), (*B2, z1), (*B, z1)])


def vsign(i, p, d, n, z0, h, w=1.3):
    """袖看板: 壁の点 p から外向き n に張り出す(両面)"""
    p, d, n = (np.array(q, float) for q in (p, d, n)); a, b = p + n * .25, p + n * (.25 + w); t = d * .16
    for s, (x, y) in ((1, (b, a)), (-1, (a, b))):
        quad(SM['v'](), [(*(x + t * s), z0), (*(y + t * s), z0), (*(y + t * s), z0 + h), (*(x + t * s), z0 + h)], tile('v', i))
    m = mat('frame', (.06, .06, .065), .6, .3)
    quad(m, [(*(b - t), z0), (*(b + t), z0), (*(b + t), z0 + h), (*(b - t), z0 + h)]); quad(m, [(*(a - t), z0 + h), (*(b - t), z0 + h), (*(b + t), z0 + h), (*(a + t), z0 + h)])


def text(s, loc, size, facing, col, emit=0., depth=.25):
    """立体文字。 facing = 文字の面が向く向き(x,y)"""
    cu = bpy.data.curves.new(s, 'FONT'); cu.body = s; cu.size = size; cu.extrude = depth; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.offset = size * .012
    o = bpy.data.objects.new('txt_' + s, cu); bpy.context.scene.collection.objects.link(o); o.location = loc; o.rotation_euler = (math.pi / 2, 0, math.atan2(facing[0], -facing[1])); o.parent = ROOT
    cu.materials.append(mat('txt_%s' % (s + str(col)), col, .4, 0., emit if NIGHT else 0.)); return o


def roofstuff(poly, z, rr, k=1.):
    """屋上: 塔屋・室外機の列・ダクト・配管・水槽・受変電設備・手すり(空撮とストリートビューで見えるもの)"""
    P = np.array(poly); c, u, v, eu, ev = ck.obb(poly); ac = rl.wall('ac', (.60, .61, .59), 'conc', .55, .1, 1.3); fan = mat('fan', (.03, .03, .032), .6); duct = mat('duct', (.50, .51, .52), .35, .8); pipe = mat('pipe', (.38, .37, .35), .6); st = mat('steel', (.3, .31, .32), .5, .6)
    r = ck.inscribed_rect(P, c, u, v, eu, ev, max(.8, min(eu, ev) / 10))
    if r is None or min(r[1:]) < 5: return
    c, eu, ev = r; at = lambda x, y: c + u * eu * x + v * ev * y; g = u @ np.array([[0, 1], [-1, 0]])
    pw, pd, px, py = min(7, eu * .35), min(6, ev * .4), rr.uniform(-.25, .25), rr.uniform(-.2, .2); ph = rr.uniform(2.8, 5); box(rl.wall('conc_grey', (.40, .41, .41)) if rr.random() < .5 else CONC(), at(px, py), u, pw, pd, z, z + ph); box(mat('sash', (.045, .046, .05), .4, .6), at(px, py) - v * (pd / 2 + .01), u, .9, .06, z + .1, z + 2.1)
    if rr.random() < .6: rl_tank(at(px, py), z + ph, rr)
    n = 0
    for _ in range(int(min(18, 3 + eu * ev / 70) * k)):                       # 室外機は列でまとまって並ぶ
        o = at(rr.uniform(-.42, .3), rr.uniform(-.44, .44)); w, dp, h = rr.choice([(.95, .78, 1.65), (1.25, .78, 1.65), (.9, .35, .8), (1.9, 1.9, 2.2)]); m = rr.randint(2, 7)
        for j in range(m):
            q = o + u * j * (w + .14); l = (q - c); 
            if abs(l @ u) > eu / 2 - .8 or abs(l @ v) > ev / 2 - .8 or (abs((q - at(px, py)) @ u) < pw / 2 + 1 and abs((q - at(px, py)) @ v) < pd / 2 + 1): continue
            box(ac, q, u, w, dp, z + .25, z + .25 + h); box(st, q, u, w, dp * .8, z, z + .25)
            for t in ((-.24, .24) if w > 1.2 else (0,)): quad_disc(fan, q + u * w * t, min(w * .42 if w < 1.2 else w * .21, dp * .42), z + .27 + h)
        n += 1
    for _ in range(int(2 * k)):                                               # ダクトと配管
        a = at(rr.uniform(-.45, 0), rr.uniform(-.45, .45)); L = rr.uniform(.2, .45) * eu; box(duct, a + u * L / 2, u, L, .55, z + .45, z + 1.); box(duct, a, u, .55, .55, z, z + 1.8)
        a = at(-.46, rr.uniform(-.45, .45))
        for j in range(4): box(pipe, a + u * eu * .4 + v * j * .16, u, eu * .75, .07, z + .18, z + .25)
    if rr.random() < .5: q = at(rr.choice((-.38, .38)), rr.choice((-.36, .36))); box(rl.wall('cubicle', (.50, .50, .44), 'panel', .5), q, u, 2.6, 1.8, z + .1, z + 2.3)
    if rr.random() < .5:
        q = at(rr.uniform(-.4, .4), rr.uniform(-.4, .4)); bar(st, (*q, z), (*q, z + rr.uniform(5, 11)), .05)
        for j in range(3): bar(st, (*(q - u * .5), z + 4 + j * .6), (*(q + u * .5), z + 4 + j * .6), .02)
    Q = ck.rect_poly(c, u, v, eu * .96, ev * .96); 
    for a, b in zip(Q, np.roll(Q, -1, 0)):                                    # 手すり
        for h in (1.25, 1.75): bar(st, (*a, z + h), (*b, z + h), .025)
        for t in np.arange(0, 1, 2.2 / max(3, math.dist(a, b))): q = a + (b - a) * t; bar(st, (*q, z), (*q, z + 1.75), .025)


def quad_disc(m, c, r, z):
    p = [(c[0] + r * math.cos(i / 8 * math.tau), c[1] + r * math.sin(i / 8 * math.tau), z) for i in range(8)]
    for i in (0, 2, 4): quad(m, [p[0], p[i + 1], p[i + 2], p[(i + 3) % 8]] if i < 4 else [p[0], p[5], p[6], p[7]])


def rl_tank(c, z, rr):
    w = rl.wall('frp', (.60, .58, .50), 'panel', .5); box(mat('steel', (.3, .31, .32), .5, .6), c, (1, 0), 2.2, 2.2, z, z + .7); box(w, c, (1, 0), 2., 2., z + .7, z + 2.7)


# ---------------------------------------------------------------- 手で形を合わせる建物
HAND = {}


def B(i): return BLD[i]['p'], BLD[i]['h']


def landmarks():
    rr = random.Random(5)
    # 109: 銀のパネルの三角の建物と円筒
    P, h = B(55895868); prism(P, 4.8, h, fac('silver'), parapet=1.); prism(P, 0, 4.8, fac('shop')); c = (-137.0, 5.6)
    prism(ngon(c, 6.9), 4.8, 46.5, fac('silver'), parapet=1.4); prism(ngon(c, 6.7), 0, 4.8, fac('shop'))
    a = math.radians(-8)
    text('109', (c[0] + 7.1 * math.cos(a), c[1] + 7.1 * math.sin(a), 41), 7.2, (math.cos(a), math.sin(a)), (.85, .02, .22), 2.2); text('SHIBUYA', (c[0] + 7.1 * math.cos(a), c[1] + 7.1 * math.sin(a), 36.6), 2., (math.cos(a), math.sin(a)), (.85, .02, .22), 2.2)
    for k, ang in ((0, -36), (2, 24)):                                        # 円筒に沿う縦長の広告
        q = [(c[0] + 7.1 * math.cos(math.radians(ang + t)), c[1] + 7.1 * math.sin(math.radians(ang + t))) for t in (-18, 18)]; panel('s', k, *q, 15, 31, .5)
    panel('s', 1, (-177.31, -14.45), (-157, -8), 12, 24)
    # QFRONT: ガラスの曲面と大型ビジョン
    P, h = B(136691386); prism(P, 5, h - 6, fac('q'), parapet=5.5); prism(P, 0, 5, fac('shop')); Q = ccw(P)
    for i, (a, b) in enumerate(zip(Q, Q[1:] + Q[:1])):
        n_ = np.array([b[1] - a[1], a[0] - b[0]]) / math.dist(a, b)
        if n_ @ (.1, -1) > .8 and -23 < min(a[0], b[0]): SCR.append((a, b))
    for a, b in SCR: ACC_SCREEN(a, b, 13, 33)
    text('QFRONT', (-9, 30.4 - .8, 41.5), 3.6, (.15, -1), (.95, .95, .95), 1.6)
    st = mat('truss', (.62, .63, .64), .4, .5); E = [(*p, h - .6) for p in Q if p[1] < 46]; ap = (-17., 44., h + 9.)       # 屋上の鉄骨トラス(正面へ下る三角の骨組み)
    E = sorted(E); top = [(ap[0] + (x - ap[0]) * .35, 47.5, h + 6.5) for x, *_ in E]
    for a, b, t, t2 in zip(E, E[1:], top, top[1:]): bar(st, a, t, .16); bar(st, t, b, .11); bar(st, t, t2, .16); bar(st, a, b, .16); bar(st, np.add(a, t) / 2, np.add(b, t2) / 2, .09)
    for t in top: bar(st, t, (t[0], 50., h - 5), .12)
    # 渋谷駅前ビル: 赤い窓枠の壁と、角を回り込む屋上の大看板
    P, h = B(60739635); prism(P, 4.6, h, fac('ekimae'), parapet=1.); prism(P, 0, 4.6, fac('shop')); Q = ccw(P)
    seq = [((-47.23, -54.25), (-40.84, -21.99)), ((-42.98, -19.41), (-50.88, -9.91))]
    panel('s', 5, *seq[0], h + 1.2, h + 15.5, .9); panel('s', 2, *seq[1], h + 1.2, h + 15.5, .9); panel('h', 0, (-45.6, -46), (-44.2, -39), 27, 31); panel('h', 16, (-46.6, -51), (-45.8, -47), 27, 31)
    for k in range(5): panel('h', 3 + k * 4, (-43.6, -18.6), (-50.4, -10.5), 9 + k * 4.4, 12.6 + k * 4.4)
    for q in (.1, .5, .9):
        p = np.array(seq[0][0]) * (1 - q) + np.array(seq[0][1]) * q; box(mat('steel', (.3, .31, .32), .5, .6), p + (-3, .6), (1, 0), .4, .4, h, h + 14)
    roofstuff(P, h, rr)
    # MAGNET: 白い長い壁、交差点側は黒いガラス
    P, h = B(116806281); prism(P, 4.6, h, fac('magnet'), parapet=1.2); prism(P, 0, 4.6, fac('shop')); roofstuff(P, h, rr, 2.)
    panel('h', 10, (21.06, 19.59), (28.11, 10.4), 5, 8); quad(mat('blackglass', (.015, .017, .02), .08, .6), [(20.9, 19.4, 8), (27.95, 10.2, 8), (27.95, 10.2, h), (20.9, 19.4, h)])
    text('MAGNET', (24.4, 14.9, 29.5), 1.9, (-.79, -.61), (.95, .95, .95), 1.6); text('by SHIBUYA109', (24.4, 14.9, 27.6), .75, (-.79, -.61), (.95, .95, .95), 1.6)
    panel('s', 4, (28.11, 10.4), (36.5, 9.95), h - 1, h + 8, .4)
    for k in range(6): panel('h', 1 + k * 3, (28.6, 10.35), (34.5, 10.05), 6 + k * 4.4, 9 + k * 4.4)
    # 大盛堂書店の三角の街区(センター街の入口)
    P, h = B(136690966); tip = [(-49.5, 42.), (-37, 29.2), (-43, 23.4), (-56, 22.)]
    prism(P, 4.5, 24, fac('white'), parapet=1.); prism(P, 0, 4.5, fac('shop')); prism(ngon((-42.4, 28.6), 4.9), 4.5, 30, fac('dark'), parapet=.8)
    q = lambda r, a: (-42.4 + r * math.cos(math.radians(a)), 28.6 + r * math.sin(math.radians(a)))
    for k in range(3):
        for j, z in ((1, 16), (3, 9)): panel('s', (j + k) % 6, q(5.2, -78 + k * 36), q(5.2, -42 + k * 36), z, z + 5.5, .2)
        panel('s', 3, q(5.4, -40), q(5.4, 10), 31, 40, .3)
    x = np.linspace(0, 1, 5); a, b = np.array((-71.3, 20.4)), np.array((-47, 23.))
    for k in range(4):
        p0, p1 = a + (b - a) * (x[k] + .02), a + (b - a) * (x[k + 1] - .02); panel('s' if k % 2 else 'h', 7 * k + 4, p0, p1, 17, 23.5)
        for j in range(3): panel('h', 5 * k + 7 * j + 2, p0, p1, 5 + j * 4, 7.4 + j * 4)
        vsign(3 * k + 1, p1, (b - a) / math.dist(a, b), (.107, -.994), 6, 12)
    # 西武 A館・B館(2026-09-30 閉店。建物は残る)
    for i, s in ((55896465, 1), (136692137, 0)):
        P, h = B(i); prism(P, 5, h, fac('seibu'), parapet=1.4); prism(P, 0, 5, fac('shop')); roofstuff(P, h, rr, 2.)
    prism([(-8, 78), (5, 74.5), (8.4, 88), (-5, 91)], 30, 43, fac('silver'))
    for cx_, cy_ in ((-9.5, 108.6), (-26, 111.6)):                               # A館とB館をつなぐ渡り廊下(3段)
        for z0, z1 in ((11., 13.6), (17., 19.6), (29., 32.)): box(rl.wall('seibu', (.56, .56, .54)), (cx_, cy_), (.18, .98), 19., 4.6, z0, z1); box(mat('blackglass', (.015, .017, .02), .08, .6), (cx_, cy_), (.18, .98), 18.9, 4.64, z0 + .9, z1 - .5)
    for sx, sy in ((8.6, 82.), (13., 121.)): text('SEIBU', (sx + 1.2, sy, 22.), 2.4, (.97, -.23), (.05, .12, .45), 3.)
    flat(mat('green_roof', (.10, .26, .16), .9), [(-40, 82), (-14, 72), (-9, 90), (-34, 97)], 30.06)
    # 渋東シネタワー、第一勧銀共同ビル など: 看板つきの箱
    for i, f in ((136587834, 'grey'), (114755219, 'band'), (116710254, 'white'), (136691389, 'grey'), (155807221, 'white')):
        P, h = B(i); prism(P, 4.5, h, fac(f), parapet=1.); prism(P, 0, 4.5, fac('shop')); roofstuff(P, h, rr)
    prism([(-93, 38), (-85, 37.2), (-84, 47.4), (-92, 48.2)], 37.8, 59, fac('white')); panel('s', 0, (-85, 37.2), (-84, 47.4), 47, 58); panel('s', 2, (-93, 38), (-85, 37.2), 47, 58)
    # 渋谷スクランブルスクエア: 角を落としたガラスの塔と展望デッキ
    P, h = B(617560918); prism(P, 0, 58, fac('sss'), parapet=1.); T = inset(P, .96); cx = np.mean(T, 0)
    prism(T, 58, 196, fac('sss'), v0=0); TT = [tuple(cx + (np.array(p) - cx) * .97) for p in T]; prism(TT, 196, h - 3, fac('curtain'), v0=0, parapet=3.); flat(mat('deck', (.20, .30, .16), .9), TT, h - 2.95)
    box(mat('ac', (.55, .56, .56), .6, .2), cx, ck.obb(P)[1], 16, 12, h - 3, h + 1)
    e = max(zip(T, T[1:] + T[:1]), key=lambda s: (s[0][1] + s[1][1]) / 2 - .3 * (s[0][0] + s[1][0]) / 2); m_ = np.mean(e, 0); d = np.subtract(e[1], e[0]); d = d / np.hypot(*d); n = np.array([d[1], -d[0]])
    text('SHIBUYA SCRAMBLE SQUARE', (*(m_ + n * .4), 52), 2.6, n, (.9, .9, .9), 5.)
    # ヒカリエ: ずらして積んだ箱
    P, h = B(204091879); T = C['parts']['521569267']; prism(P, 0, 34, fac('hikarie'), parapet=1.); c0, u, v, eu, ev = ck.obb(T)
    prism(ck.rect_poly(c0 + u * 4, u, v, eu * .96, ev * .9), 34, 76, fac('band'), v0=0); prism(ck.rect_poly(c0 + u * 2, u, v, eu * .86, ev * .74), 76, h, fac('hikarie'), v0=0, parapet=2.)
    text('Hikarie', (228, -52, 31), 5, (-.95, -.3), (.95, .95, .95), 1.6)
    # マークシティ、セルリアンタワー、フクラス、ストリーム、サクラステージ、パルコ
    for i, part, low, f in ((87250190, '521569271', 24, 'hotel'), (54500467, '521569274', 24, 'curtain'), (55441040, '521569269', 26, 'cerulean')):
        P, h = B(i); prism(P, 0, low, fac('band'), parapet=1.); prism(C['parts'][part], low, h, fac(f), v0=0, parapet=1.5); roofstuff(C['parts'][part], h, rr)
    for i, low, f, k in ((55588118, 34, 'curtain', .93), (521438304, 36, 'sss', .95), (1200029947, 30, 'sss', .93), (1200029949, 28, 'hotel', .95), (1238520570, 26, 'curtain', .8), (451564412, 45, 'white', .82), (1031373713, 24, 'curtain', .95)):
        P, h = B(i); prism(P, 0, low, fac('hikarie' if f != 'white' else 'grey'), parapet=1.); T = inset(P, k); prism(T, low, h, fac(f), v0=0, parapet=1.5); roofstuff(T, h, rr)
        lamp_red.extend((*p, h + 2.) for p in T)
    for i in (617560918, 204091879):
        lamp_red.extend((*p, B(i)[1] + .8) for p in (TT if i == 617560918 else ck.rect_poly(c0 + u * 2, u, v, eu * .86, ev * .74)))
    # 駅まわり: 高い所にある建物(下を道が通る)
    P, h = B(355250634); prism(P, 6.5, h, fac('station'), CONC()); flat(CONC(), P, 6.5)
    P, h = B(1333409445); prism(P, 5.4, 6.4, CONC(), rl.ground('pave', 'concrete', (.40, .35, .31), .3, .82, (.22, .11, .006)))
    for q in ck.obb(P)[:1]:
        for k in range(-2, 3): box(CONC(), q + np.array([k * 9., k * 2.]), (1, 0), 1.2, 1.2, 0, 5.4)
    done = {55895868, 136691386, 60739635, 116806281, 136690966, 55896465, 136692137, 136587834, 114755219, 116710254, 136691389, 155807221, 617560918, 204091879, 87250190, 54500467, 55441040, 55588118, 521438304, 1200029947, 1200029949, 1238520570, 451564412, 1031373713, 355250634, 1333409445}
    # JR渋谷駅の駅舎(線路の上)
    for i in (904652357,):
        P, h = B(i); prism(P, 0, 5.6, fac('station')); prism(P, 10.5, 13.5, fac('station'), rl.wall('roof_w', (.34, .36, .37), 'panel', .45, .4, 1.4)); flat(rl.wall('roof_w', (.34, .36, .37), 'panel', .45, .4, 1.4), P, 10.5); done.add(i)
    # 銀座線渋谷駅のM字の白い屋根
    P, h = B(610356690) if 610356690 in BLD else (None, 0)
    if P:
        c, u, v, eu, ev = ck.obb(P); done.add(610356690); wm = mat('ginza', (.86, .87, .88), .35, .1); prism(ck.rect_poly(c, u, v, eu, ev * .9), 8.8, 10., CONC())
        for k in np.arange(-eu / 2, eu / 2, 2.6):
            pts = [(s * ev * .5, 10 + 6.5 * math.cos(s * math.pi / 2) ** .6) for s in np.linspace(-1, 1, 15)]
            for (a, za), (b, zb) in zip(pts, pts[1:]):
                p = [c + u * k + v * a, c + u * (k + 1.1) + v * a, c + u * (k + 1.1) + v * b, c + u * k + v * b]; quad(wm, [(*p[0], za), (*p[1], za), (*p[2], zb), (*p[3], zb)]); quad(mat('glassroof', (.45, .55, .6), .08, .5), [(*(q + u * 1.1), z - .15) for q, z in zip(p, (za, za, zb, zb))][:4])
        for k in np.arange(-eu / 2 + 4, eu / 2, 14): box(CONC(), c + u * k, u, 2, ev * .5, 0, 8.8)
    # 交差点から近い残りの建物: 地図の輪郭どおりに立ち上げる(角度のついた敷地が多く、長方形では隙間があく)
    keys = ['white', 'grey', 'beige', 'dark', 'brick', 'band', 'balcony', 'old', 'curtain', 'white', 'balcony']
    for b in C['buildings']:
        m = np.mean(b['p'], 0)
        if b['id'] in done or not math.hypot(*(m - (-20, 20))) < 150: continue
        done.add(b['id']); r2 = random.Random(b['id']); f = r2.choice(keys); F = fac(f); F = dict(F, bay=F['bay'] * r2.uniform(.85, 1.2), floor=r2.uniform(3.25, 4.))
        if b['h'] > 7: prism(b['p'], 4.2, b['h'], F, parapet=.9); prism(b['p'], 0, 4.2, fac('shop')); roofstuff(b['p'], b['h'], r2)
        else: prism(b['p'], 0, b['h'], fac('shop' if b['h'] > 3 else 'station'), rl.wall('roof_w', (.34, .36, .37), 'panel', .45, .4, 1.4))
    return done


SCR = []; lamp_red = []


def ACC_SCREEN(a, b, z0, z1):
    """QFRONT のビジョン: 曲面を1枚の絵としてつなぐ"""
    tot = sum(math.dist(*s) for s in SCR); i = SCR.index((a, b)); s0 = sum(math.dist(*s) for s in SCR[:i]) / tot; s1 = s0 + math.dist(a, b) / tot
    n = np.array([b[1] - a[1], a[0] - b[0]]) / math.dist(a, b) * .3; t = tile('s', 5); x0, x1 = t[0][0], t[1][0]; y0, y1 = t[0][1], t[2][1]; u0, u1 = x0 + (x1 - x0) * s0, x0 + (x1 - x0) * s1
    quad(SM['s'](), [(a[0] + n[0], a[1] + n[1], z0), (b[0] + n[0], b[1] + n[1], z0), (b[0] + n[0], b[1] + n[1], z1), (a[0] + n[0], a[1] + n[1], z1)], [(u0, y0), (u1, y0), (u1, y1), (u0, y1)])


# ---------------------------------------------------------------- 交差点・広場
J109 = (-101., 5., 31.)                  # 109前の交差点も同じ(中心と半径)
in_zone = lambda x, y: ZONE[0] < x < ZONE[1] and ZONE[2] < y < ZONE[3] or math.hypot(x - J109[0], y - J109[1]) < J109[2]
ZONE = (-78., 50., -66., 74.)            # この四角の中は、道路を街ビルダーに作らせず、下の形で作る
SIDEWALK = {
    'nw': [(-78, 15.5), (-50, 14.8), (-29, 11.6), (-14, 11), (-8.6, 13), (-1, 18.6), (6, 44), (12, 74), (-78, 74)],
    'ne': [(15, 16.4), (17, 8.5), (21.4, 4), (50, 2.6), (50, 74), (27.4, 74), (22, 45)],
    'se': [(5.6, -20.6), (9.8, -14), (18.6, -12.6), (52, -14), (60, -72), (2, -72), (-5.5, -60), (2.4, -41)],
    'sw': [(-31.5, -6), (-24, -13), (-26, -20), (-29.8, -31), (-37.5, -58), (-38, -66), (-78, -66), (-78, -1.8), (-50, -2.2)],
    'mid': [(-17, -27), (-8, -27), (-4.6, -33), (-9, -45), (-17, -61), (-26, -61), (-23, -45)],
}
CROSS = [((-28.6, 10.6), (-31.8, -4.6), 6.), ((.8, 18), (14.6, 15.2), 7.), ((18.4, -11.8), (20.9, 3.4), 6.), ((-22.6, -15.), (4.8, -20.8), 6.), ((8.8, -12.6), (-7.2, 12.), 9.)]


def zebra(a, b, w, z=.022):
    """横断歩道: 歩く向き a→b に、幅45cmの白線を45cmおき"""
    a, b = np.array(a, float), np.array(b, float); L = math.dist(a, b); d = (b - a) / L; n = np.array([-d[1], d[0]]); m = rl.paint('white')
    for s in np.arange(.2, L - .45, .9):
        p, q = a + d * s, a + d * (s + .45); quad(m, [(*(p - n * w / 2), z), (*(q - n * w / 2), z), (*(q + n * w / 2), z), (*(p + n * w / 2), z)])


def seg(p, a, b):
    """点と線分の距離"""
    p, a, b = (np.array(x, float) for x in (p, a, b)); t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); return float(np.hypot(*(p - a - (b - a) * t)))


def signal(p, f, n):
    """信号柱: p=柱, f=灯器の向き"""
    m = mat('pole', (.10, .085, .07), .45, .5); bk_ = mat('sigbox', (.05, .05, .052), .5); bar(m, (*p, .1), (*p, 6.2), .062); q = p - n * 3.4; bar(m, (*p, 5.9), (*q, 5.9), .042); f = np.array(f); u = np.array([-f[1], f[0]]); gr = mat('sig_g', (.02, .7, .45), .3, 0, 5.); rd = mat('sig_r', (.8, .04, .03), .3, 0, 5.); off = mat('sig_off', (.06, .05, .03), .3)
    box(bk_, q, u, 1.15, .22, 5.35, 5.72); box(bk_, p + f * .18, u, .34, .2, 2.5, 3.2)
    for k, c in ((-.36, rd), (0, off), (.36, off)): o = q + f * .115 + u * k; quad(c, [(*(o - u * .13), 5.40), (*(o + u * .13), 5.40), (*(o + u * .13), 5.67), (*(o - u * .13), 5.67)])
    o = p + f * .285; quad(gr, [(*(o - u * .11), 2.56), (*(o + u * .11), 2.56), (*(o + u * .11), 2.80), (*(o - u * .11), 2.80)]); quad(off, [(*(o - u * .11), 2.9), (*(o + u * .11), 2.9), (*(o + u * .11), 3.14), (*(o - u * .11), 3.14)])


def ground():
    x0, x1, y0, y1 = ZONE; asp = rl.ground('asphalt', 'asphalt', (.060, .060, .063), .28, .84, patch=.28); pave = rl.ground('pave', 'concrete', (.40, .35, .31), .3, .82, (.22, .11, .006))
    plaza = rl.ground('plaza', 'concrete', (.40, .24, .19), .3, .82, (.3, .3, .006)); flat(asp, [(x0 - 8, y0 - 6), (x1 + 6, y0 - 6), (x1 + 6, y1 + 2), (x0 - 8, y1 + 2)], .012)
    flat(asp, ngon(J109[:2], J109[2] + 5, 48), .011)
    for r in C['buildings']:                                                   # 109前の歩道: 建物の輪郭を外へ 3.2m 広げる(車道にはかけない)
        Q = np.array(ccw(r['p'])); m = Q.mean(0)
        if min(math.hypot(x - J109[0], y - J109[1]) for x, y in ck.resample(np.vstack([Q, Q[:1]]), 2.)) > J109[2] - 2: continue
        d = np.roll(Q, -1, 0) - Q; d /= np.hypot(*d.T)[:, None] + 1e-9; nn = np.stack([d[:, 1], -d[:, 0]], 1); mi = nn + np.roll(nn, 1, 0); mi /= np.maximum((mi ** 2).sum(1) / 2, .5)[:, None]; prism((Q + mi * 3.2).tolist(), 0, .125 + r['id'] % 97 * .0002, CONC(), pave)      # 重なる歩道どうしの高さをずらす
    for k, P in SIDEWALK.items():
        prism(P, 0, .15, CONC(), plaza if k == 'se' else pave)
        Q = ccw(P); ty = rl.ground('tactile', 'concrete', (.74, .50, .06), .3, .8, (.3, .3, .02))                  # 縁石ぞいの点字ブロック
        for i, (a, b) in enumerate(zip(Q, Q[1:] + Q[:1])):
            if min(abs(a[0] - b[0]), abs(a[1] - b[1])) < .3 and math.dist(a, b) > 40: continue
            a, b = np.array(a), np.array(b); d = (b - a) / math.dist(a, b); n = np.array([-d[1], d[0]]); z = .156 + i % 5 * .0008; quad(ty, [(*(a + n * .9), z), (*(b + n * .9), z), (*(b + n * 1.2), z), (*(a + n * 1.2), z)])      # 角で重なるので高さをずらす
    for a, b, w in CROSS: zebra(a, b, w)
    far = mat('farground', (.16, .16, .155), .95); flat(far, ngon((0, 0), 30000, 64), -.35); flat(asp, ngon((0, 0), 1160, 64), -.03)          # 道路の継ぎ目から下が見えないようにする
    hole = mat('manhole', (.10, .095, .09), .5, .7); rr = random.Random(11)
    for _ in range(26): quad_disc(hole, (rr.uniform(-60, 40), rr.uniform(-12, 10)), .33, .0225)
    for a, b, w in CROSS:                                                      # 信号機(歩行者用と車用)
        a, b = np.array(a), np.array(b); d = (b - a) / math.dist(a, b); n = np.array([-d[1], d[0]])
        for p, q in ((a, -d), (b, d)):
            if 3 < math.dist(p, VIEWS['street'][0][:2]) < 21: continue          # 街角の画の正面をふさぐ柱は省く
            signal(p + q * 1.3 + n * (w / 2 + .8), -q, n)
    for k in ('nw', 'ne', 'sw'):                                               # 車道ぎわの防護柵
        Q = ccw(SIDEWALK[k])
        for a, b in zip(Q, Q[1:] + Q[:1]):
            a, b = np.array(a), np.array(b); L = math.dist(a, b); d = (b - a) / L; n = np.array([-d[1], d[0]]); pm = mat('fence', (.32, .30, .27), .45, .5)
            for s in np.arange(0, L - 2, 2.):
                p, q = a + d * s + n * .4, a + d * (s + 2) + n * .4; m = (p + q) / 2
                if not (ZONE[0] + 4 < m[0] < ZONE[1] - 4 and ZONE[2] + 4 < m[1] < ZONE[3] - 4) or any(seg(m, *x[:2]) < x[2] / 2 + 3 for x in CROSS): continue
                bar(pm, (*p, .15), (*p, .95), .045)
                for h in (.45, .88): bar(pm, (*p, h), (*q, h), .03)
    p = rl.paint('white')                                      # 停止線
    for a, b in (((-34.6, 5.5), (-33.2, 12)), ((2.4, 24), (8.6, 22.8)), ((25, -5), (24.2, -12)), ((-26, -24.6), (-19.5, -26.6))):
        d = np.subtract(b, a) / math.dist(a, b); n = np.array([-d[1], d[0]]) * .22; quad(p, [(*(np.array(a) - n), .022), (*(np.array(b) - n), .022), (*(np.array(b) + n), .022), (*(np.array(a) + n), .022)])
    red = rl.paint('buslane', (.30, .075, .055), .50); flat(red, [(-34, 6.2), (-46, 7.8), (-46, 10.8), (-34, 9.4)], .018)
    for r in C['crossings']:                                                   # 街の他の横断歩道
        P = r['p']; a, b = P[0], P[-1]; m = np.mean([a, b], 0)
        if x0 < m[0] < x1 and y0 < m[1] < y1 or math.hypot(*m) > 520 or not 4 < math.dist(a, b) < 30: continue
        zebra(a, b, 4., .06)
    # 地下鉄の出入口・ハチ公・植え込み
    for i in (0,):
        box(CONC(), (3.2, -47), (1, 0), 1.6, 1.2, .15, 1.75); br = mat('bronze', (.10, .075, .05), .45, .8)
        for c, r, z in (((3.2, -47.1), .34, 2.15), ((3.2, -46.8), .26, 2.55), ((3.2, -46.62), .13, 2.5)): blob(br, c, r, z)
        for dx in (-.13, .13): box(br, (3.2 + dx, -46.75), (1, 0), .12, .12, 1.75, 2.2); box(br, (3.2 + dx, -46.85), (1, 0), .1, .06, 2.72, 2.95)
    for c, s in (((-55, -5.5), (9, 1.6)), ((34, -40), (0, 0))):
        if s[0]: box(CONC(), c, (1, 0), *s, .15, .6); box(mat('hedge', (.05, .11, .03), .9), c, (1, 0), s[0] - .4, s[1] - .4, .6, 1.1)


def blob(m, c, r, z, n=10):
    for i in range(n):
        for j in range(n // 2):
            f = lambda i, j: (c[0] + r * math.sin(j / (n // 2) * math.pi) * math.cos(i / n * math.tau), c[1] + r * math.sin(j / (n // 2) * math.pi) * math.sin(i / n * math.tau), z - r * math.cos(j / (n // 2) * math.pi))
            quad(m, [f(i, j), f(i + 1, j), f(i + 1, j + 1), f(i, j + 1)])


# ---------------------------------------------------------------- 線路・首都高・歩道橋
def rails():
    bal, st, cc = mat('ballast', (.20, .17, .145), .95), mat('rail', (.35, .30, .27), .35, .9), CONC(); green = mat('e235', (.24, .62, .10), .4); sil = mat('silver', (.62, .64, .66), .3, .7); win = mat('trainwin', (.02, .025, .03), .1, .3, 3.5 if NIGHT else 0, (1., .93, .80))
    H = 5.6; longest = None
    for r in C['rails']:
        P = r['p']
        if len(P) < 2 or r['k'] == 'platform' or '井の頭' in r['n']: continue
        S = ck.resample(P, 6.)
        if len(S) < 2 or np.hypot(*S.T).min() > 950: continue
        z = 12. if r['k'] == 'subway' else H
        if r['k'] == 'subway' and S[:, 0].min() < -140: continue
        over = lambda q: -22 < q[1] < 13 or 200 < q[1] < 222 or -290 < q[1] < -205 or r['k'] == 'subway'      # 下を道路が通る所は桁だけ
        for a, b in zip(S, S[1:]):
            m = (a + b) / 2; e = (b - a) * .02; ribbon(bal, [a - e, b + e], 6.6 if r['k'] != 'subway' else 4.4, z - 1.3 if over(m) else 0, z, side=cc)
        for o in (-.534, .534): ribbon(st, S, .09, z + .02, z + .18, off=o)
        if r['k'] == 'subway':
            for k in range(0, len(S), 4): box(cc, S[k], (1, 0), 1.6, 1.6, 0, z - 1.3)
        if r['n'] == '山手線' and tuple(P[0]) == (54.69, 11.23): longest = S
    # 山手線の電車(緑のドア)
    if longest is not None:
        L = ck.resample(longest, 1.); t = 26
        for car in range(11):
            a, b = L[min(t, len(L) - 1)], L[min(t + 19, len(L) - 1)]
            if math.dist(a, b) < 15: break
            u = (b - a) / math.dist(a, b); c = (a + b) / 2; box(sil, c, u, 19.5, 2.9, H + 1., H + 3.75); box(mat('dark', (.05, .05, .055), .7), c, u, 18, 2.4, H + .3, H + 1.); box(mat('ac', (.55, .56, .56), .6, .2), c, u, 4.5, 1.8, H + 3.75, H + 4.1)
            box(win, c, u, 18.6, 2.94, H + 2., H + 2.95)
            for d in (-7.2, -2.4, 2.4, 7.2): box(green, c + u * d, u, 1.3, 2.98, H + 1.1, H + 3.3)
            t += 20
    for y in range(-10, 420, 45):                                              # 架線柱
        xs = [np.interp(y, *np.array(sorted((p[1], p[0]) for p in S_)).T) for S_ in [longest]]; x = xs[0] + 9.5; g = mat('steel', (.3, .31, .32), .5, .6)
        for dx in (-14, 14): box(g, (x + dx, y), (1, 0), .35, .35, 0, H + 7.5)
        box(g, (x, y), (1, 0), 28, .35, H + 6.6, H + 7.1)


def highway():
    dk = mat('hwroad', (.12, .12, .125), .8); side = mat('hwside', (.55, .57, .58), .7); cc = CONC()
    gp = np.vstack([np.array(r['p']) for r in C['roads'] if not r['c'] in ('service', 'pedestrian')]); H = 13.5
    for r in C['elevated']:
        S = ck.resample(r['p'], 12. if r['c'].startswith('motor') else 5.)
        if len(S) < 2 or np.hypot(*S.T).min() > 950: continue
        if r['c'].startswith('motorway'):
            low = [np.hypot(*(gp - S[k]).T).min() < .6 for k in (0, -1)] if r['c'].endswith('link') else (False, False); n = len(S) - 1
            zf = lambda i, low=low, n=n: -(H - .3) * max((1 - i / n) if low[0] else 0, (i / n) if low[1] else 0); w = 9.4 if r['c'] == 'motorway' else 6.
            ribbon(dk, S, w, H - 1.9, H, side=side, zf=zf)
            for o in (-w / 2, w / 2): ribbon(side, S, .25, H, H + 1.1, off=o, zf=zf)
            for k in range(1, len(S), 3):
                z = H - 1.9 + zf(k)
                if z > 3: box(cc, S[k], (1, 0), 2., 2., 0, z)
        elif r['c'] in ('pedestrian', 'service') and np.hypot(*S.T).min() < 420:
            ribbon(rl.ground('pave', 'concrete', (.40, .35, .31), .3, .82, (.22, .11, .006)), S, 4., 5.3, 6., side=side)
            for o in (-1.95, 1.95): ribbon(mat('rail_glass', (.5, .56, .58), .1, .2), S, .06, 6., 7.1, off=o)
            for k in range(0, len(S), 5): box(cc, S[k], (1, 0), .8, .8, 0, 5.3)


# ---------------------------------------------------------------- 車・人
def mesh_from(name, parts):
    """parts = [(材質, [(中心), (寸法)], 上の縮み)] の箱を1メッシュに"""
    bm = bmesh.new(); ms = []
    for m, c, s, k in parts:
        if m not in ms: ms.append(m)
        g = bmesh.ops.create_cube(bm, size=1.)['verts']
        for v in g:
            t = k if v.co.z > 0 else 1.; v.co = (c[0] + v.co.x * s[0] * (1 + (t - 1) * .5 if t < 1 else 1), c[1] + v.co.y * s[1] * t, c[2] + v.co.z * s[2])
        for f in {f for v in g for f in v.link_faces}: f.material_index = ms.index(m)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); [me.materials.append(m) for m in ms]; return me


def car_mesh(name, col, L=4.4, W=1.75, H=1.5, bus=False, taxi=False):
    b = mat('car_' + name, col, .25, .3); g = mat('carglass', (.02, .025, .03), .05, .4); k = mat('tyre', (.02, .02, .02), .8); hl = mat('headl', (1., .95, .85), .3, 0., 25. if NIGHT else 0.); tl = mat('taill', (.5, .01, .01), .3, 0., 9. if NIGHT else 0., (1, .02, .01))
    if bus: P = [(b, (0, 0, .85), (W, L, 1.0), 1.), (g, (0, 0, 1.85), (W * .985, L * .985, 1.0), 1.), (b, (0, 0, 2.65), (W, L, .6), .98)]
    else: P = [(b, (0, 0, .58), (W, L, .62), .96), (g, (0, -L * .05, 1.12), (W * .92, L * .56, .50), .74), (b, (0, -L * .05, H - .06), (W * .80, L * .41, .07), .95)]
    P += [(k, (sx * (W / 2 - .1), sy * L * .31, .32), (.24, .64 if not bus else .95, .64 if not bus else .95), 1.) for sx in (-1, 1) for sy in (-1, 1)]
    P += [(hl, (sx * W * .36, L / 2 - .01, .68), (.34, .06, .16), 1.) for sx in (-1, 1)] + [(tl, (sx * W * .38, -L / 2 + .01, .78), (.26, .06, .16), 1.) for sx in (-1, 1)]
    if taxi: P.append((mat('taxilamp', (.9, .85, .6), .4, 0., 8. if NIGHT else 0.), (0, 0, H + .08), (.5, .2, .14), .9))
    return mesh_from('car_' + name, P)


def put(me, x, y, z, rot, s=1.):
    o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); o.location = (x, y, z); o.rotation_euler = (0, 0, rot); o.scale = (s,) * 3; o.parent = ROOT; return o


def glb_cars():
    """アセット庫の車(車体と車輪が別のGLB)を1つのメッシュにまとめ、色違いを作る"""
    cfg = json.load(open(os.path.join(HERE, 'cars', 'vehicles.json'), encoding='utf-8')); out = {}
    def load(f):
        old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f); new = [o for o in bpy.data.objects if o not in old]; ms = [o for o in new if o.type == 'MESH']; me = ms[0].data; me.transform(ms[0].matrix_world)
        for o in new: bpy.data.objects.remove(o)
        return me
    from mathutils import Matrix
    for name in ('veh_sedan', 'veh_suv', 'veh_hatch', 'veh_truck'):
        c = cfg[name]; d = os.path.join(HERE, 'cars', name); me = load(d + '/2_nowheel.glb'); me.transform(Matrix.Rotation(-math.pi / 2, 4, 'Z')); co = np.array([v.co for v in me.vertices]); lo, hi = co.min(0), co.max(0); k = c['L'] / (hi[1] - lo[1])
        me.transform(Matrix.Translation((0, 0, c['body_z'])) @ Matrix.Scale(k, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))); wh = load(d + '/3_wheels.glb'); wh.transform(Matrix.Rotation(math.pi / 2, 4, 'Z')); bm = bmesh.new(); bm.from_mesh(me); n0 = len(me.materials) or 1
        for w in c['wheels']:
            y0, y1 = c['wheel_islands'][w['island']]; b2 = bmesh.new(); b2.from_mesh(wh); bmesh.ops.delete(b2, geom=[f for f in b2.faces if not y0 <= f.calc_center_median().y < y1], context='FACES'); a = np.array([v.co for v in b2.verts]); l2, h2 = a.min(0), a.max(0); q = w['r'] / (max(h2[1] - l2[1], h2[2] - l2[2]) / 2); t = Matrix.Translation((w['x'], w['y'], w['r'])) @ (Matrix.Rotation(math.pi, 4, 'Z') if w.get('flip') else Matrix()) @ Matrix.Diagonal((q * w.get('wscale', 1.), q, q, 1)) @ Matrix.Translation(tuple(-(l2 + h2) / 2)); b2.transform(t)
            for f in b2.faces: f.material_index = n0
            tmp = bpy.data.meshes.new('w'); b2.to_mesh(tmp); b2.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
        W2, L = c['wheels'][0]['x'] + .1, c['L']; hl = mat('headl', (1., .95, .85), .3, 0., 14. if NIGHT else 0.); tl = mat('taill', (.5, .01, .01), .3, 0., 5. if NIGHT else 0., (1, .02, .01))
        base = bpy.data.meshes.new(name); 
        bm.to_mesh(base); bm.free(); [base.materials.append(m) for m in (list(me.materials) or [mat('silver', (.62, .64, .66), .3, .7)]) + [wh.materials[0]]]
        if NIGHT:                                                              # 前後の灯火
            b3 = bmesh.new(); b3.from_mesh(base); co = np.array([v.co for v in base.vertices]); n1 = len(base.materials); base.materials.append(hl); base.materials.append(tl)
            for x in (-1, 1):
                for e, mi in ((1, n1), (-1, n1 + 1)):
                    z = c['lamps'][0]['z'] + (.12 if e < 0 else 0); near = co[(abs(co[:, 0] - x * c['lamps'][0]['x']) < .12) & (abs(co[:, 2] - z) < .08)]; y = (near[:, 1].max() + .012) if e > 0 else (near[:, 1].min() - .012) if len(near) else e * L / 2
                    vs = [b3.verts.new((x * c['lamps'][0]['x'] + p * .11, y, z + r * .04)) for p, r in ((-e, -1), (e, -1), (e, 1), (-e, 1))][::-1]; b3.faces.new(vs).material_index = mi
            b3.to_mesh(base); b3.free()
        out[name] = [base]
        for hue, sat, val in ((.5, 0., .35), (.5, 0., 1.9), (.5, .1, .9), (.42, .9, .8)) if name != 'veh_truck' else ():     # 白・黒・銀・紺
            v = base.copy(); m = v.materials[0].copy(); nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); s_ = b.inputs['Base Color'].links
            if s_: h = nt.nodes.new('ShaderNodeHueSaturation'); h.inputs['Hue'].default_value = hue; h.inputs['Saturation'].default_value = sat; h.inputs['Value'].default_value = val; src = s_[0].from_socket; nt.links.new(src, h.inputs['Color']); nt.links.new(h.outputs[0], b.inputs['Base Color'])
            v.materials[0] = m; out[name].append(v)
        log('car', name, len(base.polygons), [tuple(round(x, 2) for x in np.array([v.co for v in base.vertices]).min(0)), tuple(round(x, 2) for x in np.array([v.co for v in base.vertices]).max(0))])
    return out


def cars():
    K = glb_cars()
    M = [(v, 3 if i else 2) for k in ('veh_sedan', 'veh_suv', 'veh_hatch') for i, v in enumerate(K[k])] + [(K['veh_truck'][0], 3)]
    bus = [car_mesh('busred', (.60, .06, .05), 10.5, 2.5, 3., bus=True), car_mesh('buswhite', (.70, .72, .74), 10.5, 2.5, 3., bus=True)]; W = [w for _, w in M]; n = 0; used = []
    for r in C['roads']:
        if r['c'] not in ('trunk', 'primary', 'secondary', 'tertiary') : continue
        S = ck.resample(r['p'], 1.)
        if np.hypot(*S.T).min() > 700: continue
        lanes = max(1, int(r['w'] / 2 / 3.2))
        for side in (1, -1):
            for ln in range(lanes):
                T = S if side == 1 else S[::-1]; i = R.uniform(3, 14)
                while i < len(T) - 2:
                    k = int(i); d = T[k + 1] - T[k]; d = d / (np.hypot(*d) + 1e-9); q = T[k] + np.array([-d[1], d[0]]) * (1.7 + ln * 3.2)          # 左側通行
                    big = r['c'] == 'tertiary' and ln == 0 and R.random() < .07
                    if math.hypot(*(q - (0, -2))) > 20 and all(seg(q, *x[:2]) > x[2] / 2 + 3.4 for x in CROSS) and all(math.dist(q, p) > (9 if big else 6.2) for p in used[-400:]):
                        put(R.choice(bus) if big else R.choices([m for m, _ in M], W)[0], q[0], q[1], .02, math.atan2(-d[0], d[1])); used.append(tuple(q)); n += 1
                    i += R.choice([7.5, 9, 14, 24, 40]) + (6 if big else 0)
    for x, y, a in ((-20.5, -40, .25), (-24.5, -56, .25), (-30, -47, 2.95)): put(bus[n % 2], x, y, .02, -a); n += 1
    log('cars', n)


MOVE = """# 人を歩かせる(コマごとに、位置と歩きの絵を差し替える)。このファイルを開いたら、上の再生マーク(スクリプト実行)を1回押す
import bpy, math


def shibuya_walk(sc, *_):
    f = sc.frame_current - 1; D = bpy.data.meshes
    for o in bpy.data.collections['Walkers'].objects:
        x, y, z0, z1, sw, a, v, ph, c = o['w']; o.location = (x - math.sin(a) * v * f, y + math.cos(a) * v * f, z0 + (z1 - z0) * min(1., max(0., (f - sw + 6) / 6))); o.data = D['%s_%02d' % (o['p'], int(ph + c * f) % 24)]


H = bpy.app.handlers.frame_change_pre; [H.remove(h) for h in list(H) if h.__name__ == 'shibuya_walk']; H.append(shibuya_walk)
"""


def people():
    """30種類の人を置き、ぶつからない道筋で歩かせる -> 店の中に立たせる人の Mesh"""
    V = ppl.load(NIGHT); near = lambda P: math.hypot(*np.mean(P, 0)) < 420
    for v in V:
        for i, m in enumerate(v['walk']): m.name = '%s_%02d' % (v['name'], i); m.use_fake_user = True; assert m.name == '%s_%02d' % (v['name'], i)
    K = [(*VIEWS['street'][0][:2], 2.2), (*VIEWS['shop'][0][:2], 2.5), (*VIEWS['center'][0][:2], 2.5), (*VIEWS['dogenzaka'][0][:2], 3.)]
    W = walk.Crowd(V, [b['p'] for b in C['buildings'] if near(b['p'])], list(SIDEWALK.values()), K); g = lambda s: R.gauss(0, s); rnd = lambda k: [R.uniform(0, 6.3) for _ in range(k)]
    for a, b, w in CROSS:                                                      # 渡っている人
        L = math.dist(a, b); ang = math.atan2(-(b[0] - a[0]), b[1] - a[1])
        for _ in range(int(L * w * .55)):
            t = R.uniform(-.15, 1.05); x = a[0] + (b[0] - a[0]) * t; y = a[1] + (b[1] - a[1]) * t; o = R.uniform(-.5, .5) * w; x += math.cos(ang) * o; y += math.sin(ang) * o; k = ang + (math.pi if R.random() < .5 else 0); W.add(x, y, .02, [k + g(.06), k + g(.12), k + math.pi + g(.1)])
    for _ in range(90): W.add(-5 + g(8), -2 + g(6), .02, [R.choice((.7, -.8, 2.4, -2.4)) + g(.15) for _ in range(4)])
    for k, dens in (('nw', .075), ('ne', .06), ('se', .095), ('sw', .06)):     # 歩道・ハチ公前。4人に1人は立ち止まっている
        P = np.array(SIDEWALK[k]); lo, hi = P.min(0) + .6, P.max(0) - .6; tgt = int(ck.poly_area(P) * dens); m = 0
        for _ in range(tgt * 12):
            x, y = R.uniform(lo[0], hi[0]), R.uniform(lo[1], hi[1])
            if m >= tgt: break
            if R.random() < math.exp(-math.hypot(x, y) / 55): m += W.add(x, y, .15, rnd(5), P, R.random() < .25)
    for r in C['roads']:                                                       # センター街などの歩行者道・大通りの歩道
        S = ck.resample(r['p'], 2.)
        if np.hypot(*S.T).min() > 380: continue
        ped = r['c'] == 'pedestrian'; mid = ped or r['c'] in ('residential', 'unclassified', 'living_street')
        for a, b in zip(S, S[1:]):
            for _ in range(np.random.RandomState(int(abs(a[0] * 97 + a[1] * 31)) % 99991).poisson(1.1 if ped else .35 if r['c'] in ('primary', 'secondary', 'tertiary') else .18)):
                d = (b - a) / (math.dist(a, b) + 1e-9); o = R.uniform(-.4, .4) * r['w'] if mid else R.choice((-1, 1)) * (r['w'] / 2 + R.uniform(1., 2.6)); q = a + np.array([-d[1], d[0]]) * o; k = math.atan2(-d[0], d[1]) + R.choice((0, math.pi))
                if not in_zone(*q) or ped: W.add(q[0], q[1], .08, [k + g(.05), k + math.pi + g(.05), k + g(.15)])
    col = bpy.data.collections.new('Walkers'); bpy.context.scene.collection.children.link(col); still = 0
    for w in W.out:
        v = V[w[0]]; go = w[10] > 0; o = bpy.data.objects.new('Walker' if go else 'Person', v['walk'][0] if go else R.choice(v['stand'])); o.location = w[1:4]; o.rotation_euler = (0, 0, w[6]); o.scale = (w[7],) * 3
        if go: o['p'] = v['name']; o['w'] = [float(q) for q in (*w[1:7], *w[8:])]; col.objects.link(o)
        else: o.parent = ROOT; bpy.context.scene.collection.objects.link(o); still += 1
    t = bpy.data.texts.new('人を歩かせる.py'); t.write(MOVE); t.use_module = True; exec(MOVE, {'__name__': 'move'}); log('people', W.n, '立ち止まっている人', still); return [m for v in V for m in v['stand']]


# ---------------------------------------------------------------- 街ビルダーの建物と、近くの建物に看板をつける
def signs(plan, hand):
    n = 0; rr = random.Random(99); walls = []
    for r in plan['recs'] + [h for h in plan['houses'] if h['kind'] == 'low']:
        if math.hypot(*r['c']) > 430 or r['h'] < 9 or r['h'] > 60 or 'theta' not in r: continue
        th = r['theta']; P = ck.rect_poly(r['c'], (math.cos(th), math.sin(th)), (-math.sin(th), math.cos(th)), r['wf'], r['df']); walls.append((P[0], P[1], r['h'], math.hypot(*r['c'])))
    rp = np.vstack([ck.resample(r['p'], 3.) for r in C['roads'] if r['c'] != 'service'])
    for b in C['buildings']:
        if b['id'] in hand and b['id'] not in NOSIGN and 9 < b['h'] < 60:
            Q = ccw(b['p'])
            for a, c in zip(Q, Q[1:] + Q[:1]):
                L = math.dist(a, c)
                if L < 4: continue
                m = np.mean([a, c], 0); o = np.array([c[1] - a[1], a[0] - c[0]]) / L
                if np.hypot(*(rp - (m + o * 4.5)).T).min() < 5.5: walls.append((np.array(a), np.array(c), b['h'], math.hypot(*m)))
    for a, b, h, dist in walls:
        L = math.dist(a, b); d = (np.array(b) - a) / L; o = np.array([d[1], -d[0]]); dens = 1. if dist < 260 else .55
        if rr.random() < .85 * dens and h > 11: vsign(rr.randrange(16), np.array(a) + d * (.4 if rr.random() < .5 else L - .4), d, o, 4.6 + rr.random() * 1.5, min(h - 6.5, rr.uniform(5, 15)), rr.uniform(.9, 1.5)); n += 1
        for z in np.arange(4.3, min(h - 3, 24), 3.6):
            if rr.random() < .42 * dens:
                w = min(L * rr.uniform(.35, .9), 9.); s = rr.uniform(0, L - w); panel('h', rr.randrange(24), np.array(a) + d * s, np.array(a) + d * (s + w), z, z + min(1.5, w / 3.6), .18); n += 1
        if rr.random() < .20 * dens and L > 8 and h > 18: w = min(L * .9, 15); s = (L - w) / 2; panel('s', rr.randrange(6), np.array(a) + d * s, np.array(a) + d * (s + w), h + 1.4, h + 1.4 + w * .5, .1); n += 1
    log('signs', n)


NOSIGN = {55895868, 136691386, 60739635, 116806281, 136690966, 55896465, 136692137, 617560918, 204091879, 87250190, 54500467, 55441040, 55588118, 521438304, 904652357, 610356690, 1333409445, 355250634, 451564412}


def night_lights():
    m = mat('lamp', (1., .9, .75), .4, 0., 7. if NIGHT else 0.); g = mat('pole', (.10, .085, .07), .45, .5)
    for x, y in ((-60, 13.5), (-44, 13), (-30, 13.2), (-10, 16), (1.5, 33), (6, 55), (16.5, 24), (22, 48), (24, 4.8), (38, 4), (12, -16), (30, -15), (4.5, -30), (0, -52), (-34, -12), (-32, -34), (-38, -50), (-56, -4), (-13, -38), (-20, -55), (28, -34), (36, -58), (18, -60)):
        bar(g, (x, y, .1), (x, y, 1.), .11); bar(g, (x, y, 1.), (x, y, 7.4), .06); bar(g, (x - .8, y, 7.2), (x + .8, y, 7.2), .035)
        for e in (-.8, .8): blob(m, (x + e, y), .19, 6.95, 12); bar(g, (x + e, y, 7.1), (x + e, y, 7.3), .15)
        if NIGHT:
            l = bpy.data.lights.new('st', 'POINT'); l.energy = 620; l.color = (1., .80, .58); l.shadow_soft_size = .25; o = bpy.data.objects.new('st', l); o.location = (x, y, 6.6); bpy.context.scene.collection.objects.link(o)
    if NIGHT:
        for p in lamp_red: box(mat('red', (.3, .01, .01), .5, 0., 25., (1., .03, .02)), p[:2], (1, 0), .7, .7, p[2], p[2] + .7)


def farcity():
    """街ビルダーの範囲(半径1150m)の外を、地平線まで低い建物で埋める"""
    rr = np.random.RandomState(3); g = np.arange(-5200, 5200, 27.); X, Y = [a.ravel() + rr.uniform(-7, 7, a.size) for a in np.meshgrid(g, g)]; d = np.hypot(X, Y); k = (d > 1165) & (d < 5200) & (rr.rand(len(X)) < .86) & (np.abs(X * .3 + Y - 900) % 620 > 26) & (np.abs(X - Y * .2) % 540 > 24); X, Y = X[k], Y[k]; n = len(X)
    tall = np.sin(X / 700 + 1) * np.sin(Y / 620 + 2); h = 6.5 + rr.gamma(1.6, 3.2, n) + np.where((tall > .55) & (rr.rand(n) < .22), rr.uniform(15, 80, n), 0); a = .3 * np.sin(X / 900) + rr.normal(0, .05, n) + np.pi / 2 * rr.randint(0, 2, n); w, l = rr.uniform(8, 12, n), rr.uniform(9, 13, n)
    c, s = np.cos(a), np.sin(a); P = np.stack([np.stack([X + sx * w * c - sy * l * s, Y + sx * w * s + sy * l * c], -1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1); m = [rl.farmat(i) for i in range(5)]; j = rr.randint(0, 5, n); Z0, Z1 = np.zeros((n, 1)) - .3, h[:, None]
    for i in range(5):
        q = j == i; o = rr.randint(0, 900, (q.sum(), 1)) * 1.
        for e in range(4):
            A, B_ = P[q, e], P[q, (e + 1) % 4]; L = np.hypot(*(B_ - A).T)[:, None]; hh = Z1[q]; V = np.stack([np.hstack([A, Z0[q]]), np.hstack([B_, Z0[q]]), np.hstack([B_, hh]), np.hstack([A, hh])], 1); rl.quads(m[i], V, np.stack([np.hstack([o, o * 0]), np.hstack([o + L, o * 0]), np.hstack([o + L, hh]), np.hstack([o, hh])], 1))
        rl.quads(ROOF(), np.concatenate([P[q], np.repeat(Z1[q][:, None], 4, 1)], -1))
    log('遠くの建物', n)


# ---------------------------------------------------------------- 光・カメラ
def world():
    sc = bpy.context.scene; w = bpy.data.worlds.new('w'); sc.world = w
    try: w.use_nodes = True
    except Exception: pass
    nt = w.node_tree; bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None) or nt.nodes.new('ShaderNodeBackground'); out = next((n for n in nt.nodes if n.type == 'OUTPUT_WORLD'), None) or nt.nodes.new('ShaderNodeOutputWorld'); nt.links.new(bg.outputs[0], out.inputs[0])
    if NIGHT:
        nb = bk.NB(nt); tc = nb.node('ShaderNodeTexCoord'); _, _, z = nb.sep(tc.outputs['Generated']); nt.links.new(nb.vmix(nb.rgb((.034, .027, .034)), nb.rgb((.008, .012, .030)), nb.sstep(z, 0., .35)), bg.inputs[0]); bg.inputs[1].default_value = 1.7
    else:
        sk = nt.nodes.new('ShaderNodeTexSky')
        for t in ('MULTIPLE_SCATTERING', 'NISHITA'):
            try: sk.sky_type = t; break
            except TypeError: pass
        EL, AZ = 47., 196.                                                      # 太陽の高さ・方位(真北から時計回り)
        sk.sun_disc = False; sk.sun_elevation = math.radians(EL); sk.sun_rotation = math.radians(AZ); nb = bk.NB(nt); M = nb.m; tc = nb.node('ShaderNodeTexCoord'); x, y, z = nb.sep(tc.outputs['Generated']); zz = M('MAXIMUM', z, .02); k = M('ADD', zz, .12)
        p = nb.vec(M('DIVIDE', x, k), M('DIVIDE', y, k), 0.); a = nb.noise(p, 1.25, 9., .60); b_ = nb.noise(nb.vop('ADD', p, nb.rgb((.07, .06, .3))), 1.25, 5., .55)      # うすい雲
        cl = M('MULTIPLY', M('MULTIPLY', nb.sstep(a, .47, .70), .9), nb.sstep(z, .02, .22)); sh = M('ADD', 5.6, M('MULTIPLY', M('SUBTRACT', a, b_), 12.)); sky = nb.vmix(sk.outputs[0], nb.vscale(nb.rgb((1., .985, .96)), sh), cl); nt.links.new(sky, bg.inputs[0]); bg.inputs[1].default_value = .105
        l = bpy.data.lights.new('sun', 'SUN'); l.energy = 7.2; l.angle = math.radians(.55); l.color = (1., .925, .82); o = bpy.data.objects.new('sun', l); sc.collection.objects.link(o); e, a_ = math.radians(EL), math.radians(AZ); o.rotation_euler = Vector((-math.sin(a_) * math.cos(e), -math.cos(a_) * math.cos(e), -math.sin(e))).to_track_quat('-Z', 'Y').to_euler()


VIEWS = {  # 位置, 注視点, 縦画角
    'aerial': ((103, -99, 205), (-34, 34, 0), 36), 'crossing': ((44, -46, 62), (-14, 14, 8), 44), 'street': ((15, -31, 3.4), (-24, 24, 13.5), 58),
    'dogenzaka': ((-22, 5.5, 6.), (-137, 7, 22), 40), 'skyline': ((-300, 430, 260), (90, -90, 95), 38), 'center': ((-14, 9, 3.), (-62, 62, 11), 55), 'shop': ((-17.5, 20.5, 1.9), (-14.5, 30, 2.3), 55), 'windows': ((-14, -38, 15), (-44, -38, 14.5), 32)}
if ONLY and 'rooms' in ONLY: VIEWS['rooms'] = ((15.6, -42, 2012), (15.6, 0, 2012), 35)      # 内装のひな形の一覧


def render():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; cy.samples = SAMPLES; cy.use_adaptive_sampling = True; cy.use_denoising = True; cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.sample_clamp_indirect = 6.
    try: cy.denoiser = 'OPENIMAGEDENOISE'
    except TypeError: pass
    sc.render.resolution_x = WIDTH; sc.render.resolution_y = WIDTH * 9 // 16; sc.render.resolution_percentage = 100; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 1.25 if NIGHT else .62
    for k in ('AgX - High Contrast', 'AgX - Medium High Contrast'):
        try: sc.view_settings.look = k; break
        except TypeError: pass
    cams = {}
    for k, (p, t, f) in VIEWS.items():
        cd = bpy.data.cameras.new(k); cd.sensor_fit = 'VERTICAL'; cd.angle = math.radians(f); cd.clip_start = .1; cd.clip_end = 40000; cd.dof.use_dof = k in ('street', 'dogenzaka', 'center'); cd.dof.focus_distance = math.dist(p, t) * .8; cd.dof.aperture_fstop = 5.6; o = bpy.data.objects.new('Cam_' + k, cd); sc.collection.objects.link(o); o.location = p; o.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cams[k] = o
    sc.render.fps = 24; sc.frame_start, sc.frame_end = 1, walk.N; sc.frame_set(1)
    sc.camera = cams['aerial']; sc['credit'] = '地図データ: © OpenStreetMap contributors (ODbL)'
    bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/shibuya_{MODE}.blend', compress=True)
    if os.environ.get('FRAMES'):                                               # 動画: FRAMES=1-16 のコマだけ、最初の視点で描く
        a, b = map(int, os.environ['FRAMES'].split('-')); k = ONLY[0]; o = sc.camera = cams[k]; o.data.dof.use_dof = False; sc.render.use_persistent_data = True; p, q = Vector(VIEWS[k][0]), Vector(VIEWS[k][1]); d = (q - p).normalized()
        for f in range(a, b + 1):                                              # カメラはゆっくり前へ
            t = time.time(); sc.frame_set(f); o.location = p + d * 1.6 * f / walk.N; cy.seed = f; sc.render.filepath = f'{OUT}/{MODE}_{k}_{f:04d}.png'; bpy.ops.render.render(write_still=True); log('frame', f, round(time.time() - t), 's')
        return
    for k in ONLY or VIEWS:
        t = time.time(); sc.camera = cams[k]; sc.render.filepath = f'{OUT}/{MODE}_{k}.png'; bpy.ops.render.render(write_still=True); log('render', k, round(time.time() - t), 's')


# ---------------------------------------------------------------- 実行
bpy.ops.wm.read_factory_settings(use_empty=True)
ROOT = bpy.data.objects.new('ShibuyaDetails', None); bpy.context.scene.collection.objects.link(ROOT)
hand = landmarks(); log('手で合わせた建物', len(hand))
cut = dict(C); cut['buildings'] = [b for b in C['buildings'] if b['id'] not in hand and b['id'] != 904666549]; cut['roads'] = []
for r in C['roads']:                                      # 交差点の四角の中の道路は切り取る
    run = []
    for p in ck.resample(r['p'], 2.) if np.abs(np.array(r['p'])).min() < 120 else r['p']:
        if in_zone(*p):
            if len(run) > 1: cut['roads'].append(dict(r, p=run))
            run = []
        else: run.append([float(p[0]), float(p[1])])
    if len(run) > 1: cut['roads'].append(dict(r, p=run))
hp = [np.array(BLD[i]['p']) for i in hand]
cut['trees'] = [t for t in C['trees'] if not any(ck.points_in_poly(P, np.array([t[0]]), np.array([t[1]]))[0] for P in hp)] + [[-36, -14, 9.], [-37, -20, 10.], [-38.5, -33, 8.], [30, -30, 11.], [22, -26, 9.], [-60, 13, 8.], [-46, 12.6, 8.], [12, -44, 10.], [16, -52, 8.]]
plan = {}; pa = ck.plan_all
ck.plan_all = lambda *a, **k: plan.setdefault('p', pa(*a, **k))              # 看板を付けるため、街ビルダーが決めた建物の位置を受け取る
root = ck.build_city(cut, (0., 0.), 1150., [(0, 0), (-150, 10), (-60, 110), (20, 150)], hour=HOUR, seed=1, ground_z=0., emit=1.1, viaduct=False,
                     detail_policy=dict(near=60, mid=260, max_near=6, max_mid=70, houses=1200., street_far=330., street_mid=140., far_fence_dist=160., max_street_mid_m=900., tree_dist=1200.), street_emit=9., obs_emit=15.)
assert sum(ck.last_stats['detail_counts'].values()) > 1500, ck.last_stats['detail_counts']
ground(); rails(); highway(); signs(plan['p'], hand); night_lights(); farcity(); flush(ROOT); cars(); rooms.place(ROOT, NIGHT, people()); world(); 'rooms' in VIEWS and rooms.swatch(NIGHT); rl.soften(); rl.haze(NIGHT)
json.dump(dict(city=ck.last_stats, hand=len(hand), objects=len(bpy.data.objects)), open(f'{OUT}/stats_{MODE}.json', 'w'), ensure_ascii=False, indent=1, default=float)
render(); log('done')
