"""
ティンダロスの猟犬(F・B・ロング「ティンダロスの猟犬」1929年)。原作は姿を書かない。書いてあるのは「痩せて飢えている」「角(かど)を通って来る」「舌」「青いねばつく液」だけ。
要点: 肉のない四つ足 / 体のすべてが角でできている(ひし形の断面、まっすぐな骨、とがった関節) / 長い針の舌と青い液。
座標: 足元が z=0、正面は-Y。体は斜めを向き、頭だけ正面へ向ける。高さ約1.0。
実行: gh workflow run model.yml -f script=mdl_tindalos -f tag=tindalos-v1
"""
import bpy, sys, os, math
sys.path.append(os.path.dirname(__file__))
from mdl_sculpt import *
from mathutils import Matrix
YAW = Matrix.Rotation(math.radians(-48), 3, "Z"); R = lambda *p: YAW @ V(p)          # 体の向き(頭は左手前)
HD = Matrix.Rotation(math.radians(-20), 3, "Z") @ Matrix.Rotation(math.radians(16), 3, "X")   # 頭の向き: ほぼ正面、少し下を見る
H0 = R(0, -.50, .80); H = lambda *p: H0 + HD @ V(p)


def bar(bm, a, b, r0, r1, flat=.7, segs=4, side=None):   # まっすぐな、ひし形断面の骨
    a, b = V(a), V(b); tube(bm, [a, a.lerp(b, .33), a.lerp(b, .66), b], prof(r0, (r0 + r1) / 2 * 1.08, r1), n=14, segs=segs, flat=flat, side=tuple(side or YAW @ V(SX)))


def spike(bm, p, d, l, r): p, d = V(p), V(d).normalized(); tube(bm, [p - d * l * .25, p + d * l * .3, p + d * l], prof(r, r * .62, .001), n=10, segs=4, side=tuple(d.orthogonal()))


BACK = [(0, -.40, .74), (0, -.24, .77), (0, -.06, .80), (0, .10, .75), (0, .24, .67), (0, .34, .62)]


def torso(bm):
    for a, b, r, q in zip(BACK, BACK[1:], (.042, .046, .044, .040, .044), (.046, .044, .040, .044, .036)): bar(bm, R(*a), R(*b), r, q, .9)
    bar(bm, R(0, -.32, .66), R(0, -.02, .66), .085, .060, 1.25, 6); bar(bm, R(0, -.02, .66), R(0, .16, .66), .056, .030, 1.1, 6); bar(bm, R(0, .16, .66), R(0, .33, .59), .034, .062, 1.1, 6)   # 胸、えぐれた腹、腰
    bar(bm, R(0, -.36, .60), R(0, -.05, .53), .030, .018)      # 竜骨のような胸骨


def ribs(bm):
    for i in range(8):
        y = -.31 + i * .045; w = .108 * math.sin(math.pi * (.30 + .085 * i)) ** .7; z0 = .775 - .003 * i; z1 = .575 - .012 * i + (.03 * max(0, i - 4))
        for s in (-1, 1): bar(bm, R(s * .015, y, z0), R(s * w, y + .02, .70), .0125, .0135, .8); bar(bm, R(s * w, y + .02, .70), R(s * w * .85, y + .01, .635), .0135, .012, .8); bar(bm, R(s * w * .85, y + .01, .635), R(s * .012, y - .025, z1 - .02), .012, .008, .8)


def spines(bm):
    P = L.catmull([V(p) for p in BACK], 15)
    for i, p in enumerate(P): spike(bm, YAW @ (p + V((0, 0, .02))), YAW @ V((0, .45, 1)), .075 + .075 * math.sin(math.pi * (i + 1) / 16), .024)


def neck(bm):
    bar(bm, R(0, -.36, .73), R(0, -.44, .84), .060, .048, .85, 6); bar(bm, R(0, -.44, .84), H(0, .04, .01), .050, .046, .85, 6)
    for k, t in enumerate((.2, .6, .95)): spike(bm, R(0, -.37, .78).lerp(H(0, .05, .06), t), YAW @ V((0, .6, 1)), .085, .022)


LEG = {("f", -1): [(-.085, -.30, .66), (-.125, -.20, .43), (-.115, -.33, .20), (-.115, -.37, .035)], ("f", 1): [(.085, -.30, .66), (.125, -.24, .44), (.115, -.47, .30), (.115, -.55, .035)],
       ("h", -1): [(-.065, .30, .61), (-.120, .13, .41), (-.110, .37, .24), (-.110, .30, .035)], ("h", 1): [(.065, .30, .61), (.120, .20, .39), (.110, .46, .25), (.110, .41, .035)]}


def legs(bm):
    for (k, s), P in LEG.items():
        P = [R(*p) for p in P]; r = (.050, .034, .024, .017) if k == "f" else (.062, .036, .022, .017)
        for a, b, q0, q1 in zip(P, P[1:], r, r[1:]): bar(bm, a, b, q0, q1 * 1.05, .8, side=YAW @ V(SY))
        spike(bm, P[1], (P[1] - (P[0] + P[2]) / 2), .085, .030); spike(bm, P[2], (P[2] - (P[1] + P[3]) / 2), .060, .022)      # とがった関節
        if k == "f": bar(bm, R(s * .05, -.24, .79), P[0], .034, .052, .5)     # 肩甲骨


def paws(bm, claw):
    for P in LEG.values():
        p = R(*P[3])
        for u in (-1, 0, 1):
            q = p + YAW @ V((u * .036, -.070 + .015 * abs(u), -.012)); r = q + YAW @ V((u * .016, -.030, .018)); e = r + YAW @ V((u * .006, -.040, -.040))
            if not claw: bar(bm, p, q, .019, .014); bar(bm, q, r, .014, .011)
            else: bar(bm, r, e, .0105, .001)


