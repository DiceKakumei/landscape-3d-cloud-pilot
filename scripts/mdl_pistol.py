"""
拳銃(写実・手作り・動く)。Meshy版(アセット庫/小道具/銃)と同じ部品名・支点・親子・座標なので、
gun_kit.py の gun_pose / apply_pose / make_actions(発砲・発砲(弾切れ))がそのまま動く。
作り方: 真横の輪郭を押し出した角柱 → ブーリアン(排莢口・溝・銃口・用心金の穴) → Bevel(重みで丸みの大きさを変える)+Weighted Normal。
座標: 原点=グリップ中心、+Y=銃口、+Z=上、+X=右(排莢口の側)。m。
実行: blender --background --python scripts/mdl_pistol.py -- out 64 1280
"""
import bpy, bmesh, sys, os, math, json
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
import gun_kit as GK
from mathutils import Vector, Matrix


# ---------- 形の道具 ----------
def prism(name, poly, x0, x1):
    """y-z平面の多角形(反時計回り)を x0〜x1 に押し出す。蓋は平らな多角形"""
    bm = bmesh.new()
    a = [bm.verts.new((x0, y, z)) for y, z in poly]; b = [bm.verts.new((x1, y, z)) for y, z in poly]
    bm.faces.new(a[::-1]); bm.faces.new(b)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def box(name, x, y, z):
    return prism(name, [(y[0], z[0]), (y[1], z[0]), (y[1], z[1]), (y[0], z[1])], x[0], x[1])


def cyl_y(name, r, y0, y1, zc, xc=0.0, seg=32):
    poly = [(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
    bm = bmesh.new()
    a = [bm.verts.new((xc + u, y0, zc + v)) for u, v in poly]; b = [bm.verts.new((xc + u, y1, zc + v)) for u, v in poly]
    bm.faces.new(a); bm.faces.new(b[::-1])
    for i in range(seg):
        j = (i + 1) % seg; bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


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


def finish(o, width, weight=lambda mid, e: 0.3, segs=3):
    """辺ごとの丸みの重み(width×weight)でBevel → Weighted Normal。なめらか表示"""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    lay = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0) > math.radians(25):
            e[lay] = max(0.0, min(1.0, weight((e.verts[0].co + e.verts[1].co) / 2, e)))
    bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth = True
    bv = o.modifiers.new("bevel", "BEVEL"); bv.width = width; bv.segments = segs; bv.limit_method = "WEIGHT"
    bv.harden_normals = True; bv.miter_outer = "MITER_ARC"; bv.use_clamp_overlap = True
    o.modifiers.new("wn", "WEIGHTED_NORMAL").keep_sharp = True
    return o


# ---------- 材質 ----------
def polymer(name, grip_z=None):
    m, b = L.principled(name, (0.030, 0.031, 0.034), rough=0.68)
    m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.25
    nt = m.node_tree; tc = nt.nodes.new("ShaderNodeTexCoord")
    vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 1400
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = 0.00004
    nt.links.new(vo.outputs["Distance"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    if grip_z is None:
        bp.inputs["Strength"].default_value = 0.05
    else:  # グリップ(z<grip_z)だけ、ざらざら(滑り止め)を強く
        sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sx.inputs[0])
        lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = grip_z
        nt.links.new(sx.outputs["Z"], lt.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.05; mr.inputs["To Max"].default_value = 0.25
        nt.links.new(lt.outputs[0], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], bp.inputs["Strength"])
        rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.66; rr.inputs["To Max"].default_value = 0.85
        nt.links.new(lt.outputs[0], rr.inputs["Value"]); nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    return m


def steel(name, color, rough, metal=1.0):
    m, b = L.principled(name, color, rough=rough, metal=metal)
    L.add_noise(m, b, "Roughness", 260, rough * 0.8, rough * 1.25)
    return m


# ---------- 部品(銃の座標で作る) ----------
FRAME = [(0.1637, 0.0579), (-0.0300, 0.0579), (-0.0352, 0.0540), (-0.0352, 0.0480), (-0.0336, 0.0430),
         (-0.0331, 0.0330), (0.0200, 0.0330), (0.0300, 0.0080), (0.0335, 0.0110), (0.0400, 0.0125), (0.0860, 0.0120), (0.0920, 0.0150),
         (0.0946, 0.0220), (0.0956, 0.0350), (0.0975, 0.0420), (0.1600, 0.0420), (0.1637, 0.0455)]
GRIP = [(-0.0336, 0.0300), (-0.0331, 0.0200), (-0.0321, 0.0000), (-0.0318, -0.0300), (-0.0302, -0.0368), (-0.0275, -0.0385),
        (0.0170, -0.0385), (0.0195, -0.0362), (0.0212, -0.0250), (0.0246, -0.0150), (0.0272, -0.0050), (0.0302, 0.0040),
        (0.0318, 0.0080), (0.0300, 0.0300)]
GUARD_HOLE = [(0.0405, 0.0435), (0.0405, 0.0260), (0.0460, 0.0178), (0.0840, 0.0175), (0.0893, 0.0235), (0.0900, 0.0435)]
SLIDE = [(-0.0275, 0.0579), (0.1598, 0.0579), (0.1620, 0.0601), (0.1620, 0.0770), (0.1590, 0.0800), (-0.0248, 0.0800), (-0.0275, 0.0772)]
TRIGGER = [(0.0570, 0.0480), (0.0565, 0.0340), (0.0580, 0.0240), (0.0605, 0.0165), (0.0650, 0.0160), (0.0640, 0.0200),
           (0.0622, 0.0280), (0.0630, 0.0360), (0.0655, 0.0430), (0.0650, 0.0480)]
MAGBASE = [(-0.0268, -0.0420), (-0.0262, -0.0450), (0.0150, -0.0450), (0.0166, -0.0420), (0.0161, -0.0385), (-0.0258, -0.0385)]


# グリップの断面(高さz: 後ろy, 前y, 半幅, 角の丸み)。真横の輪郭はMeshy版に合わせた
GRIP_RINGS = [(0.0420, -0.0335, 0.0332, 0.0128, 0.0060), (0.0300, -0.0331, 0.0322, 0.0146, 0.0090),
              (0.0180, -0.0328, 0.0320, 0.0148, 0.0100), (0.0080, -0.0325, 0.0315, 0.0148, 0.0100),
              (0.0000, -0.0321, 0.0292, 0.0148, 0.0100), (-0.0100, -0.0320, 0.0262, 0.0147, 0.0100),
              (-0.0200, -0.0319, 0.0230, 0.0146, 0.0098), (-0.0300, -0.0316, 0.0203, 0.0145, 0.0095),
              (-0.0360, -0.0303, 0.0190, 0.0143, 0.0090), (-0.0381, -0.0285, 0.0178, 0.0140, 0.0080),
              (-0.0385, -0.0270, 0.0165, 0.0128, 0.0060)]


def make_grip():
    """角丸断面を高さごとに並べたロフト(四角形のみ)+Subdivision。上端はフレームの中に埋める"""
    bm = bmesh.new(); rings = []
    for z, yb, yf, hw, r in GRIP_RINGS:
        sec = L.rounded_rect(yf - yb, 2 * hw, r, per_corner=3)
        rings.append([bm.verts.new(((v), (yb + yf) / 2 + u, z)) for u, v in sec])
    m = len(rings[0])
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(m): bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k]))
    L.cap(bm, rings[0]); L.cap(bm, rings[-1])
    return L.obj_from_bm("_grip", bm, [], subsurf=2)


