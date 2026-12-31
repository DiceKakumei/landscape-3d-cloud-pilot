"""
クトゥルフの落とし子(H・P・ラヴクラフト「狂気の山脈にて」1936年)。
原作の描写: 「タコの形をした、陸の種族」だけ。細部(色・いぼ・目・上げた2本の腕)は想像。
座標: いちばん下が z=0、正面は-Y、高さ約0.95。8本の腕は体と一体。three.js 側で、外側の頂点だけを動かして揺らす。
実行: gh workflow run model.yml -f script=mdl_starspawn -f tag=starspawn-v1
"""
import bpy, sys, os, math
sys.path.append(os.path.dirname(__file__))
from mdl_sculpt import *
TAU = 2 * math.pi


def mantle(bm):     # 頭(うしろへ少したおれた袋)
    tb(bm, [(0, -.02, .34), (0, -.01, .48), (0, .04, .64), (0, .11, .78)], prof(.165, .200, .235, .175), n=70, segs=48, side=SX)
    ball(bm, (0, .07, .68), .225, (1.08, 1.05, 1.0)); ball(bm, (0, 0, .30), .19, (1.1, 1.05, .75))
def brow(bm):       # 目のまわりのふくらみ
    for s in (-1, 1): ball(bm, (s * .125, -.135, .465), .088, (1, .95, 1)); tb(bm, [(s * .06, -.215, .535), (s * .14, -.215, .565), (s * .215, -.13, .545)], prof(.022, .032, .020), n=20, segs=14, side=SZ)


ARM = []
for i in range(8):
    a = -TAU / 4 + (i + .5) * TAU / 8; up = i in (0, 7); c, q = math.cos(a), math.sin(a); k = 1 if i < 4 else -1; w = .05 * k * (1 + (i % 2) * .5)
    P = lambda r, z, t=0, c=c, q=q: V((c * r - q * t, q * r + c * t, z))
    ARM.append([V((x * (1 if c > 0 else -1), y, z)) for x, y, z in ((.05, -.08, .30), (.17, -.19, .26), (.32, -.25, .26), (.45, -.25, .37), (.50, -.23, .52), (.46, -.22, .64), (.39, -.22, .61))] if up else
               [P(.08, .28), P(.22, .22), P(.34, .10, w * .4), P(.46, .048, w * 1.6), P(.58, .040, w * 3.2), P(.66, .055, w * 2.2), P(.65, .095, w * .8), P(.60, .085, w * .6)])
def arms(bm):
    for p in ARM: tb(bm, p, prof(.105, .092, .074, .056, .040, .028, .018), n=90, segs=22, side=SZ)
def suckers(bm):    # 上げた2本の腕の、内がわの吸盤
    for i in (0, 7):
        p = ARM[i]
        for j in range(12):
            t = 1.5 + j * .37; n = min(int(t), len(p) - 2); f = t - n; b = p[n].lerp(p[n + 1], f); r = float(np.interp(t / 6, np.linspace(0, 1, 7), (.105, .092, .074, .056, .040, .028, .018)))
            ball(bm, b + V((0, -r * .90, 0)), r * .44, (1, .55, 1))


def disp(p, n):
    if n == "sucker": return 0
    d = noise.voronoi(p * 13)[0][0]; top = min(1, max(0, (p.z - .50) * 5)) if n == "mantle" else .25
    return .013 * max(0, 1 - (d / .40) ** 2) * top + .007 * noise.noise(p * 7) + .002 * noise.noise(p * 26)


def col(names):
    def f(p, i):
        n = names[i]; k = .5 + .8 * noise.noise(p * 4.2); q = noise.noise(p * 12)
        if n == "sucker": return mix((236, 214, 170), (214, 178, 142), k)
        c = mix((66, 158, 128), (34, 112, 106), k); c = mix(c, (24, 74, 92), max(0, q - .1) * 2.2)
        if n == "mantle": d = noise.voronoi(p * 13)[0][0]; c = mix(c, (150, 208, 132), .8 * max(0, 1 - (d / .40) ** 2) * min(1, max(0, (p.z - .50) * 5)))
        if n == "brow": c = mix(c, (112, 190, 140), .45)
        r = math.hypot(p.x, p.y)
        return mix(c, (150, 206, 150), min(.6, max(0, r - .40) * 2.2)) if n == "arm" else c
    return f


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, names = fuse("starspawn", [("mantle", mantle), ("brow", brow), ("arm", arms), ("sucker", suckers)], .0095, 3, disp)
    paint_obj(o, col(names)); E = []
    for s in (-1, 1):
        d = V((s * .34, -1, .02)).normalized(); c = V((s * .135, -.172, .468))
        e = part("eye", lambda bm: ball(bm, c, .066)); e.name = f"eye{s}"; E.append((e, (250, 190, 60), .5))
        u = V((0, 0, 1)); x = d.cross(u).normalized()
        g = part("pupil", lambda bm: tb(bm, [c + d * .060 - x * .030, c + d * .0665, c + d * .060 + x * .030], prof(.006, .0125, .006), n=16, segs=12, side=SZ)); g.name = f"pupil{s}"; E.append((g, (22, 16, 20), 0))
        for z in (e, g):
            for p in z.data.polygons: p.use_smooth = True
    finish(o, E, rough=.45)
