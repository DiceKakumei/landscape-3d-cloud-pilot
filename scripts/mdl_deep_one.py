"""
深きものども(Deep One。ラヴクラフト「インスマスの影」1936年)。身長約1.75m、Aポーズで直立。
形の根拠: 原作の描写(灰緑色・白い腹・ぬめる肌・背のうろこの隆起・魚の頭・閉じない飛び出た目・首の横で動くえら・水かきのある長い手足)と、
画像生成AIで作った元絵と6面図(毎日クトゥルフ/アーティファクト/作品/20261218_2200_deep_ones/ref/)。生成AIのメッシュは使わない。
作り方: 体はメタボール(楕円体とカプセル)を溶かし合わせた有機的な塊 → メッシュ化 → ボクセルで四角形に組み直し → ボロノイで鱗の凹凸。
目・瞳・唇・爪・背びれ・水かきは別の部品。色は頂点色(腹は白っぽく、背は濃い緑、えらは赤)。glbは three.js(ショート)でそのまま読む。
座標: 足元の中心が原点、+Z=上、顔は-Y、キャラの右手は-X。m。
実行: gh workflow run model.yml -f script=mdl_deep_one -f tag=deepone-v1
"""
import bpy, bmesh, sys, os, math, random
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector, Matrix, noise

PI = math.pi
V = Vector
BODY = None   # 体のすべての筒(bmesh)。最後にボクセルで1つに融合する
NR = 24       # 断面の点の数


def ring_at(c, X, Y, w, df, db=None, n=NR):
    """中心c、横X・前Y方向の楕円の輪。前(+Y方向)の奥行きdf、後ろdb"""
    db = df if db is None else db
    return [c + X * (w * math.cos(2 * PI * k / n)) + Y * ((df if math.sin(2 * PI * k / n) > 0 else db) * math.sin(2 * PI * k / n)) for k in range(n)]


def loft(rings):
    """輪の列を筒にし、両端を扇で閉じる(ボクセルで組み直すので三角形でよい)"""
    R = [[BODY.verts.new(p) for p in r] for r in rings]; n = len(R[0])
    for a, b in zip(R, R[1:]):
        for k in range(n): BODY.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    for r, rev in ((R[0], True), (R[-1], False)):
        c = BODY.verts.new(sum((v.co for v in r), V()) / n)
        for k in range(n):
            f = (c, r[k], r[(k + 1) % n]); BODY.faces.new(f[::-1] if rev else f)


def stack(rows):
    """水平の輪を積む: rows=[(z, yc, 半幅, 前の奥行き, 後ろの奥行き)]。顔・前は-Y"""
    loft([ring_at(V((0, yc, z)), V((1, 0, 0)), V((0, -1, 0)), w, df, db) for z, yc, w, df, db in rows])


def limb(pts, rs, n=NR):
    """道に沿って太さの変わる丸い筒。途中は滑らかに補間"""
    P = [V(p) for p in pts]; out = []
    K = 6
    for i in range(len(P) - 1):
        for k in range(K + (1 if i == len(P) - 2 else 0)):
            t = k / K; out.append((P[i].lerp(P[i + 1], t), rs[i] + (rs[i + 1] - rs[i]) * t))
    rings = []
    for j, (p, r) in enumerate(out):
        T = (out[min(j + 1, len(out) - 1)][0] - out[max(j - 1, 0)][0]).normalized()
        X = T.cross(V((0, 1, 0)) if abs(T.y) < 0.9 else V((1, 0, 0))).normalized(); Y = X.cross(T)
        rings.append(ring_at(p, X, Y, r, r))
    loft(rings)


def blob(c, sx, sy, sz):
    """楕円体(筋肉のふくらみ・ひざ・かかと)"""
    c = V(c); rows = []
    for i in range(9):
        t = -1 + 2 * i / 8; k = math.sqrt(max(1e-4, 1 - t * t))
        rows.append(ring_at(c + V((0, 0, t * sz)), V((1, 0, 0)), V((0, -1, 0)), sx * k, sy * k))
    loft(rows)


