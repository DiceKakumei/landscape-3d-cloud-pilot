"""
ボクルグの像(ラヴクラフト「サルナスを見舞った災厄」1920年)。海の緑の石に彫った、大きな水トカゲの神。原文は姿をそれ以上書かない。
要点: 神像らしく正面を向いて座る / 大きな口と飛び出た目、イモリのような背びれ / 尾が台の前まで巻く。彫りのうろこ。
座標: 台の底が z=0、正面は-Y。高さ約0.95。
実行: gh workflow run model.yml -f script=mdl_bokrug -f tag=bokrug-v1
"""
import bpy, sys, os, math
sys.path.append(os.path.dirname(__file__))
from mdl_sculpt import *
T = .10
SPINE = [(0, .20, T + .10), (0, .19, T + .25), (0, .12, T + .42), (0, .04, T + .56), (0, -.01, T + .68)]


def torso(bm):
    tb(bm, [(0, .12, T + .11), (0, .10, T + .24), (0, .04, T + .40), (0, -.01, T + .54), (0, -.03, T + .66)], prof(.150, .165, .140, .105, .088), n=80, segs=36, side=SX)
    ball(bm, (0, -.02, T + .25), .135, (1.0, .85, 1.25))


def head(bm):   # 横に広く平たい、イモリに似た頭
    ball(bm, (0, -.04, T + .735), .105, (1.18, 1.05, .80)); tube(bm, [(0, -.06, T + .735), (0, -.17, T + .725), (0, -.255, T + .708)], prof(.112, .106, .080), n=40, segs=32, flat=.50, side=SX); ball(bm, (0, -.252, T + .708), .079, (1, .55, .50))
    for s in (-1, 1): tb(bm, [(s * .045, -.255, T + .735), (s * .062, -.17, T + .775), (s * .088, -.08, T + .805), (s * .098, -.01, T + .780)], prof(.010, .018, .022, .012), n=30, segs=14, side=SX); ball(bm, (s * .024, -.292, T + .728), .012)


def jaw(bm):
    tube(bm, [(0, -.03, T + .672), (0, -.14, T + .644), (0, -.222, T + .634)], prof(.098, .092, .068), n=40, segs=32, flat=.36, side=SX); ball(bm, (0, -.220, T + .634), .067, (1, .55, .36)); ball(bm, (0, -.08, T + .625), .060, (1.1, 1.1, .8))


def eyes(bm):
    for s in (-1, 1): ball(bm, (s * .094, -.090, T + .778), .034)


def teeth(bm):
    for s in (-1, 1):
        for i in range(6): y = -.262 + i * .030; x = s * (.058 + .0085 * i); tube(bm, [(x, y, T + .700), (x, y - .003, T + .684), (x, y - .002, T + .664)], prof(.0085, .006, .001), n=8, segs=10, side=SX)


def crest(bm):   # 頭から尾の付け根まで、ぎざぎざの背びれ
    P = L.catmull([V((0, -.03, T + .80))] + [V(p) + V((0, .10, .02)) for p in SPINE[::-1]], 40)
    for i, p in enumerate(P):
        a = .5 + .5 * math.sin(math.pi * i / 39); d = V((0, .55, .85 - i * .018)).normalized()
        tube(bm, [p - d * .05, p + d * .03 * a, p + d * (.035 + .065 * a) * (1 + .38 * math.cos(i * 2 * math.pi / 4.9))], prof(.020, .016, .007), n=24, segs=14, flat=.75, side=SY)
    for s in (-1, 1):   # 頬の後ろの、えらのひれ
        for k, (y, z) in enumerate(((.115, .050), (.135, -.010), (.105, -.065))): b = V((s * .095, -.01, T + .715 - k * .018)); tube(bm, [b, b + V((s * .055, .03, z * .5)), b + V((s * .125, .055, z))], prof(.022, .019, .002), n=24, segs=14, flat=.55, side=SY)


def legs(bm):
    for s in (-1, 1):
        tb(bm, [(s * .095, -.02, T + .50), (s * .180, -.03, T + .34), (s * .155, -.13, T + .18), (s * .150, -.150, T + .045)], prof(.060, .050, .042, .038), n=60, segs=22, side=SX)
        tb(bm, [(s * .10, .10, T + .13), (s * .235, .01, T + .19), (s * .245, -.045, T + .15)], prof(.095, .085, .060), n=40, segs=24, side=SX); tb(bm, [(s * .245, -.045, T + .15), (s * .265, .06, T + .055), (s * .270, -.03, T + .030)], prof(.055, .042, .034), n=40, segs=22, side=SX)


