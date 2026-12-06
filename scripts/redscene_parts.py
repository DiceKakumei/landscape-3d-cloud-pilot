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
    pm, pb = L.principled("porcelain", (0.92, 0.91, 0.88), rough=0.12, coat=1.0, coat_rough=0.02)
    L.add_bump(pm, pb, 200, 0.02)
    bm = bmesh.new(); lathe_obj(bm, P, segs=48)
    p = L.obj_from_bm("plate", bm, [pm])
    silver = metal("silver", (0.85, 0.85, 0.84), 0.18)

    # ナイフ(23cm): 柄+刃。+Y向き(奥)に置く
    bm = bmesh.new()
    L.sweep(bm, L.catmull([(-0.115, 0, 0.004), (-0.04, 0, 0.0055), (0.005, 0, 0.004)], 10),
            L.rounded_rect(0.0095, 0.0055, 0.0022), up=(0, 0, 1), scale=lambda t: 0.85 + 0.25 * math.sin(PI * t))
    L.sweep(bm, L.catmull([(-0.002, 0.0015, 0.0025), (0.06, 0.0025, 0.0022), (0.112, 0.000, 0.0018)], 14),
            L.rounded_rect(0.019, 0.0020, 0.0008), up=(0, 0, 1), scale=lambda t: 1.0 - 0.75 * t ** 3)
    knife = L.obj_from_bm("knife", bm, [silver])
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
    iron = metal("dark_brass", (0.30, 0.22, 0.12), 0.32)
    wax, wb = L.principled("wax", (0.90, 0.86, 0.76), rough=0.45)
    wb.inputs["Subsurface Weight"].default_value = 0.3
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
    iron = metal("wrought_iron", (0.035, 0.035, 0.038), 0.55)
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
    conc, cb = L.principled("concrete", (0.32, 0.31, 0.30), rough=0.85)
    L.add_noise(conc, cb, "Roughness", 3, 0.7, 0.95); L.add_bump(conc, cb, 8, 0.15)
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
    cloth, clb = L.principled("tablecloth", (0.55, 0.05, 0.05), rough=0.85)
    clb.inputs["Sheen Weight"].default_value = 0.6
    L.add_bump(cloth, clb, 400, 0.1)
    bm = bmesh.new()
    L.sweep(bm, vpath(0, 0, 0.30, 0.76, 0.02), L.rounded_rect(3.0, 1.0, 0.03, 2), up=(0, 1, 0),
            scale=None)
    o = bevel(L.obj_from_bm("banquet_table", bm, [cloth], subsurf=0, smooth=False), 0.012)
    wood, wb = L.principled("wood", (0.20, 0.10, 0.05), rough=0.5)
    bm = bmesh.new()
    for x in (-1.40, 1.40):
        for y in (-0.40, 0.40):
            L.sweep(bm, vpath(x, y, 0.0, 0.32, 0.01), L.rounded_rect(0.06, 0.06, 0.008), up=(0, 1, 0))
    legs = bevel(L.obj_from_bm("table_legs", bm, [wood], subsurf=0, smooth=False), 0.004)
    return [o, legs]


def bush():
    leaf, lb = L.principled("hedge", (0.05, 0.16, 0.04), rough=0.8)
    L.add_bump(leaf, lb, 60, 0.6)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=7, use_grid_fill=True)
    for v in bm.verts:
        n = v.co.normalized()
        lump = 1 + 0.10 * noise.noise(n * 2.2) + 0.04 * noise.noise(n * 6.0)
        v.co = Vector((n.x * 0.60, n.y * 0.50, n.z * 0.45 + 0.42)) * lump
        if v.co.z < 0.02: v.co.z = 0.02 * (1 + n.z)  # 底は平ら気味
    return [L.obj_from_bm("topiary_bush", bm, [leaf], subsurf=1)]


PARTS = {"glass": glass, "plate": plate, "candelabra": candelabra, "fence": fence,
         "buildings": buildings, "table": table, "bush": bush}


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
    L.render_six(objs, outdir, samples, width, dist=5.0)
    silhouette(objs, outdir, width)
    bad = [r for r in reports if r["FAIL"]]
    if bad:
        print("TOPO FAIL", [(r["name"], r["FAIL"]) for r in bad]); sys.exit(1)