def body():
    global BODY
    BODY = bmesh.new()
    # 胴: 骨盤→腰→胸→肩→のど(首は無く、のどがそのまま頭になる)。やや猫背で、上ほど前へ
    stack([(0.84, 0.01, 0.10, 0.08, 0.08), (0.88, 0.01, 0.145, 0.095, 0.11), (0.95, 0.0, 0.155, 0.10, 0.115),
           (1.03, -0.005, 0.14, 0.095, 0.095), (1.10, -0.01, 0.13, 0.095, 0.09), (1.18, -0.015, 0.145, 0.105, 0.095),
           (1.26, -0.02, 0.162, 0.115, 0.10), (1.33, -0.025, 0.178, 0.11, 0.10), (1.39, -0.025, 0.19, 0.095, 0.095),
           (1.43, -0.03, 0.16, 0.10, 0.09), (1.47, -0.04, 0.15, 0.12, 0.085)])
    # 頭: 魚の頭。前へ大きく突き出し、頭頂は低く丸い。口は1.52の高さで横に広い
    stack([(1.45, -0.04, 0.15, 0.12, 0.085), (1.50, -0.06, 0.148, 0.155, 0.085), (1.545, -0.07, 0.142, 0.175, 0.085),
           (1.59, -0.07, 0.135, 0.17, 0.085), (1.64, -0.06, 0.12, 0.15, 0.08), (1.68, -0.05, 0.095, 0.12, 0.07),
           (1.71, -0.04, 0.06, 0.08, 0.05), (1.725, -0.035, 0.02, 0.03, 0.02)])
    for s in (-1, 1):
        blob((s * 0.125, -0.115, 1.625), 0.06, 0.065, 0.06)      # 目の土台(横に張り出す)
        blob((s * 0.13, 0.0, 1.38), 0.075, 0.075, 0.06)          # 肩の丸み
        blob((s * 0.09, 0.05, 0.9), 0.08, 0.07, 0.08)            # 尻
        # 脚: ももは太く、すねは細く長い。ひざは少し前
        limb([(s * 0.095, 0.02, 0.93), (s * 0.105, -0.01, 0.72), (s * 0.11, -0.025, 0.52), (s * 0.105, 0.0, 0.3), (s * 0.1, 0.03, 0.09)],
             [0.085, 0.07, 0.05, 0.045, 0.032])
        blob((s * 0.11, -0.03, 0.52), 0.05, 0.05, 0.055)          # ひざ
        blob((s * 0.105, 0.025, 0.33), 0.045, 0.05, 0.08)         # ふくらはぎ
        limb([(s * 0.1, 0.04, 0.06), (s * 0.105, -0.04, 0.03), (s * 0.11, -0.13, 0.025)], [0.035, 0.035, 0.03])   # 足の甲
        # 腕: 肩の中から出て、長く、手首はももの中ほど
        limb([(s * 0.15, 0.0, 1.38), (s * 0.24, 0.02, 1.26), (s * 0.29, 0.03, 1.12), (s * 0.325, 0.01, 0.98), (s * 0.345, -0.015, 0.85)],
             [0.055, 0.048, 0.038, 0.034, 0.027])
        blob((s * 0.25, 0.015, 1.25), 0.05, 0.05, 0.07)          # 二の腕
        limb([(s * 0.345, -0.015, 0.86), (s * 0.355, -0.025, 0.74)], [0.032, 0.03])   # 手のひら
        blob((s * 0.355, -0.025, 0.78), 0.05, 0.025, 0.055)       # 手のひらを平たく広く
    # 唇: 下がった口の上下2本(厚い)
    for dz, r in ((0.012, 0.013), (-0.012, 0.015)):
        pts = []
        for i in range(13):
            x = -0.11 + 0.22 * i / 12; u = min(0.999, abs(x) / 0.142)
            pts.append((x, -0.07 - 0.172 * math.sqrt(1 - u * u) + 0.012, 1.53 + dz - 0.035 * u * u))
        limb(pts, [r] * len(pts))
    # えら: 首の横の3本の盛り上がった縁
    for s in (-1, 1):
        for i in range(3):
            y = -0.06 + i * 0.035
            limb([(s * 0.148, y, 1.545), (s * 0.152, y + 0.012, 1.49), (s * 0.145, y + 0.02, 1.44)], [0.008, 0.01, 0.007])


