"""
人体(10代後半の女性・身長約170cm・Tポーズ)。写実の体と材質に、アニメ寄りの顔。一から手作り(既存メッシュは使わない)。
形の根拠: ユーザー提供の三面図(衣装・頭部・髪の分割・衣装の分解図)。シルバーの外はねショート、緑の目、メガネ、
紫のシャツ+黒のジップパーカー(フード付き・前開き)、生成りのスキニーパンツ、黒の編み上げブーツ、ベルト、ドッグタグ、紫のショルダーバッグ。
写実の共通ルール: 四角形のケージ+Subdivision(角は全部丸い)、平らな面にも微細な凹凸、見える細部を省かない。
座標: 足元の中心が原点、+Z=上、顔は-Y(Blender標準。リグを入れやすい)、キャラの右手は-X。m。
実行: blender --background --python scripts/mdl_human.py -- out 32 1024
"""
import bpy, bmesh, sys, os, math, json, random
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

PI = math.pi


# ================= 断面・形の道具 =================
def sel(rx, ry, n=16, p=2.0, ryn=None, rxn=None):
    """超楕円の断面(u,v)。p>2で四角寄り、p<2でとがる。ryn/rxn=負の側の半径"""
    pts = []
    for k in range(n):
        a = 2 * PI * k / n; c, s = math.cos(a), math.sin(a); e = 2 / p
        pts.append(((rx if c >= 0 else (rxn or rx)) * math.copysign(abs(c) ** e, c),
                    (ry if s >= 0 else (ryn or ry)) * math.copysign(abs(s) ** e, s)))
    return pts


def crescent(w, t, n=12, bend=0.3):
    """髪の房の断面: 平たいレンズ形で、両端が頭の側へ反る(v=外向き)"""
    return [(w / 2 * math.cos(2 * PI * k / n), t / 2 * math.sin(2 * PI * k / n) - bend * t * math.cos(2 * PI * k / n) ** 2) for k in range(n)]


def thick_line(pts, th):
    """2Dの折れ線に厚みをつけた閉じた輪(左側→右側を逆順)。strip_capで塞ぐ"""
    P = [Vector(p) for p in pts]; n = len(P); A, B = [], []
    for i in range(n):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized(); nr = Vector((-t.y, t.x))
        A.append(tuple(P[i] + nr * th / 2)); B.append(tuple(P[i] - nr * th / 2))
    return A + B[::-1]


def rings_on(path, ups, sec, scales=None, closed=False):
    """道pathの各点に断面を置く。u=接線×up(横)、v=up側。ups=1つ(tuple)か点ごと(list)。sec=1つか点ごと(listのlist)"""
    n = len(path); out = []
    for i, p in enumerate(path):
        nx = path[(i + 1) % n] if closed else path[min(i + 1, n - 1)]
        pv = path[i - 1] if closed else path[max(i - 1, 0)]
        T = (nx - pv).normalized()
        up = Vector(ups[i]) if isinstance(ups, list) else Vector(ups)
        X = T.cross(up)
        if X.length < 1e-9: X = T.orthogonal()
        X.normalize(); Y = X.cross(T).normalized()
        sc_ = sec[i] if isinstance(sec[0], list) else sec
        s = scales[i] if scales else 1.0
        out.append([p + (X * u + Y * v) * s for u, v in sc_])
    return out


def strip_cap(bm, r, mat=0):
    """「表側N点+裏側N点(逆順)」の輪を、表と裏を結ぶ四角形の帯で塞ぐ(布の縁・厚み)"""
    N = len(r) // 2
    for i in range(N - 1):
        bm.faces.new((r[i], r[i + 1], r[2 * N - 2 - i], r[2 * N - 1 - i])).material_index = mat


def skin(bm, rings, mat=0, caps=("coons", "coons"), closed=False, mats=None, uv=False):
    """輪を順につないだ四角形の筒。caps: coons(格子で塞ぐ)/strip(帯)/None。closed=輪の列が一周する(リング状)"""
    R = [[bm.verts.new(p) for p in r] for r in rings]; m = len(R[0]); n = len(R)
    uvl = bm.loops.layers.uv.verify() if uv else None
    for i in range(n if closed else n - 1):
        a, b = R[i], R[(i + 1) % n]; mi = mats[i] if mats else mat
        for k in range(m):
            f = bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k])); f.material_index = mi
            if uvl:
                for lp, (uu, vv) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                    lp[uvl].uv = (uu / m, vv / (n - 1))
    if not closed:
        for r, c, mi in ((R[0], caps[0], mats[0] if mats else mat), (R[-1], caps[1], mats[-1] if mats else mat)):
            if c == "coons": L.cap(bm, r, mi)
            elif c == "strip": strip_cap(bm, r, mi)
    return R


def shell2(bm, outer, inner, mats=None, mat=0):
    """外側と内側の輪の列から、厚みのある筒(袖・ベルト)。両端は表と裏を結ぶ"""
    O = [[bm.verts.new(p) for p in r] for r in outer]; I = [[bm.verts.new(p) for p in r] for r in inner]
    m, n = len(O[0]), len(O)
    for i in range(n - 1):
        mi = mats[i] if mats else mat
        for k in range(m):
            k1 = (k + 1) % m
            bm.faces.new((O[i][k], O[i][k1], O[i + 1][k1], O[i + 1][k])).material_index = mi
            bm.faces.new((I[i][k], I[i + 1][k], I[i + 1][k1], I[i][k1])).material_index = mi
    for i, mi in ((0, mats[0] if mats else mat), (n - 1, mats[-1] if mats else mat)):
        for k in range(m):
            k1 = (k + 1) % m
            bm.faces.new((O[i][k], I[i][k], I[i][k1], O[i][k1])).material_index = mi


def slab(bm, top, bot, uvs=None, mat=0):
    """格子(top/bot は [行][列] の点)から、厚みのある板(目)"""
    nv, nu = len(top), len(top[0])
    Tt = [[bm.verts.new(p) for p in row] for row in top]; Bb = [[bm.verts.new(p) for p in row] for row in bot]
    uvl = bm.loops.layers.uv.verify() if uvs else None
    for j in range(nv - 1):
        for i in range(nu - 1):
            f = bm.faces.new((Tt[j][i], Tt[j][i + 1], Tt[j + 1][i + 1], Tt[j + 1][i])); f.material_index = mat
            if uvl:
                for lp, (jj, ii) in zip(f.loops, ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))): lp[uvl].uv = uvs[jj][ii]
            bm.faces.new((Bb[j][i], Bb[j + 1][i], Bb[j + 1][i + 1], Bb[j][i + 1])).material_index = mat
    loop = [(0, i) for i in range(nu)] + [(j, nu - 1) for j in range(1, nv)] + [(nv - 1, i) for i in range(nu - 2, -1, -1)] + [(j, 0) for j in range(nv - 2, 0, -1)]
    for a, b in zip(loop, loop[1:] + loop[:1]):
        bm.faces.new((Tt[a[0]][a[1]], Tt[b[0]][b[1]], Bb[b[0]][b[1]], Bb[a[0]][a[1]])).material_index = mat


def sring(z, W, Df, Db, n=48, p=2.2, yc=0.0):
    """水平の輪(前=-Y側の奥行きDf、後ろDb)。k=0が正面"""
    e = 2 / p; out = []
    for k in range(n):
        a = 2 * PI * k / n - PI / 2; c, s = math.cos(a), math.sin(a)
        out.append(Vector((W * math.copysign(abs(c) ** e, c), yc + (Df if s < 0 else Db) * math.copysign(abs(s) ** e, s), z)))
    return out


def lerp_rows(rows, z, col=0):
    """表rows(col列目が昇順)を z で線形補間"""
    if z <= rows[0][col]: return list(rows[0])
    for a, b in zip(rows, rows[1:]):
        if z <= b[col]:
            t = (z - a[col]) / (b[col] - a[col]); return [x + (y - x) * t for x, y in zip(a, b)]
    return list(rows[-1])


