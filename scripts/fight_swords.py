"""剣が体を素通りしないように向きを解く + 鞭のような脊椎剣のしなり(numpyだけ。Blender無しで python fight_swords.py で自己点検)"""
import numpy as np

NODES, LEN = 25, 1.65   # 脊椎剣の節の数と長さ(m)
# 体のカプセル: (端1, 端2, 半径)。名前は fight_render.snapshot の関節
PARTS = [("pelvis", "chest", 0.14), ("chest", "neck", 0.16), ("head", "top", 0.11),
         ("hipL", "knL", 0.085), ("hipR", "knR", 0.085), ("knL", "anL", 0.06), ("knR", "anR", 0.06), ("anL", "toeL", 0.05), ("anR", "toeR", 0.05),
         ("shL", "elL", 0.06), ("shR", "elR", 0.06), ("elL", "wrL", 0.05), ("elR", "wrR", 0.05)]
OWN = 9   # 自分の体は胴・頭・脚だけ避ける(剣を持つ腕は除く)


def capsules(snaps, scale, parts=PARTS):
    """[コマ] の関節dict → a(F,P,3), b(F,P,3), r(P)"""
    a = np.array([[s[p] for p, _, _ in parts] for s in snaps], float)
    b = np.array([[s[q] for _, q, _ in parts] for s in snaps], float)
    return a, b, np.array([r for _, _, r in parts]) * scale


