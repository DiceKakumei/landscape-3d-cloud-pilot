"""窓の奥の内装。業種ごとに3種類の部屋を立体で作り(ひな形)、コピーして並べる。
決まり: 同じ建物の同じ階は、業種・型・照明をそろえる(1階の路面店だけは店ごとに変える)。
部屋の座標: x=壁に沿う向き、y=窓から奥、z=上。原点=窓側・床の左端。単位 m"""
import bpy, math, random
import numpy as np
import building_kit as bk

D = 5.5                                                                       # 部屋の奥行き
WALLS = []; TEMPL = {}
WIDTH = dict(office=6., hotel=3.4)                                            # 1部屋の幅。ほかは店の間口 7.2
MIX = ['office', 'office', 'office', 'cafe', 'salon', 'salon', 'apparel', 'izakaya']  # 雑居ビルの上の階
STREET = ['cafe', 'apparel', 'conveni', 'book', 'izakaya', 'cafe', 'apparel', 'salon']


class Room:
    def __init__(s, W, H, seed): s.W, s.H, s.r = W, H, random.Random(seed); s.V, s.F, s.C, s.M = [], [], [], []

    def poly(s, P, faces, col, lamp=0):
        n = len(s.V); s.V += P; s.F += [tuple(n + i for i in f) for f in faces]; s.C += [(*col, 1.)] * len(faces); s.M += [lamp] * len(faces)

    def box(s, x, y, z, w, d, h, col, lamp=0):
        """x,y=中心、z=底。角は 1cm ほど落とす"""
        a, b, e = w / 2, d / 2, min(.012, w * .2, d * .2, h * .2)
        if min(w, d, h) < .09: s.poly([(x + i * a, y + j * b, z + k * h) for k in (0, 1) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], col, lamp); return
        q = ((-1, -1), (1, -1), (1, 1), (-1, 1)); s.poly([(x + i * a, y + j * b, zz) for zz in (z, z + h - e) for i, j in q] + [(x + i * (a - e), y + j * (b - e), z + h) for i, j in q], [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (7, 4, 8, 11), (8, 9, 10, 11)], col, lamp)

    def cyl(s, x, y, z, r, h, col, r2=None, n=10, lamp=0):
        r2 = r if r2 is None else r2; c = [(math.cos(i / n * math.tau), math.sin(i / n * math.tau)) for i in range(n)]; s.poly([(x + r * a, y + r * b, z) for a, b in c] + [(x + r2 * a, y + r2 * b, z + h) for a, b in c], [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], col, lamp)

    # 共通の外殻: 床・天井・奥の壁・窓上の下がり壁
    def shell(s, floor, wall, ceil=(.72, .72, .70), hc=None, part=False):
        W, H = s.W, s.H; s.hc = hc = min(hc or H - .75, 3.05); s.box(W / 2, D / 2, 0, W, D, .06, floor); s.box(W / 2, D / 2, hc, W, D, .05, ceil); s.box(W / 2, D - .04, 0, W, .08, H, wall); s.box(W / 2, .10, hc - .02, W, .10, H - hc, ceil); s.box(W / 2, D / 2, H - .08, W, D, .08, (.3, .3, .3))
        if part: s.box(.05, D / 2, 0, .10, D, H, wall)

    def chair(s, x, y, a, col, leg=(.08, .08, .08), office=False):
        c, n = math.cos(a), math.sin(a); s.box(x, y, .43, .44, .44, .06, col); s.box(x - n * -.2 * 1., y - c * .2, .52, .42 if abs(c) > .7 else .05, .05 if abs(c) > .7 else .42, .42, col)
        if office: s.cyl(x, y, .10, .03, .33, leg); s.cyl(x, y, .06, .26, .04, leg, .22, 8)
        else: [s.box(x + i * .19, y + j * .19, .06, .035, .035, .38, leg) for i in (-1, 1) for j in (-1, 1)]

    def plant(s, x, y, h=1.5):
        s.cyl(x, y, .06, .16, .36, (.55, .53, .5), .2)
        for _ in range(26): a, t = s.r.uniform(0, 6.3), s.r.uniform(.35, 1); q, z = .30 * math.sin(t * 3) + .05, .4 + t * (h - .5); u, v = math.cos(a), math.sin(a); s.poly([(x, y, z - .1), (x + u * q - v * .06, y + v * q + u * .06, z + .05), (x + u * q * 1.6, y + v * q * 1.6, z), (x + u * q + v * .06, y + v * q - u * .06, z + .05)], [(0, 1, 2, 3)], (.05, s.r.uniform(.12, .22), .04))

    def goods(s, x0, x1, y, z, h, cols, w=(.06, .14), d=.2, full=.93):
        """棚の上に商品を1つずつ並べる"""
        x = x0
        while x < x1 - w[0]:
            q = s.r.uniform(*w); c = s.r.choice(cols); m = s.r.randint(1, 4)
            for _ in range(m):
                if x + q > x1: x = x1; break
                if s.r.random() < full: s.box(x + q / 2, y, z, q * .92, d, h * s.r.uniform(.72, .95), c)
                x += q

    def shelf(s, x0, x1, y, h, rows, cols, frame=(.6, .6, .58), d=.35, face=-1, w=(.06, .14), base=.15):
        """棚(背板つき)と商品"""
        s.box((x0 + x1) / 2, y - face * d / 2, .06, x1 - x0, .03, h, frame); [s.box(x, y, .06, .03, d, h, frame) for x in (x0, x1)]; g = (h - base) / rows
        for k in range(rows): z = .06 + base + k * g; s.box((x0 + x1) / 2, y, z - .025, x1 - x0, d, .025, frame); s.goods(x0 + .03, x1 - .03, y + face * .03, z, g - .06, cols, w, d * .7)

    def pendant(s, x, y, z, r=.16, col=(.05, .05, .05)): s.cyl(x, y, z + .18, .008, s.hc - z - .18, (.05, .05, .05), n=5); s.cyl(x, y, z, r, .18, col, r * .35); s.cyl(x, y, z - .02, r * .7, .03, (1, 1, 1), lamp=1)

    def panels(s, nx, ny, w=1.2, d=.28):
        for i in range(nx):
            for j in range(ny): s.box((i + .5) / nx * s.W, .9 + (j + .5) / ny * (D - 1.2), s.hc - .015, w, d, .02, (1, 1, 1), 1)

    def spots(s, nx, ny):
        for i in range(nx):
            for j in range(ny): x, y = (i + .5) / nx * s.W, .7 + (j + .5) / ny * (D - 1.4); s.cyl(x, y, s.hc - .16, .05, .16, (.06, .06, .06), n=8); s.cyl(x, y, s.hc - .17, .04, .012, (1, 1, 1), lamp=1, n=8)


