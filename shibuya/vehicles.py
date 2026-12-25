"""街に置く車両: 乗用車・タクシー・バン・トラック・バス・二輪・自転車・電車と、線路まわり(rails)。全部ここで形を計算して作る。
座標: 各メッシュは中心が原点、地面(電車はレールの上面)が z=0、前が +Y、単位 m。 d = 先頭からの距離(y = L/2 - d)。
寸法は各社の諸元表と Wikipedia の数値(TYPES・JR・GINZA の注記)。社名・ロゴ・実在の広告は入れていない。
load(night) と rails(C, root, night, helpers) を外から呼ぶ。"""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import building_kit as bk
import real as rl

NIGHT = False; MATS = {}
LIMIT = dict(car=20000, bus=40000, train=40000, bike=12000)


# ---------------------------------------------------------------- 材質
def M(name, col, rough=.5, metal=0., day=0., night=0., ecol=None, coat=0., inner=None, sample=False, dirt=0.):
    """day/night = 昼・夜の発光の強さ。inner = 裏(室内側)から見た色。 Normal を結んでおくと real.soften() の対象から外れる(角は形で丸めてある)"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('veh_' + name); nb = bk.NB(nt); e = night if NIGHT else day
    b = bk.principled(nt, **{'Base Color': (*col, 1), 'Roughness': rough, 'Metallic': metal, 'Coat Weight': coat, 'Coat Roughness': .04, 'Emission Color': (*(ecol or col), 1), 'Emission Strength': e})
    g = nb.node('ShaderNodeNewGeometry'); nt.links.new(g.outputs['Normal'], b.inputs['Normal'])
    if inner:
        nt.links.new(nb.vmix(nb.rgb(col), nb.rgb(inner), g.outputs['Backfacing']), b.inputs['Base Color'])
        nt.links.new(nb.m('MULTIPLY', metal, nb.m('SUBTRACT', 1., g.outputs['Backfacing'])), b.inputs['Metallic'])
        if NIGHT: b.inputs['Emission Color'].default_value = (*inner, 1); nt.links.new(nb.m('MULTIPLY', g.outputs['Backfacing'], .5 if sum(inner) > 1 else 0.), b.inputs['Emission Strength'])
    if dirt:                                                                    # 上面は水あかの筋、すそは泥はね(控えめ)
        A = nb.m; o = nb.node('ShaderNodeTexCoord').outputs['Object']; x, y, z = nb.sep(o); f = A('MULTIPLY', nb.sstep(nb.noise(nb.vec(A('MULTIPLY', x, 7.), A('MULTIPLY', y, .9), A('MULTIPLY', z, 2.)), 1., 5., .62), .42, .74), dirt)
        f = A('ADD', f, A('MULTIPLY', A('SUBTRACT', 1., nb.sstep(z, .15, .75)), min(.35, dirt * 2)), clamp=True); q = b.inputs['Base Color']; src = q.links[0].from_socket if q.links else nb.rgb(col); nt.links.new(nb.vmix(src, nb.vop('MULTIPLY', src, nb.rgb((.42, .38, .33))), f), q); nt.links.new(A('ADD', rough, A('MULTIPLY', f, .3)), b.inputs['Roughness'])
    nt.links.new(b.outputs[0], out.inputs[0])
    if e and not sample or inner: m.cycles.emission_sampling = 'NONE'
    if night: m['night_emission'] = night                                       # 夜の発光の強さ(昼の blend から夜にするとき用)
    MATS[name] = m; return m


def glass(name='glass', tint=(.74, .80, .79), refl=.0):
    """向こうが透ける窓。色つきの素通し+映り込み(屈折なし)"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('veh_' + name); nb = bk.NB(nt); t = nb.node('ShaderNodeBsdfTransparent'); t.inputs[0].default_value = (*tint, 1); s = nb.node('ShaderNodeBsdfAnisotropic'); s.inputs['Roughness'].default_value = .03
    f = nb.node('ShaderNodeFresnel'); f.inputs['IOR'].default_value = 1.5; x = nb.node('ShaderNodeMixShader')
    nt.links.new(nb.m('MULTIPLY_ADD', f.outputs[0], .45, refl, clamp=True), x.inputs[0])      # 映り込みは半分弱(中の人が見えるように)
    nt.links.new(t.outputs[0], x.inputs[1]); nt.links.new(s.outputs[0], x.inputs[2]); nt.links.new(x.outputs[0], out.inputs[0]); MATS[name] = m; return m


def paint(name, col, metal=.0): return M('paint_' + name, col, .32 if metal else .38, metal, coat=.9, inner=(.045, .045, .05), dirt=.10)
def black(): return M('trim', (.022, .022, .024), .45)
def rubber(): return M('tyre', (.022, .022, .022), .85)
def dark(): return M('under', (.018, .018, .02), .8)
def chrome(): return M('chrome', (.72, .73, .75), .12, 1.)
def alloy(): return M('alloy', (.55, .56, .58), .28, .9)
def plastic(): return M('plastic', (.09, .09, .095), .6)
def headl(): return M('headl', (.62, .64, .67), .08, .3, 0., 22., (1., .95, .86), sample=True)
def taill(): return M('taill', (.45, .012, .012), .18, 0., .12, 7., (1., .03, .02), coat=.8, sample=True)
def headl_off(): return M('headl_off', (.55, .57, .6), .12)
def taill_off(): return M('taill_off', (.45, .012, .012), .18, coat=.8)
def lens(): return M('lens', (.33, .34, .36), .08, .5, coat=1.)
def redlens(): return M('redlens', (.30, .008, .01), .15, 0., 0., .5, (1., .02, .015), coat=1.)
def amber(): return M('amber', (.80, .25, .02), .2, coat=.8)
def plate(): return M('plate', (.82, .82, .80), .45, 0., 0., .07)
def ink(): return M('plateink', (.02, .16, .07), .5)
def led(): return M('led', (1., .45, .06), .5, 0., 2.2, 6., (1., .42, .05))
def steelm(): return M('steelwork', (.15, .155, .16), .55, .4)
def cloth(n, col): return M('seat_' + n, col, .9, night=.0)
def lit(n, col, rough=.8, k=.45): return M('in_' + n, col, rough, 0., .10, k)        # 車内灯のついた客室: 自分で少し光らせて、ざらつきなく明るくする


# ---------------------------------------------------------------- 形をためる器
SGN = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


def _cbox():
    """角を落とした箱のつなぎ方(24点・26面)。1回だけ作る"""
    V = [(np.array(s, float), a) for s in SGN for a in range(3)]; idx = {(s, a): i * 3 + a for i, s in enumerate(SGN) for a in range(3)}; F = []
    co = lambda k: V[k][0] * np.where(np.arange(3) == V[k][1], 1., .8)
    def face(ids):
        c = np.mean([co(i) for i in ids], 0); a = max(range(3), key=lambda i: abs(c[i])); n = c / np.linalg.norm(c); u = np.cross(n, (0, 0, 1) if abs(n[2]) < .9 else (1, 0, 0)); v = np.cross(n, u)
        F.append(sorted(ids, key=lambda i: math.atan2((co(i) - c) @ v, (co(i) - c) @ u)))
    for a in range(3):
        for s in (-1, 1): face([idx[q, a] for q in SGN if q[a] == s])
        b, c = (a + 1) % 3, (a + 2) % 3
        for s in (-1, 1):
            for t in (-1, 1): face([idx[q, k] for q in SGN if q[b] == s and q[c] == t for k in (b, c)])
    for q in SGN: face([idx[q, a] for a in range(3)])
    return V, F


CB = _cbox()


class Geo:
    def __init__(s): s.V, s.F, s.I, s.ms, s.T = [], [], [], [], None

    def add(s, V, F, m):
        """m は材質1つか、面ごとの材質の列"""
        n = len(s.V); flip = False
        if s.T is not None: V = [s.T @ Vector(v) for v in V]; flip = s.T.determinant() < 0
        s.V += [tuple(v) for v in V]; s.F += [tuple(n + i for i in (f[::-1] if flip else f)) for f in F]
        for q in (m if isinstance(m, list) else [m] * len(F)):
            if q not in s.ms: s.ms.append(q)
            s.I.append(s.ms.index(q))

    def box(s, c, size, m, r=.012):
        h = np.array(size, float) / 2; c = np.array(c, float); r = min(r, .45 * h.min() * 2 * .5)
        if r < .0015: s.add([c + h * np.array(q) for q in SGN], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m)
        else: s.add([c + q * (h - np.where(np.arange(3) == a, 0, r)) for q, a in CB[0]], CB[1], m)

    def rbox(s, c, size, m, r=.012, rx=0., ry=0., rz=0.):
        """傾けた箱"""
        T = s.T; s.T = (T or Matrix()) @ Matrix.Translation(c) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(ry, 4, 'Y') @ Matrix.Rotation(rx, 4, 'X'); s.box((0, 0, 0), size, m, r); s.T = T

    def tube(s, P, r, m, n=6, cap=True):
        """折れ線に沿う丸棒。r は数か、点ごとの列"""
        P = [np.array(p, float) for p in P]; r = r if isinstance(r, (list, tuple)) else [r] * len(P); V = []; u = None
        for i, p in enumerate(P):
            t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]; t /= np.linalg.norm(t) + 1e-12
            u = np.cross(t, (0, 0, 1) if abs(t[2]) < .95 else (1, 0, 0)) if u is None else u - t * (u @ t); u /= np.linalg.norm(u) + 1e-12; w = np.cross(t, u)
            V += [p + r[i] * (u * math.cos(k / n * math.tau + math.pi / n) + w * math.sin(k / n * math.tau + math.pi / n)) for k in range(n)]
        F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(P) - 1) for k in range(n)]
        if cap: F += [tuple(range(n))[::-1], tuple((len(P) - 1) * n + k for k in range(n))]
        s.add(V, F, m)

    def lathe(s, prof, c, m, n=24, ax='x'):
        """回転体。prof = [(半径, 軸の位置)]。m は区間ごとの列でもよい"""
        k = len(prof); V = []
        for j in range(n):
            a = j / n * math.tau
            for r, x in prof:
                q = {'x': (x, r * math.cos(a), r * math.sin(a)), 'y': (r * math.sin(a), x, r * math.cos(a)), 'z': (r * math.cos(a), r * math.sin(a), x)}[ax]; V.append(tuple(np.add(c, q)))
        F = [(j * k + i, (j * k + i + 1), ((j + 1) % n) * k + i + 1, ((j + 1) % n) * k + i) for j in range(n) for i in range(k - 1)]
        s.add(V, F, [m[i] for j in range(n) for i in range(k - 1)] if isinstance(m, list) else m)

    def pod(s, S, m, n=12, ax='y'):
        """だ円の輪切りをつないだ丸い塊。S = [(中心, 半幅, 半高, 角ばり 2=だ円)]"""
        V = []
        for c, a, b, e in S:
            for k in range(n):
                t = k / n * math.tau; f = lambda v: math.copysign(abs(v) ** (2 / e), v); x, z = a * f(math.cos(t)), b * f(math.sin(t)); V.append((c[0] + x, c[1], c[2] + z) if ax == 'y' else (c[0] + x, c[1] + z, c[2]))
        F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(S) - 1) for k in range(n)] + [tuple(range(n))[::-1], tuple((len(S) - 1) * n + k for k in range(n))]
        d = (S[-1][0][1] - S[0][0][1]) if ax == 'y' else -(S[-1][0][2] - S[0][0][2])
        s.add(V, [f[::-1] for f in F] if d > 0 else F, m)

    def text(s, body, c, size, m, right=(1, 0, 0), up=(0, 0, 1)):
        """平らな文字"""
        cu = bpy.data.curves.new('t', 'FONT'); cu.body = body; cu.size = size; cu.align_x = cu.align_y = 'CENTER'; cu.resolution_u = 1; o = bpy.data.objects.new('t', cu); bpy.context.scene.collection.objects.link(o)
        dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh(); c, right, up = map(np.array, (c, right, up))
        s.add([c + right * v.co.x + up * v.co.y for v in me.vertices], [tuple(p.vertices) for p in me.polygons], m); e.to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.curves.remove(cu)

    def mesh(s, name, limit=None):
        me = bpy.data.meshes.new(name); me.from_pydata(s.V, [], s.F); [me.materials.append(m) for m in s.ms]
        me.polygons.foreach_set('material_index', s.I); me.polygons.foreach_set('use_smooth', [True] * len(s.F)); me.update(); me.set_sharp_from_angle(angle=math.radians(38))
        assert not limit or len(s.F) <= limit, (name, len(s.F), limit); return me


def bounds(me):
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); return co.min(0), co.max(0)


def recolor(me, name, swap):
    """材質だけ差し替えた写し"""
    v = me.copy(); v.name = name
    for i, m in enumerate(v.materials):
        if m in swap: v.materials[i] = swap[m]
    return v


def pch(P):
    """点を行き過ぎなく滑らかにつなぐ(単調3次)"""
    x, y = np.array(P, float).T; h = np.diff(x); s = np.diff(y) / h; t = np.zeros(len(x)); t[0], t[-1] = s[0], s[-1]; k = s[:-1] * s[1:] > 0; t[1:-1][k] = 2 * s[:-1][k] * s[1:][k] / (s[:-1] + s[1:])[k]
    def f(q):
        q = min(max(q, x[0]), x[-1]); i = min(int(np.searchsorted(x, q, 'right')) - 1, len(h) - 1); u = (q - x[i]) / h[i]
        return float(y[i] * (1 + 2 * u) * (1 - u) ** 2 + t[i] * h[i] * u * (1 - u) ** 2 + y[i + 1] * u * u * (3 - 2 * u) + t[i + 1] * h[i] * u * u * (u - 1))
    return f


# ---------------------------------------------------------------- 殻(輪切りをつないだ車体)と、その面への貼り込み
def shell(g, ys, secs, mf, front=None, rear=None, insets=()):
    """ys = 前から後ろへの y、secs[j] = 右半分の輪切り [(x,z)] (下から上へ。最後は x=0)。mf(j,i,side) = 材質。
    front/rear = (横の割合の列, mf(x,z), ふくらみ)。insets = [(材質の組, 縁の幅, 凹み, 縁の材質)]"""
    bm = bmesh.new(); nr = len(secs[0]); vs = [{}, {}]; ms = []
    def mi(m):
        if m not in ms: ms.append(m)
        return ms.index(m)
    for j, (y, S) in enumerate(zip(ys, secs)):
        for i, (x, z) in enumerate(S):
            a = vs[0][j, i] = bm.verts.new((x, y, z)); vs[1][j, i] = a if x < 1e-6 else bm.verts.new((-x, y, z))
    def face(v, m):
        v = [a for k, a in enumerate(v) if a not in v[:k]]
        if len(v) > 2:
            try: bm.faces.new(v).material_index = mi(m)
            except ValueError: pass
    for j in range(len(ys) - 1):
        for i in range(nr - 1):
            for q, side in ((0, 1), (1, -1)):
                w = vs[q]; f = [w[j, i], w[j, i + 1], w[j + 1, i + 1], w[j + 1, i]]; face(f if side > 0 else f[::-1], mf(j, i, side))
    for cap, j, sg in ((front, 0, 1), (rear, len(ys) - 1, -1)):
        if not cap: continue
        fx, cm, bu = cap; G = []
        for i, (x, z) in enumerate(secs[j]):
            G.append([vs[1][j, i]] + [bm.verts.new((x * f, ys[j] + sg * bu * (1 - f * f), z)) if x > 1e-6 else vs[0][j, i] for f in fx[1:-1]] + [vs[0][j, i]])
        for i in range(nr - 1):
            for k in range(len(fx) - 1):
                f = [G[i][k], G[i + 1][k], G[i + 1][k + 1], G[i][k + 1]]; xm = (fx[k] + fx[k + 1]) / 2 * secs[j][i][0]; zm = (secs[j][i][1] + secs[j][i + 1][1]) / 2; face(f if sg > 0 else f[::-1], cm(xm, zm))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0004); bv = BVHTree.FromBMesh(bm)
    for group, th, dp, rim in insets:
        ids = [ms.index(m) for m in group if m in ms]; fs = [f for f in bm.faces if f.material_index in ids]
        if fs:
            for f in bmesh.ops.inset_region(bm, faces=fs, use_boundary=True, use_even_offset=True, thickness=th, depth=dp)['faces']: f.material_index = mi(rim)
    bm.verts.index_update(); g.add([v.co for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces], [ms[f.material_index] for f in bm.faces]); bm.free(); return bv


RAY = {'f': (lambda a, b: (a, 30, b), (0, -1, 0)), 'r': (lambda a, b: (a, -30, b), (0, 1, 0)), 's': (lambda a, b: (30, a, b), (-1, 0, 0)), 'l': (lambda a, b: (-30, a, b), (1, 0, 0)), 't': (lambda a, b: (a, b, 30), (0, 0, -1))}


def cast(bv, way, a, b):
    o, d = RAY[way]; h = bv.ray_cast(Vector(o(a, b)), Vector(d)); return (h[0], h[1]) if h[0] is not None else (None, None)


