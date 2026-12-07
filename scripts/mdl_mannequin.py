"""
マネキン(関節が球のデッサン人形型・等身大1.75m)。部品ごとに別オブジェクト(原点=回転の支点)、
各部品を1本のボーンに重み100%で付ける。手は指5本×3節(f_<指>_<1-3>.<L/R>、ローカルX+回転で握る)(剛体スキン。曲げてもメッシュが伸びない・崩れない)。
寸法: Drillis & Contini (1966) の身長比率。根拠は リサーチ/2026-12-07_マネキンの寸法_人体比率.md
向き: 前=+Y、上=+Z、足の裏=z0。右(.R)=+X。
実行: gh workflow run model.yml -f script=mdl_mannequin -f tag=mannequin-v1
"""
import bpy, bmesh, sys, os, json, math
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector, Matrix, Quaternion

H = 1.75
SEGS = 16
SH_Z, HIP_Z, KNEE_Z, ANK_Z = 0.818 * H, 0.530 * H, 0.285 * H, 0.039 * H
UA, FA, HD = 0.186 * H, 0.146 * H, 0.108 * H
SH_X, HIP_X = 0.19, 0.09
ABD = math.radians(12)  # 腕を体から少し離す(リグを付けやすい)


def basis(z):
    z = Vector(z).normalized()
    ref = Vector((0, 1, 0)) if abs(z.y) < 0.9 else Vector((0, 0, 1))
    x = ref.cross(z).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed()  # 列=ローカルのx,y,z


def part(name, prof, a, d, pivot, sx=1.0, sy=1.0, mat=0, floor=False):
    """prof=[(r, z)] を軸の始点 a・向き d に沿った回転体にし、x/y方向に sx/sy 倍。原点=pivot"""
    bm = bmesh.new()
    rings = L.lathe(bm, prof, segs=SEGS)
    L.cap(bm, rings[0], z=prof[0][1]); L.cap(bm, rings[-1], z=prof[-1][1])
    R = basis(d); a = Vector(a); pv = Vector(pivot)
    for v in bm.verts:
        w = a + R @ Vector((v.co.x * sx, v.co.y * sy, v.co.z))
        if floor: w.z = max(w.z, 0.0)  # 足の裏を平らに
        v.co = w - pv
    o = L.obj_from_bm(name, bm, MATS)
    for p in o.data.polygons: p.material_index = mat
    o.location = pv
    return o


def ball(name, c, r, sy=1.0):
    n = 8
    prof = [(r * math.sin(math.pi * (i + 0.5) / n), -r * math.cos(math.pi * (i + 0.5) / n)) for i in range(n)]
    return part(name, prof, c, (0, 0, 1), c, sy=sy, mat=1)


def joints():
    J = {"root": (0, 0, 0), "pelvis": (0, 0, 0.95), "waist": (0, 0, 1.13), "neck": (0, 0, 1.45), "head": (0, 0, 1.56), "top": (0, 0, H)}
    for s, x in (("L", -1), ("R", 1)):
        d = Vector((math.sin(ABD) * x, 0, -math.cos(ABD)))
        S = Vector((SH_X * x, 0, SH_Z)); E = S + d * UA + Vector((0, -0.012, 0)); W = E + d * FA + Vector((0, 0.012, 0))
        J.update({f"sh.{s}": S, f"el.{s}": E, f"wr.{s}": W, f"tip.{s}": W + d * HD,
                  f"hip.{s}": (HIP_X * x, 0, HIP_Z), f"kn.{s}": (HIP_X * x, 0.012, KNEE_Z), f"an.{s}": (HIP_X * x, 0, ANK_Z),
                  f"toe.{s}": (HIP_X * x * 1.05, 0.15, 0.02)})
    return {k: Vector(v) for k, v in J.items()}


def taper(L_, rs):
    """長さL_の部品の輪郭。rs=[(r, 位置の割合)]。両端は小さく閉じる"""
    return [(rs[0][0] * 0.45, -0.012)] + [(r, t * L_) for r, t in rs] + [(rs[-1][0] * 0.5, L_ + 0.004)]


BONES = [  # 名前, 頭, 尻尾, 親
    ("root", "root", None, None), ("pelvis", "pelvis", "waist", "root"), ("spine", "waist", "neck", "pelvis"),
    ("neck", "neck", "head", "spine"), ("head", "head", "top", "neck")]