WOOD, DWOOD, WHITE, BLACK, GREY = (.38, .23, .12), (.13, .07, .04), (.72, .72, .70), (.035, .035, .04), (.36, .37, .38)
PACK = [(.65, .06, .05), (.72, .60, .08), (.08, .25, .55), (.75, .75, .72), (.10, .42, .18), (.72, .32, .06), (.5, .5, .5), (.35, .10, .30), (.80, .78, .65)]
BOOK = [(.62, .58, .50), (.70, .70, .68), (.40, .07, .06), (.07, .14, .32), (.10, .26, .16), (.55, .40, .10), (.05, .05, .06), (.60, .30, .14), (.45, .55, .62)]
WEAR = [(.03, .03, .035), (.60, .58, .54), (.30, .22, .14), (.05, .08, .17), (.35, .34, .33), (.42, .36, .28), (.10, .14, .09), (.40, .10, .10)]


def office(s, v):
    W = s.W
    if v == 0:                                                                # 明るい島型
        s.shell((.26, .28, .30), WHITE); s.panels(3, 3)
        for y in (1.6, 3.7):
            for x in (.8, 2.2, 3.6, 5.):
                s.box(x, y, .70, 1.38, 1.4, .035, (.66, .64, .60)); s.box(x, y, .74, 1.3, .03, .34, (.30, .42, .48))
                for f in (-1, 1): s.box(x + .05, y + f * .28, .86, .56, .03, .33, BLACK); s.box(x + .05, y + f * .265, .89, .52, .012, .28, (.30, .42, .62), 1 if s.r.random() < .5 else 0); s.box(x + .05, y + f * .26, .74, .08, .08, .13, BLACK); s.box(x + .05, y + f * .5, .74, .42, .14, .02, BLACK); s.chair(x + s.r.uniform(-.1, .1), y + f * 1.0, 0 if f < 0 else math.pi, (.06, .07, .09), office=True); s.goods(x - .62, x - .3, y + f * .45, .74, .12, BOOK, (.10, .2), .25)
        for x in np.arange(.5, W - .45, .9): s.box(x, D - .32, .06, .88, .45, 1.1, (.60, .61, .61)); s.goods(x - .4, x + .4, D - .32, 1.16, .32, BOOK, (.04, .08), .26)
    elif v == 1:                                                              # 木目とガラスの新しいオフィス
        s.shell((.34, .26, .18), (.20, .23, .24), (.10, .10, .11), s.H - .35)
        for y in (1.3, 2.9, 4.3): s.box(W / 2, y, s.hc - .45, W, .07, .06, (1, 1, 1), 1); s.box(W / 2, y, s.hc - .39, W, .09, .05, BLACK)
        s.box(2.2, 2., .72, 3.4, 1.2, .05, WOOD); [s.box(x, 2., .06, .06, .9, .66, BLACK) for x in (.7, 3.7)]
        for x in (.9, 1.8, 2.7, 3.5):
            for f in (-1, 1): s.chair(x, 2. + f * .85, 0 if f < 0 else math.pi, s.r.choice([(.62, .36, .10), (.16, .28, .30), (.60, .60, .57)]))
            s.box(x, 2.2, .77, .33, .23, .015, GREY); s.box(x, 2.31, .78, .33, .015, .21, (.32, .42, .60), 1)
        s.box(5.0, 1.8, .06, .85, 1.9, .40, (.18, .26, .27)); s.box(5.4, 1.8, .06, .2, 1.9, .78, (.18, .26, .27)); s.plant(5.3, .55); s.plant(.4, 4.6, 1.8); s.shelf(1.2, 5.6, D - .3, 2.1, 5, BOOK, WOOD, w=(.03, .05))
    else:                                                                     # 古い事務所: 灰色の机と書類の山
        s.shell((.30, .30, .27), (.62, .60, .53)); s.panels(2, 4, 1.25, .16)
        for x in (1.5, 4.3):
            for y in (1.2, 2.25, 3.3):
                for f in (-1, 1): s.box(x + f * .36, y, .06, .70, 1., .68, (.42, .44, .43)); s.goods(x + f * .36 - .3, x + f * .36 + .1, y - .28, .74, s.r.uniform(.15, .4), [(.72, .71, .66), (.62, .60, .52), (.3, .4, .5)], (.2, .32), .3); s.box(x + f * .30, y + .2, .74, .06, .40, .36, BLACK); s.chair(x + f * 1.0, y, math.pi / 2, (.12, .16, .24), office=True)
        for x in np.arange(.5, W - .45, .9): s.box(x, D - .33, .06, .86, .45, 1.8, (.44, .46, .45)); s.box(x, D - .57, .5, .02, .02, .9, BLACK); s.goods(x - .4, x + .4, D - .33, 1.86, .3, [(.45, .32, .18), (.6, .6, .57)], (.25, .4), .35)
        s.box(3., 4.45, .06, .7, .6, 1.05, (.66, .66, .63))


