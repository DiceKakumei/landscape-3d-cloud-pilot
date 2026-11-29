"""
拳銃(写実・一から手作り・動く)。既存メッシュは参考にしていない。形の根拠は、フルサイズ9mmストライカー式拳銃の公称寸法
(全長約202mm・高さ約139mm・幅約32mm・スライド幅約25.5mm・グリップ角約22°)と一般的な構造。
動きの仕様(部品名・支点・親子・座標)は gun_kit.py と同じ → gun_pose / apply_pose / make_actions がそのまま動く。
写実の共通ルール: 直角の角を作らない(全辺にR)、平らな面にも微細な凹凸(ノイズ/ボロノイ→Bump)、見える細部を省かない。
座標: 原点=グリップ中心、+Y=銃口、+Z=上、+X=右(排莢口の側)。m。
実行: blender --background --python scripts/mdl_pistol.py -- out 64 1280
"""
import bpy, bmesh, sys, os, math, json
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
import gun_kit as GK
from mathutils import Vector, Matrix

TAN_GRIP = math.tan(math.radians(22.0))   # グリップ角(銃身に垂直な線から約22°)


# ================= 形の道具 =================
def new_obj(name, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def prism(name, poly, x0, x1):
    """y-z平面の多角形(反時計回り)を x0〜x1 に押し出す"""
    bm = bmesh.new()
    a = [bm.verts.new((x0, y, z)) for y, z in poly]; b = [bm.verts.new((x1, y, z)) for y, z in poly]
    bm.faces.new(a[::-1]); bm.faces.new(b); n = len(poly)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    return new_obj(name, bm)


def prism_z(name, poly_xy, z0, z1):
    """x-y平面の多角形を z0〜z1 に押し出す(上から見た形で削る用)"""
    bm = bmesh.new()
    a = [bm.verts.new((x, y, z0)) for x, y in poly_xy]; b = [bm.verts.new((x, y, z1)) for x, y in poly_xy]
    bm.faces.new(a[::-1]); bm.faces.new(b); n = len(poly_xy)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    return new_obj(name, bm)


def box(name, x, y, z):
    return prism(name, [(y[0], z[0]), (y[1], z[0]), (y[1], z[1]), (y[0], z[1])], x[0], x[1])


def cyl(name, r, a0, a1, c, axis="Y", seg=32):
    """axis方向の円柱。c=断面の中心(Y軸: (x,z)、X軸: (y,z))"""
    P = {"Y": lambda t, u, v: (u, t, v), "X": lambda t, u, v: (t, u, v)}[axis]
    pts = [(c[0] + r * math.cos(2 * math.pi * k / seg), c[1] + r * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
    bm = bmesh.new()
    a = [bm.verts.new(P(a0, u, v)) for u, v in pts]; b = [bm.verts.new(P(a1, u, v)) for u, v in pts]
    bm.faces.new(a); bm.faces.new(b[::-1])
    for i in range(seg):
        j = (i + 1) % seg; bm.faces.new((a[i], b[i], b[j], a[j]))
    return new_obj(name, bm)


def rsec(hw, zb, zt, rt, rb, per=5, xoff=0.0):
    """角丸の断面(x,z)。上の角の半径 rt、下の角の半径 rb。各角 per 点(円弧)"""
    pts = []
    for cx, cz, r, a0 in ((hw - rt, zt - rt, rt, 0), (-hw + rt, zt - rt, rt, 90), (-hw + rb, zb + rb, rb, 180), (hw - rb, zb + rb, rb, 270)):
        for j in range(per):
            a = math.radians(a0 + 90 * j / (per - 1))
            pts.append((xoff + cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def loft_y(name, rings):
    """y方向に断面リング [(y, [(x,z),...]), ...] を並べる(各リングは同じ点数)。両端は平らな蓋"""
    bm = bmesh.new(); R = [[bm.verts.new((x, y, z)) for x, z in sec] for y, sec in rings]; n = len(R[0])
    bm.faces.new(R[0][::-1]); bm.faces.new(R[-1])
    for i in range(len(R) - 1):
        a, b = R[i], R[i + 1]
        for k in range(n): bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    return new_obj(name, bm)


def boolean(o, cutter, op="DIFFERENCE"):
    m = o.modifiers.new("bool", "BOOLEAN"); m.operation = op; m.object = cutter; m.solver = "EXACT"
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    me = cutter.data; bpy.data.objects.remove(cutter); bpy.data.meshes.remove(me)


def join(objs, name):
    for x in bpy.context.selected_objects: x.select_set(False)
    for x in objs: x.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = objs[0]; o.name = name; o.data.name = name
    return o


def finish(o, width, weight=lambda m, e: 0.3, wmin=0.12, segs=6):
    """全部の角にR(重み×width。最小 wmin×width)。直角でガクッと曲がる角を残さない → Weighted Normal"""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    lay = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0) > math.radians(30):
            e[lay] = max(wmin, min(1.0, weight((e.verts[0].co + e.verts[1].co) / 2, e)))
    bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth = True
    bv = o.modifiers.new("bevel", "BEVEL"); bv.width = width; bv.segments = segs; bv.limit_method = "WEIGHT"
    bv.harden_normals = True; bv.miter_outer = "MITER_ARC"; bv.use_clamp_overlap = True; bv.profile = 0.5
    o.modifiers.new("wn", "WEIGHTED_NORMAL").keep_sharp = True
    return o


def bake(o):
    """小部品: 自分のR(Bevel)を適用してから結合する(結合すると結合される側のモディファイアは消えるため)。重みは消す"""
    bpy.context.view_layer.objects.active = o
    if o.modifiers.get("bevel"): bpy.ops.object.modifier_apply(modifier="bevel")
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=2e-6)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bm.to_mesh(o.data); bm.free()
    if o.modifiers.get("wn"): o.modifiers.remove(o.modifiers["wn"])
    a = o.data.attributes.get("bevel_weight_edge")
    if a: o.data.attributes.remove(a)
    for p in o.data.polygons: p.use_smooth = True
    return o


# ================= 材質(微細な凹凸つき) =================
def _tc(nt):
    n = nt.nodes.get("_tc")
    if not n:
        n = nt.nodes.new("ShaderNodeTexCoord"); n.name = "_tc"
    return n


def micro(m, b, d_fine=0.00002, d_wave=0.00006, scale_fine=2500, scale_wave=90, extra=None):
    """平らな面の微細な凹凸: 細かい粒(ボロノイ)+ゆるいうねり(ノイズ)を重ねて Bump へ。extra=(高さ, 距離[, 強さ]) を追加"""
    nt = m.node_tree; tc = _tc(nt)
    vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = scale_fine
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale_wave; nz.inputs["Detail"].default_value = 3
    for t in (vo, nz): nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
    b1 = nt.nodes.new("ShaderNodeBump"); b1.inputs["Distance"].default_value = d_fine
    b2 = nt.nodes.new("ShaderNodeBump"); b2.inputs["Distance"].default_value = d_wave
    nt.links.new(vo.outputs["Distance"], b1.inputs["Height"]); nt.links.new(nz.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"]); last = b2
    if extra:
        b3 = nt.nodes.new("ShaderNodeBump"); b3.inputs["Distance"].default_value = extra[1]
        nt.links.new(extra[0], b3.inputs["Height"]); nt.links.new(last.outputs["Normal"], b3.inputs["Normal"])
        if len(extra) > 2: nt.links.new(extra[2], b3.inputs["Strength"])
        last = b3
    nt.links.new(last.outputs["Normal"], b.inputs["Normal"])


def rough_var(m, b, lo, hi, scale=40):
    nt = m.node_tree; tc = _tc(nt)
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = lo; mr.inputs["To Max"].default_value = hi
    nt.links.new(nz.outputs["Fac"], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])


def polymer(name, stipple=False):
    """成形樹脂(黒)。stipple=True: グリップ部(z<0.031)だけ滑り止めの粒"""
    m, b = L.principled(name, (0.026, 0.027, 0.03), rough=0.62)
    b.inputs["Specular IOR Level"].default_value = 0.35
    rough_var(m, b, 0.55, 0.7)
    extra = None
    if stipple:
        nt = m.node_tree; tc = _tc(nt)
        st = nt.nodes.new("ShaderNodeTexVoronoi"); st.inputs["Scale"].default_value = 900; st.feature = "SMOOTH_F1"
        nt.links.new(tc.outputs["Object"], st.inputs["Vector"])
        sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
        mk = nt.nodes.new("ShaderNodeMapRange"); mk.inputs["From Min"].default_value = 0.031; mk.inputs["From Max"].default_value = 0.029
        nt.links.new(sx.outputs["Z"], mk.inputs["Value"])
        extra = (st.outputs["Distance"], 0.00018, mk.outputs["Result"])
    micro(m, b, extra=extra)
    return m


def steel(name, color, rough, metal=0.9, wear=True, lines=False):
    """鋼。wear=True: 尖った所(角)だけ明るく(擦れ)。lines=True: 長さ方向の加工目"""
    m, b = L.principled(name, color, rough=rough, metal=metal)
    nt = m.node_tree; rough_var(m, b, rough * 0.8, rough * 1.25, 60)
    if wear:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.52; ramp.color_ramp.elements[1].position = 0.6
        nt.links.new(geo.outputs["Pointiness"], ramp.inputs["Fac"])
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*color, 1); mix.inputs[7].default_value = (color[0] * 3.2, color[1] * 3.2, color[2] * 3.1, 1)
        nt.links.new(ramp.outputs["Color"], mix.inputs["Factor"]); nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    extra = None
    if lines:
        tc = _tc(nt); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 0.02, 1.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3000; nz.inputs["Detail"].default_value = 2
        nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"]); extra = (nz.outputs["Fac"], 0.000012)
    micro(m, b, d_fine=0.000012, d_wave=0.00003, extra=extra)
    return m


def paint_white():
    m, b = L.principled("sight_white", (0.82, 0.82, 0.78), rough=0.45); micro(m, b, d_fine=0.00001)
    return m


# ================= 部品(銃の座標で作る) =================
def grip_ring(z, n=24):
    """グリップの水平断面(z一定) [(y, x)]。中心は22°傾いた軸の上。背中側は大きく丸く、前は指の溝つき"""
    yc = z * TAN_GRIP
    depth = 0.0500 - 0.0035 * max(0.0, -z) / 0.0385
    hw = 0.0135 + 0.0015 * min(1.0, max(0.0, (0.026 - z) / 0.016)) ** 1.5   # 上端はフレーム幅、下は約30mm
    rb, rf = 0.0125, 0.0080
    groove = 0.0010 * (0.5 - 0.5 * math.cos(2 * math.pi * (z + 0.034) / 0.0133)) if -0.034 < z < 0.006 else 0.0
    yb, yf = yc - depth / 2, yc + depth / 2 - groove
    per = n // 4; pts = []
    for cy, cx, r, a0 in ((yf - rf, hw - rf, rf, 0), (yb + rb, hw - rb, rb, 90), (yb + rb, -hw + rb, rb, 180), (yf - rf, -hw + rf, rf, 270)):
        for j in range(per):
            a = math.radians(a0 + 90 * (j + 0.5) / per)
            pts.append((cy + r * math.cos(a), cx + r * math.sin(a)))
    return pts


GRIP_Z = [0.040, 0.034, 0.028, 0.021, 0.014, 0.007, 0.000, -0.007, -0.014, -0.021, -0.028, -0.033, -0.0365, -0.0380, -0.0385]


def make_grip():
    bm = bmesh.new(); rings = [[bm.verts.new((x, y, z)) for y, x in grip_ring(z)] for z in GRIP_Z]; m = len(rings[0])
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(m): bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k]))
    L.cap(bm, rings[0]); L.cap(bm, rings[-1])
    g = L.obj_from_bm("_grip", bm, [], subsurf=2)
    bpy.context.view_layer.objects.active = g; bpy.ops.object.modifier_apply(modifier="subd")
    return g