def decal(g, bv, way, Q, m, off=.004, nu=6, nv=3, k=0., both=False):
    """4隅 Q(左下・右下・右上・左上)の板を、車体の面に沿わせて貼る。k = 角の丸み 0〜1。both = 左右対称にもう1枚"""
    for sx in ((1, -1) if both else (1,)):
        V, ok, F = [], [], []
        for j in range(nv + 1):
            for i in range(nu + 1):
                u, v = i / nu * 2 - 1, j / nv * 2 - 1; u, v = u * math.sqrt(1 - k * v * v / 2), v * math.sqrt(1 - k * u * u / 2); u, v = (u + 1) / 2, (v + 1) / 2
                a, b = (sum(w * q[c] for w, q in zip(((1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v), Q)) for c in (0, 1)); p, n = cast(bv, way, a * sx, b); ok.append(p is not None); V.append(tuple(p + n * off) if p is not None else (0, 0, 0))
        for j in range(nv):
            for i in range(nu):
                f = [j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i]
                if all(ok[q] for q in f):
                    n = np.cross(np.subtract(V[f[1]], V[f[0]]), np.subtract(V[f[3]], V[f[0]])); F.append(f if n @ np.array(RAY[way][1]) < 0 else f[::-1])
        if F: g.add(V, F, m)


def line(g, bv, way, P, w, m, off=.002, step=.07, both=False):
    """折れ線の帯(ドアの分割線・ゴム・ワイパー)を面に沿わせる"""
    for sx in ((1, -1) if both else (1,)):
        P2 = [np.array(P[0], float)]
        for a, b in zip(P, P[1:]):
            a, b = np.array(a, float), np.array(b, float); n = max(1, int(math.dist(a, b) / step)); P2 += [a + (b - a) * (i + 1) / n for i in range(n)]
        V = []; ok = []
        for i, p in enumerate(P2):
            t = P2[min(i + 1, len(P2) - 1)] - P2[max(i - 1, 0)]; t = t / (np.hypot(*t) + 1e-9); n2 = np.array([-t[1], t[0]]) * w / 2
            for q in (p + n2, p - n2): h, n = cast(bv, way, q[0] * sx, q[1]); ok.append(h is not None); V.append(tuple(h + n * off) if h is not None else (0, 0, 0))
        F = []
        for i in range(len(P2) - 1):
            f = [2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2]
            if all(ok[q] for q in f): n = np.cross(np.subtract(V[f[1]], V[f[0]]), np.subtract(V[f[3]], V[f[0]])); F.append(f if n @ np.array(RAY[way][1]) < 0 else f[::-1])
        if F: g.add(V, F, m)


# ---------------------------------------------------------------- 車輪・座席・ナンバー
def wheel(g, x, y, r, w, style='alloy', n=28):
    """車軸の向きは X。x の符号の側が外"""
    T = g.T; g.T = (T or Matrix()) @ Matrix.Translation((x, y, r)) @ Matrix.Diagonal((1 if x > 0 else -1, 1, 1, 1)); h = w / 2; big = style == 'bus'; R = r * (.60 if big else .69); ru, al = rubber(), M('wheelsteel', (.42, .43, .44), .45, .6) if big else alloy()
    g.lathe([(R, -h * .9), (r * .93, -h), (r * .985, -h * .82), (r, -h * .55), (r, h * .55), (r * .985, h * .82), (r * .93, h), (R + .012, h * .92), (R, h * .84)], (0, 0, 0), ru, n)
    g.lathe([(R + .004, h * .90), (R - .012, h * .88), (R - .02, h * .2), (R - .02, -h * .9)], (0, 0, 0), al, n)
    if big:                                                                    # 大型車の鉄ホイール: 皿+穴+ハブ
        g.lathe([(R - .015, h * .55), (R * .80, h * .35), (R * .55, h * .62), (R * .36, h * .62), (R * .34, h * .95), (.001, h * .98)], (0, 0, 0), al, n)
        for k in range(8): a = k / 8 * math.tau; g.lathe([(.034, 0), (.001, .002)], (h * .50, R * .70 * math.cos(a), R * .70 * math.sin(a)), dark(), 8)
        for k in range(8): a = (k + .5) / 8 * math.tau; g.lathe([(.016, 0), (.016, .02), (.001, .024)], (h * .62, R * .46 * math.cos(a), R * .46 * math.sin(a)), chrome(), 6)
    else:
        g.lathe([(R - .02, -h * .1), (.001, -h * .1)], (0, 0, 0), dark(), 16); g.lathe([(R * .72, h * .28), (R * .3, h * .30)], (0, 0, 0), M('disc', (.3, .3, .31), .35, .9), 20)
        k, sp, tw = {'alloy': (5, .5, 1), 'multi': (10, .30, 0), 'cap': (14, .30, 0)}[style]
        for i in range(k):
            for e in ((-.17, .17) if tw else (0,)):
                a = i / k * math.tau; hw = R * (.085 if tw else .075 if k == 10 else .055); V = []
                for rr, aa, xx, ww in ((R * .16, a + e * .6, h * .80, hw * 1.25), (R * .6, a + e, h * .86, hw), (R - .008, a + e * 1.15, h * .80, hw * 1.2)):
                    c, s_ = math.cos(aa), math.sin(aa)
                    for q, dx in ((-1.25, -.022), (-.7, 0), (.7, 0), (1.25, -.022)): V.append((xx + dx, rr * c - q * ww * s_, rr * s_ + q * ww * c))
                g.add(V, [(4 * a_ + b, 4 * a_ + b + 1, 4 * a_ + b + 5, 4 * a_ + b + 4) for a_ in range(2) for b in range(3)], al)
        g.lathe([(R * .24, h * .70), (R * .22, h * .86), (R * .10, h * .92), (.001, h * .92)], (0, 0, 0), al, 14)
    g.T = T


def seat(g, x, y, z, w=.50, m=None, tall=.62, d=.48, rake=.18, head=True, r=.045):
    """座面・背もたれ・枕。(x,y)=座面の中心、前が +Y"""
    m = m or cloth('dark', (.12, .12, .125)); g.box((x, y, z), (w, d, .13), m, r); g.rbox((x, y - d / 2 - .02 - tall * rake / 2, z + tall / 2), (w * .96, .11, tall), m, r, rx=rake)
    if head: g.rbox((x, y - d / 2 - .04 - tall * rake, z + tall + .10), (w * .52, .09, .17), m, .035, rx=rake)


def number(g, c, face, big=False, col=None, no='12-34', txt=None):
    """ナンバープレート(架空の番号)。face=1 前、-1 後ろ"""
    w, h = (.44, .22) if big else (.33, .165); g.box(c, (w, .012, h), col or plate(), .004); r = (-face, 0, 0); y = c[1] + face * .0075
    g.text(no, (c[0] - r[0] * w * .06 + r[0] * .0, y, c[2] - h * .13), h * .62, txt or ink(), r); g.text('渋谷 500', (c[0], y, c[2] + h * .32), h * .22, txt or ink(), r)


BUS_SEATS = [(3.35, (-.98, .98), .78), (4.05, (.98,), .72), (4.8, (.98,), .72), (5.55, (.98,), .72), (6.3, (-.98, .98), .72), (7.3, (-.80, .80), 1.02), (8.05, (-.80, .80), 1.02), (8.85, (-.80, .80), 1.06), (9.75, (-.80, 0, .80), 1.10)]      # (前からの距離, 左右, 高さ)


def torus(g, c, R, r, m, tilt=0., n=18):
    g.tube([(c[0] + R * math.cos(a), c[1] - R * math.sin(a) * math.sin(tilt), c[2] + R * math.sin(a) * math.cos(tilt)) for a in np.linspace(0, math.tau, n + 1)], r, m, 5, False)


# ---------------------------------------------------------------- 乗用車(型の数値表から)
# top=中心線の高さ、belt=窓下の高さ、cowl/head=フロントガラスの下端/上端、rr/back=リアガラスの上端/下端、gs/ge=横窓の始まり/終わり、pil=柱(k 黒/b 車体色)
TYPES = {
    'sedan': dict(L=4.495, W=1.745, H=1.435, r=.316, ax=(.93, 3.57), gc=.17, lean=.30, cowl=1.05, head=1.90, rr=3.02, back=3.78, gs=1.42, ge=3.55, pil=[(2.22, 2.33, 'k'), (3.10, 3.17, 'k')], doors=(1.30, 2.27, 3.13), wheel='alloy',
                  top=[(0, .63), (.05, .715), (.13, .765), (.35, .83), (.7, .895), (1.05, .945), (1.90, 1.385), (2.40, 1.435), (3.02, 1.395), (3.78, 1.075), (4.15, 1.055), (4.36, 1.03), (4.45, .93), (4.495, .80)],
                  belt=[(0, .56), (.05, .65), (.13, .70), (.35, .765), (.7, .83), (1.05, .875), (2.2, .905), (3.3, .945), (3.9, .985), (4.30, .965), (4.45, .87), (4.495, .74)],
                  hl=[(.44, .62), (.80, .66), (.835, .765), (.42, .69)], gr=[(-.40, .60), (.40, .60), (.43, .69), (-.43, .69)], lo=[(-.62, .25), (.62, .25), (.56, .47), (-.56, .47)], tl=[(.40, .80), (.80, .80), (.82, .94), (.42, .92)], seats=(1.95, 2.85), sz=.52),
    'liftback': dict(L=4.600, W=1.780, H=1.430, r=.33, ax=(.93, 3.68), gc=.16, lean=.33, cowl=.93, head=1.86, rr=2.95, back=4.22, gs=1.30, ge=3.55, pil=[(2.28, 2.38, 'k'), (3.12, 3.18, 'k')], doors=(1.27, 2.33, 3.15), wheel='multi',
                  top=[(0, .60), (.05, .69), (.13, .745), (.35, .82), (.65, .90), (.93, .965), (1.86, 1.385), (2.35, 1.43), (2.95, 1.395), (4.22, 1.085), (4.42, 1.05), (4.55, .94), (4.60, .82)],
                  belt=[(0, .53), (.05, .63), (.13, .68), (.35, .75), (.65, .815), (.93, .855), (2.2, .895), (3.3, .945), (4.0, .985), (4.42, .97), (4.55, .87), (4.60, .76)],
                  hl=[(.40, .60), (.80, .69), (.83, .755), (.40, .655)], gr=[(-.36, .565), (.36, .565), (.38, .60), (-.38, .60)], lo=[(-.66, .22), (.66, .22), (.52, .46), (-.52, .46)], tl=[(.10, .885), (.82, .85), (.84, .955), (.10, .93)], seats=(1.95, 2.88), sz=.50),
    'hatch': dict(L=3.940, W=1.695, H=1.500, r=.30, ax=(.80, 3.35), gc=.16, lean=.27, cowl=.88, head=1.62, rr=3.35, back=3.80, gs=1.18, ge=3.22, pil=[(2.05, 2.15, 'k'), (2.82, 2.88, 'k')], doors=(1.12, 2.10, 2.86), wheel='alloy',
                  top=[(0, .66), (.05, .76), (.13, .82), (.35, .90), (.65, .975), (.88, 1.02), (1.62, 1.44), (2.1, 1.50), (2.8, 1.485), (3.35, 1.43), (3.80, 1.03), (3.88, .97), (3.94, .84)],
                  belt=[(0, .58), (.05, .69), (.13, .75), (.35, .825), (.65, .88), (.88, .915), (2.0, .945), (3.0, 1.0), (3.6, 1.02), (3.80, .975), (3.88, .90), (3.94, .78)],
                  hl=[(.46, .64), (.77, .72), (.80, .86), (.50, .74)], gr=[(-.38, .62), (.38, .62), (.40, .69), (-.40, .69)], lo=[(-.62, .24), (.62, .24), (.50, .50), (-.50, .50)], tl=[(.56, .82), (.79, .82), (.80, .985), (.58, .96)], seats=(1.70, 2.55), sz=.54),
    'suv': dict(L=4.740, W=1.855, H=1.660, r=.362, ax=(.95, 3.64), gc=.21, lean=.27, cowl=1.12, head=1.92, rr=3.62, back=4.40, gs=1.48, ge=3.85, pil=[(2.36, 2.47, 'k'), (3.22, 3.29, 'k')], doors=(1.42, 2.42, 3.26), wheel='alloy', clad=True, rails=True,
                  top=[(0, .72), (.05, .87), (.13, .945), (.35, 1.015), (.75, 1.075), (1.12, 1.11), (1.92, 1.59), (2.45, 1.66), (3.1, 1.645), (3.62, 1.585), (4.40, 1.16), (4.60, 1.10), (4.70, .99), (4.74, .87)],
                  belt=[(0, .64), (.05, .79), (.13, .87), (.35, .945), (.75, .995), (1.12, 1.03), (2.2, 1.055), (3.3, 1.09), (4.1, 1.13), (4.45, 1.08), (4.62, 1.0), (4.70, .91), (4.74, .80)],
                  hl=[(.48, .76), (.86, .82), (.89, .90), (.46, .85)], gr=[(-.44, .60), (.44, .60), (.45, .82), (-.45, .82)], lo=[(-.60, .30), (.60, .30), (.56, .48), (-.56, .48)], tl=[(.30, .955), (.86, .93), (.88, 1.04), (.30, 1.0)], seats=(2.02, 2.95), sz=.66),
    'minivan': dict(L=4.695, W=1.730, H=1.895, r=.317, ax=(.90, 3.75), gc=.16, lean=.13, cowl=.80, head=1.62, rr=4.38, back=4.62, gs=1.05, ge=4.36, pil=[(1.38, 1.43, 'k'), (2.18, 2.29, 'k'), (3.30, 3.40, 'k')], doors=(1.18, 2.23, 3.34), wheel='multi',
                  top=[(0, .72), (.05, .89), (.13, .965), (.35, 1.035), (.60, 1.09), (.80, 1.13), (1.62, 1.79), (2.2, 1.88), (3.0, 1.895), (4.0, 1.875), (4.38, 1.80), (4.62, 1.06), (4.66, .98), (4.695, .84)],
                  belt=[(0, .64), (.05, .81), (.13, .89), (.35, .955), (.60, .99), (.80, 1.01), (2.0, 1.01), (3.3, 1.03), (4.3, 1.05), (4.62, 1.0), (4.66, .92), (4.695, .78)],
                  hl=[(.46, .80), (.79, .80), (.82, .92), (.46, .90)], gr=[(-.44, .48), (.44, .48), (.44, .90), (-.44, .90)], lo=[(-.62, .23), (.62, .23), (.58, .42), (-.58, .42)], tl=[(.66, .95), (.80, .95), (.79, 1.42), (.69, 1.42)], tldrop=True, seats=(1.70, 2.65, 3.60), sz=.68),
    'kei': dict(L=3.395, W=1.475, H=1.790, r=.28, ax=(.50, 3.02), gc=.15, lean=.10, cowl=.60, head=1.18, rr=3.18, back=3.33, gs=.82, ge=3.12, pil=[(1.02, 1.07, 'k'), (1.78, 1.88, 'k'), (2.62, 2.68, 'k')], doors=(.86, 1.83, 2.65), wheel='multi',
                  top=[(0, .72), (.04, .88), (.10, .955), (.25, 1.02), (.42, 1.065), (.60, 1.10), (1.18, 1.69), (1.6, 1.77), (2.2, 1.79), (2.9, 1.775), (3.18, 1.72), (3.33, 1.06), (3.36, .98), (3.395, .84)],
                  belt=[(0, .64), (.04, .80), (.10, .88), (.25, .94), (.42, .97), (.60, .985), (1.6, .99), (2.6, 1.0), (3.15, 1.01), (3.33, .97), (3.36, .90), (3.395, .77)],
                  hl=[(.42, .74), (.66, .74), (.69, .89), (.42, .89)], gr=[(-.36, .74), (.36, .74), (.36, .83), (-.36, .83)], lo=[(-.50, .24), (.50, .24), (.46, .46), (-.46, .46)], tl=[(.55, .80), (.68, .80), (.675, 1.12), (.575, 1.12)], tldrop=True, seats=(1.42, 2.40), sz=.62, kei=True),
    'taxi': dict(L=4.400, W=1.695, H=1.750, r=.31, ax=(.82, 3.57), gc=.16, lean=.17, cowl=.98, head=1.62, rr=3.95, back=4.28, gs=1.24, ge=3.98, pil=[(2.08, 2.18, 'k'), (3.18, 3.25, 'k')], doors=(1.18, 2.13, 3.22), wheel='cap', lamp=True,
                  top=[(0, .72), (.05, .86), (.13, .925), (.35, .99), (.70, 1.045), (.98, 1.085), (1.62, 1.665), (2.1, 1.735), (2.8, 1.75), (3.5, 1.725), (3.95, 1.64), (4.28, 1.07), (4.35, .97), (4.40, .84)],
                  belt=[(0, .64), (.05, .78), (.13, .85), (.35, .91), (.70, .955), (.98, .975), (2.0, .985), (3.2, 1.0), (3.9, 1.02), (4.28, .985), (4.35, .90), (4.40, .77)],
                  hl=[(.44, .70), (.77, .72), (.80, .84), (.46, .84)], gr=[(-.40, .52), (.40, .52), (.43, .82), (-.43, .82)], lo=[(-.60, .24), (.60, .24), (.56, .42), (-.56, .42)], tl=[(.62, .86), (.79, .86), (.79, 1.03), (.64, 1.03)], seats=(1.78, 3.05), sz=.64),
    'van': dict(L=4.695, W=1.695, H=1.980, r=.33, ax=(.94, 3.51), gc=.18, lean=.11, cowl=.38, head=1.05, rr=4.46, back=4.62, gs=.62, ge=4.40, pil=[(.86, .91, 'k'), (1.62, 1.76, 'b'), (1.76, 4.40, 'b')], doors=(.78, 1.69, 2.95), wheel='cap',
                  top=[(0, .72), (.04, .90), (.10, 1.0), (.20, 1.08), (.30, 1.13), (.38, 1.165), (1.05, 1.875), (1.6, 1.955), (2.6, 1.98), (4.0, 1.97), (4.46, 1.90), (4.62, 1.10), (4.66, .98), (4.695, .80)],
                  belt=[(0, .64), (.04, .82), (.10, .92), (.20, .985), (.30, 1.01), (.38, 1.02), (1.6, 1.03), (3.0, 1.04), (4.4, 1.05), (4.62, 1.02), (4.66, .90), (4.695, .74)],
                  hl=[(.52, .70), (.77, .72), (.78, .92), (.52, .88)], gr=[(-.46, .74), (.46, .74), (.46, .86), (-.46, .86)], lo=[(-.50, .30), (.50, .30), (.50, .46), (-.50, .46)], tl=[(.70, .74), (.80, .74), (.79, 1.14), (.71, 1.14)], tldrop=True, seats=(1.42,), sz=.88, cargo=True),
}
PLAN = dict(f=[(0, .70), (.04, .79), (.09, .855), (.18, .915), (.35, .965), (.65, .99), (1.0, 1.)], r=[(0, .80), (.04, .88), (.09, .925), (.18, .96), (.35, .985), (.6, 1.)])
PROF = pch([(-.4, .90), (0, .93), (.07, .962), (.28, .985), (.52, 1.), (.70, .996), (.79, .982), (.95, .965), (1., .948)])
QS = (0, .035, .13, .27, .42, .56, .68, .76, .84, .93, 1.)


def body(g, p, pm, cap_r=True):
    """車体の殻。返り値 = (貼り込み用の面, 位置の関数)"""
    L, hw, r = p['L'], p['W'] / 2, p['r']; e0 = .03; ra = r + .042; k = black(); cowl, head, rr, back = p['cowl'], p['head'], p['rr'], p['back']
    ins = lambda P, segs: sorted(P + [q for a, b in segs for A, B in [(dict(P)[a], dict(P)[b])] for q in ((a + (b - a) * .10, A + (B - A) * .10), (a + (b - a) * .55, A + (B - A) * (.55 + .04)), (a + (b - a) * .9, A + (B - A) * .915))])
    T = pch(ins(p['top'], [(cowl, head)] + ([(rr, back)] if back < L else []))); B = pch(p['belt']); gc = p['gc']
    Bo = pch([(0, gc + .13), (.08, gc + .05), (.22, gc), (L - .30, gc + .02), (L - .10, gc + .09), (L, gc + .16)] if cap_r else [(0, gc + .13), (.08, gc + .05), (.22, gc), (L, gc)])
    pf = p.get('plan') or PLAN['f']; F, Rr = pch(pf), pch(PLAN['r']) if cap_r else (lambda d: 1.); W = lambda d: hw * F(d) * Rr(L - d)
    keys = [e0, L - e0, cowl, head, rr, back, p['gs'], p['ge']] + [q for x in p['pil'] for q in x[:2]]; arch = [dw + s * q for dw in p['ax'] for s in (-1, 1) for q in (ra, ra + .003)]
    soft = [dw + ra * math.cos(a) for dw in p['ax'] for a in np.linspace(0, math.pi, 13)[1:-1]] + [q for q in (.045, .07, .10, .15, .22, .32)] + ([L - q for q in (.045, .07, .10, .15, .22, .32)] if cap_r else [])
    D = sorted(set(round(q, 4) for q in keys + arch if e0 <= q <= L - e0))
    for q in soft + list(np.arange(.4, L - .35, .11)):
        if all(abs(q - x) > .018 for x in D): D.append(q)
    D = sorted(D)
    def sec(d):
        zb, zt, z0 = B(d), max(T(d), B(d) + .025), Bo(d); zl = z0; near = 9.
        for dw in p['ax']:
            if abs(d - dw) < ra + .001: zl = max(zl, r + math.sqrt(max(0, ra * ra - (d - dw) ** 2)))
        zl = min(zl, zb - .05); h = W(d); S = []
        for q in QS:
            z = zl + (zb - zl) * q; fl = max(math.exp(-((math.hypot(d - dw, z - r) - ra) / .05) ** 2) for dw in p['ax']); S.append((h * PROF((z - z0) / (zb - z0)) + .012 * fl * (z > r * .6), z))
        xb = h * PROF(1.); c = zt - zb; xr = xb - .02 - p['lean'] * c - min(.05, .2 * c); up = lambda s, x: (x, zb + .010 + (c - .010) * s)
        S += [up(.05, xb - .014), up(.44, xb - .014 + (xr - xb) * .44 + .012 * min(1, c * 2)), up(.83, xr + (xb - xr) * .14), up(.915, xr - .012), up(.962, xr - .05), up(.982, xr - .11)]
        S += [up(.982 + .018 * (1 - f * f), (xr - .11) * f) for f in (.75, .5, .25, 0)]; return S
    n0 = len(QS) - 1; gl, gp = glass(), glass('glass_dark', (.14, .15, .16)); pvt = p['pil'][0][1] if len(p['pil']) < 3 else p['pil'][1][1]
    pvt = p['doors'][1]
    def mf(j, i, side):
        d = (D[j] + D[j + 1]) / 2
        if n0 < i <= n0 + 2 and p['gs'] < d < p['ge']:
            for a, b, c in p['pil']:
                if a < d < b: return k if c == 'k' else pm
            return gl if d < pvt else gp
        if i == n0 and p['gs'] - .2 < d < p['ge']: return k                      # 窓下のゴム
        if p.get('tldrop') and i in (n0 + 1, n0 + 2, n0 + 3) and d > rr + .05: return (taill() if i == n0 + 2 and (d * 100 % 9) < 6 else redlens()) if d < L - e0 - .03 else pm
        if i > n0 + 5: return gl if cowl < d < head else gp if rr < d < back else pm
        if p.get('clad') and (i < 2 or i < 4 and min(abs(d - dw) for dw in p['ax']) < ra + .05): return plastic()
        return k if i == 0 else pm
    fx = [-1, -.75, -.5, -.25, 0, .25, .5, .75, 1]; cm = lambda x, z: pm
    bv = shell(g, [L / 2 - d for d in D], [sec(d) for d in D], mf, (fx, cm, e0), (fx, cm, e0 if cap_r else 0.), [((gl, gp), .016, -.006, k)])
    for dw in p['ax']:                                                          # 車輪の入る穴の内張り
        A = [(dw + ra * math.cos(a), r + ra * math.sin(a)) for a in np.linspace(-.35, math.pi + .35, 15)]
        for s in (-1, 1):
            V = [q for d, z in A for q in ((s * (W(d) - .035), L / 2 - d, z), (s * (hw - .30), L / 2 - d, z))]; g.add(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2)[::s] for i in range(len(A) - 1)], dark())
            g.add([(s * (hw - .30), L / 2 - d, z) for d, z in A], [tuple(range(len(A)))[::-s]], dark())
    return bv, W, T, B