def fingers(s, base, dirs, lens, r0, bm_claw, bm_web):
    """指: 根元base から dirs の方向へ。メタボールで指、bmeshで水かきと爪"""
    tips = []
    for d, ln in zip(dirs, lens):
        d = V(d).normalized(); p0 = V(base); mid = p0 + d * ln * 0.5 + V((0, -0.008, 0)); tip = p0 + d * ln
        limb([p0, mid, tip], [r0, r0 * 0.8, r0 * 0.5], n=12)
        tips.append((p0, mid, tip, d))
        cone(bm_claw, tip, d, r0 * 0.55, ln * 0.22)
    # 水かき: 隣の指の間を、指の8割の所までつなぐ薄い膜(四角形の格子)
    for (a0, am, at, _), (b0, bm_, bt, _) in zip(tips, tips[1:]):
        rows = []
        for t in (0.0, 0.35, 0.7):
            pa = a0.lerp(at, t * 0.85 + 0.05); pb = b0.lerp(bt, t * 0.85 + 0.05)
            sag = 0.25 * t
            row = [pa.lerp(pb, u) for u in (0, 0.33, 0.67, 1.0)]
            # 真ん中ほど根元側へたるむ
            row = [p.lerp(a0.lerp(b0, k / 3), sag * math.sin(PI * k / 3)) for k, p in enumerate(row)]
            rows.append(row)
        sheet(bm_web, rows, 0.0025)


def sheet(bm, rows, th):
    """点の格子から、厚さthの膜(閉じた四角形の板)"""
    nv, nu = len(rows), len(rows[0])
    # 膜の法線
    n = (rows[1][0] - rows[0][0]).cross(rows[0][1] - rows[0][0]).normalized()
    T = [[bm.verts.new(p + n * th / 2) for p in r] for r in rows]; B = [[bm.verts.new(p - n * th / 2) for p in r] for r in rows]
    for j in range(nv - 1):
        for i in range(nu - 1):
            bm.faces.new((T[j][i], T[j][i + 1], T[j + 1][i + 1], T[j + 1][i])); bm.faces.new((B[j][i], B[j + 1][i], B[j + 1][i + 1], B[j][i + 1]))
    loop = [(0, i) for i in range(nu)] + [(j, nu - 1) for j in range(1, nv)] + [(nv - 1, i) for i in range(nu - 2, -1, -1)] + [(j, 0) for j in range(nv - 2, 0, -1)]
    for a, b in zip(loop, loop[1:] + loop[:1]):
        bm.faces.new((T[a[0]][a[1]], T[b[0]][b[1]], B[b[0]][b[1]], B[a[0]][a[1]]))


def cone(bm, base, d, r, ln, n=8):
    """爪・とげ: base から d 方向の円錐(四角形の輪を重ね、先は小さな輪で閉じる)"""
    d = V(d).normalized(); a = d.orthogonal().normalized(); b = d.cross(a)
    rings = []
    for t, k in ((0.0, 1.0), (0.4, 0.75), (0.75, 0.4), (1.0, 0.06)):
        c = V(base) + d * ln * t + (V((0, 0, -1)) if d.z > -0.7 else V((0, -1, 0))) * (ln * 0.15 * t * t)
        rings.append([bm.verts.new(c + (a * math.cos(2 * PI * i / n) + b * math.sin(2 * PI * i / n)) * r * k) for i in range(n)])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n): bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    for rr, rev in ((rings[0], True), (rings[-1], False)):
        c = bm.verts.new(sum((v.co for v in rr), V()) / n)
        for i in range(0, n, 2):   # 4角形で閉じる
            q = (c, rr[i], rr[(i + 1) % n], rr[(i + 2) % n])
            bm.faces.new(q[::-1] if rev else q)