# フレーム(グリップより上・用心金より後ろ): ビーバーテイル→くびれ(親指の付け根)→グリップの中→引き金の上
FRAME = [(0.1000, 0.0579), (-0.0290, 0.0579), (-0.0352, 0.0556), (-0.0362, 0.0515), (-0.0335, 0.0478),
         (-0.0262, 0.0448), (-0.0190, 0.0418), (-0.0140, 0.0385), (-0.0100, 0.0340), (0.0290, 0.0340),
         (0.0345, 0.0425), (0.1000, 0.0425)]
GUARD = [(0.0960, 0.0440), (0.0955, 0.0300), (0.0938, 0.0200), (0.0895, 0.0140), (0.0820, 0.0128),
         (0.0480, 0.0128), (0.0400, 0.0152), (0.0345, 0.0215), (0.0315, 0.0290)]


def dust_sec(y):
    """ダストカバーの断面: 下の角はR5〜7mm、先端はスライドのノーズと同じに絞る"""
    t = min(1.0, max(0.0, (y - 0.140) / 0.0237)); tt = t * t
    return rsec(0.0135 - 0.0013 * tt, 0.0418 + 0.0030 * tt, GK.Z_SLIDE, 0.0008, 0.0050 + 0.0025 * tt)


def make_guard():
    """用心金: 角丸断面(厚さ5.5mm×幅19mm)を道に沿わせる。端はフレーム・グリップの中に埋める"""
    bm = bmesh.new()
    path = L.catmull([(0.0, y, z) for y, z in GUARD], 34)
    L.sweep(bm, path, L.rounded_rect(0.0056, 0.0190, 0.0026, per_corner=3), up=(1, 0, 0))
    g = L.obj_from_bm("_guard", bm, [], subsurf=2)
    bpy.context.view_layer.objects.active = g; bpy.ops.object.modifier_apply(modifier="subd")
    return g


