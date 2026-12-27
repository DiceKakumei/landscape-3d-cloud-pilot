"""
ガグ(H・P・ラヴクラフト「未知なるカダスを夢に求めて」1926〜27年執筆、1943年刊)。
原作の描写: 毛深い巨人(背丈20フィート) / 黒い毛の腕1本に、短い前腕が2本ずつ付き、それぞれに大きな爪の手 / たるほどの頭 / 桃色の目が左右に2インチ飛び出し、上に毛の生えた骨の出っぱり / 頭の上から下まで縦に開く口と、黄色い牙。
座標: 足元が z=0、正面は-Y、高さ約1.0(=6m)。
実行: gh workflow run model.yml -f script=mdl_gug -f tag=gug-v1
"""
import bpy, sys, os, math, random
sys.path.append(os.path.dirname(__file__))
from mdl_sculpt import *
HC = V((0, -.10, .865)); EYE = [V((s * .168, -.150, .900)) for s in (-1, 1)]
LIP = lambda s: [(0, -.150, .985), (s * .046, -.200, .948), (s * .070, -.218, .870), (s * .048, -.200, .786), (0, -.160, .742)]


def torso(bm):
    tb(bm, [(0, .02, .40), (0, .01, .50), (0, .0, .62), (0, -.02, .74), (0, -.05, .80)], prof(.125, .135, .150, .150, .09), n=70, segs=32, flat=.78, side=SX)
    tb(bm, [(-.18, .0, .735), (0, .0, .775), (.18, .0, .735)], prof(.075, .095, .075), n=50, segs=24, side=SZ); ball(bm, (0, .06, .70), .12, (1.2, .8, 1.1))


def head(bm): ball(bm, HC, .100, (1.08, 1.05, 1.24)); ball(bm, (0, -.04, .80), .085, (1.2, 1, 1))


def brow(bm):
    for s in (-1, 1): tb(bm, [(s * .07, -.145, .935), (s * .115, -.155, .935), (s * .176, -.158, .932)], prof(.022, .024, .013), n=24, segs=16, side=SZ); tb(bm, [(s * .08, -.12, .893), (s * .150, -.143, .900)], prof(.030, .024), n=16, segs=16, side=SZ)


def lips(bm):
    for s in (-1, 1): tube(bm, LIP(s), prof(.012, .019, .021, .019, .012), n=60, segs=16, side=SY)


def maw(bm): ball(bm, (0, -.168, .866), .05, (1.3, .62, 2.1))


def teeth(bm):
    for s in (-1, 1):
        C = L.catmull([V(p) for p in LIP(s)], 40)
        for j, i in enumerate(range(6 if s < 0 else 9, 35, 6)):
            p = C[i] + V((-s * .008, -.006, 0)); w = min(1, abs(C[i].x) / .05); l = (.056 if j % 2 else .072) * w
            tube(bm, [p + V((s * .012, 0, 0)), p + V((-s * l * .5, -.012, 0)), p + V((-s * l, -.010, -.004))], prof(.0135, .0085, .001), n=10, segs=8, side=SZ)


ARM = {s: (V((s * .19, .0, .735)), V((s * .325, -.03, .600))) for s in (-1, 1)}
FORE = {(s, k): (V((s * .415, -.115, .735)) if k else V((s * .365, -.175, .470))) for s in (-1, 1) for k in (0, 1)}
def arms(bm):
    for s, (a, b) in ARM.items():
        tb(bm, [a, a.lerp(b, .5) + V((s * .012, 0, .012)), b], prof(.074, .064, .056), n=40, segs=22, side=SY)
        for k in (0, 1): tb(bm, [b, b.lerp(FORE[s, k], .55), FORE[s, k]], prof(.050, .040, .034), n=30, segs=20, side=SX)


def paws(bm, claw):
    for (s, k), p in FORE.items():
        d = (p - ARM[s][1]).normalized(); x = V(SX) if not k else V((.8, 0, -.6 * s)).normalized(); x = (x - d * x.dot(d)).normalized(); f = V((0, -1, 0))
        if not claw: ball(bm, p + d * .030, .044, (1.15, .85, 1.05))
        for u in (-1.5, -.5, .5, 1.5):
            a = p + d * .045 + x * u * .023; b = a + (d + x * u * .22).normalized() * .046 + f * .012; c = b + (d + x * u * .12).normalized() * .050 + f * .032
            if not claw: tb(bm, [a, b], prof(.0175, .0145), n=12, segs=12, side=SY)
            else: tube(bm, [b - (b - a) * .2, b.lerp(c, .5) + V((0, .006, 0)), c], prof(.0120, .0085, .001), n=14, segs=10, side=SX)


