"""
クトゥルフの小像(ラヴクラフト「クトゥルフの呼び声」1928年)。原文から手で組む。
要点: タコに似た頭と、ひげのような触手の顔 / うろこの、ふくれた体。高く立てた膝を前足でかかえ、触手がその甲にふれる / 細長い翼の先が台座の後ろの縁に、後ろ足の爪が前の縁にかかる。
座標: 台座の底が z=0、正面は-Y。高さ約0.95。台座は x,y ±0.27、z 0〜0.17(文字は item.js で描く)。
実行: gh workflow run model.yml -f script=mdl_cthulhu_idol -f tag=cthulhu-idol-v1
"""
import bpy, sys, os, math
sys.path.append(os.path.dirname(__file__))
from mdl_sculpt import *
T = .17   # 台座の上面


def torso(bm):
    ball(bm, (0, .06, T + .11), .135, (1.15, 1, .9)); ball(bm, (0, .0, T + .22), .150, (1.05, .95, 1.05)); ball(bm, (0, .03, T + .36), .125, (1.25, .95, .95))
    for s in (-1, 1): ball(bm, (s * .145, .03, T + .405), .062)
    tb(bm, [(0, .03, T + .42), (0, -.02, T + .49), (0, -.05, T + .55)], prof(.085, .075, .08), n=24, side=SX)


def head(bm):   # 後ろへふくらむ外套膜と、せり出した眉
    ball(bm, (0, -.055, T + .575), .112, (1.06, 1.0, .98)); ball(bm, (0, .005, T + .665), .130, (1.0, 1.10, 1.08)); ball(bm, (0, .06, T + .685), .105, (.98, 1.2, .95))
    for s in (-1, 1): tb(bm, [(s * .020, -.158, T + .618), (s * .066, -.148, T + .660), (s * .118, -.080, T + .650)], prof(.012, .019, .012), n=24, segs=14, side=SZ)
    for s in (-1, 1): ball(bm, (s * .100, -.02, T + .555), .030, (.7, 1, 1.2))


def eyes(bm):
    for s in (-1, 1): ball(bm, (s * .066, -.140, T + .612), .031)


def feelers(bm):   # 口のまわりから、膝をかかえる手の甲まで垂れる
    n = 9
    for i in range(n):
        u = i / (n - 1) * 2 - 1; a = u * 1.15; x, y = .086 * math.sin(a), -.060 - .098 * math.cos(a); z = T + .545 - .012 * math.cos(a); k = .5 + .5 * math.sin(i * 2.7)
        ln = .20 + .05 * k; w = .018 * math.sin(i * 1.9)
        tube(bm, [(x, y, z), (x * 1.35, y - .030, z - .045), (x * 1.75 + w, y - .034, z - ln * .55), (x * 1.95 - w, y - .044, z - ln * .85), (x * 2.05 + w * 1.5, y - .075 - .02 * k, z - ln * .92)], prof(.0185, .0165, .0130, .0095, .0045), n=60, segs=14, side=SX)


KNEE = lambda s: V((s * .150, -.165, T + .285)); ANK = lambda s: V((s * .135, -.165, T + .055)); HAND = lambda s: V((s * .115, -.205, T + .300))


def legs(bm):
    for s in (-1, 1):
        tb(bm, [(s * .10, .05, T + .11), (s * .155, -.06, T + .20), KNEE(s)], prof(.085, .076, .056), n=40, side=SX); tb(bm, [KNEE(s), (s * .150, -.150, T + .17), ANK(s)], prof(.054, .050, .036), n=40, side=SX)


def arms(bm):
    for s in (-1, 1): tb(bm, [(s * .165, .02, T + .405), (s * .245, -.02, T + .30), (s * .235, -.10, T + .265)], prof(.056, .046, .042), n=50, side=SX); tb(bm, [(s * .235, -.10, T + .265), (s * .19, -.175, T + .305), HAND(s)], prof(.042, .036, .036), n=40, side=SX)


def digits(bm, claw):
    for s in (-1, 1):
        h, a = HAND(s), ANK(s)
        if not claw: ball(bm, h + V((0, -.006, .0)), .044, (1.15, .75, .8)); ball(bm, a + V((0, -.03, -.022)), .046, (1.1, 1.25, .75))
        for k in range(4):   # 前足: 膝から すねの前へ
            u = (k - 1.5) / 1.5; p, q, r = h + V((u * .034, -.018, .004)), h + V((u * .046, -.052, -.028)), h + V((u * .050, -.056, -.074))
            if not claw: tb(bm, [p, q, r], prof(.0150, .0135, .0120), n=20, segs=12, side=SX)
            else: tube(bm, [r + V((0, 0, .008)), r + V((0, -.008, -.026)), r + V((0, .004, -.058))], prof(.0115, .0075, .001), n=16, segs=12, side=SX)
        for k in range(4):   # 後ろ足: 長い爪が台座の前の縁をつかんで、4分の1ほど下りる
            u = (k - 1.5) / 1.5; p, q = a + V((u * .032, -.045, -.030)), V((a.x + u * .058, -.258, T + .016))
            if not claw: tb(bm, [p, p.lerp(q, .5) + V((0, 0, .014)), q], prof(.0175, .0160, .0140), n=20, segs=12, side=SX)
            else: tube(bm, [q + V((0, .008, .002)), q + V((0, -.026, .000)), q + V((0, -.030, -.040)), q + V((0, -.022, -.078))], prof(.0130, .0115, .0075, .0012), n=24, segs=12, side=SX)