def make_frame():
    f = prism("frame", FRAME, -0.0135, 0.0135)
    ys = [0.0950, 0.120, 0.140, 0.147, 0.153, 0.158, 0.1615, 0.1637]
    boolean(f, loft_y("_dust", [(y, dust_sec(y)) for y in ys]), "UNION")
    boolean(f, box("_tslot", (-0.0042, 0.0042), (0.0440, 0.0705), (0.0380, 0.0500)))         # 引き金の通る溝
    for y in (0.110, 0.122, 0.134):                                                          # アクセサリーレールの溝
        boolean(f, box("_rail", (-0.03, 0.03), (y, y + 0.0042), (0.0405, 0.0440)))
    for s_ in (-1, 1):
        boolean(f, box("_lip", (s_ * 0.0135 - 0.0010, s_ * 0.0135 + 0.0010), (-0.025, 0.1585), (0.0566, 0.0590)))  # スライドとの合わせ目の段
    # ビーバーテイル: 後ろへ行くほど細く(上から見て台形)。先端は下の finish で大きく丸める
    for sx in (1, -1):
        k = 0.004 / 0.0122
        poly = [(sx * 0.0135, -0.0240), (sx * 0.04, -0.0240), (sx * 0.04, -0.06), (sx * (0.0135 - k * 0.036), -0.06)]
        boolean(f, prism_z("_bt", poly if sx > 0 else poly[::-1], 0.030, 0.0600))
    finish(f, 0.0040, lambda m, e: 0.08 if (m.z < 0.0365 and m.y < 0.031) else (0.9 if (m.y > 0.162 or m.y < -0.026) else 0.5), wmin=0.3)
    o = join([f, make_guard()], "frame")
    o = join([o, make_grip()], "frame")
    adds = []
    mr = box("mag_release", (-0.0150, -0.0128), (0.0270, 0.0335), (0.0225, 0.0330)); bake(finish(mr, 0.0010, lambda m, e: 0.8)); adds.append(mr)
    for s in (-1, 1):
        tl = box("takedown", (0.0129, 0.0141) if s > 0 else (-0.0141, -0.0129), (0.0585, 0.0725), (0.0470, 0.0505))
        bake(finish(tl, 0.0005, lambda m, e: 0.9)); adds.append(tl)
        for y, z in ((0.0556, 0.0466), (0.0790, 0.0505), (-0.0105, 0.0505)):                  # ピンの頭(鋼、材質1)
            p = cyl("pin", 0.0014, s * 0.0128, s * 0.0139, (y, z), axis="X", seg=20); bake(finish(p, 0.0004, lambda m, e: 0.9))
            for q in p.data.polygons: q.material_index = 1
            adds.append(p)
    return join([o] + adds, "frame")