def make_frame():
    f = prism("frame", FRAME, -0.0128, 0.0128)
    boolean(f, prism("_hole", GUARD_HOLE, -0.03, 0.03))
    boolean(f, box("_tslot", (-0.0040, 0.0040), (0.0440, 0.0700), (0.0400, 0.0500)))   # 引き金の通る溝
    for y in (0.112, 0.124, 0.136):                                                       # ダストカバー下のレール溝
        boolean(f, box("_rail", (-0.03, 0.03), (y, y + 0.0045), (0.0415, 0.0445)))
    finish(f, 0.0030, lambda m, e: 0.35 if m.z < 0.0435 else 0.25)
    g = make_grip()
    # グリップは別メッシュのまま frame に入れる(1つのオブジェクトに2つの殻)。Subdivisionはグリップだけ → 先に適用して結合
    bpy.context.view_layer.objects.active = g; bpy.ops.object.modifier_apply(modifier="subd")
    for p in g.data.polygons: p.use_smooth = True
    return join([f, g], "frame")


def make_slide():
    s = prism("slide", SLIDE, -0.0140, 0.0140)
    rear = box("_rs", (-0.0068, 0.0068), (-0.0200, -0.0115), (0.0790, 0.0858))
    front = box("_fs", (-0.0018, 0.0018), (0.1478, 0.1530), (0.0790, 0.0850))
    boolean(s, rear, "UNION"); boolean(s, front, "UNION")
    boolean(s, box("_rsn", (-0.0012, 0.0012), (-0.0205, -0.0110), (0.0835, 0.0870)))   # 照門の切り欠き
    boolean(s, box("_port", (GK.INNER_X, 0.05), GK.PORT_Y, (GK.PORT_Z0, 0.2)))          # 排莢口
    boolean(s, cyl_y("_bore", GK.BARREL_R + 0.0004, 0.12, 0.2, GK.BARREL_Z))            # 銃口(バレルが見える穴)
    for k in range(8):  # 後ろのセレーション(溝)
        y = -0.0235 + k * 0.0026
        for sx in ((0.0128, 0.03), (-0.03, -0.0128)):
            boolean(s, box("_ser", sx, (y, y + 0.0011), (0.0605, 0.0775)))
    return finish(s, 0.0034, lambda m, e: 0.9 if m.z > 0.079 and abs(m.x) > 0.012 else 0.22)