def cafe(s, v):
    W = s.W; wood, wall = [(WOOD, (.60, .55, .47)), (DWOOD, (.10, .13, .11)), ((.55, .42, .27), WHITE)][v]; s.shell([(.40, .30, .20), (.10, .09, .08), (.58, .57, .54)][v], wall, [(.65, .62, .56), (.05, .05, .05), WHITE][v], s.H - (.8 if v != 1 else .3), True); cx = W - 1.7 if v != 1 else 1.9
    s.box(cx, 3.6, .06, 2.9, .65, .98, wood); s.box(cx, 3.55, 1.04, 3., .75, .05, [(.62, .60, .56), (.04, .04, .04), (.75, .75, .73)][v]); s.box(cx + .6, 3.6, 1.09, .75, .5, .42, (.55, .56, .57)); s.cyl(cx + .35, 3.5, 1.51, .10, .16, (.25, .16, .08)); s.box(cx - .7, 3.45, 1.09, .95, .45, .36, (.55, .60, .62)); s.goods(cx - 1.15, cx - .3, 3.45, 1.13, .16, [(.45, .26, .10), (.62, .42, .20), (.35, .12, .08), (.75, .68, .55)], (.10, .16), .2)
    s.shelf(cx - 1.4, cx + 1.4, D - .25, 1.5, 3, [(.7, .7, .67), (.3, .18, .1), (.15, .15, .15), (.5, .5, .5)], wood, w=(.08, .13)); [s.box(cx - 1 + k * 1., D - .12, 1.85, .92, .04, .65, [(.03, .03, .03), (.03, .03, .03), (.70, .66, .58)][v]) for k in range(3)]
    for k in range(3): [s.box(cx - 1 + k * 1. - .1 * (j % 2), D - .15, 1.92 + j * .1, .6 - .2 * (j % 2), .012, .035, (.7, .68, .6) if v < 2 else BLACK) for j in range(5)]
    for x in np.arange(cx - 1.2, cx + 1.3, .8): s.pendant(x, 3.4, 2.05, .15, [(.65, .38, .08), BLACK, (.7, .7, .68)][v])
    xs = [.9, 2.5] if v != 1 else [W - 2.6, W - 1.]
    for x in xs + [cx]:
        for y in ((1.9, 3.6, 4.7) if x != cx else (1.9,)):
            s.cyl(x, y, .70, .34, .035, wood, n=14); s.cyl(x, y, .06, .03, .64, BLACK, n=6); s.cyl(x, y, .06, .2, .02, BLACK); s.chair(x - .6, y, math.pi / 2, wood); s.chair(x + .6, y, -math.pi / 2, wood); s.cyl(x + .1, y, .735, .04, .09, WHITE); s.pendant(x, y, 2.0, .12, BLACK)
    s.box(W / 2, .55, 1.0, W - 1.6, .38, .05, wood)                            # 窓ぎわのカウンター席
    for x in np.arange(1.2, W - 1., .75): s.cyl(x, 1.0, .72, .17, .05, wood); s.cyl(x, 1.0, .06, .025, .66, BLACK, n=6); s.cyl(x, 1.0, .06, .18, .02, BLACK)
    s.plant(.45, 1.1, 1.7)