def slide_sec(y):
    """スライドの断面(x,z)。上の角はR3.5mm、先端(y>0.140)は下の角のRを大きく・幅を絞る(ノーズ)"""
    t = min(1.0, max(0.0, (y - 0.140) / 0.022)); tt = t * t
    return rsec(0.01275 - 0.0007 * tt, GK.Z_SLIDE, 0.0800 - 0.0004 * tt, 0.0035 + 0.0008 * tt, 0.0008 + 0.0042 * tt)


def make_slide():
    ys = [-0.0275, -0.0268, 0.0, 0.060, 0.120, 0.140, 0.146, 0.151, 0.155, 0.158, 0.1605, 0.1620]
    s = loft_y("slide", [(y, slide_sec(y)) for y in ys])
    boolean(s, box("_rs", (-0.0062, 0.0062), (-0.0205, -0.0118), (0.0790, 0.0858)), "UNION")   # 照門
    boolean(s, box("_rsn", (-0.0013, 0.0013), (-0.0215, -0.0110), (0.0832, 0.0870)))           # U字の切り欠き
    boolean(s, box("_fs", (-0.0016, 0.0016), (0.1478, 0.1528), (0.0790, 0.0846)), "UNION")    # 照星
    boolean(s, box("_port", (GK.INNER_X, 0.05), GK.PORT_Y, (GK.PORT_Z0, 0.2)))               # 排莢口
    boolean(s, cyl("_bore", GK.BARREL_R + 0.0004, 0.12, 0.2, (0.0, GK.BARREL_Z)))            # 銃口
    boolean(s, box("_rear", (-0.0092, 0.0092), (-0.0290, -0.0271), (0.0615, 0.0760)))        # 後端のプレート(浅い段)
    for k in range(8):                                                                         # 後ろのセレーション
        y = -0.0238 + k * 0.0027
        for sx in ((0.0122, 0.03), (-0.03, -0.0122)):
            boolean(s, box("_ser", sx, (y, y + 0.0012), (0.0610, 0.0772)))
    for k in range(6):                                                                         # 前のセレーション
        y = 0.1180 + k * 0.0027
        for sx in ((0.0122, 0.03), (-0.03, -0.0122)):
            boolean(s, box("_fser", sx, (y, y + 0.0012), (0.0640, 0.0772)))
    boolean(s, box("_ext", (0.0120, 0.0134), (0.0395, 0.0625), (0.0655, 0.0712)), "UNION")    # エキストラクター(右)
    boolean(s, box("_extg", (0.0128, 0.03), (0.0392, 0.0628), (0.0652, 0.0655)))             # その周りの溝
    finish(s, 0.0022, lambda m, e: 1.0 if (m.y > 0.1600 or m.y < -0.0266) else 0.35, wmin=0.2)   # 前後の面の縁は大きく丸める
    dots = []                                                                                  # 照準の白い点(材質1)
    for x, y, z, r in ((-0.0036, -0.0206, 0.0836, 0.0008), (0.0036, -0.0206, 0.0836, 0.0008), (0.0, 0.1476, 0.0828, 0.0009)):
        d = bake(finish(cyl("dot", r, y - 0.0002, y + 0.0003, (x, z), axis="Y", seg=16), 0.0001, lambda m, e: 1.0))
        for q in d.data.polygons: q.material_index = 1
        dots.append(d)
    return join([s] + dots, "slide")


