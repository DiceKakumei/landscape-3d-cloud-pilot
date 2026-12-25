"""車道を走る車の道筋。bpy を使わない計算だけ(自己検査: python traffic.py)。
車は左側通行・一方通行を守り、横断歩道の手前か前の車の後ろで、減速して止まる。ぶつかる動きは採用しない"""
import math, random
import numpy as np
import walk

T = walk.T; F2 = np.arange(0, walk.N + 1, 2); V = 8.5; LW = 3.2                                       # 確かめるコマ(人と同じ) / 速さ m/s(約30km/h) / 車線の幅
MAIN = ('trunk', 'primary', 'secondary', 'tertiary')


def resample(P, d=1.):
    P = np.asarray(P, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; t = np.linspace(0, s[-1], max(2, int(round(s[-1] / d)) + 1)); return np.stack([np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])], 1)


def gap(P, q):
    """点の列 q から多角形・折れ線 P の辺までの最短距離"""
    a = np.asarray(P, float); d = np.roll(a, -1, 0) - a; t = np.clip(((q[:, None] - a) * d).sum(2) / ((d * d).sum(1) + 1e-9), 0, 1); return np.hypot(*(q[:, None] - a - d * t[..., None]).transpose(2, 0, 1)).min(1)


def drive(front, stop, go, lead):
    """先頭 front の車が、停止線 stop(go コマで青)と前の車 lead(後端の道のり, 2コマおき)に合わせて進む距離(2コマおき)。IDM(追従モデル)"""
    dt = 2 / 24; g = 0.; out = np.zeros(len(F2)); s0 = 3.8; d = max(stop - front, 0.); l0 = lead[0] - front - s0 if lead is not None else math.inf; vl = (lead[1] - lead[0]) / dt if lead is not None else 0.; v = min(V, math.sqrt(2 * 1.3 * d), math.sqrt(vl * vl + 2 * 1.3 * max(l0, 0.)))
    for i in range(1, len(F2)):
        a = 1 - (v / V) ** 4; k = 0.
        if F2[i] < go and stop < math.inf: q = max(stop - front - g, .01) + 1.; k = ((1. + v * .8 + v * v / 4.2) / q) ** 2      # 停止線
        if lead is not None: q = max(lead[i] - front - g, .1); w = (lead[i] - lead[i - 1]) / dt; k = max(k, (max(s0, s0 + v * .9 + v * (v - w) / 4.2) / q) ** 2)
        v = min(V, max(0., v + 2.2 * max(a - k, -2.4) * dt)); g += v * dt; out[i] = g
        if F2[i] < go and front + g > stop: g = out[i] = max(out[i - 1], stop - front); v = 0.
    return out


