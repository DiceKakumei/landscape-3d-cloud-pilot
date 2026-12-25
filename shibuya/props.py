"""道ばたの小物と屋上の設備。全部 Python の形状計算で作る(生成AIは使わない)。配管・制御盤・点検口・計器・ベンチ・草木・立て看板の一部は、アセット庫の自作部品(props_parts.py)を色替えして使う。文字は一般的な語と地名だけ。
  roof(poly, z, rng, k, H)      1つの屋上に設備を置く(roofstuff の置き換え)
  street(C, root, night, H)     交差点まわりに小物を並べる -> [(x, y, 半径)] 人がよける場所
  signal(p, f, n, H)            信号機
  billboard(a, b, z0, z1, H)    広告板 a→b の裏の鉄骨・点検通路・投光器
  report()                      面数を数えて上限を確かめる
H に要るもの: ROOT, NIGHT, SIDEWALK, CROSS, VIEWS, ZONE, J109。 あれば使う: TREES(木の [x, y, 高さ])
形の約束: 単位 m、足元 z=0、正面=+Y(人の形と同じ)。同じ物は1つのメッシュを使い回す。"""
import bpy, math, random
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import building_kit as bk
import city_kit as ck
import props_parts as pp
import real as rl

TAU = math.tau
ENTRANCES = {142438894: 'A7', 142438895: 'A6', 155807209: 'A8', 155807210: 'A2', 155807211: 'A5', 155807215: 'A9'}      # 地下出入口の上屋。街側はこの建物を作らない
KEEP_ROOF = [[(-93.6, 37.4), (-84.4, 36.6), (-83.4, 48), (-92.6, 48.8)], [(-8.5, 77.5), (5.5, 74), (9, 88.5), (-5.5, 91.5)]] + [[(x + r * math.cos(i / 12 * TAU), y + r * math.sin(i / 12 * TAU)) for i in range(12)] for x, y, r in ((-137., 5.6, 7.6), (-42.4, 28.6, 5.6))]      # 屋上に別の塔が立つ所
LAMPS = [(-60, 13.5), (-44, 13), (-30, 13.2), (-10, 16), (1.5, 33), (6, 55), (16.5, 24), (22, 48), (24, 4.8), (38, 4), (12, -16), (30, -15), (4.5, -30), (0, -52), (-34, -12), (-32, -34), (-38, -50), (-56, -4), (-13, -38), (-20, -55), (28, -34), (36, -58), (18, -60)]      # night_lights() と同じ場所
DOG = (3.2, -47.)

# ---------------------------------------------------------------- 材質: (色, 粗さ, 金属, 夜の光, 昼の光, 汚れ)
T = dict(
    ac=((.47, .48, .455), .5, .1, 0, 0, .5), ac2=((.38, .375, .335), .55, .1, 0, 0, .7), fin=((.10, .105, .11), .5, .5, 0, 0, .3), dark=((.022, .022, .024), .6, 0, 0, 0, 0), black=((.012, .012, .013), .35, 0, 0, 0, 0),
    steel=((.36, .37, .38), .42, .7, 0, 0, .5), galv=((.42, .44, .45), .45, .75, 0, 0, .35), rust=((.20, .105, .055), .85, .1, 0, 0, .8), lag=((.50, .51, .52), .36, .8, 0, 0, .3), white=((.64, .64, .62), .45, 0, 0, 0, .3), frp=((.50, .48, .385), .5, 0, 0, 0, .6),
    conc=((.31, .305, .285), .88, 0, 0, 0, .7), granite=((.36, .35, .34), .55, 0, 0, 0, .5), cub=((.44, .43, .355), .45, .2, 0, 0, .5), green=((.055, .16, .10), .5, .1, 0, 0, .4), olive=((.30, .33, .25), .5, .2, 0, 0, .4), rail=((.60, .62, .62), .38, .6, 0, 0, .25),
    r_green=((.095, .19, .13), .8, 0, 0, 0, 1.), r_grey=((.17, .175, .18), .85, 0, 0, 0, 1.), r_conc=((.215, .205, .18), .9, 0, 0, 0, 1.), r_sheet=((.115, .12, .125), .8, 0, 0, 0, 1.), r_silver=((.30, .315, .325), .5, .25, 0, 0, 1.), joint=((.05, .05, .048), .9, 0, 0, 0, 0), wet=((.07, .07, .068), .35, 0, 0, 0, .3),
    wallw=((.60, .60, .57), .8, 0, 0, 0, .8), wallg=((.36, .37, .37), .8, 0, 0, 0, .8), wallb=((.44, .37, .29), .8, 0, 0, 0, .8), door=((.30, .33, .35), .45, .3, 0, 0, .5), copper=((.10, .09, .08), .7, 0, 0, 0, .3), wood=((.27, .16, .085), .75, 0, 0, 0, .6), soil=((.075, .05, .032), .95, 0, 0, 0, .5),
    red=((.62, .035, .03), .4, 0, 0, 0, .2), blue=((.02, .10, .42), .4, 0, 0, 0, .2), yellow=((.80, .52, .03), .5, 0, 0, 0, .3), orange=((.85, .17, .03), .5, 0, 0, 0, .3), teal=((.05, .33, .34), .5, 0, 0, 0, .2), navy=((.03, .045, .10), .5, 0, 0, 0, .2), cream=((.72, .66, .52), .6, 0, 0, 0, .3), pole=((.115, .10, .085), .42, .55, 0, 0, .3), brown=((.16, .10, .065), .5, .3, 0, 0, .3),
    card=((.42, .28, .155), .9, 0, 0, 0, .4), cloth_r=((.55, .05, .04), .85, 0, 0, 0, .4), cloth_g=((.05, .20, .12), .85, 0, 0, 0, .4), cloth_n=((.04, .06, .14), .85, 0, 0, 0, .4), cloth_w=((.72, .70, .64), .85, 0, 0, 0, .4), rubber=((.03, .03, .03), .85, 0, 0, 0, 0), iron=((.13, .125, .12), .5, .8, 0, 0, .6), tact=((.74, .50, .06), .7, 0, 0, 0, .4),
    glass=((.30, .36, .37), .06, .2, 0, 0, 0), roofpc=((.62, .68, .70), .25, 0, .25, 0, .2), l_white=((.92, .95, 1.), .3, 0, 7., .25, 0), l_warm=((1., .80, .55), .35, 0, 9., .2, 0), l_face=((.90, .92, .92), .3, 0, 1.1, .1, 0), l_map1=((.62, .58, .46), .4, 0, .9, .05, 0), l_map2=((.50, .55, .58), .4, 0, .9, .05, 0), l_blue=((.03, .14, .50), .35, 0, 1.6, .05, 0), l_yel=((.85, .55, .05), .35, 0, 1.6, .05, 0), l_red=((.80, .04, .03), .35, 0, 1.8, .05, 0),
    s_green=((.01, .75, .48), .3, 0, 5., 1.6, 0), s_red=((.95, .02, .01), .3, 0, 5., 1.6, 0), chalk=((.03, .085, .055), .85, 0, 0, 0, .3), brass=((.42, .30, .13), .4, .8, 0, 0, .4), s_off=((.05, .045, .035), .25, 0, 0, 0, 0), flood=((1., .96, .88), .3, 0, 14., 0, 0), led_o=((1., .38, .04), .4, 0, 5., 1.2, 0), can1=((.70, .05, .04), .3, .3, 0, 0, 0), can2=((.05, .20, .55), .3, .3, 0, 0, 0), can3=((.10, .38, .12), .3, .3, 0, 0, 0), can4=((.78, .74, .62), .3, .2, 0, 0, 0), can5=((.10, .06, .04), .3, .3, 0, 0, 0))
RUST = dict(ac=.35, ac2=.5, galv=.35, steel=.5, frp=.3, cub=.3, olive=.3, rail=.3, wallw=.25, wallg=.25)
rl.MEAN.setdefault('roof', .094)
MT = {}


def M(k, night):
    if k in MT: return MT[k]
    if k in ('leaf', 'bronze'): m = MT[k] = leaf() if k == 'leaf' else bronze(); return m
    c, ro, me, en, ed, dirt = T[k]; m, nt, out = bk.new_material('pr_' + k); nb = bk.NB(nt); q = nb.m; b = bk.principled(nt, Roughness=ro, Metallic=me); nt.links.new(b.outputs[0], out.inputs[0]); b.inputs['Base Color'].default_value = (*c, 1)
    if en: b.inputs['Emission Color'].default_value = (*c, 1); b.inputs['Emission Strength'].default_value = en if night else ed
    if dirt:                                                                   # 雨だれ・ほこり・物ごとの色の差
        g = nb.node('ShaderNodeNewGeometry').outputs['Position']; r = nb.node('ShaderNodeObjectInfo').outputs['Random']; roof = k.startswith('r_')
        a, f = nb.noise(g, .35 if roof else 1.3, 6., .65), nb.noise(nb.vop('MULTIPLY', g, nb.rgb((7., 7., 1.4))), 1., 5., .6); d = q('MULTIPLY', q('ADD', q('MULTIPLY', nb.sstep(a, .45, .68), .6), q('MULTIPLY', nb.sstep(f, .50, .75), .4)), dirt * .55)
        col = nb.vscale(nb.rgb(c), q('ADD', .90 - .12 * dirt, q('MULTIPLY', r, .22 * dirt))); col = nb.vmix(col, nb.vop('MULTIPLY', col, nb.rgb((.42, .36, .29))), d)
        if k in RUST: col = nb.vmix(col, nb.rgb((.16, .07, .03)), q('MULTIPLY', q('MULTIPLY', nb.sstep(nb.noise(nb.vop('MULTIPLY', g, nb.rgb((11., 11., .55))), 1., 3., .5), .60, .74), nb.sstep(a, .50, .66)), RUST[k]))              # 縦に垂れるさび
        if roof or k == 'conc': L = rl.lum(nb, 'concrete' if k in ('conc', 'r_conc') else 'roof', nb.vscale(g, 1 / 6. if roof else 1 / 2.5)); col = nb.vscale(col, L); k == 'conc' and nt.links.new(rl.bevel(nb), b.inputs['Normal'])                                                    # 素材写真のむらだけを使う
        nt.links.new(col, b.inputs['Base Color']); nt.links.new(q('ADD', ro - .06, q('MULTIPLY', f, .16)), b.inputs['Roughness'])
    MT[k] = m; return m


def leaf():
    m, nt, out = bk.new_material('pr_leaf'); nb = bk.NB(nt); g = nb.node('ShaderNodeNewGeometry'); r = nb.node('ShaderNodeObjectInfo').outputs['Random']; c = nb.vscale(nb.vmix(nb.rgb((.045, .10, .022)), nb.rgb((.13, .15, .035)), r), nb.m('ADD', .45, g.outputs['Random Per Island'])); b = bk.principled(nt, Roughness=.5); nt.links.new(c, b.inputs['Base Color']); nt.links.new(b.outputs[0], out.inputs[0]); return m


def bronze():
    m, nt, out = bk.new_material('pr_bronze'); nb = bk.NB(nt); q = nb.m; g = nb.node('ShaderNodeNewGeometry'); P = g.outputs['Position']; n = nb.noise(P, 26., 6., .65); fur = nb.noise(nb.vop('MULTIPLY', P, nb.rgb((60., 60., 14.))), 1., 4.); e = nb.sstep(g.outputs['Pointiness'], .47, .56)
    c = nb.vmix(nb.vmix(nb.rgb((.035, .030, .026)), nb.rgb((.10, .078, .052)), e), nb.rgb((.09, .115, .095)), q('MULTIPLY', nb.sstep(n, .55, .72), .45)); b = bk.principled(nt, Roughness=.42, Metallic=.75); nt.links.new(c, b.inputs['Base Color']); u = nt.nodes.new('ShaderNodeBump'); u.inputs['Distance'].default_value = .006; nt.links.new(q('ADD', fur, n), u.inputs['Height']); nt.links.new(u.outputs[0], b.inputs['Normal']); nt.links.new(b.outputs[0], out.inputs[0]); return m


# ---------------------------------------------------------------- 形をためる
def elbows(P, r):
    """折れ線の 35 度を超える角を、曲げ半径 2r 以上(短い区間では長さの45%まで)の円弧にする"""
    P = [np.array(p, float) for p in P]; Q = [P[0]]
    for a, p, b in zip(P, P[1:], P[2:]):
        u, v = p - a, b - p; m, n = np.linalg.norm(u), np.linalg.norm(v); u, v = u / m, v / n; t = math.acos(max(-1, min(1, float(u @ v))))
        if t < .61 or t > 3.: Q.append(p); continue
        k = min(max(2.2 * r, .03) * math.tan(t / 2), .45 * m, .45 * n); A, B = p - u * k, p + v * k; Q += [A * (1 - w) ** 2 + p * 2 * w * (1 - w) + B * w * w for w in (np.linspace(0, 1, 6 if r > .025 else 4))]
    return Q + [P[-1]]


PMAT = dict(steel_dark='steel', steel='galv', brass_ox='brass', brass_pol='galv', cabinet='ac', void='dark', screen='glass', led_g='s_green', led_r='s_off', led_t='l_blue', gauge_w='white', ink='black', wood_d='wood', leaf1='leaf', leaf2='leaf', leaf3='leaf', stem='leaf', aw_cream='cream', cream='white', pipe_a='lag', pipe_b='green', pipe_c='galv')


class G:
    def __init__(s): s.V, s.F, s.I, s.S, s.K, s.n = [], [], [], [], [], 0

    def add(s, m, V, F, smooth=False):
        if m not in s.K: s.K.append(m)
        s.V += [tuple(map(float, v)) for v in V]; s.F += [tuple(i + s.n for i in f) for f in F]; s.I += [s.K.index(m)] * len(F); s.S += [smooth] * len(F); s.n += len(V)

    def box(s, m, c, d, r=.008, rz=0.):
        """中心 c、寸法 d、角を r 落とした箱"""
        h = [x / 2 for x in d]; r = min(r, min(h) * .6); C_, S_ = math.cos(rz), math.sin(rz); W = lambda x, y, z: (c[0] + x * C_ - y * S_, c[1] + x * S_ + y * C_, c[2] + z)
        if r < 1e-4:
            V = [W(x * h[0], y * h[1], z * h[2]) for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; s.add(m, V, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); return
        V, ix = [], {}
        for x in (-1, 1):
            for y in (-1, 1):
                for z in (-1, 1):
                    for a in range(3): ix[x, y, z, a] = len(V); V.append(W(*[k * (h[i] - (0 if i == a else r)) for i, k in enumerate((x, y, z))]))
        F = []
        for a in range(3):
            b, e = (a + 1) % 3, (a + 2) % 3
            for t in (-1, 1):
                def k(p, q, ax=a, t=t, a=a, b=b, e=e): v = [0, 0, 0]; v[a] = t; v[b] = p; v[e] = q; return ix[(*v, ax)]
                f = [k(-1, -1), k(1, -1), k(1, 1), k(-1, 1)]; F.append(f if t > 0 else f[::-1])
                for u in (-1, 1):                                              # 稜線(軸 e の向き)
                    v = [0, 0, 0]; v[a] = t; v[b] = u; lo, hi = list(v), list(v); lo[e] = -1; hi[e] = 1; f = [ix[(*lo, a)], ix[(*lo, b)], ix[(*hi, b)], ix[(*hi, a)]]; F.append(f if t * u > 0 else f[::-1])
        for x in (-1, 1):
            for y in (-1, 1):
                for z in (-1, 1): f = [ix[x, y, z, a] for a in range(3)]; F.append(f if x * y * z > 0 else f[::-1])
        s.add(m, V, F)

    def tube(s, m, P, r, n=8, cap=True, r1=None):
        """点の列に沿う丸棒"""
        P = elbows(P, r) if r >= .012 else [np.array(p, float) for p in P]; N = len(P); up = None; V = []
        for i, p in enumerate(P):
            t = P[min(i + 1, N - 1)] - P[max(i - 1, 0)]
            if 0 < i < N - 1: a, b = P[i] - P[i - 1], P[i + 1] - P[i]; t = a / np.linalg.norm(a) + b / np.linalg.norm(b)
            t = t / (np.linalg.norm(t) + 1e-12)
            if up is None: up = np.array((0, 0, 1.)) if abs(t[2]) < .9 else np.array((1., 0, 0))
            a = np.cross(up, t); a /= np.linalg.norm(a) + 1e-12; b = np.cross(t, a); up = b; q = r if r1 is None else r + (r1 - r) * i / (N - 1)
            V += [p + (a * math.cos(j / n * TAU) + b * math.sin(j / n * TAU)) * q for j in range(n)]
        s.add(m, V, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(N - 1) for j in range(n)], True)
        if cap: s.add(m, V[:n], [tuple(range(n))[::-1]]); s.add(m, V[-n:], [tuple(range(n))])

    def lathe(s, m, prof, c=(0, 0, 0), n=20, ax='z', smooth=True):
        """(半径, 高さ) の列を軸まわりに回す。ax='y' なら軸は +Y"""
        W = (lambda x, y, z: (c[0] + x, c[1] + y, c[2] + z)) if ax == 'z' else (lambda x, y, z: (c[0] - x, c[1] + z, c[2] + y)); k = len(prof)
        s.add(m, [W(r * math.cos(j / n * TAU), r * math.sin(j / n * TAU), h) for r, h in prof for j in range(n)], [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k - 1) for j in range(n)], smooth)

    def disc(s, m, c, r, n=20, ax='z', t=0.):
        """円板(厚み t。上面が c)"""
        if t: s.lathe(m, [(0, -t), (r, -t), (r, -.004), (r - .004, 0), (0, 0)], c, n, ax, False)
        else: s.lathe(m, [(r, 0), (0, 0)], c, n, ax, False)

    def ell(s, m, c, r, n=12, k=8):
        """楕円体"""
        V = [(c[0] + r[0] * math.sin(i / k * math.pi) * math.cos(j / n * TAU), c[1] + r[1] * math.sin(i / k * math.pi) * math.sin(j / n * TAU), c[2] - r[2] * math.cos(i / k * math.pi)) for i in range(k + 1) for j in range(n)]
        s.add(m, V, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k) for j in range(n)], True)

    def plate(s, m, P, y0, y1, c=(0, 0)):
        """XZ の多角形(正面から見て、x は右が負)を Y 方向に y0→y1 押し出す。正面は y1"""
        a = sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P))); P = P if a < 0 else P[::-1]; n = len(P)
        V = [(c[0] + x, y, c[1] + z) for y in (y0, y1) for x, z in P]; s.add(m, V, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)])

    def quad(s, m, P): s.add(m, P, [(0, 1, 2, 3)])

    def text(s, m, t, c, size, al='CENTER'):
        """文字。+Y を向く面に貼る(中心 c)"""
        V, F = glyph(t, al); s.add(m, [(c[0] - x * size, c[1], c[2] + z * size) for x, z in V], F)

    def join(s, o, loc=(0, 0, 0), rz=0., k=1.):
        """別の G を取り込む"""
        a, b = math.cos(rz) * k, math.sin(rz) * k
        for i, m in enumerate(o.K):
            f = [j for j, q in enumerate(o.I) if q == i]
            for sm in (False, True):
                g = [o.F[j] for j in f if o.S[j] == sm]
                if not g: continue
                u = sorted({v for q in g for v in q}); w = {v: j for j, v in enumerate(u)}; s.add(m, [(loc[0] + o.V[v][0] * a - o.V[v][1] * b, loc[1] + o.V[v][0] * b + o.V[v][1] * a, loc[2] + o.V[v][2] * k) for v in u], [tuple(w[v] for v in q) for q in g], sm)

    def parts(s, B, loc=(0, 0, 0), rz=0., k=1., cut=1e9, **mats):
        """アセット庫の部品(材質名→bmesh)を取り込む。cut より上は捨てる"""
        o = G()
        for m, bm in B.items():
            bm.normal_update(); bm.verts.index_update(); V = [tuple(v.co) for v in bm.verts]; m = mats.get(m) or PMAT.get(m, m); assert m in T or m == 'leaf', m
            for sm in (False, True): F = [tuple(v.index for v in f.verts) for f in bm.faces if max(v.co.z for v in f.verts) < cut and (len(f.verts) == 4 and sum(0 < e.calc_face_angle(0.) < .7 for e in f.edges) > 1) == sm]; F and o.add(m, V, F, sm)
            bm.free()
        B.clear(); s.join(o, loc, rz, k)                                       # join が使わない点を落とす

    def pipe(s, runs, fit=(), loc=(0, 0, 0), rz=0.):
        """pipekit の組み方(runs, fittings)で配管を組む"""
        sp = dict(runs=[dict(id=str(i), **r) for i, r in enumerate(runs)], fittings=list(fit)); bad = pp.check(sp); assert not bad, bad; s.parts(pp.build(sp).B, loc, rz)

    def mesh(s, name, night):
        me = bpy.data.meshes.new('pr_' + name); me.from_pydata(s.V, [], s.F); me.polygons.foreach_set('material_index', s.I); me.polygons.foreach_set('use_smooth', s.S); [me.materials.append(M(k, night)) for k in s.K]; me.update(); return me