def make_barrel():
    zc, r = GK.BARREL_Z, GK.BARREL_R; yh = GK.BARREL_Y0 + GK.HOOD_LEN
    hood = box("barrel", (-0.0070, 0.0070), (GK.BARREL_Y0, yh), (zc - 0.0055, zc + 0.0108))
    boolean(hood, cyl("_tube", r, yh - 0.004, GK.Y_MUZZLE, (0.0, zc)), "UNION")
    boolean(hood, cyl("_bore", r * 0.55, GK.Y_MUZZLE - 0.014, GK.Y_MUZZLE + 0.01, (0.0, zc), seg=24))
    boolean(hood, cyl("_ch", 0.0050, GK.BARREL_Y0 - 0.01, GK.BARREL_Y0 + 0.005, (0.0, zc), seg=24))   # 薬室の口
    boolean(hood, box("_lug", (-0.0068, 0.0068), (GK.BARREL_Y0 + 0.030, GK.BARREL_Y0 + 0.040), (zc - 0.0072, zc - 0.0050)), "UNION")
    return finish(hood, 0.0010, lambda m, e: 0.6, wmin=0.4)


TRIGGER = [(0.0570, 0.0480), (0.0566, 0.0350), (0.0579, 0.0250), (0.0603, 0.0168), (0.0646, 0.0158), (0.0642, 0.0198),
           (0.0624, 0.0275), (0.0631, 0.0360), (0.0655, 0.0430), (0.0650, 0.0480)]
SAFETY = [(0.0622, 0.0218), (0.0638, 0.0214), (0.0645, 0.0300), (0.0630, 0.0345)]


def make_trigger():
    t = prism("trigger", TRIGGER, -0.0033, 0.0033)
    boolean(t, prism("_sg", [(0.0618, 0.0205), (0.0660, 0.0205), (0.0660, 0.0350), (0.0618, 0.0350)], -0.0010, 0.0010))   # 安全レバーの溝
    finish(t, 0.0012, lambda m, e: 0.8)
    sf = bake(finish(prism("safety", SAFETY, -0.0008, 0.0008), 0.0004, lambda m, e: 0.9))
    return join([t, sf], "trigger")


