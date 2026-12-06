"""
赤い晩餐シーン(パロディMV)の小物。1部品=1ジョブ(mdl_rs_<部品>.py から main("<部品>") を呼ぶ)。
寸法の根拠: リサーチ/2026-12-07_赤い晩餐シーン_小物の寸法.md
出力: six.png(6方向の写実)・extra_sil.png(赤背景の黒シルエット=本番の見え方)・model.glb/.blend・topo.json
"""
import bpy, bmesh, math, os, sys, json
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector, Matrix, noise

PI = math.pi
_cam = L.camera


def _camera(*a, **k):  # 大きなビルでも切れないよう、描画距離を伸ばす
    co = _cam(*a, **k); co.data.clip_end = 1e5; co.data.clip_start = 0.001; return co


L.camera = _camera


# ---------- 部品の道具 ----------
def shift_new(bm, before, off):
    """before(既存の頂点数)以降に作った頂点を off だけ動かす"""
    bm.verts.ensure_lookup_table()
    for v in bm.verts[before:]:
        v.co += Vector(off)


def lathe_obj(bm, profile, at=(0, 0, 0), segs=32):
    n0 = len(bm.verts)
    rings = L.lathe(bm, profile, segs)
    L.cap(bm, rings[0], z=profile[0][1]); L.cap(bm, rings[-1], z=profile[-1][1])
    shift_new(bm, n0, at)


def torus(bm, R, r, at=(0, 0, 0), axis="Y", n=24, m=8):
    """輪(飾りの円環)。axis=輪の面の法線"""
    rings = []
    for i in range(n):
        a = 2 * PI * i / n
        c = Vector((R * math.cos(a), 0, R * math.sin(a)))  # XZ面の円
        rad = c.normalized()
        rings.append([bm.verts.new(c + rad * r * math.cos(2 * PI * j / m) + Vector((0, r * math.sin(2 * PI * j / m), 0))) for j in range(m)])
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    rot = Matrix.Rotation(PI / 2, 3, "Z") if axis == "X" else Matrix.Identity(3)
    for rr in rings:
        for v in rr:
            v.co = rot @ v.co + Vector(at)


def vpath(x, y, z0, z1, e):
    """縦の道。端の近くに支えの輪を入れる"""
    return [Vector((x, y, z)) for z in (z0, z0 + e, (z0 + z1) / 2, z1 - e, z1)]


def bevel(o, w, seg=3):
    b = o.modifiers.new("bevel", "BEVEL"); b.width = w; b.segments = seg; b.limit_method = "ANGLE"
    b.angle_limit = math.radians(30); b.profile = 0.5
    o.modifiers.new("wn", "WEIGHTED_NORMAL")
    return o


def glassmat():
    m, b = L.principled("glass", (0.95, 0.95, 0.95), rough=0.02)
    b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.5
    return m


def metal(name, c, rough=0.25):
    m, b = L.principled(name, c, rough=rough, metal=1.0)
    L.add_noise(m, b, "Roughness", 40, rough * 0.7, rough * 1.4)
    L.add_bump(m, b, 300, 0.03)
    return m