GL = {}


def evaluated(o):
    """本編の重い場面を更新しないよう、別の場面で形を確定させる"""
    sc = bpy.data.scenes.new('pr_tmp'); sc.collection.objects.link(o); vl = sc.view_layers[0]; vl.update(); dg = vl.depsgraph; me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg); bpy.data.objects.remove(o); bpy.data.scenes.remove(sc); return me


def glyph(t, al):
    if (t, al) not in GL:
        cu = bpy.data.curves.new('pr_t', 'FONT'); cu.body = t; cu.size = 1.; cu.align_x = al; cu.align_y = 'CENTER'; cu.resolution_u = 2; me = evaluated(bpy.data.objects.new('pr_t', cu)); assert len(me.vertices), t; GL[t, al] = ([(v.co.x, v.co.y) for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); bpy.data.meshes.remove(me)
    return GL[t, al]


# ---------------------------------------------------------------- 使い回すメッシュと、置く処理
ME = {}; USE = {}; ITEMS = {}


def item(f): ITEMS[f.__name__] = f; return f


def mesh(key, H):
    """key = 'vrf' や ('vrf', 1)"""
    if key not in ME:
        nm, a = (key, ()) if isinstance(key, str) else (key[0], key[1:]); g = ITEMS[nm](*a)
        if isinstance(g, G): g = g.mesh('_'.join(map(str, (nm, *a))), H.NIGHT)
        assert len(g.polygons) <= 20000, (key, len(g.polygons)); ME[key] = g; USE[key] = 0
    return ME[key]


def put(key, H, x, y, z, rot=0., s=1.):
    me = mesh(key, H); USE[key] += 1; o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); o.location = (x, y, z); o.rotation_euler = (0, 0, rot); o.scale = (s,) * 3; o.parent = H.ROOT; return o


def once(g, name, H, loc=(0, 0, 0), rot=0.):
    """1か所だけの形"""
    k = '1_%s_%d' % (name, len(ME)); me = ME[k] = g.mesh(name, H.NIGHT); assert len(g.F) <= 20000, (name, len(g.F)); USE[k] = 1; o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); o.location = loc; o.rotation_euler = (0, 0, rot); o.parent = H.ROOT; return o


def report():
    F = {k: len(m.polygons) for k, m in ME.items()}; one = {k: n for k, n in F.items() if str(k).startswith('1_')}; sh = {('_'.join(map(str, k)) if isinstance(k, tuple) else k): (n, USE[k]) for k, n in F.items() if k not in one}
    tot = sum(F.values()); ex = sum(F[k] * USE[k] for k in F); assert max(F.values()) <= 20000 and tot <= 2000000, tot
    return dict(shared=sh, single=(len(one), sum(one.values())), unique_faces=tot, drawn_faces=ex, objects=sum(USE.values()))


face = lambda f: math.atan2(-f[0], f[1])                                         # 正面(+Y)を f の向きへ


# ================================================================ 屋上の設備
def fan_top(g, x, y, z, r, blades=5):
    """上吹きのファン: 筒・羽根・格子"""
    g.lathe('ac2', [(r + .05, 0), (r + .04, .07), (r + .015, .085), (r, .07), (r, -.10)], (x, y, z), 20); g.disc('dark', (x, y, z - .10), r, 20); g.lathe('fin', [(.09, -.09), (.09, -.01), (.07, .01), (0, .012)], (x, y, z), 10)
    for i in range(blades):
        a = i / blades * TAU; P = lambda q, w, h: (x + q * math.cos(a + w), y + q * math.sin(a + w), z + h); g.quad('fin', [P(.08, -.25, -.075), P(r * .96, -.10, -.085), P(r * .96, .62, -.02), P(.08, .5, -.03)])
    for q in (.28, .52, .76, 1.): g.tube('ac2', [(x + r * q * math.cos(i / 16 * TAU), y + r * q * math.sin(i / 16 * TAU), z + .075) for i in range(17)], .0045, 3, False)
    for i in range(8): a = i / 8 * TAU; g.tube('ac2', [(x, y, z + .078), (x + r * 1.02 * math.cos(a), y + r * 1.02 * math.sin(a), z + .078)], .005, 3, False)


@item
def vrf(v=0):
    """ビル用マルチ室外機: 幅0.93か1.24、奥行0.765、高さ1.66"""
    g = G(); w, d, h = (.93, 1.24)[v], .765, 1.66; b = .12; g.box('ac', (0, 0, b + (h - b) / 2), (w - .05, d - .05, h - b), .012)
    for x in (-1, 1):                                                          # 四隅の柱と架台
        for y in (-1, 1): g.box('ac', (x * (w / 2 - .03), y * (d / 2 - .03), b + (h - b) / 2), (.06, .06, h - b), .01)
        g.box('steel', (x * (w / 2 - .14), 0, .06), (.1, d + .16, .12), .006)
    g.box('ac', (0, 0, h - .02), (w, d, .05), .012)
    for sx, sy, L in ((0, -1, w), (1, 0, d), (-1, 0, d)):                       # 熱交換器の面と羽板
        P = lambda t, o, z: (sx * (w / 2 - .02 + o) + (t if sy else 0), sy * (d / 2 - .02 + o) + (t if sx else 0), z); D = lambda a, c: (c, a) if sx else (a, c); g.box('fin', P(0, .0, .95), (*D(L - .13, .01), 1.18), 0)
        for i in range(15): g.box('ac2', P(0, .008, .40 + i * .079), (*D(L - .12, .014), .012), 0)
        for t in (-L / 4, L / 4): g.box('ac', P(t, .010, .95), (*D(.02, .016), 1.18), 0)
    y = d / 2 - .022; g.box('ac', (-w * .21, y, .98), (w * .5, .02, 1.16), .006); g.box('ac', (w * .27, y, .98), (w * .36, .02, 1.16), .006); g.box('ac2', (0, y, .30), (w * .88, .016, .14), .005); g.box('blue', (w * .27, y + .012, 1.40), (.16, .004, .05), 0); g.box('white', (-w * .30, y + .012, 1.44), (.14, .004, .09), 0)
    for x in (-.35, -.05): g.box('dark', (x * w, y + .012, .98), (.02, .008, .10), .002)
    for x in ((0,) if v == 0 else (-.29, .29)): fan_top(g, x, 0, h, .33 if v == 0 else .255)
    for i, x in enumerate((-.12, 0)): g.tube('white', [(x, d / 2 - .02, .30), (x, d / 2 + .10, .30), (x, d / 2 + .13, .26), (x, d / 2 + .13, .06)], .028 - i * .008, 6)
    return g


@item
def split(v=0):
    """壁ぎわの小型室外機: 0.80×0.30×0.62"""
    g = G(); w, d, h = .80, .29, .62; z = .10
    for x in (-.25, .25): g.box('conc' if v == 0 else 'steel', (x, 0, z / 2), (.12, .38, z), .01)
    g.box('white' if v == 0 else 'ac2', (0, 0, z + h / 2), (w, d, h), .02); c = (.10, d / 2 + .004, z + .31); g.disc('dark', (c[0], c[1] + .001, c[2]), .235, 20, 'y')
    for i in range(3): a = i / 3 * TAU; P = lambda q, w_: (c[0] - q * math.cos(a + w_), c[1] + .004, c[2] + q * math.sin(a + w_)); g.quad('fin', [P(.05, -.3), P(.22, -.2), P(.22, .7), P(.05, .8)])
    for q in (.06, .11, .16, .21, .245): g.tube('white', [(c[0] + q * math.cos(i / 16 * TAU), c[1] + .018, c[2] + q * math.sin(i / 16 * TAU)) for i in range(17)], .004, 3, False)
    for i in range(6): a = i / 6 * TAU; g.tube('white', [(c[0], c[1] + .02, c[2]), (c[0] + .25 * math.cos(a), c[1] + .014, c[2] + .25 * math.sin(a))], .004, 3, False)
    for i in range(9): g.box('ac2', (-.402, 0, z + .10 + i * .05), (.008, d * .75, .012), 0)
    g.box('white', (-.30, d / 2 + .004, z + .31), (.16, .012, .54), .004); g.box('ac2', (-w / 2 - .02, -.05, z + .16), (.05, .12, .2), .01); g.tube('cream', [(-w / 2 - .03, -.05, z + .15), (-w / 2 - .10, -.05, z + .10), (-w / 2 - .10, -.16, .04), (-w / 2 - .10, -.30, .04)], .03, 6)
    return g


@item
def tower(v=0):
    """冷却塔。0=角形 1=丸形"""
    g = G()
    if v:
        g.lathe('frp', [(1.0, .75), (1.22, .80), (1.25, 1.0), (1.25, 1.35)], n=28); g.lathe('dark', [(1.12, 1.33), (1.12, 1.72)], n=28); g.lathe('frp', [(1.28, 1.70), (1.30, 1.78), (1.22, 2.05), (.92, 2.45), (.72, 2.58), (.70, 2.85), (.74, 2.88), (.66, 2.86), (.66, 2.5)], n=28); g.disc('dark', (0, 0, 2.62), .68, 24)
        for i in range(12): a = i / 12 * TAU; g.box('frp', (1.2 * math.cos(a), 1.2 * math.sin(a), 1.53), (.10, .03, .44), .004, a)
        for i in range(4): a = i / 4 * TAU; P = lambda q, w: (q * math.cos(a + w), q * math.sin(a + w), 2.66 + .10 * w); g.quad('galv', [P(.10, -.4), P(.63, -.12), P(.63, .25), P(.10, .6)])
        for i in range(3): a = i / 3 * TAU + .4; g.tube('galv', [(.1 * math.cos(a), .1 * math.sin(a), 2.92), (.73 * math.cos(a), .73 * math.sin(a), 2.88), (1.26 * math.cos(a), 1.26 * math.sin(a), 1.8)], .014, 5)
        g.lathe('galv', [(.16, 2.72), (.16, 2.95), (0, 2.96)], n=12)
        for i in range(6): a = i / 6 * TAU; g.tube('steel', [(1.05 * math.cos(a), 1.05 * math.sin(a), 0), (1.05 * math.cos(a), 1.05 * math.sin(a), .8)], .04, 6)
        for q in (1.05,): g.tube('steel', [(q * math.cos(i / 24 * TAU), q * math.sin(i / 24 * TAU), .72) for i in range(25)], .04, 5, False)
        x, zt = 1.36, 2.1
    else:
        g.box('frp', (0, 0, 1.5), (2.2, 2.2, 2.1), .03); g.box('galv', (0, 0, 2.6), (2.36, 2.36, .12), .02)
        for sx, sy in ((1, 0), (-1, 0)):
            g.box('dark', (sx * 1.105, 0, 1.55), (.012, 1.96, 1.6), 0)
            for i in range(11): g.box('frp', (sx * 1.13, 0, .82 + i * .145), (.075, 1.98, .02), .004)
        for sy in (-1, 1):
            for x in (-.74, 0, .74): g.box('frp', (x, sy * 1.10, 1.5), (.70, .04, 2.0), .012)
        g.lathe('frp', [(.90, 2.62), (.84, 2.76), (.80, 2.98), (.82, 3.02), (.76, 3.0), (.76, 2.66)], n=28); g.disc('dark', (0, 0, 2.70), .78, 24)
        for i in range(6): a = i / 6 * TAU; P = lambda q, w: (q * math.cos(a + w), q * math.sin(a + w), 2.80 + .10 * w); g.quad('galv', [P(.12, -.35), P(.73, -.10), P(.73, .22), P(.12, .5)])
        g.lathe('galv', [(.17, 2.74), (.17, 2.95), (0, 2.96)], n=12)
        for q in (.3, .55, .8): g.tube('galv', [(q * math.cos(i / 24 * TAU), q * math.sin(i / 24 * TAU), 3.03) for i in range(25)], .007, 3, False)
        for i in range(6): a = i / 6 * TAU; g.tube('galv', [(0, 0, 3.035), (.81 * math.cos(a), .81 * math.sin(a), 3.03)], .008, 3, False)
        for x in (-.95, .95): g.box('steel', (x, 0, .22), (.16, 2.4, .2), .01)
        for x in (-.95, .95):
            for y in (-.95, .95): g.box('conc', (x, y, .06), (.4, .4, .12), .015)
        x, zt = 1.0, 3.3
    for y in (-.18, .18): g.tube('galv', [(x + .06, y, .1), (x + .06, y, zt)], .016, 5)          # はしご
    for i in range(int(zt / .3)): g.tube('galv', [(x + .06, -.18, .25 + i * .3), (x + .06, .18, .25 + i * .3)], .010, 4)
    W_, FL = dict(type='wall'), dict(type='floor'); xe = -1.12 if v else -1.18
    g.pipe([dict(level='branch', r=r, mat=m, pts=[[xe, y, .95], [-1.55, y, .95], [-1.55, y, 0]], start=W_, end=FL) for y, r, m in ((-.55, .085, 'pipe_a'), (.05, .085, 'pipe_a'), (.55, .045, 'pipe_b'))], [dict(type='valve', p=[-1.55, y, .5], r=r, stem=[-1, 0, 0]) for y, r in ((-.55, .055), (.05, .055), (.55, .04))]); pp.gauge(0, 0, 0, .06); g.parts(pp.B, (-1.55 - .17, .05, .78), math.pi / 2)
    return g


@item
def cubicle(n=3):
    """キュービクル(受変電設備)。幅1.1m の箱 n 台"""
    g = G(); W = 1.1 * n; d, h = 1.7, 2.2; g.box('conc', (0, 0, .1), (W + .3, d + .3, .2), .015); g.box('steel', (0, 0, .25), (W - .02, d - .02, .1), .005)
    for i in range(n):
        x = (i - (n - 1) / 2) * 1.1; g.box('cub', (x, 0, .3 + h / 2), (1.085, d, h), .012)
        for sy in (1, -1):
            for dx in (-.265, .265): g.box('cub', (x + dx, sy * (d / 2 + .008), .3 + h * .5), (.51, .022, h - .16), .006)
            g.box('galv', (x + .045, sy * (d / 2 + .022), 1.3), (.06, .012, .24), .004); g.box('dark', (x + .045, sy * (d / 2 + .036), 1.3), (.026, .03, .15), .006)
            for dx in (-.525, .525): [g.tube('galv', [(x + dx, sy * (d / 2 + .02), z - .06), (x + dx, sy * (d / 2 + .02), z + .06)], .012, 6) for z in (.6, 1.4, 2.2)]
            for dx in (-.4, .4): g.box('galv', (x + dx, sy * (d / 2 + .03), .225), (.10, .10, .05), .006)
            for dx in (-.265, .265):
                for z in ((.55, 2.1) if sy > 0 else (.55,)):
                    g.box('dark', (x + dx, sy * (d / 2 + .02), z), (.36, .004, .24), 0)
                    for j in range(5): g.box('cub', (x + dx, sy * (d / 2 + .026), z - .1 + j * .05), (.38, .016, .02), 0)
        g.box('yellow', (x - .27, d / 2 + .024, 1.62), (.17, .006, .20), 0); g.plate('black', [(-.05, -.04), (.05, -.04), (0, .055)], d / 2 + .02, d / 2 + .030, (x - .27, 1.63))
        g.box('ac2', (x, 0, 2.60), (.34, .34, .10), .02); g.box('cub', (x, 0, 2.68), (.46, .46, .05), .012)
    g.box('cub', (0, 0, 2.53), (W + .16, d + .24, .06), .015); g.box('galv', (W / 2 + .12, .3, .7), (.16, .3, 1.2), .01); g.box('conc', (W / 2 + .12, .3, .05), (.3, .44, .1), .012); g.pipe([dict(level='branch', r=.04, mat='steel_dark', pts=[[W / 2 + .12, y, 1.25], [W / 2 + .12, y, 1.5], [W / 2, y, 1.5]], start=dict(type='cap'), end=dict(type='cap')) for y in (.2, .38)]); return g