def toes(bm, claw):
    for s in (-1, 1):
        for (x, y), sp in (((.150, -.150), .036), ((.272, -.03), .030)):
            for k in range(4):
                u = (k - 1.5) / 1.5; a = V((s * x, y, T + .026)); q = a + V((s * u * sp * 1.5, -.085 + .018 * abs(u), -.008))
                if not claw: tb(bm, [a + V((s * u * .018, 0, 0)), a.lerp(q, .55) + V((0, 0, .012)), q], prof(.021, .017, .014), n=20, segs=12, side=SX)
                else: tube(bm, [q + V((0, .006, .002)), q + V((s * u * .006, -.024, .004)), q + V((s * u * .010, -.045, -.012))], prof(.0125, .009, .001), n=16, segs=12, side=SX)


def tail(bm):   # 後ろから右へまわり、前へ巻きこむ
    tube(bm, [(0, .19, T + .10), (.14, .275, T + .075), (.315, .19, T + .055), (.375, .00, T + .046), (.315, -.19, T + .040), (.16, -.275, T + .034), (.00, -.285, T + .028), (-.12, -.262, T + .024)], prof(.105, .086, .066, .054, .044, .034, .024, .004), n=200, segs=24, side=SZ)


def disp(p, n):
    if n in ("claw", "tooth"): return 0
    if n == "eye": return -.0030 * (abs(p.x) > 0 and abs(p.z - T - .772) < .0065)          # 横長の瞳の溝
    if n == "crest": return .0016 * noise.noise(p * 30)
    if n in ("torso",) and p.y < -.05 + .1 * (T + .5 - p.z) and abs(p.x) < .085: return -.0055 * (math.sin(p.z * 170) > .78)   # 腹の横板
    return (.0050 if n in ("torso", "leg", "tail") else .0026) * (scales(p, 27 if n in ("torso", "leg", "tail") else 48) - .6) - .0035 * max(0, 1 - abs(noise.noise(p * 4.3)) * 26) + .0012 * noise.noise(p * 20)


def col(names):
    def f(p, i):
        n = names[i]; k = .5 + .8 * noise.noise(p * 5 + V((4, 1, 8))); c = mix((70, 146, 128), (26, 84, 82), k)
        if n not in ("claw", "tooth", "eye", "crest", "block"): c = mix((16, 58, 56), c, .3 + .7 * scales(p, 27 if n in ("torso", "leg", "tail") else 48))
        if n in ("claw", "tooth"): c = (168, 214, 190)
        if n == "eye": c = (190, 226, 170) if abs(p.z - T - .772) > .0065 else (14, 40, 38)
        v = abs(noise.noise(p * 3.2 + V((7, 7, 2))))
        if v < .022: c = mix(c, (150, 200, 178), .6)          # 白い石目
        m = noise.noise(p * 11 + V((1, 9, 3))) + .55 * max(0, 1 - p.z / .22)
        return mix(c, (74, 78, 46), (m - .42) * 2.4)      # 沼の泥と苔
    return f


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, names = fuse("bokrug", [("torso", torso), ("head", head), ("jaw", jaw), ("eye", eyes), ("tooth", teeth), ("crest", crest), ("leg", legs), ("toe", lambda b: toes(b, 0)), ("claw", lambda b: toes(b, 1)), ("tail", tail)], .0044, 5, disp)
    paint_obj(o, col(names))
    b, _ = fuse("block", [("block", lambda bm: (box(bm, (-.42, -.36, 0), (.42, .36, T * .55), .012), box(bm, (-.39, -.335, T * .4), (.39, .335, T + .004), .010)))], .007, 1, lambda p, n: .0010 * noise.noise(p * 24) - .004 * max(0, 1 - abs(noise.noise(p * 4.3)) * 26))
    paint_obj(b, col(["block"] * len(b.data.vertices)))
    for x in L.sc().objects: x.select_set(x in (o, b))
    bpy.context.view_layer.objects.active = o; bpy.ops.object.join(); finish(o, rough=.5)
