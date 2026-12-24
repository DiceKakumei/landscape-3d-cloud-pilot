"""渋谷駅前の街。 背景の街ビルダー(city_kit.build_city)で街全体を作り、交差点・目印の建物・線路・首都高・看板・人・車を足す。
  blender --background --factory-startup --python shibuya_scene.py -- OUT day|night [samples] [view,view] [幅]
座標: 原点=スクランブル交差点の中心、X=東、Y=北、Z=上、m。 地面は平ら(実際の谷の高低差は入れていない)。 地図データ: © OpenStreetMap contributors(ODbL)"""
import bpy, bmesh, json, math, os, random, sys, time
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import city_kit as ck
import building_kit as bk

ARG = sys.argv[sys.argv.index('--') + 1:]
OUT, MODE = os.path.abspath(ARG[0]), ARG[1]
SAMPLES = int(ARG[2]) if len(ARG) > 2 else 48
ONLY = [v for v in ARG[3].split(',') if v] if len(ARG) > 3 else []
WIDTH = int(ARG[4]) if len(ARG) > 4 else 1600
NIGHT = MODE == 'night'; HOUR = 20.0 if NIGHT else 14.0
os.makedirs(OUT, exist_ok=True)
R = random.Random(20261224)
C = json.load(open(os.path.join(HERE, 'shibuya_city.json'), encoding='utf-8'))
BLD = {}
for b in C['buildings']:
    BLD.setdefault(b['id'], b)


def log(*a): print('SHIBUYA', *a, flush=True)


# ---------------------------------------------------------------- 材質
MATS = {}


def mat(name, col=(.5, .5, .5), rough=.7, metal=0., emit=0., ecol=None):
    if name not in MATS:
        MATS[name] = ck.plain_mat('sb_' + name, col, rough, metal, ecol or col if emit else None, emit)
    return MATS[name]


def imat(name, file, day=0.25, night=2.2):
    """絵を貼る材質(看板・ビジョン)。夜は光る"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('sb_' + name); t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(os.path.join(HERE, 'tex', file), check_existing=True); t.image.pack()
    b = bk.principled(nt, **{'Roughness': .35, 'Emission Strength': night if NIGHT else day})
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); nt.links.new(t.outputs['Color'], b.inputs['Emission Color']); nt.links.new(b.outputs[0], out.inputs['Surface'])
    MATS[name] = m; return m


def facade(name, wall, floor=3.8, bay=3.2, win=(.12, .88, .25, .85), glass=(.05, .07, .09), gmetal=.6, lit=.5, temp=(3200, 5200), rough=.55, wmetal=0., E=2.6, joint=0.):
    """壁の材質。UV=(壁に沿った距離, 高さ)[m]。win=窓の範囲(1スパン・1階の中の割合)。夜は窓ごとに点灯"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('sb_' + name); nb = bk.NB(nt); u, v = nb.uv(); M = nb.m
    cu, cv = M('FLOOR', M('DIVIDE', u, bay)), M('FLOOR', M('DIVIDE', v, floor)); fu, fv = M('FRACT', M('DIVIDE', u, bay)), M('FRACT', M('DIVIDE', v, floor))
    w = M('MULTIPLY', M('MULTIPLY', M('GREATER_THAN', fu, win[0]), M('LESS_THAN', fu, win[1])), M('MULTIPLY', M('GREATER_THAN', fv, win[2]), M('LESS_THAN', fv, win[3])))
    r1, r2 = nb.white(cu, cv, 3.7), nb.white(cu, cv, 9.1)
    b = bk.principled(nt, Roughness=rough, Metallic=wmetal)
    k = M('ADD', .82, M('MULTIPLY', nb.noise(nb.vec(M('MULTIPLY', u, .25), M('MULTIPLY', v, .06), 0.), 1., 4.), .32))
    if joint:                                                                 # パネルの目地
        ju, jv = M('FRACT', M('DIVIDE', u, joint)), M('FRACT', M('DIVIDE', v, joint)); k = M('MULTIPLY', k, M('SUBTRACT', 1., M('MULTIPLY', M('MAXIMUM', M('LESS_THAN', ju, .035), M('LESS_THAN', jv, .035)), .45)))
    nt.links.new(nb.vscale(nb.rgb(wall), k), b.inputs['Base Color'])
    g = bk.principled(nt, **{'Metallic': gmetal, 'Roughness': .06})
    nt.links.new(nb.vscale(nb.rgb(glass), M('ADD', .6, M('MULTIPLY', r2, .9))), g.inputs['Base Color'])
    if NIGHT:
        nt.links.new(nb.blackbody(M('ADD', float(temp[0]), M('MULTIPLY', r2, float(temp[1] - temp[0])))), g.inputs['Emission Color'])
        nt.links.new(M('MULTIPLY', M('LESS_THAN', r1, lit), M('MULTIPLY', M('ADD', .35, r2), E)), g.inputs['Emission Strength'])
    mx = nb.node('ShaderNodeMixShader'); nt.links.new(w, mx.inputs[0]); nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(g.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs['Surface'])
    MATS[name] = m; return m