@item
def tank(a=3, b=2, c=2):
    """FRPパネルの受水槽。1m パネル a×b×c"""
    g = G(); z0 = .75
    for x in np.linspace(-a / 2 + .15, a / 2 - .15, a + 1): g.box('conc', (x, 0, .2), (.22, b + .2, .4), .02)
    for y in np.linspace(-b / 2 + .06, b / 2 - .06, b + 1): g.box('galv', (0, y, .48), (a + .1, .10, .14), .005)
    for x in np.linspace(-a / 2 + .06, a / 2 - .06, a * 2): g.box('galv', (x, 0, .64), (.08, b + .06, .16), .005)
    g.box('frp', (0, 0, z0 + c / 2), (a - .08, b - .08, c - .08), .0)

    def pan(o, u, v, n):                                                      # ふくらんだパネル: 縁・四角錐台・中央のへこみ
        o, u, v, n = (np.array(q, float) for q in (o, u, v, n)); R = lambda k, h: [o + u * x * k + v * y * k + n * h for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; L = [R(.5, .0), R(.5, .04), R(.455, .04), R(.44, .012), R(.20, .075), R(.13, .075), R(.09, .045)]; V = [p for r in L for p in r]
        g.add('frp', V, [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(6) for j in range(4)] + [(24, 25, 26, 27)])
    for i in range(a):
        x = i - a / 2 + .5
        for k in range(c): z = z0 + k + .5; pan((x, b / 2 - .04, z), (-1, 0, 0), (0, 0, 1), (0, 1, 0)); pan((x, -b / 2 + .04, z), (1, 0, 0), (0, 0, 1), (0, -1, 0))
        for j in range(b): pan((x, j - b / 2 + .5, z0 + c - .04), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    for j in range(b):
        for k in range(c): y, z = j - b / 2 + .5, z0 + k + .5; pan((a / 2 - .04, y, z), (0, 1, 0), (0, 0, 1), (1, 0, 0)); pan((-a / 2 + .04, y, z), (0, -1, 0), (0, 0, 1), (-1, 0, 0))
    for x in (-1, 1):
        for y in (-1, 1): g.box('galv', (x * (a / 2 - .015), y * (b / 2 - .015), z0 + c / 2), (.07, .07, c), .008)
        for z in (z0 + .02, z0 + c - .02): g.box('galv', (x * (a / 2 - .015), 0, z), (.066, b, .066), .008)
    for y in (-1, 1):
        for z in (z0 + .02, z0 + c - .02): g.box('galv', (0, y * (b / 2 - .015), z), (a, .066, .066), .008)
    zt = z0 + c; g.lathe('frp', [(.34, 0), (.34, .16), (.38, .17), (.38, .22), (.30, .26), (0, .28)], (a / 2 - .55, 0, zt), 20); g.box('steel', (a / 2 - .20, 0, zt + .19), (.05, .08, .08), .008); g.lathe('galv', [(.05, 0), (.05, .28), (.13, .28), (.13, .36), (0, .42)], (-a / 2 + .5, .3, zt), 12)
    x = a / 2 + .12
    for y in (-.2, .2): g.tube('galv', [(x, y, 0), (x, y, zt + .8), (x - .12, y, zt + .95), (x - .4, y, zt + .95), (x - .5, y, zt + .8), (x - .5, y, zt)], .017, 6)
    for i in range(int(zt / .3)): g.tube('galv', [(x, -.2, .25 + .3 * i), (x, .2, .25 + .3 * i)], .011, 4)
    xe, x = -a / 2 + .02, -a / 2 - .34; g.pipe([dict(level='branch', r=.055, mat='pipe_a', pts=[[xe, .4, z0 + .3], [x, .4, z0 + .3], [x, .4, 0]], start=dict(type='wall'), end=dict(type='floor')), dict(level='branch', r=.032, mat='pipe_b', pts=[[xe, -.35, zt - .3], [x, -.35, zt - .3], [x, -.35, 0]], start=dict(type='wall'), end=dict(type='floor'), clamp_every=.9, clamp_offset=.9, mount=[1, 0, 0])], [dict(type='valve', p=[x, .4, .55], r=.045, stem=[-1, 0, 0]), dict(type='valve', p=[x, -.35, 1.1], r=.03, stem=[-1, 0, 0])])
    g.tube('glass', [(-a / 2 - .12, .05, z0 + .15), (-a / 2 - .12, .05, zt - .15)], .014, 6); [g.tube('galv', [(-a / 2, .05, z), (-a / 2 - .13, .05, z)], .018, 6) for z in (z0 + .15, zt - .15)]; return g


@item
def ventfan(v=0):
    """0=箱型の排気ファン 1=きのこ形ベントキャップ 2=曲がり管 3=厨房排気の大型フード"""
    g = G()
    if v == 0:
        for x in (-.36, .36): g.box('steel', (x, 0, .1), (.08, .8, .2), .006)
        g.box('galv', (0, 0, .6), (.95, .8, .78), .015); g.lathe('galv', [(.36, 0), (.40, .02), (.40, .06), (.30, .30), (.30, .5)], (0, .38, .6), 18, 'y'); g.box('galv', (0, -.62, .62), (.55, .5, .5), .01); g.box('dark', (0, -.875, .62), (.47, .01, .42), 0); g.box('green', (.62, 0, .42), (.3, .26, .26), .03)
        for i in range(5): g.box('galv', (0, -.885, .46 + i * .08), (.5, .05, .012), 0)
    elif v == 1: g.lathe('conc', [(.24, 0), (.24, .14), (.20, .16)], n=16); g.lathe('galv', [(.12, .1), (.12, .52), (.13, .52)], n=16); g.lathe('galv', [(.12, .50), (.27, .47), (.28, .50), (.23, .60), (.11, .68), (0, .70)], n=18)
    elif v == 2: g.lathe('conc', [(.18, 0), (.18, .10), (.14, .12)], n=14); g.tube('galv', [(0, 0, .05), (0, 0, .75)] + [(0, .16 - .16 * math.cos(t), .75 + .16 * math.sin(t)) for t in np.linspace(.3, math.pi, 7)] + [(0, .32, .66)], .07, 10, False); g.disc('dark', (0, .32, .67), .065, 10)
    else:
        g.box('conc', (0, 0, .12), (1.5, 1.5, .24), .02); g.box('galv', (0, 0, .75), (1.1, 1.1, 1.1), .012); g.box('dark', (0, 0, 1.42), (.98, .98, .24), 0); g.box('galv', (0, 0, 1.62), (1.7, 1.7, .10), .02); g.box('galv', (0, 0, 1.74), (1.2, 1.2, .16), .06)
        for z in (.5, 1.0): g.box('galv', (0, 0, z), (1.16, 1.16, .04), .006)
        for x in (-.52, .52):
            for y in (-.52, .52): g.box('steel', (x, y, 1.42), (.04, .04, .3), .004)
    return g


@item
def antenna(v=0):
    """0=避雷針 1=テレビアンテナ 2=パラボラ 3=携帯基地局"""
    g = G()
    if v == 0:
        g.box('conc', (0, 0, .15), (.6, .6, .3), .03); g.tube('galv', [(0, 0, .2), (0, 0, 3.4)], .045, 8); g.tube('galv', [(0, 0, 3.4), (0, 0, 5.6)], .026, 6); g.tube('copper', [(0, 0, 5.6), (0, 0, 6.1)], .012, 5, r1=.002)
        for i in range(3): a = i / 3 * TAU; g.tube('galv', [(.75 * math.cos(a), .75 * math.sin(a), .02), (0, 0, 2.2)], .016, 5)
        g.tube('copper', [(.05, 0, 5.4), (.06, 0, .3), (.7, .2, .03)], .008, 4)
    elif v == 1:
        g.box('conc', (0, 0, .1), (.5, .5, .2), .02); g.tube('galv', [(0, 0, .1), (0, 0, 3.6)], .022, 7)
        for z, L, n, w in ((3.3, 1.5, 12, .30), (2.6, 1.1, 8, .42)):
            g.tube('galv', [(0, -L * .3, z), (0, L * .7, z)], .011, 4)
            for i in range(n): y = -L * .3 + L * i / (n - 1); q = w * (.75 + .25 * (1 - i / n)) / 2; g.tube('galv', [(-q, y, z), (q, y, z)], .005, 4)
        for i in range(3): a = i / 3 * TAU + .3; g.tube('steel', [(1.0 * math.cos(a), 1.0 * math.sin(a), .02), (0, 0, 2.3)], .004, 3)
        g.box('ac2', (.05, 0, 1.5), (.09, .06, .14), .01)
    elif v == 2:
        g.box('conc', (0, 0, .08), (.8, .8, .16), .02); g.tube('galv', [(0, 0, .1), (0, 0, 1.1)], .05, 8); c = np.array((0, .12, 1.25)); ax = np.array((0, .72, .69)); u = np.array((1., 0, 0)); w = np.cross(ax, u); V = []
        for r, h in ((0, 0), (.22, .02), (.42, .075), (.58, .15), (.60, .15), (.44, .05), (.2, -.02), (0, -.03)): V += [c + ax * h + (u * math.cos(i / 24 * TAU) + w * math.sin(i / 24 * TAU)) * r for i in range(24)]
        g.add('white', V, [(i * 24 + (j + 1) % 24, i * 24 + j, i * 24 + 24 + j, i * 24 + 24 + (j + 1) % 24) for i in range(7) for j in range(24)], True); f = c + ax * .55; g.tube('galv', [c + w * -.5 + ax * .1, f], .012, 5); g.tube('galv', [f - ax * .06, f + ax * .06], .04, 8)
    else:
        g.box('conc', (0, 0, .12), (1.5, 1.5, .24), .03); g.tube('galv', [(0, 0, .2), (0, 0, 5.2)], .085, 10)
        for i in range(3):
            a = i / 3 * TAU + .5; c, s = math.cos(a), math.sin(a); g.box('white', (c * .42, s * .42, 4.2), (.13, .30, 1.7), .03, a); g.box('ac', (c * .24, s * .24, 3.1), (.14, .28, .42), .02, a)
            for z in (3.6, 4.8): g.tube('steel', [(0, 0, z), (c * .38, s * .38, z)], .025, 5)
            g.tube('black', [(c * .42, s * .42, 3.36), (c * .36, s * .36, 2.95), (c * .12, s * .12, 2.8), (c * .11, s * .11, .4)], .014, 4); g.tube('galv', [(.72 * math.cos(a), .72 * math.sin(a), .2), (0, 0, 2.6)], .03, 6)
        g.box('ac', (.1, -1.15, .75), (.75, .55, 1.3), .02); g.box('ac2', (.1, -.87, .8), (.6, .012, 1.0), .004); g.box('conc', (.1, -1.15, .05), (.9, .7, .1), .015)
    return g


@item
def ductbit(v=0):
    """0=継ぎ目つきダクト1.2m(X方向) 1=立ち下がり"""
    g = G()
    if v == 0:
        g.box('galv', (0, 0, .85), (1.2, .6, .5), .01)
        for x in (-.58, 0, .58): g.box('galv', (x, 0, .85), (.035, .68, .58), .004)
        g.box('steel', (0, 0, .57), (.05, .8, .05), .004)
        for y in (-.36, .36): g.box('steel', (0, y, .29), (.05, .05, .56), .004); g.box('conc', (0, y, .04), (.2, .2, .08), .01)
    elif v == 2:                                                               # 吹き出し口: 下向きの雨よけと網
        g.box('galv', (0, 0, .85), (.10, .68, .58), .006); g.add('galv', [(x, y, z) for y in (-.3, .3) for x, z in ((0, .60), (.42, .50), (.42, .74), (0, 1.10))], [(0, 1, 2, 3), (7, 6, 5, 4), (1, 0, 4, 5), (3, 2, 6, 7)]); g.quad('dark', [(.40, .28, .52), (.40, -.28, .52), (.40, -.28, .73), (.40, .28, .73)][::-1])
        for i in range(8): g.tube('galv', [(.425, -.28 + i * .08, .5), (.425, -.28 + i * .08, .74)], .006, 4)
        g.tube('galv', [(.42, -.3, .5), (.42, .3, .5)], .012, 5); g.tube('galv', [(.42, -.3, .74), (.42, .3, .74)], .012, 5)
    else:
        g.box('galv', (.05, 0, .55), (.6, .6, 1.1), .012); g.box('galv', (.05, 0, .08), (.74, .74, .16), .012); g.box('galv', (.05, 0, .62), (.66, .66, .035), .004)
    return g


RACK = ((-.25, .062, 'lag', .345), (-.09, .062, 'lag', .345), (.07, .045, 'white', .33), (.19, .035, 'copper', .32), (.28, .028, 'green', .31), (-.22, .035, 'cream', .52), (-.12, .035, 'cream', .52), (.10, .05, 'lag', .535))


@item
def hato():
    """配管の取り出し口(ハト小屋)。-X 側から管が入る"""
    g = G(); g.box('conc', (0, 0, .30), (.62, .62, .60), .02); g.box('conc', (0, 0, .63), (.78, .78, .09), .025); g.box('galv', (0, 0, .69), (.80, .80, .03), .01); g.box('steel', (-.315, 0, .20), (.02, .40, .26), .005)
    for y in (-.1, .1): g.tube('lag', [(-.42, y, .16), (-.30, y, .16)], .042, 8)
    return g


@item
def panel(v=0):
    """屋外の制御盤(アセット庫 sky_maint)。0=観音開き 1=片開き"""
    w, h = ((.95, 1.75), (.62, 1.35))[v]; g = G(); pp.cabinet(0, w, h, random.Random(v), v); g.parts(pp.B, (0, pp.WL - .24, .10), math.pi, cut=h + .14); g.box('conc', (0, 0, .05), (w + .24, .62, .10), .015); g.tube('steel', [(-w / 2 - .06, -.1, h * .6), (-w / 2 - .06, -.1, .0)], .026, 7); g.box('steel', (-w / 2 - .02, -.1, h * .6), (.10, .09, .12), .008); return g


@item
def hatch():
    """壁の点検口(アセット庫 sky_maint)。原点=壁、中心"""
    pp.hatch(0, 0, .55, .95, random.Random(1)); g = G(); g.parts(pp.B, (0, pp.WL, 0), math.pi); return g


@item
def pipes(v=0):
    """配管ラック 2m(X方向)。1=端: 管がエルボで下り、床の立ち上がりに入る"""
    g = G()
    if v:
        g.box('conc', (.32, 0, .09), (.44, .92, .18), .02); g.box('galv', (.32, 0, .185), (.36, .84, .02), .006)
        for y, r, m, z in RACK: x = .32 + (.09 if z > .4 else -.07); g.tube(m, [(0, y, z), (x, y, z), (x, y, .18)], r, 8); g.lathe('rubber', [(r + .02, 0), (r + .015, .03), (r, .035)], (x, y, .19), 10)
        return g
    for x in (-.5, .5):
        for y in (-.34, .34): g.box('conc', (x, y, .05), (.22, .18, .10), .012); g.box('galv', (x, y, .27), (.045, .045, .36), .003)
        for z in (.26, .46): g.box('galv', (x, 0, z), (.05, .76, .045), .003)
    for y, r, m, z in RACK:
        g.tube(m, [(-1, y, z), (1, y, z)], r, 8, False)
        if r > .04: g.box('galv', (0, y, z), (.05, r * 2 + .02, r * 2 + .02), r * .5)
    g.box('galv', (0, .16, .51), (2., .2, .05), .004); return g


@item
def walk(v=0):
    """点検歩廊 2m(X方向)。0=手すりつき"""
    g = G()
    for y in (-.34, .34): g.box('galv', (0, y, .30), (2., .05, .10), .004)
    for i in range(20): g.box('galv', (-.95 + i * .1, 0, .325), (.032, .66, .03), 0)
    for x in (-.9, .9):
        for y in (-.34, .34): g.box('steel', (x, y, .13), (.05, .05, .26), .003); g.box('conc', (x, y, .025), (.2, .2, .05), .008)
    if v == 0:
        for x in (-.95, .05): g.tube('yellow', [(x, .37, .3), (x, .37, 1.4)], .021, 6)
        for z in (.85, 1.38): g.tube('yellow', [(-1, .37, z), (1, .37, z)], .019, 6, False)
    return g


@item
def gondola():
    """清掃用ゴンドラの台車と腕"""
    g = G()
    for x in (-.8, .8):
        for y in (-.5, .5): g.lathe('rubber', [(.12, -.04), (.12, .04)], (x, y, .30), 12, 'y'); g.disc('steel', (x, y + .04, .30), .12, 12, 'y')
    g.box('yellow', (0, 0, .5), (2.2, 1.2, .18), .02); g.box('white', (-.45, 0, 1.05), (1.0, 1.0, .9), .04); g.box('steel', (.55, 0, 1.3), (.3, .3, 1.5), .02); g.box('yellow', (.55, .75, 2.1), (.24, 2.6, .24), .02); g.box('dark', (-.45, .51, 1.1), (.6, .01, .5), 0)
    for x in (-.5, 1.6): g.tube('black', [(.55, 1.9, 2.0), (x * .5 + .28, 1.95, .9)], .008, 4)
    g.tube('galv', [(.55, 1.0, 2.25), (.55, 0, 2.65), (.55, -.4, 2.1)], .025, 5); return g


@item
def drain():
    g = G(); g.disc('iron', (0, 0, .012), .17, 16, t=.012); g.lathe('iron', [(.10, .01), (.10, .05), (.07, .09), (0, .10)], n=12); [g.box('dark', (.1 * math.cos(i / 6 * TAU), .1 * math.sin(i / 6 * TAU), .045), (.008, .03, .05), 0, i / 6 * TAU) for i in range(6)]; return g


def leaves(g, n, f, s=.045, seed=1, m='leaf'):
    """葉の小片を n 枚。f(r) が中心を返す"""
    r = random.Random(seed)
    for _ in range(n):
        c = np.array(f(r)); u = np.array((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, .7))); u /= np.linalg.norm(u) + 1e-9; w = np.cross(u, (r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))); w /= np.linalg.norm(w) + 1e-9; k = s * r.uniform(.7, 1.3); g.quad(m, [c - u * k, c + w * k * .5, c + u * k, c - w * k * .5])