def book(s, v):
    W = s.W; f = [WOOD, WHITE, DWOOD][v]; s.shell([(.40, .30, .21), (.55, .55, .53), (.20, .14, .10)][v], [(.62, .58, .50), WHITE, (.28, .20, .14)][v], part=True); s.panels(4, 3, 1.2, .16) if v < 2 else s.spots(6, 4)
    s.shelf(.15, W - .15, D - .25, 2.3, 7, BOOK, f, .28, w=(.022, .045)); [s.box(x, D - .42, 2.42, 1.2, .03, .24, [(.10, .30, .20), (.55, .08, .08), (.60, .45, .20)][v]) for x in (1.3, 3.6, 5.9)]
    for x in ((1.4, 3.7, 6.) if v != 1 else (2.2, 5.2)):
        for y in (2.35, 3.65): s.shelf(x - .85, x + .85, y - .16, 1.5, 5, BOOK, f, .26, -1, (.022, .045)); s.shelf(x - .85, x + .85, y + .16, 1.5, 5, BOOK, f, .26, 1, (.022, .045))
    for x in np.arange(1.1, W - .8, 1.7):                                     # 平積みの台
        s.box(x, 1.0, .06, 1.4, .8, .72, f)
        for i in range(5):
            for j in range(3): s.box(x - .54 + i * .27, .75 + j * .25, .78, .19, .23, s.r.uniform(.04, .22), s.r.choice(BOOK))
    s.box(W - 1., 4.3, .06, 1.5, .55, .95, f)


def apparel(s, v):
    W = s.W; s.shell([(.55, .54, .52), (.30, .21, .13), (.12, .12, .125)][v], [WHITE, (.55, .52, .46), (.09, .09, .10)][v], [WHITE, (.60, .57, .52), (.04, .04, .045)][v], s.H - (.7 if v < 2 else .3), True); s.spots(6, 5)

    def rack(x0, x1, y, z=1.55):
        s.box((x0 + x1) / 2, y, z, x1 - x0, .03, .03, (.5, .5, .5) if v < 2 else (.4, .3, .1)); [s.box(x, y, .06, .03, .03, z - .06, (.5, .5, .5)) for x in (x0, x1)]; x = x0 + .08; c = s.r.choice(WEAR)
        while x < x1 - .08:
            if s.r.random() < .22: c = s.r.choice(WEAR)
            h = s.r.uniform(.62, .98); s.poly([(x - .02, y - .05, z - .04), (x + .02, y - .05, z - .04), (x + .02, y + .05, z - .04), (x - .02, y + .05, z - .04), (x - .025, y - .22, z - .16), (x + .025, y - .22, z - .16), (x + .025, y + .22, z - .16), (x - .025, y + .22, z - .16), (x - .035, y - .20, z - h), (x + .035, y - .20, z - h), (x + .035, y + .20, z - h), (x - .035, y + .20, z - h)], [(0, 1, 2, 3)] + [(a + i, b + i, c_ + i, d + i) if i < 3 else (3 + o, o, 4 + o, 7 + o) for o in (0, 4) for i, (a, b, c_, d) in enumerate([(o, 4 + o, 5 + o, 1 + o)] * 4)], c); x += s.r.uniform(.055, .10)
    rack(.4, 3., D - .55); rack(4.2, W - .4, D - .55); rack(.5, 2.6, 2.9); rack(4.6, W - .6, 3.3)
    s.box(W / 2 - .1, D - .3, .06, .9, .4, 2.1, WOOD if v == 1 else GREY); [s.goods(W / 2 - .5, W / 2 + .3, D - .52, .4 + k * .45, .3, WEAR, (.25, .35), .12) for k in range(4)]
    s.box(3.6, 3., .06, 1.5, .9, .74, WOOD if v == 1 else WHITE); [s.box(3.05 + i * .37, 2.8 + j * .4, .80, .30, .32, s.r.uniform(.08, .24), s.r.choice(WEAR)) for i in range(4) for j in range(2)]
    for x in (1.1, 2.1, W - 2.3, W - 1.2):                                     # 窓ぎわのマネキン
        c, l = s.r.sample(WEAR, 2); sk = [(.70, .68, .65), (.70, .68, .65), (.05, .05, .05)][v]; y = .85 + s.r.uniform(0, .3); s.box(x, y, .06, .7, .6, .12, WHITE if v < 2 else BLACK); [s.cyl(x + q * .09, y, .18, .05, .75, l, .085, 8) for q in (-1, 1)]; s.cyl(x, y, .85, .19 if s.r.random() < .5 else .26, .28, c, .15, 12); s.cyl(x, y, 1.13, .15, .32, c, .20, 12); s.cyl(x, y, 1.45, .20, .07, c, .06, 12); s.cyl(x, y, 1.52, .045, .08, sk, n=8); s.cyl(x, y, 1.60, .06, .10, sk, .08); s.cyl(x, y, 1.70, .08, .09, sk, .04); [s.cyl(x + q * .25, y, .86, .035, .56, c, .055, 8) for q in (-1, 1)]
    s.box(W - 1., 4.35, .06, 1.2, .5, .98, WOOD if v else WHITE)