def hit_box(g, bv, way, a, b, size, m, out=0., r=.01):
    p, n = cast(bv, way, a, b)
    if p is not None: q = p + n * out; g.box(tuple(q), size, m, r)


def interior(g, p, W, T, B):
    L = p['L']; Y = lambda d: L / 2 - d; w = p['W']; fl = p['gc'] + .13; cowl = p['cowl']; dk = M('cabin', (.10, .10, .105), .8); end = p.get('floor', L - .25)
    g.box((0, Y((cowl + end) / 2 - .05), fl), (w - .20, end - cowl + .1, .06), dk, 0); zc = B(cowl) - .03
    g.box((0, Y(cowl + .28), zc - .06), (w - .24, .46, .24), M('dash', (.035, .035, .04), .7), .06); g.box((.0, Y(cowl + .50), zc - .02), (.24, .05, .15), M('navi', (.02, .03, .04), .1, 0., .0, .8, (.15, .3, .5)), .012)
    x = w * .215; y0 = p['seats'][0]; torus(g, (x, Y(y0 - .52), p['sz'] + .38), .185, .014, black(), .45); g.tube([(x, Y(y0 - .52), p['sz'] + .38), (x, Y(cowl + .4), zc - .12)], .03, black(), 6)
    for i, d in enumerate(p['seats']):
        if i == 0: [seat(g, s * x, Y(d), p['sz'] - .08, .49 if w > 1.6 else .46) for s in (-1, 1)]
        else: [seat(g, s * w * .21, Y(d), p['sz'] - .06, w * .40, r=.05) for s in (-1, 1)]
    g.box((0, Y(y0 - .05), p['sz'] - .08), (.18, .8, .16), dk, .03)
    d = p['head'] - .10; g.box((0, Y(d - .06), T(d) - .13), (.24, .03, .07), black(), .015)
    if p.get('cargo'): g.box((0, Y(2.0), 1.1), (w - .24, .04, 1.1), dk, 0); [g.box((sx * .35, Y(2.6 + i * .6), .62), (.55, .5, .45), M('carton', (.45, .32, .19), .8), .01) for sx in (-1, 1) for i in range(3)]


def car(name, pm, lamp=None):
    p = TYPES[name]; g = Geo(); L, W0, H, r = p['L'], p['W'], p['H'], p['r']; hw = W0 / 2; Y = lambda d: L / 2 - d; bv, W, T, B = body(g, p, pm); k, dk, seam = black(), dark(), M('seam', (.006, .006, .007), .9)
    interior(g, p, W, T, B); g.box((0, 0, p['gc'] + .10), (W0 - .62, L - .24, .16), dk, .02)
    g.box((0, Y((p['ax'][0] + p['ax'][1]) / 2), p['gc'] + .05), (W0 - .2, p['ax'][1] - p['ax'][0] - 2 * r - .14, .07), dk, .02)
    for d in p['ax']: [wheel(g, s * (hw - .115 - .012), Y(d), r, .205 if hw > .8 else .165, p['wheel']) for s in (-1, 1)]
    # 前の顔
    ln, hd = lens(), headl(); decal(g, bv, 'f', p['hl'], M('lampbase', (.06, .062, .066), .1, coat=1.), .004, 9, 4, .25, True); q = np.array(p['hl'], float); mid = lambda u, v: tuple((q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[3] * (1 - u) + q[2] * u) * v)
    for u in (.32, .62):
        c = np.array(mid(u, .5)); h = (mid(u, 1.)[1] - mid(u, 0.)[1]) * .34; decal(g, bv, 'f', [(c[0] - h * 1.15, c[1] - h), (c[0] + h * 1.15, c[1] - h), (c[0] + h * 1.15, c[1] + h), (c[0] - h * 1.15, c[1] + h)], hd, .009, 4, 4, .95, True)
    line(g, bv, 'f', [mid(u, .08) for u in np.linspace(.04, .96, 8)], .016, M('drl', (.8, .82, .85), .2, 0., .15, 6., (1., 1., 1.)), .008, .06, True); decal(g, bv, 'f', [mid(.80, .25), mid(.95, .3), mid(.95, .85), mid(.80, .85)], amber(), .008, 3, 2, .3, True)
    for Q, bars, br in ((p['gr'], 3, chrome() if name in ('minivan', 'taxi', 'sedan') else plastic()), (p['lo'], 2, plastic())):
        decal(g, bv, 'f', Q, seam, .003, 14, 4, .10); a, b, c, d = np.array(Q, float); h = c[1] - b[1]; nb_ = max(1, int(h / .055))
        for i in range(nb_): v = (i + .5) / nb_; line(g, bv, 'f', [a + (d - a) * v + (.03, 0), b + (c - b) * v - (.03, 0)], .014, br, .009)
    decal(g, bv, 'f', [(hw * .72, .30), (hw * .86, .32), (hw * .86, .42), (hw * .72, .42)], k, .004, 4, 3, .3, True); decal(g, bv, 'f', [(hw * .75, .335), (hw * .82, .335), (hw * .82, .395), (hw * .75, .395)], ln, .008, 3, 3, .9, True)
    P, _ = cast(bv, 'f', 0, .44 if name != 'minivan' else .36); green = M('plate_green', (.02, .22, .10), .45, 0., 0., .05); pcol = green if lamp or p.get('cargo') else M('plate_y', (.80, .62, .05), .45, 0., 0., .06) if p.get('kei') else None; pt = plate() if pcol is green else black() if p.get('kei') else None; number(g, (0, P.y + .016, P.z), 1, col=pcol, txt=pt)
    # 後ろ
    q = np.array(p['tl'], float); tall = p.get('tldrop')
    if not tall: decal(g, bv, 'r', p['tl'], redlens(), .004, 6, 6, .2, True); decal(g, bv, 'r', [mid(.12, .45), mid(.9, .45), mid(.9, .85), mid(.12, .85)], taill(), .008, 5, 3, .2, True); decal(g, bv, 'r', [mid(.12, .12), mid(.55, .12), mid(.55, .32), mid(.12, .32)], ln, .008, 3, 2, .2, True)
    zb = B(L - .1); P, _ = cast(bv, 'r', 0, .74 if p['back'] < L - .25 or tall else .70)
    decal(g, bv, 'r', [(-.24, P.z - .11), (.24, P.z - .11), (.24, P.z + .11), (-.24, P.z + .11)], k, .003, 6, 3, .1); number(g, (0, P.y - .014, P.z), -1, col=pcol, txt=pt); line(g, bv, 'r', [(-.36, P.z + .135), (.36, P.z + .135)], .03, chrome(), .008)
    decal(g, bv, 'r', [(-hw * .72, .24), (hw * .72, .24), (hw * .68, .40), (-hw * .68, .40)], plastic(), .004, 12, 3, .1); decal(g, bv, 'r', [(hw * .74, .45), (hw * .88, .45), (hw * .88, .485), (hw * .74, .485)], redlens(), .006, 3, 1, 0, True); line(g, bv, 'r', [(-hw * .92, .565), (hw * .92, .565)], .008, seam)
    d = p['rr'] + .05
    if tall: line(g, bv, 'r', [(-.13, T(d) - .03), (.13, T(d) - .03)], .02, redlens(), .008)
    else: line(g, bv, 't', [(-.13, Y(d)), (.13, Y(d))], .02, redlens(), .006)
    g.tube([(-hw * .5, Y(L) + .10, .24), (-hw * .5, Y(L) + .01, .235)], .026, chrome(), 8)
    # 分割線(ボンネット・ドア・バックドア)
    d0, d1, d2 = p['doors']; zs = p['gc'] + .10; b0 = p['ax'][0] + r + .07; b1 = p['ax'][1] - r - .06
    for way in 'sl':
        line(g, bv, way, [(Y(d0), B(d0) - .005), (Y(max(d0 - .06, b0)), .55), (Y(max(d0 - .04, b0)), zs), (Y(d2 if d2 < b1 else b1), zs)], .008, seam); line(g, bv, way, [(Y(d1), T(d1) - .10), (Y(d1), zs)], .008, seam)
        line(g, bv, way, [(Y(d2), B(d2)), (Y(d2), .62 if d2 > b1 else zs)] + ([(Y(b1), zs)] if d2 > b1 else []), .008, seam); s = 1 if way == 's' else -1
        for d in (d1 - .16, d2 - .16 if name not in ('minivan', 'kei', 'taxi', 'van') else d1 + .16):
            z = B(d) - .13; decal(g, bv, way, [(Y(d) - .10, z - .025), (Y(d) + .10, z - .025), (Y(d) + .10, z + .025), (Y(d) - .10, z + .025)], seam, .002, 3, 2, .8); hit_box(g, bv, way, Y(d), z + .008, (.026, .19, .024), pm if name != 'taxi' else chrome(), .016, .008)
        if name in ('minivan', 'kei', 'taxi', 'van'): line(g, bv, way, [(Y(d1 + .2), B(d2) - .10), (Y(p['ge']), B(d2) - .10)], .016, seam)
        z = B(p['gs'] + .1); dm = p['gs'] + .06; x = s * (W(dm) + .10); g.tube([(s * (W(dm) - .06), Y(dm), z + .01), (x, Y(dm) - .01, z + .05)], .02, k, 6)      # ドアミラー
        g.pod([((x, Y(dm) + .085, z + .085), .035, .03, 2.4), ((x, Y(dm) + .06, z + .085), .085, .06, 2.8), ((x, Y(dm), z + .085), .105, .075, 3.2), ((x, Y(dm) - .035, z + .085), .10, .072, 3.4)], pm, 12); g.box((x, Y(dm) - .04, z + .085), (.17, .008, .115), chrome(), .003); g.box((x + s * .02, Y(dm) + .055, z + .10), (.14, .05, .014), amber(), .004)
    z = p['cowl'] - .06; line(g, bv, 't', [(W(.2) * .80, Y(.16)), (W(z) * .845, Y(z * .55)), (W(z) * .85, Y(z))], .008, seam, both=True); line(g, bv, 't', [(-W(.2) * .80, Y(.16)), (0, Y(.10)), (W(.2) * .80, Y(.16))], .008, seam)
    decal(g, bv, 't', [(-hw * .78, Y(p['cowl'] + .015)), (hw * .78, Y(p['cowl'] + .015)), (hw * .78, Y(p['cowl'] - .06)), (-hw * .78, Y(p['cowl'] - .06))], k, .003, 12, 2, .1)
    for a, b in ((-.62, .02), (.06, .66)): line(g, bv, 't', [(a * hw / .87, Y(p['cowl'] + .02)), (b * hw / .87, Y(p['cowl'] + .10))], .016, k, .012)
    if p.get('tldrop') or p['back'] > L - .5: line(g, bv, 'r', [(-hw * .10, B(p['back']) + .06), (-hw * .45, B(p['back']) + .10)], .014, k, .010); decal(g, bv, 't', [(-hw * .60, Y(p['rr'] + .0)), (hw * .60, Y(p['rr'] + .0)), (hw * .60, Y(p['rr'] - .12)), (-hw * .60, Y(p['rr'] - .12))], pm, .010, 10, 3, .1)
    a, b = p['head'] + .04, p['rr'] - .06; xr = cast(bv, 'l', Y((a + b) / 2), H - .06)[0]; xr = abs(xr.x) - .045 if xr else hw * .7; line(g, bv, 't', [(xr, Y(a)), (xr, Y(b))], .018, seam, .0015, both=True)
    if p.get('rails'): [g.tube([(s * (xr + .01), Y(a + .1), T(a + .1) - .03), (s * (xr + .01), Y(a + .18), T(a + .2) + .02), (s * (xr + .01), Y(b - .15), T(b - .15) + .02), (s * (xr + .01), Y(b), T(b) - .03)], .014, alloy(), 6) for s in (-1, 1)]
    if not lamp: d = p['rr'] - .18; g.pod([((0, Y(d) + .07, T(d) + .004), .012, .008, 2), ((0, Y(d), T(d) + .018), .022, .026, 2), ((0, Y(d) - .06, T(d) + .026), .016, .036, 2)], pm, 8)
    else:                                                                      # 屋根の表示灯(行灯)
        d = 1.98; g.box((0, Y(d), H + .012), (.34, .16, .035), k, .01); g.pod([((0, Y(d) + .075, H + .085), .16, .055, 4), ((0, Y(d) + .03, H + .09), .175, .066, 4), ((0, Y(d) - .03, H + .09), .175, .066, 4), ((0, Y(d) - .075, H + .085), .16, .055, 4)], M('andon', (.92, .90, .80), .35, 0., .15, 1.3, (1., .93, .72)), 14)
        for s, rt in ((1, (-1, 0, 0)), (-1, (1, 0, 0))): g.text('TAXI', (0, Y(d) + s * .078, H + .085), .075, M('andon_t', (.02, .03, .25), .5), rt)
        P, _ = cast(bv, 't', -.34, Y(p['cowl'] + .2)); g.box((-.34, P.y - .06, P.z + .0), (.26, .03, .09), k, .01); g.text('空車', (-.34, P.y - .042, P.z), .075, M('kusha', (.9, .1, .05), .5, 0., 2.5, 6., (1., .08, .03)), (-1, 0, 0))
        for way in 'sl': line(g, bv, way, [(Y(1.05), .80), (Y(3.9), .80)], .02, M('gold', (.75, .60, .25), .3, .8), .003)
    return g.mesh('veh_' + name, LIMIT['car'])