def hull(r, a, b, z0, z1):
    """角の丸い箱の表面ちかくの点"""
    while 1:
        p = np.array((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))); q = (abs(p) ** 4).sum() ** .25
        if q > .1: p = p / q * r.uniform(.82, 1.04); return p[0] * a, p[1] * b, (z0 + z1) / 2 + p[2] * (z1 - z0) / 2


@item
def garden(v=0):
    """屋上緑化 3×2m: 見切り・土・低木・下草・板敷き"""
    g = G(); g.box('soil', (0, 0, .12), (2.9, 1.9, .2), 0)
    for sx, sy, w, d in ((0, 1, 3, .08), (0, -1, 3, .08), (1, 0, .075, 1.86), (-1, 0, .075, 1.86)): g.box('wood' if v else 'conc', (sx * 1.46, sy * .96, .16), (w, d, .32), .012)
    leaves(g, 2600, lambda r: (r.uniform(-1.4, 1.4), r.uniform(-.9, .9), .23 + r.random() ** 2 * .1), .045, 1); q = random.Random(v)
    for i in range(6): x, y, a = q.uniform(-1.1, 1.1), q.uniform(-.6, .6), q.uniform(.22, .42); leaves(g, 420, lambda r: tuple(np.add(hull(r, a, a, .2, .2 + a * 1.9), (x, y, 0))), .05, i)
    return g


def scan(P, ax, c):
    """多角形と直線(座標 ax が c)の交わる区間"""
    o = 1 - ax; X = sorted(p[o] + (c - p[ax]) / (q[ax] - p[ax]) * (q[o] - p[o]) for p, q in zip(P, np.roll(P, -1, 0)) if (p[ax] > c) != (q[ax] > c)); return list(zip(X[::2], X[1::2]))


def edge_dist(P, p):
    """点 p から多角形の辺までの最短距離"""
    A = np.asarray(P); B = np.roll(A, -1, 0); d = B - A; t = np.clip(((p - A) * d).sum(1) / ((d * d).sum(1) + 1e-12), 0, 1); return float(np.hypot(*(p - A - d * t[:, None]).T).min())


inside = lambda P, p: bool(ck.points_in_poly(np.asarray(P), np.array([p[0]]), np.array([p[1]]))[0])


def offset(P, k):
    """反時計回りの多角形を内側へ k ずらす"""
    P = np.array(P, float); d = np.roll(P, -1, 0) - P; d /= np.hypot(*d.T)[:, None] + 1e-9; n = np.stack([-d[:, 1], d[:, 0]], 1); m = n + np.roll(n, 1, 0); return P + m / np.maximum((m ** 2).sum(1) / 2, .5)[:, None] * k


ROOFS = []


