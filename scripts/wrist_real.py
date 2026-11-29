"""
リアル調の腕時計(40mmステンレス、シースルーバック、ETA 2824-2型の自動巻きムーブメント)。
秒針が1秒8刻み→時計が回って裏を見せる→ローターが振れて切替車・角穴車が回る→裏蓋を外し、受けを順に持ち上げて分解→輪列を20倍速で回す。
使い方: blender --background --python wrist_real.py -- <start> <end> <outdir> [samples]
出典: リサーチ/2026-11-29_腕時計_3D資料_ETA2824分解図.md
1BU=1cm。時計ローカル: +Zが文字盤側、+Yが12時、+Xが3時(竜頭)。裏側(ムーブメント)は-Z。
"""
import bpy, bmesh, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[sys.argv.index("--python") + 1])))
from props_lib import *

F0, F1, OUT, SAMPLES = args()
FEND = 240
FPS = 24
S = reset()
WS = os.environ.get("GITHUB_WORKSPACE", os.getcwd())

# ---------- 素材 ----------
def nodes_of(m):
    nt = m.node_tree; return nt, next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")


def bump_from(m, build, strength=0.3, dist=0.002):
    """build(nt, coord_socket)->高さソケット。法線にバンプとして足す"""
    nt, b = nodes_of(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    h = build(nt, tc.outputs["Object"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength; bp.inputs["Distance"].default_value = dist
    nt.links.new(h, bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def M(nt, op, a, b=None, v=None):
    n = nt.nodes.new("ShaderNodeMath"); n.operation = op
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def xy(nt, coord):
    s = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(coord, s.inputs[0]); return s.outputs["X"], s.outputs["Y"]


def perlage(nt, coord, cell=0.12, k=55.0):
    """ペルラージュ(円い粒の重なり): セル内の中心からの距離の正弦"""
    x, y = xy(nt, coord)
    fx = M(nt, "SUBTRACT", M(nt, "FRACT", M(nt, "DIVIDE", x, cell)), 0.5)
    fy = M(nt, "SUBTRACT", M(nt, "FRACT", M(nt, "DIVIDE", y, cell)), 0.5)
    d = M(nt, "SQRT", M(nt, "ADD", M(nt, "MULTIPLY", fx, fx), M(nt, "MULTIPLY", fy, fy)))
    return M(nt, "SINE", M(nt, "MULTIPLY", d, k))


def cotes(nt, coord, period=0.22):
    """コート・ド・ジュネーブ(遠い中心からの弧の縞)"""
    x, y = xy(nt, coord)
    dx = M(nt, "ADD", x, 12.0)
    d = M(nt, "SQRT", M(nt, "ADD", M(nt, "MULTIPLY", dx, dx), M(nt, "MULTIPLY", y, y)))
    f = M(nt, "FRACT", M(nt, "DIVIDE", d, period))
    return M(nt, "SINE", M(nt, "MULTIPLY", f, PI))


def guilloche(nt, coord):
    """ギョーシェ(同心円×放射の大麦模様)"""
    x, y = xy(nt, coord)
    r = M(nt, "SQRT", M(nt, "ADD", M(nt, "MULTIPLY", x, x), M(nt, "MULTIPLY", y, y)))
    a = M(nt, "ARCTAN2", y, x)
    w = M(nt, "SINE", M(nt, "ADD", M(nt, "MULTIPLY", r, 40.0), M(nt, "MULTIPLY", M(nt, "SINE", M(nt, "MULTIPLY", a, 36.0)), 1.6)))
    return w


def aniso_radial(m, amount=0.7):
    nt, b = nodes_of(m)
    t = nt.nodes.new("ShaderNodeTangent"); t.direction_type = "RADIAL"; t.axis = "Z"
    for nm in ("Anisotropic", "Specular Anisotropic"):
        if nm in b.inputs: b.inputs[nm].default_value = amount
    nt.links.new(t.outputs[0], b.inputs["Tangent"])
    return m


GOLD = mat("gold18k", (1.0, 0.76, 0.42), metal=1.0, rough=0.16)
GOLD_ENG = bump_from(mat("gold_engraved", (1.0, 0.76, 0.42), metal=1.0, rough=0.2), guilloche, 0.35, 0.004)
GOLD_IN = mat("gold_inner", (0.98, 0.74, 0.42), metal=1.0, rough=0.3)
GILT = aniso_radial(mat("gilt_wheel", (1.0, 0.72, 0.38), metal=1.0, rough=0.28))
PLATE = bump_from(mat("plate_rhodium", (0.82, 0.82, 0.8), metal=1.0, rough=0.33), perlage, 0.25, 0.0015)
BRIDGE = bump_from(mat("bridge_cotes", (0.85, 0.85, 0.83), metal=1.0, rough=0.24), cotes, 0.35, 0.0015)
POLISH = mat("polished_nickel", (0.9, 0.9, 0.88), metal=1.0, rough=0.05)
STEEL = mat("polished_steel", (0.78, 0.79, 0.8), metal=1.0, rough=0.07)
SUNRAY = aniso_radial(mat("sunray_steel", (0.75, 0.76, 0.77), metal=1.0, rough=0.2), 0.9)
BLUE = mat("blued_steel", (0.04, 0.09, 0.42), metal=1.0, rough=0.13)
RUBY = mat("ruby", (0.75, 0.02, 0.06), rough=0.02, transmission=1.0)
nodes_of(RUBY)[1].inputs["IOR"].default_value = 1.76
ENAMEL = mat("enamel", (0.92, 0.9, 0.85), rough=0.08)
INK = mat("ink", (0.015, 0.015, 0.02), rough=0.35)
RED = mat("red_ink", (0.55, 0.03, 0.03), rough=0.35)
GLASS = mat("crystal", (1, 1, 1), rough=0.0, transmission=1.0)
SLOT = mat("slot", (0.0, 0.0, 0.0), rough=0.6)
def _vor(nt, c):
    n = nt.nodes.new("ShaderNodeTexVoronoi"); n.inputs["Scale"].default_value = 9.0
    nt.links.new(c, n.inputs["Vector"]); return n.outputs["Distance"]
LEATHER = bump_from(mat("leather", (0.06, 0.035, 0.022), rough=0.6), _vor, 0.25, 0.01)
WOOD = mat("walnut", (0.17, 0.08, 0.035), rough=0.25, wood=True)

SERIF = None
for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "C:/Windows/Fonts/times.ttf"):
    if os.path.exists(p): SERIF = bpy.data.fonts.load(p); break

# ---------- 便利関数(時計ローカル) ----------
R = 2.5  # ケース半径(50mm)
W = empty("watch", (0, 0, 3.4), rot=(PI / 2, 0, 0))  # ローカル+Y=上、+Z=カメラ(-Y)側


PAR = [W]  # 補助関数の既定の親(ムーブメント部ではMV)


def capsule(p1, p2, w, n=10):
    (x1, y1), (x2, y2) = p1, p2
    a = math.atan2(y2 - y1, x2 - x1); r = w / 2; pts = []
    for i in range(n + 1):
        t = a + PI / 2 + PI * i / n; pts.append((x2 + r * math.cos(t - PI), y2 + r * math.sin(t - PI)))
    for i in range(n + 1):
        t = a + PI / 2 + PI * i / n; pts.append((x1 + r * math.cos(t), y1 + r * math.sin(t)))
    return pts


def disc_pts(c, r, n=40):
    return [(c[0] + r * math.cos(2 * PI * i / n), c[1] + r * math.sin(2 * PI * i / n)) for i in range(n)]


def plate_shape(name, shapes, z, thick, m, edge=POLISH, parent=None):
    """2D形状(点列)の集まりを押し出して重ね、面取りは磨きの素材にする(受けの形)"""
    objs = []
    for i, pts in enumerate(shapes):
        o = poly(f"{name}_{i}", pts, thick * (1 + 0.03 * i), m, parent or PAR[0], loc=(0, 0, z))  # 重なる面を同じ高さにしない(黒いムラ防止)
        o.data.materials.append(edge)
        bv = o.modifiers.new("bv", "BEVEL"); bv.width = 0.012; bv.segments = 2; bv.material = 1
        bv.limit_method = "ANGLE"
        objs.append(o)
    return objs


def screw(c, z, r=0.055, parent=None, blued=True, ang=0.3):
    s = empty("screw", (c[0], c[1], z), parent or PAR[0], rot=(0, 0, ang))
    sphere(r, (0, 0, 0), BLUE if blued else STEEL, s, scale=(1, 1, 0.45))
    box(r * 2.1, r * 0.28, r * 0.5, (0, 0, -r * 0.35), SLOT, s, bevel=0)  # 溝(裏側=-Zへ向いた頭)
    return s


def jewel(c, z, r=0.075, screws=True):
    """石(ルビー)とゴールドシャトン(受けの上、-Z向き)"""
    cyl(r, 0.025, (c[0], c[1], z), GOLD, PAR[0], v=32)
    sphere(r * 0.45, (c[0], c[1], z - 0.012), RUBY, PAR[0], scale=(1, 1, 0.35))
    if screws:
        for a in (0.6, 0.6 + PI):
            screw((c[0] + r * 1.55 * math.cos(a), c[1] + r * 1.55 * math.sin(a)), z - 0.005, r=0.032, ang=a)


def toothed(name, teeth, r, thick, m, inner=None, club=False, z=0.0, parent=None):
    """XY平面の歯車(Z方向に厚み)。inner>0なら輪(リム)だけ。歯0番が+X(回転0)"""
    bm = bmesh.new(); h = 2 * r / teeth; outer = []
    for k in range(teeth):
        a = 2 * PI * k / teeth; s = PI / teeth
        if club:  # ガンギ車のクラブ歯: 片側が長い斜面
            prof = ((-s * 0.9, r - h * 1.6), (-s * 0.1, r + h * 0.4), (s * 0.35, r + h * 0.4), (s * 0.5, r - h * 0.2), (s * 0.9, r - h * 1.6))
        else:
            prof = ((-s * 0.55, r - h * 0.65), (-s * 0.3, r + h * 0.45), (s * 0.3, r + h * 0.45), (s * 0.55, r - h * 0.65))
        for da, rr in prof:
            outer.append(bm.verts.new((rr * math.cos(a + da), rr * math.sin(a + da), -thick / 2)))
    if inner:
        n = len(outer)
        inn = [bm.verts.new((inner * math.cos(2 * PI * i / n + 0.0001), inner * math.sin(2 * PI * i / n + 0.0001), -thick / 2)) for i in range(n)]
        for i in range(n):
            bm.faces.new((outer[i], outer[(i + 1) % n], inn[(i + 1) % n], inn[i]))
    else:
        bm.faces.new(outer)
    ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    bmesh.ops.translate(bm, vec=(0, 0, thick), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o); o.location = (0, 0, z)
    o.data.materials.append(m)
    if parent: o.parent = parent
    return o


def wheel(name, c, z, teeth, r, thick=0.025, spokes=4, m=GILT, pinion=None, pin_z=None, arbor=(None, None)):
    """回る部品の親(空)を返す。リム+スポーク+ハブ(+カナ)+真(ほぞ)"""
    e = empty(name, (c[0], c[1], z), PAR[0])
    rim_in = r * 0.78
    toothed(name + "_rim", teeth, r, thick, m, inner=rim_in, parent=e)
    for k in range(spokes):  # スポークは少し薄く(面の重なりを避ける)
        a = 2 * PI * k / spokes + 0.3
        b = box(rim_in * 1.0, 0.06 * r / 0.5 + 0.02, thick * 0.8, (rim_in * 0.5 * math.cos(a), rim_in * 0.5 * math.sin(a), 0), m, e, bevel=0)
        b.rotation_euler.z = a
    cyl(r * 0.16 + 0.02, thick * 1.3, (0, 0, 0), m, e, v=24)
    if pinion:
        pt, pr = pinion
        toothed(name + "_pinion", pt, pr, 0.04, STEEL, z=(pin_z - z), parent=e)
    if arbor[0] is not None:
        a0, a1 = arbor
        cyl(0.018, abs(a1 - a0), (0, 0, (a0 + a1) / 2 - z), STEEL, e, v=12)
    return e


# ---------- 共通の小物 ----------
def txt(s, size, loc, rot_z, m, font=SERIF, parent=None, extrude=0.002):
    t = bpy.data.curves.new("t", "FONT"); t.body = s; t.size = size; t.align_x = "CENTER"; t.align_y = "CENTER"
    if font: t.font = font
    t.extrude = extrude
    o = bpy.data.objects.new("t", t); S.collection.objects.link(o)
    o.data.materials.append(m); o.parent = parent or PAR[0]; o.location = loc; o.rotation_euler = (0, 0, rot_z)
    return o


def annulus(name, r_in, r_out, thick, m, parent, z, n=128):
    bm = bmesh.new(); o_ = [bm.verts.new((r_out * math.cos(2 * PI * i / n), r_out * math.sin(2 * PI * i / n), -thick / 2)) for i in range(n)]
    i_ = [bm.verts.new((r_in * math.cos(2 * PI * i / n), r_in * math.sin(2 * PI * i / n), -thick / 2)) for i in range(n)]
    for i in range(n): bm.faces.new((o_[i], o_[(i + 1) % n], i_[(i + 1) % n], i_[i]))
    ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    bmesh.ops.translate(bm, vec=(0, 0, thick), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o); o.location = (0, 0, z)
    return fin(o, m, parent)


def arc(r, a0, a1, n=24):
    return [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# ---------- 素材(腕時計) ----------
CASE = mat("case_316L", (0.8, 0.8, 0.81), metal=1.0, rough=0.1)
BRUSH = aniso_radial(mat("case_brushed", (0.78, 0.78, 0.79), metal=1.0, rough=0.28), 0.6)
DIAL = aniso_radial(mat("dial_blue_sunray", (0.02, 0.07, 0.25), metal=0.7, rough=0.22), 0.85)
LUME = mat("lume", (0.85, 0.9, 0.8), rough=0.5)
WHITE = mat("date_white", (0.92, 0.92, 0.9), rough=0.4)
SAPPHIRE = mat("sapphire", (1, 1, 1), rough=0.0, alpha=0.06)  # 屈折させない薄いガラス(屈折だと光源が文字盤越しに四角く映った)
nodes_of(SAPPHIRE)[1].inputs["IOR"].default_value = 1.77
if "Specular IOR Level" in nodes_of(SAPPHIRE)[1].inputs: nodes_of(SAPPHIRE)[1].inputs["Specular IOR Level"].default_value = 0.15  # 反射防止コート
STRAP = bump_from(mat("strap_leather", (0.12, 0.06, 0.03), rough=0.55), _vor, 0.3, 0.008)
THREAD = mat("stitch", (0.75, 0.68, 0.55), rough=0.7)
TUNG = bump_from(mat("rotor_cotes", (0.82, 0.82, 0.8), metal=1.0, rough=0.22), lambda nt, c: cotes(nt, c, 0.16), 0.35, 0.0012)
BACKDROP = mat("backdrop", (0.06, 0.065, 0.075), rough=0.6)

# ---------- 台(浮いた製品撮影) ----------
for _o in (box(80, 60, 1, (0, 6, -0.5), BACKDROP, bevel=0), box(80, 1, 40, (0, 22, 20), BACKDROP, bevel=0)):
    _o.visible_glossy = False  # 床が風防・文字盤に四角く映り込むのを防ぐ
TT = empty("turntable", (0, 0, 4.0))  # Z軸で回して裏を見せる
W.parent = TT; W.location = (0, 0, 0)

R = 2.0  # ケース半径(40mm)
PAR[0] = W
# ---------- ケース ----------
annulus("case_mid", 1.62, R, 1.0, BRUSH, W, 0.0)
torus(R - 0.04, 0.06, (0, 0, 0.5), CASE, W, seg=128)
torus(R - 0.04, 0.06, (0, 0, -0.5), CASE, W, seg=128)
annulus("bezel", 1.66, R - 0.02, 0.16, CASE, W, 0.6)
torus(1.68, 0.05, (0, 0, 0.66), CASE, W, seg=128)
for sx in (-1, 1):  # ラグ(12時・6時に2本ずつ)
    for sy in (-1, 1):
        lug = poly("lug", [(-0.22, 0), (0.22, 0), (0.18, 0.95), (-0.18, 0.95)], 0.55, CASE, W, loc=(sx * 1.08, sy * 1.6, -0.05))
        lug.rotation_euler.z = 0 if sy > 0 else PI
        bv = lug.modifiers.new("bv", "BEVEL"); bv.width = 0.08; bv.segments = 3
cyl(0.2, 0.3, (R + 0.12, 0, 0), CASE, W, axis="X", v=32)  # 竜頭のパイプ
crown = empty("crown", (R + 0.42, 0, 0), W)
cyl(0.33, 0.32, (0, 0, 0), CASE, crown, axis="X", v=48)
for k in range(28):
    a = 2 * PI * k / 28
    box(0.3, 0.045, 0.05, (0, 0.335 * math.cos(a), 0.335 * math.sin(a)), CASE, crown, bevel=0, rot=(a, 0, 0))
cyl(0.22, 0.02, (0.17, 0, 0), BRUSH, crown, axis="X", v=32)
# 風防(サファイア、平ら+縁の面取り)
cyl(1.66, 0.14, (0, 0, 0.66), SAPPHIRE, W, v=128)

# ベルト: ラグから外へ出て、後ろへ曲がる(C字)。断面は長方形
def strap(sign):
    bm = bmesh.new(); prof = []
    wv, th, Rb = 1.0, 0.32, 1.1
    path = []
    for i in range(25):
        a = math.radians(80) * i / 24
        path.append(((1.6 + 0.95) + Rb * math.sin(a), -Rb * (1 - math.cos(a)), a))
    for j in range(1, 9):
        a = math.radians(80); y0, z0, _ = path[24]
        path.append((y0 + 0.35 * j * math.cos(a), z0 - 0.35 * j * math.sin(a), a))
    rings = []
    for k, (y, z, a) in enumerate(path):
        w = wv * (1 - 0.12 * k / len(path))
        ny, nz = -math.sin(a), -math.cos(a)  # 厚み方向
        ring = [bm.verts.new((x, sign * (y + ny * t), z + nz * t - 0.05)) for x, t in ((-w, 0), (w, 0), (w, th), (-w, th))]
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(4):
            bm.faces.new((r0[i], r0[(i + 1) % 4], r1[(i + 1) % 4], r1[i]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("strap"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("strap", me); S.collection.objects.link(o); o.parent = W
    fin(o, STRAP, W, smooth=True)
    sub = o.modifiers.new("sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 2
    for k in range(2, len(path) - 1, 1):  # ステッチ
        y, z, a = path[k]
        for x in (-0.85, 0.85):
            box(0.03, 0.12, 0.03, (x, sign * (y - math.sin(a) * 0.33), z - math.cos(a) * 0.33 - 0.05), THREAD, W, bevel=0, rot=(-sign * a, 0, 0))
    cyl(0.07, 2.1, (0, sign * 2.5, -0.05), CASE, W, axis="X", v=16)  # バネ棒
strap(1); strap(-1)

# ---------- 文字盤 ----------
cyl(1.62, 0.03, (0, 0, 0.47), DIAL, W, v=128)
for h in range(12):
    a = PI / 2 - h * PI / 6
    if h == 3: continue  # 3時は日付窓
    L = 0.36 if h in (0, 6, 9) else 0.26; wd = 0.09 if h == 0 else 0.06
    for dx in ((-0.06, 0.06) if h == 0 else (0,)):
        e = empty("idx", (1.3 * math.cos(a) + dx * math.cos(a - PI / 2), 1.3 * math.sin(a) + dx * math.sin(a - PI / 2), 0.5), W, rot=(0, 0, a))
        box(L, wd, 0.04, (0, 0, 0), CASE, e, bevel=0.012)
        box(L * 0.7, wd * 0.45, 0.01, (0, 0, 0.022), LUME, e, bevel=0)
for m_ in range(60):
    if m_ % 5 == 0: continue
    a = PI / 2 - m_ * PI / 30
    box(0.06, 0.012, 0.004, (1.53 * math.cos(a), 1.53 * math.sin(a), 0.487), WHITE, W, bevel=0, rot=(0, 0, a))
# 日付窓(3時): 白い日車が窓から見える
box(0.36, 0.26, 0.02, (1.18, 0, 0.475), WHITE, W, bevel=0.01)
txt("29", 0.17, (1.18, 0, 0.488), 0, INK, font=None, parent=W)
for x, yy in ((1.18, 0.14), (1.18, -0.14)):
    box(0.4, 0.02, 0.03, (x, yy, 0.49), CASE, W, bevel=0)
for xx in (0.97, 1.39):
    box(0.02, 0.3, 0.03, (xx, 0, 0.49), CASE, W, bevel=0)
txt("AUTOMATIC", 0.11, (0, -0.55, 0.488), 0, WHITE, font=None, parent=W)
txt("25 JEWELS", 0.07, (0, -0.73, 0.488), 0, WHITE, font=None, parent=W)


def baton(name, length, width, z):
    piv = empty(name, (0, 0, z), W)
    poly(name + "_m", [(-width / 2, -0.15), (width / 2, -0.15), (width * 0.35, length), (0, length + 0.08), (-width * 0.35, length)], 0.015, CASE, piv)
    poly(name + "_l", [(-width * 0.25, 0.2), (width * 0.25, 0.2), (width * 0.17, length - 0.05), (-width * 0.17, length - 0.05)], 0.008, LUME, piv, loc=(0, 0, 0.012))
    cyl(width * 0.6, 0.02, (0, 0, 0), CASE, piv, v=24)
    return piv
H_HOUR = baton("hour", 0.85, 0.12, 0.52)
H_MIN = baton("minute", 1.3, 0.09, 0.545)
H_SEC = empty("second", (0, 0, 0.57), W)
poly("sec_m", [(-0.01, -0.35), (0.01, -0.35), (0.006, 1.45), (-0.006, 1.45)], 0.008, RED, H_SEC)
cyl(0.06, 0.012, (0, -0.3, 0), RED, H_SEC, v=24)
cyl(0.035, 0.03, (0, 0, 0.005), CASE, H_SEC, v=16)

# ---------- 裏蓋(シースルー: ねじ込みの輪+サファイア) ----------
back = empty("caseback", (0, 0, -0.5), W)
annulus("back_ring", 1.25, R - 0.05, 0.14, BRUSH, back, -0.07)
for k in range(6):  # 開閉用の切り欠き
    a = 2 * PI * k / 6
    box(0.18, 0.1, 0.06, (1.86 * math.cos(a), 1.86 * math.sin(a), -0.15), SLOT, back, bevel=0, rot=(0, 0, a))
cyl(1.27, 0.08, (0, 0, -0.06), SAPPHIRE, back, v=128)
txt("STAINLESS STEEL  WATER RESISTANT 10 BAR", 0.07, (0, -1.55, -0.145), 0, INK, font=None, parent=back).rotation_euler = (0, PI, 0)

# ---------- ムーブメント(ETA 2824-2型 自動巻き、直径25.6mm) ----------
# 手本: ETA 2824-2 技術資料の立体分解図(リサーチ/2026-11-29_腕時計_3D資料_ETA2824分解図.md)
MV = empty("movement", (0, 0, 0.18), W)
PAR[0] = MV
RM = 1.28
annulus("mov_ring", RM, 1.62, 0.12, BRUSH, W, 0.3)  # 胴とムーブメントの間のリング
cyl(RM, 0.1, (0, 0, 0.12), PLATE, MV, v=128)  # 地板(裏側の面がz=0.07)
def rr(t, m): return m * t / 2
mF, mT, mI, mA = 0.006, 0.007, 0.009, 0.012
C = (0.0, 0.0)  # 秒車(4番車、センターセコンド)
dFE = rr(112, mF) + rr(7, mF)
E = (dFE * math.cos(math.radians(70)), dFE * math.sin(math.radians(70)))
u = (math.cos(math.radians(100)), math.sin(math.radians(100)))
P = (E[0] + 0.17 * u[0], E[1] + 0.17 * u[1])
B = (E[0] + 0.45 * u[0], E[1] + 0.45 * u[1])
dTF = rr(75, mT) + rr(10, mT)
T = (dTF * math.cos(math.radians(200)), dTF * math.sin(math.radians(200)))
dIT = rr(80, mI) + rr(10, mI)
I = (T[0] + dIT * math.cos(math.radians(230)), T[1] + dIT * math.sin(math.radians(230)))  # 中間車(2番相当)
dAI = rr(84, mA) + rr(12, mA)
A = (I[0] + dAI * math.cos(math.radians(330)), I[1] + dAI * math.sin(math.radians(330)))  # 香箱
BAL_R = 0.44
for p, r in ((A, rr(84, mA)), (I, rr(80, mI)), (B, BAL_R + 0.03)):
    assert math.hypot(*p) + r < RM, (p, r)

tr = Train("E")
ZW = {"A": 0.0, "I": -0.0, "T": -0.03, "F": -0.06, "E": -0.09}
def wheel2(name, c, z, teeth, r, pin, pin_z, m=GILT, spokes=4):
    e = wheel(name, c, z, teeth, r, thick=0.02, spokes=spokes, m=m, pinion=pin, pin_z=pin_z, arbor=(0.05, -0.2))
    tr.add(name, e, teeth, c); return e
barrel = empty("barrel", (*A, -0.02), MV)
cyl(rr(84, mA) * 0.94, 0.13, (0, 0, 0), GILT, barrel, v=96)
toothed("barrel_teeth", 84, rr(84, mA), 0.025, GILT, inner=rr(84, mA) * 0.9, z=0.05, parent=barrel)
cyl(0.09, 0.17, (0, 0, -0.02), STEEL, barrel, v=24)
tr.add("A", barrel, 84, A)
wheel2("I", I, -0.03, 80, rr(80, mI), (12, rr(12, mA)), 0.03)
tr.add("Ip", tr.g["I"][0], 12, I)
wheel2("T", T, -0.06, 75, rr(75, mT), (10, rr(10, mI)), -0.03)
tr.add("Tp", tr.g["T"][0], 10, T)
wheel2("F", C, -0.09, 112, rr(112, mF), (10, rr(10, mT)), -0.06, spokes=4)
tr.add("Fp", tr.g["F"][0], 10, C)
esc = empty("E", (*E, -0.115), MV)
toothed("escape_wheel", 15, 0.17, 0.016, STEEL, inner=0.125, club=True, parent=esc)
for k in range(5):
    a = 2 * PI * k / 5
    box(0.13, 0.018, 0.012, (0.065 * math.cos(a), 0.065 * math.sin(a), 0), STEEL, esc, bevel=0, rot=(0, 0, a))
toothed("escape_pinion", 7, rr(7, mF), 0.03, STEEL, z=0.03, parent=esc)
cyl(0.012, 0.2, (0, 0, 0), STEEL, esc, v=12)
tr.add("E", esc, 7, E)
tr.mesh("E", "F"); tr.same_axis("F", "Fp"); tr.mesh("Fp", "T"); tr.same_axis("T", "Tp")
tr.mesh("Tp", "I"); tr.same_axis("I", "Ip"); tr.mesh("Ip", "A")

# アンクル
G_pf = empty("G_pallet_fork", (0, 0, 0), MV)
ang_PB = math.atan2(B[1] - P[1], B[0] - P[0])
pallet = empty("pallet", (*P, -0.125), G_pf, rot=(0, 0, ang_PB - PI / 2))
L_fork = math.dist(P, B) - 0.08
poly("fork", [(-0.016, 0), (0.016, 0), (0.016, L_fork - 0.04), (0.04, L_fork), (0.024, L_fork + 0.013), (0.008, L_fork - 0.02),
              (-0.008, L_fork - 0.02), (-0.024, L_fork + 0.013), (-0.04, L_fork), (-0.016, L_fork - 0.04)], 0.012, STEEL, pallet)
poly("anchor", [(-0.15, -0.05), (-0.115, -0.085), (0, -0.02), (0.115, -0.085), (0.15, -0.05), (0.025, 0.02), (-0.025, 0.02)], 0.012, STEEL, pallet)
for sx in (-0.12, 0.12):
    box(0.022, 0.06, 0.014, (sx, -0.07, 0), RUBY, pallet, bevel=0.002, rot=(0, 0, 0.8 if sx < 0 else -0.8))
cyl(0.02, 0.02, (0, 0, 0), STEEL, pallet, v=16)

# ---------- 受け ----------
ZB, TB = -0.16, 0.04
def engrave(s, size, c, rot, parent, z):
    t = txt(s, size, (c[0], c[1], z), 0, GOLD, font=None, parent=parent, extrude=0.001)
    t.rotation_euler = (0, PI, rot); return t

G_bb = empty("G_barrel_bridge", (0, 0, 0), MV); PAR[0] = G_bb  # 香箱受け(分解図16)
BBp = arc(RM - 0.03, 195, 335) + [(0.35, -0.45), (-0.2, -0.32), (-0.75, -0.05)]
plate_shape("barrel_bridge", [BBp], ZB, TB, BRIDGE)
jewel(I, ZB - TB / 2 - 0.008, r=0.045, screws=False)
for p in ((-1.0, -0.45), (0.85, -0.75), (-0.15, -1.1)):
    screw(p, ZB - TB / 2 - 0.008, r=0.05, ang=hash(p) % 7)
engrave("25 JEWELS  SWISS", 0.075, (0.15, -1.05), 0.1, G_bb, ZB - TB / 2 - 0.003)
ZR = ZB - TB - 0.015
ratchet = empty("ratchet", (*A, ZR), G_bb)  # 角穴車(分解図20)
toothed("ratchet_t", 60, 0.38, 0.03, SUNRAY, parent=ratchet)
sphere(0.08, (0, 0, -0.015), BLUE, ratchet, scale=(1, 1, 0.4))
box(0.16, 0.02, 0.015, (0, 0, -0.045), SLOT, ratchet, bevel=0)
K = (A[0] + 0.53 * math.cos(math.radians(40)), A[1] + 0.53 * math.sin(math.radians(40)))  # 丸穴車(分解図19)
crownw = empty("crown_wheel", (*K, ZR), G_bb)
toothed("crown_t", 26, 0.15, 0.03, SUNRAY, parent=crownw)
sphere(0.05, (0, 0, -0.012), BLUE, crownw, scale=(1, 1, 0.4))

G_tb = empty("G_train_bridge", (0, 0, 0), MV); PAR[0] = G_tb  # 輪列受け(分解図13): 3本腕
tfoot1, tfoot2 = (-0.85, 0.35), (0.45, -0.1)
plate_shape("train_bridge", [capsule(tfoot1, T, 0.2), capsule(T, C, 0.2), capsule(C, E, 0.17), capsule(C, tfoot2, 0.2),
                             disc_pts(C, 0.13), disc_pts(T, 0.12)], ZB, TB, BRIDGE)
for p in (T, C, E):
    jewel(p, ZB - TB / 2 - 0.008, r=0.045, screws=False)
for p in (tfoot1, tfoot2):
    screw(p, ZB - TB / 2 - 0.008, r=0.05)
engrave("TWENTY-FIVE", 0.06, (-0.55, 0.18), 0.35, G_tb, ZB - TB / 2 - 0.003)

G_pb = empty("G_pallet_bridge", (0, 0, 0), MV); PAR[0] = G_pb  # アンクル受け(分解図22)
pfoot = (-0.4, 0.42)
plate_shape("pallet_bridge", [capsule(pfoot, P, 0.13), disc_pts(P, 0.08)], -0.14, 0.012, BRIDGE)
jewel(P, -0.146 - 0.008, r=0.035, screws=False)
screw(pfoot, -0.152, r=0.04)

G_bc = empty("G_balance", (0, 0, 0), MV); PAR[0] = G_bc  # テンプ受け(分解図24)とテンプ(23)
foot = (-0.62, 0.95)
plate_shape("balance_cock", [disc_pts(foot, 0.22, 40), capsule(foot, B, 0.24), disc_pts(B, 0.17, 48)], -0.27, 0.04, BRIDGE)
cyl(0.2, 0.22, (*foot, -0.14), BRIDGE, G_bc, v=40)
screw(foot, -0.3, r=0.06)
cyl(0.065, 0.016, (*B, -0.297), GOLD, G_bc, v=32)  # インカブロック
sphere(0.025, (*B, -0.305), RUBY, G_bc, scale=(1, 1, 0.4))
lyre = empty("lyre", (*B, -0.307), G_bc)
torus(0.05, 0.004, (0, 0, 0), STEEL, lyre, seg=32)
for a in (0.0, 2.1, 4.2):
    box(0.035, 0.009, 0.004, (0.06 * math.cos(a), 0.06 * math.sin(a), 0), STEEL, lyre, bevel=0, rot=(0, 0, a))
reg_a = math.atan2(foot[1] - B[1], foot[0] - B[0]) + 0.3
reg = empty("regulator", (*B, -0.293), G_bc, rot=(0, 0, reg_a))
poly("reg_arm", [(0, -0.02), (0.5, -0.008), (0.54, 0), (0.5, 0.008), (0, 0.02)], 0.008, STEEL, reg)
cyl(0.08, 0.008, (0, 0, 0), STEEL, reg, v=32)
bal = empty("balance", (*B, -0.2), G_bc)
toothed("bal_rim", 120, BAL_R, 0.035, GOLD, inner=BAL_R - 0.045, parent=bal)
for k in range(3):
    a = 2 * PI * k / 3
    box(BAL_R - 0.02, 0.035, 0.022, ((BAL_R - 0.02) / 2 * math.cos(a), (BAL_R - 0.02) / 2 * math.sin(a), 0), GOLD, bal, bevel=0, rot=(0, 0, a))
cyl(0.035, 0.035, (0, 0, 0), STEEL, bal, v=16)
cyl(0.012, 0.26, (0, 0, -0.02), STEEL, bal, v=12)
roller_phase = math.atan2(P[1] - B[1], P[0] - B[0])
cyl(0.07, 0.012, (0, 0, 0.06), STEEL, bal, v=32)
cyl(0.008, 0.035, (0.055 * math.cos(roller_phase), 0.055 * math.sin(roller_phase), 0.07), RUBY, bal, v=10)
HS_A = math.radians(270)
cv = bpy.data.curves.new("hairspring", "CURVE"); cv.dimensions = "3D"; cv.bevel_depth = 0.0025; cv.bevel_resolution = 2
sp = cv.splines.new("POLY"); NH = 380; TURNS = 12; R0, R1 = 0.05, 0.3
sp.points.add(NH - 1)
def hs_pt(i, phi):
    s = i / (NH - 1); a = 2 * PI * TURNS * s; rad = R0 + (R1 - R0) * s
    k = 1 - s
    rad *= 1 - 0.035 * (phi / HS_A) * k * (1 - k) * 4
    return (rad * math.cos(a + phi * k + roller_phase), rad * math.sin(a + phi * k + roller_phase), 0, 1)
for i in range(NH): sp.points[i].co = hs_pt(i, 0)
hair = bpy.data.objects.new("hairspring", cv); S.collection.objects.link(hair)
hair.parent = G_bc; hair.location = (*B, -0.235); hair.data.materials.append(BLUE)
hair.shape_key_add(name="Basis")
kp = hair.shape_key_add(name="wind"); kp.slider_min = -1.0; kp.slider_max = 1.0
for i in range(NH): kp.data[i].co = hs_pt(i, HS_A)[:3]
cyl(0.025, 0.03, (*B, -0.235), STEEL, G_bc, v=16)
end = hs_pt(NH - 1, 0)
cyl(0.022, 0.06, (B[0] + end[0], B[1] + end[1], -0.25), STEEL, G_bc, v=12)

# 自動巻き機構(分解図25〜30): 枠の上に切替車2枚・減速車・角穴伝え車。ローターの歯車が切替車を回す
G_auto = empty("G_auto", (0, 0, 0), MV); PAR[0] = G_auto
ZA = -0.36
AUTOp = arc(RM - 0.03, -48, 12) + [(0.42, 0.2), (0.3, -0.25), (0.42, -0.9)]
plate_shape("auto_frame", [AUTOp], ZA, 0.05, BRIDGE)
RV1 = (0.36 * math.cos(math.radians(15)), 0.36 * math.sin(math.radians(15)))
RV2 = (RV1[0] + 0.27 * math.cos(math.radians(-40)), RV1[1] + 0.27 * math.sin(math.radians(-40)))
RD = (RV2[0] + 0.05, RV2[1] - 0.3)
DRV = (A[0] + 0.5 * math.cos(math.radians(12)), A[1] + 0.5 * math.sin(math.radians(12)))
auto_wheels = []
for name, c, t, r, m in (("rev1", RV1, 26, 0.13, STEEL), ("rev2", RV2, 26, 0.13, STEEL), ("reduction", RD, 36, 0.17, GILT), ("ratchet_drive", DRV, 24, 0.12, GILT)):
    e = empty(name, (*c, ZA + 0.06), G_auto)
    toothed(name + "_t", t, r, 0.02, m, parent=e)
    cyl(r * 0.35, 0.03, (0, 0, 0), m, e, v=24)
    for k in range(4):
        a = 2 * PI * k / 4
        cyl(r * 0.12, 0.024, (r * 0.6 * math.cos(a), r * 0.6 * math.sin(a), 0), SLOT, e, v=12)
    auto_wheels.append(e)
for p in (RV1, RV2, RD):
    jewel(p, ZA - 0.033, r=0.04, screws=False)
for p in ((1.05, -0.4), (0.55, 0.05), (0.6, -0.95)):
    screw(p, ZA - 0.033, r=0.05)

# ローター(分解図31): 半円の錘、中心にボールベアリング(歯付き)
G_rotor = empty("G_rotor", (0, 0, 0), MV); PAR[0] = G_rotor
rotor = empty("rotor", (0, 0, -0.45), G_rotor)
plate_shape("rotor_plate", [[(0.3 * math.cos(a), 0.3 * math.sin(a)) for a in [PI * i / 40 for i in range(41)]][::-1] + arc(1.22, 0, 180, 60)], 0, 0.04, TUNG, parent=rotor)
annulus("rotor_rim", 1.02, 1.22, 0.09, TUNG, rotor, -0.02)
rim_cut = rotor.children[-1]
bm = bmesh.new(); bm.from_mesh(rim_cut.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < 0.01], context="VERTS"); bm.to_mesh(rim_cut.data); bm.free()
toothed("rotor_gear", 30, 0.22, 0.02, STEEL, parent=rotor, z=0.15)
cyl(0.1, 0.16, (0, 0, 0.08), STEEL, rotor, v=32)
cyl(0.2, 0.08, (0, 0, 0), STEEL, rotor, v=48)
for k in range(10):  # ベアリングの玉
    a = 2 * PI * k / 10
    sphere(0.028, (0.15 * math.cos(a), 0.15 * math.sin(a), -0.03), STEEL, rotor)
sphere(0.06, (0, 0, -0.04), BLUE, rotor, scale=(1, 1, 0.4))
engrave("AUTOMATIC", 0.14, (0, 0.72), 0, rotor, -0.022).rotation_euler = (0, PI, 0)
PAR[0] = MV

# ---------- 動き ----------
BPS = 8.0  # 振動/秒(28,800/時)
F_FAST0, F_FAST1, FAST = 172, 196, 20.0  # 分解後は20倍速
speed = [1.0 + (FAST - 1.0) * seg(f, F_FAST0, F_FAST1) for f in range(FEND + 2)]
TAU = [0.0] * (FEND + 2)
for f in range(2, FEND + 2): TAU[f] = TAU[f - 1] + speed[f] / FPS
def bal_angle(f): return HS_A * math.sin(2 * PI * (BPS / 2) * (f - 1) / FPS)  # テンプは実時間(早回しで縞にならないよう)
def esc_angle(f):
    x = TAU[f] * BPS; k = math.floor(x + 0.5); fr = x + 0.5 - k
    return math.radians(12) * (k + min(1.0, max(0.0, (fr - 0.5) / 0.08 + 0.5)))
def pallet_angle(f):
    b = bal_angle(f); return math.radians(8) * max(-1.0, min(1.0, b / math.radians(30)))
def rotor_angle(f):  # 腕の動きでローターが振れる(途中から大きく回る)
    t = (f - 1) / FPS
    return 0.6 * math.sin(2 * PI * t / 2.2) + 2.4 * seg(f, 90, 130) + 1.2 * math.sin(2 * PI * t / 3.1) * seg(f, 120, 160)
def turn(f): return PI * seg(f, 64, 112)
def back_unscrew(f): return -math.radians(40) * seg(f, 140, 156)
def back_lift(f): return -4.2 * seg(f, 152, 172)
LIFTS = [(G_rotor, 160, 182, -2.6), (G_auto, 163, 186, -2.0), (G_bc, 166, 190, -1.5), (G_tb, 169, 192, -1.0), (G_pf, 170, 192, -0.55), (G_pb, 170, 193, -0.8), (G_bb, 172, 196, -0.4)]

T0 = (10 * 3600 + 9 * 60 + 20)
racc = 0.0; prev = rotor_angle(1)
for f in range(1, FEND + 1):
    th = esc_angle(f)
    for n in ("A", "I", "T", "F", "E"):
        o = tr.g[n][0]; o.rotation_euler.z = tr.angle(n, th); key_rot(o, f, 2)
    sec = T0 + TAU[f]
    H_SEC.rotation_euler.z = (tr.angle("F", th) - tr.angle("F", 0)) - 2 * PI * (T0 % 60) / 60; key_rot(H_SEC, f, 2)
    H_MIN.rotation_euler.z = -2 * PI * (sec % 3600) / 3600; key_rot(H_MIN, f, 2)
    H_HOUR.rotation_euler.z = -2 * PI * (sec % 43200) / 43200; key_rot(H_HOUR, f, 2)
    b = bal_angle(f)
    bal.rotation_euler.z = b; key_rot(bal, f, 2)
    kp.value = b / HS_A; kp.keyframe_insert("value", frame=f)
    pallet.rotation_euler.z = ang_PB - PI / 2 + pallet_angle(f); key_rot(pallet, f, 2)
    ra = rotor_angle(f); racc += abs(ra - prev); prev = ra  # 切替車でどちら向きでも巻き上げる
    rotor.rotation_euler.z = ra; key_rot(rotor, f, 2)
    auto_wheels[0].rotation_euler.z = -ra * 30 / 26; key_rot(auto_wheels[0], f, 2)
    auto_wheels[1].rotation_euler.z = ra * 30 / 26; key_rot(auto_wheels[1], f, 2)
    auto_wheels[2].rotation_euler.z = -racc * 0.5; key_rot(auto_wheels[2], f, 2)
    auto_wheels[3].rotation_euler.z = racc * 0.25; key_rot(auto_wheels[3], f, 2)
    ratchet.rotation_euler.z = -racc * 0.25 * 24 / 60; key_rot(ratchet, f, 2)
    TT.rotation_euler.z = turn(f); key_rot(TT, f, 2)
    back.rotation_euler.z = back_unscrew(f); key_rot(back, f, 2)
    back.location.z = -0.5 + back_lift(f); back.keyframe_insert("location", index=2, frame=f)
    back.location.x = 7.0 * seg(f, 160, 182); back.keyframe_insert("location", index=0, frame=f)  # 外した裏蓋は横へ退ける
    for g, a0, a1, dz in LIFTS:
        g.location.z = dz * seg(f, a0, a1); g.keyframe_insert("location", index=2, frame=f)

d4 = abs(tr.angle("F", esc_angle(FEND)) - tr.angle("F", esc_angle(F_FAST1)))
d3 = abs(tr.angle("T", esc_angle(FEND)) - tr.angle("T", esc_angle(F_FAST1)))
assert d4 > math.radians(180) and d3 > math.radians(20), (math.degrees(d4), math.degrees(d3))
print("秒車", round(math.degrees(d4)), "deg / 3番車", round(math.degrees(d3)), "deg (分解後)")

# ---------- カメラ・光 ----------
WC = (0, 0, 4.0)
cam = camera([
    (1, (-5.5, -13, 6.5), (0, 0, 4.0)),
    (36, (-2.2, -9.5, 5.0), (0, 0, 4.0)),
    (62, (-0.6, -7.2, 4.4), (0.2, 0, 4.0)),
    (88, (4.5, -9.5, 5.5), (0, 0, 4.0)),
    (112, (1.5, -8.0, 4.6), (0, 0, 4.0)),
    (140, (0.6, -5.6, 4.3), (0.0, 0, 4.1)),
    (160, (2.0, -8.5, 5.2), (0, -0.8, 4.0)),
    (198, (5.2, -7.8, 5.8), (0, -1.3, 4.0)),
    (240, (-4.8, -8.2, 5.2), (0, -1.3, 4.0)),
], lens=60)
cd = cam.data; cd.dof.use_dof = True
cd.dof.focus_object = next(o for o in S.objects if o.name.startswith("cam_target"))
for f, fs in ((1, 2.0), (150, 2.0), (190, 6.0), (240, 6.0)):
    cd.dof.aperture_fstop = fs; cd.dof.keyframe_insert("aperture_fstop", frame=f)
hdr = os.path.join(WS, "assets", "studio.hdr")
w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; nt = w.node_tree
bg = nt.nodes["Background"]
if os.path.exists(hdr):
    env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(hdr)
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, math.radians(120)); tcw = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tcw.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])  # 四角い照明が文字盤に映らない向き
    nt.links.new(env.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.7
else:
    bg.inputs["Color"].default_value = (0.05, 0.05, 0.055, 1)
area((-8, -10, 12), 2000, 8, (1.0, 0.94, 0.86), WC).visible_glossy = False  # 風防に大きな四角を映さない
area((-6, -9, 7), 500, 0.6, (1, 1, 1), WC).data.shape = "RECTANGLE"  # 細い映り込み用
area((10, -6, 9), 1300, 6, (0.8, 0.88, 1.0), WC).visible_glossy = False
area((0, 8, 10), 900, 8, (1, 1, 1), WC)  # 輪郭光
area((2, -7, 1.5), 220, 4, (1, 0.97, 0.92), WC).visible_glossy = False
S.render.use_motion_blur = True; S.render.motion_blur_shutter = 0.5
render(F0, F1, OUT, SAMPLES, FEND)
