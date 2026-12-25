"""歩く人 30種類(男15・女15)。people/people.npz(形・骨の重み・色)を読み、ポーズを付けた Mesh を返す。
形を作り直す時: python people/cast.py(素の Python + numpy + scipy。Blender 不要)
自己検査:       blender --background --factory-startup --python people.py
"""
import math, os, json, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, 'people')
N = 24                                                                        # 歩き1周期のコマ数(24fps)
SIDE = ['sh', 'uarm', 'elb', 'farm', 'hand', 'f1', 'f2', 'th', 'thigh', 'knee', 'shin', 'foot', 'toe']   # sh・elb・knee は半分だけ回る補助(関節がつぶれない)
BONES = ['pelvis', 'spine', 'chest', 'neck', 'head'] + [b + s for s in 'RL' for b in SIDE] + ['phone', 'bag']
B = {b: i for i, b in enumerate(BONES)}
STANCE, FLAT0, FLAT1 = .60, .09, .36                                          # 接地している割合 / 足裏が全部着いている区間


# ---------------------------------------------------------------- 回転
def Rx(a): c, s = math.cos(a), math.sin(a); return np.array(((1, 0, 0), (0, c, -s), (0, s, c)))
def Ry(a): c, s = math.cos(a), math.sin(a); return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))
def Rz(a): c, s = math.cos(a), math.sin(a); return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))
def unit(v): v = np.asarray(v, float); return v / max(np.linalg.norm(v), 1e-9)


def axang(ax, a):
    x, y, z = unit(ax); K = np.array(((0, -z, y), (z, 0, -x), (-y, x, 0))); return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def between(a, b):
    a, b = unit(a), unit(b); c = np.cross(a, b); s = np.linalg.norm(c); return np.eye(3) if s < 1e-8 else axang(c, math.atan2(s, a @ b))


def half(A, C):
    D = A.T @ C; a = math.acos(max(-1., min(1., (np.trace(D) - 1) / 2)))
    return A if a < 1e-5 else A @ axang((D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]), a / 2)


def basis(F, Nn):
    F = unit(F); Nn = unit(Nn - F * (Nn @ F)); return np.stack((F, Nn, np.cross(F, Nn)), 1)


# ---------------------------------------------------------------- 歩き
def smooth(a, b, x): t = min(1., max(0., (x - a) / (b - a))); return t * t * (3 - 2 * t)


def hermite(p0, v0, p1, v1, t):
    return (2 * t ** 3 - 3 * t * t + 1) * p0 + (t ** 3 - 2 * t * t + t) * v0 + (3 * t * t - 2 * t ** 3) * p1 + (t ** 3 - t * t) * v1


def foot_track(p, g):
    """位相 p(0=かかと接地)の足首の位置(y, z)・足の傾き・つま先の傾き。接地中は接地点が S/周期 で後ろへ流れるだけ(滑らない)"""
    S, az = g['stride'], g['ank']; hl, bl, tl = g['heel'], g['ball'], g['toe']; k = g.get('lift', 1.)
    front = .27 * S; HS, TO = .33 * k, -.80 * k                                # 接地時のつま先上げ、離れる時のかかと上げ
    def pose(q, a):                                                           # a>0: つま先上げ(かかとが支点) / a<0: かかと上げ(母趾球が支点)
        piv = -hl if a > 0 else bl; c, s = math.cos(a), math.sin(a); return front - S * q + piv + (-piv * c - az * s), -piv * s + az * c
    def pit(q): return HS * (1 - smooth(0, FLAT0, q)) if q < FLAT0 else 0. if q < FLAT1 else TO * smooth(FLAT1, STANCE + .10, q) / smooth(FLAT1, STANCE + .10, STANCE) if q > FLAT1 else 0.
    if p <= STANCE: a = pit(p); y, z = pose(p, a); return y, z, a, max(a, 0.)
    d = 1 - STANCE; t = (p - STANCE) / d; e = 1e-3
    A, A_ = np.array(pose(STANCE, TO)), np.array(pose(STANCE - e, pit(STANCE - e))); C, C_ = np.array(pose(0, HS)), np.array(pose(e, pit(e)))
    y, z = hermite(A, (A - A_) / e * d, C, (C_ - C) / e * d, t)
    a = TO * 1.12 * (1 - smooth(.05, .62, t)) + HS * smooth(.42, .97, t) if t > .08 else TO * (1 + .12 * t / .08)
    c, s = math.cos(a), math.sin(a); toe = a * smooth(.0, .35, t); b_ = z + bl * s - az * c; low = min(z - hl * s - az * c, b_, b_ + (tl - bl) * math.sin(toe))
    z += max(0., .016 * math.sin(math.pi * t) - low); return y, z, a, toe