def make_slide_stop():
    poly = [(0.0215, 0.0440), (0.0490, 0.0440), (0.0490, 0.0560), (0.0300, 0.0575), (0.0215, 0.0520)]
    s = prism("slide_stop", poly, -0.0172, -0.0127)
    for k in range(3):   # 指をかける刻み
        boolean(s, box("_ss", (-0.02, -0.0168), (0.0232 + k * 0.0022, 0.0242 + k * 0.0022), (0.0450, 0.0560)))
    return finish(s, 0.0010, lambda m, e: 0.6)


def make_magbase():
    zt, zb = -0.0385, -0.0452
    yb, yf = zt * TAN_GRIP - 0.0245, zt * TAN_GRIP + 0.0235
    poly = [(yb - 0.0008, zb + 0.0030), (yb + 0.0010, zb), (yf + 0.0008, zb), (yf + 0.0022, zb + 0.0035), (yf + 0.0004, zt), (yb + 0.0006, zt)]
    return finish(prism("magazine_base", poly, -0.0152, 0.0152), 0.0030, lambda m_, e: 0.7)


def build():
    poly_f = polymer("polymer_frame", stipple=True); poly = polymer("polymer")
    sl = steel("slide_nitride", (0.040, 0.042, 0.047), 0.36, 0.85)
    br = steel("barrel_steel", (0.20, 0.20, 0.205), 0.28, 1.0, lines=True)
    pin = steel("pin_steel", (0.10, 0.10, 0.105), 0.35, 1.0, wear=False)
    dark = L.principled("bore_dark", (0.01, 0.01, 0.01), rough=0.7)[0]
    white = paint_white()
    parts = {"frame": make_frame(), "slide": make_slide(), "barrel": make_barrel(), "trigger": make_trigger(),
             "slide_stop": make_slide_stop(), "magazine_base": make_magbase()}
    mats = {"frame": [poly_f, pin], "slide": [sl, white], "barrel": [br, dark], "trigger": [poly],
            "slide_stop": [sl], "magazine_base": [poly]}
    for nm, o in parts.items():
        o.data.materials.clear()
        for m in mats[nm]: o.data.materials.append(m)
    for p in parts["barrel"].data.polygons:   # 銃口の穴の中だけ暗く
        c = p.center
        if c.y > GK.Y_MUZZLE - 0.0145 and math.hypot(c.x, c.z - GK.BARREL_Z) < GK.BARREL_R * 0.56 and c.y < GK.Y_MUZZLE - 1e-4:
            p.material_index = 1
    root = bpy.data.objects.new("gun_root", None); bpy.context.scene.collection.objects.link(root)
    obs = {"gun_root": root}
    for nm in GK.PART_NAMES:                  # 原点=支点、親子(gun_kit.build_blend と同じ)
        o = parts[nm]; pv = Vector(GK.PIVOT[nm]); o.data.transform(Matrix.Translation(-pv)); o.location = pv; obs[nm] = o
    for nm in GK.PART_NAMES:
        o = obs[nm]; par = GK.PARENT[nm]
        o.parent = obs[par] if par else root; o.matrix_parent_inverse.identity()
        o.location = Vector(GK.PIVOT[nm]) - (Vector(GK.PIVOT[par]) if par else Vector()); o.rotation_mode = "XYZ"
    return obs


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    obs = build()
    objs = [obs[n] for n in GK.PART_NAMES]
    reports = [L.topo_report(o, hard=True) for o in objs]
    for r in reports: print("TOPO", json.dumps(r, ensure_ascii=False))
    GK.make_actions(bpy, obs)                      # 「発砲」「発砲(弾切れ)」(240fps)
    bpy.context.scene.frame_set(1); GK.apply_pose(obs, GK.gun_pose(None, 0, 6, 0.0))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend"))
    GK.export_glb(bpy, os.path.abspath(f"{outdir}/model.glb"))
    with open(f"{outdir}/topo.json", "w", encoding="utf-8") as f: json.dump(reports, f, ensure_ascii=False, indent=1)
    for o in objs:
        if o.animation_data:
            for t in list(o.animation_data.nla_tracks): o.animation_data.nla_tracks.remove(t)
    GK.apply_pose(obs, GK.gun_pose(None, 0, 6, 0.0))
    bpy.context.scene.render.fps = 24
    L.render_six(objs, outdir, samples, width)
    L.render_review(objs, outdir, samples, width, [("hero", (0.85, -0.35, 0.30)), ("side", (1.0, 0.0, 0.02))])
    bad = [r for r in reports if r["FAIL"]]
    if bad: print("TOPO FAIL", [(r["name"], r["FAIL"]) for r in bad]); sys.exit(1)