def conveni(s, v):
    W = s.W; ac = [(.05, .38, .20), (.06, .22, .52), (.75, .33, .05)][v]; s.shell((.66, .67, .66), WHITE, part=True); s.panels(4, 4, 1.25, .2); s.box(W / 2, D - .12, 2.3, W, .06, .3, ac)
    s.box(W / 2 - .8, D - .4, .06, W - 1.8, .06, 2.15, (.80, .85, .88), 1)      # 冷蔵ケース(奥から光る)
    for k in range(5): s.box(W / 2 - .8, D - .62, .25 + k * .4, W - 1.8, .36, .02, GREY); s.goods(.2, W - 1.8, D - .66, .27 + k * .4, .28, PACK, (.065, .075), .12)
    for x in np.arange(.2, W - 1.6, .78): s.box(x, D - .84, .1, .04, .04, 2.1, GREY)
    for y in (2.2, 3.5): s.shelf(.9, W - 2.3, y - .2, 1.3, 4, PACK, WHITE, .34, -1); s.shelf(.9, W - 2.3, y + .2, 1.3, 4, PACK, WHITE, .34, 1)
    s.shelf(.5, W - 2.6, .75, 1.15, 3, PACK, WHITE, .35, -1, (.20, .23)); s.box(W - .95, 2.8, .06, .6, 3., .95, WHITE); s.box(W - .95, 2.8, 1.01, .7, 3.1, .04, ac); [s.box(W - .95, y, 1.05, .3, .35, .38, BLACK) for y in (2.2, 3.4)]; s.box(W - .95, 1.55, 1.05, .45, .45, .5, (.8, .55, .2), 1); s.shelf(W - 1.9, W - .2, D - .25, 2., 6, PACK, WHITE, .25, w=(.055, .06))


def izakaya(s, v):
    W = s.W; wood = [DWOOD, WOOD, (.20, .10, .06)][v]; s.shell([(.16, .11, .08), (.32, .22, .14), (.13, .13, .13)][v], [(.42, .33, .22), (.55, .47, .34), (.33, .06, .04)][v], [(.10, .06, .04), (.30, .20, .12), (.05, .05, .05)][v], s.H - .7, True)
    s.box(W / 2, 3.9, .06, W - 1.4, .5, 1.0, wood); s.box(W / 2, 3.75, 1.06, W - 1.3, .75, .05, WOOD); s.shelf(.6, W - .6, D - .22, 2.2, 5, [(.30, .16, .06), (.06, .14, .07), (.62, .60, .55), (.10, .07, .05), (.4, .08, .05)], wood, .25, w=(.08, .10), base=.8)
    for x in np.arange(1.1, W - .8, .7): s.cyl(x, 3.15, .70, .16, .06, (.4, .07, .05) if v == 2 else WOOD); s.cyl(x, 3.15, .06, .03, .64, BLACK, n=6); s.box(x, 3.7, 1.11, .3, .2, .03, BLACK); s.cyl(x + .2, 3.72, 1.11, .035, .13, (.70, .48, .12))
    for x in np.arange(.55, W - .3, .34): s.box(x, D - .10, 2.35, .16, .012, .5, (.72, .68, .52)); [s.box(x, D - .115, 2.42 + j * .11, .08, .006, .06, BLACK) for j in range(4)]       # 品書き
    for x in (1.4, 3.6, 5.8):
        s.box(x, 1.55, .68, 1.2, .75, .05, WOOD); [s.box(x + i * .5, 1.55 + j * .3, .06, .05, .05, .62, wood) for i in (-1, 1) for j in (-1, 1)]; [s.chair(x + i * .3, 1.55 + f * .65, 0 if f < 0 else math.pi, wood) for i in (-1, 1) for f in (-1, 1)]; s.pendant(x, 1.55, 1.95, .14, [(.55, .1, .04), BLACK, (.5, .4, .1)][v])
        [s.cyl(x + s.r.uniform(-.45, .45), 1.55 + s.r.uniform(-.25, .25), .73, *s.r.choice([(.035, .14, (.70, .48, .12)), (.09, .03, (.6, .6, .58)), (.06, .05, (.10, .12, .2))])) for _ in range(7)]
    for x in np.arange(.8, W, 1.1): s.cyl(x, .55, s.hc - .62, .10, .12, (.55, .10, .03), .16, 12, 1); s.cyl(x, .55, s.hc - .50, .16, .18, (.55, .10, .03), .16, 12, 1); s.cyl(x, .55, s.hc - .32, .16, .12, (.55, .10, .03), .10, 12, 1); s.cyl(x, .55, s.hc - .65, .10, .03, BLACK); s.cyl(x, .55, s.hc - .20, .10, .03, BLACK)
    s.spots(5, 2)