for s in "LR":
    BONES += [(f"upper_arm.{s}", f"sh.{s}", f"el.{s}", "spine"), (f"forearm.{s}", f"el.{s}", f"wr.{s}", f"upper_arm.{s}"),
              (f"hand.{s}", f"wr.{s}", f"tip.{s}", f"forearm.{s}"), (f"thigh.{s}", f"hip.{s}", f"kn.{s}", "pelvis"),
              (f"shin.{s}", f"kn.{s}", f"an.{s}", f"thigh.{s}"), (f"foot.{s}", f"an.{s}", f"toe.{s}", f"shin.{s}")]


BODY = (0.45, 0.45, 0.44)   # 白飛びしない明るさのグレー(トレス元として輪郭と陰影を読みやすく)
INK = (0.03, 0.03, 0.035)
# 向きの目印(トレス用)。部品のローカル座標(原点=支点、回転なし)で (軸, 値)。前後とも一周する。前後は鼻で見分ける
MARKS = {"mnq_head": [("X", 0.0), ("Z", 0.073)],    # 正中線(顔〜頭頂〜後頭部)・目の高さの線
         "mnq_chest": [("X", 0.0), ("Z", 0.20)],    # 正中線(胸・背中)・胸の高さの線
         "mnq_pelvis": [("X", 0.0)]}                # 正中線(前・後ろ)


GRID = 0.03          # 格子の間隔(m)。部品のローカル座標で x・y・z とも同じ間隔=正方形のマス
GRID_HW = 0.0015     # 格子の線の半幅(太さ3mm)
MARK_HW = 0.005      # 目印の線の半幅(太さ10mm。v3の倍)
GRID_INK = (0.16, 0.16, 0.17)


def body_mat(name, lines=()):
    """本体の材質。静止姿勢の座標(属性 rest)で、正方形の格子と、向きの目印(lines)を描く。
    rest を使うので、ポーズを付けても線は体についていく"""
    m, b = L.principled(name, BODY, rough=0.42, coat=0.3, coat_rough=0.25)
    L.add_bump(m, b, 900, 0.04)
    nt = m.node_tree; N = nt.nodes.new; K = nt.links.new
    at = N("ShaderNodeAttribute"); at.attribute_name = "rest"
    sep = N("ShaderNodeSeparateXYZ"); K(at.outputs["Vector"], sep.inputs[0])
    def op(o, a, b=None):
        n = N("ShaderNodeMath"); n.operation = o
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: K(v, n.inputs[i])
        return n.outputs[0]
    def color(mask, col, base):
        mix = N("ShaderNodeMix"); mix.data_type = "RGBA"; mix.inputs[7].default_value = (*col, 1)
        if isinstance(base, tuple): mix.inputs[6].default_value = (*base, 1)
        else: K(base, mix.inputs[6])
        K(mask, mix.inputs["Factor"]); return mix.outputs[2]
    grid = None
    for ax in "XYZ":  # 一番近い格子面までの距離 < 半幅
        d = op("MULTIPLY", op("ABSOLUTE", op("SUBTRACT", op("FRACT", op("ADD", op("DIVIDE", sep.outputs[ax], GRID), 0.5)), 0.5)), GRID)
        g = op("LESS_THAN", d, GRID_HW); grid = g if grid is None else op("MAXIMUM", grid, g)
    out = color(grid, GRID_INK, BODY)
    mask = None
    for ax, v in lines:
        line = op("LESS_THAN", op("ABSOLUTE", op("SUBTRACT", sep.outputs[ax], v)), MARK_HW)
        mask = line if mask is None else op("MAXIMUM", mask, line)
    if mask is not None: out = color(mask, INK, out)
    K(out, b.inputs["Base Color"])
    return m


FB = []   # 指のボーン: (名前, 頭, 尻尾, 親, 手のひらの向き)。Z軸=手のひらの向き → ローカルX軸まわりの+回転で指が曲がる
FINGERS = [  # 名前, 付け根の幅方向の位置, 付け根の長さ方向の位置, 開き, 3節の長さ, 太さ(半径)
    ("index", 0.027, 0.094, 0.07, (0.040, 0.024, 0.020), 0.0085),
    ("middle", 0.009, 0.100, 0.0, (0.045, 0.028, 0.022), 0.0088),
    ("ring", -0.009, 0.096, -0.06, (0.042, 0.026, 0.021), 0.0083),
    ("pinky", -0.026, 0.088, -0.13, (0.032, 0.020, 0.018), 0.0072)]