def roof(poly, z, rng, k, H):
    """1つの屋上: 防水面・目地・排水溝・塔屋・空調・電気・水・ダクト・配管・歩廊・緑化・アンテナ・手すり"""
    P0 = np.array(poly, float)[:, :2]; P0 = P0[:-1] if np.allclose(P0[0], P0[-1]) else P0; P0 = P0[np.hypot(*(P0 - np.roll(P0, 1, 0)).T) > .05]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P0, np.roll(P0, -1, 0))) < 0: P0 = P0[::-1]
    c, u, v, eu, ev = ck.obb(P0); c = np.array(c); P = np.stack([(P0 - c) @ u, (P0 - c) @ v], 1); ang = math.atan2(u[1], u[0]); A = ck.poly_area(P0); keep = [np.stack([(np.array(q) - c) @ u, (np.array(q) - c) @ v], 1) for q in KEEP_ROOF]; g = G(); occ = []; objs = []; z0 = .045

    def ok(x, y, w, d, m=.75):
        q = [(x + a * w / 2, y + b * d / 2) for a in (-1, 0, 1) for b in (-1, 0, 1)]
        if any(abs(x - a) < (w + e) / 2 + .3 and abs(y - b) < (d + f) / 2 + .3 for a, b, e, f in occ): return False
        if any(inside(K, p) for K in keep for p in q) or any(abs(p[0] - x) < w / 2 and abs(p[1] - y) < d / 2 for K in keep for p in K): return False
        if any(abs(p[0] - x) < w / 2 + m and abs(p[1] - y) < d / 2 + m for p in P): return False
        return all(inside(P, p) and edge_dist(P, np.array(p)) >= m for p in q)

    def fit(w, d, tries=26, m=.75, bias=.46):
        for _ in range(tries):
            x, y = rng.uniform(-bias, bias) * eu, rng.uniform(-bias, bias) * ev
            if ok(x, y, w, d, m): occ.append((x, y, w, d)); return x, y

    def at(key, x, y, r=0., s=1., dz=0.): p = c + u * x + v * y; objs.append(put(key, H, p[0], p[1], z + z0 + dz, ang + r, s))

    kind = rng.choices(('r_green', 'r_grey', 'r_conc', 'r_sheet', 'r_silver'), (.24, .16, .30, .18, .12))[0]                                             # 防水面
    for t in tessellate_polygon([[Vector((*p, 0)) for p in P]]):
        q = [P[i] for i in t]; q = q if np.cross(q[1] - q[0], q[2] - q[0]) > 0 else q[::-1]; g.add(kind, [(*p, z0 - .005) for p in q], [(0, 1, 2)])
    if kind in ('r_conc', 'r_sheet'):                                          # 伸縮目地 / シートの重ね
        for ax in (0, 1):
            step = 3. if kind == 'r_conc' else (1.2, 9.)[ax]; e = (eu, ev)[ax]
            for s in np.arange(-e / 2 + step / 2, e / 2, step):
                for a, b in scan(P, ax, s):
                    w = .03 if kind == 'r_conc' else .025; a, b = a + .3, b - .3
                    q = ((s - w, a), (s + w, a), (s + w, b), (s - w, b)) if ax == 0 else ((a, s - w), (b, s - w), (b, s + w), (a, s + w))
                    if b > a and all(inside(P, p) for p in q): g.quad('joint', [(*p, z0) for p in q])
    if min(eu, ev) > 4:
        a, b = offset(P, .34), offset(P, .56)
        for i in range(len(P)): j = (i + 1) % len(P); all(inside(P, q) for q in (a[i], a[j], b[j], b[i])) and g.quad('wet', [(*q, z0 + .004) for q in (a[i], a[j], b[j], b[i])])
        for i in range(0, len(P), max(1, len(P) // 3)):
            if inside(P, b[i]) and edge_dist(P, b[i]) > .2: at('drain', *b[i])
    n = lambda x: int(x) + (rng.random() < x % 1)
    if A < 30 or min(eu, ev) < 4.5:
        for _ in range(n(1.6)):
            q = fit(.95, .5, 14, .35)
            if q: at(('split', rng.randrange(2)), *q)
    else:
        w, d, h = min(rng.uniform(3.6, 6.8), eu * .36), min(rng.uniform(3.2, 5.6), ev * .42), rng.uniform(2.7, 3.6); q = fit(w + .6, d + 1.3, 50, .9, .3)     # 塔屋
        if q:
            x, y = q; m = rng.choice(('wallw', 'wallg', 'wallb', 'conc')); g.box(m, (x, y, z0 + h / 2), (w, d, h), .03); g.box(m, (x, y, z0 + h + .06), (w + .24, d + .24, .16), .03); g.box('r_grey', (x, y, z0 + h + .15), (w - .1, d - .1, .03), 0); s = rng.choice((-1, 1)); fy = y + s * d / 2; B = lambda m, dx, dy, zz, sz, r=.008: g.box(m, (x + dx, fy + s * dy, z0 + zz), sz, r)
            B('steel', -.2 * w, .01, 1.08, (1.0, .06, 2.16)); B('door', -.2 * w, .03, 1.06, (.88, .06, 2.06)); B('dark', -.2 * w + .34, .08, 1.02, (.04, .06, .14)); B('glass', -.2 * w, .064, 1.65, (.3, .01, .4), 0); B('conc', -.2 * w, .35, .07, (1.3, .7, .14), .02); B(m, -.2 * w, .4, 2.36, (1.5, .8, .09), .02); B('l_warm', -.2 * w, .12, 2.22, (.24, .12, .08), .01)
            if w > 3.4:
                B('dark', .25 * w, .012, 1.5, (1.2, .02, 1.2), 0); B('galv', .25 * w, .02, 2.13, (1.32, .07, .06), .004); B('galv', .25 * w, .02, .87, (1.32, .07, .06), .004)
                for i in range(13): B('galv', .25 * w, .03, .95 + i * .092, (1.24, .05, .022), 0)
            for a in (-.18, .18): g.tube('galv', [(x + w / 2 + .15, y + a, z0 + .2), (x + w / 2 + .15, y + a, z0 + h + .9)], .018, 5)
            for i in range(int(h / .3)): g.tube('galv', [(x + w / 2 + .15, y - .18, z0 + .3 + i * .3), (x + w / 2 + .15, y + .18, z0 + .3 + i * .3)], .011, 4)
            at('hatch', x - w / 2, y - .05 * d, math.pi / 2, dz=1.25); g.tube('cream', [(x - w / 2 + .05, y + .3 * d, z0 + h - .1), (x - w / 2 - .07, y + .3 * d, z0 + h - .1), (x - w / 2 - .07, y + .3 * d, z0 + .08), (x - w / 2 - .30, y + .3 * d, z0 + .04)], .045, 8); [g.box('galv', (x - w / 2 - .04, y + .3 * d, z0 + q), (.08, .12, .03), .004) for q in (.7, 1.9)]; top = z0 + h + .165 - z0
            if w > 3.8 and d > 3.2 and rng.random() < .55: at(('tank', 2, 2, 2), x - .2, y, dz=top)
            elif rng.random() < .5: at(('antenna', rng.choice((1, 2))), x, y, dz=top)
            if rng.random() < .5: at(('ventfan', 1), x + w * .3, y - d * .3, dz=top)
        for _ in range(n(min(7, .7 + A / 170) * k)):                            # 空調の列。1〜3列、同じ向きにそろえて共通の架台に載せる
            t = rng.randrange(2); w = (.93, 1.24)[t] + .12; r, m = rng.choice(((1, 3), (1, 4), (2, 3), (2, 4), (2, 5), (3, 4), (1, 6))); q = None
            while m > 1 and not q: rot = rng.random() < .3; W, D = m * w + 1.15, r * 1.75 - .3; q = fit(*((D, W) if rot else (W, D)), 16); m -= not q
            if not q: continue
            rz = math.pi / 2 if rot else 0.; C_, S_ = math.cos(rz), math.sin(rz); L = lambda a, b: (q[0] + a * C_ - b * S_, q[1] + a * S_ + b * C_)
            for i in range(r):
                yy = (i - (r - 1) / 2) * 1.75; B = m * w + .2; f = -1 if i % 2 else 1
                for e in (-.3, .3): p = L(-.45, yy + e); g.box('conc', (*p, z0 + .07), ((B, .22)[rot], (.22, B)[rot], .14), .015)
                for j in range(m): at(('vrf', t), *L((j - (m - 1) / 2) * w - .45, yy), rz + (math.pi if i % 2 else 0), dz=.14)
                for e in (.41, .61): g.tube('lag', [(*L(-W / 2 + .1, yy + f * e), z0 + .16), (*L(W / 2 - .72, yy + f * e), z0 + .16)], .042, 7)          # 主管 → 取り出し口
                for x in np.arange(-W / 2 + .5, W / 2 - .8, 1.1): g.box('galv', (*L(x, yy + f * .51), z0 + .06), ((.05, .34)[rot], (.34, .05)[rot], .12), .004)
                at('hato', *L(W / 2 - .40, yy + f * .51), rz)
            if rng.random() < .6:
                q = fit(1.3, .9, 10)
                if q: at(('panel', rng.randrange(2)), *q, rng.choice((0, math.pi)))
        if A > 110 and rng.random() < .6:
            i = 3 if A > 260 else 2; q = fit(1.1 * i + .5, 2.3)
            if q: at(('cubicle', i), *q, rng.choice((0, math.pi)))
        if A > 260:
            t = rng.randrange(2)
            for _ in range(n(.4 + A / 900)):
                q = fit(3.2, 2.8)
                if q: at(('tower', t), *q)
        if A > 140 and rng.random() < .4:
            q = fit(3.9, 2.4)
            if q: at(('tank', 3, 2, 2), *q)
        for _ in range(n(min(4, A / 260))):                                    # ダクト
            m = rng.randint(3, 7); q = fit(m * 1.2 + 1.7, .9)
            if q:
                for j in range(m): at(('ductbit', 0), q[0] + (j - (m - 1) / 2) * 1.2 + .3, q[1])
                at(('ductbit', 1), q[0] - m * .6 - .05, q[1]); at(('ductbit', 2), q[0] + m * .6 + .3, q[1])
        for _ in range(n(min(4, .5 + A / 260))):                                # 配管ラック
            m = rng.randint(2, 6); q = fit(m * 2. + 1.2, 1.)
            if q: [at('pipes', q[0] + (j - (m - 1) / 2) * 2, q[1]) for j in range(m)]; at(('pipes', 1), q[0] + m, q[1]); at(('pipes', 2), q[0] - m, q[1], math.pi)
        if A > 180 and rng.random() < .7:
            m = rng.randint(3, 6); q = fit(m * 2., .9)
            if q: [at(('walk', 0), q[0] + (j - (m - 1) / 2) * 2, q[1]) for j in range(m)]
        if A > 330 and rng.random() < .4:
            a, b, t = rng.randint(2, 4), rng.randint(1, 2), rng.randrange(2); q = fit(a * 3., b * 2. + 1.3, 40)
            if q:
                for i in range(a):
                    for j in range(b): at(('garden', t), q[0] + (i - (a - 1) / 2) * 3, q[1] + (j - (b - 1) / 2) * 2 + .6)
                for i in range(int(a * 3 / .15)): g.box('wood', (q[0] - a * 1.5 + .075 + i * .15, q[1] - b - .05, z0 + .1), (.138, 1.2, .05), .004)
        if z > 28 and A > 380:                                                  # ゴンドラのレール
            m = int(eu * .5 / 2) * 2.
            for _ in range(40):
                x, y = rng.uniform(-.2, .2) * eu, rng.choice((-1, 1)) * (ev / 2 - rng.uniform(1.6, 4.))
                yy = y - math.copysign(.6, y)
                if ok(x, yy, m, 3.1, .9):
                    occ.append((x, yy, m, 3.1))
                    for e in (-.5, .5):
                        g.box('steel', (x, y + e, z0 + .17), (m, .09, .06), .004); g.box('steel', (x, y + e, z0 + .13), (m, .02, .08), 0)
                        for s in np.arange(-m / 2 + .5, m / 2, 1.5): g.box('conc', (x + s, y + e, z0 + .05), (.25, .25, .1), .01)
                    if m > 7: at('gondola', x + rng.uniform(-.3, .3) * m, y, math.pi if y > 0 else 0)
                    break
        for t, pr in ((0, .4), (3, .22)):
            if rng.random() < pr:
                q = fit(1.7, 2.7 if t else 1.7)
                if q: at(('antenna', t), q[0], q[1] + (.4 if t else 0))
        for _ in range(n(1.5 + A / 160)):
            t = rng.choice((0, 1, 1, 2, 3)); q = fit(*((1.5, 1.9), (.6, .6), (.4, .8), (1.75, 1.75))[t])
            if q: at(('ventfan', t), *q, rng.choice((0, math.pi)))
        for _ in range(n(1. + A / 300)):
            q = fit(1.1, .6)
            if q: at(('split', rng.randrange(2)), *q)
        if rng.random() < .55:                                                  # 手すり
            Q = offset(P, .62)
            if all(inside(P, p) and edge_dist(P, p) > .3 for p in Q):
                for a, b in zip(Q, np.roll(Q, -1, 0)):
                    L = math.dist(a, b)
                    if L < .6: continue
                    for h in (.55, 1.0, 1.45): g.tube('rail', [(*a, z0 + h), (*b, z0 + h)], .021, 5, False)
                    for t in np.linspace(0, 1, max(2, round(L / 1.9)) + 1)[:-1]: p = a + (b - a) * t; g.tube('rail', [(*p, z0), (*p, z0 + 1.45)], .021, 5, False); g.box('steel', (*p, z0 + .012), (.13, .13, .024), .004); g.lathe('rail', [(.034, 0), (.022, .03)], (*p, z0 + .024), 6); g.ell('rail', (*p, z0 + 1.45), (.027, .027, .027), 6, 4)
    bpyo = once(g, 'roof', H, (c[0], c[1], z), ang)
    V = np.array([w[:2] for w in g.V]); bad = [p for p in V[~ck.points_in_poly(P * 1.0, V[:, 0], V[:, 1])] if edge_dist(P, p) > .02]; assert not bad, ('屋上からはみ出した形', len(bad), bad[0])
    for o in objs:                                                              # 置いた物の外接箱が輪郭の中にあること
        a, b = np.array(o.bound_box)[[0, 6]]; C_, S_ = math.cos(o.rotation_euler[2]), math.sin(o.rotation_euler[2])
        for x in (a[0], b[0]):
            for y in (a[1], b[1]): p = (o.location[0] + x * C_ - y * S_, o.location[1] + x * S_ + y * C_); assert inside(P0, p), ('屋上からはみ出した', o.name, p)
    ROOFS.append((A, len(objs), len(g.F))); return bpyo


def billboard(a, b, z0, z1, H, zr=None):
    """広告板 a→b(外向き=進む向きの右)の裏: 柱・筋交い・横桟・点検通路、表の上に投光器。zr=屋上の高さ"""
    a, b = np.array(a, float)[:2], np.array(b, float)[:2]; L = math.dist(a, b); zr = z0 - .9 if zr is None else zr; h = z1 - zr; g = G(); n = max(2, round(L / 3.) + 1); T_ = min(2.0, h * .35)      # x: a→b、-y: 裏 とするため +y を外向きにする
    X = np.linspace(.25, L - .25, n)
    for x in X:
        g.box('steel', (x, -.22, h / 2), (.14, .14, h), .008); g.box('steel', (x, -T_, h * .30), (.12, .12, h * .60), .008); g.tube('steel', [(x, -T_, h * .6), (x, -.22, h * .95)], .045, 5); zz = np.linspace(.1, h * .6, max(2, int(h / 2.2)) + 1)
        for i, (p, q) in enumerate(zip(zz, zz[1:])): g.tube('steel', [(x, -T_ if i % 2 else -.22, p), (x, -.22 if i % 2 else -T_, q)], .035, 5); g.box('steel', (x, -(T_ + .22) / 2, q), (.07, T_ - .22, .07), 0)
        for y in (-.22, -T_): g.box('conc', (x, y, .08), (.45, .45, .16), .02)
    for z in np.linspace(.35, h - .15, max(3, int(h / 1.3))): g.box('steel', (L / 2, -.12, z), (L - .3, .07, .10), .004)
    for x, x2, s in zip(X, X[1:], range(99)): g.tube('steel', [(x, -T_, .2 if s % 2 else h * .58), (x2, -T_, h * .58 if s % 2 else .2)], .03, 5)
    zc = h * .6; g.box('galv', (L / 2, -(T_ + .22) / 2, zc + .05), (L - .4, T_ - .4, .05), 0)
    for z in (zc + .55, zc + 1.05): g.tube('rail', [(.3, -T_, z), (L - .3, -T_, z)], .02, 5)
    for x in X: g.tube('rail', [(x, -T_, zc), (x, -T_, zc + 1.05)], .02, 5)
    for x in np.arange(1., L, 2.4):                                            # 投光器
        g.tube('steel', [(x, -.2, h + .02), (x, .5, h + .28), (x, 1.0, h + .20)], .03, 6); g.box('dark', (x, 1.05, h + .16), (.36, .22, .12), .02); g.quad('flood', [(x - .15, .96, h + .095), (x - .15, 1.14, h + .095), (x + .15, 1.14, h + .095), (x + .15, .96, h + .095)])
    d = (b - a) / L; return once(mirror(g, L), 'billboard', H, (*a, zr), math.atan2(d[1], d[0]))


def mirror(g, L):
    """+y が外向き、x=a→b で作った形を、右手が外向き(-y)の並びに直す"""
    g.V = [(x, -y, z) for x, y, z in g.V]; g.F = [f[::-1] for f in g.F]; return g


# ================================================================ 道ばた
def lens(g, m, c, r, hood=True):
    g.lathe('dark', [(r + .02, 0), (r + .02, .02), (r, .025)], c, 18, 'y'); g.lathe(m, [(r, .012), (r * .7, .024), (0, .03)], c, 18, 'y')


@item
def sigcar(s='red'):
    """車用の薄型LED信号機: 幅1.15m、灯の径0.30(正面から見て左が青)"""
    g = G(); g.box('dark', (0, 0, 0), (1.17, .07, .36), .03); g.box('galv', (0, -.05, 0), (.9, .05, .2), .01)
    for x, k, n in ((.37, 's_green', 'green'), (0, 'l_yel', 'yel'), (-.37, 's_red', 'red')):
        lens(g, k if s == n else 's_off', (x, .035, 0), .145)
        a = np.linspace(.15 * math.pi, .85 * math.pi, 8); V = [(x + .165 * math.cos(t), y, .165 * math.sin(t)) for y in (.04, .16) for t in a]; g.add('dark', V, [(i, i + 1, i + 9, i + 8) for i in range(7)] + [(i + 8, i + 9, i + 1, i) for i in range(7)])
    return g


@item
def sigped(s='green'):
    """歩行者用: 0.38×0.80、上=赤(立つ人) 下=青(歩く人)"""
    g = G(); g.box('dark', (0, 0, 0), (.38, .09, .80), .02)
    for z, on, up in ((.19, s == 'red', 1), (-.19, s == 'green', 0)):
        g.box('black', (0, .046, z), (.31, .012, .33), .004); m = ('s_red' if up else 's_green') if on else 's_off'; y = .058; g.disc(m, (0, y, z + .105), .026, 10, 'y')
        if up: g.plate(m, [(-.035, .07), (.035, .07), (.035, -.02), (.02, -.13), (-.02, -.13), (-.035, -.02)], .052, y, (0, z))
        else: g.plate(m, [(-.03, .07), (.03, .07), (.03, -.02), (-.03, -.02)], .052, y, (0, z)); g.plate(m, [(.03, -.02), (0, -.02), (.05, -.13), (.08, -.13)], .052, y, (0, z)); g.plate(m, [(0, -.02), (-.03, -.02), (-.075, -.12), (-.045, -.13)], .052, y, (0, z)); g.plate(m, [(.03, .06), (.08, .0), (.06, -.01), (.03, .03)], .052, y, (0, z))
        g.box('dark', (0, .11, z + .18), (.36, .14, .02), .004)
    return g


@item
def sigbox():
    """信号の制御箱(柱つけ)と押しボタン"""
    g = G(); g.box('ac', (0, .20, 1.55), (.42, .28, .75), .015); g.box('ac2', (0, .345, 1.55), (.36, .012, .66), .004); g.box('dark', (.13, .355, 1.5), (.03, .02, .10), .004); [g.tube('galv', [(-.185, .345, z - .04), (-.185, .345, z + .04)], .009, 6) for z in (1.3, 1.8)]; g.box('ac', (0, .20, 1.94), (.46, .33, .03), .008)
    for z in (1.3, 1.8): g.lathe('galv', [(.085, -.02), (.085, .02)], (0, 0, z), 12)
    g.tube('dark', [(.1, .2, 1.18), (.1, .1, .9), (.06, .02, .6), (.06, .02, .1)], .018, 5); g.box('yellow', (0, -.12, 1.05), (.16, .11, .30), .02); g.box('red', (0, -.178, 1.02), (.05, .012, .05), .005); g.box('white', (0, -.177, 1.13), (.11, .006, .05), 0); return g


SIGNAL = []; SIGOBJ = []                                                      # SIGOBJ=コマで灯りが変わる灯器


def signal(p, f, n, H):
    """信号柱。p=柱、f=灯器の向き、n=腕と反対の向き"""
    p, f, n = (np.array(q, float) for q in (p, f, n)); f /= np.hypot(*f); n /= np.hypot(*n); key = '%d' % round(math.degrees(math.atan2(n[0] * f[1] - n[1] * f[0], n @ f))); r = face(f); C_, S_ = math.cos(r), math.sin(r); L = lambda w: np.array((w[0] * C_ + w[1] * S_, -w[0] * S_ + w[1] * C_)); a = L(-n)
    if ('pole', key) not in ITEMS:
        g = G(); g.lathe('pole', [(.16, 0), (.16, .02), (.12, .05), (.105, .5), (.095, 1.1), (.075, 5.4), (.06, 6.4), (.03, 6.44), (0, 6.45)], n=14)
        for z in (.35, 2.05): g.lathe('pole', [(.112, -.03), (.115, 0), (.108, .03)], (0, 0, z), 14)
        q = lambda t, z: (a[0] * t, a[1] * t, z); g.tube('pole', [q(0, 5.55), q(.5, 5.82), q(1.2, 5.95), q(3.95, 6.02)], .042, 8); g.tube('pole', [q(0, 5.05), q(1.9, 5.93)], .018, 5); g.lathe('galv', [(.085, -.05), (.085, .05)], (0, 0, 5.55), 12)
        for t in (3.05, 3.75): g.box('pole', (*q(t, 0)[:2], 5.80), (.05, .05, .42), .004)
        g.tube('black', [q(.06, 5.4), q(.8, 5.78), q(3.0, 5.92), q(3.1, 5.6)], .010, 4); [g.box('pole', (0, .09, z), (.06, .16, .04), .004) for z in (2.62, 3.18)]
        g.box('white', (*q(2.2, 0)[:2], 5.62), (1.05, .03, .34), .006); g.box('blue', (q(2.2, 0)[0], q(2.2, 0)[1] + .017, 5.62), (1.0, .004, .29), 0); g.text('white', '渋谷駅前', (q(2.2, 0)[0], q(2.2, 0)[1] + .021, 5.655), .17); g.text('white', 'Shibuya Sta.', (q(2.2, 0)[0], q(2.2, 0)[1] + .021, 5.53), .075); ITEMS['pole%s' % key] = lambda g=g: g; ITEMS['pole', key] = 1
    put('pole%s' % key, H, *p, .13, r); q = p - n * 3.4 + f * .06; c_ = put(('sigcar', 'red'), H, *q, 5.60, r); q = p + f * .20; w_ = put(('sigped', 'green'), H, *q, 2.90, r); put('sigbox', H, *p, .13, r + math.pi); SIGNAL.append((float(p[0]), float(p[1]), .35))
    go = abs(f[0]) > .7                                                        # 東西を走る車から見える灯器だけ青になる
    for o, M in ((c_, [mesh(('sigcar', k), H) for k in ('red', 'green' if go else 'red')]), (w_, [mesh(('sigped', k), H) for k in ('green', 'off', 'red')])):
        o['s'] = [m.name for m in M]; SIGOBJ.append(o)
        for m in M: m.use_fake_user = True


@item
def lamp(t=0):
    """歩道の街灯: 高さ7.4m、灯2つ"""
    g = G(); g.lathe('pole', [(.20, 0), (.20, .03), (.15, .08), (.14, .85), (.155, .90), (.12, .98), (.075, 1.10), (.055, 7.2), (.07, 7.25), (.07, 7.35), (.035, 7.42), (.02, 7.6), (0, 7.62)], n=14); g.box('dark', (0, .142, .5), (.12, .01, .3), .003)
    for s in (-1, 1):
        g.tube('pole', [(0, 0, 6.6), (s * .35, 0, 6.72), (s * .62, 0, 6.98), (s * .8, 0, 7.14)], .022, 6); g.tube('pole', [(0, 0, 7.2), (s * .8, 0, 7.2)], .024, 6); g.lathe('pole', [(.03, .30), (.06, .24), (.10, .20), (.27, .13), (.28, .10), (.20, .10)], (s * .8, 0, 6.95), 18); g.lathe('l_warm', [(.19, .11), (.215, .02), (.19, -.08), (.11, -.16), (0, -.18)], (s * .8, 0, 6.95), 16)
    g.box('white', (0, .085, 2.35), (.24, .012, .34), .004); g.box('green', (0, .093, 2.42), (.21, .004, .15), 0); g.text('white', '43', (0, .097, 2.42), .10); g.lathe('galv', [(.075, -.015), (.075, .015)], (0, 0, 2.35), 12); return g


@item
def sign(k='stop'):
    """道路標識"""
    g = G(); g.tube('galv', [(0, 0, 0), (0, 0, 3.0)], .030, 8); g.lathe('galv', [(.034, 0), (.034, .02), (0, .035)], (0, 0, 3.0), 8); z = 2.62; circ = lambda r, n=28: [(r * math.cos(i / n * TAU), r * math.sin(i / n * TAU)) for i in range(n)]; y = .05; c = (0, z)
    for dz in (-.12, .12): g.box('galv', (0, .03, z + dz), (.30, .02, .035), .003)
    if k == 'stop': q = [(-.40, .20), (.40, .20), (0, -.46)]; g.plate('white', q, y - .012, y, c); g.plate('red', [(a * .92, b * .92 - .004) for a, b in q], y, y + .003, c); g.text('white', '止まれ', (0, y + .006, z + .06), .17)
    elif k == 'nopark': g.plate('red', circ(.30), y - .012, y, c); g.plate('blue', circ(.245), y, y + .003, c); a = .76; w = .028; g.plate('red', [(-.25 * a - w, .25 * a), (-.25 * a, .25 * a + w), (.25 * a + w, -.25 * a), (.25 * a, -.25 * a - w)], y, y + .006, c); g.box('white', (0, y, z - .45), (.36, .012, .16), .003); g.text('navy', '終日', (0, y + .008, z - .45), .11)
    elif k == 'speed': g.plate('white', circ(.30), y - .012, y, c); g.plate('red', circ(.295), y, y + .002, c); g.plate('white', circ(.23), y, y + .004, c); g.text('blue', '40', (0, y + .007, z), .30)
    elif k == 'cross': q = [(-.33, -.30), (.33, -.30), (.33, .10), (0, .40), (-.33, .10)]; g.plate('white', q, y - .012, y, c); g.plate('blue', [(a * .94, b * .94) for a, b in q], y, y + .003, c); g.plate('white', [(-.24, -.22), (.24, -.22), (0, .26)], y, y + .005, c); g.disc('navy', (0, y + .008, z + .06), .03, 10, 'y'); g.plate('navy', [(-.028, .03), (.028, .03), (.03, -.05), (.07, -.16), (.03, -.16), (0, -.07), (-.04, -.16), (-.075, -.16), (-.03, -.05)], y, y + .008, c)
    else: g.box('white', (0, y - .006, z), (.92, .012, .42), .004); g.box('blue', (0, y + .002, z), (.89, .004, .39), 0); g.plate('white', [(-.40, .085), (.18, .085), (.18, .155), (.40, 0), (.18, -.155), (.18, -.085), (-.40, -.085)], y, y + .006, c); g.text('rubber', '一方通行', (-.10, y + .0075, z), .125)
    return g


@item
def guide(v=0):
    """案内標識: 片持ち柱に青い板 3.4×1.9m"""
    g = G(); g.lathe('galv', [(.20, 0), (.20, .03), (.13, .06), (.11, 5.2), (.09, 7.0), (0, 7.03)], n=14)
    for z in (5.35, 6.65): g.tube('galv', [(0, 0, z), (2.9, 0, z)], .05, 8)
    x = 1.95; g.box('white', (x, .09, 6.0), (3.4, .05, 1.9), .02); g.box('blue', (x, .118, 6.0), (3.32, .006, 1.82), 0)
    for i in range(4): g.box('galv', (x - 1.2 + i * .8, .045, 6.0), (.06, .04, 1.8), .004)
    y = .125; W = lambda *P: g.plate('white', P, y - .002, y, (x, 6.0)); W(*(((.09, -.75), (-.09, -.75), (-.09, -.10), (-.92, -.10), (-.92, -.24), (-1.22, -.01), (-.92, .22), (-.92, .08), (-.09, .08), (-.09, .30), (-.22, .30), (0, .62), (.22, .30), (.09, .30), (.09, .08), (.92, .08), (.92, .22), (1.22, -.01), (.92, -.24), (.92, -.10), (.09, -.10)) if v == 0 else ((.09, -.75), (-.09, -.75), (-.09, -.10), (-.92, -.10), (-.92, -.24), (-1.22, -.01), (-.92, .22), (-.92, .08), (.92, .08), (.92, .22), (1.22, -.01), (.92, -.24), (.92, -.10), (.09, -.10))))
    A = [('原宿', 'Harajuku'), ('道玄坂', 'Dogenzaka'), ('宮益坂', 'Miyamasuzaka')] if v == 0 else [('渋谷駅', 'Shibuya Sta.'), ('神泉', 'Shinsen'), ('青山', 'Aoyama')]
    for (j, e), (tx, tz) in zip(A, ((.0, .74), (1.12, .52), (-1.10, .52))): g.text('white', j, (x + tx, y + .002, 6.0 + tz), .22); g.text('white', e, (x + tx, y + .002, 5.83 + tz), .095)
    return g


@item
def guard():
    """歩道のガードパイプ 2m(X方向、-1..1。柱は左端)"""
    g = G(); g.lathe('pole', [(.075, 0), (.075, .015), (.042, .03), (.042, .90), (.034, .925), (0, .935)], (-1, 0, 0), 10)
    for z, r in ((.80, .027), (.52, .021), (.26, .021)): g.tube('pole', [(-1, 0, z), (1, 0, z)], r, 8, False)
    for x in (-.5, 0, .5): g.tube('pole', [(x, 0, .26), (x, 0, .80)], .011, 5, False)
    g.box('yellow', (-1, .045, .74), (.05, .006, .08), 0); return g


@item
def bollard(v=0):
    g = G()
    if v == 0: g.lathe('galv', [(.10, 0), (.10, .01), (.057, .02), (.057, .78), (.045, .82), (0, .83)], n=16); g.lathe('l_yel', [(.059, .60), (.059, .68)], n=16); g.lathe('dark', [(.0585, .50), (.0585, .52)], n=16)
    else: g.lathe('granite', [(.17, 0), (.17, .42), (.15, .50), (.09, .56), (0, .58)], n=18); g.lathe('granite', [(.178, .30), (.178, .34)], n=18)
    return g


def vend_face(g, W, z0, z1, y, seed, rows=3):
    """自販機の見本の棚"""
    r = random.Random(seed); n = 9
    for j in range(rows):
        z = z0 + (z1 - z0) * j / rows + .02; g.box('white', (0, y - .03, z - .012), (W, .07, .014), 0); g.box('l_white', (0, y + .003, z - .012), (W, .006, .018), 0)
        for i in range(n): x = -W / 2 + W * (i + .5) / n; h = r.choice((.115, .15, .19)); m = 'can%d' % r.randint(1, 5); g.lathe(m, [(.026, .0), (.029, .01), (.029, h * .72), (.018, h * .9), (.014, h), (0, h)], (x, y - .035, z), 8); g.box('l_blue' if r.random() < .6 else 'l_red', (x, y + .004, z - .034), (.05, .006, .018), 0)


@item
def vending(c='red', seed=1):
    """自販機 1.04×0.74×1.83"""
    g = G(); w, d, h = 1.04, .72, 1.83; g.box('steel', (0, 0, .03), (w - .1, d - .1, .06), 0); g.box(c, (0, -.03, .06 + (h - .06) / 2), (w, d - .06, h - .06), .02); y = d / 2 - .03; g.box(c, (0, y, .06 + (h - .06) / 2), (w, .06, h - .06), .018)
    g.box('l_face', (0, y + .012, 1.27), (w - .14, .045, .90), .004); vend_face(g, w - .18, .88, 1.70, y + .085, seed)
    for x in (-1, 1): g.box('dark', (x * (w / 2 - .055), y + .065, 1.27), (.025, .09, .94), .006)
    for z in (.81, 1.735): g.box('dark', (0, y + .065, z), (w - .09, .09, .025), .006)
    g.box('dark', (.05, y + .034, .38), (.56, .012, .20), .004); g.box('glass', (.05, y + .046, .395), (.52, .012, .15), .003); g.box('white', (-.38, y + .034, .62), (.16, .02, .26), .008); g.box('dark', (-.38, y + .047, .69), (.09, .008, .014), 0); g.disc('steel', (-.34, y + .046, .62), .02, 10, 'y'); g.box('led_o', (-.39, y + .047, .575), (.07, .006, .025), 0); g.box('dark', (-.38, y + .034, .40), (.08, .02, .08), .01)
    g.text('white', 'つめた〜い', (.24, y + .036, .71), .065); g.text('white', 'あったか〜い', (-.08, y + .036, .71), .05); g.box('dark', (0, -d / 2 + .005, .5), (w * .7, .012, .5), 0); return g


@item
def bins(v=0):
    """0=空き容器の回収箱2つ 1=網のごみ箱"""
    g = G()
    if v == 0:
        for x, c, m in ((-.27, 'blue', 'ビン・カン'), (.27, 'teal', 'ペット')):
            g.box(c, (x, 0, .45), (.46, .42, .84), .05); g.box('dark', (x, .0, .885), (.42, .38, .05), .02); g.disc('black', (x, .213, .68), .085, 16, 'y'); g.lathe('white', [(.085, 0), (.10, .006), (.11, .0)], (x, .211, .68), 16, 'y'); g.text('white', m, (x, .214, .46), .075)
    else:
        for z in (.05, .28, .52, .75): g.tube('steel', [((.2 + z * .06) * math.cos(i / 20 * TAU), (.2 + z * .06) * math.sin(i / 20 * TAU), z) for i in range(21)], .008, 4, False)
        for i in range(20): a = i / 20 * TAU; g.tube('steel', [(.203 * math.cos(a), .203 * math.sin(a), .05), (.245 * math.cos(a), .245 * math.sin(a), .75)], .004, 3, False)
        g.ell('white', (0, 0, .34), (.19, .19, .28), 12, 7)
    return g


@item
def bench(v=0):
    """0=背なしの石と木 1=バス停の座面"""
    g = G()
    if v == 2: pp.bench(0, 0, -1); g.parts(pp.B)                               # 背もたれつき(アセット庫 sky_shop)
    elif v == 0:
        for x in (-.75, .75): g.box('granite', (x, 0, .19), (.22, .44, .38), .02)
        for i in range(5): g.box('wood', (0, -.18 + i * .09, .41), (2.0, .078, .045), .01)
        for x in (-.33, .33): g.tube('steel', [(x, -.2, .43), (x, -.2, .60), (x, .2, .60), (x, .2, .43)], .016, 6)
    else:
        for x in (-.65, .65): g.tube('galv', [(x, 0, 0), (x, 0, .42)], .03, 8); g.box('galv', (x, 0, .01), (.18, .18, .02), 0)
        g.box('galv', (0, 0, .41), (1.8, .06, .05), .006)
        for x in (-.65, 0, .65): g.box('teal', (x, .02, .45), (.52, .36, .04), .018); g.box('teal', (x, -.17, .60), (.52, .03, .26), .014)
    return g


@item
def planter(v=0):
    """植栽ます。0=1.8×0.9 石 1=丸い鉢 2=店先の細長い鉢"""
    g = G()
    if v == 0:
        for sx, sy, w, d in ((0, 1, 1.8, .14), (0, -1, 1.8, .14), (1, 0, .13, .64), (-1, 0, .13, .64)): g.box('granite', (sx * .83, sy * .38, .20), (w, d, .40), .025)
        g.box('soil', (0, 0, .28), (1.56, .64, .1), 0); leaves(g, 2600, lambda r: hull(r, .74, .31, .30, .86), .045, 3); g.box('soil', (0, 0, .52), (1.2, .40, .4), .05); leaves(g, 260, lambda r: (r.uniform(-.7, .7), r.choice((-1, 1)) * r.uniform(.26, .32), .37 + r.random() * .05), .03, 5, 'cloth_w')
    elif v == 1: g.lathe('conc', [(.24, 0), (.30, .06), (.36, .46), (.38, .48), (.38, .52), (.33, .52), (.31, .44), (0, .44)], n=22); leaves(g, 1500, lambda r: tuple(np.add(hull(r, .40, .40, .45, 1.15), 0)), .05, 4); g.ell('soil', (0, 0, .78), (.26, .26, .26), 10, 6)
    else:
        if v == 3: pp.planter(0, 0, 0); g.parts(pp.B); return g                # 木の箱と草花(アセット庫 sky_shop)
        g.box('brown', (0, 0, .2), (.9, .28, .40), .015); g.box('soil', (0, 0, .4), (.84, .22, .02), 0); q = random.Random(9)
        for x, f, k in ((-.30, pp.plant_shrub, 1.25), (-.10, pp.plant_broad, .62), (.12, pp.plant_shrub, 1.4), (.32, pp.plant_narrow, .8)): f((x, 0, .4), q, k)
        g.parts(pp.B)
    return g


@item
def trafo(v=0):
    """配電の地上機器 1.1×0.45×1.45"""
    g = G(); m = ('olive', 'cub')[v]; g.box('conc', (0, 0, .06), (1.2, .55, .12), .015); g.box(m, (0, 0, .80), (1.1, .45, 1.36), .015); g.box(m, (0, 0, 1.50), (1.16, .52, .05), .015)
    for sy in (1, -1):
        for x in (-.27, .27):
            g.box(m, (x, sy * .228, .80), (.52, .016, 1.26), .005)
            for i in range(6): g.box('dark', (x, sy * .238, 1.18 + i * .035), (.34, .006, .012), 0)
        g.box('galv', (.03, sy * .238, .85), (.055, .01, .20), .003); g.box('dark', (.03, sy * .25, .85), (.026, .024, .12), .005); [g.tube('galv', [(x, sy * .24, z - .05), (x, sy * .24, z + .05)], .011, 6) for x in (-.525, .525) for z in (.35, 1.25)]
    g.box('yellow', (-.27, .24, .98), (.13, .004, .13), 0); g.text('navy', '高圧危険', (.27, .24, .98), .07); return g


@item
def hydrant():
    """消火栓の標識"""
    g = G(); g.tube('red', [(0, 0, 0), (0, 0, 2.9)], .030, 8); g.disc('red', (0, .04, 2.75), .29, 28, 'y', .015); g.lathe('white', [(.262, 0), (.262, .003), (.245, .003)], (0, .04, 2.75), 28, 'y', False); g.text('white', '消火栓', (0, .045, 2.75), .15); g.box('white', (0, .035, 2.12), (.80, .015, .40), .005); g.box('red', (0, .044, 2.27), (.78, .004, .08), 0); g.text('navy', '防災は地域から', (0, .046, 2.08), .085)
    for z in (2.0, 2.24, 2.7): g.lathe('galv', [(.035, -.015), (.035, .015)], (0, 0, z), 8)
    return g


@item
def board(v=0):
    """ポスター掲示板。0=自立1.9×1.3 1=地図つき案内板(夜は光る)"""
    g = G()
    if v == 0:
        for x in (-.98, .98): g.box('brown', (x, 0, 1.05), (.07, .07, 2.1), .008)
        g.box('brown', (0, 0, 1.40), (1.92, .06, 1.24), .01); g.box('olive', (0, .034, 1.40), (1.82, .008, 1.14), 0); g.box('brown', (0, .02, 2.10), (2.12, .22, .05), .01); r = random.Random(4); x = -.80
        for w, h, m, t in ((.30, .42, 'cream', '文化祭'), (.42, .30, 'cloth_g', '献血'), (.30, .42, 'white', '防犯'), (.42, .60, 'l_yel', '冬の音楽会')):
            z = 1.42 + r.uniform(-.14, .14); g.box(m, (-x - w / 2, .042, z), (w, .004, h), 0); g.box(('red', 'navy', 'teal', 'red')[r.randrange(4)], (-x - w / 2, .046, z - h * .25), (w * .8, .003, h * .3), 0); g.text('navy' if m != 'cloth_g' else 'white', t, (-x - w / 2, .046, z + h * .25), min(.1, w / len(t))); x += w + .05
    else:
        g.box('dark', (0, 0, 1.0), (1.0, .16, 2.0), .02); g.box('l_blue', (0, .082, 1.86), (.92, .008, .17), 0); g.text('white', '周辺案内図', (0, .088, 1.86), .11); g.box('l_face', (0, .082, 1.22), (.88, .008, 1.02), 0); r = random.Random(2)
        for i in range(26): x, z = r.uniform(-.38, .38), r.uniform(.78, 1.66); g.box(r.choice(('l_map1', 'l_map2')), (x, .087 + i * .0001, z), (r.uniform(.04, .14), .003, r.uniform(.04, .10)), 0)
        for x, z, w, h in ((0, 1.2, .86, .03), (.1, 1.2, .03, .98), (-.2, 1.2, .02, .98), (0, 1.45, .86, .018), (0, .95, .86, .018)): g.box('l_yel', (x, .0885, z), (w, .003 + w * .0008, h), 0)
        g.disc('l_red', (.1, .093, 1.2), .022, 12, 'y')
    return g


@item
def nobori(c='red', t='営業中'):
    """のぼり: 高さ2.4、布 0.45×1.5"""
    g = G(); g.lathe('dark', [(.20, 0), (.20, .05), (.15, .09), (.03, .10)], n=16); g.tube('white', [(0, 0, .08), (0, 0, 2.4)], .011, 6); g.tube('white', [(0, 0, 2.33), (-.46, .02, 2.33)], .007, 5); m = {'red': 'cloth_r', 'green': 'cloth_g', 'navy': 'cloth_n'}[c]; nx, nz = 6, 14; V = []
    f = lambda a, b: (-.02 - .43 * a, .025 * math.sin(a * 5 + b * 4) * (.3 + b), 2.32 - 1.5 * b)
    for s in (1, -1): V = [tuple(np.add(f(i / nx, j / nz), (0, s * .003, 0))) for j in range(nz + 1) for i in range(nx + 1)]; F = [(j * 7 + i, j * 7 + i + 1, j * 7 + i + 8, j * 7 + i + 7) for j in range(nz) for i in range(nx)]; g.add(m, V, F if s > 0 else [q[::-1] for q in F], True)
    k = 1.2 / len(t)
    for i, ch in enumerate(t): p = f(.5, (i + .5) / len(t) * .86 + .06); [g.text('cloth_w', ch, (p[0], p[1] + .04, p[2]), min(k, .34))]
    return g


@item
def astand(v=0):
    """0=A型の立て看板 1=メニュー台 2=光る電飾スタンド 3=黒板(アセット庫 sky_shop)"""
    g = G()
    if v == 3: pp.a_sign(0, 0, 'red', .95, .55); g.parts(pp.B); return g
    if v == 0:
        for s in (1, -1):
            P = lambda x, z: (x, s * (.26 - z * .22), z); g.add('wood', [P(-.28, .03), P(.28, .03), P(.28, 1.02), P(-.28, 1.02)], [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)])
            for x in (-.28, .28): g.tube('wood', [P(x, 0), P(x, 1.06)], .018, 5)
            for z in (.06, 1.03): g.tube('wood', [P(-.28, z), P(.28, z)], .018, 5)
            g.add('black', [np.add(P(x, z), (0, s * .008, 0)) for x, z in ((-.25, .12), (.25, .12), (.25, .98), (-.25, .98))], [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)])
        h = G(); [h.text(m, t, (0, 0, z), k) for m, t, z, k in (('cream', '本日のおすすめ', .86, .065), ('yellow', '日替わり', .68, .11), ('white', '九百八十円', .54, .09), ('cream', 'コーヒー付き', .38, .065))]
        for i, f in enumerate(h.F): V = [h.V[q] for q in f]; g.add(h.K[h.I[i]], [(x, .26 - z * .22 + .012, z) for x, y, z in V], [tuple(range(len(V)))])
    elif v == 1:
        g.box('dark', (0, 0, .02), (.42, .34, .04), .01); g.tube('dark', [(0, 0, .03), (0, -.02, .95)], .02, 8); g.box('wood', (0, .0, 1.12), (.52, .05, .40), .012); g.box('cream', (0, .03, 1.12), (.46, .012, .34), 0); g.text('navy', 'お品書き', (0, .040, 1.24), .055); r = random.Random(1)
        for i in range(6): g.box('dark', (.05, .038, 1.18 - i * .036), (r.uniform(.18, .28), .003, .009), 0); g.box('red', (-.18, .038, 1.18 - i * .036), (.045, .003, .009), 0)
        g.tube('dark', [(0, -.02, 1.32), (0, .02, 1.42), (0, .10, 1.43)], .008, 5); g.box('l_warm', (0, .10, 1.415), (.12, .04, .02), .005)
    else: g.box('dark', (0, 0, .06), (.5, .34, .12), .02); g.box('galv', (0, 0, .82), (.48, .2, 1.4), .02); [g.box('l_face', (0, s * .102, .82), (.42, .006, 1.32), 0) for s in (1, -1)]; g.box('l_red', (0, .107, 1.30), (.42, .004, .30), 0); g.text('white', '喫茶', (0, .111, 1.30), .19); g.text('navy', '軽食', (0, .108, .96), .14); g.text('navy', '二階へどうぞ', (0, .108, .70), .065); g.plate('red', [(-.06, -.05), (.06, -.05), (0, .07)], .10, .109, (0, .48))
    return g