def wing_curves(s):   # 細長い翼。先が台座の後ろの縁(y=.27)にふれる
    c = lambda *p: L.catmull([V((s * x, y, z)) for x, y, z in p], 24); w = (.225, .165, T + .60)
    return [c(w, (.315, .195, T + .47), (.300, .235, T + .22), (.225, .262, T + .012)), c(w, (.245, .215, T + .42), (.215, .245, T + .20), (.175, .262, T + .035)), c(w, (.150, .150, T + .50), (.085, .125, T + .38), (.080, .165, T + .16))]


def bones(bm):
    for s in (-1, 1):
        C = wing_curves(s)
        for k, c in enumerate(C): tube(bm, [c[i] for i in (0, 6, 12, 18, 23)], prof(.021, .017, .013, .008) if k < 2 else prof(.021, .026, .028, .012), n=50, segs=14, side=SY)
        ball(bm, C[0][0], .025); tube(bm, [C[0][0], C[0][0] + V((s * .010, -.01, .035)), C[0][0] + V((-s * .004, -.026, .062))], prof(.018, .010, .0015), n=14, segs=12, side=SX)


def membrane(bm):   # 石なので厚みのある膜。小さな玉を敷きつめ、リメッシュで板にする
    for s in (-1, 1):
        C = wing_curves(s)
        for a, b in zip(C, C[1:]):
            a, b = L.catmull(list(a), 80), L.catmull(list(b), 80)
            for i in range(1, 80):
                g = (b[i] - a[i]).length; n = max(2, int(g / .010))
                for j in range(1, n):
                    v = j / n; bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.0095, matrix=__import__("mathutils").Matrix.Translation(a[i].lerp(b[i], v) + V((0, .022 * math.sin(math.pi * v), 0))))


def disp(p, n):
    if n in ("claw", "eye"): return 0
    if n == "head": return .0040 * noise.noise(p * 16) + .0016 * noise.noise(p * 48) - .0045 * max(0, 1 - abs(noise.noise(p * 9)) * 14)   # タコのなめらかな皮と、しわ
    if n == "membrane": return .0010 * noise.noise(p * 40)
    k = {"feeler": 46, "digit": 48, "bone": 50}.get(n, 30); return .0052 * (scales(p, k) - .6) * (.55 if n in ("feeler", "digit", "bone") else 1) + .0012 * noise.noise(p * 22)


def col(names):
    def f(p, i):
        n = names[i]; k = .5 + .8 * noise.noise(p * 6 + V((2, 5, 1))); c = mix((40, 60, 50), (18, 30, 27), k)
        if n == "head": c = mix((12, 20, 17), c, .2 + 9 * abs(noise.noise(p * 9)))
        elif n not in ("claw", "eye", "membrane", "block"): c = mix((10, 17, 15), c, .25 + .75 * scales(p, {"feeler": 46, "digit": 48, "bone": 50}.get(n, 30)))
        if n == "claw": c = (74, 92, 76)
        if n == "eye": return (150, 128, 66) if abs(p.z - T - .612) > .0055 else (12, 14, 10)
        g = noise.noise(p * 85); st = abs(noise.noise(V((p.x * 5, p.y * 5, p.z * 5)) + V((9, 2, 4))))
        if g > .60: c = mix(c, (206, 164, 78), (g - .60) * 9)      # 金の斑点
        elif st < .010 and n != "block": c = mix(c, (120, 112, 68), .55)              # 筋
        return c
    return f


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, names = fuse("cthulhu_idol", [("torso", torso), ("head", head), ("eye", eyes), ("feeler", feelers), ("leg", legs), ("arm", arms), ("digit", lambda b: digits(b, 0)), ("claw", lambda b: digits(b, 1)), ("bone", bones), ("membrane", membrane)], .0042, 5, disp)
    paint_obj(o, col(names))
    b, _ = fuse("block", [("block", lambda bm: box(bm, (-.27, -.27, 0), (.27, .27, T), .010))], .006, 1, lambda p, n: .0008 * noise.noise(p * 30))
    paint_obj(b, col(["block"] * len(b.data.vertices)))
    for x in L.sc().objects: x.select_set(x in (o, b))
    bpy.context.view_layer.objects.active = o; bpy.ops.object.join(); finish(o, rough=.45)