def circle_path(c, nrm, r, n=12):
    a = nrm.orthogonal().normalized(); b = nrm.cross(a).normalized()
    return [c + (a * math.cos(2 * PI * k / n) + b * math.sin(2 * PI * k / n)) * r for k in range(n)]


def torus(bm, c, nrm, r, rt, mat=0, n=12):
    skin(bm, rings_on(circle_path(c, nrm, r, n), tuple(nrm), sel(rt, rt, 8), closed=True), mat, closed=True)


def new(name, bm, mats, subsurf=2):
    return L.obj_from_bm(name, bm, mats, subsurf=subsurf)


# ---------- 表面に沿わせる(評価後=Subdivision後の形で) ----------
def bvh_of(objs):
    dg = bpy.context.evaluated_depsgraph_get(); V, P = [], []
    for o in objs:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); off = len(V)
        V += [o.matrix_world @ v.co for v in me.vertices]; P += [[off + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(V, P)


def ray(T, o, d):
    o, d = Vector(o), Vector(d).normalized(); hit, n, _, _ = T.ray_cast(o, d)
    if hit is None: raise RuntimeError(f"ray miss {tuple(o)} {tuple(d)}")
    return hit, (-n if n.dot(d) > 0 else n)


def near(T, p):
    p = Vector(p); loc, n, _, _ = T.find_nearest(p)
    return loc, (-n if n.dot(p - loc) < 0 else n)


def drape(T, ctrl, n, off, keep=0):
    """制御点を滑らかにつないで n 点にし、各点を面の一番近い所+法線*offへ。両端keep点はそのまま。返り値: 点, 法線"""
    path = L.catmull(ctrl, n); P, N_ = [], []
    for i, p in enumerate(path):
        loc, nr = near(T, p)
        if keep <= i < n - keep: P.append(loc + nr * off)
        else: P.append(p)
        N_.append(nr)
    return P, N_


# ================= 材質 =================
def tb(m, b, kind, scale, strength, dist, prev=None, coord="Object", wdir="X", distort=0.0):
    """微細な凹凸を1つ重ねる(NOISE/VORONOI/WAVE→Bump)。prev=前のBump(数珠つなぎ)"""
    nt = m.node_tree; N = nt.nodes.new; K = nt.links.new
    tc = N("ShaderNodeTexCoord")
    if kind == "NOISE":
        t = N("ShaderNodeTexNoise"); t.inputs["Detail"].default_value = 6; out = t.outputs["Fac"]
    elif kind == "VORONOI":
        t = N("ShaderNodeTexVoronoi"); out = t.outputs["Distance"]
    else:
        t = N("ShaderNodeTexWave"); t.bands_direction = wdir; t.inputs["Distortion"].default_value = distort
        t.inputs["Detail"].default_value = 2; out = t.outputs["Fac"]
    t.inputs["Scale"].default_value = scale; K(tc.outputs[coord], t.inputs["Vector"])
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength; bp.inputs["Distance"].default_value = dist
    K(out, bp.inputs["Height"])
    if prev: K(prev.outputs["Normal"], bp.inputs["Normal"])
    K(bp.outputs["Normal"], b.inputs["Normal"]); return bp


def ribs(m, b, center, axis, count, strength, prev=None):
    """リブ編み: 軸まわりの角度で縞(裾=Z軸、袖口=X軸)"""
    nt = m.node_tree; N = nt.nodes.new; K = nt.links.new
    tc = N("ShaderNodeTexCoord"); sub = N("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"; sub.inputs[1].default_value = center
    K(tc.outputs["Object"], sub.inputs[0])
    mp = N("ShaderNodeMapping")
    if axis == "X": mp.inputs["Rotation"].default_value = (0, PI / 2, 0)
    K(sub.outputs["Vector"], mp.inputs["Vector"])
    gr = N("ShaderNodeTexGradient"); gr.gradient_type = "RADIAL"; K(mp.outputs["Vector"], gr.inputs["Vector"])
    mu = N("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = 2 * PI * count; K(gr.outputs["Fac"], mu.inputs[0])
    si = N("ShaderNodeMath"); si.operation = "SINE"; K(mu.outputs[0], si.inputs[0])
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength; bp.inputs["Distance"].default_value = 0.0006
    K(si.outputs[0], bp.inputs["Height"])
    if prev: K(prev.outputs["Normal"], bp.inputs["Normal"])
    K(bp.outputs["Normal"], b.inputs["Normal"]); return bp


def fabric(name, color, rough, sheen=0.4, weave=1500, twill=False):
    m, b = L.principled(name, color, rough=rough)
    b.inputs["Sheen Weight"].default_value = sheen; b.inputs["Sheen Roughness"].default_value = 0.35
    L.add_noise(m, b, "Roughness", 30, rough * 0.9, min(1.0, rough * 1.1))
    p = tb(m, b, "NOISE", 40, 0.25, 6e-4)                    # 布のゆるいうねり
    if twill: p = tb(m, b, "WAVE", weave, 0.35, 8e-5, p, wdir="DIAGONAL")
    else:
        p = tb(m, b, "WAVE", weave, 0.25, 6e-5, p, wdir="X"); p = tb(m, b, "WAVE", weave, 0.25, 6e-5, p, wdir="Z")
    return m, b, p


def metal(name, color, rough=0.25):
    m, b = L.principled(name, color, rough=rough, metal=1.0)
    L.add_noise(m, b, "Roughness", 200, rough * 0.8, rough * 1.3); tb(m, b, "NOISE", 2500, 0.15, 2e-5)
    return m


def leather(name, color, rough=0.38, coat=0.3):
    m, b = L.principled(name, color, rough=rough, coat=coat, coat_rough=0.15)
    L.add_noise(m, b, "Roughness", 40, rough * 0.85, rough * 1.2)
    p = tb(m, b, "VORONOI", 700, 0.35, 8e-5); tb(m, b, "NOISE", 60, 0.3, 4e-4, p)
    return m


def eye_mat():
    """瞳(UV=目の格子。中心0.5,0.5、1=目の幅34mm)。瞳孔・虹彩の筋・縁の濃い輪・白目・まぶたの影・映り込み"""
    m, b = L.principled("eye", (1, 1, 1), rough=0.05, coat=1.0, coat_rough=0.02)
    nt = m.node_tree; N = nt.nodes.new; K = nt.links.new
    tc = N("ShaderNodeTexCoord")
    d = N("ShaderNodeVectorMath"); d.operation = "DISTANCE"; d.inputs[1].default_value = (0.5, 0.5, 0); K(tc.outputs["UV"], d.inputs[0])
    dv = N("ShaderNodeMath"); dv.operation = "DIVIDE"; dv.inputs[1].default_value = 0.4225; K(d.outputs["Value"], dv.inputs[0])
    rp = N("ShaderNodeValToRGB"); E = rp.color_ramp.elements
    stops = [(0.0, (0.01, 0.015, 0.015)), (0.27, (0.012, 0.02, 0.02)), (0.31, (0.40, 0.70, 0.52)), (0.58, (0.20, 0.48, 0.36)),
             (0.75, (0.07, 0.20, 0.15)), (0.80, (0.025, 0.06, 0.05)), (0.85, (0.80, 0.80, 0.83)), (1.0, (0.92, 0.92, 0.95))]
    E[0].position, E[0].color = stops[0][0], (*stops[0][1], 1); E[1].position, E[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = E.new(pos); e.color = (*col, 1)
    K(dv.outputs[0], rp.inputs["Fac"])
    nz = N("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 30; nz.inputs["Detail"].default_value = 8; K(tc.outputs["UV"], nz.inputs["Vector"])
    nm = N("ShaderNodeMapRange"); nm.inputs["To Min"].default_value = 0.75; nm.inputs["To Max"].default_value = 1.2; K(nz.outputs["Fac"], nm.inputs["Value"])
    s1 = N("ShaderNodeVectorMath"); s1.operation = "SCALE"; K(rp.outputs["Color"], s1.inputs[0]); K(nm.outputs["Result"], s1.inputs["Scale"])
    sp = N("ShaderNodeSeparateXYZ"); K(tc.outputs["UV"], sp.inputs[0])
    sh = N("ShaderNodeMapRange"); sh.inputs["From Min"].default_value = 0.62; sh.inputs["From Max"].default_value = 0.88
    sh.inputs["To Min"].default_value = 1.0; sh.inputs["To Max"].default_value = 0.4; K(sp.outputs["Y"], sh.inputs["Value"])
    s2 = N("ShaderNodeVectorMath"); s2.operation = "SCALE"; K(s1.outputs["Vector"], s2.inputs[0]); K(sh.outputs["Result"], s2.inputs["Scale"])
    K(s2.outputs["Vector"], b.inputs["Base Color"])
    hl = []
    for c, r in (((0.60, 0.65, 0), 0.055), ((0.41, 0.40, 0), 0.022)):
        dd = N("ShaderNodeVectorMath"); dd.operation = "DISTANCE"; dd.inputs[1].default_value = c; K(tc.outputs["UV"], dd.inputs[0])
        lt = N("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = r; K(dd.outputs["Value"], lt.inputs[0]); hl.append(lt)
    ad = N("ShaderNodeMath"); ad.operation = "ADD"; K(hl[0].outputs[0], ad.inputs[0]); K(hl[1].outputs[0], ad.inputs[1])
    em = N("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = 4.0; K(ad.outputs[0], em.inputs[0])
    b.inputs["Emission Color"].default_value = (1, 1, 1, 1); K(em.outputs[0], b.inputs["Emission Strength"])
    return m


def materials():
    M = {}
    m, b = L.principled("skin", (0.90, 0.70, 0.60), rough=0.42)
    b.inputs["Subsurface Weight"].default_value = 0.35; b.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.25)
    b.inputs["Subsurface Scale"].default_value = 0.006
    L.add_noise(m, b, "Roughness", 60, 0.36, 0.5)
    p = tb(m, b, "NOISE", 350, 0.08, 2e-4); tb(m, b, "VORONOI", 2600, 0.06, 5e-5, p)   # 肌のきめ・毛穴
    M["skin"] = m
    m, b = L.principled("hair", (0.40, 0.38, 0.45), rough=0.45)
    b.inputs["Anisotropic"].default_value = 0.3; b.inputs["Specular IOR Level"].default_value = 0.35
    nt = m.node_tree; tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sp.inputs[0])
    rp = nt.nodes.new("ShaderNodeValToRGB"); E = rp.color_ramp.elements
    E[0].color = (0.22, 0.21, 0.27, 1); E[1].position = 0.45; E[1].color = (0.42, 0.40, 0.47, 1)   # 根元は少し暗い
    nt.links.new(sp.outputs["Y"], rp.inputs["Fac"]); nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
    tb(m, b, "WAVE", 5, 0.4, 3e-4, coord="UV", wdir="X", distort=6)                       # 毛の筋
    M["hair"] = m
    m, b = L.principled("scalp", (0.42, 0.40, 0.48), rough=0.5); tb(m, b, "WAVE", 600, 0.3, 1e-4, wdir="Y", distort=8)
    M["scalp"] = m
    M["eye"] = eye_mat()
    M["lash"] = L.principled("lash", (0.03, 0.025, 0.035), rough=0.45)[0]
    M["brow"] = L.principled("brow", (0.50, 0.48, 0.56), rough=0.5)[0]
    M["crease"] = L.principled("crease", (0.70, 0.48, 0.42), rough=0.5)[0]
    M["lip"] = L.principled("lip", (0.62, 0.34, 0.34), rough=0.35)[0]
    M["nail"] = L.principled("nail", (0.92, 0.70, 0.66), rough=0.2, coat=0.6)[0]
    m, b = L.principled("frame", (0.05, 0.02, 0.05), rough=0.2, coat=0.6, coat_rough=0.05); tb(m, b, "NOISE", 1500, 0.1, 2e-5); M["frame"] = m
    m, b = L.principled("lens", (1, 1, 1), rough=0.02); b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.5
    M["lens"] = m
    m, b, p = fabric("fleece", (0.022, 0.022, 0.025), 0.88, sheen=0.25, weave=2200); M["fleece"] = m
    m, b, p = fabric("rib_hem", (0.02, 0.02, 0.023), 0.9, sheen=0.25, weave=2200); ribs(m, b, (0, 0, 0), "Z", 260, 0.6, p); M["rib_hem"] = m
    m, b, p = fabric("rib_cuff", (0.02, 0.02, 0.023), 0.9, sheen=0.25, weave=2200); ribs(m, b, (0, 0, 1.36), "X", 70, 0.6, p); M["rib_cuff"] = m
    m, b = L.principled("zipper", (0.55, 0.55, 0.57), rough=0.3, metal=1.0); tb(m, b, "WAVE", 200, 0.8, 8e-4, wdir="Z"); M["zipper"] = m
    M["shirt"] = fabric("shirt", (0.50, 0.38, 0.66), 0.65, sheen=0.3, weave=1570)[0]
    M["button"] = L.principled("button", (0.85, 0.82, 0.88), rough=0.25, coat=0.5)[0]
    M["pants"] = fabric("pants", (0.85, 0.81, 0.69), 0.75, sheen=0.2, weave=628, twill=True)[0]
    M["belt"] = leather("belt", (0.03, 0.015, 0.025), 0.4)
    M["silver"] = metal("silver", (0.80, 0.80, 0.82), 0.22)
    M["boot"] = leather("boot", (0.022, 0.022, 0.024), 0.38)
    m, b = L.principled("sole", (0.018, 0.018, 0.018), rough=0.85); p = tb(m, b, "VORONOI", 40, 0.8, 0.002); tb(m, b, "NOISE", 900, 0.3, 5e-5, p)
    M["sole"] = m
    M["lace"] = fabric("lace", (0.21, 0.033, 0.17), 0.7, sheen=0.3, weave=3000)[0]
    M["eyelet"] = metal("eyelet", (0.15, 0.15, 0.16), 0.35)
    M["bag"] = fabric("bag", (0.12, 0.018, 0.107), 0.55, sheen=0.25, weave=900)[0]
    M["tag"] = metal("tag", (0.75, 0.75, 0.77), 0.28)
    return M


# ================= 頭と首(ひとつながり) =================
# 輪の表(下から): 前のz, 横のz, 後ろのz, 半幅, 前の奥行き, 後ろの奥行き, 前のとがり(p), 後ろのp。
# 前の点だけ低くして、首→あごの下→あご先を1枚でつなぐ(アニメ寄りの細いあご・大きめの頭)
HEAD = [
    (1.360, 1.360, 1.360, .056, .052, .056, 2.0, 2.0),
    (1.410, 1.410, 1.410, .049, .046, .050, 2.0, 2.0),
    (1.435, 1.455, 1.455, .047, .044, .050, 2.0, 2.0),
    (1.447, 1.490, 1.470, .056, .062, .055, 1.6, 2.0),
    (1.456, 1.515, 1.485, .066, .074, .062, 1.35, 2.0),
    (1.470, 1.530, 1.500, .072, .078, .075, 1.5, 2.1),
    (1.500, 1.545, 1.530, .076, .083, .088, 1.8, 2.2),
    (1.530, 1.560, 1.560, .078, .086, .095, 2.1, 2.3),
    (1.560, 1.575, 1.585, .079, .087, .098, 2.3, 2.4),
    (1.590, 1.600, 1.610, .080, .088, .099, 2.4, 2.4),
    (1.625, 1.625, 1.635, .078, .085, .096, 2.4, 2.4),
    (1.655, 1.655, 1.660, .069, .074, .085, 2.3, 2.3),
    (1.675, 1.675, 1.678, .052, .055, .065, 2.2, 2.2),
]
EYE_X, EYE_Z, EYE_W = 0.034, 1.553, 0.034
FZ = lambda z: EYE_Z - (EYE_Z - z) * 0.82 if z < EYE_Z else z      # 目より下を詰める(アニメ寄りの短い下顔)
HEAD = [(FZ(a), FZ(b), FZ(c), *r) if i >= 2 else (a, b, c, *r) for i, (a, b, c, *r) in enumerate(HEAD)]


def head_ring(row, n=80):
    zf, zs, zb, W, Df, Db, pf, pb = row; out = []
    for k in range(n):
        a = 2 * PI * k / n - PI / 2; c, s = math.cos(a), math.sin(a)
        e = 2 / (pf if s < 0 else pb)
        x = W * math.copysign(abs(c) ** e, c); y = (Df if s < 0 else Db) * math.copysign(abs(s) ** e, s)
        fr, bk = max(0, -s), max(0, s)
        out.append(Vector((x, y, zs + (zf - zs) * fr ** 2 + (zb - zs) * bk ** 2)))
    return out


def g2(p, cx, cz, sx, sz):
    return math.exp(-((p.x - cx) / sx) ** 2 - ((p.z - cz) / sz) ** 2)


def hairline(c):
    """頭皮(髪の色)にする高さ。正面は額の上、横は耳の上、後ろは襟足"""
    az = abs(math.degrees(math.atan2(c.x, -c.y)))
    if az < 35: return 1.630
    if az < 70: return 1.630 - (az - 35) / 35 * 0.075
    if az < 110: return 1.555
    return 1.555 - (az - 110) / 70 * 0.085


def build_head(M):
    bm = bmesh.new()
    rows = L.catmull(HEAD, 44)
    R = skin(bm, [head_ring(r) for r in rows], caps=("coons", None))
    grid = L.cap(bm, R[-1], 0)
    top = rows[-1]; k = len(grid) - 1
    for j in range(1, k):                                      # 頭頂を丸く持ち上げる
        for i in range(1, k):
            v = grid[j][i]; D = top[4] if v.co.y < 0 else top[5]
            v.co.z += 0.013 * max(0.0, 1 - (v.co.x / top[3]) ** 2 - (v.co.y / D) ** 2)
    for v in bm.verts:                                         # 顔の起伏(鼻・目のくぼみ・頬・唇)
        p = v.co
        if p.y < -0.04:
            p.y -= 0.0045 * g2(p, 0, FZ(1.527), 0.0055, 0.008)
            for s in (-1, 1):
                p.y += 0.0028 * g2(p, s * EYE_X, EYE_Z, 0.016, 0.011)
                p.y -= 0.0018 * g2(p, s * 0.042, FZ(1.518), 0.018, 0.014)
            p.y -= 0.0012 * g2(p, 0, FZ(1.487), 0.012, 0.004)
    for f in bm.faces:
        c = f.calc_center_median()
        f.material_index = 1 if c.z > hairline(c) else 0
    return new("body", bm, [M["skin"], M["scalp"]])


def eye_shape(u):
    """目の上下のふち(目の中心からの高さ)。目尻(u=1)が少し上がる"""
    return 0.0125 * math.sin(PI * u) ** 0.6 + 0.0022 * u, -0.0105 * math.sin(PI * u) ** 0.85 + 0.0022 * u


def build_eyes(T, M):
    bm = bmesh.new(); nu, nv = 11, 7
    for s in (-1, 1):
        top, bot, uvs = [], [], []
        for j in range(nv):
            rt, rb, ru = [], [], []
            for i in range(nu):
                u = i / (nu - 1); zt, zb = eye_shape(u); h = max(zt - zb, 0.0016); z0 = (zt + zb) / 2 - h / 2
                x = s * (EYE_X + (u - 0.5) * EYE_W); z = EYE_Z + z0 + h * j / (nv - 1)
                hit, n = ray(T, (x, -0.4, z), (0, 1, 0))
                rt.append(hit + n * 0.0009); rb.append(hit - n * 0.0006)
                ru.append((0.5 + (x - s * EYE_X) / EYE_W, 0.5 + (z - EYE_Z) / EYE_W))
            top.append(rt); bot.append(rb); uvs.append(ru)
        slab(bm, top, bot, uvs)
    return new("eyes", bm, [M["eye"]])


def line_on(bm, T, xz, w, t, taper, mat, n=18, off=0.0012):
    """顔の上に線(まつ毛・眉・口)。xz=正面から見た点"""
    pts = []
    for x, z in xz:
        hit, nr = ray(T, (x, -0.4, z), (0, 1, 0)); pts.append(hit + nr * off)
    path = L.catmull(pts, n); ups = [near(T, p)[1] for p in path]
    skin(bm, rings_on(path, ups, sel(w / 2, t / 2, 8), [max(0.2, taper(i / (n - 1))) for i in range(n)]), mat)


def build_face_lines(T, M):
    bm = bmesh.new()
    for s in (-1, 1):
        ex = lambda u: s * (EYE_X + (u - 0.5) * EYE_W)
        up_ = [(ex(u), EYE_Z + eye_shape(u)[0] + 0.0005) for u in (0, .15, .3, .45, .6, .75, .9, 1.0)]
        up_.append((s * (EYE_X + 0.5 * EYE_W + 0.0045), EYE_Z + 0.0022 + 0.0045))          # 目尻のはね
        line_on(bm, T, up_, 0.0026, 0.0012, lambda t: (0.35 + 1.0 * t) * (1 if t < 0.85 else max(0.2, (1 - t) / 0.15)), 0, n=22)
        lo_ = [(ex(u), EYE_Z + eye_shape(u)[1] - 0.0004) for u in (0.35, 0.55, 0.75, 0.92, 1.0)]
        line_on(bm, T, lo_, 0.0012, 0.0008, lambda t: 0.3 + 0.7 * math.sin(PI * t), 0)
        cr_ = [(ex(u), EYE_Z + eye_shape(u)[0] + 0.0038) for u in (0.15, 0.35, 0.55, 0.75, 0.95)]   # 二重のすじ
        line_on(bm, T, cr_, 0.0009, 0.0005, lambda t: 0.3 + 0.7 * math.sin(PI * t), 2)
        br_ = [(s * x, z) for x, z in ((0.014, 1.582), (0.026, 1.5885), (0.040, 1.5895), (0.053, 1.584))]
        line_on(bm, T, br_, 0.0024, 0.0009, lambda t: 0.5 + 0.6 * math.sin(PI * (0.3 + 0.7 * t)), 1)
    mo = [(x, FZ(z)) for x, z in ((-0.0075, 1.4875), (-0.0035, 1.4885), (0, 1.4884), (0.0035, 1.4885), (0.0075, 1.4875))]
    line_on(bm, T, mo, 0.0010, 0.0006, lambda t: 0.4 + 0.6 * math.sin(PI * t), 3, off=0.0006)
    return new("face_lines", bm, [M["lash"], M["brow"], M["crease"], M["lip"]], subsurf=1)


def build_ears(M):
    bm = bmesh.new()
    for s in (-1, 1):
        ctrl = [Vector((s * (0.079 + 0.012 * y / 0.024), y, z)) for y, z in ((0.0, 1.566), (0.014, 1.573), (0.025, 1.557), (0.021, 1.532), (0.008, 1.515))]
        skin(bm, rings_on(L.catmull(ctrl, 12), (s, 0, 0), sel(0.0055, 0.0022, 12)))     # 耳の外周(ふち)
        c = [Vector((s * x, 0.012, 1.543)) for x in (0.071, 0.080, 0.086)]
        skin(bm, rings_on(c, (0, 0, 1), sel(0.010, 0.014, 12), [0.75, 1.0, 0.7]))          # 耳の中(くぼみの台)
    return new("ears", bm, [M["skin"]])


def build_glasses(M):
    bm = bmesh.new(); zc, yc = EYE_Z + 0.001, -0.0995
    for s in (-1, 1):
        xc = s * EYE_X
        def P(u, v, d=0.0):
            x = xc + u
            return Vector((x, yc + 0.9 * (x - xc) ** 2 + 0.12 * abs(x - xc) * (1 if s * (x - xc) > 0 else 0) + d, zc + v))
        rim = [P(u, v) for u, v in L.rounded_rect(0.052, 0.033, 0.009, 4)]
        skin(bm, rings_on(rim, (0, -1, 0), sel(0.0024, 0.0018, 8), closed=True), 0, closed=True)
        lens = [[P(u, v, d) for u, v in L.rounded_rect(0.0485, 0.0295, 0.0075, 4)] for d in (-0.0007, 0.0007)]
        skin(bm, lens, 1)
        h0 = P(s * 0.026, 0.008); temple = [h0, h0 + Vector((s * 0.003, 0.004, 0)), Vector((s * 0.083, -0.06, zc + 0.008)),
                                            Vector((s * 0.087, 0.0, zc + 0.009)), Vector((s * 0.085, 0.022, zc - 0.001)), Vector((s * 0.080, 0.032, zc - 0.022))]
        skin(bm, rings_on(L.catmull(temple, 22), (0, 0, 1), sel(0.0016, 0.0024, 8)), 0)        # つる
        hb = P(s * 0.0265, 0.008)
        skin(bm, rings_on([hb + Vector((0, 0.001, -0.004)), hb + Vector((s * 0.002, 0.003, 0)), hb + Vector((s * 0.002, 0.003, 0.004))],
                          (0, -1, 0), L.rounded_rect(0.006, 0.004, 0.0015, 2)), 0)               # 蝶番
        pad = [Vector((s * 0.0105, -0.0905 + d, EYE_Z - 0.011)) for d in (-0.0012, 0, 0.0012)]
        skin(bm, rings_on(pad, (0, 0, 1), sel(0.0028, 0.0045, 12), [0.7, 1, 0.7]), 0)           # 鼻パッド
        skin(bm, rings_on(L.catmull([P(-s * 0.019, -0.004), Vector((s * 0.0105, -0.093, EYE_Z - 0.008)), pad[1]], 8), (0, 0, 1), sel(0.0006, 0.0006, 8)), 0)
    br = [Vector((-0.0085, yc - 0.0005, zc + 0.008)), Vector((0, yc - 0.002, zc + 0.011)), Vector((0.0085, yc - 0.0005, zc + 0.008))]
    skin(bm, rings_on(L.catmull(br, 9), (0, -1, 0), sel(0.0016, 0.0017, 8)), 0)                 # ブリッジ
    return new("glasses", bm, [M["frame"], M["lens"]])


# ================= 髪(房をレイヤーで重ねる。根元は頭皮に埋める) =================
HC = Vector((0, 0.008, 1.585)); HR = (0.098, 0.110, 0.112)


def hair_pt(lat, az, lift=0.0, flare=0.0):
    """髪の外形(楕円体)の上の点。lat<0 は下へ垂れる(縦に落ちる)。az=0が正面、+がキャラの左(+X)"""
    la, a = math.radians(lat), math.radians(az)
    h, z = (math.cos(la), HR[2] * math.sin(la)) if la >= 0 else (1.0, HR[2] * la * 0.95)
    sf = 1 + flare * max(0.0, -lat) / 45
    return HC + Vector((HR[0] * h * sf * math.sin(a), -HR[1] * h * sf * math.cos(a), z)) * (1 + lift)


def hair_up(p):
    return (p - Vector((HC.x, HC.y, min(p.z, HC.z)))).normalized()


def clump(bm, ctrl, w, t, n=16, root=0.55, tipk=0.8, bend=0.3):
    path = L.catmull(ctrl, n); ups = [hair_up(p) for p in path]
    sc_ = [max(0.05, (root + (1 - root) * min(1, i / (n - 1) / 0.22)) * (1 - i / (n - 1)) ** tipk) for i in range(n)]
    skin(bm, rings_on(path, ups, crescent(w, t, 12, bend), sc_), 0, uv=True)


def strand(bm, lat0, az0, lat1, az1, w, t, lift=0.0, flare=0.0, kick=0.0):
    ctrl = []
    for j in range(6):
        u = j / 5
        lf = lift - 0.10 * (1 - u) ** 3 + kick * max(0, u - 0.6) / 0.4      # 根元は頭皮に埋め、毛先は外へはねる
        ctrl.append(hair_pt(lat0 + (lat1 - lat0) * u, az0 + (az1 - az0) * u, lf, flare))
    clump(bm, ctrl, w, t)


def build_hair(M):
    """参考: 外はねのショート(ウルフ寄り)。土台→後ろ内側→後ろ外側→ふんわりした外層→サイド→もみあげ→サイド前髪→前髪→アホ毛"""
    bm = bmesh.new(); R = random.Random(7); J = lambda a: R.uniform(-a, a)
    for az in range(-180, 180, 20):                                         # つむじ〜頭頂(土台)
        strand(bm, 88, az, 30, az + J(6), 0.07, 0.016)
    for k in range(13):                                                     # 後頭部(内側)
        az = 180 + (k - 6) * 15 + J(3)
        strand(bm, 75, az, -52 + J(5), az + J(5), 0.065, 0.016, 0.0, 0.18, 0.04)
    for k in range(13):                                                     # 後頭部(外側・毛先がはねる)
        az = 187 + (k - 6) * 15 + J(4)
        strand(bm, 80, az, -38 + J(8), az + J(10), 0.06, 0.014, 0.06, 0.30, 0.09)
    for k in range(18):                                                     # ふんわりした外層(全周・短め)
        az = -170 + k * 20 + J(6)
        if abs(az) < 40: continue
        strand(bm, 85, az * 0.6, -10 + J(8), az + J(8), 0.065, 0.014, 0.08, 0.3, 0.10)
    for s in (-1, 1):
        for a in (55, 65, 75, 85, 95, 105):                                 # サイド(外へ広がる)
            strand(bm, 80, s * a, -42 + J(6), s * (a + 5 + J(4)), 0.06, 0.014, 0.03, 0.35, 0.09)
        strand(bm, 30, s * 60, -70, s * 52, 0.026, 0.009, 0.01, 0.08, 0.02)          # もみあげ
        for a, l in ((44, -45), (52, -40)):                                  # サイド前髪(頬にかかる)
            strand(bm, 82, s * 35, l + J(4), s * (a - 4), 0.04, 0.010, 0.005, 0.05)
    for az, l in ((0, -26), (-7, -18), (7, -16), (-14, -11), (14, -13), (-21, -8), (21, -10), (-28, -14), (28, -12), (-35, -6), (35, -8), (-42, -20), (42, -18)):   # 前髪
        strand(bm, 85, az * 0.3, l + 6 + J(3), az * 0.85 + J(3), 0.05, 0.011, 0.0, 0.0, 0.006)
    for s in (-1, 1):                                                       # アホ毛(2本)
        ctrl = [Vector((s * 0.006, -0.012, 1.682)), Vector((s * 0.010, -0.022, 1.722)), Vector((s * 0.028, -0.014, 1.736)), Vector((s * 0.046, 0.0, 1.722))]
        path = L.catmull(ctrl, 14); n = len(path)
        skin(bm, rings_on(path, (0, 0, 1), crescent(0.012, 0.004, 12, 0.1), [max(0.08, (1 - i / (n - 1)) ** 0.7) for i in range(n)]), 0, uv=True)
    return new("hair", bm, [M["hair"]])


# ================= 手(手のひらは下向き) =================
def build_hands(M):
    bm = bmesh.new()
    for s in (-1, 1):
        palm = [(0.625, .026, .019, 2.0), (0.660, .030, .018, 2.4), (0.700, .038, .015, 2.8), (0.740, .042, .013, 2.8), (0.757, .039, .011, 2.6)]
        path = [Vector((s * x, 0, 1.36 - (x - 0.625) * 0.04)) for x, *_ in palm]
        skin(bm, rings_on(path, (0, 0, 1), [sel(ry, rz, 16, p) for _, ry, rz, p in palm]), 0)
        for y, ln, r, xb in ((-0.026, 0.075, .0085, .742), (-0.009, 0.083, .0088, .746), (0.009, 0.078, .0083, .744), (0.025, 0.062, .0072, .738)):
            b = Vector((s * xb, y, 1.356))
            ctrl = [b + Vector((-s * 0.012, 0, 0)), b + Vector((s * ln * .35, 0, -.001)), b + Vector((s * ln * .7, 0, -.006)), b + Vector((s * ln, 0, -.013))]
            p = L.catmull(ctrl, 10); Tt = (p[-1] - p[-2]).normalized(); p += [p[-1] + Tt * r * 0.55, p[-1] + Tt * r * 0.9]
            rad = [r * (1 - .22 * i / 9) * (1.06 if i in (3, 6) else 1) for i in range(10)] + [r * .62, r * .33]
            skin(bm, rings_on(p, (0, 0, 1), sel(1, 0.85, 12), rad), 0)
            tip = p[-4]; nc = tip + Vector((0, 0, r * 0.62))                       # 爪
            skin(bm, rings_on([nc - Tt * 0.0045, nc, nc + Tt * 0.0035], (0, 0, 1), L.rounded_rect(r * 1.4, 0.0012, 0.0005, 2), [0.9, 1, 0.85]), 1)
        th = [Vector((s * x, y, z)) for x, y, z in ((.665, -.018, 1.352), (.69, -.038, 1.346), (.715, -.052, 1.34), (.738, -.06, 1.336), (.752, -.063, 1.334))]
        p = L.catmull(th, 9); Tt = (p[-1] - p[-2]).normalized(); p += [p[-1] + Tt * .006, p[-1] + Tt * .0095]
        rad = [.013 - .0045 * i / 8 for i in range(9)] + [.0085 * .62, .0085 * .33]
        skin(bm, rings_on(p, (0, -0.6, 0.8), sel(1, 0.85, 12), rad), 0)           # 親指
        nc = p[-4] + Vector((0, -0.6, 0.8)).normalized() * 0.0055
        skin(bm, rings_on([nc - Tt * 0.0045, nc, nc + Tt * 0.0035], (0, -0.6, 0.8), L.rounded_rect(0.012, 0.0012, 0.0005, 2), [0.9, 1, 0.85]), 1)
    return new("hands", bm, [M["skin"], M["nail"]])


# ================= シャツ・パンツ・ベルト =================
SHIRT = [(0.93, .135, .085, .090), (1.02, .140, .088, .092), (1.12, .145, .095, .094), (1.22, .150, .103, .094),
         (1.30, .150, .100, .092), (1.36, .135, .088, .086), (1.40, .095, .068, .066), (1.43, .062, .056, .058)]


def build_shirt(M):
    bm = bmesh.new(); rows = L.catmull(SHIRT, 20)
    skin(bm, [sring(*r) for r in rows])
    n = 30; secs, path = [], []
    for i in range(n):                                                     # 襟(折り返し。前は先がとがって下がる)
        t = i / (n - 1); a = math.radians(-78 + 336 * t)
        path.append(Vector((0.060 * math.cos(a), 0.004 + 0.058 * math.sin(a), 1.418 + 0.02 * (1 + math.sin(a)) / 2)))
        ew = max(0.0, 1 - min(t, 1 - t) / 0.15)
        secs.append(thick_line([(-0.001, -0.012), (-0.001, 0.004), (0.0, 0.013), (0.006, 0.010), (0.012, 0.0), (0.017 + 0.004 * ew, -0.012 - 0.016 * ew)], 0.003))
    skin(bm, rings_on(path, (0, 0, 1), secs), 0, caps=("strip", "strip"))
    front = lambda z: lerp_rows(SHIRT, z)[2]
    pl = [Vector((0, -front(z) - 0.0008, z)) for z in [0.95 + 0.455 * i / 14 for i in range(15)]]
    skin(bm, rings_on(pl, (0, -1, 0), L.rounded_rect(0.022, 0.0018, 0.0007, 2)), 0)                 # 前立て
    for z in (1.385, 1.31, 1.235, 1.16, 1.085, 1.01):                                                 # ボタン
        y = -front(z)
        skin(bm, rings_on([Vector((0, y - d, z)) for d in (0.0012, 0.0025, 0.0036)], (0, 0, 1), sel(0.0048, 0.0048, 12), [1, 1, 0.8]), 1)
    return new("shirt", bm, [M["shirt"], M["button"]])


PANTS_HIP = [(0.78, .120, .070, .080), (0.83, .165, .095, .110), (0.90, .175, .100, .115), (0.96, .160, .095, .105), (1.005, .150, .092, .100)]
PANTS_LEG = [(0.86, .088, .082, .088, .005), (0.78, .088, .075, .080, .005), (0.66, .082, .066, .070, .0), (0.52, .074, .052, .056, .0),
             (0.46, .073, .050, .054, -.002), (0.36, .074, .052, .056, .005), (0.26, .077, .044, .046, .003), (0.19, .079, .042, .044, .0)]


def build_pants(M):
    bm = bmesh.new()
    skin(bm, [sring(*r) for r in L.catmull(PANTS_HIP, 14)])
    for s in (-1, 1):
        rows = L.catmull(PANTS_LEG, 24)
        skin(bm, rings_on([Vector((s * r[1], r[4], r[0])) for r in rows], (0, -1, 0), [sel(r[2], r[3], 24) for r in rows]))
    return new("pants", bm, [M["pants"]])


def build_belt(M):
    bm = bmesh.new(); W, Df, Db = .166, .101, .108
    shell2(bm, [sring(z, W, Df, Db, 64) for z in (0.964, 0.998)], [sring(z, W - .004, Df - .004, Db - .004, 64) for z in (0.964, 0.998)])
    c = Vector((0, -Df - 0.0055, 0.981))
    fr = [c + Vector((u, 0, v)) for u, v in L.rounded_rect(0.044, 0.036, 0.007, 4)]
    skin(bm, rings_on(fr, (0, -1, 0), sel(0.0024, 0.0018, 8), closed=True), 1, closed=True)                 # バックル
    skin(bm, rings_on([c + Vector((-0.018, 0.001, 0)), c + Vector((0.0, -0.0005, 0)), c + Vector((0.012, -0.002, 0))], (0, -1, 0), sel(0.0015, 0.0015, 8)), 1)
    return new("belt", bm, [M["belt"], M["silver"]])


# ================= パーカー(前開き・フード付き・裾と袖口はリブ) =================
HOODIE = [(0.800, .180, .118, .124, .070), (0.855, .186, .124, .130, .070), (0.870, .205, .136, .142, .070),
          (1.000, .212, .138, .144, .066), (1.150, .207, .133, .138, .055), (1.280, .205, .131, .132, .042),
          (1.360, .196, .122, .122, .032), (1.410, .160, .106, .102, .026), (1.450, .112, .087, .086, .021), (1.478, .086, .076, .076, .018)]
SLEEVE = [(0.13, .086, .090), (0.20, .088, .092), (0.30, .080, .082), (0.42, .075, .077), (0.52, .073, .074), (0.575, .071, .072),
          (0.595, .074, .075), (0.61, .066, .067), (0.622, .056, .057), (0.630, .049, .050), (0.665, .047, .048)]
HOOD = [(1.50, 125, .030), (1.47, 118, .040), (1.43, 95, .048), (1.38, 72, .046), (1.32, 52, .038), (1.27, 34, .026), (1.23, 16, .013), (1.215, 6, .005)]
TH = 0.008


def hoodie_ring(z, W, Df, Db, gap, th=TH, N=24, p=2.2):
    """前が開いたC字の断面(表N点+裏N点)"""
    g = math.asin(min(0.95, (gap / W) ** (p / 2))); a0, a1 = -PI / 2 + g, 3 * PI / 2 - g; e = 2 / p
    def P(a, d):
        c, s = math.cos(a), math.sin(a)
        return Vector(((W - d) * math.copysign(abs(c) ** e, c), ((Df if s < 0 else Db) - d) * math.copysign(abs(s) ** e, s), z))
    A = [a0 + (a1 - a0) * i / (N - 1) for i in range(N)]
    return [P(a, 0) for a in A] + [P(a, th) for a in A][::-1]


def hoodie_surface(z, a, p=2.2):
    W, Df, Db, gap = lerp_rows(HOODIE, min(z, 1.478))[1:]; c, s = math.cos(a), math.sin(a); e = 2 / p
    return Vector((W * math.copysign(abs(c) ** e, c), (Df if s < 0 else Db) * math.copysign(abs(s) ** e, s), z))


def build_hoodie(M):
    bm = bmesh.new()
    rows = L.catmull(HOODIE, 30); rings = [hoodie_ring(*r) for r in rows]
    mats = [1 if (rows[i][0] + rows[i + 1][0]) / 2 < 0.862 else 0 for i in range(len(rows) - 1)]
    skin(bm, rings, caps=("strip", "strip"), mats=mats)
    for s in (-1, 1):                                                       # 袖(ドロップショルダー・袖口でたるむ)
        rws = L.catmull(SLEEVE, 30); path = [Vector((s * r[0], 0, 1.36)) for r in rws]
        sm = [2 if (rws[i][0] + rws[i + 1][0]) / 2 > 0.626 else 0 for i in range(len(rws) - 1)]
        shell2(bm, rings_on(path, (0, 0, 1), [sel(r[1], r[2], 24) for r in rws]),
               rings_on(path, (0, 0, 1), [sel(r[1] - .006, r[2] - .006, 24) for r in rws]), sm)
    hr = []                                                                 # フード(背中に寝かせた形)
    for z, hs, B in L.catmull(HOOD, 16):
        N = 12; inn, out = [], []
        for i in range(N):
            t = i / (N - 1); a = math.radians(90 - hs + 2 * hs * t)
            S = hoodie_surface(z, a); nr = Vector((S.x, S.y, 0)).normalized()
            inn.append(S + nr * 0.006); out.append(S + nr * (0.014 + B * math.sin(PI * t) ** 0.6))
        hr.append(inn + out[::-1])
    skin(bm, hr, caps=("strip", "strip"))
    o = new("hoodie", bm, [M["fleece"], M["rib_hem"], M["rib_cuff"]])
    tex = bpy.data.textures.new("folds", "CLOUDS"); tex.noise_scale = 0.10
    d = o.modifiers.new("folds", "DISPLACE"); d.texture = tex; d.strength = 0.006; d.mid_level = 0.5      # 布のしわ
    return o, rings


def build_hoodie_parts(M, rings, T):
    bm = bmesh.new(); N = len(rings[0]) // 2
    for side in (0, 1):                                                     # ファスナー(左右の縁)
        pts = []
        for r in rings:
            e = (r[0] + r[-1]) / 2 if side == 0 else (r[N - 1] + r[N]) / 2
            pts.append(e + Vector((-0.0025 if side == 0 else 0.0025, -0.002, 0)))
        skin(bm, rings_on(L.catmull(pts, 40), (0, -1, 0), L.rounded_rect(0.007, 0.0035, 0.0012, 2)), 1)
    r = rings[2]; p = (r[N - 1] + r[N]) / 2 + Vector((0.003, -0.005, 0))      # スライダーと引き手(右裾)
    skin(bm, rings_on([p + Vector((0, 0, -0.012)), p, p + Vector((0, 0, 0.012))], (0, -1, 0), L.rounded_rect(0.012, 0.008, 0.003, 2), [0.8, 1, 0.8]), 1)
    skin(bm, rings_on([p + Vector((0, -0.006, -0.004)), p + Vector((0, -0.009, -0.018)), p + Vector((0, -0.010, -0.032))], (0, -1, 0), L.rounded_rect(0.009, 0.002, 0.0008, 2)), 1)
    for s in (-1, 1):                                                       # ポケットの口(斜めの玉縁)
        ctrl = [ray(T, (s * x, -0.5, z), (0, 1, 0)) for x, z in ((0.100, 0.900), (0.115, 0.965), (0.132, 1.03))]
        path, ups = drape(T, [h + n * 0.002 for h, n in ctrl], 14, 0.002)
        skin(bm, rings_on(path, ups, L.rounded_rect(0.012, 0.004, 0.0015, 2)), 0)
    return new("hoodie_parts", bm, [M["fleece"], M["zipper"]])


# ================= ブーツ(編み上げ) =================
BOOT = [(0.006, 0.240, .056, .058, .058, 2.2), (0.008, 0.175, .054, .055, .057, 2.2), (0.008, 0.115, .050, .052, .060, 2.3),
        (-0.005, 0.072, .051, .056, .072, 2.4), (-0.045, 0.056, .051, .044, .030, 2.6), (-0.100, 0.050, .053, .031, .022, 2.8),
        (-0.150, 0.046, .050, .025, .017, 2.8), (-0.182, 0.043, .040, .018, .013, 2.6), (-0.198, 0.040, .022, .010, .008, 2.4)]
SOLE = [(0.052, .066, .85), (0.046, .082, 1), (0.02, .086, 1), (-0.03, .082, 1), (-0.09, .100, 1), (-0.15, .098, 1), (-0.185, .082, 1), (-0.205, .055, 1), (-0.212, .030, .9)]
BX = 0.08


def build_boots(M):
    bm = bmesh.new(); fronts = {}
    for s in (-1, 1):
        rows = L.catmull(BOOT, 26); path = [Vector((s * BX, r[0], r[1])) for r in rows]
        ups = []
        for i in range(len(path)):
            T = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); ups.append(Vector((0, T.z, -T.y)))
        R = rings_on(path, ups, [sel(r[2], r[3], 16, r[5], ryn=r[4]) for r in rows])
        skin(bm, R, 0); fronts[s] = (R, rows)
        sp = [Vector((s * BX, y, 0.016)) for y, *_ in SOLE]
        skin(bm, rings_on(sp, (0, 0, 1), [L.rounded_rect(w, 0.032, 0.007, 3) for _, w, _ in SOLE], [k for *_, k in SOLE]), 1)   # 靴底
    return new("boots", bm, [M["boot"], M["sole"]]), fronts


def build_laces(M, fronts, T):
    bm = bmesh.new()
    for s, (R, rows) in fronts.items():
        idx = [i for i in range(1, len(R)) if rows[i][1] > 0.075 or rows[i][0] > -0.07][::2]
        ey = {}
        for side, k in ((0, 3), (1, 5)):
            ey[side] = []
            for i in idx:
                loc, nr = near(T, R[i][k]); c = loc + nr * 0.0008; ey[side].append((c, nr))
                torus(bm, c, nr, 0.0027, 0.0008, 1)                                              # はと目
        for j in range(len(idx) - 1):                                                            # 交差する靴ひも
            for a, b in ((ey[0][j], ey[1][j + 1]), (ey[1][j], ey[0][j + 1])):
                mid = (a[0] + b[0]) / 2; mn = (a[1] + b[1]).normalized()
                path = L.catmull([a[0], mid + mn * 0.0035, b[0]], 9)
                skin(bm, rings_on(path, tuple(mn), sel(0.0017, 0.0017, 8)), 0)
        (c0, n0), (c1, n1) = ey[0][0], ey[1][0]; top = (c0 + c1) / 2 + Vector((0, 0, 0.004)); nn = (n0 + n1).normalized()
        lat = (c1 - c0).normalized()
        for d in (-1, 1):                                                                         # ちょう結び(輪2つ+垂れ2本)
            lp = [top, top + lat * d * 0.010 + nn * 0.006 + Vector((0, 0, 0.006)), top + lat * d * 0.020 + nn * 0.004, top + lat * d * 0.012 + nn * 0.004 - Vector((0, 0, 0.004)), top + nn * 0.001]
            skin(bm, rings_on(L.catmull(lp, 14), tuple(nn), sel(0.0017, 0.0017, 8)), 0)
            tl = [top, top + lat * d * 0.006 + nn * 0.006 - Vector((0, 0, 0.015)), top + lat * d * 0.009 + nn * 0.004 - Vector((0, 0, 0.035))]
            skin(bm, rings_on(L.catmull(tl, 10), tuple(nn), sel(0.0017, 0.0017, 8)), 0)
    return new("boot_laces", bm, [M["lace"], M["eyelet"]])


# ================= ショルダーバッグ・ドッグタグ =================
def build_bag(M, T):
    H, Nn = ray(T, (-0.16, -0.5, 0.92), (0, 1, 0)); Nn = Vector((Nn.x, Nn.y, 0)).normalized()
    ly = -Nn; lz = Vector((0, 0, 1)); lx = ly.cross(lz).normalized()
    C = H + Nn * (0.0275 + 0.008)
    Mx = Matrix.Translation(C) @ Matrix((lx, ly, lz)).transposed().to_4x4()
    bm = bmesh.new()
    xs, ks = (-.095, -.092, -.085, .085, .092, .095), (.80, .95, 1, 1, .95, .80)
    skin(bm, rings_on([Vector((x, 0, 0)) for x in xs], (0, 0, 1), L.rounded_rect(0.055, 0.14, 0.015, 3), list(ks)), 0)   # 本体
    flap = thick_line([(0.028, 0.070), (0.0, 0.078), (-0.028, 0.070), (-0.031, 0.040), (-0.031, 0.0), (-0.030, -0.022)], 0.004)
    fsec = [(-y, z) for y, z in flap]                                      # x方向に沿わせると u=-y, v=z
    skin(bm, rings_on([Vector((x, 0, 0)) for x in (-0.093, 0, 0.093)], (0, 0, 1), fsec), 0, caps=("strip", "strip"))   # ふた
    fr = [Vector((u, -0.0345, v)) for u, v in L.rounded_rect(0.030, 0.024, 0.005, 4)]
    skin(bm, rings_on(fr, (0, -1, 0), sel(0.002, 0.0015, 8), closed=True), 1, closed=True)            # 留め具(金具)
    skin(bm, rings_on([Vector((0, -0.0335, z)) for z in (-0.025, -0.006, 0.012)], (0, -1, 0), L.rounded_rect(0.018, 0.003, 0.001, 2)), 0)
    for x in (-0.09, 0.09):
        torus(bm, Vector((x, 0, 0.078)), Vector((1, 0, 0)), 0.008, 0.0016, 1)                        # Dカン
    bmesh.ops.transform(bm, matrix=Mx, verts=bm.verts)
    A = [Mx @ Vector((x, 0, 0.086)) for x in (-0.09, 0.09)]; A.sort(key=lambda p: abs(p.x))
    ctrl = [A[0]]
    for x, z in ((-0.07, 1.06), (0.03, 1.18), (0.10, 1.31)):
        h, n = ray(T, (x, -0.5, z), (0, 1, 0)); ctrl.append(h + n * 0.006)
    h, n = ray(T, (0.14, 0.0, 2.0), (0, 0, -1)); ctrl.append(h + n * 0.006)
    for x, z in ((0.10, 1.31), (0.0, 1.17), (-0.11, 1.04)):
        h, n = ray(T, (x, 0.5, z), (0, -1, 0)); ctrl.append(h + n * 0.006)
    h, n = ray(T, (-0.5, 0.02, 0.99), (1, 0, 0)); ctrl.append(h + n * 0.006); ctrl.append(A[1])
    path, ups = drape(T, ctrl, 90, 0.010, keep=4)
    skin(bm, rings_on(path, ups, L.rounded_rect(0.032, 0.003, 0.001, 2)), 0)                            # 肩ひも(体に沿わせる)
    return new("bag", bm, [M["bag"], M["silver"]])


def build_dogtag(M, T):
    bm = bmesh.new()
    h, n = ray(T, (0, -0.5, 1.19), (0, 1, 0)); c = h + n * 0.0026
    X, Z = Vector((1, 0, 0)), Vector((0, 0, 1))
    tag = [[c + n * d + (X * u + Z * v) * k for u, v in L.rounded_rect(0.028, 0.050, 0.006, 3)] for d, k in ((-0.0011, 0.93), (0, 1), (0.0011, 0.93))]
    skin(bm, tag, 0)
    top = c + Z * 0.0275; torus(bm, top, X, 0.003, 0.0006, 0)
    F = lambda x, z: (lambda hn: hn[0] + hn[1] * 0.0016)(ray(T, (x, -0.5, z), (0, 1, 0)))
    Nk = lambda a, z: (lambda hn: hn[0] + hn[1] * 0.0016)(near(T, (0.075 * math.cos(math.radians(a)), 0.07 * math.sin(math.radians(a)), z)))
    tp = top + Z * 0.0025
    ctrl = [tp, F(0.025, 1.29), F(0.045, 1.37), Nk(-30, 1.425), Nk(30, 1.44), Nk(90, 1.445), Nk(150, 1.44), Nk(210, 1.425), F(-0.045, 1.37), F(-0.025, 1.29), tp]
    path, ups = drape(T, ctrl, 1000, 0.0016, keep=6)
    skin(bm, rings_on(path, ups, sel(0.0011, 0.0011, 8), [1 + 0.5 * abs(math.sin(i * PI / 4)) for i in range(len(path))]), 0)   # ボールチェーン
    return new("dogtag", bm, [M["tag"]], subsurf=1)


# ================= 組み立て =================
def build():
    M = materials()
    body = build_head(M); Th = bvh_of([body])
    eyes = build_eyes(Th, M); lines = build_face_lines(Th, M)
    objs = [body, eyes, lines, build_ears(M), build_glasses(M), build_hair(M), build_hands(M)]
    shirt = build_shirt(M); objs += [shirt, build_pants(M), build_belt(M)]
    hoodie, rings = build_hoodie(M); objs.append(hoodie)
    Tw = bvh_of([hoodie, shirt])
    objs.append(build_hoodie_parts(M, rings, Tw))
    boots, fronts = build_boots(M); objs.append(boots); objs.append(build_laces(M, fronts, bvh_of([boots])))
    objs.append(build_bag(M, Tw))
    objs.append(build_dogtag(M, bvh_of([shirt, body])))
    return objs


def closeups(objs, outdir, samples, width):
    """確認用の寄り(顔の正面・顔の斜め・手・足元)"""
    s = L.sc(); lo, hi = L.studio(objs, face=(0, -1, 0.1)); c = (lo + hi) / 2
    s.render.engine = "CYCLES"; s.cycles.samples = samples; s.cycles.use_denoising = True; s.view_settings.view_transform = "Standard"
    shots = [("extra_face", (0, -0.04, 1.565), (0, -1, 0.05), 0.75), ("extra_face34", (0, -0.02, 1.57), (-0.6, -0.75, 0.12), 0.8),
             ("extra_hand", (0.74, 0, 1.36), (0.3, -0.5, 0.8), 0.6), ("extra_boots", (0, -0.05, 0.12), (-0.5, -0.8, 0.3), 1.3)]
    for name, tgt, d, dist in shots:
        L.aim_lights(c, d)
        L.shoot(L.camera(name, Vector(tgt) + Vector(d).normalized() * dist, tgt, lens=85), f"{outdir}/{name}.png", (width, width))
    for o in list(s.objects):
        if o.name in ("backdrop", "key", "fill", "rim") or o.name.startswith("extra_"): bpy.data.objects.remove(o)


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = build()
    L.sc().view_settings.exposure = -1.0                 # 白い髪・生成りのパンツが飛ばないように
    reports = [L.topo_report(o) for o in objs]
    for r in reports: print("TOPO", json.dumps(r, ensure_ascii=False))
    L.save(objs, outdir, reports)
    closeups(objs, outdir, samples, width)
    L.render_six(objs, outdir, samples, width, flip=True, aspect=1.0, dist=2.7)
    L.render_review(objs, outdir, samples, width, [("hero", (-0.55, -0.8, 0.25)), ("side", (1.0, 0.0, 0.08))])
    bad = [r for r in reports if r["FAIL"]]
    if bad: print("TOPO FAIL", [(r["name"], r["FAIL"]) for r in bad]); sys.exit(1)