# ---------- 材質(手続き型テクスチャ。UV不要・物の座標で貼る) ----------
def _n(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        if k in n.inputs: n.inputs[k].default_value = v
        else: setattr(n, k, v)
    return n


def _ramp(nt, fac, stops):
    r = nt.nodes.new("ShaderNodeValToRGB"); el = r.color_ramp.elements
    while len(el) < len(stops): el.new(0.5)
    for e, (pos, col) in zip(el, stops):
        e.position = pos; e.color = (*col, 1) if len(col) == 3 else col
    nt.links.new(fac, r.inputs["Fac"])
    return r


def _mix(nt, a, b, fac, mode="MIX"):
    m = nt.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = mode
    nt.links.new(fac, m.inputs["Factor"]) if not isinstance(fac, (int, float)) else None
    if isinstance(fac, (int, float)): m.inputs["Factor"].default_value = fac
    nt.links.new(a, m.inputs[6]); nt.links.new(b, m.inputs[7])
    return m.outputs[2]


def _coord(nt, scale=(1, 1, 1)):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = _n(nt, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    return mp.outputs[0]


def _bump(nt, b, h, strength, dist=0.001):
    bp = _n(nt, "ShaderNodeBump", Strength=strength, Distance=dist)
    nt.links.new(h, bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])


def _grime(nt, dist):
    """くぼみの汚れ(AO)。0=奥まった所"""
    ao = _n(nt, "ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = dist; ao.samples = 8
    return ao.outputs["AO"]


def mat_wood(name="walnut", c1=(0.16, 0.075, 0.035), c2=(0.33, 0.17, 0.08), scale=1.0):
    m, b = L.principled(name, c2, rough=0.35, coat=0.6, coat_rough=0.08); nt = m.node_tree
    v = _coord(nt, (scale * 3, scale * 3, scale * 0.6))
    wv = _n(nt, "ShaderNodeTexWave", Scale=4.0, Distortion=7.0, Detail=6.0); wv.wave_type = "RINGS"
    nt.links.new(v, wv.inputs["Vector"])
    nz = _n(nt, "ShaderNodeTexNoise", Scale=30.0, Detail=8.0); nt.links.new(v, nz.inputs["Vector"])
    f = _mix(nt, wv.outputs["Color"], nz.outputs["Color"], 0.35)
    col = _ramp(nt, f, [(0.25, c1), (0.75, c2)])
    nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    _bump(nt, b, wv.outputs["Fac"], 0.05)
    return m


def mat_gilt(name="gilt_wood"):
    """金箔の木: 角は金が明るく、くぼみは下地の赤茶(ボール)と汚れが出る"""
    m, b = L.principled(name, (0.83, 0.62, 0.28), rough=0.28, metal=1.0); nt = m.node_tree
    v = _coord(nt)
    nz = _n(nt, "ShaderNodeTexNoise", Scale=90.0, Detail=10.0, Roughness=0.7); nt.links.new(v, nz.inputs["Vector"])
    gold = _ramp(nt, nz.outputs["Fac"], [(0.35, (0.62, 0.43, 0.17)), (0.7, (0.90, 0.70, 0.34))])
    ao = _grime(nt, 0.015)
    worn = _ramp(nt, ao, [(0.55, (1, 1, 1)), (0.85, (0, 0, 0))])  # 1=くぼみ(金がはげる)
    wear = _mix(nt, worn.outputs["Color"], nz.outputs["Color"], 0.35, "MULTIPLY")
    col = _mix(nt, gold.outputs["Color"], _ramp(nt, nz.outputs["Fac"], [(0.3, (0.18, 0.06, 0.03)), (0.8, (0.30, 0.12, 0.05))]).outputs["Color"], wear)
    nt.links.new(col, b.inputs["Base Color"])
    met = _ramp(nt, wear, [(0.2, (1, 1, 1)), (0.6, (0.1, 0.1, 0.1))]); nt.links.new(met.outputs["Color"], b.inputs["Metallic"])
    rgh = _ramp(nt, wear, [(0.2, (0.25, 0.25, 0.25)), (0.6, (0.7, 0.7, 0.7))]); nt.links.new(rgh.outputs["Color"], b.inputs["Roughness"])
    _bump(nt, b, nz.outputs["Fac"], 0.08)
    return m


def mat_brass(name="aged_brass"):
    """古い真鍮: 磨かれた面は金色、くぼみは黒ずみ(緑青を少し)"""
    m, b = L.principled(name, (0.78, 0.58, 0.28), rough=0.25, metal=1.0); nt = m.node_tree
    v = _coord(nt)
    nz = _n(nt, "ShaderNodeTexNoise", Scale=60.0, Detail=8.0); nt.links.new(v, nz.inputs["Vector"])
    ao = _grime(nt, 0.02)
    dirt = _ramp(nt, ao, [(0.5, (0.10, 0.08, 0.05)), (0.9, (0.78, 0.58, 0.28))])
    green = _ramp(nt, nz.outputs["Fac"], [(0.62, (0, 0, 0)), (0.75, (1, 1, 1))])
    col = _mix(nt, dirt.outputs["Color"], _n(nt, "ShaderNodeRGB").outputs[0], 0.0)
    col = _mix(nt, dirt.outputs["Color"], green.outputs["Color"], 0.0)
    nt.links.new(dirt.outputs["Color"], b.inputs["Base Color"])
    rg = _ramp(nt, nz.outputs["Fac"], [(0.3, (0.18, 0.18, 0.18)), (0.8, (0.42, 0.42, 0.42))]); nt.links.new(rg.outputs["Color"], b.inputs["Roughness"])
    _bump(nt, b, nz.outputs["Fac"], 0.04)
    return m


def mat_silver(name="silver"):
    m, b = L.principled(name, (0.90, 0.90, 0.89), rough=0.12, metal=1.0); nt = m.node_tree
    v = _coord(nt, (1, 1, 1))
    sc = _n(nt, "ShaderNodeTexNoise", Scale=600.0, Detail=2.0); nt.links.new(v, sc.inputs["Vector"])  # 細かい拭き傷
    rg = _ramp(nt, sc.outputs["Fac"], [(0.45, (0.08, 0.08, 0.08)), (0.65, (0.22, 0.22, 0.22))]); nt.links.new(rg.outputs["Color"], b.inputs["Roughness"])
    return m


def mat_iron(name="wrought_iron"):
    """黒塗りの錬鉄: つやの残る塗装+はげた所に赤錆"""
    m, b = L.principled(name, (0.03, 0.03, 0.032), rough=0.45, coat=0.3); nt = m.node_tree
    v = _coord(nt)
    nz = _n(nt, "ShaderNodeTexNoise", Scale=14.0, Detail=12.0, Roughness=0.65); nt.links.new(v, nz.inputs["Vector"])
    rust = _ramp(nt, nz.outputs["Fac"], [(0.60, (0, 0, 0)), (0.68, (1, 1, 1))])
    ao = _grime(nt, 0.03); aor = _ramp(nt, ao, [(0.4, (1, 1, 1)), (0.8, (0, 0, 0))])
    mask = _mix(nt, rust.outputs["Color"], aor.outputs["Color"], 1.0, "LIGHTEN")
    rc = _ramp(nt, nz.outputs["Fac"], [(0.5, (0.18, 0.06, 0.02)), (0.8, (0.40, 0.17, 0.06))])
    paint = _n(nt, "ShaderNodeRGB"); paint.outputs[0].default_value = (0.025, 0.025, 0.028, 1)
    col = _mix(nt, paint.outputs[0], rc.outputs["Color"], mask)
    rgb = nt.nodes[-2] if False else None
    nt.links.new(col, b.inputs["Base Color"])
    rg = _ramp(nt, mask, [(0.2, (0.42, 0.42, 0.42)), (0.8, (0.92, 0.92, 0.92))]); nt.links.new(rg.outputs["Color"], b.inputs["Roughness"])
    _bump(nt, b, nz.outputs["Fac"], 0.25)
    return m


def mat_porcelain(name="porcelain"):
    """白磁+縁の金線(半径で決める)"""
    m, b = L.principled(name, (0.93, 0.92, 0.89), rough=0.08, coat=1.0, coat_rough=0.02); nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sep.inputs[0])
    cmb = nt.nodes.new("ShaderNodeCombineXYZ"); nt.links.new(sep.outputs[0], cmb.inputs[0]); nt.links.new(sep.outputs[1], cmb.inputs[1])
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; nt.links.new(cmb.outputs[0], ln.inputs[0])
    mr = _n(nt, "ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = 0.14
    nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
    band = _ramp(nt, mr.outputs["Result"], [(0.855, (0, 0, 0)), (0.86, (1, 1, 1)), (0.885, (1, 1, 1)), (0.89, (0, 0, 0))])
    col = _mix(nt, _n(nt, "ShaderNodeRGB").outputs[0], _n(nt, "ShaderNodeRGB").outputs[0], band.outputs["Color"])
    rgbs = [n for n in nt.nodes if n.type == "RGB"]
    rgbs[0].outputs[0].default_value = (0.93, 0.92, 0.89, 1); rgbs[1].outputs[0].default_value = (0.85, 0.63, 0.25, 1)
    nt.links.new(col, b.inputs["Base Color"]); nt.links.new(band.outputs["Color"], b.inputs["Metallic"])
    return m


def mat_concrete(name="facade"):
    """外壁(コンクリート+汚れの筋)と窓(暗いガラス)。窓はレンガ模様で並べる(1階3.5m・窓の間隔1.8m)"""
    m, b = L.principled(name, (0.45, 0.44, 0.42), rough=0.85); nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sep.inputs[0])
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    nt.links.new(sep.outputs[0], add.inputs[0]); nt.links.new(sep.outputs[1], add.inputs[1])
    cmb = nt.nodes.new("ShaderNodeCombineXYZ"); nt.links.new(add.outputs[0], cmb.inputs[0]); nt.links.new(sep.outputs[2], cmb.inputs[1])
    br = _n(nt, "ShaderNodeTexBrick", Scale=1.0); br.offset = 0.0
    br.inputs["Brick Width"].default_value = 1.8; br.inputs["Row Height"].default_value = 3.5
    br.inputs["Mortar Size"].default_value = 0.55; br.inputs["Mortar Smooth"].default_value = 0.0
    nt.links.new(cmb.outputs[0], br.inputs["Vector"])
    wall_m = br.outputs["Fac"]  # 1=壁(目地)、0=窓
    nz = _n(nt, "ShaderNodeTexNoise", Scale=0.8, Detail=10.0); nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    streak = _n(nt, "ShaderNodeTexNoise", Scale=1.0, Detail=6.0); mp = _n(nt, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = (3, 3, 0.08)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs[0], streak.inputs["Vector"])
    wall = _ramp(nt, nz.outputs["Fac"], [(0.3, (0.34, 0.33, 0.31)), (0.7, (0.52, 0.51, 0.48))])
    wall_c = _mix(nt, wall.outputs["Color"], _ramp(nt, streak.outputs["Fac"], [(0.4, (1, 1, 1)), (0.7, (0.6, 0.58, 0.55))]).outputs["Color"], 1.0, "MULTIPLY")
    win = _ramp(nt, nz.outputs["Fac"], [(0.3, (0.02, 0.025, 0.03)), (0.7, (0.06, 0.07, 0.08))])
    col = _mix(nt, win.outputs["Color"], wall_c, wall_m)
    nt.links.new(col, b.inputs["Base Color"])
    met = _ramp(nt, wall_m, [(0.0, (0.9, 0.9, 0.9)), (0.5, (0, 0, 0))]); nt.links.new(met.outputs["Color"], b.inputs["Metallic"])
    rg = _ramp(nt, wall_m, [(0.0, (0.05, 0.05, 0.05)), (0.5, (0.85, 0.85, 0.85))]); nt.links.new(rg.outputs["Color"], b.inputs["Roughness"])
    _bump(nt, b, wall_m, 0.6, dist=0.05)
    return m


def mat_linen(name="linen"):
    """白い麻のテーブルクロス(織り目+しわのムラ)"""
    m, b = L.principled(name, (0.86, 0.84, 0.79), rough=0.9); nt = m.node_tree
    b.inputs["Sheen Weight"].default_value = 0.4
    v = _coord(nt)
    w1 = _n(nt, "ShaderNodeTexWave", Scale=900.0, Distortion=0.6); w1.bands_direction = "X"
    w2 = _n(nt, "ShaderNodeTexWave", Scale=900.0, Distortion=0.6); w2.bands_direction = "Y"
    nt.links.new(v, w1.inputs["Vector"]); nt.links.new(v, w2.inputs["Vector"])
    weave = _mix(nt, w1.outputs["Color"], w2.outputs["Color"], 0.5)
    nz = _n(nt, "ShaderNodeTexNoise", Scale=6.0, Detail=6.0); nt.links.new(v, nz.inputs["Vector"])
    col = _ramp(nt, nz.outputs["Fac"], [(0.3, (0.80, 0.78, 0.73)), (0.7, (0.90, 0.89, 0.85))])
    nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    h = _mix(nt, weave, nz.outputs["Color"], 0.3)
    _bump(nt, b, h, 0.15, dist=0.0005)
    return m


def mat_velvet(name="velvet", c1=(0.02, 0.07, 0.07), c2=(0.05, 0.16, 0.15)):
    """ベルベット(深い青緑): 端でつやが立つ(sheen)+毛並みのムラ"""
    m, b = L.principled(name, c2, rough=0.9); nt = m.node_tree
    b.inputs["Sheen Weight"].default_value = 1.0; b.inputs["Sheen Roughness"].default_value = 0.35
    b.inputs["Sheen Tint"].default_value = (0.6, 0.85, 0.8, 1)
    v = _coord(nt)
    nz = _n(nt, "ShaderNodeTexNoise", Scale=25.0, Detail=8.0); nt.links.new(v, nz.inputs["Vector"])
    col = _ramp(nt, nz.outputs["Fac"], [(0.35, c1), (0.7, c2)]); nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    fine = _n(nt, "ShaderNodeTexNoise", Scale=1500.0, Detail=2.0); nt.links.new(v, fine.inputs["Vector"])
    _bump(nt, b, fine.outputs["Fac"], 0.2, dist=0.0003)
    return m


def mat_hedge(name="hedge"):
    """刈り込んだ生け垣: 葉の粒(ボロノイ)+色のばらつき+強い凹凸"""
    m, b = L.principled(name, (0.05, 0.15, 0.04), rough=0.7); nt = m.node_tree
    b.inputs["Subsurface Weight"].default_value = 0.15
    v = _coord(nt)
    vo = _n(nt, "ShaderNodeTexVoronoi", Scale=45.0); nt.links.new(v, vo.inputs["Vector"])
    nz = _n(nt, "ShaderNodeTexNoise", Scale=4.0, Detail=6.0); nt.links.new(v, nz.inputs["Vector"])
    leaf = _ramp(nt, vo.outputs["Color"], [(0.0, (0.02, 0.07, 0.015)), (0.5, (0.05, 0.16, 0.04)), (1.0, (0.12, 0.26, 0.06))])
    patch = _ramp(nt, nz.outputs["Fac"], [(0.35, (0.55, 0.6, 0.5)), (0.7, (1, 1, 1))])
    ao = _grime(nt, 0.08); aor = _ramp(nt, ao, [(0.3, (0.25, 0.25, 0.25)), (0.9, (1, 1, 1))])
    col = _mix(nt, _mix(nt, leaf.outputs["Color"], patch.outputs["Color"], 1.0, "MULTIPLY"), aor.outputs["Color"], 1.0, "MULTIPLY")
    nt.links.new(col, b.inputs["Base Color"])
    _bump(nt, b, vo.outputs["Distance"], 0.9, dist=0.01)
    return m


def mat_wax(name="wax"):
    m, b = L.principled(name, (0.93, 0.89, 0.80), rough=0.4); nt = m.node_tree
    b.inputs["Subsurface Weight"].default_value = 0.5; b.inputs["Subsurface Radius"].default_value = (0.004, 0.003, 0.002)
    v = _coord(nt, (1, 1, 0.2))
    nz = _n(nt, "ShaderNodeTexNoise", Scale=60.0, Detail=6.0); nt.links.new(v, nz.inputs["Vector"])  # 垂れの筋
    _bump(nt, b, nz.outputs["Fac"], 0.1)
    return m


# ---------- 部品 ----------
def glass():
    P = [(0.010, 0.001), (0.030, 0.0008), (0.038, 0.0006), (0.0400, 0.0022), (0.0385, 0.0042), (0.025, 0.0062),
         (0.010, 0.0105), (0.0048, 0.017), (0.0040, 0.040), (0.0040, 0.072), (0.0060, 0.084), (0.016, 0.092),
         (0.032, 0.105), (0.0450, 0.130), (0.0475, 0.155), (0.0450, 0.185), (0.0400, 0.2150), (0.0396, 0.2198),
         (0.0386, 0.2202), (0.0379, 0.2185), (0.0436, 0.185), (0.0459, 0.155), (0.0436, 0.131), (0.0305, 0.108),
         (0.0140, 0.0975), (0.0060, 0.0940)]
    bm = bmesh.new(); lathe_obj(bm, P)
    return [L.obj_from_bm("wine_glass", bm, [glassmat()])]


def plate():
    P = [(0.075, 0.0030), (0.085, 0.0012), (0.090, 0.0002), (0.094, 0.0002), (0.0975, 0.0020), (0.110, 0.0050),
         (0.125, 0.0120), (0.133, 0.0190), (0.1355, 0.0220), (0.1348, 0.0235), (0.1320, 0.0232), (0.120, 0.0192),
         (0.100, 0.0112), (0.090, 0.0078), (0.070, 0.0070), (0.040, 0.0067), (0.020, 0.0066)]
    pm = mat_porcelain()
    bm = bmesh.new(); lathe_obj(bm, P, segs=48)
    p = L.obj_from_bm("plate", bm, [pm])
    silver = mat_silver()

    # スプーン(20cm): 楕円の皿(回転体をX方向に1.5倍)+柄。+Y向き(奥)に置く
    bm = bmesh.new(); n0 = len(bm.verts)
    lathe_obj(bm, [(0.004, 0.0), (0.012, 0.0012), (0.018, 0.0045), (0.0212, 0.0090), (0.0215, 0.0102),
                   (0.0205, 0.0106), (0.0195, 0.0096), (0.015, 0.0059), (0.008, 0.0033), (0.003, 0.0029)], segs=24)
    bm.verts.ensure_lookup_table()
    for v in bm.verts[n0:]:
        v.co.x = v.co.x * 1.5 + 0.068
    L.sweep(bm, L.catmull([(0.040, 0, 0.0085), (0.020, 0, 0.0095), (-0.04, 0, 0.0130), (-0.10, 0, 0.0105)], 16),
            L.rounded_rect(0.0105, 0.0036, 0.0016), up=(0, 0, 1),
            scale=lambda t: 0.75 - 0.25 * math.sin(PI * min(t / 0.4, 1)) + 0.55 * t)
    knife = L.obj_from_bm("spoon", bm, [silver])
    # フォーク(20cm): 柄+首+4本の歯
    bm = bmesh.new()
    L.sweep(bm, L.catmull([(-0.10, 0, 0.0045), (-0.03, 0, 0.0065), (0.035, 0, 0.0040)], 12),
            L.rounded_rect(0.0105, 0.0042, 0.0018), up=(0, 0, 1), scale=lambda t: 1.15 - 0.45 * t)
    L.sweep(bm, L.catmull([(0.030, 0, 0.0040), (0.050, 0, 0.0042), (0.062, 0, 0.0055)], 8),
            L.rounded_rect(0.024, 0.0022, 0.0009), up=(0, 0, 1), scale=lambda t: 0.55 + 0.45 * t)
    for y in (-0.0098, -0.0033, 0.0033, 0.0098):
        L.sweep(bm, L.catmull([(0.058, y, 0.0052), (0.080, y, 0.0068), (0.100, y * 1.08, 0.0080)], 10),
                L.rounded_rect(0.0034, 0.0020, 0.0008), up=(0, 0, 1), scale=lambda t: 1.0 - 0.45 * t)
    fork = L.obj_from_bm("fork", bm, [silver])
    knife.rotation_euler.z = PI / 2; knife.location = (0.175, 0, 0)
    fork.rotation_euler.z = PI / 2; fork.location = (-0.175, 0, 0)
    return [p, knife, fork]


def candelabra():
    iron = mat_brass(); wax = mat_wax()
    body = [(0.040, 0.004), (0.075, 0.0025), (0.085, 0.0005), (0.0905, 0.004), (0.088, 0.012), (0.070, 0.022),
            (0.045, 0.035), (0.025, 0.050), (0.018, 0.065), (0.020, 0.075), (0.028, 0.085), (0.020, 0.095),
            (0.014, 0.110), (0.012, 0.200), (0.020, 0.215), (0.012, 0.230), (0.011, 0.380), (0.024, 0.395),
            (0.025, 0.425), (0.011, 0.440), (0.010, 0.520), (0.018, 0.530), (0.030, 0.545), (0.032, 0.560),
            (0.029, 0.5625), (0.012, 0.5570)]
    cup = [(0.008, -0.020), (0.012, -0.018), (0.016, -0.008), (0.026, 0.004), (0.028, 0.018), (0.025, 0.0205),
           (0.011, 0.0150)]
    bm = bmesh.new(); lathe_obj(bm, body)
    tips = []
    for s in (1, -1):
        path = L.catmull([(0, 0, 0.410), (s * 0.06, 0, 0.432), (s * 0.12, 0, 0.392), (s * 0.168, 0, 0.405),
                          (s * 0.184, 0, 0.450), (s * 0.180, 0, 0.478)], 30)
        L.sweep(bm, path, L.rounded_rect(0.012, 0.012, 0.0055), up=(0, 1, 0))
        # 腕の下の巻き(渦)
        sp = [(s * (0.09 + 0.035 * math.cos(a)), 0, 0.392 - 0.012 * a / PI - 0.03 * math.sin(a))
              for a in [i * 2.6 * PI / 20 for i in range(21)]]
        L.sweep(bm, [Vector(p) for p in sp], L.rounded_rect(0.007, 0.007, 0.003), up=(0, 1, 0),
                scale=lambda t: 1.0 - 0.45 * t)
        lathe_obj(bm, cup, at=(s * 0.180, 0, 0.495))
        tips.append((s * 0.180, 0, 0.510))
    # 台の3本脚(巻いた足)
    for k in range(3):
        a = 2 * PI * k / 3 + PI / 2
        d = Vector((math.cos(a), math.sin(a), 0))
        pts = [d * 0.030 + Vector((0, 0, 0.030)), d * 0.075 + Vector((0, 0, 0.020)), d * 0.105 + Vector((0, 0, 0.012)),
               d * 0.118 + Vector((0, 0, 0.026)), d * 0.106 + Vector((0, 0, 0.034))]
        L.sweep(bm, L.catmull(pts, 16), L.rounded_rect(0.012, 0.010, 0.0045), up=(0, 0, 1),
                scale=lambda t: 1.0 - 0.35 * t)
    o = L.obj_from_bm("candelabra", bm, [iron])
    candle = [(0.0105, 0.0), (0.0110, 0.010), (0.0110, 0.180), (0.0098, 0.1860), (0.0060, 0.1880), (0.0030, 0.1865)]
    bm = bmesh.new()
    lathe_obj(bm, candle, at=(0, 0, 0.552), segs=16)
    for t in tips: lathe_obj(bm, [(r, z * 0.85) for r, z in candle], at=t, segs=16)
    c = L.obj_from_bm("candles", bm, [wax])
    return [o, c]


def fence():
    iron = mat_iron()
    W, H, gap = 1.83, 1.55, 0.12
    bm = bmesh.new()
    xs = [0.075 + gap * i for i in range(int((W - 0.15) / gap) + 1)]
    spear = [(0.0080, 0.000), (0.0130, 0.010), (0.0130, 0.020), (0.0070, 0.030), (0.0060, 0.040), (0.0220, 0.066),
             (0.0200, 0.080), (0.0100, 0.110), (0.0025, 0.125)]
    for x in xs:
        L.sweep(bm, vpath(x, 0, 0.02, H, 0.01), L.rounded_rect(0.019, 0.019, 0.003), up=(0, 1, 0))
        lathe_obj(bm, spear, at=(x, 0, H - 0.005), segs=16)
    for z, h in ((0.10, 0.040), (0.27, 0.030), (1.25, 0.030), (1.40, 0.040)):
        L.sweep(bm, [Vector((0.0, 0, z)), Vector((0.02, 0, z)), Vector((W / 2, 0, z)), Vector((W - 0.02, 0, z)), Vector((W, 0, z))],
                L.rounded_rect(0.025, h, 0.004), up=(0, 0, 1))
    for x in xs[:-1]:  # 下と上の帯に輪の飾り
        torus(bm, 0.043, 0.006, at=(x + gap / 2, 0, 0.185))
        torus(bm, 0.035, 0.005, at=(x + gap / 2, 0, 1.325))
    for x in (0.0, W):  # 支柱+玉
        L.sweep(bm, vpath(x, 0, 0.0, 1.62, 0.02), L.rounded_rect(0.064, 0.064, 0.008), up=(0, 1, 0))
        lathe_obj(bm, [(0.030, 0.0), (0.036, 0.008), (0.020, 0.018), (0.030, 0.035), (0.032, 0.055), (0.024, 0.075),
                       (0.008, 0.083)], at=(x, 0, 1.62))
    return [L.obj_from_bm("fence_panel", bm, [iron])]


def buildings():
    conc = mat_concrete()
    specs = {  # 段(幅, 奥行, 高さ)を下から
        "building_A": [(20, 16, 60), (14, 12, 84), (5, 5, 90)],
        "building_B": [(14, 14, 38), (11, 11, 45), (3, 3, 52)],
        "building_C": [(26, 10, 52), (18, 10, 70), (8, 8, 76)],
    }
    out = []; xoff = 0
    for name, tiers in specs.items():
        bm = bmesh.new(); z0 = 0
        for w, d, h in tiers:
            L.sweep(bm, vpath(0, 0, z0 - 0.2 if z0 else 0, h, 0.3), L.rounded_rect(w, d, 0.30, 2), up=(0, 1, 0))
            for zz in range(int(z0) + 14, int(h) - 3, 14):  # 4階ごとの帯(出っ張り)
                L.sweep(bm, vpath(0, 0, zz, zz + 0.4, 0.1), L.rounded_rect(w + 0.3, d + 0.3, 0.40, 2), up=(0, 1, 0))
            L.sweep(bm, vpath(0, 0, h - 0.05, h + 1.1, 0.1), L.rounded_rect(w + 0.2, d + 0.2, 0.35, 2), up=(0, 1, 0))  # 屋上の手すり壁
            z0 = h
        for dx, dy, s in ((-0.25, 0.2, 2.5), (0.28, -0.22, 1.8)):  # 屋上の機械室
            w, d, h = tiers[-2]
            L.sweep(bm, vpath(w * dx, d * dy, h, h + s, 0.1), L.rounded_rect(s * 1.4, s, 0.15, 2), up=(0, 1, 0))
        o = bevel(L.obj_from_bm(name, bm, [conc], subsurf=0, smooth=False), 0.08)
        o.location.x = xoff; xoff += max(t[0] for t in tiers) + 8
        out.append(o)
    return out


def table():
    """宴会テーブルの天板だけ(脚は見えない想定)。3.0×1.0m・厚さ4cm・上面76cm、白い麻のクロスを掛けた状態"""
    cloth = mat_linen()
    bm = bmesh.new()
    L.sweep(bm, vpath(0, 0, 0.72, 0.76, 0.006), L.rounded_rect(3.0, 1.0, 0.03, 2), up=(0, 1, 0))
    return [bevel(L.obj_from_bm("table_top", bm, [cloth], subsurf=0, smooth=False), 0.01)]

def bush():
    leaf = mat_hedge()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=7, use_grid_fill=True)
    for v in bm.verts:
        n = v.co.normalized()
        lump = 1 + 0.10 * noise.noise(n * 2.2) + 0.04 * noise.noise(n * 6.0)
        v.co = Vector((n.x * 0.60, n.y * 0.50, n.z * 0.45 + 0.42)) * lump
        if v.co.z < 0.02: v.co.z = 0.02 * (1 + n.z)  # 底は平ら気味
    return [L.obj_from_bm("topiary_bush", bm, [leaf], subsurf=1)]


