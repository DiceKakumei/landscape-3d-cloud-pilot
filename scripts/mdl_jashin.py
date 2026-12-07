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


def king_face(P, m):
    """王の顔: 横断面の輪を積んだ1枚の滑らかな面に、眉・目のくぼみ・鼻すじ・頬を彫る(骨を貼らない)"""
    # (高さ, 半幅, 前への張り出し, 後ろ)
    K = [(1.712, .004, .078, -.060), (1.728, .018, .086, -.030), (1.752, .036, .086, .005), (1.778, .047, .082, .035),
         (1.802, .063, .083, .062), (1.825, .066, .085, .072), (1.848, .066, .092, .076), (1.875, .062, .080, .074),
         (1.902, .050, .062, .062), (1.922, .032, .040, .042), (1.934, .004, .006, .010)]

    def prof(z):
        n = len(K)
        i = next((i for i in range(n - 1) if K[i][0] <= z <= K[i + 1][0]), n - 2)
        a, b = K[i], K[i + 1]; h = b[0] - a[0]; t = (z - a[0]) / h; out = []
        for c in (1, 2, 3):
            m0 = (b[c] - K[max(i - 1, 0)][c]) / (b[0] - K[max(i - 1, 0)][0]); m1 = (K[min(i + 2, n - 1)][c] - a[c]) / (K[min(i + 2, n - 1)][0] - a[0])
            t2, t3 = t * t, t * t * t
            out.append((2 * t3 - 3 * t2 + 1) * a[c] + (t3 - 2 * t2 + t) * h * m0 + (-2 * t3 + 3 * t2) * b[c] + (t3 - t2) * h * m1)
        return out

    def seg(x, z, p0, p1, w):                                 # 線分からの距離のガウス
        ax, az = p0; bx, bz = p1; dx, dz = bx - ax, bz - az
        t = max(0, min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
        return math.exp(-(((x - ax - dx * t) ** 2 + (z - az - dz * t) ** 2) / (w * w)))

    NZ, NA = 110, 128; bm = bmesh.new(); rings = []
    for i in range(NZ):
        z = K[0][0] + (K[-1][0] - K[0][0]) * i / (NZ - 1); hw, fd, bd = prof(z); ring = []
        for j in range(NA):
            a = 2 * math.pi * j / NA; cx, cy = math.sin(a), -math.cos(a)       # a=0 が正面
            x = hw * math.copysign(abs(cx) ** .9, cx)
            y = (-fd * abs(cy) ** .75) if cy < 0 else bd * cy
            if cy < 0:
                ax = abs(x); f = min(1, -cy * 2.2)
                d = (.015 * seg(ax, z, (.000, 1.833), (.030, 1.842), .0065) + .017 * seg(ax, z, (.030, 1.842), (.064, 1.866), .0070)   # 吊り上がる眉の稜
                     - .019 * seg(ax, z, (.018, 1.819), (.044, 1.829), .0095)                                                          # 切れ長の目のくぼみ
                     + .011 * seg(ax, z, (.000, 1.836), (.000, 1.786), .0060)                                                          # 細い鼻すじ
                     + .008 * seg(ax, z, (.058, 1.806), (.022, 1.778), .0070)                                                          # 高い頬骨
                     - .007 * seg(ax, z, (.050, 1.783), (.030, 1.762), .0100)                                                          # 頬のこけ
                     - .012 * seg(ax, z, (.000, 1.757), (.024, 1.759), .0060)                                                          # 口
                     + .006 * seg(ax, z, (.000, 1.740), (.014, 1.744), .0055)                                                          # 下くちびるの縁
                     + .004 * seg(ax, z, (.000, 1.920), (.000, 1.850), .0045))                                                         # 額の中央の稜
                y -= d * f
            ring.append(bm.verts.new((x, y - .004, z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(NA): bm.faces.new((a[j], a[(j + 1) % NA], b[(j + 1) % NA], b[j]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    P.append(L.obj_from_bm("face", bm, [m], subsurf=1))


def abysbell():
    P = []; rnd = random.Random(1)
    skin = mat("a_skin", "1A1420", 0.45); face = mat("a_face", "241C2C", 0.30, metal=0.25); shellp = mat("a_shell", "1F1826", 0.28, metal=0.3); mouth = mat("a_mouth", "050307", 0.9); tooth = mat("a_tooth", "8F8778", 0.35); horn = mat("a_horn", "2B2024", 0.45)
    memb = mat("a_memb", "301018", 0.4); green = mat("a_green", "1F8F78", 0.4, glow=1.2)
    eye = mat("a_eye", "7A7CFF", 0.3, glow=14); crack = mat("a_crack", "B080FF", 0.3, glow=9); white = mat("a_white", "D8D4E2", 0.4, glow=0.25)
    bone = mat("a_bone", "BDB8CC", 0.35, glow=0.15)
    # 胴(細い腰、広い胸)・首・頭
    tube(P, [(0, .012, .93), (0, .01, 1.02), (0, 0, 1.15), (0, 0, 1.30), (0, -.01, 1.48), (0, .01, 1.60)], [.035, .085, .068, .122, .17, .08], skin, squash=.62)
    tube(P, [(0, .01, 1.57), (0, 0, 1.68), (0, -.02, 1.75)], [.055, .042, .045], skin)
    king_face(P, face)
    for k in range(-4, 5):                                                        # 細かく噛み合う歯(口は閉じ気味)
        x = k * .0050; y = -.0805 + abs(k) ** 1.6 * .0007
        tube(P, [(x, y, 1.7625), (x, y - .001, 1.7555)], [.0021, .0004], tooth, seg=8, n=4)
        tube(P, [(x + .0025, y + .001, 1.7515), (x + .0025, y, 1.7585)], [.0019, .0004], tooth, seg=8, n=4)
    for s in (-1, 1):
        tube(P, [(s * .013, -.0805, 1.8180), (s * .029, -.0835, 1.8245), (s * .050, -.0715, 1.8335)], [.0008, .0052, .0005], eye, seg=8, n=14)
        # 王冠: 節のある大角2本と、額から立つ細い角
        horn_path = [(s * .030, -.005, 1.900), (s * .088, .012, 1.975), (s * .132, .004, 2.085), (s * .120, -.022, 2.175), (s * .082, -.040, 2.245)]
        ridges = [(.028 * (1 - i / 36) ** .8 + .0015) * (1.16 if i % 3 == 0 else 1.0) for i in range(37)]
        tube(P, horn_path, ridges, horn, seg=12, n=73)
        for a, b, r in (((.010, -.062, 1.900), (.016, -.060, 1.985), .0085), ((.034, -.048, 1.892), (.058, -.045, 1.955), .0080), ((.058, -.015, 1.880), (.100, -.008, 1.922), .0075)):
            a, b = V((s * a[0], a[1], a[2])), V((s * b[0], b[1], b[2]))
            tube(P, [a, a.lerp(b, .5) + V((0, -.008, 0)), b], [r, r * .55, .0004], horn, seg=8, n=10)
        for a, b in (((.060, -.020, 1.790), (.094, -.012, 1.768)), ((.040, -.045, 1.745), (.062, -.050, 1.712))):      # あごの後ろの棘
            tube(P, [(s * a[0], a[1], a[2]), (s * b[0], b[1], b[2])], [.0085, .0004], horn, seg=8, n=6)
        # こめかみの翼(小ぶりで上向き。腕の骨+指の骨3本+えぐれた膜)
        root = V((s * .060, .012, 1.842)); wrist = V((s * .150, .026, 1.925))
        tube(P, [root, V((s * .100, .016, 1.900)), wrist], [.015, .011, .008], horn, seg=8, n=14)
        tube(P, [wrist, wrist + V((s * .004, -.006, .036)), wrist + V((s * .022, -.010, .056))], [.0075, .0045, .0005], horn, seg=8, n=10)
        tips = [V((s * .315, .052, 1.960)), V((s * .262, .052, 1.842)), V((s * .165, .040, 1.775))]
        fingers = [tube(P, [wrist, wrist.lerp(t_, .5) + V((0, -.004, .022)), t_], [.007, .0045, .0005], horn, seg=8, n=13) for t_ in tips]
        edge = fingers + [L.catmull([root, V((s * .082, .018, 1.805)), V((s * .088, .020, 1.772))], 13)]
        for a, b in zip(edge, edge[1:]):
            def pull(k):
                t = k / 12; return a[k].lerp(b[k], .5).lerp(wrist, .30 * t ** 3)
            for k in range(12):
                for q in ([a[k], a[k + 1], pull(k + 1), pull(k)], [pull(k), pull(k + 1), b[k + 1], b[k]]):
                    if len({tuple(round(c, 5) for c in v) for v in q}) == 4: plate(P, q, memb, .0035)
        # 王の襟: 胸から肩の上へ反り上がる甲殻の板と、緑の差し色
        collar = [V((s * .020, -.100, 1.500)), V((s * .120, -.092, 1.545)), V((s * .225, -.050, 1.610)), V((s * .345, .010, 1.720)),
                  V((s * .250, .030, 1.575)), V((s * .175, -.020, 1.500)), V((s * .085, -.090, 1.455))]
        plate(P, collar, shellp, .024); P[-1].name = "plate_collar"
        bv = P[-1].modifiers.new("bev", "BEVEL"); bv.width = .009; bv.segments = 4
        tube(P, [collar[0], collar[1], collar[2], collar[3]], [.007, .011, .010, .001], skin, seg=8, n=24)
        tube(P, [(s * .165, -.092, 1.548), (s * .205, -.075, 1.578), (s * .262, -.045, 1.628)], [.0015, .0085, .001], green, seg=8, n=12)
        tube(P, [(s * .13, .01, 1.52), (s * .20, .005, 1.55), (s * .25, .012, 1.56)], [.062, .045, .012], skin)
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
        hip = V((s * .075, .01, 1.00)); top = V((s * .018, .012, 1.12)); kn = V((s * .15, -.05, .55)); an = V((s * .19, .04, .09))
        tube(P, [top, hip, hip.lerp(kn, .45) + V((s * .012, 0, 0)), kn], [.03, .074, .058, .038], skin)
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
    ball(P, (0, .012, 1.0), .078, skin, (1.15, .8, 1.0))           # 腰の継ぎ目を埋める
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
    # 胸の稲妻状の亀裂(中心から上下左右へ枝分かれ)。体と襟の表面に沿わせる
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    surf = [BVHTree.FromObject(o, dg) for o in P if o.name.startswith(("merged_a_skin", "plate_collar"))]

    def on_skin(q):
        hits = [h[0].y for h in (t.ray_cast(V((q.x, -1, q.z)), V((0, 1, 0))) for t in surf) if h[0] is not None]
        return V((q.x, min(hits) - .003, q.z)) if hits else q

    def bolt(a, b, r, fork=True):
        pts = [a] + [a.lerp(b, i / 5) + V((rnd.uniform(-.016, .016), 0, rnd.uniform(-.016, .016))) for i in range(1, 5)] + [b]
        fine = [on_skin(u.lerp(w, t / 6)) for u, w in zip(pts, pts[1:]) for t in range(6)] + [on_skin(b)]
        tube(P, fine, [r, r * .65, r * .35, .001], crack, seg=8, n=len(fine))
        if fork:
            m_ = pts[2]; bolt(m_, m_ + (b - a) * .35 + V((rnd.uniform(-.05, .05), 0, rnd.uniform(-.04, .04))), r * .55, False)
    c = V((0, 0, 1.425))
    ball(P, on_skin(c), .024, crack, (1, .35, 1.5))
    for end in ((.12, 0, 1.515), (-.12, 0, 1.52), (.095, 0, 1.37), (-.09, 0, 1.372), (.015, 0, 1.55), (.025, 0, 1.22), (-.035, 0, 1.285)):
        bolt(c, V(end), .0095)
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
    A = abysbell()
    head = [o for o in A if o.name.startswith("face")]
    studio0 = L.studio
    for group, prefix, dist in ((A, "v_", 2.7), (head, "extra_", 9.0)):
        if prefix == "extra_":
            def studio_low(objs, *a, **k):
                r = studio0(objs, *a, **k); bpy.context.scene.objects["backdrop"].location.z -= 2.0; return r
            L.studio = studio_low
        L.SIX = [(prefix + n, d) for n, d in (("right", (1, 0, 0)), ("left", (-1, 0, 0)), ("front", (0, 1, 0)), ("back", (0, -1, 0)))]
        L.SIX += [(prefix + "34", (-.55, .83, .12)), (prefix + "top", (0, 0, 1))]
        bpy.context.scene.view_settings.exposure = -1.15
        L.render_six(group, outdir, samples, width, flip=True, aspect=1.0, dist=dist)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend"))

main()