GLASS = dict(win=(.03, .97, .06, .97), gmetal=.75)
F_ = {  # 名前 -> facade の引数
    'white': dict(wall=(.72, .72, .70), win=(.15, .85, .3, .8)), 'grey': dict(wall=(.36, .37, .38), win=(.08, .92, .28, .82)), 'beige': dict(wall=(.55, .47, .37), win=(.2, .8, .3, .78), bay=2.8),
    'dark': dict(wall=(.09, .095, .10), win=(.06, .94, .2, .86), glass=(.08, .1, .12)), 'brick': dict(wall=(.34, .17, .11), win=(.25, .75, .3, .78), bay=3.), 'band': dict(wall=(.62, .63, .64), win=(0., 1., .38, .85)),
    'curtain': dict(wall=(.30, .33, .36), glass=(.16, .23, .28), bay=1.6, **GLASS), 'q': dict(wall=(.55, .57, .58), glass=(.30, .33, .35), bay=1.5, floor=3.0, lit=.22, temp=(3000, 3900), **GLASS),
    'silver': dict(wall=(.58, .59, .61), win=(0, 0, 0, 0), wmetal=.35, rough=.42, joint=1.5), 'seibu': dict(wall=(.74, .74, .72), win=(.22, .78, .12, .88), bay=1.6, floor=3.4, glass=(.12, .15, .17), lit=.35),
    'magnet': dict(wall=(.76, .77, .78), win=(.38, .62, .4, .62), bay=5.5, floor=4.6, joint=2.3, lit=.3), 'ekimae': dict(wall=(.15, .15, .16), win=(.18, .82, .25, .85), bay=2.4, floor=3.4, glass=(.22, .06, .05), gmetal=.1, lit=.7, temp=(2700, 3800)),
    'sss': dict(wall=(.42, .47, .50), glass=(.22, .30, .34), bay=2.4, floor=4.5, lit=.55, temp=(3600, 5200), win=(.05, .95, .08, .93), gmetal=.8), 'hikarie': dict(wall=(.62, .64, .65), glass=(.20, .26, .30), bay=2.2, floor=4.4, win=(.06, .94, .3, .92), lit=.5),
    'hotel': dict(wall=(.70, .69, .66), win=(.3, .7, .25, .78), bay=3.4, floor=3.4, lit=.45, temp=(2700, 3500)), 'cerulean': dict(wall=(.50, .47, .43), win=(.2, .8, .25, .82), bay=3.0, floor=3.6, lit=.45, temp=(2700, 3500)),
    'shop': dict(wall=(.30, .30, .31), win=(.03, .97, .04, .86), bay=3.6, floor=4.6, lit=.95, temp=(3300, 5000), E=7., gmetal=.2, glass=(.12, .12, .12)), 'station': dict(wall=(.60, .61, .62), win=(.05, .95, .45, .75), bay=6., floor=5., joint=3., lit=.8),
}


def fac(n): return facade('f_' + n, **F_[n])


ROOF = lambda: mat('roof', (.30, .30, .29), .92)
CONC = lambda: mat('conc', (.42, .42, .40), .9)

# ---------------------------------------------------------------- 形をためる(材質ごとに1メッシュ)
ACC = {}