def truck(pm):
    """2t級の箱トラック。運転台は乗用車と同じ作り方、後ろは骨組み+アルミの荷箱"""
    L, W0, H = 5.99, 1.88, 2.83; r = .35; cab = 1.62; p = dict(L=cab, W=1.695, H=2.0, r=r, ax=(1.03,), gc=.34, lean=.10, cowl=.16, head=.62, rr=9., back=9., gs=.34, ge=1.30, pil=[(.60, .64, 'k')], doors=(.30, 1.36, 1.36), cowl2=0, seats=(1.10,), sz=1.05, floor=1.5,
        top=[(0, 1.10), (.05, 1.20), (.10, 1.24), (.16, 1.27), (.62, 1.90), (.90, 1.985), (1.35, 2.0), (1.62, 1.98)], belt=[(0, 1.02), (.05, 1.11), (.10, 1.14), (.16, 1.155), (.5, 1.16), (1.62, 1.17)], plan=[(0, .84), (.04, .90), (.09, .945), (.18, .98), (.35, 1.), (1.6, 1.)])
    g = Geo(); y0 = L / 2 - cab / 2; g.T = Matrix.Translation((0, y0, 0)); bv, W, T, B = body(g, p, pm, False); interior(g, p, W, T, B); k, dk, seam = black(), dark(), M('seam', (.006, .006, .007), .9); Y = lambda d: cab / 2 - d
    decal(g, bv, 'f', [(-.70, .98), (.70, .98), (.72, 1.09), (-.72, 1.09)], k, .004, 12, 3, .1); decal(g, bv, 'f', [(-.42, .72), (.42, .72), (.42, .90), (-.42, .90)], seam, .004, 8, 3, .1); [line(g, bv, 'f', [(-.40, z), (.40, z)], .02, plastic(), .010) for z in (.77, .81, .85)]
    decal(g, bv, 'f', [(.48, .70), (.80, .70), (.80, .90), (.48, .90)], M('lampbase', (.06, .062, .066), .1, coat=1.), .005, 6, 4, .2, True); decal(g, bv, 'f', [(.52, .73), (.66, .73), (.66, .87), (.52, .87)], headl(), .011, 4, 4, .9, True); decal(g, bv, 'f', [(.69, .74), (.79, .74), (.79, .86), (.69, .86)], amber(), .010, 3, 3, .3, True)
    g.box((0, cab / 2 - .04, .50), (1.62, .16, .24), plastic(), .04); number(g, (0, cab / 2 + .046, .50), 1)
    for way, s in (('s', 1), ('l', -1)):
        line(g, bv, way, [(Y(.30), 1.14), (Y(.34), .80)], .009, seam); line(g, bv, way, [(Y(1.38), 1.86), (Y(1.38), 1.0)], .009, seam); hit_box(g, bv, way, Y(1.24), 1.03, (.03, .18, .03), k, .012)
        g.tube([(s * .80, Y(.22), 1.30), (s * 1.02, Y(.10), 1.36), (s * 1.02, Y(.10), 1.80), (s * .80, Y(.45), 1.86)], .012, k, 5); g.box((s * 1.03, Y(.12), 1.60), (.17, .06, .32), k, .025); g.box((s * 1.03, Y(.155), 1.60), (.15, .006, .29), chrome(), .002)
        g.box((s * .72, Y(1.03), .72), (.22, .9, .05), k, .02)
        g.T = Matrix(); [wheel(g, s * .70, L / 2 - 1.03, r, .19, 'bus', 24), wheel(g, s * .74, L / 2 - 4.41, r, .19, 'bus', 24), wheel(g, s * .52, L / 2 - 4.41, r, .19, 'bus', 16)]; g.T = Matrix.Translation((0, y0, 0))
    for a, b in ((-.62, .0), (.05, .66)): line(g, bv, 'f', [(a, 1.30), (b, 1.37)], .02, k, .014)
    g.T = None; Y = lambda d: L / 2 - d; al = M('alubox', (.66, .68, .70), .38, .55, dirt=.25); z0, z1 = .92, H; d0 = 1.76; bl = L - d0 - .06; yc = Y(d0 + bl / 2)
    [g.box((s * .36, Y(3.7), .66), (.07, 4.3, .18), dk, .01) for s in (-1, 1)]; [g.box((0, Y(d), .84), (1.7, .07, .10), dk, .01) for d in np.arange(1.95, 5.9, .55)]
    g.box((0, yc, (z0 + z1) / 2), (W0, bl, z1 - z0), al, .035)
    for s in (-1, 1):
        for d in np.arange(d0 + .35, L - .25, .42): g.box((s * (W0 / 2 + .003), Y(d), (z0 + z1) / 2), (.012, .035, z1 - z0 - .16), al, .003)      # 縦の補強
        [g.box((s * W0 / 2, yc, z), (.03, bl, .09), M('aluframe', (.50, .52, .54), .4, .8), .01) for z in (z0 + .05, z1 - .06)]; [g.box((s * (W0 / 2 + .02), Y(d), z0 + .04), (.02, .07, .04), amber(), .006) for d in (2.4, 3.7, 5.2)]
        g.box((s * .80, Y(2.75), .62), (.30, .9 if s > 0 else .6, .36), alloy() if s > 0 else dk, .05); [g.tube([(s * .86, Y(3.3), z), (s * .86, Y(3.95), z)], .018, alloy(), 6) for z in (.45, .60, .75)]
        g.box((s * .80, Y(4.41) - .5, .50), (.24, .02, .42), rubber(), .004); g.box((s * .74, Y(L) + .05, .72), (.30, .06, .13), redlens(), .015); g.box((s * .80, Y(L) + .017, .72), (.13, .012, .10), taill(), .004); g.box((s * .66, Y(L) + .017, .72), (.10, .012, .10), amber(), .004)
        [g.box((s * x, Y(L) + .05, (z0 + z1) / 2), (.03, .03, z1 - z0 - .12), chrome(), .008) for x in (.30, .62)]; [g.box((s * (W0 / 2 - .03), Y(L) + .05, z), (.06, .04, .12), alloy(), .01) for z in (1.25, 1.85, 2.45)]
    g.box((0, Y(L) + .054, (z0 + z1) / 2), (.012, .02, z1 - z0 - .1), seam, 0); g.box((0, Y(L) + .06, .50), (1.6, .09, .11), plastic(), .02); number(g, (0, Y(L) + .012, .66), -1)
    [g.box((0, Y(d), z1 + .003), (W0 - .1, .04, .012), al, .003) for d in np.arange(d0 + .5, L - .2, .6)]; g.box((0, Y(d0 - .03), 2.35), (1.0, .10, .34), M('reefer', (.72, .73, .74), .5), .04)
    return g.mesh('veh_truck', LIMIT['car'])


# ---------------------------------------------------------------- 路線バス(10.5m級ノンステップ: 10.43×2.485×3.045、軸距5.30)
def bus(name, base, band, band2, roof, dest=('谷07', '神南循環')):
    L, W0, H, r = 10.43, 2.485, 3.045, .478; hw = W0 / 2; ax = (2.40, 7.70); ra = r + .06; g = Geo(); Y = lambda d: L / 2 - d; k, dk, seam = black(), dark(), M('seam', (.006, .006, .007), .9); pw = M('busp_' + name, base, .35, 0., coat=.7, inner=(.55, .55, .52), dirt=.16); pb, pb2 = (M('busp_%s%d' % (name, i), c, .35, 0., coat=.7, inner=(.55, .55, .52), dirt=.16) for i, c in enumerate((band, band2)))
    pr = M('busp_%s_roof' % name, roof, .4, 0., coat=.4, inner=(.55, .55, .52), dirt=.35)
    gl = glass('glass_bus', (.52, .60, .58)); zr = 2.87                                 # 屋根の面。冷房を載せて 3.045
    Z = [.34, .42, .62, .86, 1.02, 1.20, 1.34, 1.90, 1.96, 2.34, 2.44, 2.62]
    fd, md = (.42, 1.42), (4.35, 5.75)                                                # 前扉・中扉(左側だけ)
    win = [(1.72, 2.90), (2.98, 4.16), (4.24, 5.72), (5.80, 7.00), (7.08, 8.26), (8.34, 9.52)]
    wl = [(1.55, 2.86), (2.94, 4.20), (5.90, 7.02), (7.10, 8.26), (8.34, 9.52)]
    keys = [.03, L - .03, *fd, *md, .92, 5.05, .50, 1.34, .98, .86, 4.43, 5.67, 5.01, 5.09, .34, 1.60, 9.62, 8.5] + [q for w in win + wl for q in w] + [dw + s * q for dw in ax for s in (-1, 1) for q in (ra, ra + .003)]; D = sorted(set(round(q, 4) for q in keys))
    for q in [.05, .09, .15, .23, .31, L - .05, L - .09, L - .15, L - .23] + [dw + ra * math.cos(a) for dw in ax for a in np.linspace(0, math.pi, 15)[1:-1]] + list(np.arange(.5, 10.2, .4)):
        if all(abs(q - x) > .012 for x in D): D.append(q)
    D.sort(); F, Rr = pch([(0, .80), (.03, .87), (.09, .935), (.15, .965), (.25, .99), (.34, 1.), (L, 1.)]), pch([(0, .86), (.03, .915), (.09, .965), (.15, .985), (.25, 1.), (L, 1.)]); top = pch([(0, 2.72), (.05, 2.80), (.12, 2.845), (.3, zr), (L - .3, zr), (L - .1, zr - .03), (L, zr - .10)])
    def sec(d):
        w = hw * F(d) * Rr(L - d); zt = top(d); dz = zt - zr; lo = 0.
        for dw in ax:
            if abs(d - dw) < ra + .001: lo = max(lo, r + math.sqrt(max(0, ra * ra - (d - dw) ** 2)))
        S = [(w * (.972 if z < .4 else .99 if z < .5 else 1. - .018 * max(0, (z - 1.2) / 1.4)), max(z, lo + i * .0008) if z < lo else z) for i, z in enumerate(Z)]
        return S + [(w - .045, 2.70 + dz * .6), (w - .10, 2.775 + dz), (w - .20, 2.825 + dz), (w - .40, zr - .018 + dz), (w * .45, zr - .004 + dz), (0, zr + dz)]
    ins = lambda d, R: any(a < d < b for a, b in R)
    def mf(j, i, side):
        if i >= len(Z): return pr
        d = (D[j] + D[j + 1]) / 2; z = (Z[i] + Z[i + 1]) / 2 if i + 1 < len(Z) else 3.; door = side < 0 and (ins(d, (fd, md)))
        if door and z < 2.44:
            f = (fd[0] + .06 < d < .88 or .96 < d < fd[1] - .06) if d < 2 else (md[0] + .08 < d < 5.01 or 5.09 < d < md[1] - .08); return gl if f and .62 < z < 2.34 else MATS['veh_doorframe']
        if i in (6, 7, 8):
            if side > 0 and d < 1.60: return gl if .34 < d and z > 1.2 else k if d < .4 else pw
            if ins(d, win if side > 0 else wl): return k if i == 7 else gl
            if .1 < d < 9.62: return k                                                # 窓まわりは黒で通す
        if i == 5 and side > 0 and .34 < d < 1.60: return gl
        if d < .34 and 1.02 < z < 2.62: return gl if z < 2.34 else k
        if z < .42: return k if z < .38 else pw
        if z < .86: return pb if not (d > 8.5) else pb2
        return pb2 if 1.02 < z < 1.20 else pb if 2.44 < z < 2.62 else pw
    MATS['veh_doorframe'] = M('doorframe', (.12, .12, .13), .4, .3)
    def fcap(x, z):
        if 1.02 < z < 2.34: return gl
        if 2.34 < z < 2.70: return k
        return k if z < .40 else pb if z < .86 else pw
    def rcap(x, z):
        if 1.34 < z < 2.34 and abs(x) < .82: return gl
        return k if z < .42 or 2.34 < z < 2.62 and abs(x) < .82 else pb if z < .86 or 2.44 < z < 2.62 else pb2 if 1.02 < z < 1.20 else pw
    fx = [-1, -.78, -.52, -.26, 0, .26, .52, .78, 1]; bv = shell(g, [Y(d) for d in D], [sec(d) for d in D], mf, (fx, fcap, .03), (fx, rcap, .03), [((gl,), .022, -.012, k)])
    for dw in ax:
        A = [(dw + ra * math.cos(a), r + ra * math.sin(a)) for a in np.linspace(-.25, math.pi + .25, 17)]
        for s in (-1, 1): g.add([q for d, z in A for q in ((s * (hw - .02), Y(d), z), (s * (hw - .62), Y(d), z))], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2)[::s] for i in range(len(A) - 1)], dk); g.add([(s * (hw - .62), Y(d), z) for d, z in A], [tuple(range(len(A)))[::-s]], dk)
    for s in (-1, 1): wheel(g, s * (hw - .17), Y(ax[0]), r, .27, 'bus'); wheel(g, s * (hw - .16), Y(ax[1]), r, .25, 'bus'); wheel(g, s * (hw - .46), Y(ax[1]), r, .25, 'bus', 18)
    # 屋根: 冷房・通風器・非常口・継ぎ目・無線の線
    ac = M('busac', (.50, .51, .52), .5, dirt=.35); grille = M('acgrille', (.06, .06, .065), .7); y = Y(3.55); g.box((0, y, zr + .075), (1.62, 2.55, .20), ac, .07); [g.box((s * .60, y + e, zr + .172), (.26, .95, .012), grille, .003) for s in (-1, 1) for e in (-.62, .62)]
    for e in (-.8, 0, .8): g.lathe([(.23, 0), (.22, .012), (.20, .004), (.05, .006), (.001, .008)], (0, y + e, zr + .167), [ac, ac, grille, plastic()], 20, 'z'); [g.rbox((0, y + e, zr + .176), (.40, .012, .004), ac, 0, rz=a) for a in (0, .785, 1.571, 2.356)]
    g.box((0, Y(1.35), zr + .04), (.72, .72, .09), pr, .03); g.box((0, Y(1.35), zr + .088), (.56, .56, .012), ac, .004); g.box((0, Y(7.35), zr + .04), (.72, .72, .09), pr, .03); g.box((0, Y(7.35), zr + .088), (.60, .60, .012), M('hatch', (.75, .30, .06), .5), .004)
    for d in (5.75, 8.75): g.lathe([(.22, 0), (.22, .05), (.17, .085), (.001, .095)], (0, Y(d), zr - .004), ac, 18, 'z')
    for d in (.75, 2.0, 5.3, 6.5, 8.2, 9.6): line(g, bv, 't', [(-1.12, Y(d)), (1.12, Y(d))], .018, seam, .002, .2)
    line(g, bv, 't', [(.98, Y(.4)), (.98, Y(10.0))], .03, ac, .008, .4, True); g.tube([(.5, Y(.62), zr), (.5, Y(.72), zr + .16)], .006, k, 5); line(g, bv, 't', [(.52, Y(5.0)), (.52, Y(9.4))], .035, ac, .014, .4)
    # 窓の桟、扉の戸車・手すり、車体の継ぎ目
    for way, s, WW in (('s', 1, win), ('l', -1, wl)):
        for a, b in WW: line(g, bv, way, [(Y((a + b) / 2), 1.94), (Y((a + b) / 2), 2.32)], .03, k, -.004, .4)
        for d in (1.5, 3.4, 4.3, 5.8, 6.6, 8.5, 9.4): line(g, bv, way, [(Y(d), .44), (Y(d), 1.18)] if min(abs(d - q) for q in ax) > ra else [(Y(d), 1.10), (Y(d), 1.18)], .008, seam, .002, .2)
        for d in (3.6, 6.2, 9.3): hit_box(g, bv, way, Y(d), .74, (.02, .10, .05), amber(), .006, .005)
        line(g, bv, way, [(Y(3.05), .60), (Y(4.3), .60)], .008, seam, .002, .2); line(g, bv, way, [(Y(8.4), .60), (Y(10.1), .60)], .008, seam, .002, .2)
    for d in (4.95, 5.15): g.tube([(-hw + .06, Y(d), .75), (-hw + .06, Y(d), 1.9)], .016, M('pole_y', (.85, .45, .03), .4), 6)
    line(g, bv, 'l', [(Y(4.2), 2.40), (Y(7.1), 2.40)], .05, alloy(), .02, .4); decal(g, bv, 's', [(Y(9.25), 1.40), (Y(9.0), 1.40), (Y(9.0), 1.44), (Y(9.25), 1.44)], M('redtxt', (.7, .05, .03), .5), .006, 2, 1)
    # 行先表示(前・横・後ろ)
    P, _ = cast(bv, 'f', 0, 2.52); L_ = led(); g.box((0, P.y + .002, 2.50), (1.60, .02, .30), M('ledbase', (.012, .012, .012), .3), .008); g.text(dest[0], (.56, P.y + .014, 2.50), .22, L_, (-1, 0, 0)); g.text(dest[1], (-.18, P.y + .014, 2.50), .25, L_, (-1, 0, 0))
    q, _ = cast(bv, 'l', Y(4.02), 2.12); g.box((q.x + .02, Y(3.55), 2.14), (.03, .95, .30), M('ledbase', (.012, .012, .012), .3), .005); g.text(' '.join(dest), (q.x + .002, Y(3.55), 2.14), .17, L_, (0, -1, 0))
    P, _ = cast(bv, 'r', 0, 2.50); g.box((0, P.y - .002, 2.48), (1.2, .02, .22), M('ledbase', (.012, .012, .012), .3), .006); g.text(' '.join(dest), (0, P.y - .013, 2.48), .18, L_, (1, 0, 0))
    # 顔: 前照灯・ワイパー・バンパー・ミラー
    lb = M('lampbase', (.06, .062, .066), .1, coat=1.); decal(g, bv, 'f', [(.62, .64), (1.10, .66), (1.12, .90), (.66, .86)], lb, .005, 7, 4, .3, True)
    for x in (.76, .94): decal(g, bv, 'f', [(x - .07, .69), (x + .07, .69), (x + .07, .83), (x - .07, .83)], headl(), .011, 4, 4, .95, True)
    decal(g, bv, 'f', [(1.03, .70), (1.10, .70), (1.10, .86), (1.03, .86)], amber(), .010, 2, 3, .3, True); decal(g, bv, 'f', [(-1.02, .36), (1.02, .36), (1.02, .58), (-1.02, .58)], M('bumper', (.62, .63, .64), .5), .025, 14, 3, .1); decal(g, bv, 'f', [(.68, .42), (.86, .42), (.86, .52), (.68, .52)], lens(), .032, 4, 3, .6, True)
    P, _ = cast(bv, 'f', 0, .5); number(g, (0, P.y + .045, .48), 1, True, no='07-23'); decal(g, bv, 'f', [(-.5, .90), (.5, .90), (.5, .97), (-.5, .97)], k, .005, 6, 1)
    for a, b in ((-1.0, -.05), (.95, .05)): line(g, bv, 'f', [(a, 1.10), (b, 1.22)], .022, k, .03); line(g, bv, 'f', [((a + b) / 2, 1.0), ((a + b) / 2, 1.16)], .02, k, .035)
    line(g, bv, 'f', [(0, 1.04), (0, 2.32)], .02, k, .004)
    for s, o in ((1, .20), (-1, .24)):
        g.tube([(s * 1.02, Y(.10), 2.52), (s * (hw + o * .5), Y(-.16), 2.50), (s * (hw + o * .6), Y(-.16), 2.30)], .016, k, 6); g.box((s * (hw + o * .6), Y(-.15), 2.06), (.21, .09, .42), k, .04); g.box((s * (hw + o * .6), Y(-.15) - .047, 2.06), (.18, .006, .38), chrome(), .002)
    # 後ろ: 灯火・機関室の格子・ナンバー
    for x, z, m in ((1.04, 1.30, taill()), (1.04, 1.12, amber()), (1.04, .94, taill()), (1.04, .76, lens())):
        for s in (-1, 1): p, _ = cast(bv, 'r', s * x, z); p is not None and g.lathe([(.075, 0), (.072, -.02), (.05, -.03), (.001, -.034)], (s * x, p.y - .003, z), [chrome(), m, m], 16, 'y')
    decal(g, bv, 'r', [(-.84, .56), (.84, .56), (.84, 1.22), (-.84, 1.22)], pw, .012, 8, 4, .05); [line(g, bv, 'r', [(x0, z), (x0 + .52, z)], .022, seam, .016, .2) for x0 in (-.78, .26) for z in np.arange(.64, 1.0, .05)]; P, _ = cast(bv, 'r', 0, .8); number(g, (0, P.y - .03, .80), -1, True, no='07-23')
    decal(g, bv, 'r', [(-1.05, .38), (1.05, .38), (1.05, .54), (-1.05, .54)], M('bumper', (.62, .63, .64), .5), .03, 14, 2, .05); line(g, bv, 'r', [(-.1, 1.38), (-.5, 1.62)], .02, k, .02); g.tube([(-.95, Y(L) + .25, .36), (-.95, Y(L) - .02, .34)], .05, chrome(), 10)
    # 車内: 床(後ろは1段高い)、座席、つかまり棒、運転席、天井灯
    fl = lit('floor', (.20, .21, .22)); g.box((0, Y(4.3), .36), (hw * 2 - .16, 7.8, .05), fl, 0); g.box((0, Y(9.05), .62), (hw * 2 - .16, 2.3, .06), fl, 0); g.box((0, Y(L / 2), .28), (1.3, L - .5, .14), dk, .02); sc, py = lit('seat_bus', (.05, .13, .34), .9, .14), M('in_pole', (.85, .45, .03), .4, 0., .05, .3)
    for d, xs, z in BUS_SEATS:
        for x in xs: seat(g, x, Y(d), z, .43 if abs(x) > .9 else .80, sc, .56, .42, .14, False, .04)
    for d in (1.7, 3.0, 4.3, 5.9, 6.75, 8.4): [g.tube([(s * .50, Y(d), .38), (s * .50, Y(d), 2.55)], .016, py, 6) for s in (-1, 1)]
    [g.tube([(s * .50, Y(1.7), 2.10), (s * .50, Y(9.2), 2.10)], .014, py, 5) for s in (-1, 1)]; lamp = M('in_light', (.95, .96, 1.), .5, 0., .8, 5., (1., .97, .90)); [g.box((s * .62, Y(5.4), 2.66), (.13, 8.4, .03), lamp, 0) for s in (-1, 1)]
    dash = M('dash', (.035, .035, .04), .7); seat(g, .72, Y(1.62), .92, .50, None, .72); g.box((.55, Y(.62), .98), (1.0, .42, .40), dash, .08); g.box((-.3, Y(.40), .82), (1.4, .20, .30), dash, .05); torus(g, (.72, Y(1.02), 1.26), .23, .017, k, 1.0); g.box((-.22, Y(1.62), .85), (.22, .28, .95), dash, .03); g.box((.72, Y(2.0), 1.30), (.85, .04, 1.9), M('in_part', (.10, .10, .11), .5), .01)
    return g.mesh('veh_bus_' + name, LIMIT['bus'])