@item
def table():
    """店先の丸テーブルと椅子(アセット庫 sky_shop)"""
    pp.table_set(0, 0, random.Random(1)); g = G(); g.parts(pp.B); return g


@item
def awning(w=3, c='red'):
    """店先のテント。原点=壁の上端、幅 w、出 1.0"""
    g = G(); a, b = {'red': ('cloth_r', 'cloth_w'), 'green': ('cloth_g', 'cloth_w'), 'navy': ('cloth_n', 'cloth_n')}[c]; n = w * 4; f = lambda t: (.05 + .95 * t, -.42 * t - .05 * math.sin(t * math.pi)); q = [f(t) for t in np.linspace(0, 1, 5)]
    for i in range(n):
        x0, x1 = -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n; m = a if i % 2 else b
        for (y0, z0), (y1, z1) in zip(q, q[1:]): g.quad(m, [(x0, y0, z0), (x0, y1, z1), (x1, y1, z1), (x1, y0, z0)]); g.quad(m, [(x1, y0, z0 - .006), (x1, y1, z1 - .006), (x0, y1, z1 - .006), (x0, y0, z0 - .006)])
        y, z = q[-1]; V = [(x0, y, z), (x1, y, z), (x1, y + .01, z - .16), ((x0 + x1) / 2, y + .012, z - .21), (x0, y + .01, z - .16)]; g.add(m, V, [(0, 4, 3, 2, 1), (0, 1, 2, 3, 4)][::1])
    for x in (-w / 2, w / 2):
        s = -1 if x < 0 else 1; V = [(x, .05, 0)] + [(x, y, z) for y, z in q[1:]] + [(x, .05, -.42)]; g.add(a, V + V, [tuple(range(6)), tuple(range(11, 5, -1))])
    for x in np.linspace(-w / 2 + .05, w / 2 - .05, w): g.tube('galv', [(x, .02, -.45), (x, .96, -.45)], .011, 5); g.tube('galv', [(x, .02, -.1), (x, .96, -.44)], .011, 5)
    g.tube('galv', [(-w / 2, .97, -.45), (w / 2, .97, -.45)], .014, 5); g.box(a, (0, .04, .0), (w, .1, .10), .015); return g


@item
def stuff(v=0):
    """0=段ボールの山 1=台車と箱 2=飲料ケースの積み重ね 3=工事用コーンとバー 4=ポリバケツ 5=傘立てと玄関マット"""
    g = G(); r = random.Random(v)
    if v == 0:
        for x, y, z, w, d, h, a in ((-.25, 0, 0, .5, .38, .34, .06), (.27, .02, 0, .42, .36, .42, -.1), (-.22, 0, .34, .44, .34, .30, -.08), (.27, 0, .42, .36, .30, .25, .15), (-.2, .02, .64, .32, .28, .2, .2)): g.box('card', (x, y, z + h / 2), (w, d, h), .008, a); g.box('cream', (x, y, z + h + .001), (.05, d * .98, .003), 0, a); g.box('cream', (x, y, z + h - .04), (.052, d + .004, .08), 0, a); g.box('navy', (x + .1, y + d / 2 + .001, z + h * .45), (.10, .004, .06), 0, a)
    elif v == 1:
        g.box('blue', (0, 0, .19), (.60, .90, .05), .02); g.tube('galv', [(-.26, -.42, .2), (-.26, -.46, .95), (-.20, -.47, 1.0), (.20, -.47, 1.0), (.26, -.46, .95), (.26, -.42, .2)], .016, 6)
        for x in (-.22, .22):
            for y in (-.33, .33): g.tube('rubber', [(x - .02, y, .065), (x + .02, y, .065)], .065, 12); g.box('steel', (x, y, .14), (.07, .08, .06), .005)
        for z, w in ((.215, .5), (.515, .46), (.80, .36)): g.box('card', (r.uniform(-.03, .03), .06, z + .145), (w, .55, .28), .008, r.uniform(-.1, .1))
    elif v == 2:
        for x in (-.23, .23):
            for j in range(4 if x < 0 else 3):
                z = .30 * j; m = ('yellow', 'red', 'yellow', 'blue')[j]; g.box(m, (x, 0, z + .145), (.42, .33, .275), .014)
                for s in (-1, 1): g.box('dark', (x, s * .167, z + .20), (.14, .006, .05), .002); [g.box(m, (x, s * .168, z + q), (.40, .012, .02), .003) for q in (.06, .13, .255)]
    elif v == 3:
        for x in (-.95, .95):
            g.box('rubber', (x, 0, .02), (.38, .38, .04), .02); g.lathe('orange', [(.145, .04), (.135, .06), (.035, .68), (.032, .70), (0, .70)], (x, 0, 0), 18)
            for z0, z1 in ((.26, .38), (.48, .58)): f = lambda z: .137 - .102 * (z - .06) / .62 + .002; g.lathe('white', [(f(z0), z0), (f(z1), z1)], (x, 0, 0), 18)
        for i in range(8): g.tube('yellow' if i % 2 else 'dark', [(-.92 + i * .23, 0, .62), (-.92 + (i + 1) * .23, 0, .62)], .018, 8)
    elif v == 4:
        for x, m in ((-.27, 'blue'), (.27, 'teal')): g.lathe(m, [(.19, 0), (.20, .02), (.24, .56), (.255, .57), (.255, .60)], (x, 0, 0), 18); g.lathe('dark' if x > 0 else m, [(.265, .585), (.265, .62), (.20, .66), (.05, .68), (0, .68)], (x, 0, 0), 18); g.tube('dark', [(x - .06, 0, .67), (x - .05, 0, .71), (x + .05, 0, .71), (x + .06, 0, .67)], .01, 5)
        g.ell('white', (.02, .30, .16), (.24, .2, .18), 12, 7)
    else:
        for z in (.12, .48): g.box('steel', (0, 0, z), (.62, .26, .025), .004)
        for x in (-.3, .3):
            for y in (-.12, .12): g.box('steel', (x, y, .25), (.02, .02, .5), 0)
        for i in range(5): x = -.22 + i * .11; m = ('black', 'navy', 'red', 'white', 'teal')[i]; g.tube(m, [(x, 0, .1), (x + .02, .01, .62)], .008, 6, r1=.032); g.tube('wood', [(x + .02, .01, .62), (x + .025, .012, .80), (x + .025, .05, .83), (x + .025, .075, .78)], .008, 5)
    return g