def quad(m, P, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    ACC.setdefault(m.name, (m, [], [], []))
    _, V, UV, n = ACC[m.name]; V.extend(tuple(map(float, p)) for p in P); UV.extend(uv); n.append(len(P))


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


def prism(poly, z0, z1, wall, roof=None, v0=None, parapet=0.):
    """多角形を立ち上げる。壁のUVは m 単位"""
    P = ccw(poly); s = 0.; v0 = z0 if v0 is None else v0
    for a, b in zip(P, P[1:] + P[:1]):
        L = math.dist(a, b)
        quad(wall, [(*a, z0), (*b, z0), (*b, z1 + parapet), (*a, z1 + parapet)], [(s, z0 - v0), (s + L, z0 - v0), (s + L, z1 - v0 + parapet), (s, z1 - v0 + parapet)])
        if parapet: quad(wall, [(*b, z1), (*a, z1), (*a, z1 + parapet), (*b, z1 + parapet)], [(0, 0)] * 4)
        s += L
    flat(roof or ROOF(), P, z1)


def box(m, c, u, sx, sy, z0, z1):
    """中心 c、向き u(単位)の箱。UVは面ごとに m 単位"""
    u = np.array(u, float); v = np.array([-u[1], u[0]]); c = np.array(c, float)
    P = [c - u * sx / 2 - v * sy / 2, c + u * sx / 2 - v * sy / 2, c + u * sx / 2 + v * sy / 2, c - u * sx / 2 + v * sy / 2]
    for a, b in zip(P, P[1:] + P[:1]):
        L = float(np.hypot(*(b - a))); quad(m, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], [(0, z0), (L, z0), (L, z1), (0, z1)])
    quad(m, [(*p, z1) for p in P], [(0, 0)] * 4); quad(m, [(*p, z0) for p in P[::-1]], [(0, 0)] * 4)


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


def flush(parent):
    for nm, (m, V, UV, n) in ACC.items():
        V = np.array(V); UVa = np.array(UV); me = bpy.data.meshes.new(nm); st = np.concatenate([[0], np.cumsum(n)[:-1]])
        me.from_pydata(V.tolist(), [], [tuple(range(s, s + k)) for s, k in zip(st, n)]); me.uv_layers.new(name='UVMap').data.foreach_set('uv', UVa.astype(np.float32).ravel()); me.materials.append(m); me.update()
        o = bpy.data.objects.new(nm, me); bpy.context.scene.collection.objects.link(o); o.parent = parent
    ACC.clear()


# ---------------------------------------------------------------- 看板
def tile(sheet, i):
    nx, ny = {'v': (16, 1), 'h': (4, 6), 's': (3, 2)}[sheet]; x, y = i % nx, ny - 1 - i // nx % ny
    return [(x / nx, y / ny), ((x + 1) / nx, y / ny), ((x + 1) / nx, (y + 1) / ny), (x / nx, (y + 1) / ny)]


SM = {'v': lambda: imat('sign_v', 'sign_v.png', .12, 2.6), 'h': lambda: imat('sign_h', 'sign_h.png', .12, 2.2), 's': lambda: imat('screen', 'screen.png', .7, 3.2)}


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
    """屋上の塔屋・室外機"""
    P = np.array(poly); c, u, v, eu, ev = ck.obb(poly); m = mat('ac', (.55, .56, .56), .6, .2)
    r = ck.inscribed_rect(P, c, u, v, eu, ev, max(.8, min(eu, ev) / 10))
    if r is None or min(r[1:]) < 5: return
    c, eu, ev = r
    box(fac('white') if rr.random() < .5 else CONC(), c + u * eu * rr.uniform(-.25, .25) + v * ev * rr.uniform(-.2, .2), u, min(7, eu * .35), min(6, ev * .4), z, z + rr.uniform(2.6, 5))
    for _ in range(int(min(26, eu * ev / 38) * k)):
        q = c + u * eu * rr.uniform(-.44, .44) + v * ev * rr.uniform(-.44, .44); box(m, q, u, rr.uniform(.9, 3.2), rr.uniform(.9, 2.), z, z + rr.uniform(.8, 2.1))


# ---------------------------------------------------------------- 手で形を合わせる建物
HAND = {}


def B(i): return BLD[i]['p'], BLD[i]['h']