def sweep_closed(bm, path, section, up):
    """閉じた道に沿わせる(継ぎ目なしの輪)"""
    up = Vector(up); rings = []; n = len(path)
    for i, p in enumerate(path):
        T = (path[(i + 1) % n] - path[i - 1]).normalized()
        X = T.cross(up).normalized(); Y = X.cross(T).normalized()
        rings.append([bm.verts.new(p + X * u + Y * v) for u, v in section])
    m = len(section)
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(m):
            bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k]))


def back_outline(n=32, C=0.89):
    """背もたれの形(XZ面): 下が細く、肩が張り、頂部に冠のふくらみ。中心z=C"""
    pts = []
    for i in range(n):
        a = 2 * PI * i / n
        c, s = math.cos(a), math.sin(a)
        x = 0.225 * math.copysign(abs(c) ** 0.6, c)
        z = 0.31 * math.copysign(abs(s) ** 0.75, s)
        if s < 0: x *= 0.86 + 0.14 * (1 + s)          # 下すぼまり
        if s > 0: z += 0.05 * s ** 4 * (1 - abs(x) / 0.225) ** 0.5  # 冠
        pts.append((x, C + z))
    return pts


def scroll(bm, cx, cz, y, r0, turns, sx, w, start=0.0):
    """渦巻き(C/Sスクロール)。XZ面、y固定。sx=巻く向き"""
    N = int(18 * turns) + 4; T = 2 * PI * turns
    pts = []
    for i in range(N):
        t = i / (N - 1); a = start + t * T
        r = r0 * (1 - 0.72 * t)
        pts.append(Vector((cx + sx * r * math.cos(a), y, cz + r * math.sin(a))))
    L.sweep(bm, pts, L.rounded_rect(w, w * 1.3, w * 0.45), up=(0, 1, 0), scale=lambda t: 1.0 - 0.5 * t)