def closest(p, a, b):
    """点 p(...,3) に対する各線分(P,3)の最近点 (...,P,3)"""
    ab = b - a
    t = np.clip(((p[..., None, :] - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-9), 0, 1)
    return a + ab * t[..., None]


def clearance(p, caps):
    """点から体の表面までの距離(負=めり込み)"""
    a, b, r = caps
    return (np.linalg.norm(p[..., None, :] - closest(p, a, b), axis=-1) - r).min(-1)


def _table():
    t = [(0.0, 0.0, 1.0)]
    for ang in (6, 12, 20, 30, 45, 60, 80, 105):
        s, c = np.sin(np.radians(ang)), np.cos(np.radians(ang))
        t += [(s * np.cos(k * np.pi / 8), s * np.sin(k * np.pi / 8), c) for k in range(16)]
    return np.array(t)
TABLE = _table()


def solve_dirs(grips, dirs, foe, own, length, margin, reach=None, to=None):
    """体にめり込まない剣の向きを全コマまとめて選ぶ(動的計画法なので急に跳ばない)。margin: コマごとの許す隙間、reach: 当てるコマはTrue、to: 当てる先のカプセル(省略=相手の体)"""
    F, K = len(dirs), len(TABLE)
    s = np.linspace(0.12, length, 14)
    cost, delta, cand = np.zeros((F, K)), np.zeros((F, K, 3)), np.zeros((F, K, 3))
    for f in range(F):
        z = dirs[f] / np.linalg.norm(dirs[f])
        x = np.cross(z, (0, 0, 1.0) if abs(z[2]) < 0.9 else (1.0, 0, 0)); x /= np.linalg.norm(x)
        d = TABLE @ np.array([x, np.cross(z, x), z])
        pts = grips[f] + d[:, None, :] * s[None, :, None]
        pen = np.maximum(0, margin[f] - clearance(pts, (foe[0][f], foe[1][f], foe[2]))).sum(1)
        pen += 0.3 * np.maximum(0, -clearance(pts[:, 3:], (own[0][f], own[1][f], own[2]))).sum(1)
        pen += np.maximum(0, 0.02 - pts[..., 2]).sum(1)   # 床
        cand[f], delta[f] = d, d - z
        cost[f] = 400 * pen + (delta[f] ** 2).sum(1)
        if reach is not None and reach[f]:   # 当たる瞬間は刃を相手に届かせる
            a, b, r = to or foe
            cost[f] += 150 * np.maximum(0, clearance(pts, (a[f], b[f], r)).min(1))
    acc, back = cost[0].copy(), np.zeros((F, K), int)
    for f in range(1, F):
        tr = acc[:, None] + 12 * ((delta[f - 1][:, None, :] - delta[f][None, :, :]) ** 2).sum(-1)
        back[f] = tr.argmin(0); acc = tr[back[f], np.arange(K)] + cost[f]
    pick = [int(acc.argmin())]
    for f in range(F - 1, 0, -1): pick.append(int(back[f][pick[-1]]))
    return cand[np.arange(F), pick[::-1]]


def whip(grips, dirs, foe, own, margin, sub=6, bend=7.0, stiffen=None):
    """節の列(F,NODES,3)。根元は手の向きに従い、先ほど遅れてしなる。体と床には入らない"""
    F, seg = len(dirs), LEN / (NODES - 1)
    s = np.arange(NODES)[:, None] * seg
    stiff = (0.30 * (1 - np.arange(NODES) / NODES) ** 1.6 + 0.035)[:, None]
    p = grips[0] + dirs[0] * s; old = p.copy()
    out = np.zeros((F, NODES, 3)); out[0] = p
    cmax, smax = np.cos(np.radians(bend)), np.sin(np.radians(bend))
    for f in range(1, F):
        for k in range(1, sub + 1):
            u = k / sub
            g = grips[f - 1] * (1 - u) + grips[f] * u
            d = dirs[f - 1] * (1 - u) + dirs[f] * u; d /= np.linalg.norm(d)
            a = np.concatenate([foe[0][f - 1] * (1 - u) + foe[0][f] * u, own[0][f]])
            b = np.concatenate([foe[1][f - 1] * (1 - u) + foe[1][f] * u, own[1][f]])
            r = np.concatenate([foe[2] + margin[f], own[2]])
            new = p + (p - old) * 0.82 + np.array((0, 0, -0.0006))
            old = p; p = new + stiff * (g + d * s - new)
            for _ in range(2):
                near = closest(p, a, b); away = p[:, None, :] - near
                dist = np.linalg.norm(away, axis=-1)
                over = r - dist
                over[:3] = 0   # 根元は手に固定
                j = over.argmax(1); i = np.arange(NODES)
                hit = over[i, j] > 0
                p[hit] += away[i, j][hit] / np.maximum(dist[i, j][hit], 1e-6)[:, None] * over[i, j][hit][:, None]
                p[:, 2] = np.maximum(p[:, 2], 0.03)
                p[0], p[1] = g, g + d * seg
                for n in range(2, NODES):   # 長さと曲がり角の制限
                    t0 = (p[n - 1] - p[n - 2]) / seg
                    t = p[n] - p[n - 1]; t /= np.linalg.norm(t) or 1
                    c = t @ t0
                    if c < cmax:
                        q = t - t0 * c; t = t0 * cmax + q / (np.linalg.norm(q) or 1) * smax
                    p[n] = p[n - 1] + t * seg
        out[f] = p
    # それでも体に残るコマは、解いた(体を避けた)まっすぐの向きへ必要なぶんだけ寄せる
    def mixed(f, a):
        t = np.diff(out[f], axis=0) / seg * (1 - a) + dirs[f] * a
        t /= np.linalg.norm(t, axis=1)[:, None]
        return np.concatenate([out[f][:1], out[f][0] + np.cumsum(t * seg, axis=0)])
    need = np.zeros(F)
    for f in range(F):
        caps = (foe[0][f], foe[1][f], foe[2])
        for need[f] in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
            if clearance(mixed(f, need[f])[3:], caps).min() > min(margin[f], 0) - 0.02: break
    peak = np.array([need[max(f - 2, 0):f + 3].max() for f in range(F)])
    soft = np.array([peak[max(f - 2, 0):f + 3].mean() for f in range(F)])
    if stiffen is not None:   # 打ち合う瞬間は鞭が伸びきる
        hard = np.convolve(stiffen.astype(float), np.ones(5) / 3, "same").clip(0, 1)
        soft = np.maximum(soft, np.where(stiffen, 1.0, hard))
    return np.array([mixed(f, max(soft[f], need[f])) for f in range(F)])


def contact(blades, foe, frame, span=3):
    """frame前後で刃が相手の体にいちばん近い (コマ, 点, 隙間)"""
    best = None
    for f in range(max(frame - span, 0), min(frame + span + 1, len(blades))):
        c = clearance(blades[f][3:], (foe[0][f], foe[1][f], foe[2]))
        i = int(c.argmin())
        if best is None or c[i] < best[2]: best = (f, blades[f][3 + i], float(c[i]))
    return best


if __name__ == "__main__":
    # 立っている相手(カプセル1本)を、剣が左右に振り抜く
    F = 24
    foe = (np.tile([[[0, 1.0, 0.3]]], (F, 1, 1)).astype(float), np.tile([[[0, 1.0, 1.7]]], (F, 1, 1)).astype(float), np.array([0.16]))
    own = (foe[0] + (9, 0, 0), foe[1] + (9, 0, 0), foe[2])
    grips = np.tile((0, 0, 1.0), (F, 1)).astype(float)
    ang = np.linspace(-1.2, 1.2, F)
    dirs = np.stack([np.sin(ang), np.cos(ang), np.zeros(F)], 1)
    m = np.full(F, 0.02)
    free = grips[:, None, :] + dirs[:, None, :] * np.linspace(0.12, 1.5, 14)[None, :, None]
    assert min(clearance(free[f], (foe[0][f], foe[1][f], foe[2])).min() for f in range(F)) < -0.1
    d = solve_dirs(grips, dirs, foe, own, 1.5, m)
    pts = grips[:, None, :] + d[:, None, :] * np.linspace(0.12, 1.5, 14)[None, :, None]
    worst = min(clearance(pts[f], (foe[0][f], foe[1][f], foe[2])).min() for f in range(F))
    assert worst > -0.02, worst
    w = whip(grips, d, foe, own, np.full(F, 0.03))   # 実際の使い方と同じ=解いた向きを渡す
    deep = min(clearance(w[f][3:], (foe[0][f], foe[1][f], foe[2])).min() for f in range(F))
    assert deep > -0.06, deep
    assert np.allclose(np.linalg.norm(np.diff(w, axis=1), axis=-1), LEN / (NODES - 1))
    print("ok rigid", round(float(worst), 3), "whip", round(float(deep), 3))