def hands_feet(bm_claw, bm_web):
    for s in (-1, 1):
        # 手: 4本の長い指。手のひらは体の外側を向かず、内側(太もも側)を向く
        base = V((s * 0.355, -0.025, 0.745))
        dirs = [(s * 0.25, -0.35, -1), (s * 0.1, -0.12, -1), (s * -0.02, 0.05, -1), (s * -0.12, 0.2, -1)]
        fingers(s, base, dirs, [0.19, 0.23, 0.22, 0.17], 0.015, bm_claw, bm_web)
        # 足: 4本の長い指が前へ扇状
        fb = V((s * 0.11, -0.13, 0.03))
        dirs = [(s * 0.55, -1, -0.12), (s * 0.18, -1, -0.12), (s * -0.12, -1, -0.12), (s * -0.42, -1, -0.12)]
        fingers(s, fb, dirs, [0.1, 0.13, 0.13, 0.1], 0.014, bm_claw, bm_web)


def crest(bm):
    """背びれ: 頭頂から背骨に沿って、とげが並ぶ"""
    path = [V((0, -0.12, 1.7)), V((0, -0.02, 1.73)), V((0, 0.08, 1.66)), V((0, 0.12, 1.5)), V((0, 0.12, 1.32)), V((0, 0.1, 1.12))]
    pts = []
    for i in range(len(path) - 1):
        for k in range(4): pts.append(path[i].lerp(path[i + 1], k / 4))
    for i, p in enumerate(pts):
        out = V((0, 0.4, 1)).normalized() if p.z > 1.6 else V((0, 1, 0.35)).normalized()
        h = 0.045 * (1 - 0.6 * i / len(pts)) * (0.8 + 0.4 * ((i * 7) % 3) / 2)
        cone(bm, p - out * 0.02, out, 0.009, h + 0.02, n=8)


def eyes():
    """飛び出した、まぶたの無い目: 白目+虹彩(黄緑)+縦長の瞳。目の土台から外前方へ"""
    objs = []
    eye_m, _ = L.principled("eye", (0.62, 0.6, 0.32), rough=0.08, coat=1.0)
    pup_m, _ = L.principled("pupil", (0.01, 0.01, 0.01), rough=0.05, coat=1.0)
    for s in (-1, 1):
        c = V((s * 0.15, -0.13, 1.63)); d = V((s * 0.8, -0.58, 0.12)).normalized()
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.06)
        bmesh.ops.translate(bm, verts=bm.verts, vec=c)
        o = L.obj_from_bm(f"eye_{'R' if s < 0 else 'L'}", bm, [eye_m], subsurf=1); objs.append(o)
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.022)
        bmesh.ops.scale(bm, vec=(0.45, 0.45, 1.2), verts=bm.verts)
        R = d.to_track_quat("Y", "Z").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=R, verts=bm.verts)
        bmesh.ops.translate(bm, verts=bm.verts, vec=c + d * 0.053)
        objs.append(L.obj_from_bm(f"pupil_{'R' if s < 0 else 'L'}", bm, [pup_m], subsurf=1))
    return objs


def sm01(a, b, x):
    x = max(0.0, min(1.0, (x - a) / (b - a))); return x * x * (3 - 2 * x)