@item
def cctv(v=0):
    """0=壁つけの防犯カメラ 1=壁つけのスピーカー(原点=壁)"""
    g = G()
    if v == 0: g.box('white', (0, .02, 0), (.12, .04, .16), .01); g.tube('white', [(0, .03, 0), (0, .16, -.02), (0, .20, -.07)], .016, 6); g.box('white', (0, .28, -.11), (.10, .32, .10), .018); g.box('white', (0, .30, -.05), (.13, .38, .012), .004); g.disc('black', (0, .442, -.11), .038, 14, 'y')
    else: g.box('steel', (0, .03, 0), (.10, .06, .22), .006); g.lathe('ac', [(.05, 0), (.06, .10), (.10, .20), (.17, .30), (.18, .31), (.15, .30), (.05, .14), (0, .13)], (0, .08, .02), 18, 'y')
    return g


@item
def polecam():
    """街頭スピーカーと防犯カメラの柱"""
    g = G(); g.lathe('galv', [(.13, 0), (.13, .02), (.075, .05), (.06, 4.6), (0, 4.62)], n=12); s = ITEMS['cctv'](1); c = ITEMS['cctv'](0)
    for a in (.4, 2.6, 4.6): g.join(s, (-.06 * math.sin(a), .06 * math.cos(a), 4.1), a)
    for a in (0, 3.14): g.join(c, (-.06 * math.sin(a), .06 * math.cos(a), 3.4), a)
    g.box('ac', (0, .13, 2.5), (.30, .18, .42), .012); g.box('yellow', (0, .07, 1.75), (.26, .01, .34), .003); g.text('navy', '防犯カメラ', (0, .077, 1.82), .045); g.text('navy', '作動中', (0, .077, 1.70), .07); return g


@item
def conduit(h=5):
    """壁の電線管と箱(原点=壁の足元、高さ h)"""
    g = G()
    for x, r in ((0, .02), (.06, .014), (-.07, .028)): g.tube('ac2', [(x, .04, 0), (x, .04, h)], r, 6)
    for z in np.arange(.6, h, 1.2): g.box('galv', (0, .025, z), (.24, .03, .025), 0)
    g.box('ac', (.02, .08, h * .55), (.28, .14, .36), .01); g.box('ac2', (-.05, .06, h * .8), (.18, .10, .18), .01); g.tube('black', [(.1, .08, h * .55 + .18), (.16, .07, h * .62), (.12, .05, h * .7), (.06, .05, h * .78)], .008, 4); return g


@item
def wallac():
    """壁の架台に載せた室外機"""
    g = G(); g.join(ITEMS['split'](0), (0, .28, 0))
    for x in (-.25, .25): g.tube('steel', [(x, 0, .0), (x, .50, .0)], .018, 4); g.tube('steel', [(x, 0, -.38), (x, .46, -.02)], .016, 4)
    g.tube('cream', [(-.50, -.0 + .05, .06), (-.50, .05, -1.6)], .032, 6); return g


@item
def lid(v=0):
    """マンホールの蓋(径0.65)。1=四角い弱電の蓋"""
    g = G()
    if v:
        g.box('iron', (0, 0, .004), (.92, .62, .012), .003)
        for i in range(9):
            for j in range(6): g.box('iron', (-.40 + i * .1, -.25 + j * .1, .011), (.05, .05, .006), 0, .785)
        return g
    g.lathe('iron', [(.36, 0), (.36, .010), (.325, .012), (.325, .006), (.318, .006), (.318, .013), (.295, .013), (.295, .007), (0, .007)], n=32, smooth=False)
    for q, n, w in ((.265, 24, .042), (.205, 18, .042), (.145, 12, .042), (.085, 6, .05)):
        for i in range(n): a = i / n * TAU; g.box('iron', (q * math.cos(a), q * math.sin(a), .010), (.038, w, .007), 0, a)
    g.lathe('iron', [(.045, .013), (0, .013)], n=12); return g


@item
def grate():
    """側溝の格子蓋 1.0×0.30"""
    g = G(); g.box('dark', (0, 0, .002), (1.0, .30, .004), 0)
    for y in (-.14, .14): g.box('galv', (0, y, .008), (1.0, .018, .016), 0)
    for i in range(25): g.box('galv', (-.48 + i * .04, 0, .008), (.009, .28, .014), 0)
    for y in (-.05, .05): g.box('galv', (0, y, .007), (1.0, .008, .010), 0)
    return g


@item
def tactline():
    """線状の点字ブロックの突起 3m(X方向)"""
    g = G()
    for i in range(10):
        for j in range(4): g.box('tact', (-1.35 + i * .3, -.1125 + j * .075, .0), (.27, .022, .012), .004)
    return g


@item
def tactdot(n=8):
    """点状の点字ブロック n 枚×2列"""
    g = G(); g.box('tact', (0, 0, .003), (n * .3, .6, .006), .001)
    for i in range(n * 5):
        for j in range(10): x, y = -n * .15 + .03 + i * .06, -.27 + j * .06; g.lathe('tact', [(.012, .006), (.008, .011), (0, .0115)], (x, y, 0), 6)
    return g


@item
def shelter(v=0):
    """バス停の上屋 4m(X方向)。正面(+Y)が乗り場。v: 0=ベンチ 1=時刻表と路線図 2=柵と誘導表示"""
    g = G(); h = 2.75
    for x in (-1.6, 1.6):
        g.box('white', (x, -.55, h / 2), (.12, .16, h), .02); g.box('conc', (x, -.55, .02), (.34, .38, .04), .01); g.tube('white', [(x, -.55, h - .5), (x, .2, h - .05), (x, 1.05, h + .10)], .045, 8); g.box('white', (x, .05, h + .06), (.09, 2.5, .12), .012)
    for y, z in ((-1.25, h + .02), (0.05, h + .10), (1.35, h + .20)): g.box('white', (0, y, z), (4., .10, .12), .012)
    for x in np.linspace(-1.975, 1.975, 6): g.tube('galv', [(x, -1.27, h + .105), (x, 1.37, h + .245)], .028, 6)
    for i in range(5): x0 = -2 + i * .8; g.add('roofpc', [(x0, -1.26, h + .10), (x0 + .8, -1.26, h + .10), (x0 + .8, 1.36, h + .24), (x0, 1.36, h + .24), (x0, -1.26, h + .085), (x0 + .8, -1.26, h + .085), (x0 + .8, 1.36, h + .225), (x0, 1.36, h + .225)], [(0, 1, 2, 3), (7, 6, 5, 4)])
    g.box('galv', (0, -1.32, h + .04), (4., .12, .10), .01); g.box('l_white', (0, .1, h + .0), (3.0, .09, .05), .008)
    if v == 0: b = ITEMS['bench'](1); g.join(b, (-.92, -.24, 0)); g.join(b, (.92, -.24, 0)); [g.tube('galv', [(x, -.95, 0), (x, -.95, 1.05)], .02, 6) for x in (-1.6, 0, 1.6)]; g.box('glass', (0, -.95, .68), (3.1, .012, .7), .002); g.tube('galv', [(-1.6, -.95, 1.05), (1.6, -.95, 1.05)], .02, 6)
    elif v == 1:
        g.box('dark', (0, -.55, 1.45), (1.9, .10, 1.2), .015); g.box('l_face', (-.48, -.497, 1.45), (.84, .008, 1.08), 0); g.box('l_face', (.48, -.497, 1.45), (.84, .008, 1.08), 0); g.box('l_blue', (.48, -.492, 1.90), (.84, .004, .16), 0); g.text('white', '時刻表', (.48, -.489, 1.90), .11)
        for i in range(17):
            z = 1.78 - i * .051; g.box('navy', (.84, -.491, z), (.05, .003, .022), 0); m = random.Random(i)
            for j in range(m.randint(3, 9)): g.box('dark', (.74 - j * .062, -.491, z), (.030, .003, .018), 0)
        g.text('navy', '路線案内', (-.48, -.492, 1.90), .10)
        for m, z, k in (('red', 1.72, 0), ('blue', 1.56, .1), ('teal', 1.40, .05), ('orange', 1.24, .12)): g.box(m, (-.48 + k * .5, -.491, z), (.70 - k, .003, .018), 0); [g.disc('white', (-.48 + k * .5 - .3 + q * .1, -.488, z), .015, 8, 'y') for q in range(7)]
    else:
        for x in (-1.6, -.55, .5, 1.6): g.tube('galv', [(x, .62, 0), (x, .62, .95)], .022, 6)
        for z in (.5, .95): g.tube('galv', [(-1.6, .62, z), (.5, .62, z)], .02, 6)
        g.box('dark', (0, .72, h - .32), (1.9, .12, .36), .015); g.box('l_blue', (0, .784, h - .32), (1.84, .006, .30), 0); g.text('white', 'バスのりば', (-.18, .789, h - .32), .18); g.disc('l_yel', (.72, .790, h - .32), .11, 20, 'y'); g.text('navy', '5', (.72, .793, h - .32), .16); g.box('led_o', (-1.0 + 1.0, .655, h - .32), (1.5, .004, .12), 0)
    return g


@item
def buspole(n='51'):
    """バス停の標柱"""
    g = G(); g.lathe('dark', [(.24, 0), (.24, .05), (.08, .10)], n=18); g.tube('white', [(0, 0, .08), (0, 0, 2.5)], .03, 8); g.disc('white', (0, .05, 2.35), .24, 26, 'y', .06); g.disc('l_red', (0, .054, 2.35), .215, 26, 'y'); g.text('white', 'バス', (0, .058, 2.40), .13); g.text('white', n, (0, .058, 2.27), .10); g.box('white', (0, .03, 1.45), (.42, .05, .95), .01); g.box('l_face', (0, .057, 1.45), (.38, .004, .9), 0)
    for i in range(14): [g.box('navy', (.15 - j * .05, .060, 1.83 - i * .058), (.028, .002, .018), 0) for j in range(3 + i * 7 % 5)]
    return g


@item
def subsign():
    """地下鉄出入口の柱看板"""
    g = G(); g.box('dark', (0, 0, 1.7), (.62, .20, 3.4), .02)
    for s in (1, -1):
        h = G(); h.box('l_blue', (0, .102, 2.98), (.56, .006, .56), 0); h.text('white', '地下鉄', (0, .108, 2.98), .17); h.box('l_face', (0, .102, 2.38), (.56, .006, .56), 0); h.text('navy', '渋谷駅', (0, .107, 2.46), .16); h.text('navy', 'Shibuya', (0, .107, 2.27), .10); h.box('l_yel', (0, .102, 1.93), (.56, .006, .26), 0); h.text('navy', '出入口', (0, .107, 1.93), .15); g.join(h, (0, 0, 0), 0 if s > 0 else math.pi)
    return g


def entrance(poly, no, H, toward):
    """地下出入口の上屋。敷地の外接長方形に合わせ、短い辺のうち toward に近い側を入口にする"""
    c, u, v, eu, ev = ck.obb(np.array(poly)); u = np.array(u); u = u if (np.array(toward) - c) @ u > 0 else -u; g = G(); L, W = eu, min(ev, 4.4); h = 2.75; x = W / 2 - .12                             # 形: +Y=入口、X=幅
    g.box('granite', (0, 0, .09), (W, L, .18), .015); g.box('granite', (0, L / 2 + .14, .045), (W, .32, .09), .01)
    for s in (-1, 1): g.box('granite', (s * x, -.1, .60), (.24, L - .5, .86), .02); g.box('galv', (s * x, -.1, 1.05), (.26, L - .5, .04), .01); g.box('glass', (s * x, -.1, 1.68), (.016, L - .7, 1.2), 0)
    g.box('granite', (0, -L / 2 + .14, 1.4), (W + .03, .24, 2.5), .02)
    for y in np.linspace(-L / 2 + .2, L / 2 - .35, max(3, round(L / 1.8))):
        for s in (-1, 1): g.box('pole', (s * x, y, h / 2 + .1), (.09, .09, h), .01)
        g.box('pole', (0, y, h + .02), (W, .09, .12), .01)
    ww, y0, y1 = W - .52, L / 2 - 1.0, -L / 2 + .3; n = int((y0 - y1) / .30)     # shortcut: 地面に穴を開けず、奥ほど暗い段の絵で下り階段に見せる。のぞき込む画を撮るなら地面側に穴が要る
    g.box('tact', (0, y0 + .32, .184), (ww, .3, .008), 0)
    for i in range(n): y = y0 - i * .30; k = i / n; m = ('conc', 'wallg', 'iron', 'dark', 'black')[min(4, int(k * 7))]; g.box(m, (0, y - .15, .183), (ww, .27, .006), 0); g.box('yellow' if k < .35 else 'black', (0, y - .02, .187), (ww, .035, .004), 0)
    for q in (-ww / 2 + .06, 0, ww / 2 - .06): g.tube('galv', [(q, y0 + .35, .18), (q, y0 + .35, 1.0), (q, y0 + .1, 1.02), (q, y1, .55)], .022, 7)
    g.box('white', (0, 0, h + .17), (W + .5, L + .5, .22), .05); g.box('galv', (0, 0, h + .30), (W + .2, L + .2, .05), .02)
    for y in np.arange(-L / 2 + .3, L / 2, .6): g.box('galv', (0, y, h + .34), (W + .1, .04, .05), 0)
    g.box('l_white', (0, 0, h + .045), (.16, L * .8, .03), 0); f = L / 2 + .255; g.box('l_blue', (0, f, h + .17), (W * .96, .012, .20), 0); g.text('white', '渋谷駅', (W * .12, f + .008, h + .17), .15); g.box('l_yel', (-W * .30, f + .008, h + .17), (.36, .006, .17), 0); g.text('navy', no, (-W * .30, f + .013, h + .17), .13); once(g, 'entrance', H, (c[0], c[1], .15), face(u))


@item
def dog():
    """待ち合わせの犬の像。台座込み約2.0m。粘土のように楕円体をつないで1つの面にし、なめらかにする(左耳は垂れる)"""
    g = G(); E = lambda c, r, k=8: g.ell('bronze', c, r, 16, 10)

    def limb(P, R):                                                            # 太さの変わる肢
        for (p, a), (q, b) in zip(zip(P, R), zip(P[1:], R[1:])):
            for t in np.linspace(0, 1, 5): c = np.array(p) * (1 - t) + np.array(q) * t; r = a * (1 - t) + b * t; E(c, (r, r, r))
    limb([(0, -.27, .20), (0, -.17, .36), (0, -.04, .52), (0, .05, .63)], [.185, .180, .165, .135]); E((0, .06, .50), (.135, .125, .175)); limb([(0, .03, .60), (0, .065, .70), (0, .085, .78)], [.138, .128, .120])      # 胴・胸・首
    E((0, .10, .845), (.128, .125, .108)); E((0, .05, .83), (.115, .10, .10)); limb([(0, .185, .822), (0, .25, .812), (0, .292, .810)], [.078, .060, .050]); E((0, .235, .775), (.046, .072, .026)); E((0, .335, .828), (.027, .018, .020))              # 頭・鼻先・あご
    for s in (-1, 1):
        E((s * .072, .145, .822), (.055, .055, .055)); limb([(s * .095, .06, .50), (s * .098, .075, .32), (s * .095, .085, .16), (s * .095, .09, .05)], [.078, .054, .045, .044]); E((s * .095, .125, .032), (.052, .082, .034))        # ほお・前足
        limb([(s * .145, -.22, .22), (s * .185, -.10, .20), (s * .185, -.02, .12)], [.130, .112, .070]); limb([(s * .185, -.06, .06), (s * .185, .06, .035)], [.05, .040]); E((s * .185, .10, .03), (.048, .07, .032))                                    # もも・後ろ足
    limb([(.03, -.42, .12), (.13, -.44, .10), (.23, -.36, .085), (.28, -.24, .075)], [.062, .066, .060, .035])                                                                                                                                                 # 巻いて寝かせた尾
    limb([(-.076, .075, .925), (-.088, .072, .98), (-.094, .070, 1.028)], [.046, .032, .011]); limb([(.078, .075, .925), (.112, .090, .955), (.138, .108, .925), (.146, .116, .885)], [.042, .034, .030, .014])                                       # 右耳は立ち、左耳は折れて垂れる
    me = g.mesh('clay', False); o = bpy.data.objects.new('pr_clay', me); q = o.modifiers.new('r', 'REMESH'); q.mode = 'VOXEL'; q.voxel_size = .0125; q.use_smooth_shade = True; q = o.modifiers.new('s', 'SMOOTH'); q.factor = .5; q.iterations = 7; b = evaluated(o); bpy.data.meshes.remove(me)
    g = G(); z = 1.10; g.add('bronze', [(v.co.x, v.co.y, v.co.z + z) for v in b.vertices], [tuple(p.vertices) for p in b.polygons], True); bpy.data.meshes.remove(b)
    for s in (-1, 1): g.ell('black', (s * .052, .203, z + .866), (.013, .009, .011), 8, 6); g.ell('black', (s * .012, .350, z + .828), (.005, .004, .005), 6, 4)
    g.tube('bronze', [(.136 * math.cos(i / 24 * TAU), .062 + .136 * math.sin(i / 24 * TAU), z + .685 + .03 * -math.sin(i / 24 * TAU)) for i in range(25)], .012, 6, False)                        # 首輪
    g.box('bronze', (0, -.12, z - .035), (.60, .82, .09), .03); g.box('granite', (0, -.1, .60), (.86, 1.06, .92), .02); g.box('granite', (0, -.1, .09), (1.12, 1.32, .18), .02); g.box('brown', (0, .436, .66), (.52, .02, .24), .006); g.text('cream', '忠犬ハチ公', (0, .449, .66), .085); return g


