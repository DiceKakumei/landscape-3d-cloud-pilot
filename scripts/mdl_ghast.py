"""
ガスト(H・P・ラヴクラフト「未知なるカダスを夢に求めて」1926〜27年執筆、1943年刊)。
原作の描写: 小さな馬くらい / カンガルーのように長い後ろ足で跳ねる / 硬くとがったひづめ / かさぶただらけの不健康な肌 / 鼻もひたいも無いのに、妙に人間らしい顔 / 黄色がかった赤い目。細部は想像。
座標: 足元が z=0、正面は-Y、高さ約1.0。
実行: gh workflow run model.yml -f script=mdl_ghast -f tag=ghast-v1
"""
import bpy, sys, os, math, random
sys.path.append(os.path.dirname(__file__))
from mdl_sculpt import *
HC = V((0, -.300, .880)); EYE = [V((s * .050, -.392, .915)) for s in (-1, 1)]; M = V((0, -.405, .822))
LIPU = [(-.074, -.352, .826), (-.045, -.398, .838), (0, -.416, .842), (.045, -.398, .838), (.074, -.352, .826)]
LIPL = [(-.074, -.352, .824), (-.046, -.392, .796), (0, -.408, .786), (.046, -.392, .796), (.074, -.352, .824)]


def trunk(bm):
    tb(bm, [(0, .22, .47), (0, .12, .54), (0, -.02, .63), (0, -.13, .72), (0, -.18, .78)], prof(.125, .160, .165, .150, .095), n=70, segs=36, side=SX)
    ball(bm, (0, -.09, .66), .14, (1.12, .95, 1.1)); ball(bm, (0, .25, .47), .10, (1, 1, 1))
    tb(bm, [(0, -.14, .75), (0, -.21, .82), (0, -.27, .86)], prof(.100, .080, .080), n=30, segs=24, side=SX)


def spine(bm):   # 背骨のでっぱり
    C = L.catmull([V(p) for p in ((0, .31, .55), (0, .16, .695), (0, .0, .795), (0, -.12, .865), (0, -.22, .905))], 60)
    for i in range(4, 58, 6): ball(bm, C[i], .024, (.8, 1.15, .9))


def head(bm):   # 目の上がすぐ平らに終わる頭と、長いあご
    ball(bm, HC, .100, (.98, 1.02, .66)); ball(bm, HC + V((0, -.040, -.050)), .078, (.98, .98, .92)); ball(bm, HC + V((0, .05, -.02)), .080, (1, 1, .75))
    for s in (-1, 1): ball(bm, (s * .062, -.355, .870), .034, (1, .9, .8))   # ほお骨


def brow(bm): tb(bm, [(-.088, -.350, .932), (-.050, -.398, .941), (0, -.402, .934), (.050, -.398, .941), (.088, -.350, .932)], prof(.015, .020, .016, .020, .015), n=50, segs=16, side=SZ)
def lid(bm):
    for s in (-1, 1): tb(bm, [(s * .024, -.402, .893), (s * .052, -.408, .886), (s * .082, -.378, .893)], prof(.008, .011, .008), n=24, segs=12, side=SZ)
def lips(bm): tb(bm, LIPU, prof(.008, .011, .012, .011, .008), n=50, segs=14, side=SZ); tb(bm, LIPL, prof(.008, .013, .015, .013, .008), n=50, segs=14, side=SZ)
def maw(bm): ball(bm, (0, -.372, .816), .050, (1.32, .62, .52))


def teeth(bm):   # 人のように並んだ歯
    for P, d, n in ((LIPU, -1, 9), (LIPL, 1, 8)):
        C = L.catmull([V(p) for p in P], 60)
        for j in range(n):
            p = C[round(9 + 42 * j / (n - 1))]; q = V((p.x * .93, p.y + .010, p.z + d * .006)); tube(bm, [q, q + V((0, 0, d * .010)), q + V((0, -.001, d * .018))], prof(.0068, .0066, .0045), n=8, segs=8, side=SX)


def thigh(bm):
    for s in (-1, 1): tb(bm, [(s * .115, .20, .47), (s * .175, .07, .42), (s * .200, -.07, .335)], prof(.125, .118, .072), n=40, segs=28, side=SX)