def leg(R, P, J, s, A, pitch, toe, yaw=0.):
    h, k, a = J[B['thigh' + s]], J[B['shin' + s]], J[B['foot' + s]]; H = P[0] + R[0] @ (h - J[0]); l1, l2 = np.linalg.norm(k - h), np.linalg.norm(a - k)
    d = A - H; D = min(np.linalg.norm(d), (l1 + l2) * .9995); d = unit(d); f = np.array((math.sin(yaw), math.cos(yaw), 0.)); f = unit(f - d * (f @ d)); c = (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D)
    K = H + d * l1 * c + f * l1 * math.sqrt(max(0., 1 - c * c)); T = Rz(-yaw)
    R[B['thigh' + s]] = between(k - h, K - H) @ T; P[B['thigh' + s]] = H; R[B['shin' + s]] = between(a - k, A - K) @ T; P[B['shin' + s]] = K; R[B['knee' + s]] = half(R[B['thigh' + s]], R[B['shin' + s]]); P[B['knee' + s]] = K
    R[B['foot' + s]] = T @ Rx(pitch); P[B['foot' + s]] = H + d * D; i = B['toe' + s]; P[i] = P[B['foot' + s]] + R[B['foot' + s]] @ (J[i] - a); R[i] = T @ Rx(toe)


def arm(R, P, J, s, mode, sw, g):
    """sw = 腕の振り(-1 後ろ 〜 1 前)"""
    sx = 1 if s == 'R' else -1; C = R[2]; i = lambda b: B[b + s]; S, E, W = J[i('uarm')], J[i('farm')], J[i('hand')]; Sp = P[2] + C @ (S - J[2]); curl = (.30, .35, .12); l1, l2 = np.linalg.norm(E - S), np.linalg.norm(W - E)
    if mode in ('swing', 'hold'):
        k = 1. if mode == 'swing' else .35; a = (.04 + .36 * sw * g.get('arm', 1.)) * k; e = .16 + .17 * (1 + sw) * k * g.get('arm', 1.)
        U = C @ Rx(a) @ Ry(-sx * .02); F = U @ Rx(e); H = F @ Ry(sx * .06)
        if mode == 'hold': curl = (1.25, 1.35, .5)
    else:
        X = lambda x, y, z: J[2] + C.T @ (P[0] + (sx * x, y, z) - P[2])                # 腰からの位置(座席)
        T, Fd, Nn, pole = {'wheel': (X(.165, .45, .33), (-sx * .25, .75, .6), (-sx * .9, .35, 0), (sx * .8, -.3, -1)), 'lap': (X(.10, .27, .13), (-sx * .45, .85, -.15), (0, 0, -1), (sx * .15, -1, -.35)), 'pocket': (np.array(g['pk']) * (sx, 1, 1), (-sx * .30, .1, -.95), (-sx, 0, 0), (sx * .75, -1, 0)),
                           'phone': (np.array((sx * .085, .275, g['chest'] - .035)), (-sx * .22, .50, .84), (-sx * .18, -.86, .48), (sx * .55, -.35, -1)),
                           'strap': (np.array((sx * .145, .155, g['chest'] + .02)), (-sx * .45, -.25, .85), (-sx * .3, -1, 0), (sx * .8, -.1, -1)),
                           'front': (np.array((sx * .075, .20, g['chest'] - .235)), (-sx * .9, .15, -.25), (-sx * .1, -1, 0), (sx * .8, -.6, -.2))}[mode]
        t = P[2] + C @ (T - J[2]) + (0, .006 * sw, 0); d = t - Sp; D = min(np.linalg.norm(d), (l1 + l2) * .998); d = unit(d); f = C @ unit(pole); f = unit(f - d * (f @ d)); c = (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D)
        K = Sp + d * l1 * c + f * l1 * math.sqrt(max(0., 1 - c * c)); U = C @ between(E - S, C.T @ (K - Sp)); F = U @ between(W - E, U.T @ (Sp + d * D - K)); H = C @ basis(np.array(Fd, float), np.array(Nn, float)) @ basis(np.array((0, 0, -1.)), np.array((-sx, 0., 0.))).T
        curl = {'pocket': (0, 0, 0), 'phone': (.55, .75, .55), 'strap': (1.1, 1.3, .6), 'front': (.6, .6, .3), 'wheel': (.9, 1., .4), 'lap': (.35, .4, .2)}[mode]
    Ep = Sp + U @ (E - S); Wp = Ep + F @ (W - E)
    for b, r, q in (('sh', half(C, U), Sp), ('uarm', U, Sp), ('elb', half(U, F), Ep), ('farm', F, Ep), ('hand', H, Wp)): R[i(b)] = r; P[i(b)] = q
    if mode == 'pocket':                                                       # 手はポケットの中(見えないので縮めて服の内側へ)
        for b in ('hand', 'f1', 'f2', 'th'): R[i(b)] = np.zeros((3, 3)); P[i(b)] = Wp + C @ np.array((-sx * .03, -.045, -.03))
        return
    for b, par, a in (('f1', 'hand', curl[0]), ('f2', 'f1', curl[1]), ('th', 'hand', curl[2])): q = i(b); w = i(par); P[q] = P[w] + R[w] @ (J[q] - J[w]); R[q] = R[w] @ (Ry(sx * a) if b != 'th' else Rx(-a) @ Ry(sx * a * .6))


