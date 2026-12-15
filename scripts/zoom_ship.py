"""終わらない宇宙船の通路（無限ズーム）。使い方は zoom_sando.py と同じ。

八角形の通路を、原点を頂点とする角錐に沿って作る(断面の大きさが原点からの距離に比例する)。
平行投影でも遠近があるように見え、どの寸法も距離に比例させるので継ぎ目なく続く。
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zoom_lib import C, M, Part, drive, finish, material, rnd, tube, wave

HAZE = (.50, .85, 1.0)
C.update(haze=HAZE, haze_depth=4.6, haze_along=True)
W = wave()
CY, OR = ((.02, .45, .95), (.45, .95, 1.0)), ((1.0, .22, .02), (1.0, .62, .25))
M.update(
    hull=material("外板", (.40, .43, .48), .38, .05, 9, .001, metal=.25),
    plate=material("濃い板", (.07, .085, .12), .42, .06, 9, .001, metal=.4),
    base=material("下地", (.018, .022, .032), .55, .1, 9, .003, metal=.3),
    orange=material("橙の板", (.85, .23, .025), .42, .15, 2, .001),
    steel=material("鋼", (.55, .58, .62), .26, .12, 4, .001, metal=1.0),
    cyan=material("青い灯り", (.02, .1, .15), .5, 0, glow=7.0, lamp=CY),
    white=material("白い灯り", (.3, .35, .4), .5, 0, glow=5.0, lamp=((.50, .80, 1.0), (.85, .97, 1.0))),
    warm=material("橙の灯り", (.2, .06, .01), .5, 0, glow=8.0, lamp=OR),
    space=material("窓の宇宙", (.01, .012, .05), .06, .9, 1.2),
    star=material("星", (.5, .5, .5), .5, 0, glow=1.0, lamp=((.9, .95, 1.0), (1.0, 1.0, 1.0))),
)
K, R0 = 6, .62  # 1組の帯の数、半径 / 距離


def at(i, t):
    """帯 i の中の t(0..1) の y。1組で 4 倍変わる等比"""
    return -12 * 4 ** (-(i + t) / K)


def pt(j, u, y, h):
    """側面 j(1=天井 3=左 5=床 7=右、偶数=角) の幅方向 u(反時計回り)、内側への高さ h(距離に対する比)"""
    a, b = (math.radians(45 * (j + q) + 22.5) for q in (0, 1))
    r, m = R0 * -y, (a + b) / 2
    return (r * (math.cos(a) * (1 - u) + math.cos(b) * u) - math.cos(m) * h * -y, y,
            r * (math.sin(a) * (1 - u) + math.sin(b) * u) - math.sin(m) * h * -y)


parts = {}


def add(mat, i, j, u0, u1, t0, t1, h0, h1, inset=0.0):
    """面に板を貼る。帯ごと・材質ごとに Part を分け、角の丸みも距離に比例させる"""
    if (mat, i) not in parts:
        parts[mat, i] = Part(f"{mat}{i}", mat, .0022 * -at(i, .5), 2)
    parts[mat, i].prism([[pt(j, u0 + q, at(i, t0 + q), h), pt(j, u1 - q, at(i, t0 + q), h), pt(j, u1 - q, at(i, t1 - q), h), pt(j, u0 + q, at(i, t1 - q), h)]
                         for h, q in ((h0, 0), (h1, inset))])


DOOR = (0, 3)  # 隔壁のある帯
for i in range(K):
    for j in range(1, 9):
        deep = i in DOOR
        t0 = .20 if deep else .11
        add("base", i, j, -.01, 1.01, -.01, 1.01, -.06, 0)
        add("plate", i, j, -.01, 1.01, -.02, .16 if deep else .09, 0, .085 if deep else .045, .012)
        if deep:  # 隔壁
            add("hull", i, j, .10, .90, .02, .125, .08, .097, .012)
            add("warm" if j % 2 else "cyan", i, j, .25, .75, .165, .185, 0, .06)
            for k in (0, 1):
                add("steel", i, j, .14 + .68 * k, .18 + .68 * k, .05, .095, .095, .108)
        if j == 5:  # 床
            for u0, u1 in ((.04, .20), (.80, .96)):
                add("plate", i, j, u0, u1, t0, .98, 0, .022, .008)
            for k in range(9):
                a, b = (t0 + (.98 - t0) * (k + q) / 9 for q in (0, .82))
                for u0, u1 in ((.235, .455), (.545, .765)):
                    add("hull" if (k + i) % 9 else "orange", i, j, u0, u1, a, b, 0, .026, .006)
                if k % 3 == 1:
                    add("cyan", i, j, .488, .512, a, b, .01, .026)
            for u in (.215, .785):
                add("cyan", i, j, u - .006, u + .006, t0, .98, 0, .02)
        elif j == 1:  # 天井: 白い面光源と梁
            for k in (0, 1):
                a, b = t0 + (.98 - t0) * k / 2 + .02, t0 + (.98 - t0) * (k + 1) / 2 - .02
                add("hull", i, j, .27, .73, a, b, 0, .03, .01)
                add("white", i, j, .35, .65, a + .05, b - .05, .02, .036, .004)
            for u0, u1 in ((.05, .24), (.76, .95)):
                add("plate", i, j, u0, u1, t0, .98, 0, .02, .01)
                for k in range(6):
                    a = t0 + (.96 - t0) * k / 6
                    add("hull", i, j, u0 + .03, u1 - .03, a + .02, a + .06, .015, .032)
        elif j in (3, 7) and i in (1, 4):  # 窓
            add("hull", i, j, .10, .90, t0 + .02, .96, 0, .035, .015)
            add("plate", i, j, .16, .84, t0 + .09, .89, .03, .045, .008)
            add("space", i, j, .20, .80, t0 + .13, .85, .03, .047)
            for _ in range(46):
                u, t, q = rnd.uniform(.22, .78), rnd.uniform(t0 + .15, .83), rnd.uniform(.0015, .005)
                add("star", i, j, u, u + q, t, t + q * 1.6, .046, .0478)
        else:  # 壁: 大小の板を割り付ける
            nu = 2 if j in (3, 7) else rnd.choice((2, 3))
            us = [.07] + [.07 + .86 * (k + rnd.uniform(-.12, .12)) / nu for k in range(1, nu)] + [.93]
            for u0, u1 in zip(us, us[1:]):
                nt, w = rnd.choice((1, 2, 2, 3)), u1 - u0
                for k in range(nt):
                    a, b = t0 + (.98 - t0) * k / nt, t0 + (.98 - t0) * (k + 1) / nt
                    h, kind = rnd.choice((.014, .022, .032)), rnd.random()
                    add(rnd.choices(("hull", "plate", "orange"), (7, 3, 1))[0], i, j, u0 + .008, u1 - .008, a + .012, b - .012, 0, h, .012)
                    if kind < .3:  # 通気口
                        for q in range(5):
                            c = a + (b - a) * (.25 + .11 * q)
                            add("base", i, j, u0 + .2 * w, u0 + .62 * w, c, c + (b - a) * .05, h - .002, h + .004)
                    elif kind < .55:  # 表示灯
                        for q in range(rnd.randint(2, 4)):
                            c, t = u0 + w * (.2 + .12 * q), a + (b - a) * .72
                            add(rnd.choice(("cyan", "warm", "white")), i, j, c, c + .022, t, t + .022, h, h + .006)
                    elif kind < .75:  # 点検口
                        add("steel", i, j, u0 + .25 * w, u0 + .75 * w, a + .3 * (b - a), b - .3 * (b - a), h, h + .01, .01)
    for j, u in ((4, .965), (6, .035), (8, .965), (2, .035)):  # 床と天井の角に沿う光の線
        add("cyan", i, j, u - .010, u + .010, .20 if i in DOOR else .11, .98, 0, .022)
for q in parts.values():
    q.done()

# 天井わきの配管
lines = []
for j, us in ((2, (.16, .25, .31)), (8, (.84, .75, .69))):
    for u, r in zip(us, (.013, .008, .010)):
        lines.append([(pt(j, u, at(0, t), .062), r * -at(0, t)) for t in [K * k / 48 for k in range(49)]])
tube("配管", "steel", lines)

# 隔壁の内側を回る光の輪(1ループで 1/8 回転。8個なので同じ絵に戻る)
for i, sgn, mat in ((0, 1, "cyan"), (3, -1, "warm")):
    y = at(i, .07)
    r = .455 * -y
    for nm, m, a0, a1, r0, r1, d in (("光の輪", mat, .06, .42, .985, 1.0, .012), ("輪のレール", "plate", -.18, .03, .97, 1.015, .018)):
        p = Part(f"{nm}{i}", m, .0015 * -y, 2)
        for k in range(8):
            p.prism([[(q * r * math.cos(a), y + s * d * -y, q * r * math.sin(a)) for q, s in ((r0, -1), (r1, -1), (r1, 1), (r0, 1))]
                     for a in [math.tau * k / 8 + a0 + (a1 - a0) * n / 8 for n in range(9)]])
        drive(p.done((0, y, 0)), "rotation_euler", 1, f"{sgn * math.tau / 8 / C['loop']:.9f}*frame")

# 漂う小さな光の粒
for _ in range(60):
    y, a = at(0, rnd.uniform(0, K)), rnd.uniform(0, math.tau)
    r, s = rnd.uniform(.12, .36) * -y, .0016 * -y
    ob = Part("粒", "star", s * .3, 1).box((s, s, s), (0, 0, 0)).done()
    for ax, c in enumerate((r * math.cos(a), y, r * math.sin(a))):
        drive(ob, "location", ax, f"{c:.4f}+{.02 * -y:.4f}*sin({W}+{rnd.uniform(0, 6.28):.3f})")

finish("zoom_ship", [
    ("正面の弱い光", (.12, 1, -.22), (.80, .90, 1.0), .9, .2),
    ("補い", (-.1, 1, .1), (.45, .60, 1.0), .35, .5, False),
], (.16, .26, .50), .24, [(0, HAZE), (.5, HAZE)])
