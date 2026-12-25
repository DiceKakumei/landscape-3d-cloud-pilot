"""街を歩く人の道筋。bpy を使わない計算だけ(自己検査: python walk.py)。
信号: 人の青 -> 点滅 -> 赤 -> 車の青。渡り切れない人は歩道の端で待ち、渡っている途中の人は点滅から早足になる。
1人 = dict(k=型の番号, size=大きさ, W=6コマおきの (x, y, z, 向き, 歩みの番号))。歩みが進まない区間は立ち止まっている"""
import math, random
import numpy as np

N = 576                                                                       # コマ数(24fps・24秒)
BLINK, RED, GO = 120, 216, 312                                                # 人の青が点滅 / 人が赤 / 車が青 になるコマ
T = np.linspace(0, N, N // 12 + 1); F6 = np.arange(0, N + 1, 6); HURRY = 1.6     # ぶつからないか確かめるコマ / 道筋を持つコマ / 早足の速さ


def inside(P, q):
    """点の列 q が多角形 P の中か"""
    c = np.zeros(len(q), bool)
    for (x0, y0), (x1, y1) in zip(P, np.roll(P, -1, 0)):
        if y0 != y1: c ^= ((y0 > q[:, 1]) != (y1 > q[:, 1])) & (q[:, 0] < (x1 - x0) * (q[:, 1] - y0) / (y1 - y0) + x0)
    return c


def along(u, S, P): return np.stack([np.interp(u, S, P[:, 0]), np.interp(u, S, P[:, 1])], 1)


class Crowd:
    def __init__(s, protos, blocks, sidewalks, keep, seed=7, cars=(), box=()):
        """blocks=入れない多角形、sidewalks=高さ .15 の歩道、keep=[(x, y, 半径)] カメラの前など空けておく所、cars=[(T のコマごとの車の点)]、box=[車が青になったら入れない多角形]"""
        s.P = protos; s.B = [(np.array(b, float), np.min(b, 0) - .4, np.max(b, 0) + .4) for b in blocks]; s.S = [np.array(p, float) for p in sidewalks]; s.K = np.array(keep, float).reshape(-1, 3); s.r = random.Random(seed); s.track = np.zeros((4096, len(T), 2)); s.n = 0; s.out = []; s.X = [np.array(b, float) for b in box]
        s.C = list(cars); s.Cl = np.array([q.min((0, 1)) - 1.7 for q in s.C]).reshape(-1, 2); s.Ch = np.array([q.max((0, 1)) + 1.7 for q in s.C]).reshape(-1, 2)

    def on(s, q): return np.any([inside(S, q) for S in s.S], 0) if s.S else np.zeros(len(q), bool)

    def ok(s, q, within=None):
        if (((s.K[:, None, :2] - q) ** 2).sum(2) < np.maximum(s.K[:, 2:], .5) ** 2).any(): return False      # 点は約0.7mおきなので、細い柱も半径0.5mで避ける
        if within is not None and not inside(within, q).all(): return False
        if any(inside(X, q[T >= GO - 12]).any() for X in s.X): return False
        for P, lo, hi in s.B:
            if (q.max(0) > lo).all() and (q.min(0) < hi).all() and inside(P, q).any(): return False
        for i in np.flatnonzero((s.Cl < q.max(0)).all(1) & (s.Ch > q.min(0)).all(1)):                 # 走る車・停まっている車にぶつからない
            if (((s.C[i] - q[:, None]) ** 2).sum(2) < 1.6 ** 2).any(): return False
        return not (np.hypot(*(s.track[:s.n] - q).transpose(2, 0, 1)) < .5).any()                 # 他の人とぶつからない

    def new(s):
        k = s.r.randrange(len(s.P)); size = s.r.uniform(.97, 1.03); return k, size, s.P[k]['stride'] * size / 24, s.r.randrange(4) * 6

    def keep(s, w, P, g, within=None):
        """折れ線 P を、歩み g(F6 のコマごと)で進む人。ぶつからなければ採用"""
        k, size, v, ph = w[:4]; P = np.asarray(P, float); S = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; u = g * v; q = along(np.interp(T, F6, u), S, P)
        if u[-1] > S[-1] or not s.ok(q, within): return False
        X = along(u, S, P); d = along(np.minimum(u + .4, S[-1]), S, P) - along(np.maximum(u - .4, 0), S, P); a = np.unwrap(np.arctan2(-d[:, 0], d[:, 1])); z = np.where(s.on(X), .15, w[4] if len(w) > 4 else .02)
        s.track[s.n] = q; s.n += 1; s.out.append(dict(k=k, size=size, W=np.column_stack([X, z, a, g + ph]))); return True

    def add(s, x, y, z, angs, within=None, stand=False):
        """angs の向きを順に試し、最後までなににもぶつからない向きで歩かせる。まっすぐ行けなければ途中で曲がる"""
        w = (*s.new()[:4], z); p = np.array([x, y]); D = N * w[2] + .5; e = lambda a: np.array([-math.sin(a), math.cos(a)])
        if stand: return s.keep((*w[:4], z), [p, p + e(angs[0])], F6 * 0., within)
        for a in angs:
            m = s.r.uniform(4, D - 4); b = a + s.r.uniform(-1.3, 1.3)
            for P in ([p, p + e(a) * D], [p, p + e(a) * m, p + e(a) * m + e(b) * (D - m)]):
                if s.keep(w, P, F6 * 1., within): return True
        return False

    def cross(s, x, y, a):
        """横断歩道を渡る人。歩道から始まり青に間に合わない人は、縁石の手前で待つ"""
        w = s.new(); k, size, v, ph = w; p = np.array([x, y]); e = lambda a: np.array([-math.sin(a), math.cos(a)]); L = np.arange(0, 60, .2); up = s.on(p + L[:, None] * e(a)); i = 0
        if up[0]:
            if up.all(): return False
            i = int(np.argmin(up))
        if not up[i:].any(): return False
        ue, ux = L[i], L[i + int(np.argmax(up[i:]))]; g = None
        if ue / v < BLINK + 12:
            for n in range(7):                                                  # 早足は30コマ単位(歩みのずれが4通りのまま変わらず、1コマに使う形が増えない)
                h = F6 + (HURRY - 1) * np.clip(F6 - BLINK - 0., 0, 30 * n)
                if np.interp(GO - 18, F6, h) * v > ux + .5: g = h; break
        if g is None:
            if not up[0]: return False
            f = [f for f in F6 if (ph + f) % 12 == 6 and f * v < ue - .5 and f * v > ue - 5]; return bool(f) and s.keep(w, [p, p + e(a) * 60], np.minimum(F6, s.r.choice(f)) * 1.)
        D = g[-1] * v + .5
        for t in range(30):                                                     # 渡ったら曲がって歩道を行く。行けなければ少し先で立ち止まる
            m = ux + s.r.uniform(.8, 5); b = a + s.r.uniform(-1.9, 1.9); P = [p, p + e(a) * m, p + e(a) * m + e(b) * max(D - m, 1.)]; h = g
            if t > 20:
                f = [i for i, x in enumerate(g) if round(ph + x) % 12 == 6 and x * v > m + 1.]
                if f: h = np.minimum(g, g[f[0]])
            q = along(np.linspace(ux + .4, max(h[-1] * v, ux + .5), 40), np.r_[0, m, m + max(D - m, 1.)], np.array(P))
            if s.on(q).all() and s.keep(w, P, h): return True
        return False


def at(w, f):
    """コマ f での (x, y, z, 向き, 歩きの絵の番号、立ち止まっているか)"""
    W = w['W']; i = min(int(f // 6), len(W) - 2); t = f / 6 - i; x, y, z, a, g = W[i] + (W[i + 1] - W[i]) * t; return x, y, z, a, int(g + .001) % 24, W[i + 1][4] == W[i][4]


if __name__ == '__main__':
    P = [dict(stride=1.3)] * 3; box = [(25, 23), (29, 23), (29, 29), (25, 29)]; sq = [(-40, -40), (40, -40), (40, 40), (-40, 40)]; road = [(-40, -8), (40, -8), (40, 8), (-40, 8)]; c = Crowd(P, [box], [[(-40, 8), (40, 8), (40, 40), (-40, 40)], [(-40, -40), (40, -40), (40, -8), (-40, -8)]], [(0, -20, 3.)], box=[road])
    n = [0, 0]
    for i in range(400): s = 1 - 2 * (i % 2); n[i % 2] += c.cross(c.r.uniform(-8, 8), -s * c.r.uniform(-8, 22), math.pi * (i % 2))
    assert min(n) > 25, n
    for i in range(500): x, y = c.r.uniform(-38, 38), c.r.uniform(9, 38); c.add(x, y, .02, [c.r.uniform(0, 6.3) for _ in range(6)], sq, i % 9 == 0)
    assert c.n > 150, c.n; W = np.array([w['W'] for w in c.out])
    for f in range(0, N + 1, 12):
        q = np.array([at(w, f)[:2] for w in c.out]); d = np.hypot(*(q[:, None] - q[None]).transpose(2, 0, 1)) + np.eye(len(q)) * 9; assert d.min() > .45 and not inside(np.array(box, float), q).any() and (f < GO or not inside(np.array(road, float), q).any()); assert f != 60 or inside(np.array(road, float), q).sum() > 15
    r = np.diff(W[:, :, 4], axis=1) / 6; assert set(np.round(np.unique(r), 3)) <= {0., 1., HURRY}; wait = ((r[:, 0] > 0) & (r[:, -1] == 0)).sum(); fast = (r > 1.1).any(1).sum(); assert wait > 5 and fast > 5, (wait, fast)
    step = np.hypot(*np.diff(W[:, :, :2], axis=1).transpose(2, 0, 1)); assert step[r == 0].max() < 1e-9; print('OK', c.n, '人 渡る', n, '途中で待つ', wait, '早足', fast)