def pose(J, g, kind, p=0.):
    """骨ごとの回転 R と平行移動 T(v' = R v + T)。kind = walk / stand / phone"""
    n = len(BONES); R = np.tile(np.eye(3), (n, 1, 1)); P = J.copy(); tau = math.tau; w = kind == 'walk'; c = math.cos(tau * p) if w else 0.; m = math.cos(tau * (p - .30)) if w else 0.; el = g.get('stoop', 0.)
    arms = list(g['arms']) if w else list(g['stand_arms']); head = -.03 - .4 * el
    if kind == 'phone': arms[g.get('ph', 0)] = 'phone'; head = -.40
    if w and 'phone' in arms: head = -.34
    if w:
        ft = [foot_track((p + o) % 1., g) for o in (0., .5)]; P[0] = J[0] + (.016 * m, 0, g['bob0'] - g['bob'] * math.cos(2 * tau * (p - .05)))
        R[0] = Rz(.11 * c) @ Ry(-.045 * m) @ Rx(-.02); lean = -.045 - el * .55
    else: P[0] = J[0] + (g.get('hipx', .02), 0, -.005); R[0] = Rz(.05) @ Ry(-.05); lean = .01 - el * .55
    R[1] = Rz(-.02 * c) @ Rx(lean * .6); R[2] = Rz(-.10 * c if w else -.03) @ Ry(.02 * m if w else .02) @ Rx(lean - el * .45); R[3] = Rz(-.03 * c) @ Rx(lean * .5 + head * .45); R[4] = Rz(.0 if w else g.get('look', .15) * (kind != 'phone')) @ Rx(head)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 4)): P[b] = P[a] + R[a] @ (J[b] - J[a])
    for q, s in enumerate('RL'):
        A = J[B['foot' + s]].copy()
        if w: y, z, pit, toe = ft[q]; A = np.array((A[0] * .80, y, z)); leg(R, P, J, s, A, pit, toe)
        else: A[1] += (.015, -.03)[q]; A[0] += (0., -.015)[q]; leg(R, P, J, s, A, 0., 0., (.10, -.16)[q])
        arm(R, P, J, s, arms[q], (-c, c)[q] if w else 0., g)
    s = 'RL'[g.get('ph', 0)]; i, h = B['phone'], B['hand' + s]; P[i] = P[h] + R[h] @ (J[i] - J[h]); R[i] = R[h] if arms[g.get('ph', 0)] == 'phone' else np.zeros((3, 3))
    i = B['bag']; h = g.get('bag', 'chest'); h = B[h]; P[i] = P[h] + R[h] @ (J[i] - J[h]); R[i] = Rx(.07 * math.sin(tau * p)) if w else np.eye(3)
    if h == 2: R[i] = half(R[2], R[i])
    return R, P - np.einsum('nij,nj->ni', R, J), P


