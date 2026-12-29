"""
飛行するポリプ(H・P・ラヴクラフト「超時間の影」1936年)。
原作の描写: 半ばポリプ状の、まったく異質なもの / 半分だけ物質 / 形が大きく変わる / 羽なしで飛ぶ / 円い指の跡が5つ並ぶ巨大な足跡 / 目で見る感覚は無い。姿そのものは「はっきり聞けなかった」とあるので、ほかは想像。
座標: いちばん下が z=0、正面は-Y、高さ約1.0。
実行: gh workflow run model.yml -f script=mdl_polyp -f tag=polyp-v1
"""
import bpy, sys, os, math, random
sys.path.append(os.path.dirname(__file__))
from mdl_sculpt import *
from mathutils import Matrix
TAU = 2 * math.pi
TILT = Matrix.Rotation(math.radians(38), 3, "X")          # 口のある頂を、正面(-Y)へ傾ける
C = V((0, .01, .64)); H = lambda x, y, z: C + TILT @ V((x, y, z))
rnd = random.Random(11)


def trunk(bm):
    tb(bm, [(0, .05, .30), (.01, .05, .40), (0, .03, .52), H(0, 0, -.08), H(0, 0, -.015)], prof(.095, .165, .225, .225, .172), n=80, segs=40, side=SX)
    for x, y, z, r in ((-.17, -.02, .47, .085), (.18, .06, .52, .080), (.10, -.12, .42, .070), (-.08, .16, .55, .095), (-.12, -.10, .37, .055)): ball(bm, (x, y, z), r)


ARMS = []
for i in range(11):
    a = TAU * (i + .5) / 11; l = (.30, .23, .27)[i % 3] * rnd.uniform(.92, 1.08); ARMS.append((a, l, rnd.uniform(-.35, .35)))
def arms(bm, tip):
    for a, l, w in ARMS:
        c, s = math.cos(a), math.sin(a); t = V((-s, c, 0)); P = [V((c * .135, s * .135, .04)), V((c * .225, s * .225, .12)) + t * w * .05, V((c * (.20 + l * .55), s * (.20 + l * .55), .20 + l * .25)) + t * w * .16, V((c * (.18 + l * .72), s * (.18 + l * .72), .24 + l * .62)) + t * w * .34]; P += [P[-1] + V((-c * .055, -s * .055, .075)) + t * w * .22, P[-1] + V((-c * .135, -s * .135, .055)) + t * w * .30]; P = [H(*p) for p in P]; Q = L.catmull(P, 60)
        if not tip: tb(bm, Q[:42:3], prof(.054, .043, .033, .026), n=44, segs=18, side=SX)
        else: tb(bm, Q[40::3], prof(.0275, .021, .015, .006), n=24, segs=14, side=SX)
        if tip == 0:
            for j in range(6): q = Q[8 + j * 5]; ball(bm, q + (H(0, 0, 1) - C).normalized() * (.040 - j * .003), .0155 - j * .0012)   # 内側のいぼ


def lips(bm):
    for r, z, k in ((.112, .118, .026), (.078, .142, .019)): tube(bm, [H(r * math.cos(TAU * i / 16), r * math.sin(TAU * i / 16), z) for i in range(17)], lambda t, k=k: k * (1 + .14 * math.sin(TAU * 9 * t)), n=100, segs=14, side=tuple(TILT @ V(SZ)))
def maw(bm): ball(bm, H(0, 0, .105), .064)


def teeth(bm):   # 口の輪に並ぶ、内向きの歯
    for i in range(13):
        a = TAU * i / 13; c, s = math.cos(a), math.sin(a); tube(bm, [H(c * .076, s * .076, .150), H(c * .052, s * .052, .176), H(c * .024, s * .024, .180)], prof(.0125, .0085, .001), n=12, segs=8, side=SX)