def phalanx(L_, r, tip=False):
    """指の1節。両端は丸く(隣の節と重ねて、曲げても隙間が出ない)"""
    e = 0.9 if tip else 0.75
    return [(r * 0.3, -r * 0.75), (r * 0.8, -r * 0.45), (r, 0.0), (r * 0.96, L_ * 0.5), (r * 0.92, L_), (r * 0.65, L_ + r * 0.55 * e), (r * 0.22, L_ + r * 0.85 * e)]


def hand(s, W, d, parts):
    d = d.normalized(); xs = 1 if s == "R" else -1
    n = Vector((-xs, 0, 0)); n = (n - d * n.dot(d)).normalized()       # 手のひらの向き(体の側)
    f = d.cross(n) * (1 if d.cross(n).y > 0 else -1)                     # 幅方向(前=+Y、親指の側)
    hb = f"hand.{s}"
    # 手のひら: 幅8.4cm・厚さ3cm、指の付け根で丸く閉じる
    parts.append((part(f"mnq_hand.{s}", [(0.018, -0.004), (0.03, 0.014), (0.04, 0.045), (0.042, 0.08), (0.036, 0.098), (0.016, 0.108)],
                       W, d, W, sx=0.36), hb))
    for nm, off, at, spr, lens, r in FINGERS:
        dr = (d + f * spr).normalized(); p = W + d * at + f * off; par = hb
        for i, ln in enumerate(lens):
            bn = f"f_{nm}_{i + 1}.{s}"
            parts.append((part(f"mnq_{nm}_{i + 1}.{s}", phalanx(ln, r * (1 - 0.08 * i), i == 2), p, dr, p, sx=0.88), bn))
            FB.append((bn, p.copy(), p + dr * ln, par, n)); par = bn; p = p + dr * ln
    # 親指: 手首寄りの前側から、前と手のひら側へ斜めに出る(3節)
    dr = (d * 0.72 + f * 0.6 + n * 0.3).normalized(); p = W + d * 0.028 + f * 0.022 + n * 0.006; par = hb
    for i, (ln, r) in enumerate(((0.040, 0.0125), (0.032, 0.0108), (0.027, 0.0095))):
        bn = f"f_thumb_{i + 1}.{s}"
        parts.append((part(f"mnq_thumb_{i + 1}.{s}", phalanx(ln, r, i == 2), p, dr, p, sx=0.85), bn))
        FB.append((bn, p.copy(), p + dr * ln, par, n)); par = bn; p = p + dr * ln
        if i == 0: dr = (dr + n * 0.15).normalized()


def curl(arm, s, deg, thumb=None):
    """指を曲げる。deg=各節の曲げ角(数値1つ or 指ごとのdict)。thumb=親指の各節"""
    for nm in ("index", "middle", "ring", "pinky", "thumb"):
        a = thumb if nm == "thumb" and thumb is not None else deg
        a = a.get(nm, 0) if isinstance(a, dict) else a
        for i in (1, 2, 3):
            pb = arm.pose.bones[f"f_{nm}_{i}.{s}"]; pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(a * (0.8 if i == 1 else 1.0)))