def seated(J, g, kind):
    """座席に座る。kind = drive(ハンドルを握る) / ride(車の同乗者) / sit(バスの座席)。原点は座面の上、前が +Y"""
    n = len(BONES); R = np.tile(np.eye(3), (n, 1, 1)); P = J.copy(); P[0] = (0, .02, .105)
    for i, a in enumerate((.10, .16, .16, .06, -.02)): R[i] = Rx(a)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 4)): P[b] = P[a] + R[a] @ (J[b] - J[a])
    for q, s in enumerate('RL'):
        sx = 1 - 2 * q; hip = P[0] + R[0] @ (J[B['thigh' + s]] - J[0]); leg(R, P, J, s, hip + ((sx * .02, .40, -.40) if kind == 'sit' else (sx * .03, .62, -.21)), 0. if kind == 'sit' else .35, 0. if kind == 'sit' else .35); arm(R, P, J, s, 'wheel' if kind == 'drive' else 'lap', 0., g)
    for b in ('phone', 'bag'): R[B[b]] = 0; P[B[b]] = P[2]                                      # かばんは持たせない(背もたれに埋まる)
    return R, P - np.einsum('nij,nj->ni', R, J), P


def fit_gait(J, g):
    """脚が伸びきらない腰の高さと上下動を決める"""
    L = np.linalg.norm(J[B['shinR']] - J[B['thighR']]) + np.linalg.norm(J[B['footR']] - J[B['shinR']]); hz = J[B['thighR']][2]; g['bob'] = .017 * g['stride'] / 1.25
    lim = min(foot_track(p, g)[1] + math.sqrt((.997 * L) ** 2 - foot_track(p, g)[0] ** 2) + g['bob'] * math.cos(2 * math.tau * (p - .05)) for p in np.linspace(0, STANCE, 60)); g['bob0'] = lim - hz - .002


def skin(d, R, T, P):
    """重み付き変形 + コート・スカートの裾を脚の外へ押し出す"""
    V = np.zeros_like(d['v']); W, I = d['w'], d['i']
    for k in range(W.shape[1]): q = I[:, k]; V += W[:, k, None] * (np.einsum('nij,nj->ni', R[q], d['v']) + T[q])
    c = d['c']; k = np.nonzero(c > 0)[0]
    if len(k):
        v = V[k]; o = P[0][:2]; dv = v[:, :2] - o; r = np.linalg.norm(dv, axis=1) + 1e-6; u = dv / r[:, None]; q = r.copy(); rl = d['legr']
        for s in 'RL':
            H, K, A = P[B['thigh' + s]], P[B['shin' + s]], P[B['foot' + s]]; up = v[:, 2] > K[2]; t1 = np.clip((H[2] - v[:, 2]) / max(H[2] - K[2], .05), 0, 1); t2 = np.clip((K[2] - v[:, 2]) / max(K[2] - A[2], .05), 0, 1)
            L = np.where(up[:, None], H + (K - H) * t1[:, None], K + (A - K) * t2[:, None])[:, :2] - o; tl = np.where(up, np.linalg.norm(K - H) / max(H[2] - K[2], .05), min(1.5, np.linalg.norm(A - K) / max(K[2] - A[2], .05))); rr = np.where(up, rl[0] + (rl[1] - rl[0]) * t1, rl[1] + (rl[2] - rl[1]) * t2) * tl + .014 + d['y'][k]   # tl: 傾いた脚の水平断面は太い
            dot = (u * L).sum(1); perp = np.abs(u[:, 0] * L[:, 1] - u[:, 1] * L[:, 0]); h = dot + rr * np.exp(-.42 * (perp / rr) ** 2); q = np.maximum(q, h) + .012 * np.exp(-((q - h) / .02) ** 2)
        V[k, :2] += u * ((q - r) * c[k] * (.15 + .85 * np.abs(u[:, 1]) ** .8))[:, None]        # 脚は前後に振れるので、横へはあまり広げない
    return V