def salon(s, v):
    W = s.W; s.shell([(.58, .58, .56), (.36, .27, .18), (.50, .49, .46)][v], [WHITE, (.40, .46, .42), (.66, .60, .56)][v], part=True); s.panels(3, 3, .9, .3) if v != 1 else s.spots(6, 4)
    if v < 2:                                                                 # 美容室
        for x in np.arange(1.1, W - .6, 1.35): s.box(x, D - .13, .85, .85, .05, 1.35, (.62, .68, .70)); s.box(x, D - .17, 2.2, .85, .04, .05, (1, 1, 1), 1); s.box(x, D - .3, .80, .95, .35, .04, WOOD if v else WHITE); s.goods(x - .4, x + .2, D - .28, .84, .2, [(.1, .1, .1), (.7, .7, .7), (.3, .4, .35)], (.05, .07), .06); s.cyl(x, 4.05, .06, .28, .04, GREY); s.cyl(x, 4.05, .1, .05, .33, GREY); s.box(x, 4.05, .43, .56, .56, .13, BLACK); s.box(x, 3.80, .56, .52, .10, .52, BLACK); [s.box(x + q * .3, 4.08, .62, .06, .4, .05, BLACK) for q in (-1, 1)]
        s.box(1.5, 1.9, .06, 1.8, .55, 1., WOOD if v else WHITE); s.box(5., 1.2, .06, 1.9, .75, .40, (.36, .30, .24)); s.box(5., .9, .06, 1.9, .2, .75, (.36, .30, .24)); s.shelf(2.9, 4., 2.4, 1.7, 5, [(.7, .7, .68), (.15, .15, .15), (.55, .45, .3)], WHITE, .28, w=(.06, .08))
    else:                                                                     # 医院の待合
        s.box(5.6, 4.0, .06, 2.4, .6, 1.02, WOOD); s.box(5.6, 3.95, 1.08, 2.5, .72, .04, WHITE); s.box(5.2, 4.1, 1.12, .45, .05, .35, BLACK)
        for y in (1.4, 2.5, 3.6): s.box(2., y, .40, 2.8, .5, .10, (.30, .45, .45)); s.box(2., y - .22, .5, 2.8, .07, .4, (.30, .45, .45)); [s.box(x, y, .06, .05, .4, .34, GREY) for x in (.8, 2., 3.2)]
        for x in (1., 2., 3.): s.box(x, D - .1, 1.4, .6, .02, .8, s.r.choice([(.5, .65, .7), (.75, .68, .5), (.6, .72, .55)]))
        s.shelf(3.6, 4.3, D - .3, 1.2, 3, BOOK, WHITE, .3, w=(.2, .22)); s.box(5.6, D - .1, 1.5, 1.6, .02, .4, (.12, .35, .40))
    s.plant(W - .5, .7, 1.6)


def hotel(s, v):
    W = s.W; c = [(.32, .24, .17), (.14, .17, .22), (.40, .36, .30)][v]; s.shell(c, (.62, .57, .49), part=True, hc=s.H - .5); s.box(1.9, 3.3, .06, 1.9, 2., .42, (.70, .69, .66)); s.box(1.9, 3.3, .48, 1.94, 2.04, .14, (.75, .75, .73)); s.box(1.9, 2.6, .62, 1.96, .7, .03, c); [s.box(1.9 + q * .45, 4.05, .62, .65, .38, .14, (.78, .78, .76)) for q in (-1, 1)]
    s.box(1.9, D - .15, .06, 2.4, .1, 1.25, DWOOD); [(s.box(1.9 + q * 1.25, 4.3, .06, .4, .4, .5, DWOOD), s.cyl(1.9 + q * 1.25, 4.3, .56, .03, .25, BLACK), s.cyl(1.9 + q * 1.25, 4.3, .78, .15, .22, (1, .85, .6), .11, 12, 1)) for q in (-1, 1)]; s.box(1.9, D - .1, 1.6, 1., .03, .6, [(.45, .3, .15), (.6, .6, .55), (.15, .25, .3)][v]); s.box(.55, 1.4, .06, .75, .75, .42, c); s.box(.35, 1.4, .3, .2, .75, .5, c); s.cyl(1.3, 1.2, .55, .28, .03, WOOD, n=14); s.cyl(1.3, 1.2, .06, .03, .5, BLACK)
    for x0, n in ((.12, 7), (W - .85, 7)):                                    # 束ねたカーテン
        for k in range(n): s.cyl(x0 + k * .11, .30 + .04 * (k % 2), .08, .06, s.hc - .1, (.55, .50, .42), n=6)