def skin_mesh(_):
    """筒の集まり→ボクセルで1つの面に融合→鱗の凹凸→頂点色"""
    me = bpy.data.meshes.new("deep_one"); BODY.to_mesh(me); BODY.free()
    o = bpy.data.objects.new("deep_one", me); L.sc().collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    me.remesh_voxel_size = 0.005; me.remesh_voxel_adaptivity = 0.0
    bpy.ops.object.voxel_remesh()
    sm = o.modifiers.new("smooth", "CORRECTIVE_SMOOTH"); sm.iterations = 14; sm.smooth_type = "LENGTH_WEIGHTED"
    bpy.ops.object.modifier_apply(modifier="smooth")
    # 鱗: ボロノイの縁で少し凹ませる(腹・顔は弱く)
    tex = bpy.data.textures.new("scales", "VORONOI"); tex.noise_scale = 0.018; tex.distance_metric = "DISTANCE"
    tex.color_mode = "INTENSITY"; tex.weight_1 = 1.0; tex.weight_2 = 0.0
    vg = o.vertex_groups.new(name="scaly")
    for v in me.vertices:
        p = v.co; belly = (p.y < -0.04 and abs(p.x) < 0.11 and 0.85 < p.z < 1.5)
        face = p.z > 1.42 and p.y < -0.08
        vg.add([v.index], 0.25 if (belly or face) else 1.0, "REPLACE")
    ds = o.modifiers.new("scales", "DISPLACE"); ds.texture = tex; ds.strength = -0.0035; ds.mid_level = 0.0; ds.vertex_group = "scaly"; ds.texture_coords = "OBJECT"
    bpy.ops.object.modifier_apply(modifier="scales")
    for p in me.polygons: p.use_smooth = True
    # 頂点色
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
    G1, G2, BEL, GILL, LIP = V((0.045, 0.065, 0.05)), V((0.08, 0.11, 0.075)), V((0.24, 0.25, 0.19)), V((0.55, 0.16, 0.16)), V((0.38, 0.30, 0.28))
    for v in me.vertices:
        p = v.co; n = v.normal
        c = G1.lerp(G2, max(0, min(1, 0.5 + 0.9 * noise.noise(p * 14))))
        a = math.atan2(-(p.y + 0.02), abs(p.x) + 1e-6)                      # 胴の中心から見た前向きの角度(位置だけで決める=ブロック状にならない)
        sz = sm01(0.8, 0.9, p.z) * (1 - sm01(1.5, 1.56, p.z))
        if abs(p.x) < 0.2: c = c.lerp(BEL, sm01(0.55, 1.15, a) * sz)        # 腹・胸・のど
        if p.z > 1.52 and p.y < -0.17: c = c.lerp(BEL * 0.85, 0.5)           # 口先
        if abs(abs(p.x) - 0.15) < 0.03 and -0.08 < p.y < 0.05 and 1.42 < p.z < 1.56 and abs(n.x) > 0.5: c = c.lerp(GILL, 0.85)   # えら
        if abs(p.z - 1.53 + 0.035 * min(1, abs(p.x) / 0.142) ** 2) < 0.004 and p.y < -0.12: c = c.lerp(V((0.12, 0.05, 0.05)), 0.7)   # 口の合わせ目
        if n.y > 0.4 and p.z > 0.9: c = c * 0.8                              # 背は濃い
        ca.data[v.index].color = (*c, 1)
    m = bpy.data.materials.new("skin"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"; nt.links.new(vc.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.32; b.inputs["Coat Weight"].default_value = 0.6; b.inputs["Coat Roughness"].default_value = 0.08   # ぬめり
    me.materials.append(m)
    return o


def build():
    mb = body()
    bm_claw, bm_web, bm_crest = bmesh.new(), bmesh.new(), bmesh.new()
    hands_feet(bm_claw, bm_web)
    crest(bm_crest)
    skin = skin_mesh(mb)
    claw_m, _ = L.principled("claw", (0.72, 0.66, 0.5), rough=0.3)
    web_m, _ = L.principled("web", (0.55, 0.42, 0.4), rough=0.35, coat=0.5)
    crest_m, _ = L.principled("crest", (0.28, 0.3, 0.22), rough=0.4)
    objs = [skin, L.obj_from_bm("claws", bm_claw, [claw_m], subsurf=1), L.obj_from_bm("webs", bm_web, [web_m], subsurf=1),
            L.obj_from_bm("crest", bm_crest, [crest_m], subsurf=1)] + eyes()
    return objs


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = build()
    import json
    reports = [L.topo_report(o, o.name == "webs") for o in objs if o.type == "MESH"]
    for r in reports: print("TOPO", json.dumps(r, ensure_ascii=False))
    L.save(objs, outdir, reports)
    L.render_six(objs, outdir, samples, width, flip=True, aspect=4 / 3, dist=3.2)
    L.render_review(objs, outdir, samples, width, views=[("hero", (-0.55, -0.8, 0.25)), ("side", (0.95, -0.2, 0.15))])