def landmarks():
    rr = random.Random(5)
    # 109: 銀のパネルの三角の建物と円筒
    P, h = B(55895868); prism(P, 4.8, h, fac('silver'), parapet=1.); prism(P, 0, 4.8, fac('shop')); c = (-137.0, 5.6)
    prism(ngon(c, 6.9), 4.8, 46.5, fac('silver'), parapet=1.4); prism(ngon(c, 6.7), 0, 4.8, fac('shop'))
    a = math.radians(-8)
    text('109', (c[0] + 7.1 * math.cos(a), c[1] + 7.1 * math.sin(a), 41), 7.2, (math.cos(a), math.sin(a)), (.85, .02, .22), 7.); text('SHIBUYA', (c[0] + 7.1 * math.cos(a), c[1] + 7.1 * math.sin(a), 36.6), 2., (math.cos(a), math.sin(a)), (.85, .02, .22), 7.)
    for k, ang in ((0, -36), (2, 24)):                                        # 円筒に沿う縦長の広告
        q = [(c[0] + 7.1 * math.cos(math.radians(ang + t)), c[1] + 7.1 * math.sin(math.radians(ang + t))) for t in (-18, 18)]; panel('s', k, *q, 15, 31, .5)
    panel('s', 1, (-177.31, -14.45), (-157, -8), 12, 24)
    # QFRONT: ガラスの曲面と大型ビジョン
    P, h = B(136691386); prism(P, 5, h - 6, fac('q'), parapet=5.5); prism(P, 0, 5, fac('shop')); Q = ccw(P)
    for i, (a, b) in enumerate(zip(Q, Q[1:] + Q[:1])):
        if a[1] < 45 and b[1] < 45 and -36 < min(a[0], b[0]): SCR.append((a, b))
    for a, b in SCR: ACC_SCREEN(a, b, 13, 33)
    text('QFRONT', (-9, 30.4 - .8, 41.5), 3.6, (.15, -1), (.95, .95, .95), 6.)
    for i in range(0, 5): box(mat('frame', (.06, .06, .065), .6, .3), (-15 + i * 3, 46 - i), (.97, -.25), 26 - i * 3, .35, h - 1 + .4 * i, h - .6 + .4 * i)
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
    text('MAGNET', (23.6, 13.9, 27), 2.6, (-.79, -.61), (.95, .95, .95), 6.); text('SHIBUYA109', (23.6, 13.9, 24), 1.2, (-.79, -.61), (.95, .95, .95), 6.)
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
    prism([(-8, 78), (5, 74.5), (8.4, 88), (-5, 91)], 30, 43, fac('white')); flat(mat('green_roof', (.10, .26, .16), .9), [(-40, 82), (-14, 72), (-9, 90), (-34, 97)], 30.06)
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
    text('Hikarie', (228, -52, 31), 5, (-.95, -.3), (.95, .95, .95), 6.)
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
    P, h = B(1333409445); prism(P, 5.4, 6.4, CONC(), mat('pave', (.50, .47, .43), .85))
    for q in ck.obb(P)[:1]:
        for k in range(-2, 3): box(CONC(), q + np.array([k * 9., k * 2.]), (1, 0), 1.2, 1.2, 0, 5.4)
    done = {55895868, 136691386, 60739635, 116806281, 136690966, 55896465, 136692137, 136587834, 114755219, 116710254, 136691389, 155807221, 617560918, 204091879, 87250190, 54500467, 55441040, 55588118, 521438304, 1200029947, 1200029949, 1238520570, 451564412, 1031373713, 355250634, 1333409445}
    # JR渋谷駅の駅舎(線路の上)
    for i in (904652357,):
        P, h = B(i); prism(P, 0, 5.6, fac('station')); prism(P, 10.5, 13.5, fac('station'), mat('roof_w', (.62, .63, .64), .5, .3)); flat(mat('roof_w'), P, 10.5); done.add(i)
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
    keys = ['white', 'grey', 'beige', 'dark', 'brick', 'band', 'white', 'grey']
    for b in C['buildings']:
        m = np.mean(b['p'], 0)
        if b['id'] in done or not math.hypot(*(m - (-20, 20))) < 150: continue
        done.add(b['id']); r2 = random.Random(b['id']); f = r2.choice(keys)
        if b['h'] > 7: prism(b['p'], 4.2, b['h'], fac(f), parapet=.9); prism(b['p'], 0, 4.2, fac('shop')); roofstuff(b['p'], b['h'], r2)
        else: prism(b['p'], 0, b['h'], fac('shop' if b['h'] > 3 else 'station'), mat('roof_w', (.62, .63, .64), .5, .3))
    return done