MAKE = dict(office=office, cafe=cafe, book=book, apparel=apparel, conveni=conveni, izakaya=izakaya, salon=salon, hotel=hotel)
LIGHT = dict(office=(4300, 5600, 1.), cafe=(2700, 3300, .8), book=(3600, 4600, 1.05), apparel=(3300, 4300, 1.05), conveni=(5000, 5800, 1.5), izakaya=(2400, 2900, .75), salon=(4000, 5200, 1.1), hotel=(2600, 3000, .55))


def materials(night):
    """面の色(属性)で塗る。部屋の明かりは、天井からの柔らかい光を計算で足す(灯りを何万個も置かずに済ませるため)。物の色 = 部屋ごとの照明の色と強さ"""
    out = []
    for lamp in (0, 1):
        m, nt, o = bk.new_material('in_lamp' if lamp else 'in_room'); nb = bk.NB(nt); M = nb.m; at = nb.node('ShaderNodeAttribute'); at.attribute_name = 'Col'; oi = nb.node('ShaderNodeObjectInfo'); base = at.outputs['Color']; b = bk.principled(nt, Roughness=.55); nt.links.new(base, b.inputs['Base Color'])
        if lamp: e = nb.vscale(nb.vop('MULTIPLY', base, oi.outputs['Color']), 3.6)
        else:
            g = nb.node('ShaderNodeNewGeometry'); ao = nb.node('ShaderNodeAmbientOcclusion'); ao.samples = 4; ao.inputs['Distance'].default_value = .7; _, _, nz = nb.sep(g.outputs['Normal']); k = M('MULTIPLY', M('POWER', ao.outputs['AO'], 1.5), M('ADD', .62, M('MULTIPLY', nz, .38))); e = nb.vscale(nb.vop('MULTIPLY', base, oi.outputs['Color']), M('MULTIPLY', k, .72))
        nt.links.new(e, b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1. if night else .55; m.cycles.emission_sampling = 'NONE'; nt.links.new(b.outputs[0], o.inputs[0]); out.append(m)
    return out


def template(kind, v, H, mats):
    H = max(3.0, round(H / .4) * .4); key = (kind, v, H)
    if key not in TEMPL:
        s = Room(WIDTH.get(kind, 7.2), H, hash((v, len(kind), ord(kind[0])))); MAKE[kind](s, v); me = bpy.data.meshes.new('room_%s%d_%.1f' % key); me.from_pydata([tuple(map(float, p)) for p in s.V], [], s.F); a = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER'); n = [len(f) for f in s.F]; a.data.foreach_set('color', np.repeat(np.array(s.C, np.float32), n, 0).ravel()); me.polygons.foreach_set('material_index', np.array(s.M, np.int32)); [me.materials.append(m) for m in mats]; me.update(); TEMPL[key] = me
    return TEMPL[key], H


def kelvin(k):
    """おおよその光の色(線形)"""
    t = (k - 2400) / 3400; return np.array([1., .50 + .47 * t ** .8, .20 + .78 * t]) if t > 0 else np.array([1., .5, .2])


def floor_plan(bid, use, j, night):
    """建物の階ごとに、業種・型・明かりを1つに決める"""
    r = random.Random(bid * 1009 + j * 31); q = random.Random(bid * 77)
    kind = {'mix': r.choice(MIX), 'depart': 'apparel', 'food': r.choice(['izakaya', 'cafe', 'izakaya', 'salon', 'office', 'cafe']), 'qfront': ['cafe', 'book', 'book', 'cafe'][min(j // 3, 3)]}.get(use, use)
    lo, hi, k = LIGHT[kind]; p = dict(office=.58 if night else .86, hotel=.45).get(kind, .92 if night else .96); return kind, r.randrange(3), r.random() < p, kelvin(r.uniform(lo, hi)) * k * r.uniform(.8, 1.15)


def place(root, night, folks=(), people_near=70.):
    """rl.relief がためた壁(WALLS)の奥に部屋を並べる"""
    mats = materials(night); n = np_ = nl = 0; col = bpy.data.collections.new('Interiors'); bpy.context.scene.collection.children.link(col)
    ends = {}
    for w in WALLS: ends.setdefault((w['bid'], round(w['z0'], 1)), []).append(w)
    for w in WALLS:
        a, d, no, L = w['a'], w['d'], w['n'], w['L']; dep = max(.28 * D, min(D, w['depth'] * .47)); before = [q for q in ends[(w['bid'], round(w['z0'], 1))] if q is not w and math.dist(q['a'] + q['d'] * q['L'], a) < .5 and q['d'][0] * d[1] - q['d'][1] * d[0] > .5]; s0 = min(dep, L * .45) if before else 0.
        for j in range(w['nf']):
            street = w['use'] == 'shop'; kind, v, lit, c = floor_plan(w['bid'], 'mix' if street else w['use'], j, night); W = 7.2 if street else WIDTH.get(kind, 7.2); m = max(1, round((L - s0) / W)); sx = (L - s0) / m
            for i in range(m):
                r = random.Random(w['bid'] * 13 + i * 101 + j * 7 + int(abs(a[0]) * 3))
                if street: kind = r.choice(STREET); v = r.randrange(3); lit = True; lo, hi, k = LIGHT[kind]; c = kelvin(r.uniform(lo, hi)) * k * 1.15; W = 7.2
                elif kind == 'hotel': lit = r.random() < .45; c = kelvin(r.uniform(2600, 3000)) * .5
                me, H = template(kind, v, w['fh'], mats); p = a + d * (s0 + i * sx) - no * (w['rec'] + .04); dp = dep
                while dp > 1. and not all(inside(w['poly'], p + d * k - no * dp) for k in (.1, sx - .1)): dp *= .8          # とがった角で外へ突き出さない
                up = .16 if w['z0'] < 1 else 0.; o = bpy.data.objects.new('Room', me); o.location = (*p, w['z0'] + j * w['fh'] + up); o.rotation_euler = (0, 0, math.atan2(d[1], d[0])); o.scale = (sx / me_w(kind), dp / D, (w['fh'] - up) / H); e = c if lit else c * 0 + (.012 if night else .03); o.color = (*map(float, e), 1.); o.parent = root; col.objects.link(o); n += 1
                mid = p + d * sx / 2
                if lit and folks and kind != 'hotel' and math.hypot(*mid) < people_near + 60 and (street or r.random() < .5):      # 中の人
                    for _ in range(r.randint(1, 3)): q = p + d * r.uniform(.8, sx - .8) - no * dp * r.uniform(.22, .55); f = bpy.data.objects.new('Guest', r.choice(folks)); f.location = (*q, w['z0'] + j * w['fh'] + up + .06); f.rotation_euler = (0, 0, r.uniform(0, 6.3)); f.parent = root; col.objects.link(f); np_ += 1
                if night and street and math.hypot(*mid) < 130:              # 店の明かりが歩道にこぼれる
                    l = bpy.data.lights.new('shop', 'AREA'); l.shape = 'RECTANGLE'; l.size = sx * .8; l.size_y = 1.6; l.energy = 95 * float(c.mean()); l.color = tuple(c / c.max()); f = bpy.data.objects.new('ShopLight', l); f.location = (*(mid + no * (w['rec'] + .12)), w['z0'] + 2.2); f.rotation_euler = (-math.radians(60), 0, math.atan2(d[1], d[0])); f.parent = root; col.objects.link(f); f.visible_camera = False; f.visible_glossy = False; nl += 1
    print('SHIBUYA 内装', n, '部屋 / ひな形', len(TEMPL), '面', sum(len(m.polygons) for m in TEMPL.values()), '中の人', np_, '店の灯り', nl, flush=True)


def inside(P, q):
    c = False
    for (x0, y0), (x1, y1) in zip(P, np.roll(P, -1, 0)):
        if (y0 > q[1]) != (y1 > q[1]) and q[0] < (x1 - x0) * (q[1] - y0) / (y1 - y0) + x0: c = not c
    return c


def swatch(night):
    """確認用: 全ひな形を空中に並べる -> 画の中心"""
    ms = [bpy.data.materials['in_room'], bpy.data.materials['in_lamp']]
    for i, k in enumerate(MAKE):
        for v in range(3):
            me, H = template(k, v, 3.6, ms); o = bpy.data.objects.new('Swatch', me); o.location = ((i % 4) * 8., 0, 2000 + v * 4 + (12.6 if i < 4 else 0)); lo, hi, e = LIGHT[k]; o.color = (*map(float, kelvin((lo + hi) / 2) * e), 1); bpy.context.scene.collection.objects.link(o)
    return (15.6, 0, 2012.2)


def me_w(kind): return WIDTH.get(kind, 7.2)