def leg(bm):
    for s in (-1, 1):
        tb(bm, [(s * .200, -.07, .335), (s * .198, .08, .255), (s * .192, .215, .185)], prof(.070, .058, .040), n=40, segs=22, side=SX)
        tb(bm, [(s * .192, .220, .185), (s * .190, .10, .120), (s * .190, -.015, .088)], prof(.042, .034, .038), n=40, segs=20, side=SX)
def arm(bm):
    for s in (-1, 1): tb(bm, [(s * .125, -.13, .70), (s * .185, -.115, .585), (s * .165, -.225, .520), (s * .150, -.275, .515)], prof(.060, .043, .031, .031), n=50, segs=20, side=SX)
def hoof(bm):   # 先のとがったひづめ
    for s in (-1, 1):
        for x in (-1, 1):
            tube(bm, [(s * .190 + x * .020, -.005, .092), (s * .190 + x * .024, -.055, .062), (s * .190 + x * .017, -.125, .010)], prof(.034, .034, .006), n=24, segs=18, side=SX); ball(bm, (s * .190 + x * .022, -.030, .036), .034, (.9, 1.15, 1.0))
            tube(bm, [(s * .150 + x * .012, -.268, .520), (s * .149 + x * .015, -.310, .502), (s * .147 + x * .008, -.362, .462)], prof(.022, .021, .003), n=20, segs=14, side=SX)


def disp(p, n):
    if n == "hoof": return .0015 * math.sin(p.z * 260)
    if n in ("maw", "lid", "lips"): return .001 * noise.noise(p * 30)
    k = .35 if n in ("head", "brow") else 1; d = noise.voronoi(p * 15)[0][0]; r = 0
    if n == "trunk" and -.22 < p.y < .14 and abs(p.x) > .06: r = .0065 * math.sin(95 * (p.y * .8 + p.z * .35))   # あばら
    return r + k * (.0085 * max(0, 1 - (d / .38) ** 2) * (noise.noise(p * 5) > -.05) + .007 * noise.noise(p * 9) + .0022 * noise.noise(p * 34))


def col(names):
    def f(p, i):
        n = names[i]; k = .5 + .8 * noise.noise(p * 5)
        if n == "maw": return (70, 18, 26)
        if n == "hoof": return mix((58, 48, 52), (96, 82, 78), k)
        if n == "lips": return mix((176, 96, 92), (150, 78, 84), k)
        c = mix((208, 196, 160), (176, 170, 142), k); c = mix(c, (150, 130, 134), max(0, noise.noise(p * 12)) * 1.1)
        d = noise.voronoi(p * 15)[0][0]; q = max(0, 1 - (d / .38) ** 2) * (noise.noise(p * 5) > -.05)
        if n not in ("head", "brow", "lid"): c = mix(c, (150, 78, 62), .80 * q)   # かさぶた
        elif n != "lid": c = mix(c, (170, 104, 88), .30 * q)
        if n == "lid": c = mix(c, (150, 90, 90), .6)
        if n == "leg": c = mix(c, (110, 92, 92), max(0, .20 - p.z) * 3.2)
        return c
    return f


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, names = fuse("ghast", [("trunk", trunk), ("trunk", spine), ("head", head), ("brow", brow), ("lid", lid), ("lips", lips), ("maw", maw), ("thigh", thigh), ("leg", leg), ("arm", arm), ("hoof", hoof)], .0070, 3, disp)
    paint_obj(o, col(names)); E = []
    t = part("teeth", teeth); E.append((t, (240, 226, 178), 0))
    for i, e in enumerate(EYE):
        a = part("eye", lambda bm: ball(bm, e, .0235)); a.name = f"eye{i}"; b = part("pupil", lambda bm: ball(bm, e + V((0, -.0195, -.001)), .0085, (.75, .6, 1.25))); b.name = f"pupil{i}"; E += [(a, (255, 122, 30), .9), (b, (40, 10, 10), 0)]
    for x, *_ in E:
        for p in x.data.polygons: p.use_smooth = True
    finish(o, E, rough=.75)