def tail(bm):   # 折れ線の尾
    P = [R(*p) for p in ((0, .33, .62), (.02, .46, .66), (-.02, .55, .53), (.05, .68, .60), (.0, .74, .44), (.05, .86, .50))]
    for i, (a, b) in enumerate(zip(P, P[1:])): bar(bm, a, b, .026 - i * .0045, .0215 - i * .0045, .9); i < 4 and spike(bm, b, b - (a + P[i + 2]) / 2, .05, .014)


def skull(bm):   # くさび形の頭。上から見て三角、横から見ても三角
    bar(bm, H(0, .09, .022), H(0, -.05, .020), .058, .082, .72, 6, HD @ V(SX)); bar(bm, H(0, -.05, .020), H(0, -.32, -.028), .080, .017, .62, 6, HD @ V(SX))
    bar(bm, H(0, .06, .062), H(0, -.24, .012), .022, .010, 1, 4, HD @ V(SX))
    for s in (-1, 1):
        bar(bm, H(s * .025, -.17, .024), H(s * .082, .0, .058), .012, .021, .8, 4, HD @ V(SZ)); bar(bm, H(s * .080, .0, .0), H(s * .034, -.20, -.028), .022, .011, .8, 4, HD @ V(SZ))   # 眉とほお骨
        spike(bm, H(s * .060, .06, .055), HD @ V((s * .55, .9, .75)), .150, .030); spike(bm, H(s * .078, .05, .0), HD @ V((s * .9, .9, .05)), .100, .024)      # 後ろへ流れるとげ
        bar(bm, H(s * .064, .03, -.030), H(s * .058, -.01, -.100), .026, .020, .7, 4, HD @ V(SY)); bar(bm, H(s * .058, -.01, -.100), H(s * .010, -.25, -.178), .019, .010, .8, 4, HD @ V(SZ))   # 大きく開いた下あご
    bar(bm, H(0, -.05, -.118), H(0, -.24, -.176), .040, .012, .3, 4, HD @ V(SX)); bar(bm, H(0, .07, .0), H(0, .01, -.105), .062, .050, .75, 6, HD @ V(SX))   # のど(頭の後ろをふさぐ)


def teeth(bm):
    for s in (-1, 1):
        for i in range(8):
            t = i / 7; y = -.30 + t * .21; l = .046 - .018 * t + (.020 if i == 1 else 0); spike(bm, H(s * (.012 + .050 * t), y, -.036 + .012 * t), HD @ V((s * .1, -.12, -1)), l, .0085)
            spike(bm, H(s * (.012 + .040 * t), y + .055, -.168 + .058 * t), HD @ V((s * .1, -.1, 1)), l * .85, .0080)


def tongue(bm): tube(bm, [H(0, .0, -.075), H(0, -.16, -.095), H(.0, -.30, -.110), H(.015, -.42, -.170), H(.03, -.46, -.275), H(.02, -.45, -.385)], prof(.024, .022, .017, .012, .007, .001), n=90, segs=12, side=tuple(HD @ V(SX)))


def eye(bm):   # 眉の下の、細い三角の光
    for s in (-1, 1): bar(bm, H(s * .034, -.122, .012), H(s * .080, -.028, .034), .0045, .0130, .8, 4, HD @ V(SZ))


def slime(bm):   # あご・肋骨・膝から垂れる青い液
    D = [(H(s * x, y, z), l) for s, x, y, z, l in ((-1, .014, -.24, -.186, .13), (1, .030, -.16, -.156, .09), (-1, .046, -.07, -.120, .06), (1, .012, -.26, -.182, .05))] + [(R(0, y, z), l) for y, z, l in ((-.25, .555, .12), (-.14, .535, .07), (-.03, .525, .15))] + [(R(-.110, .37, .222), .07), (R(.115, -.47, .285), .08)]
    for p, l in D: tube(bm, [p + V((0, 0, .012)), p - V((0, 0, l * .35)), p - V((0, 0, l * .8)), p - V((0, 0, l))], prof(.0095, .0036, .0042, .003), n=30, segs=12, side=SX); ball(bm, p - V((0, 0, l)), .0092, (1, 1, 1.35))


def disp(p, n):
    if n in ("tooth", "claw"): return 0
    return .0042 * (abs(noise.noise(p * 13)) * 2 - .5) + .0016 * noise.noise(p * 45)     # 割れた石のような、すじばった皮


def col(names):
    def f(p, i):
        n = names[i]; k = .5 + .9 * noise.noise(p * 5); c = mix((66, 84, 104), (26, 34, 50), k); c = mix((12, 16, 26), c, .25 + 3.2 * abs(noise.noise(p * 13)))
        if n in ("rib", "spine"): c = mix(c, (128, 140, 146), .5)
        if n in ("tooth", "claw"): c = (206, 204, 184)
        return c
    return f


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, names = fuse("tindalos", [("torso", torso), ("rib", ribs), ("spine", spines), ("neck", neck), ("leg", legs), ("paw", lambda b: paws(b, 0)), ("claw", lambda b: paws(b, 1)), ("tail", tail), ("skull", skull), ("tooth", teeth)], .0036, 2, disp)
    paint_obj(o, col(names))
    finish(o, [(part("tongue", tongue), (92, 70, 104), 0), (part("eye", eye), (120, 220, 255), 3), (part("slime", slime), (70, 170, 255), .8)], rough=.5)