SCR = []; lamp_red = []


def ACC_SCREEN(a, b, z0, z1):
    """QFRONT のビジョン: 曲面を1枚の絵としてつなぐ"""
    tot = sum(math.dist(*s) for s in SCR); i = SCR.index((a, b)); s0 = sum(math.dist(*s) for s in SCR[:i]) / tot; s1 = s0 + math.dist(a, b) / tot
    n = np.array([b[1] - a[1], a[0] - b[0]]) / math.dist(a, b) * .3; t = tile('s', 5); x0, x1 = t[0][0], t[1][0]; y0, y1 = t[0][1], t[2][1]; u0, u1 = x0 + (x1 - x0) * s0, x0 + (x1 - x0) * s1
    quad(SM['s'](), [(a[0] + n[0], a[1] + n[1], z0), (b[0] + n[0], b[1] + n[1], z0), (b[0] + n[0], b[1] + n[1], z1), (a[0] + n[0], a[1] + n[1], z1)], [(u0, y0), (u1, y0), (u1, y1), (u0, y1)])


# ---------------------------------------------------------------- 交差点・広場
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
    a, b = np.array(a, float), np.array(b, float); L = math.dist(a, b); d = (b - a) / L; n = np.array([-d[1], d[0]]); m = mat('paint', (.80, .80, .78), .7)
    for s in np.arange(.2, L - .45, .9):
        p, q = a + d * s, a + d * (s + .45); quad(m, [(*(p - n * w / 2), z), (*(q - n * w / 2), z), (*(q + n * w / 2), z), (*(p + n * w / 2), z)])


def ground():
    x0, x1, y0, y1 = ZONE; asp = ck.ground_material(ck.Ctx(None, 1, NIGHT, HOUR, 0), 'sb_asphalt', (.085, .085, .09), .78); pave = ck.ground_material(ck.Ctx(None, 1, NIGHT, HOUR, 0), 'sb_pave', (.36, .32, .29), .8)
    plaza = ck.ground_material(ck.Ctx(None, 1, NIGHT, HOUR, 0), 'sb_plaza', (.33, .22, .18), .8); flat(asp, [(x0 - 8, y0 - 6), (x1 + 6, y0 - 6), (x1 + 6, y1 + 2), (x0 - 8, y1 + 2)], .012)
    for k, P in SIDEWALK.items():
        prism(P, 0, .15, CONC(), plaza if k == 'se' else pave)
        Q = ccw(P); ty = mat('tactile', (.72, .52, .05), .8)                  # 縁石ぞいの点字ブロック
        for a, b in zip(Q, Q[1:] + Q[:1]):
            if min(abs(a[0] - b[0]), abs(a[1] - b[1])) < .3 and math.dist(a, b) > 40: continue
            a, b = np.array(a), np.array(b); d = (b - a) / math.dist(a, b); n = np.array([-d[1], d[0]]); quad(ty, [(*(a + n * .9), .156), (*(b + n * .9), .156), (*(b + n * 1.2), .156), (*(a + n * 1.2), .156)])
    for a, b, w in CROSS: zebra(a, b, w)
    p = mat('paint', (.80, .80, .78), .7)                                      # 停止線
    for a, b in (((-34.6, 5.5), (-33.2, 12)), ((2.4, 24), (8.6, 22.8)), ((25, -5), (24.2, -12)), ((-26, -24.6), (-19.5, -26.6))):
        d = np.subtract(b, a) / math.dist(a, b); n = np.array([-d[1], d[0]]) * .22; quad(p, [(*(np.array(a) - n), .022), (*(np.array(b) - n), .022), (*(np.array(b) + n), .022), (*(np.array(a) + n), .022)])
    red = mat('buslane', (.30, .07, .05), .85); flat(red, [(-34, 6.2), (-46, 7.8), (-46, 10.8), (-34, 9.4)], .018)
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
            ribbon(mat('pave', (.50, .47, .43), .85), S, 4., 5.3, 6., side=side)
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