# ---------------------------------------------------------------- 自転車・原付・バイク(停めてある姿)
def spoke_wheel(g, y, r, m, w=.017, n=16, rim=None):
    g.lathe([(r - w * 2, -w * .6), (r - w * .6, -w), (r, 0), (r - w * .6, w), (r - w * 2, w * .6)], (0, y, r), rubber(), 28); g.lathe([(r - w * 2, -w * .7), (r - w * 3, 0), (r - w * 2, w * .7)], (0, y, r), rim or chrome(), 28)
    for k in range(n): a = k / n * math.tau; s = 1 if k % 2 else -1; g.tube([(s * .025, y + .02 * math.cos(a + 1), r + .02 * math.sin(a + 1)), (0, y + (r - w * 2.4) * math.cos(a), r + (r - w * 2.4) * math.sin(a))], .0016, m, 3, False)
    g.tube([(-.05, y, r), (.05, y, r)], .018, m, 8)


def arc(y, z, r, a0, a1, n=12, x=0.): return [(x, y + r * math.cos(a), z + r * math.sin(a)) for a in np.linspace(math.radians(a0), math.radians(a1), n)]


def strip(g, P, w, m, h=.012):
    """弧に沿う泥よけ(断面はかまぼこ)"""
    V = []; N = len(P)
    for i, p in enumerate(P):
        t = np.subtract(P[min(i + 1, N - 1)], P[max(i - 1, 0)]); t = t / np.linalg.norm(t); u = np.array([0, -t[2], t[1]]); u = u if u[2] > 0 or abs(u[2]) < .3 else -u
        V += [np.add(p, (x * w / 2, 0, 0)) + u * k for x, k in ((-1, -h), (-.6, 0), (.6, 0), (1, -h))]
    F = [(4 * i + k, 4 * i + k + 1, 4 * i + k + 5, 4 * i + k + 4) for i in range(N - 1) for k in range(3)]; g.add(V, F, m)


def bicycle(col, name):
    """買い物用の26インチ: 全長1.85 幅0.58 高さ1.05"""
    g = Geo(); f = M('bike_' + name, col, .3, .2, coat=.6); c = chrome(); r = .330; yf, yr = .575, -.545; k = black(); spoke_wheel(g, yf, r, c); spoke_wheel(g, yr, r, c)
    hd, bb, st = (0, .36, .80), (0, -.06, .29), (0, -.22, .72)
    g.tube([(0, .34, .88), hd, (0, .39, .68)], .02, f, 8); g.tube([(0, .385, .70), (0, .20, .44), bb], .019, f, 8); g.tube([(0, .37, .78), (0, .12, .50), (0, -.10, .42)], .014, f, 8); g.tube([bb, st], .017, f, 8); g.tube([st, (0, -.25, .86)], .013, c, 8)
    for s in (-1, 1): g.tube([bb, (s * .055, yr, r)], .010, f, 6); g.tube([st, (s * .055, yr, r)], .009, f, 6); g.tube([(s * .045, .40, .66), (s * .05, yf, r)], .011, f, 6); g.tube([(s * .06, yr, r), (s * .16, yr - .02, .012)], .008, c, 6)
    g.tube([(-.12, yr - .03, .012), (.12, yr - .03, .012)], .009, c, 6); strip(g, arc(yf, r, r + .022, 160, 10), .055, f); strip(g, arc(yr, r, r + .022, 190, 25), .055, f)
    g.tube([(0, .34, .88), (0, .32, .97)], .012, c, 8); g.tube([(-.29, .10, 1.0), (-.26, .20, 1.03), (-.10, .33, .99), (.10, .33, .99), (.26, .20, 1.03), (.29, .10, 1.0)], .011, c, 6); [g.tube([(s * .29, .09, .998), (s * .275, .21, 1.025)], .016, k, 8) for s in (-1, 1)]
    g.pod([((0, -.40, .90), .10, .03, 2.4), ((0, -.33, .905), .115, .045, 2.6), ((0, -.22, .895), .08, .04, 2.4), ((0, -.12, .895), .03, .025, 2.2)], k, 12); g.tube([(-.085, bb[1] - .17, bb[2] - .03), (-.085, bb[1], bb[2]), (.085, bb[1], bb[2]), (.085, bb[1] + .17, bb[2] + .03)], .010, c, 6); [g.box((s * .14, bb[1] + s * .17, bb[2] + s * .03), (.09, .07, .02), k, .005) for s in (-1, 1)]
    g.lathe([(.001, .05), (.085, .05), (.085, .06), (.001, .06)], (0, *bb[1:]), f, 20); g.box((.055, (bb[1] + yr) / 2, .315), (.025, .50, .09), f, .012)
    x0, x1, y0, y1, z0, z1 = -.17, .17, .47, .74, .76, .98; w = M('basket', (.45, .46, .47), .4, .8)                                                             # 前かご(線材)
    for z in np.linspace(z0, z1, 5): t = (z - z0) / (z1 - z0) * .03; P = [(x0 - t, y0 - t, z), (x1 + t, y0 - t, z), (x1 + t, y1 + t, z), (x0 - t, y1 + t, z)]; [g.tube([a, b], .0035 if z < z1 else .006, w, 4, False) for a, b in zip(P, P[1:] + P[:1])]
    for u in np.linspace(0, 1, 8): [g.tube([(x0 + u * (x1 - x0), y, z0), (x0 + u * (x1 - x0), y + e, z1)], .0025, w, 3, False) for y, e in ((y0, -.03), (y1, .03))]; [g.tube([(x, y0 + u * (y1 - y0), z0), (x + e, y0 + u * (y1 - y0), z1)], .0025, w, 3, False) for x, e in ((x0, -.03), (x1, .03))]; g.tube([(x0 + u * (x1 - x0), y0, z0), (x0 + u * (x1 - x0), y1, z0)], .0025, w, 3, False)
    for x in (-.06, 0, .06): g.tube([(x, -.36, .70), (x, -.80, .70)], .006, c, 5)
    [g.tube([(s * .06, -.80, .70), (s * .055, yr, r)], .006, c, 5) for s in (-1, 1)]; g.box((0, -.895, .56), (.07, .02, .05), redlens(), .006); g.pod([((0, .66, .60), .02, .02, 2), ((0, .72, .60), .032, .032, 2), ((0, .74, .60), .030, .030, 2)], lens(), 10)
    return g.mesh('veh_bicycle_' + name, LIMIT['bike'])


def scooter(col, name):
    """50cc: 全長1.675 幅0.67 高さ1.035 軸距1.18"""
    g = Geo(); pm = M('bike_' + name, col, .3, .1, coat=.8); k, pl, c = black(), plastic(), chrome(); r = .215; yf, yr = .615, -.565
    for y in (yf, yr): g.T = Matrix.Translation((-.05, 0, 0)); wheel(g, .05, y, r, .085, 'alloy', 24); g.T = None
    e = 3.; g.pod([((0, .80, .34), .05, .02, 2.2), ((0, .76, .43), .085, .035, 2.2), ((0, .64, .475), .09, .035, 2.2), ((0, .50, .43), .08, .04, 2.2), ((0, .44, .36), .05, .03, 2.2)], pm, 12)          # 前の泥よけ
    g.pod([((0, .50, .30), .16, .03, e), ((0, .545, .45), .20, .05, e), ((0, .53, .62), .185, .06, e), ((0, .46, .80), .13, .06, e), ((0, .42, .90), .10, .05, e)], pm, 14, 'z')                         # 前の盾
    g.pod([((0, .46, .33), .155, .02, e), ((0, .455, .60), .16, .025, e), ((0, .41, .82), .10, .03, e)], pl, 12, 'z'); g.box((0, .22, .275), (.30, .56, .07), pl, .03); g.box((0, .22, .235), (.26, .60, .06), pm, .025)
    g.pod([((0, -.02, .40), .11, .10, 3), ((0, -.10, .46), .15, .17, 3), ((0, -.30, .50), .165, .19, 2.8), ((0, -.55, .56), .15, .14, 2.6), ((0, -.76, .62), .09, .06, 2.4)], pm, 16); g.pod([((0, .0, .655), .09, .03, 2.6), ((0, -.10, .70), .135, .05, 2.8), ((0, -.35, .725), .15, .05, 2.8), ((0, -.60, .745), .13, .045, 2.6), ((0, -.68, .74), .08, .03, 2.4)], cloth('dark', (.12, .12, .125)), 14)
    g.pod([((0, .50, .90), .07, .045, 2.6), ((0, .46, .935), .13, .055, 2.8), ((0, .38, .94), .13, .05, 2.8), ((0, .33, .925), .08, .03, 2.6)], pm, 14); g.pod([((0, .40, .90), .055, .045, 2.4), ((0, .555, .90), .065, .05, 2.4), ((0, .575, .90), .05, .04, 2.4)], headl_off(), 12)
    g.tube([(-.31, .30, .95), (-.12, .38, .95), (.12, .38, .95), (.31, .30, .95)], .012, k, 8); [g.tube([(s * .20, .345, .95), (s * .315, .298, .95)], .018, k, 8) for s in (-1, 1)]
    for s in (-1, 1): g.tube([(s * .17, .38, .95), (s * .24, .40, 1.0)], .005, k, 5); g.pod([((s * .245, .425, 1.0), .03, .02, 2.4), ((s * .245, .40, 1.0), .052, .033, 2.6), ((s * .245, .39, 1.0), .048, .030, 2.6)], k, 12); g.box((s * .13, .54, .70), (.06, .03, .04), amber(), .01); g.tube([(s * .045, .50, .62), (s * .065, yf, r)], .014, pl, 6)
    g.box((-.12, -.50, .26), (.11, .42, .17), pl, .04); g.tube([(.12, -.28, .22), (.13, -.45, .23)], .02, c, 8); g.tube([(.135, -.44, .24), (.14, -.80, .29)], .045, pl, 10); g.box((0, -.80, .60), (.14, .03, .06), taill_off(), .012); [g.box((s * .11, -.79, .60), (.06, .03, .045), amber(), .01) for s in (-1, 1)]; g.box((0, -.825, .47), (.20, .006, .10), plate(), .002); g.text('12-34', (0, -.829, .465), .055, ink()); strip(g, arc(yr, r, r + .03, 200, 90), .09, pl); [g.tube([(s * .05, -.62, .60), (s * .10, -.80, .74), (0, -.83, .75)], .009, c, 6) for s in (-1, 1)]; g.tube([(-.05, -.3, .2), (-.17, -.33, .012)], .010, c, 6)
    return g.mesh('veh_scooter_' + name, LIMIT['bike'])


def motorcycle(col, name):
    """400cc級: 全長2.08 幅0.745 高さ1.08 軸距1.41"""
    g = Geo(); pm = M('bike_' + name, col, .25, .3, coat=1.); k, pl, c, al = black(), plastic(), chrome(), alloy(); r = .31; yf, yr = .72, -.69; en = M('engine', (.20, .20, .21), .4, .8)
    for y, w in ((yf, .115), (yr, .155)): g.T = Matrix.Translation((-w / 2, 0, 0)); wheel(g, w / 2, y, r, w, 'alloy', 28); g.T = None; [g.lathe([(.055, 0), (.145, 0), (.145, .006), (.055, .006)], (s * .07, y, r), M('disc', (.3, .3, .31), .35, .9), 22) for s in ((-1, 1) if y > 0 else (1,))]
    for s in (-1, 1):
        g.tube([(s * .095, .37, .90), (s * .10, .53, .60)], .021, c, 8); g.tube([(s * .10, .52, .62), (s * .10, yf, r)], .028, al, 8); g.tube([(s * .10, -.22, .36), (s * .11, yr, r)], .022, al, 6); g.tube([(s * .13, -.60, .34), (s * .13, -.42, .70)], .022, c, 8); g.tube([(s * .13, -.58, .39), (s * .13, -.47, .60)], .030, k, 8); g.tube([(s * .06, .33, .80), (s * .12, .10, .74), (s * .12, -.35, .70), (s * .08, -.68, .78)], .014, k, 6); g.tube([(s * .06, .30, .74), (s * .13, .24, .34), (s * .12, -.20, .26)], .015, k, 6)
        g.tube([(s * .16, -.12, .30), (s * .24, -.12, .30)], .012, k, 6); g.box((s * .23, .47, .80), (.06, .04, .04), amber(), .012); g.box((s * .16, -.84, .73), (.07, .035, .04), amber(), .012)
        g.tube([(s * .24, .33, .99), (s * .27, .36, 1.05)], .005, k, 5); g.pod([((s * .285, .385, 1.045), .04, .02, 2.2), ((s * .285, .36, 1.045), .062, .035, 2.4), ((s * .285, .35, 1.045), .058, .031, 2.4)], k, 12)
    g.box((0, .02, .40), (.36, .40, .20), en, .05); g.box((0, .13, .56), (.40, .20, .17), en, .02); [g.box((0, .13, z), (.42, .23, .007), en, 0) for z in np.arange(.49, .65, .022)]; [g.lathe([(.001, 0), (.08, 0), (.075, .02), (.001, .025)], (s * .18, -.02, .39), al, 16) if s > 0 else g.lathe([(.001, -.025), (.075, -.02), (.08, 0), (.001, 0)], (s * .18, -.02, .39), al, 16) for s in (-1, 1)]
    for x in (-.135, -.045, .045, .135): g.tube([(x, .24, .54), (x, .33, .48), (x * .9, .32, .28), (x * .6 + .02, .16, .185), (.07, -.10, .19)], .017, c, 7)
    g.tube([(.08, -.10, .19), (.14, -.32, .24)], .03, c, 8); g.tube([(.15, -.32, .25), (.165, -.42, .28), (.18, -.86, .40)], [.035, .05, .05], c, 12)
    g.pod([((0, .38, .82), .05, .04, 2.2), ((0, .32, .84), .11, .09, 2.4), ((0, .18, .855), .15, .115, 2.6), ((0, .0, .825), .135, .10, 2.6), ((0, -.14, .775), .08, .055, 2.4)], pm, 18); g.lathe([(.035, 0), (.035, .012), (.001, .014)], (0, .18, .965), c, 14, 'z')
    g.pod([((0, -.08, .77), .08, .03, 2.6), ((0, -.20, .785), .13, .045, 2.8), ((0, -.42, .795), .145, .05, 2.8), ((0, -.55, .83), .12, .045, 2.6), ((0, -.76, .85), .07, .03, 2.4)], cloth('dark', (.12, .12, .125)), 14); g.pod([((0, -.30, .70), .13, .05, 2.6), ((0, -.60, .74), .12, .055, 2.6), ((0, -.86, .815), .06, .035, 2.4)], pm, 14)
    g.lathe([(.001, -.10), (.06, -.09), (.095, -.02), (.10, .03)], (0, .53, .86), c, 20, 'y'); g.lathe([(.10, .03), (.09, .045), (.001, .055)], (0, .53, .86), headl_off(), 20, 'y'); [g.lathe([(.045, 0), (.045, .03), (.001, .03)], (s * .055, .44, .965), k, 16, 'z') for s in (-1, 1)]
    g.tube([(-.365, .22, .98), (-.20, .33, 1.0), (.20, .33, 1.0), (.365, .22, .98)], .011, c, 8); [g.tube([(s * .25, .295, .995), (s * .37, .217, .98)], .017, k, 8) for s in (-1, 1)]; strip(g, arc(yf, r, r + .025, 150, 45), .12, pm); strip(g, arc(yr, r, r + .05, 150, 95), .15, k)
    g.box((0, -.88, .76), (.12, .03, .055), taill_off(), .012); g.box((0, -.965, .56), (.21, .006, .15), plate(), .002); g.text('12-34', (0, -.969, .55), .07, ink()); g.tube([(0, -.80, .72), (0, -.962, .60)], .02, k, 6); g.tube([(-.08, -.14, .22), (-.22, -.08, .012)], .012, k, 6); g.box((.10, (-.2 + yr) / 2, .345), (.015, .46, .06), pl, .005)
    return g.mesh('veh_motorcycle_' + name, LIMIT['bike'])


# ---------------------------------------------------------------- 電車
# JR: 山手線の現行型(E235系0番台)に倣う。連結面間20.0、車体19.5、幅2.95、屋根3.62、台車13.8、4扉。 GINZA: 1両16.0、幅2.55、高さ3.465、床1.06、3扉
JR = dict(P=20., L=19.50, hw=1.475, H=3.62, fl=1.13, doors=(-7.41, -2.47, 2.47, 7.41), bog=6.9, wb=1.05, wr=.43, g=.5335)
GINZA = dict(P=16., L=15.50, hw=1.275, H=3.465, fl=1.06, doors=(-5.25, 0., 5.25), bog=5.1, wb=1.0, wr=.38, g=.7175)