def build():
    global MATS
    skin = body_mat("mannequin_white")
    jnt, b2 = L.principled("mannequin_joint", (0.07, 0.07, 0.08), rough=0.35, coat=0.5, coat_rough=0.15)
    L.add_bump(jnt, b2, 900, 0.03)
    MATS = [skin, jnt]
    J = joints(); parts = []  # (obj, bone)
    up = (0, 0, 1)
    parts.append((part("mnq_pelvis", [(0.04, 0.84), (0.115, 0.865), (0.162, 0.92), (0.167, 0.99), (0.145, 1.07), (0.12, 1.13), (0.055, 1.145)],
                       (0, 0, 0), up, J["pelvis"], sy=0.68), "pelvis"))
    parts.append((ball("mnq_waist_joint", J["waist"], 0.108, sy=0.66), "spine"))
    parts.append((part("mnq_chest", [(0.05, 1.12), (0.112, 1.135), (0.132, 1.2), (0.152, 1.3), (0.163, 1.38), (0.152, 1.43), (0.105, 1.462), (0.045, 1.475)],
                       (0, 0, 0), up, J["waist"], sy=0.62), "spine"))
    parts.append((ball("mnq_neck_joint", J["neck"], 0.05), "neck"))
    parts.append((part("mnq_neck", [(0.03, 1.45), (0.047, 1.46), (0.045, 1.52), (0.043, 1.575), (0.025, 1.585)], (0, 0, 0), up, J["neck"]), "neck"))
    parts.append((part("mnq_head", [(0.02, 1.515), (0.05, 1.528), (0.074, 1.565), (0.087, 1.625), (0.09, 1.67), (0.08, 1.712), (0.055, 1.738), (0.02, 1.75)],
                       (0, 0.012, 0), up, J["head"], sy=1.2), "head"))
    # 鼻(前後の見分け用)。目の線(z=1.633)の下、顔の前面から少し下向きに出す
    parts.append((part("mnq_nose", [(0.007, 0.0), (0.013, 0.012), (0.013, 0.026), (0.008, 0.036), (0.003, 0.04)],
                       (0, 0.098, 1.612), (0, 1, -0.35), J["head"], sx=1.0, sy=1.35), "head"))
    for s in "LR":
        g = lambda k: J[f"{k}.{s}"]
        for nm, a, b_, rs, sx, sy in (("upper_arm", "sh", "el", [(0.05, 0.03), (0.051, 0.12), (0.045, 0.6), (0.039, 0.92)], 1.0, 1.0),
                                      ("forearm", "el", "wr", [(0.041, 0.12), (0.043, 0.3), (0.034, 0.75), (0.027, 0.95)], 0.9, 1.0),
                                      ("thigh", "hip", "kn", [(0.082, 0.05), (0.084, 0.18), (0.07, 0.62), (0.054, 0.93)], 1.0, 1.05),
                                      ("shin", "kn", "an", [(0.05, 0.08), (0.056, 0.28), (0.042, 0.62), (0.031, 0.93)], 1.0, 1.05)):
            ln = (g(b_) - g(a)).length
            parts.append((part(f"mnq_{nm}.{s}", taper(ln, rs), g(a), g(b_) - g(a), g(a), sx, sy), nm + f".{s}"))
        # 手: 手のひら+指5本(各指3節、節ごとに別部品・別ボーン)。手のひらは体の側を向き、親指が前
        hand(s, g("wr"), g("tip") - g("wr"), parts)
        # 足: かかと→つま先の回転体、裏は平ら
        x = g("an").x
        parts.append((part(f"mnq_foot.{s}", [(0.015, 0.0), (0.033, 0.012), (0.043, 0.06), (0.048, 0.15), (0.045, 0.21), (0.028, 0.252), (0.01, 0.26)],
                           (x, -0.06, 0.036), (0.04 * (1 if x > 0 else -1), 1, 0), g("an"), sx=1.0, sy=0.85, floor=True), f"foot.{s}"))
        for nm, k, r, bone in (("shoulder", "sh", 0.056, "upper_arm"), ("elbow", "el", 0.04, "forearm"), ("wrist", "wr", 0.029, "hand"),
                               ("hip", "hip", 0.074, "thigh"), ("knee", "kn", 0.053, "shin"), ("ankle", "an", 0.034, "foot")):
            parts.append((ball(f"mnq_{nm}_joint.{s}", g(k), r), f"{bone}.{s}"))

    # ---------- リグ ----------
    ad = bpy.data.armatures.new("mannequin_rig"); arm = bpy.data.objects.new("mannequin_rig", ad)
    L.sc().collection.objects.link(arm); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, h, t, p in BONES:
        eb = ad.edit_bones.new(n); eb.head = J[h]; eb.tail = J[t] if t else J[h] + Vector((0, 0, 0.2))
        if p: eb.parent = ad.edit_bones[p]; eb.use_connect = False
    for n, h, t, p, z in FB:
        eb = ad.edit_bones.new(n); eb.head = h; eb.tail = t; eb.align_roll(z)
        eb.parent = ad.edit_bones[p]; eb.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    ad.display_type = "STICK"; arm.show_in_front = True
    for o, bone in parts:
        assert bone in ad.bones, bone
        vg = o.vertex_groups.new(name=bone); vg.add(range(len(o.data.vertices)), 1.0, "REPLACE")
        m = o.modifiers.new("rig", "ARMATURE"); m.object = arm
        o.modifiers.move(len(o.modifiers) - 1, 0)
        mw = o.matrix_world.copy(); o.parent = arm; o.matrix_world = mw
    print("BONES", len(ad.bones), "PARTS", len(parts))
    for o, _ in parts:
        a = o.data.attributes.new("rest", "FLOAT_VECTOR", "POINT")  # 静止姿勢の座標(線をポーズに追従させる)
        a.data.foreach_set("vector", [c for v in o.data.vertices for c in v.co])
        if o.name in MARKS: o.data.materials[0] = body_mat(o.name + "_marks", MARKS[o.name])
    return [o for o, _ in parts], arm