def cars():
    M = [(car_mesh('white', (.75, .76, .77)), 5), (car_mesh('black', (.02, .02, .025)), 5), (car_mesh('silver', (.42, .44, .46)), 3), (car_mesh('red', (.42, .03, .03)), 1), (car_mesh('blue', (.04, .10, .30)), 1),
         (car_mesh('taxi', (.03, .035, .09), 4.4, 1.7, 1.72, taxi=True), 7), (car_mesh('van', (.78, .78, .77), 4.7, 1.7, 1.95), 3)]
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
                    if math.hypot(*(q - (0, -2))) > 27 and all(math.dist(q, p) > (9 if big else 6.2) for p in used[-400:]):
                        put(R.choice(bus) if big else R.choices([m for m, _ in M], W)[0], q[0], q[1], .02, math.atan2(-d[0], d[1])); used.append(tuple(q)); n += 1
                    i += R.choice([7.5, 9, 14, 24, 40]) + (6 if big else 0)
    for x, y, a in ((-20.5, -40, .25), (-24.5, -56, .25), (-30, -47, 2.95)): put(bus[n % 2], x, y, .02, -a); n += 1
    log('cars', n)


def people():
    skin = mat('skin', (.55, .36, .26), .6); hair = mat('hair', (.02, .016, .014), .5); V = []
    for i in range(14):
        top = mat('cl%d' % i, [(.03, .03, .035), (.30, .30, .31), (.08, .09, .16), (.45, .40, .32), (.62, .62, .60), (.25, .05, .05), (.05, .12, .09)][i % 7], .85); leg = mat('lg%d' % (i % 4), [(.03, .03, .04), (.07, .09, .17), (.22, .19, .15), (.02, .02, .02)][i % 4], .85)
        s = .16 + .1 * (i % 3) / 2; lg = 1. if i % 2 else .8
        P = [(top, (0, 0, 1.12), (.42, .25, .62), .86), (top, (0, 0, .82), (.40, .26, .26), .95), (skin, (0, .01, 1.56), (.16, .18, .22), .9), (hair, (0, -.02, 1.64), (.20, .22, .16), .8), (hair, (0, -.09, 1.52 if i % 2 else 1.46), (.19, .07, .24 if i % 2 else .38), 1.)]
        for sg in (-1, 1): P += [(leg, (sg * .10, sg * s * .8, .42), (.15, .17, .78), 1.05), (hair, (sg * .10, sg * s + .04, .05), (.11, .27, .1), .8), (top, (sg * .26, -sg * s * .5, 1.12), (.11, .13, .58), .9), (skin, (sg * .26, -sg * s * .55, .80), (.08, .09, .1), .9)]
        if i % 3 == 0: P.append((mat('bag%d' % (i % 5), (.10, .07, .05), .7), (0, -.2, 1.12), (.30, .17, .42), .9))
        me = mesh_from('person%d' % i, P); V.append(me)
    blk = [np.array(b['p']) for b in C['buildings'] if math.hypot(*np.mean(b['p'], 0)) < 420]; bb = [(P.min(0) - .4, P.max(0) + .4) for P in blk]

    def ok(x, y):
        for P, (lo, hi) in zip(blk, bb):
            if lo[0] < x < hi[0] and lo[1] < y < hi[1] and bool(ck.points_in_poly(P, np.array([x]), np.array([y]))[0]): return False
        return True
    n = 0; g = lambda s: R.gauss(0, s)
    for a, b, w in CROSS:                                                      # 渡っている人
        L = math.dist(a, b); ang = math.atan2(-(b[0] - a[0]), b[1] - a[1])
        for _ in range(int(L * w * .42)):
            t = R.random(); x = a[0] + (b[0] - a[0]) * t; y = a[1] + (b[1] - a[1]) * t; o = R.uniform(-.55, .55) * w; x += math.cos(ang) * o; y += math.sin(ang) * o
            put(R.choice(V), x, y, .02, ang + (math.pi if R.random() < .5 else 0) + g(.2), R.uniform(.92, 1.05)); n += 1
    for _ in range(70): put(R.choice(V), -5 + g(8), -2 + g(6), .02, R.uniform(0, 6.3), R.uniform(.92, 1.05)); n += 1
    for k, dens in (('nw', .075), ('ne', .06), ('se', .085), ('sw', .06)):     # 歩道・ハチ公前
        P = np.array(SIDEWALK[k]); lo, hi = P.min(0) + .6, P.max(0) - .6; tgt = int(ck.poly_area(P) * dens); m = 0; it = 0
        while m < tgt and it < tgt * 12:
            it += 1; x, y = R.uniform(lo[0], hi[0]), R.uniform(lo[1], hi[1])
            if not ck.points_in_poly(P, np.array([x]), np.array([y]))[0] or not ok(x, y) or R.random() > math.exp(-math.hypot(x, y) / 55): continue
            put(R.choice(V), x, y, .15, R.uniform(0, 6.3), R.uniform(.92, 1.05)); m += 1
        n += m
    for r in C['roads']:                                                       # センター街などの歩行者道・大通りの歩道
        S = ck.resample(r['p'], 2.); near = np.hypot(*S.T).min()
        if near > 380: continue
        ped = r['c'] == 'pedestrian'
        for a, b in zip(S, S[1:]):
            for _ in range(np.random.RandomState(int(abs(a[0] * 97 + a[1] * 31)) % 99991).poisson(1.1 if ped else .35 if r['c'] in ('primary', 'secondary', 'tertiary') else .18)):
                d = (b - a) / (math.dist(a, b) + 1e-9); o = R.uniform(-.4, .4) * r['w'] if ped or r['c'] in ('residential', 'unclassified', 'living_street') else R.choice((-1, 1)) * (r['w'] / 2 + R.uniform(1., 2.6)); q = a + np.array([-d[1], d[0]]) * o
                if ZONE[0] < q[0] < ZONE[1] and ZONE[2] < q[1] < ZONE[3] and not ped or not ok(*q): continue
                put(R.choice(V), q[0], q[1], .08, math.atan2(-d[0], d[1]) + (math.pi if R.random() < .5 else 0) + g(.2), R.uniform(.92, 1.05)); n += 1
    log('people', n)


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
    m = mat('lamp', (1., .9, .75), .4, 0., 30. if NIGHT else 0.); g = mat('steel', (.3, .31, .32), .5, .6)
    for x, y in ((-60, 13.5), (-44, 13), (-30, 13.2), (-10, 16), (1.5, 33), (6, 55), (16.5, 24), (22, 48), (24, 4.8), (38, 4), (12, -16), (30, -15), (4.5, -30), (0, -52), (-34, -12), (-32, -34), (-38, -50), (-56, -4), (-13, -38), (-20, -55), (28, -34), (36, -58), (18, -60)):
        box(g, (x, y), (1, 0), .16, .16, .1, 7.8); box(m, (x, y), (1, 0), .7, .7, 7.8, 8.05)
        if NIGHT:
            l = bpy.data.lights.new('st', 'POINT'); l.energy = 420; l.color = (1., .84, .64); l.shadow_soft_size = .4; o = bpy.data.objects.new('st', l); o.location = (x, y, 7.4); bpy.context.scene.collection.objects.link(o)
    if NIGHT:
        for p in lamp_red: box(mat('red', (.3, .01, .01), .5, 0., 60., (1., .03, .02)), p[:2], (1, 0), .7, .7, p[2], p[2] + .7)