def steel_side(name, dot, doors):
    """ステンレスの車体。dot = 扉から離れるほど小さくなる水玉の色"""
    if name in MATS: return MATS[name]
    m = M(name, (.60, .61, .62), .33, .75, inner=(.62, .62, .60)); nt = m.node_tree; nb = bk.NB(nt); A = nb.m; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); g = next(n for n in nt.nodes if n.type == 'NEW_GEOMETRY'); tc = nb.node('ShaderNodeTexCoord'); x, y, z = nb.sep(tc.outputs['Object'])
    d = None
    for c in doors: q = A('ABSOLUTE', A('SUBTRACT', y, c)); d = q if d is None else A('MINIMUM', d, q)
    s = .055; u, v = (A('SUBTRACT', A('FRACT', A('DIVIDE', A('ADD', q, 50.), s)), .5) for q in (y, z)); r = A('MULTIPLY', A('SUBTRACT', 1., nb.sstep(d, .62, 1.55)), .62); on = A('LESS_THAN', A('SQRT', A('ADD', A('MULTIPLY', u, u), A('MULTIPLY', v, v))), r)
    on = A('MULTIPLY', on, A('MULTIPLY', A('GREATER_THAN', z, 1.05), A('LESS_THAN', z, 3.2))); front = nb.vmix(nb.rgb((.60, .61, .62)), nb.rgb(dot), on); nt.links.new(nb.vmix(front, nb.rgb((.62, .62, .60)), g.outputs['Backfacing']), b.inputs['Base Color'])
    nt.links.new(A('MULTIPLY', A('SUBTRACT', 1., A('MAXIMUM', on, g.outputs['Backfacing'])), .75), b.inputs['Metallic']); return m


LIV = {  # 車体の色分け: side=地、door=扉、bands=[(下,上,色)]、seat=座席、face=顔の下半分
    'green': dict(dot=(.115, .40, .03), door=(.115, .40, .03), bands=[], seat=(.10, .34, .12), face=(.115, .40, .03)),
    'orange': dict(dot=None, door=None, bands=[(1.72, 1.82, (.78, .24, .02)), (1.82, 1.93, (.55, .03, .025)), (3.06, 3.16, (.78, .24, .02))], seat=(.08, .16, .36), face=(.78, .24, .02)),
    'blue': dict(dot=None, door=None, bands=[(1.72, 1.82, (.02, .25, .48)), (1.82, 1.93, (.03, .45, .55)), (3.06, 3.16, (.02, .25, .48))], seat=(.20, .06, .10), face=(.02, .25, .48)),
    'yellow': dict(dot=None, door=(.80, .40, .008), bands=[(1.40, 3.16, (.80, .40, .008))], seat=(.42, .16, .06), face=(.80, .40, .008))}


def train(liv, kind='mid', spec=JR, dest=('各駅停車', '新宿・池袋方面')):
    """kind: lead=先頭車(前が +Y) / mid=中間 / panto=パンタグラフ付きの中間"""
    q = LIV[liv]; L, hw, H, fl = spec['L'], spec['hw'], spec['H'], spec['fl']; g = Geo(); k, dk, seam = black(), dark(), M('seam', (.006, .006, .007), .9); lead = kind == 'lead'; dc = spec['doors']; s = H / 3.62; IN = (.62, .62, .60)
    side = steel_side('steel_dots', q['dot'], dc) if q['dot'] else M('steel_plain', (.60, .61, .62), .33, .75, inner=IN); dm = M('tr_%s_door' % liv, q['door'], .35, .1, inner=IN) if q['door'] else M('steel_door', (.66, .67, .68), .28, .8, inner=IN); bands = [(a, b, M('tr_%s_%d' % (liv, i), c, .35, .1, inner=IN)) for i, (a, b, c) in enumerate(q['bands'])]
    gl = glass('glass_tr', (.55, .60, .58)); roof = M('tr_roof', (.105, .11, .115), .8, inner=(.75, .75, .73), dirt=.45); face = M('tr_%s_face' % liv, q['face'], .3, .1, coat=.6); mask = M('tr_mask', (.012, .013, .015), .08, coat=1.)
    Z = [z * s if z > 1.2 else z - 1.13 + fl for z in (.93, 1.01, 1.13, 1.40, 1.72, 1.82, 1.93, 2.40, 2.88, 2.98, 3.06, 3.16)]; X = [.945, .975, .993, 1., 1., 1., 1., .996, .984, .980, .975, .966]; zt = lambda a: a * s
    wins = []
    for a, b in zip(dc, dc[1:]): m = (a + b) / 2; w = (b - a) / 2 - .65 - .32; wins += [(m - w, m - .03), (m + .03, m + w)]
    e = L / 2 - dc[-1] - .65; wins += [(-L / 2 + .42, -L / 2 + e - .30)] + ([(L / 2 - e + .30, L / 2 - .42)] if not lead else [(L / 2 - .95, L / 2 - .45)])
    K = [-L / 2 + .02, L / 2 - .02] + [q_ for w in wins for q_ in w] + [c + o for c in dc for o in (-.65, -.56, -.09, 0, .09, .56, .65)]; Ys = sorted(set(round(v, 4) for v in K))
    for v in ([L / 2 - o for o in (.04, .07, .12, .19, .28)] + [-L / 2 + .05] if lead else [L / 2 - .05, -L / 2 + .05]) + list(np.arange(-L / 2 + .6, L / 2 - .5, .8)):
        if all(abs(v - x) > .015 for x in Ys): Ys.append(v)
    Ys = sorted(Ys)[::-1]; F = pch([(0, .90), (.02, .93), (.07, .965), (.15, .99), (.28, 1.), (99, 1.)]) if lead else pch([(0, .985), (.05, 1.), (99, 1.)]); dz = pch([(0, .10), (.02, .075), (.07, .035), (.15, .01), (.28, 0.), (99, 0.)]) if lead else (lambda d: 0.)
    def sec(y):
        d = L / 2 - y; w = hw * F(d) * (1 if y > 0 else pch([(0, .985), (.05, 1.), (99, 1.)])(y + L / 2)); c = dz(d); return [(w * x, z) for x, z in zip(X, Z)] + [(w * x, zt(z) - c * t) for x, z, t in ((.930, 3.28, .3), (.86, 3.38, .6), (.74, 3.47, .8), (.55, 3.555, 1), (.30, 3.605, 1), (0, 3.62, 1))]
    inr = lambda y, R: any(a < y < b for a, b in R); drs = [(c - .65, c + .65) for c in dc]; dg = [r for c in dc for r in ((c - .56, c - .09), (c + .09, c + .56))]
    def mf(j, i, sd):
        y = (Ys[j] + Ys[j + 1]) / 2
        if i >= len(Z) - 1: return roof
        z = (Z[i] + Z[i + 1]) / 2 / (s if Z[i] > 1.3 else 1)
        if inr(y, drs) and 1.13 < z + .001 < 2.98 and Z[i] >= fl - .001: return gl if 1.93 < z < 2.88 and inr(y, dg) else dm
        if 1.93 < z < 2.88:
            if lead and y > L / 2 - .28: return mask
            if inr(y, wins): return gl
        for a, b, m in bands:
            if a < z < b: return m
        return side
    def fc(x, z):
        z /= s; ax = abs(x) / hw
        if z < 1.05: return k
        if 1.72 < z < 3.24 and ax < .93: return mask
        return face if z < 1.93 else side
    fx = [-1, -.93, -.6, -.3, 0, .3, .6, .93, 1]; doors_ = lambda x, z: side; bv = shell(g, Ys, [sec(y) for y in Ys], mf, (fx, fc, .02) if lead else ([-1, 0, 1], doors_, 0.), ([-1, 0, 1], doors_, 0.), [((dm, gl), .0, 0., dm)][:0] + [((gl,), .020, -.010, k)])
    for c in dc:                                                                 # 扉の合わせ目・戸袋の縁・敷居・くつずり
        for way in 'sl':
            line(g, bv, way, [(c, fl), (c, zt(2.97))], .014, seam, .003, .12); [line(g, bv, way, [(c + o, fl - .02), (c + o, zt(2.99))], .022, seam, .003, .12) for o in (-.655, .655)]; line(g, bv, way, [(c - .66, zt(3.0)), (c + .66, zt(3.0))], .025, seam, .002, .5); line(g, bv, way, [(c - .68, fl - .03), (c + .68, fl - .03)], .035, alloy(), .012, .5)
    sg = 1 if liv != 'yellow' else -1
    for way, o in (('s', -1), ('l', 1)):                                         # 側面の行先表示・車側灯・車番
        y = dc[-2] + (dc[-1] - dc[-2]) / 2; P, _ = cast(bv, way, y, zt(3.02)); g.box((P.x, y, zt(3.02)), (.02, .85, .17), M('ledbase', (.012, .012, .012), .3), .004); g.text(dest[1], (P.x - o * .013, y, zt(3.02)), .108, led(), (0, -o, 0)); hit_box(g, bv, way, 0. if len(dc) == 4 else 2.6, zt(3.05), (.03, .05, .09), redlens(), .01, .006); P, _ = cast(bv, way, -dc[0] - 1.4, 1.30); g.text('10%02d' % (7 if lead else 23), (P.x - o * .004, -dc[0] - 1.4 * 1, 1.52), .11, k, (0, -o, 0))
    # 屋根: 冷房・配管・滑り止めの歩み板・継ぎ目・アンテナ
    ac, gr = M('trac', (.30, .31, .32), .55, .3, dirt=.5), M('acgrille', (.06, .06, .065), .7); W2 = 2.0 if spec is JR else 1.7
    if spec is JR: units = [(0., 4.6, .33)]
    else: units = [(-4.1, 2.3, .14), (4.1, 2.3, .14)]
    for y, l, h in units:
        z0 = H - .05; g.box((0, y, z0 + h / 2), (W2, l, h + .06), ac, .08); g.box((0, y, z0 + h + .034), (W2 - .30, l - .3, .012), M('trac2', (.40, .41, .42), .5, .3, dirt=.5), .004)
        for e in ((-1.55, -.55, .55, 1.55) if l > 3 else (-.55, .55)):
            g.lathe([(.37, 0), (.37, .035), (.33, .035), (.31, .012), (.08, .014), (.07, .03), (.001, .032)], (0, y + e, z0 + h + .036), [ac, ac, ac, gr, ac, ac], 22, 'z'); [g.rbox((0, y + e, z0 + h + .066), (.66, .014, .006), ac, 0, rz=a) for a in np.arange(0, math.pi, math.pi / 6)]
        for sx in (-1, 1): [g.box((sx * (W2 / 2 + .002), y + e, z0 + h * .62), (.012, .80, h * .42), gr, .002) for e in np.arange(-l / 2 + .55, l / 2 - .3, .95)]; g.box((sx * (W2 / 2 - .13), y, z0 + h + .036), (.10, l - .4, .02), gr, .003)
    for y in np.arange(-L / 2 + .5, L / 2 - .3, .95):
        if all(abs(y - u[0]) > u[1] / 2 + .05 for u in units): line(g, bv, 't', [(-hw * .80, y), (hw * .80, y)], .035, M('trroofrib', (.20, .205, .21), .7), .010, .3)
    for x, r in ((hw * .62, .028), (hw * .70, .018), (-hw * .66, .022)): zz = cast(bv, 't', x, 0.)[0].z + .035; ya = L / 2 - (.9 if lead else .2); g.tube([(x, ya, zz), (x, -L / 2 + .2, zz)], r, ac, 6); [g.box((x, y, zz - .02), (.09, .05, .05), gr, .006) for y in np.arange(-L / 2 + .8, ya, 1.9)]
    if lead: [g.pod([((0, L / 2 - 1.1 + .16, H + .01), .05, .02, 2), ((0, L / 2 - 1.1, H + .05), .09, .06, 2.4), ((0, L / 2 - 1.1 - .2, H + .02), .06, .03, 2)], ac, 10), g.tube([(.45, L / 2 - 1.6, H - .03), (.45, L / 2 - 1.75, H + .30)], .010, k, 5), g.box((-.4, L / 2 - 1.9, H + .02), (.30, .5, .10), ac, .03)]
    if kind == 'panto' and spec is JR: pantograph(g, 6.0, H)
    # 床下
    g.box((0, 0, fl - .10), (hw * 1.78, L - .1, .10), dk, .02); rr = random.Random(len(kind)); y = -spec['bog'] + 2.0; ub = [M('ub%d' % i, c, .6, .3) for i, c in enumerate(((.075, .08, .085), (.12, .125, .13), (.045, .045, .05)))]
    while y < spec['bog'] - 2.0:
        l = rr.uniform(.6, 1.8); m = ub[rr.randrange(3)]; h = rr.uniform(.42, .62)
        for sx in (-1, 1): l2 = l * rr.uniform(.7, 1.); g.box((sx * hw * .66, y + l / 2, fl - .16 - h / 2), (hw * .55, l2, h), m, .025); g.box((sx * hw * .945, y + l / 2, fl - .16 - h / 2), (.012, l2 * .72, h * .66), ub[1], .004); [g.box((sx * hw * .952, y + l / 2 + e * l2 * .3, fl - .18 - h * .25), (.02, .05, .03), k, .004) for e in (-1, 1)]
        y += l + .14
    [g.tube([(sx * hw * .30, -spec['bog'] + 1.6, fl - .22), (sx * hw * .30, spec['bog'] - 1.6, fl - .22)], .03, ub[1], 6) for sx in (-1, 1)]
    for yb in (-spec['bog'], spec['bog']):
        bf = M('bogie', (.09, .09, .095), .6, .3); g.box((0, yb, .52), (1.5, .45, .16), bf, .03)
        for sx in (-1, 1):
            x = sx * (spec['g'] + .30); g.box((x, yb, .60), (.16, spec['wb'] * 2 + .15, .15), bf, .04); g.lathe([(.001, .15), (.20, .15), (.25, .08), (.25, .02), (.20, -.05), (.001, -.05)][::-1], (x * .98, yb, .76), rubber(), 16, 'z'); g.tube([(x + sx * .10, yb - .22, .62), (x + sx * .10, yb + .30, .94)], .03, k, 6)
            for ya in (-1, 1): y = yb + ya * spec['wb']; g.box((x, y, spec['wr']), (.17, .30, .24), bf, .05); g.lathe([(.001, 0), (.10, 0), (.09, .03), (.001, .035)] if sx > 0 else [(.001, -.035), (.09, -.03), (.10, 0), (.001, 0)], (x + sx * .085, y, spec['wr']), ub[1], 12)
        for ya in (-1, 1):
            y = yb + ya * spec['wb']; r = spec['wr']; g.tube([(-.6, y, r), (.6, y, r)], .07, bf, 8, False)
            for sx in (-1, 1): e = sx * spec['g']; P = [(r * .40, .035), (r * .80, .02), (r * .88, .062), (r, .058), (r, -.05), (r * 1.03, -.068), (r * .86, -.07), (r * .3, -.03)]; T0 = g.T; g.T = Matrix.Translation((e, y, 0)) @ Matrix.Diagonal((sx, 1, 1, 1)); g.lathe(P[::-1], (0, 0, r * 1.03 + (.0 - r * .03)), M('trwheel', (.30, .28, .27), .35, .9), 24); g.T = T0
    # 連結部の幌・連結器
    for sy in ((-1,) if lead else (-1, 1)):
        for i in range(5): w = .80 if i % 2 else .86; y = sy * (L / 2 + .03 + i * .045); a = [(-w / 2, fl - .02), (w / 2, fl - .02), (w / 2, zt(3.05)), (-w / 2, zt(3.05))]; [g.box(((p[0] + n[0]) / 2, y, (p[1] + n[1]) / 2), (abs(n[0] - p[0]) + .09, .045, abs(n[1] - p[1]) + .09), M('horo', (.10, .10, .105), .8), .01) for p, n in zip(a, a[1:] + a[:1])]
        g.box((0, sy * (spec['P'] / 2 - .22), .88), (.28, .44, .24), dk, .04); [g.tube([(x, sy * (L / 2), .75), (x * .9, sy * (spec['P'] / 2 - .04), .55), (x * .9, sy * (spec['P'] / 2), .55)], .022, k, 6) for x in (-.5, -.4, .4, .5)]; line(g, bv, 'f' if sy > 0 else 'r', [(hw * .8, 1.2), (hw * .8, zt(3.2))], .03, alloy(), .03, .4)
    # 車内: 床・長いす・荷棚・つり革・つかまり棒・天井灯・妻の扉
    IL = lit('white', (.62, .62, .60)); g.box((0, 0, fl - .01), (hw * 1.9, L - .1, .03), lit('floor_tr', (.24, .24, .25)), 0); g.box((0, 0, zt(3.22)), (hw * 1.6, L - .15, .02), IL, 0); [g.box((x, 0, zt(3.19)), (.14, L - .9, .025), M('in_light', (.95, .96, 1.), .5, 0., .8, 5., (1., .97, .90)), 0) for x in (-.42, .42)]
    st = lit('seat_%s' % liv, q['seat'], .9, .14); po = M('in_steel', (.6, .61, .62), .25, .8, 0., .12); hg = lit('strap', (.70, .70, .68)); seg = [(a + .72, b - .72) for a, b in zip(dc, dc[1:])] + [(-L / 2 + .12, dc[0] - .72)] + ([(dc[-1] + .72, L / 2 - .12)] if not lead else [])
    for sx in (-1, 1):
        for a, b in seg:
            c, l = (a + b) / 2, b - a; g.box((sx * (hw - .33), c, fl + .40), (.46, l, .11), st, .03); g.box((sx * (hw - .13), c, fl + .64), (.09, l, .42), st, .025); g.box((sx * (hw - .28), c, fl + .20), (.30, l - .1, .30), IL, 0); g.box((sx * (hw - .27), c, zt(2.90)), (.34, l, .02), po, .004)
            for y in (a, b): g.box((sx * (hw - .34), y, fl + .82), (.50, .03, .82), IL, .01); g.tube([(sx * (hw - .58), y, fl), (sx * (hw - .62), y, zt(3.2))], .017, po, 6)
            for y in np.arange(a + .25, b - .1, .38): x = sx * (hw - .72); g.box((x, y, zt(2.90)), (.012, .03, .30), hg, 0); g.lathe([(.055, -.008), (.055, .008), (.040, .008), (.040, -.008)], (x, y, zt(2.70)), hg, 8, 'y')
        g.tube([(sx * (hw - .72), -L / 2 + .2, zt(3.04)), (sx * (hw - .72), L / 2 - (1.7 if lead else .2), zt(3.04))], .013, po, 6)
    for y in (-L / 2 + .08,) + ((L / 2 - 1.60,) if lead else (L / 2 - .08,)): [g.box((sx * hw * .68, y, fl + 1.0), (hw * .58, .03, 2.1), IL, 0) for sx in (-1, 1)]; g.box((0, y, zt(3.0)), (hw * 1.9, .03, .40), IL, 0); g.box((0, y, fl + .5), (hw * .8, .03, 1.0), IL, 0)
    if lead: head_face(g, bv, L, hw, s, fl, liv, dest)
    return g.mesh('veh_train_%s_%s' % (liv, kind), LIMIT['train'])


