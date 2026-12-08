# 朝の部屋(cg_render.py から exec)。+Yが奥。光は人物の見た目を変えないよう、材質側の発光トゥーンで描く。
# 幅4.2(x)×奥行4.0(y -1.8..2.2)×天井2.45。手前の壁は無し(カメラ側)。机は右の壁、ベッドは左奥、窓は奥の壁。
import bmesh
from mathutils import Matrix, Euler

ROOM = bpy.data.collections.new("ROOM"); sc.collection.children.link(ROOM)
LIGHT = Vector((-.35, -.55, .76)).normalized()
MATS = {}


def lin(c):
    return tuple(((v / 255) / 12.92 if v / 255 <= .04045 else (((v / 255) + .055) / 1.055) ** 2.4) for v in c)


def mat(name, rgb, grain=0.0, scale=(1, 1, 1), planks=0.0, refl=0.0, ao=.55, flat=False):
    """発光トゥーン: 面の向きで2階調、隅はAOで落とす。grain=色むら、scale=むらの伸び、planks=板の幅(m)"""
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new("RM_" + name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    geo = N("ShaderNodeNewGeometry")

    def mul(a, b):
        n = N("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = "MULTIPLY"; n.inputs["Factor"].default_value = 1.0
        for sock, v in (("A", a), ("B", b)):
            idx = 6 if sock == "A" else 7
            if isinstance(v, tuple): n.inputs[idx].default_value = (*v, 1)
            else: L(v, n.inputs[idx])
        return n.outputs[2]

    def remap(val, a0, a1, b0, b1):
        n = N("ShaderNodeMapRange"); n.interpolation_type = "SMOOTHSTEP"; L(val, n.inputs["Value"])
        for k, v in (("From Min", a0), ("From Max", a1), ("To Min", b0), ("To Max", b1)): n.inputs[k].default_value = v
        return n.outputs["Result"]

    col = lin(rgb)
    if not flat:
        d = N("ShaderNodeVectorMath"); d.operation = "DOT_PRODUCT"; L(geo.outputs["Normal"], d.inputs[0]); d.inputs[1].default_value = LIGHT
        shade = N("ShaderNodeCombineColor")
        for i, lo in enumerate((.64, .62, .72)):   # 影は少し青紫
            L(remap(d.outputs["Value"], .05, .35, lo, 1.0), shade.inputs[i])
        col = mul(col, shade.outputs[0])
    if grain:
        s = N("ShaderNodeVectorMath"); s.operation = "MULTIPLY"; L(geo.outputs["Position"], s.inputs[0]); s.inputs[1].default_value = scale
        no = N("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1.0; no.inputs["Detail"].default_value = 5; L(s.outputs[0], no.inputs["Vector"])
        k = remap(no.outputs["Fac"], .3, .7, 1 - grain, 1 + grain * .5)
        c = N("ShaderNodeCombineColor")
        for i in range(3): L(k, c.inputs[i])
        col = mul(col, c.outputs[0])
    if planks:      # 板ごとの色違い(x方向の板、y方向に長さ1.2mで継ぐ)
        sep = N("ShaderNodeSeparateXYZ"); L(geo.outputs["Position"], sep.inputs[0])
        def floor_of(sock, size, shift=None):
            a = N("ShaderNodeMath"); a.operation = "DIVIDE"; L(sock, a.inputs[0]); a.inputs[1].default_value = size
            if shift:
                b = N("ShaderNodeMath"); b.operation = "ADD"; L(a.outputs[0], b.inputs[0]); L(shift, b.inputs[1]); a = b
            f = N("ShaderNodeMath"); f.operation = "FLOOR"; L(a.outputs[0], f.inputs[0]); return f.outputs[0]
        ix = floor_of(sep.outputs["X"], planks)
        r = N("ShaderNodeTexWhiteNoise"); r.noise_dimensions = "1D"; L(ix, r.inputs["W"])
        iy = floor_of(sep.outputs["Y"], 1.2, r.outputs["Value"])
        v = N("ShaderNodeCombineXYZ"); L(ix, v.inputs[0]); L(iy, v.inputs[1])
        w = N("ShaderNodeTexWhiteNoise"); w.noise_dimensions = "3D"; L(v.outputs[0], w.inputs["Vector"])
        c = N("ShaderNodeCombineColor")
        k = remap(w.outputs["Value"], 0, 1, .86, 1.08)
        for i in range(3): L(k, c.inputs[i])
        col = mul(col, c.outputs[0])
    if ao and not flat:
        a = N("ShaderNodeAmbientOcclusion"); a.inputs["Distance"].default_value = .22; a.samples = 8
        c = N("ShaderNodeCombineColor")
        for i, lo in enumerate((1 - ao, 1 - ao, 1 - ao * .8)): L(remap(a.outputs["AO"], .35, 1.0, lo, 1.0), c.inputs[i])
        col = mul(col, c.outputs[0])
    e = N("ShaderNodeEmission"); o = N("ShaderNodeOutputMaterial")
    if isinstance(col, tuple): e.inputs["Color"].default_value = (*col, 1)
    else: L(col, e.inputs["Color"])
    out = e.outputs[0]
    if refl:        # 床のほんのりした映り込み
        g = N("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .12
        fr = N("ShaderNodeFresnel"); fr.inputs["IOR"].default_value = 1.35
        k = N("ShaderNodeMath"); k.operation = "MULTIPLY"; L(fr.outputs[0], k.inputs[0]); k.inputs[1].default_value = refl
        mx = N("ShaderNodeMixShader"); L(k.outputs[0], mx.inputs[0]); L(out, mx.inputs[1]); L(g.outputs[0], mx.inputs[2]); out = mx.outputs[0]
    L(out, o.inputs[0])
    MATS[name] = m
    return m


def add(name, bm, m, smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(m)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); ROOM.objects.link(o)
    return o


def box(m, c, s, bev=.008, rot=(0, 0, 0), seg=2, name="b"):
    """中心c・寸法sの角丸の箱"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((*s, 1)))
    b = min(bev, .45 * min(s))
    if b > .0007: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=seg, profile=.6, affect="EDGES")
    o = add(name, bm, m); o.location = c; o.rotation_euler = [math.radians(a) for a in rot]
    return o


def lathe(m, c, profile, seg=32, name="l"):
    """(半径, 高さ)の列を軸まわりに回した形"""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)] for r, z in profile]
    for a, b in zip(rings, rings[1:]):
        for i in range(seg): bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    bm.normal_update()
    o = add(name, bm, m, True); o.location = c
    return o


def rod(m, a, b, r, name="r"):
    a, b = Vector(a), Vector(b); d = b - a
    h = d.length / 2; k = min(r * .4, .004)
    o = lathe(m, (a + b) / 2, [(0.0001, -h), (r - k, -h), (r, -h + k), (r, h - k), (r - k, h), (0.0001, h)], 16, name)
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return o


def sheet(m, nx, ny, f, thick=0.0, name="s"):
    """f(u,v)->(x,y,z) の布や葉"""
    bm = bmesh.new()
    vs = [[bm.verts.new(f(i / nx, j / ny)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx): bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    o = add(name, bm, m, True)
    if thick:
        so = o.modifiers.new("solid", "SOLIDIFY"); so.thickness = thick; so.offset = 0
    return o


rnd = random.Random(7)
wall = mat("wall", (232, 224, 212), grain=.03, scale=(9, 9, 9))
wall2 = mat("wall2", (205, 214, 216), grain=.03, scale=(9, 9, 9))
trim = mat("trim", (246, 242, 236))
floor = mat("floor", (190, 148, 108), grain=.16, scale=(28, 2.2, 28), planks=.15, refl=.55, ao=.4)
wood = mat("wood", (160, 112, 76), grain=.2, scale=(4, 40, 40))
wood2 = mat("wood2", (206, 170, 128), grain=.14, scale=(40, 4, 40))
dark = mat("dark", (70, 66, 72))
metal = mat("metal", (176, 182, 192), grain=.05, scale=(2, 2, 60))
white = mat("white", (244, 242, 238))
sheet_m = mat("bedsheet", (240, 236, 230), grain=.04, scale=(14, 14, 14))
duvet = mat("duvet", (150, 142, 190), grain=.07, scale=(12, 12, 12))
curtain = mat("curtain", (222, 196, 188), grain=.05, scale=(30, 30, 3))
rug = mat("rug", (120, 146, 150), grain=.18, scale=(70, 70, 70), ao=.3)
rug2 = mat("rug2", (226, 220, 204), grain=.12, scale=(70, 70, 70), ao=.3)
leaf = mat("leaf", (92, 140, 96), grain=.12, scale=(30, 30, 30))
leaf2 = mat("leaf2", (126, 166, 104), grain=.12, scale=(30, 30, 30))
pot = mat("pot", (196, 122, 90), grain=.08, scale=(30, 30, 30))
soil = mat("soil", (84, 62, 50), grain=.3, scale=(90, 90, 90))
BOOKS = [mat("bk%d" % i, c) for i, c in enumerate(((176, 78, 74), (78, 110, 150), (214, 176, 90), (96, 130, 100), (132, 100, 146), (222, 214, 198)))]
XL, XR, YF, YB, H = -2.1, 2.1, -1.8, 2.2, 2.45

# ---------- 床・壁・天井 ----------
box(floor, (0, (YF + YB) / 2, -.05), (XR - XL, YB - YF, .1), bev=0, name="floor")
for i in range(int((XR - XL) / .15) + 1):   # 板の目地
    box(mat("seam", (126, 94, 68), ao=0), (XL + .15 * i, (YF + YB) / 2, .0004), (.003, YB - YF, .001), bev=0, name="seam")
for x, s in ((XL - .06, 1), (XR + .06, -1)):
    box(wall2 if s > 0 else wall, (x, (YF + YB) / 2, H / 2), (.12, YB - YF, H), bev=0)
    box(trim, (x + s * .067, (YF + YB) / 2, .04), (.016, YB - YF, .08), bev=.005)
    box(trim, (x + s * .07, (YF + YB) / 2, H - .03), (.025, YB - YF, .06), bev=.008)
WX0, WX1, WZ0, WZ1 = -.25, 1.35, .9, 2.05   # 窓の開口
for cx, cz, sx, sz in (((XL + WX0) / 2, H / 2, WX0 - XL, H), ((WX1 + XR) / 2, H / 2, XR - WX1, H),
                       ((WX0 + WX1) / 2, WZ0 / 2, WX1 - WX0, WZ0), ((WX0 + WX1) / 2, (WZ1 + H) / 2, WX1 - WX0, H - WZ1)):
    box(wall, (cx, YB + .06, cz), (sx, .12, sz), bev=0)
box(trim, (0, YB - .008, .04), (XR - XL, .016, .08), bev=.005)
box(trim, (0, YB - .012, H - .03), (XR - XL, .025, .06), bev=.008)
box(mat("ceil", (240, 238, 232)), (0, (YF + YB) / 2, H + .05), (XR - XL, YB - YF, .1), bev=0)

# ---------- 窓の外(空・雲・遠くの家) ----------
box(mat("sky", (176, 214, 244), flat=True), (.55, YB + 1.5, 1.6), (4.5, .02, 3.2), bev=0)
cloud = mat("cloud", (250, 252, 255), flat=True)
for cx, cz, r in ((-.1, 1.95, .13), (.1, 2.0, .18), (.3, 1.94, .12), (1.2, 1.7, .11), (1.36, 1.73, .15)):
    lathe(cloud, (cx, YB + 1.45, cz), [(0.001, -r * .5), (r * .8, -r * .35), (r, 0), (r * .8, r * .35), (0.001, r * .5)], 20)
for i, (x, w, h, c) in enumerate(((-.5, .45, .55, (196, 204, 214)), (.0, .35, .8, (214, 196, 188)), (.45, .5, .45, (184, 196, 208)),
                                  (1.0, .4, .7, (206, 210, 196)), (1.5, .5, .55, (192, 190, 206)))):
    y = YB + 1.1 + (i % 2) * .1
    box(mat("house%d" % i, c, flat=True), (x, y, .55 + h / 2), (w, .05, h), bev=.004)
    box(mat("roof%d" % i, (126, 130, 150), flat=True), (x, y - .005, .55 + h + .02), (w + .04, .06, .05), bev=.01)
    for j in range(2):
        for k in range(int(h / .2)):
            box(mat("hwin", (150, 176, 204), flat=True), (x - w / 4 + j * w / 2, y - .03, .66 + k * .2), (w * .22, .006, .09), bev=0)
for x, r in ((-.2, .17), (.05, .13), (.75, .2), (1.3, .15)):
    lathe(mat("tree", (130, 170, 130), flat=True), (x, YB + .95, .82), [(0.001, -r), (r * .75, -r * .6), (r, 0), (r * .7, r * .7), (0.001, r)], 20)

# ---------- 窓枠・引き違い戸・出窓板・カーテン ----------
mid = (WX0 + WX1) / 2
for cz, sz in ((WZ0, .05), (WZ1, .05)):
    box(trim, (mid, YB - .01, cz), (WX1 - WX0 + .1, .15, sz), bev=.01)
for x in (WX0, WX1):
    box(trim, (x, YB - .01, (WZ0 + WZ1) / 2), (.05, .15, WZ1 - WZ0 + .05), bev=.01)
for x, y in ((mid - .02, YB + .05), (mid + .02, YB + .02)):
    box(metal, (x, y, (WZ0 + WZ1) / 2), (.035, .03, WZ1 - WZ0 - .04), bev=.006)
for z in (WZ0 + .045, WZ1 - .045):
    box(metal, (mid, YB + .035, z), (WX1 - WX0 - .04, .05, .035), bev=.006)
box(metal, (mid + .05, YB + .005, 1.4), (.016, .02, .09), bev=.006)          # 鍵
box(trim, (mid, YB - .1, WZ0 - .015), (WX1 - WX0 + .16, .1, .028), bev=.012)  # 膳板
rod(dark, (WX0 - .3, YB - .13, WZ1 + .13), (WX1 + .3, YB - .13, WZ1 + .13), .013)
for x in (WX0 - .3, WX1 + .3):
    lathe(dark, (x, YB - .13, WZ1 + .13), [(0.001, -.028), (.025, -.012), (.028, 0), (.025, .012), (0.001, .028)])
for x in (WX0 - .22, mid, WX1 + .22):
    box(dark, (x, YB - .065, WZ1 + .13), (.016, .13, .016), bev=.004)
for x0, x1 in ((WX0 - .27, WX0 + .12), (WX1 - .12, WX1 + .27)):
    sheet(curtain, 48, 24, lambda u, v: (x0 + (x1 - x0) * (u * (1 - .35 * math.sin(math.pi * min(1, v * 1.5)) ** 2) + .02 * math.sin(v * 5)),
                                         YB - .13 + .038 * math.sin(u * math.pi * 11) * (.4 + .6 * v), WZ1 + .11 - v * 1.5), thick=.004)
    for i in range(6):
        lathe(metal, (x0 + (x1 - x0) * (i + .5) / 6, YB - .13, WZ1 + .13), [(.016, -.004), (.022, 0), (.016, .004)], 20).rotation_euler.y = math.pi / 2
# 朝日の差し込み(床の明るい四角)
for i in range(2):
    sheet(mat("sunpatch", (232, 196, 148), grain=.1, scale=(28, 2.2, 28), refl=.4, ao=.25, flat=True), 1, 1,
          lambda u, v, i=i: (-.45 + i * .62 + u * .55 - v * .45, 1.75 - v * 1.15, .0025), name="sun%d" % i)

# ---------- ベッド(左奥、頭は左の壁) ----------
bx, by = -1.12, 1.67
for x in (bx - .96, bx + .96):
    for y in (by - .46, by + .46):
        box(wood, (x, y, .11), (.06, .06, .22), bev=.012)
for y in (by - .47, by + .47):
    box(wood, (bx, y, .24), (1.97, .035, .13), bev=.012)
box(wood2, (bx - .975, by, .52), (.045, 1.0, .62), bev=.018); box(wood, (bx - .96, by, .84), (.07, 1.02, .05), bev=.02)
box(wood2, (bx + .975, by, .3), (.045, 1.0, .26), bev=.016)
box(sheet_m, (bx, by, .35), (1.9, .92, .17), bev=.06, seg=4)
sheet(duvet, 48, 36, lambda u, v: (bx - .38 + u * 1.3 + .012 * math.sin(v * 17),
                                   by - .52 + v * 1.0,
                                   .455 + .018 * math.sin(u * 13 + v * 6) * math.sin(v * 9) - .2 * max(0, .12 - v) / .12
                                   - .05 * max(0, u - .93) / .07), thick=.03, name="duvet")
sheet(sheet_m, 12, 30, lambda u, v: (bx - .5 + u * .16, by - .5 + v * .98, .49 + .014 * math.sin(math.pi * u) + .004 * math.sin(v * 25)), thick=.016)
o = box(white, (bx - .72, by + .02, .5), (.34, .6, .12), bev=.055, rot=(0, -6, 3), seg=5, name="pillow")

# ---------- 机と椅子(右の壁) ----------
dx, dy = 1.76, .55
box(wood2, (dx, dy, .685), (.6, 1.15, .03), bev=.008)
for x in (dx - .26, dx + .26):
    for y in (dy - .53, dy + .53):
        rod(dark, (x, y, 0), (x, y, .67), .019)
box(wood, (dx + .27, dy, .62), (.02, 1.05, .09), bev=.005)
box(wood2, (dx, dy - .33, .56), (.5, .38, .2), bev=.008)                       # 引き出し
for z in (.61, .51):
    box(wood, (dx - .255, dy - .33, z), (.012, .34, .085), bev=.004); box(metal, (dx - .268, dy - .33, z), (.012, .1, .012), bev=.005)
# ノートパソコン
box(metal, (dx - .02, dy + .02, .707), (.22, .32, .014), bev=.006)
box(dark, (dx - .02, dy + .02, .715), (.12, .27, .002), bev=0)
box(metal, (dx + .115, dy + .02, .815), (.012, .32, .22), bev=.005, rot=(0, 12, 0))
box(mat("screen", (188, 222, 240), flat=True), (dx + .106, dy + .02, .815), (.003, .29, .19), bev=0, rot=(0, 12, 0))
# 電気スタンド
lathe(dark, (dx + .15, dy + .45, .7), [(0.001, 0), (.08, 0), (.078, .016), (.02, .024)])
rod(dark, (dx + .15, dy + .45, .72), (dx + .2, dy + .43, .98), .008); rod(dark, (dx + .2, dy + .43, .98), (dx + .02, dy + .36, 1.08), .008)
lathe(metal, (dx + .2, dy + .43, .98), [(0.001, -.016), (.016, 0), (0.001, .016)])
lathe(mat("shade", (238, 190, 96)), (dx + .0, dy + .35, 1.0), [(.085, 0), (.08, .02), (.045, .07), (.018, .09), (0.001, .092)])
for i in range(3):      # 積んだ本
    box(BOOKS[i], (dx + .08, dy - .42, .715 + i * .031), (.19 - i * .01, .14, .029), bev=.003, rot=(0, 0, rnd.uniform(-9, 9)))
    box(white, (dx + .077, dy - .42, .715 + i * .031), (.19 - i * .01, .134, .02), bev=0, rot=(0, 0, 0))
lathe(pot, (dx + .18, dy - .2, .7), [(0.001, 0), (.03, 0), (.036, .095), (.032, .097), (.029, .012), (0.001, .012)])   # ペン立て
for i, c in enumerate((BOOKS[1], BOOKS[0], dark)):
    rod(c, (dx + .18, dy - .2, .72), (dx + .165 + i * .015, dy - .215 + i * .012, .86), .004)
# 椅子(座面0.42m)
cx, cy = 1.2, .55
box(wood, (cx, cy, .4), (.4, .4, .035), bev=.012)
box(mat("cushion", (186, 108, 104), grain=.1, scale=(40, 40, 40)), (cx, cy, .43), (.36, .36, .035), bev=.016, seg=4)
for x in (-.17, .17):
    for y in (-.17, .17):
        rod(wood, (cx + x * 1.12, cy + y * 1.12, 0), (cx + x, cy + y, .39), .018)
    rod(wood, (cx - .19, cy + x * 1.1, .16), (cx + .19, cy + x * 1.1, .16), .01)
for y in (-.17, .17):
    rod(wood, (cx - .17, cy + y, .4), (cx - .215, cy + y, .82), .017)
box(wood, (cx - .21, cy, .78), (.025, .4, .09), bev=.011, rot=(0, -7, 0))
box(wood, (cx - .195, cy, .62), (.02, .36, .045), bev=.008, rot=(0, -7, 0))

# ---------- 本棚(左の壁) ----------
sx = XL + .16
for y in (-.55, .35):
    box(wood, (sx, y, .78), (.3, .028, 1.56), bev=.006)
box(wood2, (XL + .016, -.1, .78), (.012, .9, 1.54), bev=0)
for z in (.05, .43, .81, 1.19, 1.555):
    box(wood, (sx, -.1, z), (.3, .9, .028), bev=.006)
for z in (.064, .444, .824, 1.204):
    y = -.52
    while y < .24:
        w, h = rnd.uniform(.022, .048), rnd.uniform(.22, .31)
        if rnd.random() < .12: y += .08; continue
        m = BOOKS[rnd.randrange(len(BOOKS))]
        box(m, (sx + .01, y + w / 2, z + h / 2), (.21, w, h), bev=.004)
        box(white, (sx + .117, y + w / 2, z + h * .72), (.002, w * .7, .035), bev=0)
        y += w + .002
lathe(white, (sx, .26, 1.57), [(0.001, 0), (.045, 0), (.06, .05), (.035, .12), (.02, .15), (.026, .17), (0.001, .17)])

# ---------- 観葉植物・敷物・時計・額・スイッチ・照明・スリッパ・ごみ箱 ----------
def plant(x, y, z, s):
    lathe(pot, (x, y, z), [(0.001, 0), (.1 * s, 0), (.145 * s, .24 * s), (.16 * s, .25 * s), (.16 * s, .28 * s), (.135 * s, .28 * s), (.125 * s, .24 * s)])
    lathe(soil, (x, y, z + .245 * s), [(.13 * s, 0), (0.001, .015 * s)])
    for i in range(15):
        a = i * 2.4; reach = rnd.uniform(.12, .27) * s; top = rnd.uniform(.38, .72) * s
        base = Vector((x, y, z + .25 * s)); tip = base + Vector((reach * math.cos(a), reach * math.sin(a), top - .25 * s))
        rod(leaf, base, tip, .005 * s)
        out = Vector((math.cos(a), math.sin(a), 0)); side = out.cross(Vector((0, 0, 1)))
        sheet(leaf if i % 2 else leaf2, 4, 8, lambda u, v: tip + out * (.19 * s * v) + side * ((u - .5) * .1 * s * math.sin(math.pi * min(.97, v + .03)))
              + Vector((0, 0, .06 * s * v - .13 * s * v * v + .018 * s * abs(u - .5) * 2)), thick=.002)
plant(1.78, 1.78, 0, 1.25)
plant(1.15, YB - .1, WZ0, .33)
box(rug, (-.1, .35, .006), (1.7, 1.15, .012), bev=.005)
box(rug2, (-.1, .35, .0125), (1.5, .95, .003), bev=0); box(rug, (-.1, .35, .0145), (1.4, .85, .002), bev=0)
clk = Vector((-.85, YB - .03, 1.85))
lathe(dark, clk, [(0.001, -.022), (.17, -.022), (.18, 0), (.17, .022), (.15, .022), (.148, .008), (0.001, .008)]).rotation_euler.x = math.pi / 2
lathe(white, clk + Vector((0, -.01, 0)), [(.147, 0), (0.001, .001)]).rotation_euler.x = math.pi / 2
for i in range(12):
    a = i * math.pi / 6
    box(dark, clk + Vector((.122 * math.sin(a), -.016, .122 * math.cos(a))), (.007, .003, .028 if i % 3 == 0 else .014), bev=0, rot=(0, math.degrees(a), 0))
for ang, ln, w in ((210, .075, .013), (0, .115, .008)):     # 7時
    a = math.radians(ang)
    box(dark, clk + Vector((ln / 2 * math.sin(a), -.02, ln / 2 * math.cos(a))), (w, .004, ln), bev=.002, rot=(0, ang, 0))
for x, z, w, h, c in ((-1.55, 1.5, .34, .44, (150, 180, 200)), (-1.12, 1.42, .26, .26, (214, 170, 150))):
    box(wood, (x, YB - .012, z), (w, .024, h), bev=.008); box(white, (x, YB - .026, z), (w - .04, .004, h - .04), bev=0)
    box(mat("art%d" % c[0], c), (x, YB - .029, z - h * .08), (w - .1, .003, h * .5), bev=0)
    lathe(mat("artsun", (238, 192, 100)), (x + w * .12, YB - .032, z + h * .1), [(.04, 0), (0.001, .001)]).rotation_euler.x = math.pi / 2
box(white, (XR - .006, -.55, 1.15), (.012, .075, .115), bev=.004); box(trim, (XR - .014, -.55, 1.15), (.008, .035, .06), bev=.003)
box(white, (XR - .006, 1.45, .25), (.012, .12, .075), bev=.004)
for z in (-.02, .02):
    box(dark, (XR - .013, 1.45 + z, .25), (.002, .005, .018), bev=0)
rod(dark, (-.1, .5, H), (-.1, .5, H - .22), .006)
lathe(mat("lamp", (236, 232, 222)), (-.1, .5, H - .4), [(.23, 0), (.225, .03), (.16, .12), (.06, .17), (.02, .18), (0.001, .18)])
lathe(dark, (-.1, .5, H - .02), [(.07, 0), (.055, .02), (0.001, .02)])
for x in (-.82, -.68):
    sheet(mat("slipper", (206, 150, 140), grain=.2, scale=(80, 80, 80)), 10, 16,
          lambda u, v, x=x: (x + (u - .5) * .095 * math.sqrt(max(.05, 1 - (2 * v - 1) ** 4)), .98 + v * .23, .018), thick=.022)
    sheet(duvet, 12, 8, lambda u, v, x=x: (x - .05 * math.cos(math.pi * u), .98 + v * .1, .03 + .045 * math.sin(math.pi * u)), thick=.008)
lathe(metal, (1.9, -.35, 0), [(0.001, 0), (.1, 0), (.125, .3), (.13, .31), (.118, .31), (.095, .012), (0.001, .012)])

# ---------- 光と輪郭線 ----------
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (*lin((222, 228, 236)), 1)
sc.eevee.use_raytracing = True
sc.render.use_freestyle = True
sc.render.line_thickness_mode = "ABSOLUTE"; sc.render.line_thickness = 0.6
vl = bpy.context.view_layer; vl.use_freestyle = True
fs = vl.freestyle_settings
fs.crease_angle = math.radians(120)
ls = fs.linesets[0] if fs.linesets else fs.linesets.new("room")
ls.select_silhouette = ls.select_crease = ls.select_border = True
ls.select_by_collection = True; ls.collection = ROOM; ls.collection_negation = "INCLUSIVE"
if ls.linestyle is None: ls.linestyle = bpy.data.linestyles.new("ol")
ls.linestyle.color = (.07, .06, .12); ls.linestyle.thickness = 0.6
# 手前に壁が無いので、足元の接地影だけ足す
sh = mat("contact", (96, 70, 60), flat=True)
nt = sh.node_tree; N, L = nt.nodes.new, nt.links.new
tc = N("ShaderNodeTexCoord"); ln = N("ShaderNodeVectorMath"); ln.operation = "LENGTH"; L(tc.outputs["Object"], ln.inputs[0])
mr = N("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; L(ln.outputs["Value"], mr.inputs["Value"])
for k, v in (("From Min", .05), ("From Max", .3), ("To Min", .55), ("To Max", 0.0)): mr.inputs[k].default_value = v
tr = N("ShaderNodeBsdfTransparent"); mx = N("ShaderNodeMixShader")
em = next(n for n in nt.nodes if n.type == "EMISSION"); out_n = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
L(mr.outputs["Result"], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(em.outputs[0], mx.inputs[2]); L(mx.outputs[0], out_n.inputs[0])
sh.surface_render_method = "BLENDED"
CONTACT = sheet(sh, 1, 1, lambda u, v: ((u - .5) * .62, (v - .5) * .5, 0), name="contact")
sc.collection.objects.link(CONTACT); ROOM.objects.unlink(CONTACT)