# ---------------------------------------------------------------- Blender 側
def materials(night=False):
    """全員で共有する5つの材質。色は頂点カラー Col(アルファ=粗さ)、しわは wrinkle.png"""
    import bpy
    out = []; path = os.path.join(DATA, 'wrinkle.png')
    for name in ('skin', 'cloth', 'hair', 'eye', 'screen'):
        m = bpy.data.materials.new('ppl_' + name); m.use_nodes = True; nt = m.node_tree; nd = lambda t, **k: _node(nt, t, k); ln = nt.links.new; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); I = b.inputs
        a = nd('ShaderNodeVertexColor', layer_name='Col'); col = a.outputs['Color']; ln(a.outputs['Alpha'], I['Roughness'])
        if name == 'skin': I['Subsurface Weight'].default_value = .12; I['Subsurface Radius'].default_value = (.012, .005, .003); I['Subsurface Scale'].default_value = 1.; I['Specular IOR Level'].default_value = .25
        elif name == 'screen': I['Emission Strength'].default_value = 3. if night else 1.; ln(col, I['Emission Color'])
        elif name in ('cloth', 'hair'):
            t = nd('ShaderNodeTexImage'); t.image = bpy.data.images.load(path, check_existing=True); t.image.colorspace_settings.name = 'Non-Color'; bu = nd('ShaderNodeBump'); bu.inputs['Strength'].default_value = 1. if name == 'cloth' else .7; bu.inputs['Distance'].default_value = .022 if name == 'cloth' else .006; ln(t.outputs['Color'], bu.inputs['Height']); ln(bu.outputs[0], I['Normal'])
            mr = nd('ShaderNodeMapRange'); lo, hi = ((.62, 1.18) if name == 'cloth' else (.35, 1.7)); mr.inputs[1].default_value = .15; mr.inputs[2].default_value = .85; mr.inputs[3].default_value = lo; mr.inputs[4].default_value = hi; ln(t.outputs['Color'], mr.inputs[0]); fac = mr.outputs[0]
            if name == 'cloth':                                               # 同じ人でも街の中で服の色が少しずつ違う
                oi = nd('ShaderNodeObjectInfo'); r = nd('ShaderNodeMapRange'); r.inputs[3].default_value = .72; r.inputs[4].default_value = 1.25; ln(oi.outputs['Random'], r.inputs[0]); mu = nd('ShaderNodeMath', operation='MULTIPLY'); ln(fac, mu.inputs[0]); ln(r.outputs[0], mu.inputs[1]); fac = mu.outputs[0]; I['Sheen Weight'].default_value = .12; I['Sheen Roughness'].default_value = .5
            else: I['Anisotropic'].default_value = .5; I['Specular IOR Level'].default_value = .4
            vm = nd('ShaderNodeVectorMath', operation='SCALE'); ln(col, vm.inputs[0]); ln(fac, vm.inputs['Scale']); col = vm.outputs[0]
        else: I['Coat Weight'].default_value = .6; I['Coat Roughness'].default_value = .03
        ln(col, I['Base Color']); out.append(m)
    return out


def _node(nt, t, k):
    n = nt.nodes.new(t); [setattr(n, a, v) for a, v in k.items()]; return n


def read(i, z):
    """i 人目のデータ(圧縮を戻す)"""
    g = lambda k: z['%02d_%s' % (i, k)]; f = g('f'); w = g('w').astype(np.float32); w /= w.sum(1, keepdims=True)
    return dict(v=g('v').astype(np.float64), f=f, m=g('m'), uv=g('uv').astype(np.float32) / 65535, col=g('col').astype(np.float32) / 255, w=w, i=g('i'), c=g('c').astype(np.float32) / 255, y=g('y') / 1000, J=g('J').astype(np.float64), legr=g('legr'))