def head_face(g, bv, L, hw, s, fl, liv, dest):
    """先頭車の顔: 黒い窓まわり、上の行先表示、前照灯、ワイパー、排障器、連結器"""
    k, zt = black(), lambda z: z * s; Y = L / 2 + .02
    decal(g, bv, 'f', [(-hw * .80, zt(1.98)), (hw * .80, zt(1.98)), (hw * .80, zt(2.80)), (-hw * .80, zt(2.80))], M('tr_front', (.035, .042, .046), .04, coat=1.), .006, 12, 5, .06); line(g, bv, 'f', [(hw * .26, zt(1.98)), (hw * .26, zt(2.80))], .03, k, .010); line(g, bv, 'f', [(-hw * .26, zt(1.98)), (-hw * .26, zt(2.80))], .03, k, .010)
    g.box((0, Y + .004, zt(3.02)), (hw * 1.05, .014, .22), M('ledbase', (.012, .012, .012), .3), .004); g.text(dest[1], (0, Y + .014, zt(3.02)), .16, led(), (-1, 0, 0))
    for sx in (-1, 1):
        decal(g, bv, 'f', [(sx * hw * .60, zt(2.95)), (sx * hw * .80, zt(2.95)), (sx * hw * .80, zt(3.07)), (sx * hw * .60, zt(3.07))], M('headl_tr', (.92, .94, .96), .12, 0., .8, 30., (1., .96, .9), sample=True), .009, 4, 3, .4); decal(g, bv, 'f', [(sx * hw * .62, zt(1.80)), (sx * hw * .80, zt(1.80)), (sx * hw * .80, zt(1.87)), (sx * hw * .62, zt(1.87))], M('taill_tr', (.30, .01, .01), .2, 0., 0., 0., (1., .03, .02), sample=True), .009, 4, 2, .3)
        line(g, bv, 'f', [(sx * hw * .40, zt(1.96)), (sx * hw * .10, zt(2.45))], .022, k, .022); line(g, bv, 'f', [(sx * hw * .89, zt(1.2)), (sx * hw * .89, zt(1.7))], .03, alloy(), .035); g.box((sx * hw * .55, L / 2 - .12, .62), (.62, .06, .10), M('ub1', (.12, .125, .13), .6, .3), .02)
    [line(g, bv, 'f', [(-hw * (.90 - i * .02), z), (hw * (.90 - i * .02), z)], .03, M('tr_%s_line' % liv, tuple(c * .3 for c in LIV[liv]['face']), .4), .006) for i, z in enumerate((1.16, 1.24, 1.32))]
    sk = M('skirt', (.13, .135, .14), .5, .3); g.pod([((0, L / 2 - .75, .64), hw * .95, .33, 7), ((0, L / 2 - .32, .64), hw * .95, .33, 7), ((0, L / 2 - .12, .62), hw * .88, .30, 7), ((0, L / 2 - .05, .62), hw * .70, .27, 7)], sk, 24)
    g.box((0, L / 2 + .12, .88), (.26, .42, .22), dark(), .04); g.box((0, L / 2 + .33, .88), (.30, .05, .28), M('ub1', (.12, .125, .13), .6, .3), .03)
    g.box((0, L / 2 - 1.0, fl + .55), (hw * 1.7, .7, .75), M('dash', (.035, .035, .04), .7), .06)


def pantograph(g, y, H, top=5.10):
    """シングルアーム。すり板の高さ = 架線"""
    k, m, ins = black(), M('panto', (.30, .31, .32), .4, .7), M('insul', (.52, .20, .11), .3, coat=.5)
    for sx in (-1, 1):
        g.box((sx * .55, y, H + .20), (.06, 1.7, .06), m, .01)
        for e in (-.7, .7): g.lathe([(.05, -.05), (.05, .0), (.075, .02), (.05, .04), (.075, .06), (.05, .08), (.075, .10), (.05, .12), (.05, .17), (.001, .17)], (sx * .55, y + e, H), ins, 12, 'z')
    [g.box((0, y + e, H + .20), (1.1, .06, .06), m, .01) for e in (-.8, -.35, .8)]; a, b, c = (0, y - .35, H + .26), (0, y + .72, H + .72), (0, y - .10, top - .10)
    g.tube([a, b], .035, m, 8); [g.tube([(sx * .10, b[1], b[2]), (sx * .30, c[1], c[2])], .018, m, 6) for sx in (-1, 1)]; g.tube([(-.32, c[1], c[2]), (.32, c[1], c[2])], .018, m, 6); g.tube([(.08, y - .10, H + .26), (.08, y + .60, H + .62)], .012, m, 5); g.tube([(-.2, b[1], b[2]), (.2, b[1], b[2])], .025, m, 6)
    for e in (-.14, .14): g.tube([(-.90, c[1] + e, top - .19), (-.76, c[1] + e, top - .06), (-.60, c[1] + e, top - .02), (.60, c[1] + e, top - .02), (.76, c[1] + e, top - .06), (.90, c[1] + e, top - .19)], .014, k, 5); [g.tube([(sx * .32, c[1], c[2]), (sx * .32, c[1] + e, top - .03)], .010, m, 4) for sx in (-1, 1)]
    g.box((.45, y - 1.5, H + .12), (.45, .7, .28), M('trac', (.30, .31, .32), .55, .3, dirt=.5), .04); g.lathe([(.05, 0), (.08, .04), (.05, .08), (.08, .12), (.05, .16), (.08, .20), (.03, .26), (.001, .27)], (-.45, y - 1.4, H), ins, 12, 'z'); g.tube([(-.45, y - 1.4, H + .27), (-.55, y - .8, H + .24)], .012, k, 5); g.tube([(-.55, y + .8, H + .14), (-.55, y + 3., H + .10)], .02, k, 6)


# ---------------------------------------------------------------- 外から呼ぶ関数 1: 車
WHITE, BLACK, SILVER, GREY, NAVY = (.80, .80, .79), (.012, .012, .014), (.42, .43, .45), (.12, .125, .13), (.015, .035, .12)
COLS = {'white': (WHITE, 0.), 'black': (BLACK, .2), 'silver': (SILVER, .6), 'grey': (GREY, .5), 'navy': (NAVY, .3), 'red': ((.38, .012, .018), .2), 'beige': ((.52, .45, .33), .1), 'blue': ((.03, .16, .38), .3), 'mint': ((.33, .52, .47), .1)}
MIX = {  # 型ごとの色と出現の重み
    'sedan': dict(white=5, black=4, silver=4, navy=1), 'liftback': dict(white=5, black=3, silver=4, blue=1), 'hatch': dict(white=4, silver=3, black=2, red=1.5, blue=1), 'suv': dict(white=5, black=5, grey=2, navy=1), 'minivan': dict(white=6, black=6, silver=2),
    'kei': dict(white=5, black=2, silver=2, beige=1.5, mint=1), 'van': dict(white=7, silver=2), 'truck': dict(white=6, blue=1)}
SIZE = {'truck': (5.99, 1.88, 2.83), 'bus': (10.43, 2.485, 3.045), 'bicycle': (1.85, .58, 1.05), 'scooter': (1.675, .67, 1.035), 'motorcycle': (2.08, .745, 1.08)}


def check(me, L, W, H, cars=True, zmin=0.):
    """寸法±5%(幅はミラーを除いて別に測るので、ここではミラー分 +0.5 まで許す)、車輪が地面に着いているか"""
    lo, hi = bounds(me); s = hi - lo; assert abs(s[1] / L - 1) < .05, (me.name, '全長', s[1], L); assert abs(hi[2] / H - 1) < .05 or cars and 0 <= hi[2] - H < .2, (me.name, '全高', hi[2], H); assert abs(lo[2] - zmin) < .012, (me.name, '接地', lo[2])
    if cars: co = np.array([v.co for v in me.vertices]); b = co[(co[:, 2] < H * .28) & (co[:, 2] > H * .1)]; w = np.ptp(b[:, 0]); assert abs(w / W - 1) < .05, (me.name, '全幅', w, W)
    else: assert abs(s[0] / W - 1) < .06, (me.name, '全幅', s[0], W)
    for i in (0, 1): assert abs(lo[i] + hi[i]) < .35, (me.name, '中心', lo, hi)


def crew(me, p=None, L=0.):
    """座席の位置を Mesh に持たせる: [x, y, 座面の高さ] の並び。先頭が運転席(右)"""
    me['seats'] = [.72, 10.7 / 2 - 1.62, .985] + [q for d, xs, z in BUS_SEATS for x in xs for q in (x * .9, 10.7 / 2 - d, z + .065)] if p is None else [q for s, d in [(1, p['seats'][0]), (-1, p['seats'][0])] + [(s, d) for d in p['seats'][1:] for s in (1, -1)] for q in (s * p['W'] * .215, L / 2 - d, p['sz'] - .015)]


def load(night=False):
    global NIGHT
    NIGHT = night; MATS.clear(); out = dict(cars=[], parked={})
    for name, mix in MIX.items():
        base = None; tot = sum(mix.values()); kind = {'sedan': 9, 'liftback': 8, 'hatch': 11, 'suv': 10, 'minivan': 13, 'kei': 14, 'van': 9, 'truck': 8}[name]; L, W, H = SIZE['truck'] if name == 'truck' else (TYPES[name][k] for k in 'LWH')
        for c, w in mix.items():
            pm = paint(c, *COLS[c])
            if base is None: base = truck(pm) if name == 'truck' else car(name, pm); me = base; m0 = pm; check(me, L, W, H); crew(me, TYPES.get(name) or dict(seats=(1.10,), sz=1.05, W=1.695), L)
            else: me = recolor(base, base.name + '_' + c, {m0: pm})
            out['cars'].append((me, kind * w / tot, L))
    t = TYPES['taxi']; pm = paint('indigo', (.010, .014, .045), .2); a = car('taxi', pm, True); check(a, t['L'], t['W'], t['H']); crew(a, t, t['L']); out['taxi'] = [(a), recolor(a, 'veh_taxi_black', {pm: paint('black', *COLS['black'])}), recolor(a, 'veh_taxi_white', {pm: paint('white', *COLS['white'])})]
    out['bus'] = [bus('red', (.78, .78, .76), (.55, .03, .03), (.62, .08, .06), (.42, .03, .03)), bus('teal', (.72, .74, .70), (.02, .27, .30), (.85, .50, .05), (.60, .58, .50), ('谷21', '宮下坂上')), bus('blue', (.76, .78, .80), (.03, .12, .42), (.25, .55, .80), (.10, .26, .46), ('谷53', '桜橋車庫'))]
    for b in out['bus']: check(b, *SIZE['bus']); crew(b)
    out['parked'] = dict(bicycle=[bicycle((.45, .46, .48), 'silver'), bicycle((.02, .02, .025), 'black'), bicycle((.36, .02, .03), 'wine')], scooter=[scooter((.75, .75, .73), 'white'), scooter((.03, .10, .30), 'blue')], motorcycle=[motorcycle((.40, .01, .015), 'red'), motorcycle((.02, .02, .025), 'black')])
    for k, v in out['parked'].items(): [check(m, *SIZE[k], cars=False) for m in v]
    assert len(MIX) + 1 >= 8 and all(len(t) == 3 and isinstance(t[0], bpy.types.Mesh) and t[1] > 0 for t in out['cars']) and all(isinstance(m, bpy.types.Mesh) for k in ('taxi', 'bus') for m in out[k]) and set(out['parked']) == {'bicycle', 'scooter', 'motorcycle'}
    return out


def trains(night=False):
    """{'green': {'lead','tail','mid','panto'}, ...}。 lead=前照灯が点く先頭、tail=尾灯が点く最後尾(向きは同じく前が +Y。置くときに180度回す)"""
    global NIGHT
    if NIGHT != night: MATS.clear()
    NIGHT = night; out = {}
    for liv, spec, dest in (('green', JR, ('山手線', '新宿・池袋方面')), ('orange', JR, ('快速', '大宮方面')), ('blue', JR, ('普通', '新木場方面')), ('yellow', GINZA, ('普通', '浅草'))):
        t = out[liv] = {k: train(liv, k, spec, dest) for k in (('lead', 'mid', 'panto') if spec is JR else ('lead', 'mid'))}; t.setdefault('panto', t['mid']); t['tail'] = recolor(t['lead'], 'veh_train_%s_tail' % liv, {MATS['headl_tr']: headl_off(), MATS['taill_tr']: M('taill_on', (.45, .012, .012), .18, 0., 1.2, 16., (1., .03, .02), sample=True)})
        for k, me in t.items():
            lo, hi = bounds(me); co = np.array([v.co for v in me.vertices]); w = np.ptp(co[(co[:, 2] > 1.3) & (co[:, 2] < 1.8), 0]); assert abs(w / (spec['hw'] * 2) - 1) < .05, (me.name, '幅', w); assert abs((hi[1] - lo[1]) / spec['P'] - 1) < .05, (me.name, '長さ', lo, hi); assert abs(lo[2]) < .03, (me.name, '車輪', lo[2]); r = co[(abs(co[:, 1]) > spec['L'] / 2 - .8) & (abs(co[:, 0]) < .1) & (co[:, 2] < spec['H'] * 1.02), 2].max(); assert abs(r / spec['H'] - 1) < .05, (me.name, '屋根', r)
    return out


# ---------------------------------------------------------------- 外から呼ぶ関数 2: 線路
def ballast():
    if 'ballast' in MATS: return MATS['ballast']
    m, nt, out = bk.new_material('veh_ballast'); nb = bk.NB(nt); A = nb.m; b = bk.principled(nt, Roughness=.95); P = nb.node('ShaderNodeNewGeometry').outputs['Position']; x, _, _ = nb.sep(nb.node('ShaderNodeTexCoord').outputs['Object'])
    v = nb.node('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value = 16.; nt.links.new(P, v.inputs['Vector']); k = A('ADD', .45, A('MULTIPLY', nb.sep(v.outputs['Color'])[0], .75)); k = A('MULTIPLY', A('MULTIPLY', k, A('ADD', .75, A('MULTIPLY', nb.noise(P, .5, 4.), .5))), rl.lum(nb, 'asphalt', nb.vscale(P, .4)))
    c = nb.vmix(nb.rgb((.27, .245, .22)), nb.rgb((.20, .125, .080)), A('SUBTRACT', 1., nb.sstep(A('ABSOLUTE', x), .75, 1.35))); nt.links.new(nb.vscale(c, k), b.inputs['Base Color']); bp = nb.node('ShaderNodeBump'); bp.inputs['Strength'].default_value = .9; bp.inputs['Distance'].default_value = .05; nt.links.new(A('SUBTRACT', 1., v.outputs['Distance']), bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal']); nt.links.new(b.outputs[0], out.inputs[0]); MATS['ballast'] = m; return m


def track_panel(gauge, n=10, l=6., third=False):
    """まくらぎ10本ぶん(6m)の線路。原点=中心、z=0 が道床の上面、レール上面 z=0.18"""
    g = Geo(); rr = random.Random(5); con = M('sleeper', (.46, .45, .42), .9); rust, hd, fa = M('railside', (.17, .095, .06), .8, .2), M('railhead', (.55, .55, .55), .22, 1.), M('fastener', (.10, .09, .08), .7, .3); X = [-1.95, -1.55, -1.2, -.95, -.75, -.5, -.25, 0, .25, .5, .75, .95, 1.2, 1.55, 1.95]; ny = 25
    zf = lambda i, j: -.14 if abs(X[i]) > 1.9 else -.005 + rr.uniform(-.018, .018) * (0 < j < ny - 1); V = [(X[i], -l / 2 + l * j / (ny - 1), zf(i, j)) for j in range(ny) for i in range(len(X))]; q = len(X)
    g.add(V, [(j * q + i, j * q + i + 1, (j + 1) * q + i + 1, (j + 1) * q + i) for j in range(ny - 1) for i in range(q - 1)], ballast()); o = gauge
    for i in range(n):
        y = -l / 2 + (i + .5) * l / n; g.box((0, y, -.06), (2.0 if o < .7 else 2.4, .235, .185), con, .022)
        for sx in (-1, 1): g.box((sx * o, y, .036), (.19, .17, .014), fa, 0); [g.box((sx * o + e, y, .052), (.055, .11, .034), fa, .008) for e in (-.085, .085)]
    for sx in (-1, 1):                                                          # レールの断面(底・腹・頭)
        S = [(-.064, .043), (-.064, .054), (-.010, .066), (-.010, .143), (-.033, .152), (-.033, .173), (-.026, .180), (.026, .180), (.033, .173), (.033, .152), (.010, .143), (.010, .066), (.064, .054), (.064, .043)]
        g.add([(sx * o + x, y, z) for y in (-l / 2, l / 2) for x, z in S], [(k, k + 1, k + 15, k + 14)[::1] for k in range(13)], [hd if 5 <= k <= 7 else rust for k in range(13)])
    if third: g.box((o + .55, 0, .16), (.09, l, .09), hd, .01); g.box((o + .57, 0, .27), (.20, l, .02), M('third', (.60, .52, .30), .6), .005); [g.box((o + .60, y, .05), (.10, .10, .16), M('insul', (.52, .20, .11), .3, coat=.5), .015) for y in (-2.4, 0, 2.4)]
    return g.mesh('veh_track_%d' % round(gauge * 2000))


def chain(C, x, y):
    """(x,y) を端に持つ線路から、同じ名前の線路を前後につないだ折れ線"""
    R = [r for r in C['rails'] if r['k'] in ('rail', 'subway') and len(r['p']) > 1]; near = lambda a, b: math.dist(a, b) < .05; r0 = min(R, key=lambda r: min(math.dist(r['p'][0], (x, y)), math.dist(r['p'][-1], (x, y)))); used = [id(r0)]; P = [tuple(p) for p in r0['p']]
    for fwd in (True, False):
        while True:
            c = [r for r in R if id(r) not in used and r['n'] == r0['n'] and near(r['p'][0 if fwd else -1], P[-1 if fwd else 0])]
            if not c: break
            r = max(c, key=lambda r: len(r['p'])); used.append(id(r)); q = [tuple(p) for p in r['p']]; P = P + q[1:] if fwd else q[:-1] + P
    return np.array(P, float)


class Path:
    def __init__(s, P): s.P = P; s.c = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))]); s.L = s.c[-1]
    def at(s, d): return np.array([np.interp(d, s.c, s.P[:, 0]), np.interp(d, s.c, s.P[:, 1])])
    def dir(s, d): t = s.at(d + .5) - s.at(d - .5); return t / (np.hypot(*t) + 1e-9)
    def find(s, x, y): D = np.arange(0, s.L, .5); return float(D[np.argmin([math.dist(s.at(d), (x, y)) for d in D])])


def inside(poly, p):
    c = False
    for (a, b), (d, e) in zip(poly, poly[1:] + poly[:1]):
        if (b > p[1]) != (e > p[1]) and p[0] < (d - a) * (p[1] - b) / (e - b) + a: c = not c
    return c


def put(me, root, x, y, z, rot, sy=1.):
    o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); o.location = (x, y, z); o.rotation_euler = (0, 0, rot); o.scale = (1, sy, 1); o.parent = root; return o


def run(path, s0, set_, spec, order, root, z):
    """s0 = 最後尾の端。order は後ろから前へ。車は台車の2点を線路に載せて向きを決める"""
    for i, k in enumerate(order):
        c = s0 + (i + .5) * spec['P']; a, b = path.at(c - spec['bog']), path.at(c + spec['bog']); d = (b - a) / (math.dist(a, b) + 1e-9); assert math.dist(a, b) > spec['bog'] * 1.98, ('線路が足りない', k, c); m = (a + b) / 2
        put(set_[k], root, m[0], m[1], z, math.atan2(-d[0], d[1]) + (math.pi if k == 'tail' else 0))