def rot(arm, n, axis, deg):
    """ボーン n を、静止姿勢の世界の軸 axis まわりに deg 度(親の動きの上に重ねる)"""
    R = arm.data.bones[n].matrix_local.to_3x3()
    q = (R.inverted() @ Quaternion(axis, math.radians(deg)).to_matrix() @ R).to_quaternion()
    pb = arm.pose.bones[n]; pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = q


POSE = [("upper_arm.R", (1, 0, 0), 75), ("forearm.R", (1, 0, 0), 55), ("hand.R", (0, 1, 0), 20),
        ("upper_arm.L", (0, 1, 0), 50), ("forearm.L", (0, 1, 0), 35),
        ("thigh.L", (1, 0, 0), 55), ("shin.L", (1, 0, 0), -85), ("foot.L", (1, 0, 0), 25),
        ("spine", (0, 0, 1), 15), ("neck", (0, 1, 0), 15), ("head", (0, 0, 1), -30)]


def pose_shots(objs, arm, outdir, samples, width):
    for n, ax, dg in POSE: rot(arm, n, ax, dg)
    curl(arm, "R", 80, thumb=35); curl(arm, "L", {"index": 5, "middle": 25, "ring": 45, "pinky": 60}, thumb=10)   # 右=握り、左=ゆるく開く
    bpy.context.view_layer.update()
    s = L.sc(); lo, hi = L.studio(objs, face=(0.6, 0.8, 0.3)); c = (lo + hi) / 2; size = max(hi - lo)
    s.render.engine = "CYCLES"; s.cycles.samples = samples; s.cycles.use_denoising = True; s.view_settings.view_transform = "Standard"
    for nm, d in (("extra_pose_34", (0.6, 0.8, 0.25)), ("extra_pose_side", (1, 0.05, 0.1)), ("extra_pose_back", (-0.6, -0.8, 0.3))):
        L.aim_lights(c, d); cam = L.camera(nm, c + Vector(d).normalized() * size * 4.2, c, lens=85)
        L.shoot(cam, f"{outdir}/{nm}.png", (width, width))
        bpy.data.objects.remove(cam)
    for sd in "RL":
        hb = arm.pose.bones[f"hand.{sd}"]; hc = arm.matrix_world @ ((hb.head + hb.tail) / 2)
        for k, d in enumerate(((0.5, 0.8, 0.3), (-0.8, 0.3, 0.2) if sd == "R" else (0.8, 0.3, 0.2))):
            nm = f"extra_hand_{sd}{k}"; L.aim_lights(hc, d); cam = L.camera(nm, hc + Vector(d).normalized() * 0.55, hc, lens=85)
            L.shoot(cam, f"{outdir}/{nm}.png", (width // 2, width // 2)); bpy.data.objects.remove(cam)
    for n in ("backdrop", "key", "fill", "rim"): bpy.data.objects.remove(s.objects[n])
    for pb in arm.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs, arm = build()
    reports = [L.topo_report(o) for o in objs]
    for r in reports: print("TOPO", json.dumps(r, ensure_ascii=False))
    L.save(objs + [arm], outdir, reports)
    w = min(width, 1000)
    L.render_six(objs, outdir, samples, w, aspect=1.0)
    pose_shots(objs, arm, outdir, samples, w)
    L.render_review(objs, outdir, samples, width, [("hero", (0.62, 0.78, 0.25)), ("side", (0.95, 0.25, 0.12))])
    bad = [r for r in reports if r["FAIL"]]
    if bad: print("TOPO FAIL", [(r["name"], r["FAIL"]) for r in bad]); sys.exit(1)