def legs(bm):
    for s in (-1, 1): tb(bm, [(s * .080, .02, .42), (s * .115, -.035, .25), (s * .115, .02, .10), (s * .118, .0, .045)], prof(.098, .078, .056, .052), n=60, segs=24, side=SX)


def feet(bm, claw):
    for s in (-1, 1):
        if not claw: ball(bm, (s * .120, -.035, .034), .058, (1.05, 1.45, .58))
        for u in (-1, 0, 1):
            a = V((s * .120 + u * .034, -.095, .026)); b = a + V((u * .006, -.032, -.002))
            if not claw: tb(bm, [a, b], prof(.022, .019), n=10, segs=12, side=SX)
            else: tube(bm, [b, b + V((0, -.024, -.001)), b + V((0, -.046, -.017))], prof(.0135, .010, .001), n=12, segs=10, side=SX)


FUR = {"torso": .062, "arm": .048, "leg": .052, "head": .040, "brow": .026}
def tufts(o, names, n=5200):   # 毛束: 細い四角すい。表面の向きと下向きの間へ寝かせる
    rnd = random.Random(7); A = [(v.co.copy(), v.normal.copy(), nm) for v, nm in zip(o.data.vertices, names) if nm in FUR]; bm = bmesh.new()
    for p, q, nm in rnd.sample(A, min(n, len(A))):
        if nm == "head" and p.y < -.165 and abs(p.x) < .075: continue
        if min((p - e).length for e in EYE) < .034 or p.z < .075: continue
        l = FUR[nm] * rnd.uniform(.7, 1.35); d = (q * (1.0 if nm == "brow" else .55) + V((rnd.uniform(-.25, .25), rnd.uniform(-.2, .2), -.85 if nm != "brow" else -.1))).normalized(); s = d.orthogonal().normalized(); t = d.cross(s); r = l * .17; R = []
        for k, (h, w) in enumerate(((-.12, 1), (.45, .72))): c = p + d * l * h + q * (.006 if k else -.002); R.append([bm.verts.new(c + (s * math.cos(a) + t * math.sin(a)) * r * w) for a in (0, PI2 / 4, PI2 / 2, PI2 * .75)])
        e = bm.verts.new(p + d * l - q * .004)
        for i in range(4): j = (i + 1) % 4; bm.faces.new((R[0][i], R[0][j], R[1][j], R[1][i])); bm.faces.new((R[1][i], R[1][j], e))
    return L.obj_from_bm("tuft", bm, subsurf=0)


PI2 = 2 * math.pi
def disp(p, n): return 0 if n in ("tooth", "claw", "maw") else .0030 * noise.noise(p * 16) + .0012 * noise.noise(p * 50)


def col(names, base):
    def f(p, i):
        n = names[i] if i < base else "tuft"; k = .5 + .8 * noise.noise(p * 6)
        if n in ("tooth", "claw"): return mix((214, 178, 84), (150, 112, 50), k * .7) if n == "tooth" else mix((74, 62, 52), (34, 28, 28), k)
        if n == "maw": return mix((26, 4, 8), (110, 22, 30), min(1, abs(p.x) / .034))
        if n == "lip": return mix((86, 40, 48), (56, 26, 34), k)
        if n in ("paw", "foot"): return mix((70, 54, 62), (44, 34, 42), k)
        if n == "tuft": return mix((20, 17, 24), (62, 53, 68), max(0, min(1, ((i - base) % 9) / 8 * .75 + k * .3)))
        return mix((40, 34, 44), (62, 54, 66), k)
    return f


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, names = fuse("gug", [("torso", torso), ("head", head), ("brow", brow), ("lip", lips), ("maw", maw), ("tooth", teeth), ("arm", arms), ("paw", lambda b: paws(b, 0)), ("claw", lambda b: paws(b, 1)), ("leg", legs), ("foot", lambda b: feet(b, 0)), ("claw", lambda b: feet(b, 1))], .0058, 2, disp)
    base = len(o.data.vertices); print("BODY", len(o.data.polygons)); f = tufts(o, names)
    for x in L.sc().objects: x.select_set(x in (o, f))
    bpy.context.view_layer.objects.active = o; bpy.ops.object.join(); paint_obj(o, col(names, base)); print("ALL", len(o.data.polygons))
    finish(o, [(part("eye", lambda b: [ball(b, e, .027) for e in EYE]), (240, 96, 140), .12), (part("pupil", lambda b: [ball(b, e + V((s * .004, -.0225, 0)), .0085, (1, .6, 1.6)) for s, e in zip((-1, 1), EYE)]), (30, 8, 14), 0)], rough=.7)
