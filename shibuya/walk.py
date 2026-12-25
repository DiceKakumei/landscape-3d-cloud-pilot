"""街を歩く人の道筋。bpy を使わない計算だけ(自己検査: python walk.py)。
1人 = (型の番号, x, y, z0, z1, 段差のコマ, 向き, 大きさ, 1コマの進み, 歩みのずれ, 歩調)。歩調0は立ち止まっている人"""
import math, random
import numpy as np

N = 240                                                                       # 道筋を確かめるコマ数(24fps・10秒)
T = np.linspace(0, N, 21)


def inside(P, q):
    """点の列 q が多角形 P の中か"""
    c = np.zeros(len(q), bool)
    for (x0, y0), (x1, y1) in zip(P, np.roll(P, -1, 0)):
        if y0 != y1: c ^= ((y0 > q[:, 1]) != (y1 > q[:, 1])) & (q[:, 0] < (x1 - x0) * (q[:, 1] - y0) / (y1 - y0) + x0)
    return c


class Crowd:
    def __init__(s, protos, blocks, sidewalks, keep, seed=7, cars=()):
        """blocks=入れない多角形、sidewalks=高さ .15 の歩道、keep=[(x, y, 半径)] カメラの前など空けておく所、cars=[(T のコマごとの車の点)]"""
        s.P = protos; s.B = [(np.array(b, float), np.min(b, 0) - .4, np.max(b, 0) + .4) for b in blocks]; s.S = [np.array(p, float) for p in sidewalks]; s.K = np.array(keep, float).reshape(-1, 3); s.r = random.Random(seed); s.track = np.zeros((4096, len(T), 2)); s.n = 0; s.out = []; s.C = list(cars); s.Cl = np.array([q.min((0, 1)) - 1.7 for q in s.C]).reshape(-1, 2); s.Ch = np.array([q.max((0, 1)) + 1.7 for q in s.C]).reshape(-1, 2)

    def ok(s, q, within=None):
        if (((s.K[:, None, :2] - q) ** 2).sum(2) < np.maximum(s.K[:, 2:], .5) ** 2).any(): return False      # 点は約0.7mおきなので、細い柱も半径0.5mで避ける
        if within is not None and not inside(within, q).all(): return False
        for P, lo, hi in s.B:
            if (q.max(0) > lo).all() and (q.min(0) < hi).all() and inside(P, q).any(): return False
        for i in np.flatnonzero((s.Cl < q.max(0)).all(1) & (s.Ch > q.min(0)).all(1)):                 # 走る車・停まっている車にぶつからない
            if (((s.C[i] - q[:, None]) ** 2).sum(2) < 1.6 ** 2).any(): return False
        return not (np.hypot(*(s.track[:s.n] - q).transpose(2, 0, 1)) < .55).any()                 # 他の人とぶつからない

    def add(s, x, y, z, angs, within=None, stand=False):
        """angs の向きを順に試し、10秒間なににもぶつからず歩ける向きで歩かせる"""
        r = s.r; k = r.randrange(len(s.P)); p = s.P[k]; size = r.uniform(.97, 1.03); c = 1.; v = p['stride'] * size * c / 24
        for a in [] if stand else angs:
            q = np.array([x, y]) + np.outer(T * v, (-math.sin(a), math.cos(a)))
            if s.ok(q, within): break
        else:
            if not stand: return False
            a, v, c = angs[0], 0., 0.; q = np.repeat([[x, y]], len(T), 0)
            if not s.ok(q, within): return False
        up = np.any([inside(S, q) for S in s.S], 0); h = np.where(up, .15, z); j = np.flatnonzero(h != h[0]); f = float(T[j[0]]) if len(j) else 1e9
        s.track[s.n] = q; s.n += 1; s.out.append((k, x, y, float(h[0]), float(h[-1]) if len(j) else float(h[0]), f, a, size, v, r.randrange(4) * 6., c)); return True   # 歩みは4通り: 1コマに使う形を 30人x4 に抑える(24通りだとメモリが足りない)


def at(w, f):
    """コマ f での (x, y, z, 歩きの絵の番号)"""
    k, x, y, z0, z1, sw, a, size, v, ph, c = w; return x - math.sin(a) * v * f, y + math.cos(a) * v * f, z0 + (z1 - z0) * min(1., max(0., (f - sw + 6) / 6)), int(ph + c * f) % 24


if __name__ == '__main__':
    P = [dict(stride=1.4)] * 3; box = [(5, -3), (9, -3), (9, 3), (5, 3)]; sq = [(-30, -30), (30, -30), (30, 30), (-30, 30)]; c = Crowd(P, [box], [[(-40, 10), (40, 10), (40, 40), (-40, 40)]], [(0, -20, 3.)])
    for i in range(500): c.add(c.r.uniform(-28, 28), c.r.uniform(-28, 28), .02, [c.r.uniform(0, 6.3) for _ in range(6)], sq, i % 9 == 0)
    assert c.n > 120, c.n
    for f in range(0, N + 1, 12):
        q = np.array([at(w, f)[:2] for w in c.out]); d = np.hypot(*(q[:, None] - q[None]).transpose(2, 0, 1)) + np.eye(len(q)) * 9; assert d.min() > .5 and not inside(np.array(box, float), q).any() and inside(np.array(sq, float), q).all()
    w = next(w for w in c.out if w[10] and w[5] < 1e9); assert at(w, 0)[2] != at(w, N)[2]; print('OK', c.n, '人')