def leaf(bm, pts, w, y_up=(0, 1, 0)):
    """アカンサスの葉: 平たい断面を、根元で太く先で細く巻き込む"""
    L.sweep(bm, L.catmull(pts, 16), L.rounded_rect(w, w * 0.28, w * 0.12), up=y_up,
            scale=lambda t: 0.35 + 0.9 * math.sin(PI * min(t * 1.3, 1)) * (1 - 0.6 * t))


def xform_new(bm, n0, mat, pivot=(0, 0, 0)):
    bm.verts.ensure_lookup_table(); pv = Vector(pivot)
    for v in bm.verts[n0:]:
        v.co = mat @ (v.co - pv) + pv


def chair():
    """バロック調の背の高い食堂椅子。座面50cm・全高約1.3m(冠の飾りまで)・幅0.58m(リサーチ参照)。
    金箔の木枠(玉縁・冠の貝殻とスクロール・肩のアカンサス・ロゼット)+ベルベット張り(ボタン留め)+くるみの猫脚"""
    gilt = mat_gilt(); vel = mat_velvet(c1=(0.004, 0.016, 0.016), c2=(0.012, 0.045, 0.043))
    wood = mat_wood(c1=(0.045, 0.020, 0.009), c2=(0.11, 0.055, 0.024))
    C = 0.89; YB = 0.245
    tilt = Matrix.Rotation(math.radians(-9), 3, "X"); pivot = (0, 0.24, 0.48)
    ol = back_outline(C=C)
    top = max(z for _, z in ol)
    # ---- 張り物: 座面クッション(ふくらみ)+背もたれ+ボタン ----
    bm = bmesh.new()
    L.sweep(bm, [Vector((0, 0, z)) for z in (0.42, 0.435, 0.47, 0.495, 0.505)], L.rounded_rect(0.54, 0.52, 0.07, 2), up=(0, 1, 0),
            scale=lambda t: 1.0 + 0.02 * math.sin(PI * t))
    n0 = len(bm.verts)
    sec = [(x * 0.93, (z - C) * 0.93 + C) for x, z in ol]
    L.sweep(bm, [Vector((0, y, 0)) for y in (0.212, 0.222, 0.245, 0.265, 0.275)], sec, up=(0, 0, 1))
    for bx, bz in ((-0.09, C + 0.13), (0.09, C + 0.13), (0.0, C + 0.02), (-0.10, C - 0.10), (0.10, C - 0.10),
                   (0.0, C + 0.22), (0.0, C - 0.20), (-0.13, C + 0.02), (0.13, C + 0.02)):
        k = len(bm.verts)
        lathe_obj(bm, [(0.008, 0.0), (0.0085, 0.003), (0.006, 0.006), (0.002, 0.007)], segs=12)
        xform_new(bm, k, Matrix.Rotation(PI / 2, 3, "X"))
        shift_new(bm, k, (bx, 0.215, bz))
    xform_new(bm, n0, tilt, pivot)
    up = bevel(L.obj_from_bm("chair_upholstery", bm, [vel], subsurf=0, smooth=False), 0.02, 4)

    # ---- 金箔の木枠と彫刻 ----
    bm = bmesh.new(); n0 = len(bm.verts)
    sweep_closed(bm, [Vector((x, YB, z)) for x, z in ol], L.rounded_rect(0.040, 0.075, 0.016), up=(0, 1, 0))
    # 玉縁(縁の外側に並ぶ小さな玉)
    for x, z in back_outline(n=56, C=C):
        d = Vector((x, 0, z - C)); d = d / max(d.length, 1e-6)
        lathe_obj(bm, [(0.0035, -0.0055), (0.0065, -0.003), (0.0065, 0.003), (0.0035, 0.0055)], segs=8,
                  at=(x + d.x * 0.024, YB - 0.012, z + d.z * 0.024))
    # 冠: 中央の貝殻(放射状のひだ)+左右のCスクロール+頂部の玉
    sc0 = top + 0.005
    lathe_obj(bm, [(0.018, -0.01), (0.026, 0.0), (0.024, 0.012), (0.012, 0.020), (0.003, 0.022)], at=(0, YB, sc0), segs=16)
    for k in range(9):
        ang = math.radians(20 + 140 * k / 8)
        d = Vector((math.cos(ang), 0, math.sin(ang)))
        rib = [Vector((0, YB - 0.004, sc0)) + d * 0.015, Vector((0, YB - 0.010, sc0)) + d * 0.050, Vector((0, YB - 0.006, sc0)) + d * 0.082]
        L.sweep(bm, L.catmull(rib, 10), L.rounded_rect(0.011, 0.010, 0.0045), up=(0, 1, 0), scale=lambda t: 0.6 + 0.6 * t)
    for sx in (-1, 1):
        scroll(bm, sx * 0.095, sc0 + 0.010, YB, 0.040, 1.25, sx, 0.012, start=PI)       # 冠の左右の大きな渦
        scroll(bm, sx * 0.170, top - 0.040, YB, 0.028, 1.1, sx, 0.010, start=PI / 2)    # 肩の渦
        leaf(bm, [(sx * 0.18, YB - 0.01, top - 0.09), (sx * 0.23, YB - 0.03, top - 0.05), (sx * 0.25, YB - 0.04, top - 0.10),
                  (sx * 0.235, YB - 0.035, top - 0.13)], 0.04)                          # 肩のアカンサス
        leaf(bm, [(sx * 0.03, YB - 0.01, sc0 + 0.06), (sx * 0.07, YB - 0.02, sc0 + 0.085), (sx * 0.10, YB - 0.02, sc0 + 0.07)], 0.03)
        # 背の下の角のロゼット
        torus(bm, 0.020, 0.006, at=(sx * 0.17, YB - 0.018, C - 0.26))
        k2 = len(bm.verts)
        lathe_obj(bm, [(0.014, 0.0), (0.013, 0.006), (0.006, 0.011), (0.002, 0.012)], segs=12)
        xform_new(bm, k2, Matrix.Rotation(PI / 2, 3, "X")); shift_new(bm, k2, (sx * 0.17, YB - 0.02, C - 0.26))
    lathe_obj(bm, [(0.010, 0.0), (0.016, 0.012), (0.014, 0.026), (0.006, 0.034), (0.002, 0.036)], at=(0, YB, sc0 + 0.075), segs=16)
    xform_new(bm, n0, tilt, pivot)
    # 座枠(幕板)+前の中央の貝殻+幕板の玉縁
    rim = [(p[0] * 0.31 / 0.225, 0.27 * math.copysign(abs(math.sin(2 * PI * i / 32)) ** 0.6, math.sin(2 * PI * i / 32)))
           for i, p in enumerate(back_outline())]
    sweep_closed(bm, [Vector((x, y, 0.40)) for x, y in rim], L.rounded_rect(0.030, 0.075, 0.010), up=(0, 0, 1))
    k = len(bm.verts)
    lathe_obj(bm, [(0.020, 0.0), (0.028, 0.008), (0.024, 0.016), (0.010, 0.022), (0.003, 0.024)], segs=16)
    xform_new(bm, k, Matrix.Rotation(PI / 2, 3, "X")); shift_new(bm, k, (0, -0.282, 0.395))
    for j in range(7):
        ang = math.radians(-160 + 140 * j / 6)
        d = Vector((math.cos(ang), 0, math.sin(ang)))
        rib = [Vector((0, -0.29, 0.395)) + d * 0.012, Vector((0, -0.296, 0.395)) + d * 0.040, Vector((0, -0.292, 0.395)) + d * 0.060]
        L.sweep(bm, L.catmull(rib, 8), L.rounded_rect(0.009, 0.008, 0.0035), up=(0, 1, 0), scale=lambda t: 0.6 + 0.5 * t)
    for sx in (-1, 1):
        scroll(bm, sx * 0.10, 0.385, -0.288, 0.022, 1.1, -sx, 0.008, start=0.0)       # 幕板のスクロール
        for i in range(6):
            lathe_obj(bm, [(0.003, -0.004), (0.0055, -0.002), (0.0055, 0.002), (0.003, 0.004)], segs=8,
                      at=(sx * (0.15 + 0.022 * i), -0.285, 0.372))
    for sx in (-1, 1):  # 背の支柱(座枠から背もたれへ)+支柱の頭の玉
        k = len(bm.verts)
        L.sweep(bm, [Vector((sx * 0.20, YB, z)) for z in (0.38, 0.40, 0.52, 0.62, 0.66)], L.rounded_rect(0.035, 0.035, 0.012), up=(0, 1, 0))
        lathe_obj(bm, [(0.018, 0.0), (0.024, 0.010), (0.020, 0.022), (0.010, 0.028), (0.003, 0.030)], at=(sx * 0.20, YB, 0.40), segs=12)
        xform_new(bm, k, tilt, pivot)
        # 前脚の膝の葉(金箔)
        leaf(bm, [(sx * 0.25, -0.252, 0.40), (sx * 0.252, -0.278, 0.35), (sx * 0.255, -0.262, 0.29), (sx * 0.256, -0.250, 0.27)], 0.034,
             y_up=(1, 0, 0))
    fr = L.obj_from_bm("chair_gilt_frame", bm, [gilt], subsurf=2)

    # ---- くるみの脚: 前=猫脚(カブリオール)+巻いたつま先、後ろ=後ろへ開く ----
    bm = bmesh.new()
    for sx in (-1, 1):
        x = sx * 0.25
        L.sweep(bm, L.catmull([(x, -0.22, 0.42), (x, -0.25, 0.33), (x * 1.04, -0.205, 0.17), (x * 1.06, -0.235, 0.04), (x * 1.07, -0.265, 0.0)], 20),
                L.rounded_rect(0.050, 0.050, 0.018), up=(1, 0, 0), scale=lambda t: 1.15 - 0.6 * math.sin(PI * min(t, 0.85) / 0.85 / 2) + 0.2 * max(0, t - 0.85) / 0.15)
        scroll(bm, x * 1.07, 0.018, -0.272, 0.016, 1.0, 1, 0.012, start=-PI / 2)
        bm2 = None
        L.sweep(bm, L.catmull([(sx * 0.22, 0.22, 0.42), (sx * 0.225, 0.25, 0.22), (sx * 0.23, 0.30, 0.0)], 14),
                L.rounded_rect(0.042, 0.042, 0.014), up=(1, 0, 0), scale=lambda t: 1.0 - 0.25 * t)
    legs = L.obj_from_bm("chair_legs", bm, [wood], subsurf=2)
    return [up, fr, legs]