# ---------------------------------------------------------------- 光・カメラ
def world():
    sc = bpy.context.scene; w = bpy.data.worlds.new('w'); sc.world = w
    try: w.use_nodes = True
    except Exception: pass
    nt = w.node_tree; bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None) or nt.nodes.new('ShaderNodeBackground'); out = next((n for n in nt.nodes if n.type == 'OUTPUT_WORLD'), None) or nt.nodes.new('ShaderNodeOutputWorld'); nt.links.new(bg.outputs[0], out.inputs[0])
    if NIGHT:
        nb = bk.NB(nt); tc = nb.node('ShaderNodeTexCoord'); _, _, z = nb.sep(tc.outputs['Generated']); nt.links.new(nb.vmix(nb.rgb((.10, .075, .085)), nb.rgb((.008, .012, .030)), nb.sstep(z, 0., .35)), bg.inputs[0]); bg.inputs[1].default_value = .55
    else:
        sk = nt.nodes.new('ShaderNodeTexSky')
        for t in ('MULTIPLE_SCATTERING', 'NISHITA'):
            try: sk.sky_type = t; break
            except TypeError: pass
        sk.sun_disc = False; sk.sun_elevation = math.radians(38); sk.sun_rotation = math.radians(225); nt.links.new(sk.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .11
        l = bpy.data.lights.new('sun', 'SUN'); l.energy = 3.6; l.angle = math.radians(.6); l.color = (1., .93, .84); o = bpy.data.objects.new('sun', l); sc.collection.objects.link(o); o.rotation_euler = Vector((.62, .55, -.70)).to_track_quat('-Z', 'Y').to_euler()          # 南西から差す


VIEWS = {  # 位置, 注視点, 縦画角
    'aerial': ((118, -128, 205), (-34, 34, 0), 36), 'crossing': ((44, -46, 62), (-14, 14, 8), 44), 'street': ((15, -31, 3.4), (-24, 24, 13.5), 58),
    'dogenzaka': ((-22, 5.5, 6.), (-137, 7, 22), 40), 'skyline': ((-330, 470, 330), (90, -90, 60), 40), 'center': ((-14, 9, 3.), (-62, 62, 11), 55)}


def render():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; cy.samples = SAMPLES; cy.use_adaptive_sampling = True; cy.use_denoising = True; cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.sample_clamp_indirect = 6.
    try: cy.denoiser = 'OPENIMAGEDENOISE'
    except TypeError: pass
    sc.render.resolution_x = WIDTH; sc.render.resolution_y = WIDTH * 9 // 16; sc.render.resolution_percentage = 100; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = .3 if NIGHT else 0.
    for k in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try: sc.view_settings.look = k; break
        except TypeError: pass
    cams = {}
    for k, (p, t, f) in VIEWS.items():
        cd = bpy.data.cameras.new(k); cd.sensor_fit = 'VERTICAL'; cd.angle = math.radians(f); cd.clip_start = .1; cd.clip_end = 6000; o = bpy.data.objects.new('Cam_' + k, cd); sc.collection.objects.link(o); o.location = p; o.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cams[k] = o
    sc.camera = cams['aerial']; sc['credit'] = '地図データ: © OpenStreetMap contributors (ODbL)'
    bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/shibuya_{MODE}.blend', compress=True)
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
        if ZONE[0] < p[0] < ZONE[1] and ZONE[2] < p[1] < ZONE[3]:
            if len(run) > 1: cut['roads'].append(dict(r, p=run))
            run = []
        else: run.append([float(p[0]), float(p[1])])
    if len(run) > 1: cut['roads'].append(dict(r, p=run))
hp = [np.array(BLD[i]['p']) for i in hand]
cut['trees'] = [t for t in C['trees'] if not any(ck.points_in_poly(P, np.array([t[0]]), np.array([t[1]]))[0] for P in hp)] + [[-36, -14, 9.], [-37, -20, 10.], [-38.5, -33, 8.], [30, -30, 11.], [22, -26, 9.], [-60, 13, 8.], [-46, 12.6, 8.], [12, -44, 10.], [16, -52, 8.]]
plan = {}; pa = ck.plan_all
ck.plan_all = lambda *a, **k: plan.setdefault('p', pa(*a, **k))              # 看板を付けるため、街ビルダーが決めた建物の位置を受け取る
root = ck.build_city(cut, (0., 0.), 1150., [(0, 0), (-150, 10), (-60, 110), (20, 150)], hour=HOUR, seed=1, ground_z=0., emit=5., viaduct=False,
                     detail_policy=dict(near=60, mid=260, max_near=6, max_mid=70, houses=1200., street_far=330., street_mid=140., far_fence_dist=160., max_street_mid_m=900., tree_dist=1200.), street_emit=25., obs_emit=40.)
assert sum(ck.last_stats['detail_counts'].values()) > 1500, ck.last_stats['detail_counts']
ground(); rails(); highway(); signs(plan['p'], hand); night_lights(); flush(ROOT); cars(); people(); world()
json.dump(dict(city=ck.last_stats, hand=len(hand), objects=len(bpy.data.objects)), open(f'{OUT}/stats_{MODE}.json', 'w'), ensure_ascii=False, indent=1, default=float)
render(); log('done')