@item
def ringfence(r=2):
    """像を囲む低い半円の手すり"""
    g = G(); A = np.linspace(math.radians(200), math.radians(340), 15)
    for z in (.55, .28): g.tube('galv', [(r * math.cos(a), r * math.sin(a), z) for a in A], .024, 8)
    for a in A[::3]: g.tube('galv', [(r * math.cos(a), r * math.sin(a), 0), (r * math.cos(a), r * math.sin(a), .57)], .026, 8)
    return g


SIZE = {'vending': .5, 'bins': .55, 'nobori': .25, 'astand': .35, 'table': .62, 'planter': .5, 'stuff': .55, 'trafo': .65, 'board': 1., 'bench': 1., 'polecam': .2, 'hydrant': .2, 'sign': .2, 'guide': .25, 'bollard': .15, 'split': .5, 'lamp': .25, 'buspole': .3, 'subsign': .35}


def seg(p, a, b):
    p, a, b = (np.array(q, float) for q in (p, a, b)); t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); return float(np.hypot(*(p - a - (b - a) * t)))


def in_cross(p, c, r=0., e=0.):
    """横断歩道の四角(幅方向に r、前後に e 広げたもの)の中か"""
    a, b, w = np.array(c[0], float), np.array(c[1], float), c[2]; L = math.dist(a, b); d = (b - a) / L; q = np.array(p, float) - a; t = q @ d; return -e < t < L + e and abs(q[0] * d[1] - q[1] * d[0]) < w / 2 + r


def street(C, root, night, H):
    """交差点まわりの小物を並べる -> [(x, y, 半径)]"""
    R = random.Random(77); H.ROOT = root; H.NIGHT = night; out = list(SIGNAL); SW = {k: np.array(p, float) for k, p in H.SIDEWALK.items()}; FT = [(np.array(b['p'], float), b['id'], b['h']) for b in C['buildings'] if np.hypot(*np.mean(b['p'], 0)) < 260]; box_ = [(P.min(0), P.max(0)) for P, *_ in FT]
    trees = [t[:2] for t in getattr(H, 'TREES', C['trees']) if math.hypot(*t[:2]) < 200]; RD = [(np.array(r['p'], float), r['w'], r['c']) for r in C['roads'] if min(math.hypot(*p) for p in r['p']) < 260]; SA, SB = (np.array([q for S, w, c in RD for q in x(S)]) for x in (lambda S: S[:-1], lambda S: S[1:])); HW = np.array([((1.7 if w > 4 else 1.3) if c == 'pedestrian' else w / 2 + (.9 if w > 8 else .1)) for S, w, c in RD for _ in S[1:]]); LO, HI = np.array([b[0] for b in box_]), np.array([b[1] for b in box_])
    hit = lambda p, r=0.: [FT[j] for j in np.flatnonzero(((p > LO - r) & (p < HI + r)).all(1))]

    def lane(p):
        d = SB - SA; t = np.clip(((p - SA) * d).sum(1) / ((d * d).sum(1) + 1e-9), 0, 1)[:, None]; return np.hypot(*(p - SA - d * t).T)
    cams = [(np.array(p[:2]), np.array(t[:2]) - p[:2]) for p, t, _ in H.VIEWS.values() if p[2] < 15]; x0, x1, y0, y1 = H.ZONE

    def surface(p):                                                            # 立っている面の高さ
        if any(inside(P, p) for P in SW.values()): return .15
        return .125 if math.hypot(p[0] - H.J109[0], p[1] - H.J109[1]) < H.J109[2] + 4 else .06

    def road(p, r):
        """車道にかかるか"""
        if x0 < p[0] < x1 and y0 < p[1] < y1: return not any(inside(P, p) and edge_dist(P, np.array(p)) >= r - .02 for P in SW.values())
        return bool((lane(np.array(p)) < HW + r).any())

    def blocked(p, r, wall=False, high=False):
        p = np.array(p, float)
        if any(in_cross(p, c, r + .4, r + 2.) for c in H.CROSS): return 'cross'
        for P, i, h in hit(p, r):
            if (inside(P, p) or edge_dist(P, p) < (r if not wall else .1)): return 'building'
        for q, d in cams:
            e = p - q; L = math.hypot(*e)
            if L < 1.5 + r or L < 4 + r and e @ d > -.2 * L * np.hypot(*d): return 'camera'
        if road(p, r if not wall else .25): return 'road'
        if any(math.dist(p, t) < .55 + r for t in trees): return 'tree'
        if math.dist(p, (DOG[0], DOG[1] + 3.2)) < 2.4 + r and r < .8: return 'dog'                    # 像の正面はあける
        if any(math.dist(p, q[:2]) < r + q[2] + (.25 if not wall else .05) for q in out): return 'near'

    def place(key, p, f, r=None, wall=False, force=False, z=None):
        r = r or SIZE[key if isinstance(key, str) else key[0]]
        if not force and blocked(p, r, wall): return False
        put(key, H, p[0], p[1], surface(p) if z is None else z, face(f)); out.append((float(p[0]), float(p[1]), r)); return True

    # ---- 地下出入口・像・バスターミナル
    for b in C['buildings']:
        if b['id'] in ENTRANCES:
            m = np.mean(b['p'], 0); entrance(b['p'], ENTRANCES[b['id']], H, (0, 0)); c, u, v, eu, ev = ck.obb(np.array(b['p'])); u = u if -np.array(c) @ u > 0 else -u
            for s, e in ((1, .55), (-1, .55), (1, 1.6), (-1, 1.6)):
                if place('subsign', c + u * (eu / 2 - .2 - (e > 1) * 1.2) + v * s * (min(ev, 4.4) / 2 + e), u): break
    put('dog', H, *DOG, .15, 0); out.append((*DOG, .9)); put(('ringfence', 2), H, DOG[0], DOG[1] - .1, .15, 0); out += [(DOG[0] + 1.9 * math.cos(math.radians(a)), DOG[1] - .1 + 1.9 * math.sin(math.radians(a)), .3) for a in range(200, 341, 20)]
    for a in (35, 145, 215, 325): place(('planter', 0), (DOG[0] + 5.4 * math.cos(math.radians(a)), DOG[1] + 4.2 * math.sin(math.radians(a))), (math.cos(math.radians(a)), math.sin(math.radians(a))), 1.0)
    for x, y in LAMPS:                                                         # 街灯(位置は元の街と同じ)
        put(('lamp', 0), H, x, y, .1, 0); out.append((x, y, .25))
        if night: l = bpy.data.lights.new('pr_st', 'POINT'); l.energy = 620; l.color = (1., .80, .58); l.shadow_soft_size = .25; o = bpy.data.objects.new('pr_st', l); o.location = (x, y, 6.55); bpy.context.scene.collection.objects.link(o); o.parent = root
    M_ = ck_ccw(SW['mid']); e = sorted(((math.dist(a, b), i) for i, (a, b) in enumerate(zip(M_, np.roll(M_, -1, 0)))), reverse=True); used = 0
    for L, i in e[:4]:                                                         # 島の長い辺ごとに、乗り場を外へ向けて上屋を連ねる
        a, b = M_[i], M_[(i + 1) % len(M_)]; d = (b - a) / L; n = np.array([-d[1], d[0]]); m = int((L - 3.) / 4.02)
        for j in range(m):
            p = a + d * (L / 2 + (j - (m - 1) / 2) * 4.02) + n * 3.75; q = [p + d * s * 1.8 + n * t for s in (-1, 1) for t in (-1.2, 1.2)]
            if all(inside(M_, w) and edge_dist(M_, w) > .8 for w in q) and all(math.dist(p, o[:2]) > 1.5 + o[2] for o in out) and not any(seg(p + n * 0, *S) < 2.6 for S in DONE):
                put(('shelter', used % 3), H, *p, .15, face(-n)); used += 1; [out.append((*(p + d * s * 1.1), 1.15)) for s in (-1, 0, 1)]
                if j % 2 == 0: place(('buspole', ('51', '52', '53', '54')[used % 4]), p - n * 2.6 + d * 1.2, -n)
        DONE.append((a + n * 3.75 + d * 1.5, b + n * 3.75 - d * 1.5))
    DONE.clear(); assert used >= 4, used
    for t in np.linspace(.05, .95, 9): p = np.array((-12.6, -28.6)) * (1 - t) + np.array((-20.5, -58.5)) * t; place(('planter', 0) if int(t * 10) % 2 else ('board', 1), p, (-.9, .3), 1.)
    for p in ((-15.5, -29.2), (-9.6, -29.2), (-7.4, -32.8)): place(('planter', 0), p, (0, 1), 1.)

    # ---- 縁石ぞい: 柵・標識・箱・植栽・側溝・点字ブロック
    for k, Q in SW.items():
        Q = ck_ccw(Q)
        for a, b in zip(Q, np.roll(Q, -1, 0)):
            L = math.dist(a, b)
            if min(abs(a - b)) < .3 and L > 40: continue
            d = (b - a) / L; n = np.array([-d[1], d[0]])
            for s in np.arange(1.5, L - 1.4, 3.): p = a + d * s + n * 1.05; put('tactline', H, *p, .160, math.atan2(d[1], d[0]))
            for s in np.arange(4., L - 2, 11.): p = a + d * s - n * .18; not any(seg(p, *x[:2]) < x[2] / 2 + .6 for x in H.CROSS) and put('grate', H, *p, .014, math.atan2(d[1], d[0]))
            if k == 'mid': continue
            if k != 'se':
                for s in np.arange(0, L - 2, 2.):
                    m = a + d * (s + 1) + n * .4
                    if (x0 + 4 < m[0] < x1 - 4 and y0 + 4 < m[1] < y1 - 4) and not any(seg(m, *x[:2]) < x[2] / 2 + 3 for x in H.CROSS) and blocked(m, .15, True) not in ('camera', 'near'): put('guard', H, *m, .15, math.atan2(d[1], d[0])); out.append((*map(float, m), .15))
            else: [place(('bollard', 0), a + d * s + n * .45, n) for s in np.arange(1., L, 1.8)]
            for s in np.arange(2.5, L - 2, 5.5):
                p = a + d * (s + R.uniform(-.8, .8)); t = R.choice((-1, 1)); key = R.choices([('sign', q) for q in ('nopark', 'speed', 'cross', 'oneway')] + [('trafo', 0), ('trafo', 1), 'hydrant', ('planter', 0), 'polecam', ('guide', 0), ('guide', 1)], (3, 2, 2, 1, 3, 2, 2, 5, 2, 1, 1))[0]; nm = key if isinstance(key, str) else key[0]
                if nm == 'guide' and sum(q == 'g' for q in FLAG) >= 3: key, nm = ('planter', 0), 'planter'
                if place(key, p + n * (.75 if nm in ('sign', 'hydrant', 'polecam', 'guide') else 1.75), d if nm == 'guide' else d * t if nm in ('sign', 'hydrant') else n, .95 if nm == 'planter' else None) and nm == 'guide': FLAG.append('g')
    FLAG.clear()
    for a, b, w in H.CROSS:                                                    # 横断歩道の入口の点状ブロック
        a, b = np.array(a, float), np.array(b, float); d = (b - a) / math.dist(a, b)
        for p, q in ((a, -d), (b, d)):
            for s in np.arange(0, 6, .1):
                m = p + q * s
                if any(inside(P, m) and edge_dist(P, m) > .55 for P in SW.values()): put(('tactdot', int(w)), H, *m, .160, math.atan2(-d[0], d[1])); break
    for _ in range(46):                                                        # マンホール(車道)
        p = (R.uniform(-62, 44), R.uniform(-14, 13)); not any(seg(p, *x[:2]) < x[2] / 2 + .8 for x in H.CROSS) and not any(inside(P, p) or edge_dist(P, np.array(p)) < .8 for P in SW.values()) and put(('lid', 0), H, *p, .013, R.uniform(0, 6))
    for k in ('nw', 'ne', 'se', 'sw'):                                         # 広場のベンチ・掲示板、歩道の弱電の蓋
        P = SW[k]; lo, hi = P.min(0), P.max(0)
        for key, n in ((('lid', 1), 14), (('bench', 0), 4 if k == 'se' else 1), (('bench', 2), 4 if k == 'se' else 1), (('planter', 3), 2), (('board', 0), 2), (('board', 1), 2), (('planter', 1), 4)):
            for _ in range(n * 8):
                p = np.array((R.uniform(lo[0], hi[0]), R.uniform(lo[1], hi[1])))
                if not inside(P, p) or edge_dist(P, p) < 1.6 or math.hypot(*p) > 85: continue
                if key[0] == 'lid':
                    if blocked(p, .5) in (None, 'camera', 'near'): put(key, H, *p, .152, R.choice((0, 1.57))); n -= 1
                elif edge_dist(P, p) < (2.8 if key[0] == 'planter' and k != 'se' else 7) and place(key, p, (R.choice((-1, 1)), R.uniform(-.3, .3)), .5 if key[0] == 'planter' else None): n -= 1
                if n <= 0: break

    # ---- 建物の足元: 自販機・看板・のぼり・テント・室外機・箱・配線・カメラ
    cnt = {}; ov = 0
    for P, i, h in FT:
        if i in ENTRANCES or h < 6: continue
        P = ck_ccw(P)
        for a, b in zip(P, np.roll(P, -1, 0)):
            L = math.dist(a, b); m = (a + b) / 2
            if L < 2.5 or min(math.hypot(*a), math.hypot(*b), math.hypot(*m)) > 150: continue
            d = (b - a) / L; n = np.array([d[1], -d[0]]); s = R.uniform(.7, 1.6)
            free = lambda p, k=1.0: not any(inside(Q, p + n * k) for Q, *_ in hit(p + n * k))
            if not free(m, .8): continue
            big = i in (116806281, 136691386, 55896465, 136692137, 60739635, 55895868)
            while s < L - .7:
                p = a + d * s; r = R.random(); K = None
                if not free(p, 1.2): s += 2.; continue
                if r < (.08 if big else .14): K, o = ('vending', R.choice(('red', 'white', 'blue')), R.randrange(2)), .46
                elif r < .30: K, o = ('astand', R.randrange(4)), .75
                elif r < .40: K, o = ('nobori', *R.choice((('red', '営業中'), ('green', '新茶あり'), ('navy', '大売出し')))), .55
                elif r < .50: K, o = ('planter', R.choice((1, 2, 2))), .45
                elif r < .62 and not big: K, o = ('stuff', R.choice((0, 1, 2, 4, 4, 5, 3))), .45
                elif r < .70 and not big: K, o = ('split', 0), .32
                elif r < .76: K, o = ('table',), .45
                elif r < .80: K, o = ('planter', 3), .50
                if K:
                    q = p + n * o; w = SIZE[K[0]]
                    if place(K, q, n, w, True):
                        cnt[K[0]] = cnt.get(K[0], 0) + 1
                        if K[0] == 'vending' and R.random() < .75: q2 = q + d * 1.10; place(('vending', R.choice(('red', 'white', 'blue')), R.randrange(2)), q2, n, .5, True); place(('bins', 0), q + d * 2.16, n, .45, True); s += 2.2
                s += R.uniform(2.2, 5.)
            if L > 5 and not big and R.random() < .55:                          # 壁についている物(人の頭より上)
                w = R.choice((2, 3, 3)); p = a + d * R.uniform(w / 2 + .5, L - w / 2 - .5); free(p, 1.2) and put(('awning', w, R.choice(('red', 'green', 'navy'))), H, *(p + n * .02), 3.35 + surface(p + n * .6), face(n)); ov += 1
            if L > 4 and R.random() < .7: p = a + d * R.choice((.5, L - .5)); put(('cctv', R.randrange(2)), H, *(p + n * .02), 3.75, face(n)); ov += 1
            if L > 3 and not big and h > 11:
                p = a + d * R.choice((.35, L - .35)); put(('conduit', 5), H, *(p + n * .02), 4.6, face(n)); ov += 1
                for z in np.arange(5.2, min(h - 2, 22), 3.6): R.random() < .3 and free(p, 1.) and put('wallac', H, *(a + d * (.95 if (p - a) @ d < L / 2 else L - .95) + n * .02), z, face(n))
    print('SHIBUYA 小物', len(out), cnt, '壁つき', ov, flush=True)
    for x, y, r in out:                                                        # 自己検査: 横断歩道・建物・カメラ・車道(中心の四角の中)
        p = np.array((x, y)); assert not any(in_cross(p, c, r * .7, r * .7) for c in H.CROSS), ('横断歩道', p); assert not any(i not in ENTRANCES and inside(P, p) for P, i, _ in hit(p)), ('建物の中', p)
        for q, d in cams: e = p - q; L = math.hypot(*e); assert L > 4 or e @ d <= 0 or (x, y) in LAMPS, ('カメラの前', p, q)
        if x0 < x < x1 and y0 < y < y1: assert any(inside(P, p) for P in SW.values()) or (x, y) in LAMPS or any(math.dist(p, s[:2]) < .01 for s in SIGNAL), ('車道', p)
    assert sum(o.type == 'LIGHT' and o.name.startswith('pr_') for o in bpy.data.objects) <= 40; return out


DONE = []; FLAG = []


def ck_ccw(P):
    P = np.array(P, float); P = P[:-1] if np.allclose(P[0], P[-1]) else P; return P if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, np.roll(P, -1, 0))) > 0 else P[::-1]