def poses(d, g):
    """(種類, 頂点) を順に返す: 歩き24コマ、立ち2種"""
    for k in range(N): yield 'walk', skin(d, *pose(d['J'], g, 'walk', k / N))
    for kind in ('stand', 'phone'): yield 'stand', skin(d, *pose(d['J'], g, kind))


CREW = (2, 3, 4, 8, 10, 11, 12, 13, 19, 24)                                 # 座らせる人: 裾の短い服(と会社員)


def load(night=False):
    """30人。[{name, sex, height, walk:[Mesh]*24, stride, stand:[立ち, スマホを見る], drive/ride/sit:[Mesh]}]"""
    import bpy
    z = np.load(os.path.join(DATA, 'people.npz')); meta = json.loads(str(z['meta'])); mats = materials(night); out = []; dim = []
    for m in mats:                                                              # 車内の人: 窓ごしでも見えるように、車内に回る光のぶんだけ明るくする
        q = m.copy(); q.name = m.name + '_seat'; b = next(n for n in q.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); c = b.inputs['Base Color'].links[0].from_socket; q.node_tree.links.new(c, b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = .10 if night else .45; q.cycles.emission_sampling = 'NONE'; dim.append(q)
    for i, g in enumerate(meta):
        d = read(i, z); f = d['f']; tri = f[:, 3] < 0; cnt = np.where(tri, 3, 4).astype(np.int32); lv = f.ravel(); lv = lv[lv >= 0].astype(np.int32)
        me = bpy.data.meshes.new('ppl_' + g['name']); me.vertices.add(len(d['v'])); me.loops.add(len(lv)); me.polygons.add(len(f)); me.loops.foreach_set('vertex_index', lv); me.polygons.foreach_set('loop_start', np.concatenate(((0,), np.cumsum(cnt)[:-1])).astype(np.int32))
        me.polygons.foreach_set('material_index', d['m'].astype(np.int32)); me.polygons.foreach_set('use_smooth', np.ones(len(f), bool)); me.uv_layers.new(name='UVMap').data.foreach_set('uv', d['uv'].ravel()); me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER').data.foreach_set('color_srgb', d['col'].ravel()); [me.materials.append(m) for m in mats]; me.update(calc_edges=True)
        rec = dict(name=g['name'], sex=g['sex'], height=g['height'], stride=g['stride'], walk=[], stand=[], drive=[], ride=[], sit=[])
        seats = [(k, skin({**d, 'c': d['c'] * 0}, *seated(d['J'], g, k))) for k in ('drive', 'ride', 'sit')] if i in CREW else []
        for k, (kind, v) in enumerate([*poses(d, g), *seats]):
            q = me.copy(); q.name = 'ppl_%s_%02d' % (g['name'], k); q.vertices.foreach_set('co', v.astype(np.float32).ravel()); q.update(); rec[kind].append(q)
            if k >= N + 2: [q.materials.__setitem__(i, m) for i, m in enumerate(dim)]
        bpy.data.meshes.remove(me); out.append(rec)
    return out


DENT = .6                                                                       # 頬のくぼみの許容(mm)
def dents(d, org):
    """頬・こめかみ・あごの断面のくぼみの深さ(mm)。断面の線が凸な包みからどれだけ内へ入るか。目・鼻・口・耳の範囲は除く"""
    v = (d['v'] - (0, org[0], org[1])) / org[2]; f = d['f'][d['m'] == 0]; f = np.where(f < 0, f[:, :1], f); hd = (d['i'][:, 0] == B['head']) & (d['w'][:, 0] > .99); f = f[hd[f].all(1)]; f = f[(np.abs(v[f]) < (.09, .11, .125)).all((1, 2))]; a = v[f].reshape(-1, 3); b = v[np.roll(f, -1, 1)].reshape(-1, 3); worst = 0.; x2 = lambda a, b: a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
    q = a[(np.abs(a[:, 0]) < .02) & (a[:, 1] > .05)]; low = .70 * q[:, 2].min()      # 断面の下限はあご先の高さに比例(あご先 -.1145 で -.08)。固定だと短いあごでは首との境を切る
    for ax, ps in ((2, np.linspace(low, .25 * low, 7)), (0, (-.046, -.042, .042, .046))):
        for p in ps:
            c = (a[:, ax] - p) * (b[:, ax] - p) < 0; t = ((p - a[c, ax]) / (b[c, ax] - a[c, ax]))[:, None]; q = a[c] + (b[c] - a[c]) * t
            for sx in ((1, -1) if ax == 2 else (1,)):
                w = q[(q[:, 0] * sx > .032) & (q[:, 1] > .028)][:, :2] * (sx, 1) if ax == 2 else q[(q[:, 2] < -.024) & (q[:, 2] > low) & (q[:, 1] > .028)][:, [2, 1]]
                if len(w) < 6: continue                                        # 顔の幅の外
                w = w[np.argsort(w[:, 0])]; h = []                             # 上側の凸包(前=+Y)
                for r in w:
                    while len(h) > 1 and x2(h[-1] - h[-2], r - h[-2]) >= 0: h.pop()
                    h.append(r)
                h = np.array(h); e = h[1:] - h[:-1]; worst = max(worst, 1000 * max(np.min(np.abs(x2(e, r - h[:-1])) / (np.hypot(*e.T) + 1e-9)) for r in w))
    return worst


def check(P):
    """件数・足元・ループの継ぎ目・接地足の滑り"""
    assert len(P) == 30 and sum(p['sex'] == 'm' for p in P) == 15 and sum(p['sex'] == 'f' for p in P) == 15; assert len({p['name'] for p in P}) == 30; z = np.load(os.path.join(DATA, 'people.npz')); g = json.loads(str(z['meta'])); worst = dict(foot=0, seam=0, slip=0, dent=0, faces=0, minfaces=9e9)
    for n, p in enumerate(P):
        assert len(p['walk']) == N and len(p['stand']) >= 2; V = []
        for me in p['walk'] + p['stand']: v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); V.append(v.reshape(-1, 3))
        foot = max(abs(v[:, 2].min()) for v in V); assert foot < .02, (p['name'], 'foot', foot)
        W = np.array(V[:N]); step = np.linalg.norm(np.roll(W, -1, 0) - W, axis=2).max(1); seam = step[-1] / step[:-1].max(); assert seam < 1.05, (p['name'], 'seam', seam)
        d = read(n, z); slip = 0.
        for o, s in ((0, 'R'), (.5, 'L')):                                    # 足裏全体が着いている間、足の骨だけの頂点は1コマに stride/24 ずつ後ろへ動くはず
            q = np.nonzero((d['i'][:, 0] == B['foot' + s]) & (d['w'][:, 0] > .999))[0]; ph = (np.arange(N) / N + o) % 1.; ks = [k for k in range(N) if FLAT0 <= ph[k] and ph[k] + 1 / N <= FLAT1]; assert len(q) > 20 and len(ks) >= 4
            for k in ks: slip = max(slip, np.abs(W[(k + 1) % N][q] - W[k][q] + (0, p['stride'] / N, 0)).max())
        assert slip < .003, (p['name'], 'slip', slip); h = V[N][:, 2].max(); assert abs(h - p['height']) < .06, (p['name'], 'height', h, p['height'])
        dent = dents(d, g[n]['face']); assert dent < DENT, (p['name'], 'dent mm', dent); worst['dent'] = max(worst['dent'], dent)
        nf = len(p['walk'][0].polygons); worst.update(foot=max(worst['foot'], foot), seam=max(worst['seam'], seam), slip=max(worst['slip'], slip), faces=max(worst['faces'], nf), minfaces=min(worst['minfaces'], nf))
    return worst


if __name__ == '__main__':
    t = time.time(); P = load(); t1 = time.time() - t; print('PEOPLE load %.1fs' % t1); print('PEOPLE check OK', {k: round(float(v), 5) for k, v in check(P).items()}, 'total faces/person', [len(p['walk'][0].polygons) for p in P])