PARTS = {"glass": glass, "plate": plate, "candelabra": candelabra, "fence": fence,
         "buildings": buildings, "table": table, "bush": bush, "chair": chair}


def all_parts():
    out = []; x = 0.0
    for k in ("glass", "plate", "candelabra", "fence", "table", "chair", "bush"):
        objs = PARTS[k]()
        col = bpy.data.collections.new(k); L.sc().collection.children.link(col)
        for o in objs:
            L.sc().collection.objects.unlink(o); col.objects.link(o)
        bpy.context.view_layer.update()
        lo, hi = L.bounds(objs); dx = x - lo.x
        for o in objs: o.location.x += dx
        x += (hi.x - lo.x) + 0.4
        out += objs
    return out


PARTS["all"] = all_parts


# ---------- 実行 ----------
def silhouette(objs, outdir, width):
    """本番の見え方: 赤い背景に黒い影絵"""
    s = L.sc(); lo, hi = L.bounds(objs); c = (lo + hi) / 2; size = max(hi - lo)
    w = s.world or bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.75, 0.02, 0.02, 1); bg.inputs[1].default_value = 1
    blk = bpy.data.materials.new("sil"); blk.use_nodes = True; nt = blk.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0, 0, 0, 1)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); nt.links.new(em.outputs[0], out.inputs["Surface"])
    s.view_layers[0].material_override = blk
    s.render.engine = "CYCLES"; s.cycles.samples = 16
    cam = L.camera("sil", c + Vector((0.30, -1, 0.10)).normalized() * size * 5, c, lens=85)
    L.shoot(cam, f"{outdir}/extra_sil.png", (width, int(width * 9 / 16)))


def main(part):
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = PARTS[part]()
    reports = [L.topo_report(o) for o in objs if o.type == "MESH"]
    for r in reports: print("TOPO", json.dumps(r, ensure_ascii=False))
    L.save(objs, outdir, reports)
    lo, hi = L.bounds(objs)
    L.sc().view_settings.exposure = -2.5 if max(hi - lo) > 10 else -0.7  # 白い皿・クロスが白飛びしたため
    L.render_six(objs, outdir, samples, width, dist=5.0)
    bad = [r for r in reports if r["FAIL"]]
    if bad:
        print("TOPO FAIL", [(r["name"], r["FAIL"]) for r in bad]); sys.exit(1)
