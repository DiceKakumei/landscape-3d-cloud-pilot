"""非公式の二次創作ラフモデル: A=アビスベル＝ジャシン帝 / B=ジャシン＝ヴリドガルド。
資料: リサーチ/2026-12-07_ジャシン帝とヴリドガルド_姿と設定.md。正面は -Y、本人の左は +X。
gh workflow run model.yml -f script=mdl_jashin -f tag=jashin-v1  (A=v_*.png, B=extra_*.png)"""
import bpy, bmesh, math, os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector, Matrix
import mdl_lib as L

V = Vector
MATS = {}


def mat(name, hexc, rough=0.5, metal=0.0, glow=0.0):
    if name not in MATS:
        rgb = [(int(hexc[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)]
        m, b = L.principled(name, rgb, rough=rough, metal=metal)
        if glow:
            b.inputs["Emission Color"].default_value = (*rgb, 1); b.inputs["Emission Strength"].default_value = glow
        MATS[name] = m
    return MATS[name]


def tube(parts, pts, radii, m, seg=12, n=24, squash=1.0):
    """pts を通る管。radii は道なりの半径(等間隔に補間)"""
    path = L.catmull(pts, n)
    d = path[-1] - path[0]
    up = min((V((0, 1, 0)), V((0, 0, 1)), V((1, 0, 0))), key=lambda a: abs(d.normalized().dot(a)))
    sec = [(math.cos(2 * math.pi * k / seg), math.sin(2 * math.pi * k / seg) * squash) for k in range(seg)]

    def sc(t):
        x = t * (len(radii) - 1); i = min(int(x), len(radii) - 2)
        return radii[i] + (radii[i + 1] - radii[i]) * (x - i)
    bm = bmesh.new(); L.sweep(bm, path, sec, up=up, scale=sc)
    parts.append(L.obj_from_bm("tube", bm, [m], subsurf=1))
    return path


def ball(parts, c, r, m, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r, matrix=Matrix.LocRotScale(V(c), None, V(scale)))
    parts.append(L.obj_from_bm("ball", bm, [m], subsurf=0))


def plate(parts, pts, m, thick):
    bm = bmesh.new(); bm.faces.new([bm.verts.new(p) for p in pts])
    o = L.obj_from_bm("plate", bm, [m], subsurf=0, smooth=False)
    s = o.modifiers.new("solid", "SOLIDIFY"); s.thickness = thick; s.offset = 0
    parts.append(o)


def merge(P, m, voxel, bump=0.0, bsize=0.05, stretch=(1, 1, 1)):
    """同じ材質の部品を1枚にまとめて voxel remesh(継ぎ目を溶かす)。bump は雲ノイズの凹凸の深さ"""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    mine = [o for o in P if o.data.materials[0] == m]
    bm = bmesh.new()
    for o in mine: bm.from_mesh(o.evaluated_get(dg).to_mesh())
    for o in mine: P.remove(o); bpy.data.objects.remove(o)
    o = L.obj_from_bm("merged_" + m.name, bm, [m], subsurf=0)
    r = o.modifiers.new("remesh", "REMESH"); r.mode = "VOXEL"; r.voxel_size = voxel; r.use_smooth_shade = True
    sm = o.modifiers.new("smooth", "SMOOTH"); sm.iterations = 3; sm.factor = 0.5
    if bump:
        tx = bpy.data.textures.new("n_" + m.name, "CLOUDS"); tx.noise_scale = bsize
        e = bpy.data.objects.new("tex_" + m.name, None); bpy.context.scene.collection.objects.link(e); e.scale = stretch
        d = o.modifiers.new("disp", "DISPLACE"); d.texture = tx; d.strength = bump; d.mid_level = 0.5
        d.texture_coords = "OBJECT"; d.texture_coords_object = e
    P.append(o)


def abysbell():
    P = []; rnd = random.Random(1)
    skin = mat("a_skin", "1A1420", 0.45); face = mat("a_face", "332B38", 0.55); horn = mat("a_horn", "2B2024", 0.45)
    memb = mat("a_memb", "3A1418", 0.55); green = mat("a_green", "1F8F78", 0.4, glow=1.2)
    eye = mat("a_eye", "7A7CFF", 0.3, glow=14); crack = mat("a_crack", "B080FF", 0.3, glow=9); white = mat("a_white", "D8D4E2", 0.4, glow=0.25)
    bone = mat("a_bone", "BDB8CC", 0.35, glow=0.15)
    # 胴(細い腰、広い胸)・首・頭
    tube(P, [(0, .01, .98), (0, 0, 1.12), (0, 0, 1.30), (0, -.01, 1.48), (0, .01, 1.60)], [.095, .07, .125, .17, .08], skin, squash=.62)
    tube(P, [(0, .01, 1.57), (0, 0, 1.68), (0, -.02, 1.75)], [.055, .042, .045], skin)
    ball(P, (0, -.025, 1.815), .085, face, (0.88, 1.0, 1.12))
    ball(P, (0, -.062, 1.755), .045, face, (0.85, 0.9, 0.8))
    for k in range(-3, 4):                                   # むき出しの歯
        tube(P, [(k * .009, -.103, 1.757), (k * .009, -.104, 1.738)], [.004, .001], white, seg=8, n=4)
    for s in (-1, 1):
        ball(P, (s * .033, -.104, 1.823), .015, eye, (1.5, .6, .65))
        tube(P, [(s * .004, -.112, 1.838), (s * .04, -.115, 1.850), (s * .08, -.07, 1.875)], [.012, .016, .006], horn, seg=8, n=10)
        tube(P, [(s * .045, -.02, 1.89), (s * .11, 0, 2.00), (s * .15, -.01, 2.12), (s * .10, -.04, 2.25)], [.034, .028, .018, .002], horn)
        # こめかみの翼状の膜
        plate(P, [(s * .07, 0, 1.84), (s * .20, .02, 1.95), (s * .31, .04, 1.96), (s * .25, .03, 1.88), (s * .29, .04, 1.82),
                  (s * .20, .03, 1.82), (s * .22, .03, 1.75), (s * .08, .0, 1.78)], memb, .006)
        tube(P, [(s * .07, -.005, 1.84), (s * .19, .01, 1.94), (s * .31, .03, 1.96)], [.012, .008, .002], green, seg=8)
        # 肩の張り出し
        tube(P, [(s * .13, .01, 1.52), (s * .23, 0, 1.58), (s * .33, .02, 1.70)], [.065, .045, .003], skin)
        tube(P, [(s * .15, -.045, 1.54), (s * .24, -.045, 1.60), (s * .32, -.005, 1.69)], [.006, .005, .001], green, seg=8)
        # 腕(指先が膝の高さ)と鉤爪
        el = V((s * .33, .04, 1.17)); wr = V((s * .38, -.05, .83))
        tube(P, [(s * .17, 0, 1.52), (s * .27, .03, 1.37), el], [.062, .042, .03], skin)
        tube(P, [el, el.lerp(wr, .5) + V((s * .02, 0, 0)), wr], [.032, .05, .026], skin)
        ball(P, wr + V((s * .006, -.01, -.045)), .045, skin, (0.8, 0.55, 1.25))
        for f in range(4):
            x = (f - 1.5) * .027
            a = wr + V((x * s, -.015, -.07))
            tube(P, [a, a + V((x * s * .8, -.035, -.08)), a + V((x * s * 1.2, -.03, -.17)), a + V((x * s * 1.3, .0, -.22))], [.013, .01, .006, .001], skin, seg=8)
        tube(P, [wr + V((-s * .03, -.01, -.02)), wr + V((-s * .08, -.05, -.08)), wr + V((-s * .08, -.05, -.15))], [.016, .01, .001], skin, seg=8)
        # 脚(膝は前、足先に爪)
        hip = V((s * .075, .01, 1.00)); kn = V((s * .15, -.05, .55)); an = V((s * .19, .04, .09))
        tube(P, [hip, hip.lerp(kn, .45) + V((s * .012, 0, 0)), kn], [.082, .062, .038], skin)
        tube(P, [kn, kn.lerp(an, .35) + V((0, .03, 0)), an], [.04, .052, .024], skin)
        ball(P, an, .032, skin)
        for t in (-1, 0, 1):
            tube(P, [an, an + V((t * .035 + s * .01, -.09, -.065)), an + V((t * .06 + s * .02, -.17, -.088))], [.025, .017, .001], skin, seg=8)
        # 体表の根のような縦筋
        for _ in range(9):
            x = s * rnd.uniform(.02, .12); z = rnd.uniform(1.25, 1.55)
            tube(P, [(x, -.085, z), (x * .75, -.092, z - .12), (x * .55 + s * rnd.uniform(0, .02), -.062, z - .27)], [.006, .008, .002], skin, seg=8, n=8)
        for a0, a1 in ((hip, kn), (kn, an)):
            for _ in range(3):
                o = V((rnd.uniform(-.035, .035), -.045, 0))
                tube(P, [a0 + o * .6, a0.lerp(a1, .5) + o * 1.15, a1 + o * .4], [.007, .009, .002], skin, seg=8, n=10)
    ball(P, (0, .008, .99), .10, skin, (1.05, .72, .95))          # 腰の継ぎ目を埋める
    # 胸の放射状の亀裂
    c = V((0, -.128, 1.43))
    ball(P, c, .032, crack, (1, .5, 1.4))
    for i in range(11):
        a = 2 * math.pi * i / 11 + .2; r = .16 if math.sin(a) < 0 else .10
        mid = c + V((math.cos(a) * r * .5 + rnd.uniform(-.015, .015), .008, math.sin(a) * r * .55 + rnd.uniform(-.015, .015)))
        end = c + V((math.cos(a) * r * .8, .038, math.sin(a) * r * (1.6 if math.sin(a) < 0 else 1.0)))
        tube(P, [c, mid, end], [.013, .009, .002], crack, seg=8, n=10)
    # 右腕の外側の棘の房(本人の右 = -X)
    for i in range(9):
        t = i / 8; a = V((-.30, .05, 1.35)).lerp(V((-.40, -.02, .92)), t)
        e = a + V((-rnd.uniform(.08, .17), rnd.uniform(0, .06), rnd.uniform(.03, .14)))
        tube(P, [a, a.lerp(e, .5) + V((-.02, 0, -.02)), e], [.016, .009, .001], horn, seg=8, n=10)
    # 白い片翼(本人の左 = +X)。上へ弧を描いて足元近くまで垂れる、溶けた骨の房
    spine = tube(P, [(.07, .10, 1.50), (.32, .22, 2.02), (.66, .30, 2.12), (.92, .30, 1.70), (.90, .24, 1.00), (.70, .14, .28)],
                 [.045, .07, .08, .06, .035, .004], bone, n=48, squash=.7)
    for i in range(5, 46, 2):
        a = spine[i]; k = i / 47
        e = a + V((-.26 * (1 - k * .4) + rnd.uniform(-.09, .07), rnd.uniform(-.07, .05), -.24 - .30 * math.sin(math.pi * k) + rnd.uniform(-.16, .1)))
        tube(P, [a, a.lerp(e, .4) + V((.05, rnd.uniform(-.03, .03), .02)), a.lerp(e, .75) + V((rnd.uniform(-.03, .03), 0, 0)), e],
             [.034, .017, .022, .002], bone, n=18, squash=.6)
    for i in range(7, 40, 3):                                # 房どうしを横につなぐ筋(すき間が穴に見える)
        a, b = spine[i] + V((-.09, 0, -.12)), spine[i + 4] + V((-.12, 0, -.15))
        tube(P, [a, a.lerp(b, .5) + V((-.04, rnd.uniform(-.03, .03), -.03)), b], [.017, .008, .016], bone, seg=8, n=10)
    merge(P, bone, .008, bump=.025, bsize=.07)
    merge(P, skin, .0055, bump=.018, bsize=.035, stretch=(.5, .5, 3.0))
    return P


def vridgald():
    P = []; rnd = random.Random(2)
    shell = mat("b_shell", "5C0F18", 0.38); outer = shell; dark = mat("b_dark", "2A2430", 0.4)
    gold = mat("b_gold", "A8742C", 0.34, metal=0.95); red = mat("b_red", "B01820", 0.35); jewel = mat("b_jewel", "E02030", 0.15, glow=7)
    orb = mat("b_orb", "FF2838", 0.2, glow=16); white = mat("b_eye", "E8E4DC", 0.2, glow=7); suck = mat("b_suck", "FFB020", 0.35, glow=3.5)
    pink = mat("b_pink", "A8245A", 0.45); pattern = mat("b_pattern", "D08030", 0.35, glow=0.8)
    # 胴の塊と、太く長い首、前に突き出た竜の頭
    ball(P, (0, 1.5, 2.7), 1.05, shell, (1.1, 1.15, 1.05))
    for i in range(46):                                      # 胴と背の甲殻の棘
        d = V((rnd.uniform(-1, 1), rnd.uniform(-.2, 1), rnd.uniform(-.3, 1))).normalized()
        a = V((0, 1.5, 2.7)) + V((d.x * 1.1, d.y * 1.15, d.z * 1.05)) * .93
        tube(P, [a, a + d * .22 + V((0, .08, .04)), a + d * .34 + V((0, .26, .1))], [.16, .08, .004], shell, seg=8, n=8)
    for i in range(9):                                       # 首の背の稜線
        a = V((0, 1.1 - i * .23, 3.72 + .28 * math.sin(i / 8 * math.pi)))
        tube(P, [a, a + V((0, .1, .3)), a + V((0, .36, .44))], [.12, .06, .003], dark, seg=8, n=10)
    tube(P, [(0, 1.5, 2.8), (0, .55, 3.55), (0, -.25, 3.75), (0, -.9, 3.55)], [1.0, .68, .55, .5], shell, seg=16, squash=.9)
    head0 = len(P)
    tube(P, [(0, -.55, 3.68), (0, -1.15, 3.52), (0, -1.75, 3.12), (0, -2.15, 2.66)], [.52, .55, .34, .06], shell, seg=16, squash=.82)
    for i in range(7):                                       # 首の下の棘
        a = V((0, .5 - i * .22, 3.0 - i * .02 + (.1 if i < 3 else 0)))
        tube(P, [a, a + V((0, -.12, -.26)), a + V((0, -.28, -.4))], [.09, .05, .002], gold, seg=8, n=10)
    # 金の仮面、下半分の赤い縦筋、目、額の宝石
    tube(P, [(0, -1.0, 4.02), (0, -1.55, 3.68), (0, -1.98, 3.16), (0, -2.22, 2.72)], [.12, .33, .22, .04], gold, seg=16, squash=.5)
    for x in (-.12, -.04, .04, .12):
        tube(P, [(x, -1.84, 3.20), (x * .7, -2.08, 2.92), (x * .3, -2.22, 2.68)], [.022, .02, .004], red, seg=8, n=12)
    tube(P, [(0, -2.18, 2.76), (0, -2.28, 2.55), (0, -2.22, 2.34)], [.075, .045, .002], gold, seg=8)
    for s in (-1, 1):
        tube(P, [(s * .10, -1.90, 3.40), (s * .22, -1.84, 3.47), (s * .34, -1.68, 3.55)], [.028, .055, .006], white, seg=8, n=10)
        tube(P, [(s * .05, -1.92, 3.50), (s * .22, -1.82, 3.60), (s * .44, -1.55, 3.74)], [.04, .06, .005], gold, seg=8)
        ball(P, (s * .78, -.55, 3.85), .15, orb)
        # 内側へ曲がる大角と小角
        tube(P, [(s * .30, -1.0, 3.92), (s * .95, -.85, 4.55), (s * .95, -1.25, 5.20), (s * .38, -1.60, 5.30)], [.22, .17, .10, .004], gold, n=32)
        for j, (y, z, ln) in enumerate(((-.55, 4.12, .75), (-.15, 4.12, .62), (.25, 4.10, .52))):
            a = V((s * .38, y, z - .1))
            tube(P, [a, a + V((s * .35, .2, ln * .6)), a + V((s * .28, .45, ln))], [.10, .055, .002], gold, seg=8, n=14)
        # 頬と首の炎文様
        for j in range(4):
            y = -1.35 + j * .42
            tube(P, [(s * .50, y, 3.35), (s * (.60 + j * .03), y + .22, 3.62), (s * .46, y + .45, 3.95)], [.012, .035, .003], pattern, seg=8, n=14)
        tube(P, [(s * .1, -2.02, 2.95), (s * .38, -1.5, 3.12), (s * .52, -.9, 3.30)], [.012, .05, .01], dark, seg=8, n=14)
    ball(P, (0, -1.80, 3.76), .12, jewel, (0.8, 0.6, 1.6))
    M = Matrix.Translation((0, -.5, 3.7)) @ Matrix.Scale(1.42, 4) @ Matrix.Translation((0, .5, -3.7))   # 頭を大きく
    for o in P[head0:]: o.data.transform(M)
    # 触手 8本(輪とS字)。(根元からの制御点, 太さ)
    arms = [
        ([(1.0, 1.0, 3.2), (2.4, .2, 4.2), (3.6, -.2, 4.9), (3.9, -.7, 4.0), (3.1, -1.0, 3.6), (2.9, -1.2, 4.2)], .46),
        ([(1.1, 1.2, 2.5), (2.7, .3, 2.2), (3.8, -.9, 1.3), (3.7, -2.0, .35), (2.6, -2.8, .22), (1.9, -3.4, .9)], .55),
        ([(.8, 1.0, 1.8), (1.5, 0, .6), (1.8, -1.2, .35), (1.1, -2.1, .3), (.8, -2.6, .8), (1.25, -2.8, 1.25)], .48),
        ([(.9, 2.0, 3.4), (2.2, 2.0, 5.0), (2.0, 1.4, 6.1), (1.0, 1.1, 5.9), (1.1, 1.0, 5.2), (1.6, 1.0, 5.3)], .42),
    ]
    for s in (-1, 1):
        for i, (pts, r) in enumerate(arms):
            # 左右で少し崩して、鏡写しに見せない
            q = [V((s * p[0] * (1 if s > 0 else 1.06), p[1] + (0 if s > 0 else .12 * k), p[2] + (0 if s > 0 else (.14 * k if i != 2 else 0)))) for k, p in enumerate(pts)]
            radii = [r, r * .85, r * .65, r * .45, r * .27, r * .06]
            path = tube(P, q, radii, outer, seg=16, n=64)
            # 内側(輪の中心寄り)の膜と吸盤
            for k in range(5, 60, 3):
                t = k / 63; x = t * 5; a = min(int(x), 4); rr = radii[a] + (radii[a + 1] - radii[a]) * (x - a)
                T = (path[k + 1] - path[k - 1]).normalized()
                inward = V((-s * .35, -.75, -.55)).normalized()
                n_ = (inward - T * inward.dot(T)).normalized(); side = T.cross(n_)
                for sg in (-1, 1):
                    d = (n_ + side * .36 * sg).normalized()
                    c = path[k] + d * rr * 1.05
                    bm = bmesh.new()
                    ring = L.rounded_rect(rr * .13, rr * .13, rr * .06)
                    q2 = d.to_track_quat("Z", "Y")
                    loop = [c + q2 @ V((math.cos(2 * math.pi * j / 12) * rr * .30, math.sin(2 * math.pi * j / 12) * rr * .30, 0)) for j in range(13)]
                    L.sweep(bm, loop, ring, up=d, caps=False)
                    P.append(L.obj_from_bm("sucker", bm, [suck], subsurf=0))
            tube(P, [p + V((-s * .35, -.75, -.55)).normalized() * radii[min(j, 5)] * .45 for j, p in enumerate(q)], [r * .25, r * .6, r * .5, r * .34, r * .2, .01], pink, seg=12, n=48)
            # 先端の棘ひれ
            for k in range(46, 63, 4):
                T = (path[k] - path[k - 1]).normalized(); up = T.orthogonal().normalized()
                if up.z < 0: up = -up
                tube(P, [path[k], path[k] + up * .22 - T * .02, path[k] + up * .38 + T * .12], [.055, .03, .002], dark, seg=8, n=8)
    merge(P, shell, .045, bump=.09, bsize=.22)
    return P


def main():
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    A = abysbell(); B = vridgald()
    for group, prefix, other in ((A, "v_", B), (B, "extra_", A)):
        for o in other: o.hide_render = True
        for o in group: o.hide_render = False
        L.SIX = [(prefix + n, d) for n, d in (("right", (1, 0, 0)), ("left", (-1, 0, 0)), ("front", (0, 1, 0)), ("back", (0, -1, 0)))]
        L.SIX += [(prefix + "34", (-.55, .83, .2)), (prefix + "top", (0, 0, 1))]
        bpy.context.scene.view_settings.exposure = -1.15
        L.render_six(group, outdir, samples, width, flip=True, aspect=1.0, dist=2.7)
    for o in A + B: o.hide_render = False
    for o in A:                                              # 並べた大きさ比(Aは B の手前)
        o.location = o.location + V((0, -5.0, 0))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend"))


main()