class Traffic:
    def __init__(s, roads, cross, box, sidewalks, clear, seed=11):
        """cross=[(a, b, 幅)] 赤信号で止まる横断歩道、box=交差点の中、clear=[(点の列, 半径)] 止まってはいけない所"""
        s.r = random.Random(seed); s.cross = cross; s.box = np.array(box, float); s.side = [np.array(p, float) for p in sidewalks]; s.clear = [(np.array(k, float), c) for k, c in clear]; s.cars = []; s.lo = np.zeros((0, 2)); s.hi = np.zeros((0, 2)); s.W = []; s.node = {}
        for r in roads:
            for d in (1,) if r.get('o') == 1 else (-1,) if r.get('o') == -1 else (1, -1):
                P = [tuple(p) for p in r['p']][::d]; n = max(1, int(r['w'] / (1 if r.get('o') else 2) / LW)); s.W.append(dict(p=P, n=n, one=bool(r.get('o')), r=r))
                for j, p in enumerate(P): s.node.setdefault((round(p[0], 1), round(p[1], 1)), []).append((len(s.W) - 1, j))

    def lane(s, w, ln, need):
        """道 w の車線 ln(0=中央寄り)を、つながる道へ need m 先まで延ばした中心線"""
        out = []; P = w['p']; tot = 0; seen = set()
        while True:
            C = resample(P); d = np.gradient(C, axis=0); d /= np.hypot(*d.T)[:, None] + 1e-9; k = min(ln, w['n'] - 1); o = (k - (w['n'] - 1) / 2) * LW if w['one'] else 1.7 + k * LW; out.append(C + np.stack([-d[:, 1], d[:, 0]], 1) * o); tot += len(C); seen.add(id(w['r']))
            if tot > need: break
            best = None
            for i, j in s.node[(round(P[-1][0], 1), round(P[-1][1], 1))]:      # いちばんまっすぐな道へ進む
                x = s.W[i]
                if j == len(x['p']) - 1 or id(x['r']) in seen: continue
                e = np.subtract(x['p'][j + 1], x['p'][j]); c = float(e @ d[-1] / np.hypot(*e))
                if c > .6 and (best is None or c > best[0]): best = (c, x, x['p'][j:])
            if best is None: break
            _, w, P = best
        C = np.vstack(out); n = min(6, (len(C) - 1) // 2)
        if n > 1: E = np.vstack([C[:1]] * n + [C] + [C[-1:]] * n); C = np.stack([np.convolve(E[:, i], np.ones(2 * n + 1) / (2 * n + 1), 'valid') for i in (0, 1)], 1); C = C[n // 2:len(C) - n // 2]
        return resample(C, .5)                                                  # つなぎ目の段差と角をならす

    def put(s, m, L, C, S, x, G):
        """中心が道のり x にある長さ L の車を、進む距離 G(F2 のコマごと)で走らせる。ぶつかるなら False"""
        a = x + np.interp(T, F2, G); off = np.linspace(-L / 2 - .5, L / 2 + .5, int(L / 1.5) + 2); u = a[:, None] + off
        if u.max() > S[-1] or u.min() < 0: return False
        Q = np.stack([np.interp(u, S, C[:, 0]), np.interp(u, S, C[:, 1])], 2)
        st = np.unique(np.round(a[np.r_[np.diff(a), a[-1] - a[-2]] < .05], 1))
        if len(st):                                                             # 止まっている間は、横断歩道や交差点をふさがない
            e = (st[:, None] + off).ravel(); e = np.stack([np.interp(e, S, C[:, 0]), np.interp(e, S, C[:, 1])], 1)
            if any((((K[:, None] - e) ** 2).sum(2) < c * c).any() for K, c in s.clear): return False
        lo, hi = Q.min((0, 1)) - 2.7, Q.max((0, 1)) + 2.7
        for i in np.flatnonzero((s.lo < hi).all(1) & (s.hi > lo).all(1)):
            if (((Q[:, :, None] - s.cars[i]['Q'][:, None]) ** 2).sum(3) < 2.6 ** 2).any(): return False
        s.cars.append(dict(m=m, L=L, C=C, S=S, x=x, G=G, Q=Q)); s.lo = np.vstack([s.lo, lo]); s.hi = np.vstack([s.hi, hi]); return True

    def park(s, m, L, x, y, a):
        d = np.array([-math.sin(a), math.cos(a)]); C = np.array([x, y]) + np.outer(np.linspace(-9, 9, 37), d); assert s.put(m, L, C, np.linspace(0, 18, 37), 9., F2 * 0.)

    def lead(s, C, S, x):
        """道 C の x より前にいる、いちばん近い車の後端の道のり(F2 のコマごと)"""
        best = None; p = np.array([np.interp(x, S, C[:, i]) for i in (0, 1)])
        for i in np.flatnonzero((s.lo < p + 75).all(1) & (s.hi > p - 75).all(1)):
            c = s.cars[i]; d = np.hypot(*(C - c['Q'][0, c['Q'].shape[1] // 2]).T); j = int(d.argmin())
            if d[j] < 1.6 and x < S[j] < x + 70 and (best is None or S[j] < best[0]): best = S[j], c
        if best is None: return None
        c = best[1]; q = c['x'] + c['G'][::12]; q = np.stack([np.interp(q, c['S'], c['C'][:, i]) for i in (0, 1)], 1); d = np.hypot(*(C[:, None] - q).transpose(2, 0, 1)); j = d.argmin(0); u = S[j].astype(float); off = d.min(0) > 2.4
        if off.any(): k = int(off.argmax()); u[k:] = u[max(k - 1, 0)] + V * np.arange(1, len(u) - k + 1)                      # 別の道へ抜けた車は、もう前にいない
        return np.interp(F2, F2[::12], np.maximum.accumulate(u)) - c['L'] / 2

    def goes(s, C):
        """東西に交差点を通り抜ける道か(人の赤のあと、この向きが青になる)"""
        i = np.flatnonzero(walk.inside(s.box, C)); return len(i) > 60 and i[0] > 0 and abs((C[i[0]] - C[i[0] - 1])[0]) > .45 and abs((C[i[-1]] - C[i[-1] - 1])[0]) > .45

    def fill(s, w, ln, pick, reach):
        C = s.lane(w, ln, len(resample(w['p'])) + reach); S = np.r_[0, np.cumsum(np.hypot(*np.diff(C, axis=0).T))]; own = min(S[-1], float(np.hypot(*np.diff(np.array(w['p']), axis=0).T).sum()))
        red = np.any([gap([a, b], C) < c / 2 + 1.6 for a, b, c in s.cross] + [walk.inside(s.box, C)], 0); bad = np.any([walk.inside(P, C) | (gap(P, C) < 1.) for P in s.side] or [red & False], 0); x = own - s.r.uniform(0, 6); n = 0; go = s.goes(C); d0 = s.r.randrange(10, 30)
        while x > 3:                                                            # 前の車から順に
            m, L = pick(w, ln); h = L / 2 + .5; i = int(np.searchsorted(S, x - h)); j = np.flatnonzero(red[i:]); far = S[i + j[0]] - x - h if len(j) else math.inf
            if far >= 0 and x > h:
                ld = s.lead(C, S, x)
                for D in [math.inf] + [k for k in (75, 60, 48, 38, 30, 22, 15, 9, 4, 0) if k < far]:
                    G = drive(x + h, x + h + min(D, far), walk.GO + d0 if go and D == math.inf else 1e9, ld); end = x + h + G[-1]
                    if not bad[i:np.searchsorted(S, end)].any() and s.put(m, L, C, S, x, G): n += 1; x -= L / 2; d0 = 0; break
            x -= s.r.choice([6.2, 7, 8, 12] if go else [6, 8, 13, 20, 34])
        return n

    def at(s, c, f):
        """コマ f(0〜)の (x, y, 向き, 進んだ距離)"""
        g = np.interp(f, F2, c['G']); u = c['x'] + g; q = [np.interp(u + k, c['S'], c['C'][:, i]) for k in (-1.3, 0, 1.3) for i in (0, 1)]; return q[2], q[3], math.atan2(-(q[4] - q[0]), q[5] - q[1]), float(g)


def city(C, cross, box, sidewalks, pick, parked=(), reach=700.):
    """渋谷の街ぜんぶの車"""
    M = [r for r in C['roads'] if r['c'] in MAIN]; deg = {}
    for r in M:
        for j, x in enumerate(r['p']): k = (round(x[0], 1), round(x[1], 1)); deg[k] = deg.get(k, 0) + (1 if j in (0, len(r['p']) - 1) else 2)
    Z = [resample([r['p'][0], r['p'][-1]]) for r in C['crossings'] if 4 < math.dist(r['p'][0], r['p'][-1]) < 30]
    t = Traffic(M, cross, box, sidewalks, [([k for k, v in deg.items() if v >= 3], 7.), (np.vstack(Z), 2.8)]); [t.park(*p) for p in parked]
    def first(w):                                                               # 青になる道を交差点に近い方から決め、次に広い道、細い道の車は待つ
        P = resample(w['p']); C_ = t.lane(w, 0, len(P) + 260); return (0, int(np.argmax(walk.inside(t.box, C_))) - 2 * len(P), 0) if t.goes(C_) else (1, -w['r']['w'], w['r']['id'])
    for w in sorted(t.W, key=lambda w: (*first(w), w['p'][0])):
        if np.hypot(*resample(w['p']).T).min() < reach: [t.fill(w, ln, pick, 260) for ln in range(w['n'])]
    return t


if __name__ == '__main__':
    import json, os, sys
    H = os.path.dirname(os.path.abspath(__file__)); C = json.load(open(H + '/shibuya_city.json', encoding='utf-8')); src = open(H + '/shibuya_scene.py', encoding='utf-8').read(); G = {}
    for k in ('SIDEWALK = {', 'CROSS = ['): i = src.index('\n' + k) + 1; exec(src[i:src.index('\n}\n' if k[-1] == '{' else '\n', i) + 2], G)
    r = random.Random(1); BOX = [(-31.8, -4.6), (-28.6, 10.6), (.8, 18), (14.6, 15.2), (20.9, 3.4), (18.4, -11.8), (4.8, -20.8), (-22.6, -15.)]
    t = city(C, G['CROSS'], BOX, G['SIDEWALK'].values(), lambda w, ln: (1, 10.7) if ln == w['n'] - 1 and r.random() < .06 else (0, 4.5), [(1, 10.7, -29.9, -38.5, -.278), (1, 10.7, -33.8, -52.5, -.278), (1, 10.7, -21.8, -35.4, 2.82)])
    mv = [c for c in t.cars if c['G'][-1] > .05]; near = [c for c in t.cars if np.hypot(*c['Q'][0, 0]) < 130]; print('車', len(t.cars), '動く', len(mv), '近く130m', len(near), '動く', sum(c['G'][-1] > .05 for c in near))
    assert len(t.cars) > 500 and len(mv) > 250
    for f in range(0, walk.N + 1, 8):                                                  # 確かめるコマの間でも、車どうし・横断歩道・歩道に当たらない
        P = np.array([t.at(c, f) for c in t.cars]); d = np.stack([-np.sin(P[:, 2]), np.cos(P[:, 2])], 1); E = np.concatenate([P[:, :2] + d * (np.array([c['L'] for c in t.cars])[:, None] / 2 * k) for k in (-1, -.5, 0, .5, 1)]); n = len(P); I = np.tile(np.arange(n), 5)
        ew = np.tile(abs(d[:, 0]) > .8, 5) & (f >= walk.GO); assert not walk.inside(np.array(BOX), E[~ew]).any() and all((gap([a, b], E[~ew]) > w / 2).all() for a, b, w in G['CROSS']) and not any(walk.inside(np.array(s), E[:]).any() for s in G['SIDEWALK'].values())
        for i in range(len(E)):
            q = np.hypot(*(E - E[i]).T); q[I == I[i]] = 9; assert q.min() > 1.9, (f, i, q.min())
    th = [c for c in t.cars if walk.inside(np.array(BOX), c['Q'][:, c['Q'].shape[1] // 2]).any()]; v = np.array([np.diff(c['G']) * 12 for c in mv]); print('交差点を通る', len(th), '最大の減速 m/s2', round(float(-np.diff(v).min() * 12), 1)); assert len(th) >= 8 and v.min() >= 0 and v.max() < V + .01; print('OK')
    if len(sys.argv) > 1:                                                       # 上から見た図: 赤=動く 青=止まっている
        from PIL import Image, ImageDraw
        k = 6; im = Image.new('RGB', (1500, 1500), (225, 225, 225)); dr = ImageDraw.Draw(im); X = lambda p: (750 + (p[0] + 10) * k, 750 - p[1] * k)
        for b in C['buildings']: dr.polygon([X(p) for p in b['p']], (170, 170, 170))
        for s in G['SIDEWALK'].values(): dr.polygon([X(p) for p in s], (205, 190, 170))
        for a, b, w in G['CROSS']: dr.line([X(a), X(b)], (255, 255, 255), int(w * k))
        for c in t.cars:
            for f in range(0, walk.N + 1, 24): x, y, a, _ = t.at(c, f); e = np.array([-math.sin(a), math.cos(a)]) * c['L'] / 2; dr.line([X((x - e[0], y - e[1])), X((x + e[0], y + e[1]))], ((255 - f * 255 // walk.N, 60, 40 + f * 200 // walk.N) if c['G'][-1] > .05 else (20, 60, 200)), 9 if f == 0 else 3)
        dr.ellipse([X((15, -31))[0] - 6, X((15, -31))[1] - 6, X((15, -31))[0] + 6, X((15, -31))[1] + 6], (0, 160, 0)); im.save(sys.argv[1])
