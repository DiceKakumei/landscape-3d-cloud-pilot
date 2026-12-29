"""
月棲獣(H・P・ラヴクラフト「未知なるカダスを夢に求めて」1943年)。
原作の描写: 灰色がかった白の、大きなぬめる体 / 自由にふくらみ縮む / 主な形は、目の無いヒキガエルのよう / 短いピンクの触手のかたまりが、ふるえながら、先の丸いぼんやりした鼻づらの端に付く / 強い前足。細部は想像。
座標: いちばん下が z=0、正面は-Y、高さ約0.75。触手は1本ずつ別の物(tent*)にして、three.js 側で動かせるようにする。
実行: gh workflow run model.yml -f script=mdl_moonbeast -f tag=moonbeast-v1
"""
import bpy, sys, os, math, random
sys.path.append(os.path.dirname(__file__))
from mdl_sculpt import *
TAU = 2 * math.pi; rnd = random.Random(5)
SN = V((0, -.50, .47)); D = V((0, -.96, -.18)).normalized()          # 鼻づらの端と、その向き


def trunk(bm):
    tb(bm, [(0, .36, .20), (0, .20, .31), (0, -.02, .43), (0, -.22, .49), (0, -.38, .485), tuple(SN - D * .05)], prof(.150, .285, .315, .255, .185, .135), n=80, segs=48, side=SX)
    ball(bm, (0, .06, .26), .31, (1.12, 1.12, .80)); ball(bm, (0, -.20, .36), .22, (1.12, .95, .85))          # 腹とのどの袋


def legs(bm):
    for s in (-1, 1):
        tb(bm, [(s * .20, -.12, .34), (s * .36, -.14, .27), (s * .43, -.22, .15), (s * .38, -.34, .055)], prof(.115, .098, .080, .070), n=40, segs=24, side=SY)
        ball(bm, (s * .30, .27, .22), .20, (.82, 1.15, 1.0)); tb(bm, [(s * .34, .38, .13), (s * .45, .22, .09), (s * .44, .04, .055)], prof(.095, .080, .066), n=30, segs=20, side=SZ)
def paws(bm):
    for s in (-1, 1):
        for x, y, a0, l, r in ((.38, -.34, -96, .150, .040), (.44, .02, -80, .165, .036)):
            ball(bm, (s * x, y, .045), .075, (1, 1.05, .60))
            for j in range(4):
                a = math.radians(a0 + (j - 1.5) * 31); c, q = math.cos(a), math.sin(a); e = (s * x + s * c * l, y + q * l, .034)
                tb(bm, [(s * x + s * c * .03, y + q * .03, .050), (s * x + s * c * l * .6, y + q * l * .6, .050), e], prof(r * .85, r * .72, r * .9), n=16, segs=14, side=SZ); ball(bm, e, r * 1.12, (1, 1, .85))


BUMP = []
for i in range(46):
    a, h = rnd.uniform(0, TAU), rnd.uniform(-.1, 1); BUMP.append((a, h, rnd.uniform(.016, .036)))
def warts(bm):   # 背中の、なめらかないぼ
    for a, y, r in BUMP:
        t = .15 + .7 * (y + .1) / 1.1; yy = .30 - .62 * t; w = .27 * math.sin(math.pi * (.18 + .66 * t)) + .03; k = math.sin(a) * 1.05; z = .30 + .20 * math.sin(math.pi * min(1, t * .75 + .1)); ball(bm, (w * math.sin(k), yy, z + w * math.cos(k) * .92), r, (1, 1, .7))
def rim(bm):     # 触手の根もとの、うすい縁
    x = D.orthogonal().normalized(); y = D.cross(x); tube(bm, [SN - D * .012 + (x * math.cos(TAU * i / 20) + y * math.sin(TAU * i / 20)) * .108 for i in range(21)], lambda t: .024 + .005 * math.sin(TAU * 10 * t), n=100, segs=12, side=tuple(D))
def face(bm): ball(bm, SN + D * .012, .104, (1, .55, 1))


def tent(i):
    x = D.orthogonal().normalized(); y = D.cross(x); a = i * 2.39996; r = .098 * math.sqrt((i + .5) / 22); u = x * math.cos(a) + y * math.sin(a); l = .150 + .045 * ((i * 7) % 5) / 4; b = SN + D * .03 + u * r; o = r / .098
    def f(bm): tb(bm, [b, b + D * l * .45 + u * l * .22 * o, b + D * l * .82 + u * l * (.62 * o) + V((0, 0, .02)), b + D * l * 1.0 + u * l * (1.0 * o) + V((0, 0, .055))], prof(.0205, .0175, .0145, .0125), n=22, segs=12, side=SX); ball(bm, b + D * l * 1.0 + u * l * o + V((0, 0, .055)), .0165)
    return f


def disp(p, n):
    if n in ("trunk", "leg"):
        w = .0; t = p - V((0, -.10, .40))
        if p.y < .0 and p.z < .46: w = .0065 * math.sin(70 * (p.z + .35 * abs(p.x)) + 2 * noise.noise(p * 6)) * min(1, (.46 - p.z) * 6)   # のどと胸のたるみ
        return w + .009 * noise.noise(p * 7) + .003 * noise.noise(p * 24)
    return .003 * noise.noise(p * 24)


def col(names):
    def f(p, i):
        n = names[i]; k = .5 + .8 * noise.noise(p * 4.5); q = noise.noise(p * 13)
        if n == "face": return mix((206, 112, 134), (166, 74, 104), k)
        if n == "rim": return mix((226, 158, 172), (196, 126, 146), k)
        c = mix((224, 226, 222), (176, 182, 188), k); c = mix(c, (150, 146, 172), max(0, q - .12) * 2.4)      # 灰白の地に、うすい藤色のしみ
        if n == "wart": c = mix(c, (238, 236, 226), .55)
        if n == "paw": c = mix(c, (206, 170, 180), .45)
        return mix(c, (128, 134, 146), max(0, .30 - p.z) * 1.5)
    return f


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, names = fuse("moonbeast", [("trunk", trunk), ("leg", legs), ("paw", paws), ("wart", warts), ("rim", rim), ("face", face)], .0088, 4, disp)
    paint_obj(o, col(names)); T = []
    for i in range(22):
        t = part("tent", tent(i)); t.name = f"tent{i}"
        for p in t.data.polygons: p.use_smooth = True
        T.append((t, ((232, 122, 150), (244, 150, 172), (220, 104, 138))[i % 3], 0))
    finish(o, T, rough=.38)