def furniture():
    """ホームの備品"""
    g = Geo(); wd, st = M('bench', (.10, .22, .30), .5), steelm(); [seat(g, (i - 1.5) * .52, 0, .42, .46, wd, .40, .40, .16, False, .03) for i in range(4)]; g.box((0, 0, .33), (2.0, .07, .05), st, .01); [g.box((x, 0, .17), (.05, .36, .33), st, .01) for x in (-.8, .8)]; bench = g.mesh('veh_bench')
    v = []
    for nm, col in (('red', (.52, .02, .02)), ('white', (.75, .76, .77))):
        g = Geo(); b = M('vend_' + nm, col, .35, coat=.4); g.box((0, 0, .915), (1.0, .72, 1.83), b, .03); g.box((0, .355, 1.28), (.88, .03, .88), M('vend_lit', (.85, .88, .90), .3, 0., .5, 4., (.95, 1., 1.)), .01); rr = random.Random(3)
        for r in range(3):
            g.box((0, .385, .90 + r * .28), (.86, .04, .035), black(), .003)
            for c in range(9): m = M('can%d' % rr.randrange(6), [(.6, .05, .04), (.05, .2, .5), (.1, .4, .15), (.75, .6, .1), (.3, .15, .08), (.8, .8, .8)][rr.randrange(6)], .3); g.lathe([(.032, 0), (.034, .12), (.02, .16), (.001, .16)], (-.38 + c * .095, .392, .925 + r * .28), m, 8, 'z')
        g.box((0, .362, .30), (.70, .02, .22), black(), .01); g.box((.36, .365, .66), (.14, .02, .24), alloy(), .005); v.append(g.mesh('veh_vending_' + nm))
    g = Geo(); wb = M('sign_w', (.86, .86, .85), .4, 0., .25, 3.); t = M('sign_t', (.03, .03, .035), .5); g.box((0, 0, 0), (2.4, .16, .72), steelm(), .02)
    for s in (-1, 1):
        r = (-s, 0, 0); g.box((0, s * .082, 0), (2.30, .01, .62), wb, .003); g.box((0, s * .089, -.17), (2.30, .004, .11), M('sign_g', (.12, .42, .06), .4, 0., .2, 2.), 0); g.text('渋谷', (0, s * .090, .12), .30, t, r); g.text('しぶや  Shibuya', (0, s * .090, -.065), .085, t, r)
    [g.tube([(x, 0, .36), (x, 0, .9)], .02, steelm(), 6) for x in (-.9, .9)]; return bench, v, g.mesh('veh_ekimei')


def pf_top():
    """ホームの床: 街と同じ舗装(アセット庫 tex_concrete)を30cm角の目地で"""
    if 'pf_top' not in MATS: MATS['pf_top'] = rl.ground('veh_pf', 'concrete', (.50, .49, .46), .3, .82, (.30, .30, .008)); MATS['pf_top'].name = 'veh_pf_top'
    return MATS['pf_top']


def platform(g, A, B, z, root, ranges, FUR, step=4.):
    """線路 A・B の間の島式ホーム。z = レールの上面"""
    top = z + 1.10; bench, vend, sign = FUR; con, edge, yel, wh, rf, st = pf_top(), M('pf_edge', (.52, .51, .49), .8), M('pf_tact', (.72, .50, .04), .7), M('pf_line', (.80, .80, .78), .6), M('pf_roof', (.24, .25, .25), .6, .3, dirt=.5), steelm(); D = np.arange(ranges[0], ranges[1], step); S = []
    for d in D:
        a = A.at(d); t = A.dir(d); n = np.array([-t[1], t[0]]); e = np.arange(0, B.L, .5); Q = np.array([B.at(q) for q in e]) - a; i = int(np.argmin(np.hypot(*Q.T))); w = float(np.hypot(*Q[i])); n = Q[i] / w; S.append((a, t, n, w) if 6.2 < w < 22 else None)
    for i in range(len(S) - 1):
        if not S[i] or not S[i + 1]: continue
        (a, t, n, w), (a2, t2, n2, w2) = S[i], S[i + 1]; f = lambda o, o2, h: [(*(a + n * o), h), (*(a2 + n2 * o2), h)]; c = 1.56
        for m, l0, l1, h in ((edge, 0, .30, 0), (wh, .30, .38, .002), (con, .38, .85, 0), (yel, .85, 1.15, .004)):
            for side in (0, 1): g_ = lambda q: ((c + q, c + q) if not side else (w - c - q, w2 - c - q)); p = f(*g_(l0), top + h) + f(*g_(l1), top + h)[::-1]; F = (0, 1, 2, 3); nz = np.cross(np.subtract(p[1], p[0]), np.subtract(p[2], p[0]))[2]; g.add(p, [F if nz > 0 else F[::-1]], m)
        p = f(c + 1.15, c + 1.15, top) + f(w - c - 1.15, w2 - c - 1.15, top)[::-1]; nz = np.cross(np.subtract(p[1], p[0]), np.subtract(p[2], p[0]))[2]; g.add(p, [(0, 1, 2, 3) if nz > 0 else (3, 2, 1, 0)], con)
        for o, o2 in ((c, c), (w - c, w2 - c)): g.add(f(o, o2, top) + f(o, o2, top - .22)[::-1], [(0, 1, 2, 3)], edge)
        for o, o2 in ((c + .5, c + .5), (w - c - .5, w2 - c - .5)): g.add(f(o, o2, top) + f(o, o2, z - .3)[::-1], [(0, 1, 2, 3)], M('pf_under', (.10, .10, .10), .9))
        h0, h1 = top + 2.98, top + 2.78; r = lambda o, o2, h: f(o, o2, h)                                                   # 上屋: 中ほどが低いV字
        for (o, o2, h), (q, q2, h2) in (((c + .15, c + .15, h0), (w / 2, w2 / 2, h1)), ((w / 2, w2 / 2, h1), (w - c - .15, w2 - c - .15, h0))): [g.add(r(o, o2, h + k) + r(q, q2, h2 + k)[::-1], [(0, 1, 2, 3)], rf) for k in (0, .09)]
        for o, o2 in ((c + .15, c + .15), (w - c - .15, w2 - c - .15)): g.add(r(o, o2, h0 + .12) + r(o, o2, h0 - .16)[::-1], [(0, 1, 2, 3)], edge)
        for o, q, h, h2 in ((c + .15, w / 2, h0, h1), (w / 2, w - c - .15, h1, h0)): g.tube([(*(a + n * o), h + .10), (*(a + n * q), h2 + .10)], .035, rf, 4)      # 屋根板の継ぎ目
        mid = a + n * w / 2; rot = math.atan2(-t[0], t[1]); lp = M('pf_light', (.9, .92, .95), .4, 0., .8, 7., (1., .97, .92))
        for o in (.30, .70): m = a + n * (c + (w - 2 * c) * o) + t * 2; g.rbox((*m, h1 - .06), (.10, 1.5, .06), lp, .01, rz=rot)
        if i % 2 == 0: g.tube([(*mid, top), (*mid, h1)], .09, st, 10); g.rbox((*mid, h1 - .10), (w - 3.6, .14, .18), st, .02, rz=rot)
        x = lambda q: mid + t * q; k = i % 12
        if k == 3: put(bench, root, *x(2), top, rot + math.pi / 2)
        elif k == 6: put(vend[(i // 12) % 2], root, *x(2), top, rot); put(vend[(i // 12 + 1) % 2], root, *(x(2) + t * 1.0 * 0 + n * 1.05), top, rot)
        elif k == 9: put(sign, root, *x(2), top + 2.30 - .1, rot + math.pi / 2)


def gantry(g, c, t, off, H, i):
    """門型の架線柱1本。c=基準の線路上の点、t=線路の向き、off=各線路の横位置、H=道床の上面"""
    n = np.array([-t[1], t[0]]); rt = H + .18; st, ins = steelm(), M('insul', (.52, .20, .11), .3, coat=.5)
    lo, hi = off[0] - 2.95, off[-1] + 2.95; W = lambda o, h, e=0.: (*(c + n * o + t * e), h); zb = rt + 6.35
    for o in (lo, hi):                                                      # 柱: 山形鋼を組んだ格子柱
        for ex in (-.16, .16): [g.tube([W(o + ex, H - .2, ey), W(o + ex, zb + .75, ey)], .032, st, 4) for ey in (-.16, .16)]
        for j in range(12): h0, h1 = H + j * .62, H + (j + 1) * .62; e_ = .16 if j % 2 else -.16; [g.tube([W(o + sx * .16, h0, e_), W(o + sx * .16, h1, -e_)], .014, st, 3, False) for sx in (-1, 1)]; [g.tube([W(o + e_, h0, sy * .16), W(o - e_, h1, sy * .16)], .014, st, 3, False) for sy in (-1, 1)]
        g.rbox(W(o, H - .05), (.75, .75, .35), M('pf_edge', (.52, .51, .49), .8), .04, rz=math.atan2(t[1], t[0]))
    for h in (zb, zb + .60): [g.tube([W(lo, h, ey), W(hi, h, ey)], .036, st, 4) for ey in (-.22, .22)]
    N = max(3, int((hi - lo) / .85)); X = np.linspace(lo, hi, N + 1)                                                        # 梁: 三角に組んだトラス
    for j in range(N):
        for ey in (-.22, .22): g.tube([W(X[j], zb if j % 2 else zb + .6, ey), W(X[j + 1], zb + .6 if j % 2 else zb, ey)], .018, st, 4, False)
        for h in (zb, zb + .6): g.tube([W(X[j], h, -.22 if j % 2 else .22), W(X[j + 1], h, .22 if j % 2 else -.22)], .014, st, 3, False)
    for o in off:
        zig = .20 if i % 2 else -.20; g.tube([W(o - .9, zb), W(o - .9, zb - 1.05)], .028, st, 6); g.tube([W(o - .9, zb - .95), W(o - .62, zb - .95)], .02, st, 6)
        for k in range(3): v = c + n * (o - .60 + k * .09); g.lathe([(.02, -.045), (.075, -.02), (.075, .0), (.02, .045)], (*v, zb - .95), ins, 10, 'z')
        g.tube([W(o - .36, zb - .95), W(o + .1, zb - 1.18)], .016, st, 5); g.tube([W(o, zb), W(o, zb - .10)], .02, st, 6); [g.lathe([(.02, .0), (.085, .02), (.085, .04), (.02, .06)], W(o, zb - .10 - k * .07), ins, 10, 'z') for k in (1, 2, 3)]
    for o in (lo + .5, hi - .5): g.tube([W(o, zb + .60, -.22), W(o, zb + .60, .22)], .03, st, 4); g.tube([W(o, zb + .60), W(o, zb + .95)], .018, st, 6); [g.lathe([(.02, .0), (.07, .02), (.07, .04), (.02, .06)], W(o, zb + .66 + k * .08), ins, 10, 'z') for k in range(3)]
    return lo, hi, zb


def rails(C, root, night, helpers):
    """線路・高架・架線・ホーム・電車。線路の配置と高さ(JR 5.6、地下鉄 12)、高架下の柱は元のまま。
    helpers に要るもの: ck(resample)、ribbon、box、CONC、mat"""
    ck, ribbon, box, mat = helpers.ck, helpers.ribbon, helpers.box, helpers.mat; T = trains(night); cc = helpers.CONC(); bal = ballast(); far_bal, far_st = mat('ballast', (.20, .17, .145), .95), mat('rail', (.35, .30, .27), .35, .9); H = 5.6; NEAR = 350.
    pan = {'rail': track_panel(.5665), 'subway': track_panel(.7505, third=True)}; tracks = []; blds = [b['p'] for b in C['buildings'] if b['h'] > 6.5 and math.hypot(*np.mean(b['p'], 0)) < 520]; mid_ = lambda p: any(inside(b, p) for b in blds)
    for r in C['rails']:
        P = r['p']
        if len(P) < 2 or r['k'] == 'platform' or '井の頭' in r['n']: continue
        S = ck.resample(P, 6.)
        if len(S) < 2 or np.hypot(*S.T).min() > 950: continue
        sub = r['k'] == 'subway'; z = 12. if sub else H
        if sub and S[:, 0].min() < -140: continue
        tracks.append((sub, S)); over = lambda q: -22 < q[1] < 13 or 200 < q[1] < 222 or -290 < q[1] < -205 or sub      # 下を道路が通る所は桁だけ
        lift = -.004 * (len(tracks) % 8); kind = lambda i: (bool(np.hypot(*(S[i] + S[i + 1])) / 2 < NEAR), bool(over((S[i] + S[i + 1]) / 2))); i = 0
        while i < len(S) - 1:
            j = i + 1
            while j < len(S) - 1 and kind(j) == kind(i): j += 1
            near, ov = kind(i); ribbon(bal if near else far_bal, S[i:j + 1], 6.6 if not sub else 4.4, z - 1.3 if ov else 0, z - (.13 if near else 0) + lift, side=cc)
            for a, b in zip(S[i:j], S[i + 1:j + 1]):
                m, d = (a + b) / 2, b - a
                if near: put(pan[r['k']], root, m[0], m[1], z, math.atan2(-d[0], d[1]), float(np.hypot(*d)) / 6.)
            if not near: [ribbon(far_st, S[i:j + 1], .09, z + .02, z + .18, off=o) for o in (-.534, .534)]
            i = j
        if sub:
            for k in range(0, len(S), 4): box(cc, S[k], (1, 0), 1.6, 1.6, 0, z - 1.3)
    # 高架の縁: 隣に線路のない側だけに壁。線路どうしのすき間は床でふさぐ
    A = {s: np.vstack([S for q, S in tracks if q == s]) for s in (True, False)}; hr = steelm(); g = Geo()
    for sub, S in tracks:
        z, w = (12., 2.2) if sub else (H, 3.3)
        for a, b in zip(S, S[1:]):
            m = (a + b) / 2; d = b - a; l = float(np.hypot(*d))
            if np.hypot(*m) > NEAR or l < 1: continue
            t = d / l; n = np.array([-t[1], t[0]]); Q = A[sub] - m; al, la = Q @ t, Q @ n
            for s in (-1, 1):
                k = (abs(al) < 5) & (la * s > 1.2) & (la * s < 14); gap = float((la[k] * s).min()) if k.any() else 99.
                if gap > 13.9: o = s * (w - .10); ribbon(cc, [a + n * o, b + n * o], .18, z - .2, z + .95); g.tube([(*(a + n * o), z + 1.25), (*(b + n * o), z + 1.25)], .025, hr, 5, False); g.tube([(*(m + n * o), z + .9), (*(m + n * o), z + 1.27)], .025, hr, 5); ribbon(M('trough', (.42, .42, .40), .85), [a + n * (o - s * .45), b + n * (o - s * .45)], .34, z - .2, z + .04)
                elif gap > 2 * w - .1 and (n * s)[int(sub)] > 0: ribbon(cc, [a + n * s * gap / 2, b + n * s * gap / 2], gap - 2 * w + .3, z - .75, z - .17)
    # 架線: 基準の線路に直角な門型の柱(45m おき)、線路ごとに吊架線・トロリ線・碍子
    Y1, Y2, F1, F2 = (Path(chain(C, x, y)) for x, y in ((54.69, 11.23), (63., 12.), (69., 12.), (75., 12.))); s1 = Y1.find(54.69, 11.23); J = [S for q, S in tracks if not q]; seg = [(a, b) for S in J for a, b in zip(S, S[1:])]; rt = H + .18; prev = None; wire = M('wire', (.10, .085, .07), .5, .6)
    for i, s in enumerate(np.arange(max(6, s1 - 330), min(Y1.L - 6, s1 + 345), 45.)):
        c, t = Y1.at(s), Y1.dir(s); n = np.array([-t[1], t[0]]); off = []
        for a, b in seg:
            u, v = (a - c) @ t, (b - c) @ t
            if (u <= 0) != (v <= 0): f = u / (u - v); o = float((a + (b - a) * f - c) @ n); abs(o) < 45 and off.append(o)
        off = sorted(off); off = [o for k, o in enumerate(off) if k == 0 or o - off[k - 1] > 1.5]
        if not off or mid_(c) or any(mid_(c + n * o) for o in off): prev = None; continue
        lo, hi, zb = gantry(g, c, t, off, H, i)
        fd = [c + n * (lo + .5), c + n * (hi - .5)]; now = [(o, c + n * o, c + n * (o + (.20 if i % 2 else -.20))) for o in off]
        if prev:
            for o, p, w in now:
                q = min(prev, key=lambda v: abs(v[0] - o))
                if abs(q[0] - o) > 4: continue
                U = np.linspace(0, 1, 10); ms = lambda u: rt + 6.02 - .75 * 4 * u * (1 - u); g.tube([(*(q[1] + (p - q[1]) * u), ms(u)) for u in U], .013, wire, 4, False); g.tube([(*q[2], rt + 5.115), (*w, rt + 5.115)], .011, wire, 4, False)
                for u in U[1:-1]: g.tube([(*(q[1] + (p - q[1]) * u), ms(u)), (*(q[2] + (w - q[2]) * u), rt + 5.115)], .005, wire, 3, False)
            for q, e in zip(pf, fd): g.tube([(*(q + (e - q) * u), zb + .95 - .7 * 4 * u * (1 - u)) for u in np.linspace(0, 1, 9)], .012, wire, 4, False)
        prev, pf = now, fd
    # ホーム(線路の間が 6.2m 以上ある所だけ)
    FUR = furniture(); a0, a1 = Y1.find(94., -164.), Y1.find(55.5, 9.); platform(g, Y1, Y2, rt, root, (a0 - 30, a1), FUR); platform(g, F1, F2, rt, root, sorted((F1.find(98, -127), F1.find(71, -10))), FUR)
    # 電車: 山手線11両、隣の線に2編成、銀座線6両
    run(Y1, s1 + 26, T['green'], JR, ['tail', 'mid', 'panto', 'mid', 'mid', 'panto', 'mid', 'mid', 'panto', 'mid', 'lead'], root, rt)
    run(F1, F1.find(72., 95.), T['orange'], JR, ['tail', 'mid', 'panto', 'mid', 'mid', 'mid', 'panto', 'mid', 'mid', 'lead'], root, rt); s = F2.find(82., 235.); run(F2, max(0, s - 200) if s > 210 else s, T['blue'], JR, ['tail', 'panto', 'mid', 'mid', 'panto', 'mid', 'lead'], root, rt)
    G = Path(chain(C, *next(r['p'][0] for r in C['rails'] if r['k'] == 'subway' and '銀座' in r['n']))); run(G, max(2., G.find(20., -88.)), T['yellow'], GINZA, ['tail', 'mid', 'mid', 'mid', 'mid', 'lead'], root, 12.18)
    o = bpy.data.objects.new('veh_railside_all', g.mesh('veh_railside_all')); bpy.context.scene.collection.objects.link(o); o.parent = root
    return dict(trains=T, faces=len(g.F))