BUD = [((-.215, .00, .52), (-.75, -.35, .55), .055), ((.225, .02, .47), (.80, -.35, .30), .062), ((.09, -.185, .39), (.35, -.90, -.05), .044)]
def buds(bm, tip):   # 体から生えかけた、小さなポリプ
    for p, d, r in BUD:
        p, d = V(p), V(d).normalized(); x = d.orthogonal().normalized(); y = d.cross(x); e = p + d * r * 1.9
        if not tip: tb(bm, [p, p + d * r, e], prof(r, r * .8, r * .95), n=20, segs=20, side=tuple(x))
        for i in range(6):
            a = TAU * i / 6; u = x * math.cos(a) + y * math.sin(a); q = [e + u * r * .7, e + u * r * 1.35 + d * r * .5, e + u * r * 1.45 + d * r * 1.25]
            if not tip: tb(bm, q, prof(r * .30, r * .24, r * .20), n=16, segs=12, side=tuple(d))
            else: ball(bm, q[-1], r * .27)
def budmouth(bm):
    for p, d, r in BUD: ball(bm, V(p) + V(d).normalized() * r * 2.55, r * .50)


def stalk(bm):   # 足: 円い指が5つ
    tb(bm, [(0, .05, .34), (.01, .04, .24), (0, .02, .14)], prof(.100, .058, .066), n=40, segs=24, side=SX)
    for i in range(5): a = -math.pi / 2 + TAU * i / 5; c, s = math.cos(a), math.sin(a); tb(bm, [(c * .02, .02 + s * .02, .14), (c * .085, .02 + s * .085, .10), (c * .135, .02 + s * .135, .040)], prof(.044, .034, .036), n=20, segs=16, side=SZ)
def pads(bm):
    for i in range(5): a = -math.pi / 2 + TAU * i / 5; ball(bm, (math.cos(a) * .143, .02 + math.sin(a) * .143, .026), .060, (1, 1, .43))


def tendrils(bm):
    for i in range(10):
        a = TAU * (i + .3) / 10; c, s = math.cos(a), math.sin(a); l = .16 + .12 * ((i * 7) % 5) / 4; w = .03 * (-1) ** i
        tb(bm, [(c * .10, .05 + s * .10, .37), (c * .165 - s * w, .05 + s * .165 + c * w, .31), (c * .18 + s * w, .05 + s * .18 - c * w, .37 - l * .7), (c * .215 - s * w, .05 + s * .215 + c * w, .37 - l)], prof(.026, .019, .014, .009), n=44, segs=12, side=SX)


def disp(p, n):
    if n in ("maw", "budmouth", "tooth"): return 0
    if n == "trunk": q = p - V((0, .04, 0)); a = math.atan2(q.y, q.x); return .010 * math.sin(a * 13 + 2.2 * noise.noise(p * 5)) + .007 * noise.noise(p * 13)
    return .003 * noise.noise(p * 26)


def col(names):
    def f(p, i):
        n = names[i]; k = .5 + .8 * noise.noise(p * 5); q = noise.noise(p * 17)
        if n in ("maw", "budmouth"): return mix((22, 4, 14), (48, 10, 26), k)
        if n == "tooth": return mix((236, 222, 184), (190, 168, 120), k * .8)
        if n in ("tip", "budtip"): return mix((206, 104, 110), (166, 64, 92), k)
        if n == "lip": return mix((176, 66, 92), (128, 40, 74), k)
        if n == "pad": return mix((198, 116, 116), (152, 78, 98), k)
        c = mix((116, 96, 150), (64, 58, 108), k); c = mix(c, (48, 128, 128), max(0, q - .18) * 3.2)     # 紫の地に、青緑のしみ
        if n == "trunk": a = math.atan2(p.y - .04, p.x); c = mix(c, (34, 28, 66), .42 * max(0, -math.sin(a * 13 + 2.2 * noise.noise(p * 5))))
        if n == "tendril": c = mix((150, 84, 122), (92, 66, 128), min(1, p.z / .36))
        return c
    return f


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, names = fuse("polyp", [("trunk", trunk), ("arm", lambda b: arms(b, 0)), ("tip", lambda b: arms(b, 1)), ("lip", lips), ("maw", maw), ("tooth", teeth), ("bud", lambda b: buds(b, 0)), ("budtip", lambda b: buds(b, 1)), ("budmouth", budmouth), ("stalk", stalk), ("pad", pads), ("tendril", tendrils)], .0072, 3, disp)
    paint_obj(o, col(names)); finish(o, rough=.55)