def make_barrel():
    zc, r = GK.BARREL_Z, GK.BARREL_R; yh = GK.BARREL_Y0 + GK.HOOD_LEN
    hood = box("barrel", (-0.0070, 0.0070), (GK.BARREL_Y0, yh), (zc - 0.0055, zc + 0.0108))
    boolean(hood, cyl_y("_tube", r, yh - 0.004, GK.Y_MUZZLE, zc), "UNION")
    boolean(hood, cyl_y("_bore", r * 0.55, GK.Y_MUZZLE - 0.012, GK.Y_MUZZLE + 0.01, zc, seg=24))
    boolean(hood, cyl_y("_ch", 0.0042, GK.BARREL_Y0 - 0.01, GK.BARREL_Y0 + 0.004, zc, seg=24))  # 薬室の口(後ろ)
    return finish(hood, 0.0012, lambda m, e: 0.6)


def make_trigger():
    return finish(prism("trigger", TRIGGER, -0.0033, 0.0033), 0.0012, lambda m, e: 0.8)


def make_slide_stop():
    return finish(box("slide_stop", (-0.0176, -0.0127), (0.0215, 0.0490), (0.0435, 0.0575)), 0.0016, lambda m, e: 0.6)


def make_magbase():
    return finish(prism("magazine_base", MAGBASE, -0.0150, 0.0150), 0.0030, lambda m, e: 0.7)


def build():
    poly_f = polymer("polymer_frame", grip_z=0.031); poly = polymer("polymer")
    sl = steel("slide_nitride", (0.045, 0.047, 0.052), 0.34, 0.8)
    br = steel("barrel_steel", (0.17, 0.17, 0.175), 0.26)
    dark = L.principled("bore_dark", (0.01, 0.01, 0.01), rough=0.7)[0]
    parts = {"frame": make_frame(), "slide": make_slide(), "barrel": make_barrel(), "trigger": make_trigger(),
             "slide_stop": make_slide_stop(), "magazine_base": make_magbase()}
    mats = {"frame": [poly_f], "slide": [sl], "barrel": [br, dark], "trigger": [poly], "slide_stop": [sl], "magazine_base": [poly]}
    for nm, o in parts.items():
        o.data.materials.clear()
        for m in mats[nm]: o.data.materials.append(m)
    # 銃口の穴の中だけ暗く
    for p in parts["barrel"].data.polygons:
        c = p.center
        if c.y > GK.Y_MUZZLE - 0.0125 and math.hypot(c.x, c.z - GK.BARREL_Z) < GK.BARREL_R * 0.56 and c.y < GK.Y_MUZZLE - 1e-4:
            p.material_index = 1
    # 原点=支点、親子(gun_kit.build_blend と同じ)
    root = bpy.data.objects.new("gun_root", None); bpy.context.scene.collection.objects.link(root)
    obs = {"gun_root": root}
    for nm in GK.PART_NAMES:
        o = parts[nm]; pv = Vector(GK.PIVOT[nm])
        o.data.transform(Matrix.Translation(-pv)); o.location = pv
        obs[nm] = o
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
    for o in objs:  # 確認描画はアニメーションを外して静止
        if o.animation_data:
            for t in list(o.animation_data.nla_tracks): o.animation_data.nla_tracks.remove(t)
    GK.apply_pose(obs, GK.gun_pose(None, 0, 6, 0.0))
    bpy.context.scene.render.fps = 24
    L.render_review(objs, outdir, samples, width, [("hero", (0.85, -0.35, 0.30)), ("side", (1.0, 0.0, 0.02))])
    bad = [r for r in reports if r["FAIL"]]
    if bad: print("TOPO FAIL", [(r["name"], r["FAIL"]) for r in bad]); sys.exit(1)
