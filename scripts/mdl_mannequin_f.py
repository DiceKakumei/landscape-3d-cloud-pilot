"""
女性のマネキン(関節が球のデッサン人形型・身長1.58m)。男性版 mdl_mannequin.py の部品・リグ・接触の変形をそのまま使い、
体形だけを変える。胸は胴体の面をジオメトリノード(モディファイア bust: Size・Height・Spacing、上限なし)で球の形にふくらませる(なめらかな面だけ)。
寸法: AIST/HQL 人体寸法・形状データベース2003 の青年女性/青年男性の平均の比
  (身長1578/1697mm、胸部横径273.5/305.9、ウエスト幅236.4/261.6、腰幅336.4/327.0、背肩幅(弧)392.6/439.5)。
  https://www.airc.aist.go.jp/dhrt/fbodydb/2003_Statistics.pdf
作り方: 男性版の寸法(身長1.75m)で女性の形に作り、最後に全体を 1.58/1.75 倍に縮める。
実行: gh workflow run model.yml -f script=mdl_mannequin_f -f tag=mannequin-f-v1
"""
import bpy, sys, os, json, math
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
import mdl_mannequin as M
from mathutils import Vector, Matrix

HF = 1.58
K = HF / M.H
# 身長をそろえたときの女性/男性の比(AIST 2003): 肩0.96、胸0.96、ウエスト0.97、腰1.11
M.SH_X = 0.19 * 0.96
M.HIP_X = 0.098
PROF = {  # 男性版の寸法の単位(身長1.75m)。腰は張り、ウエストは細く
    "mnq_pelvis": [(0.045, 0.84), (0.125, 0.865), (0.172, 0.92), (0.177, 0.98), (0.152, 1.06), (0.114, 1.13), (0.05, 1.145)],
    "mnq_chest": [(0.05, 1.12), (0.106, 1.135), (0.123, 1.2), (0.142, 1.3), (0.154, 1.38), (0.145, 1.43), (0.1, 1.462), (0.043, 1.475)]}
SY = {"mnq_pelvis": 0.70}
R = {"mnq_neck": 0.9, "mnq_upper_arm": 0.9, "mnq_forearm": 0.9, "mnq_shin": 0.95}   # 太さだけ変える
BALL = {"mnq_waist_joint": 0.96, "mnq_shoulder_joint": 0.9, "mnq_elbow_joint": 0.92, "mnq_hip_joint": 1.03, "mnq_knee_joint": 0.95}
_part = M.part

# 胸: 胴体(mnq_chest)の面をジオメトリノード(モディファイア bust)でふくらませる。別の部品は付けない。
# 形は球: 胴体の前面の点 S の少し奥に中心を置いた球の表面まで、前へ押し出す。上側は胴体へなめらかにつなぎ、下側は付け根を締める。
# 入力: Size(球の半径の倍率。上限・下限なし。0以下で平ら)、Height(中心の高さ、胴体の原点から)、Spacing(中心の左右の位置)。
# 値は実寸(m)。既定の位置と向きは、ユーザーがBlenderで直した値(2026-12-07: 中心を5cm上へ、向きを少し内側へ)
R0 = 0.04          # Size=1 の球の半径(前へ約3.4cm)
DEPTH = 0.15       # 球の中心を前面から奥へ置く深さ(半径に対する比)
HEIGHT0, SPACING0, SIZE0 = 0.16737, 0.0722, 2.0
DIR = (-0.08, 1.0, -0.06)   # 押し出す向き(x は左右で反転。負=内向き)


def bust_tree():
    t = bpy.data.node_groups.new("mnq_bust", "GeometryNodeTree"); io = t.interface
    io.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for n, v in (("Size", 1.0), ("Height", HEIGHT0), ("Spacing", SPACING0)):
        io.new_socket(n, in_out="INPUT", socket_type="NodeSocketFloat").default_value = v   # 上限・下限は付けない
    io.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = t.nodes.new; Kl = t.links.new
    gi = N("NodeGroupInput"); go = N("NodeGroupOutput"); G = gi.outputs

    def lk(v, sock):
        if isinstance(v, (int, float, tuple)): sock.default_value = v
        else: Kl(v, sock)

    def m(op, a, b=None, c=None):
        n = N("ShaderNodeMath"); n.operation = op
        for i_, v in enumerate((a, b, c)):
            if v is not None: lk(v, n.inputs[i_])
        return n.outputs[0]

    def vm(op, a, b=None, sc=None):
        n = N("ShaderNodeVectorMath"); n.operation = op; lk(a, n.inputs[0])
        if b is not None: lk(b, n.inputs[1])
        if sc is not None: lk(sc, n.inputs[3])
        return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH") else n.outputs["Vector"]

    def xyz(x, y, z):
        n = N("ShaderNodeCombineXYZ")
        for i_, v in enumerate((x, y, z)): lk(v, n.inputs[i_])
        return n.outputs[0]
    P = N("GeometryNodeInputPosition").outputs[0]; Nn = N("GeometryNodeInputNormal").outputs[0]
    sep = N("ShaderNodeSeparateXYZ"); Kl(P, sep.inputs[0])
    side = m("SUBTRACT", m("MULTIPLY", m("GREATER_THAN", sep.outputs["X"], 0.0), 2.0), 1.0)   # 右=+1、左(と正中線)=-1
    D = vm("NORMALIZE", xyz(m("MULTIPLY", side, DIR[0]), DIR[1], DIR[2]))
    # 前面の点 S: 中心の位置の前から、胴体(ふくらませる前)へ光線を当てる
    rc = N("GeometryNodeRaycast"); Kl(G["Geometry"], rc.inputs["Target Geometry"])
    Kl(xyz(m("MULTIPLY", side, G["Spacing"]), 1.0, G["Height"]), rc.inputs["Source Position"])
    rc.inputs["Ray Direction"].default_value = (0, -1, 0); rc.inputs["Ray Length"].default_value = 2.0
    S = rc.outputs["Hit Position"]
    R = m("MULTIPLY", m("MAXIMUM", G["Size"], 0.0), R0); d = m("MULTIPLY", R, DEPTH)
    w = vm("SUBTRACT", P, S); s_ = vm("DOT_PRODUCT", w, D)                       # 前後(押し出す向き)の位置
    rho = vm("LENGTH", vm("SUBTRACT", w, vm("SCALE", D, sc=s_)))                # 軸からの距離
    # 球の前面の高さ(S の面から)。球の外側は斜めに下げて続ける(途切れない)
    h = m("SUBTRACT", m("SUBTRACT", m("SQRT", m("MAXIMUM", m("SUBTRACT", m("MULTIPLY", R, R), m("MULTIPLY", rho, rho)), 0.0)), d),
          m("MAXIMUM", m("SUBTRACT", rho, R), 0.0))
    x_ = m("SUBTRACT", h, s_)
    # なめらかな max(0, x_)。つなぎの幅 k は上側で広く(なだらか)、下側で狭く(付け根を締める)
    up = m("MINIMUM", m("MAXIMUM", m("ADD", 0.5, m("DIVIDE", vm("DOT_PRODUCT", w, (0, 0, 1)), m("MAXIMUM", R, 1e-6))), 0.0), 1.0)
    k = m("MAXIMUM", m("MULTIPLY", R, m("ADD", 0.12, m("MULTIPLY", up, 0.45))), 1e-6)
    hh = m("DIVIDE", m("MAXIMUM", m("SUBTRACT", k, m("ABSOLUTE", x_)), 0.0), k)
    disp = m("ADD", m("MAXIMUM", x_, 0.0), m("MULTIPLY", m("MULTIPLY", hh, hh), m("MULTIPLY", k, 0.25)))
    disp = m("MULTIPLY", disp, m("MINIMUM", m("MAXIMUM", m("MULTIPLY", vm("DOT_PRODUCT", Nn, D), 3.0), 0.0), 1.0))   # 前を向いた面だけ(背中には出さない)
    sp = N("GeometryNodeSetPosition"); Kl(G["Geometry"], sp.inputs["Geometry"]); Kl(vm("SCALE", D, sc=disp), sp.inputs["Offset"])
    Kl(sp.outputs[0], go.inputs[0])
    return t


def bust_setup(chest):
    t = bust_tree()
    md = chest.modifiers.new("bust", "NODES"); md.node_group = t
    chest.modifiers.move(len(chest.modifiers) - 1, 0)   # リグより前(静止姿勢で形を作ってから曲げる)
    sid = next(it.identifier for it in t.interface.items_tree if getattr(it, "name", "") == "Size")
    md[sid] = SIZE0
    return md, sid


def bust_shots(objs, md, sid, outdir, samples, width):
    s = L.sc(); lo, hi = L.studio(objs, face=(0.6, 0.8, 0.3))
    s.render.engine = "CYCLES"; s.cycles.samples = samples; s.cycles.use_denoising = True; s.view_settings.view_transform = "Standard"
    c = Vector((0, 0.04, 1.13 * K + 0.14)); d = Vector((1.0, 0.35, 0.1))
    L.aim_lights(c, d); cam = L.camera("c", c + d.normalized() * 2.2, c, lens=85)
    for v in (0.0, 1.0, 2.0, 3.0):
        md[sid] = v; chest = md.id_data; chest.data.update(); bpy.context.view_layer.update()
        L.shoot(cam, f"{outdir}/extra_bust_{v:.1f}.png", (width // 2, width // 2))
    md[sid] = SIZE0; chest.data.update(); bpy.data.objects.remove(cam)
    for n in ("backdrop", "key", "fill", "rim"): bpy.data.objects.remove(s.objects[n])
    bpy.context.view_layer.update()


def part(name, prof, *a, **k):
    b = name.split(".")[0]
    if b in PROF: prof = PROF[b]
    elif b in R: prof = [(r * R[b], z) for r, z in prof]
    elif b in BALL: prof = [(r * BALL[b], z * BALL[b]) for r, z in prof]
    if b in SY: k["sy"] = SY[b]
    if b != "mnq_chest": return _part(name, prof, *a, **k)
    # 胴体は細かく(周64・縦40の輪)する(胸のふくらみをなめらかに出すため)
    prof = [(p.x, p.y) for p in L.catmull([Vector((r, z, 0)) for r, z in prof], 40)]
    sg = M.SEGS; M.SEGS = 64
    try: o = _part(name, prof, *a, **k)
    finally: M.SEGS = sg
    return o


M.part = part
# 格子・目印は静止姿勢の座標(縮める前)で描くので、縮めたあとで3cm角・線幅が同じになるよう割っておく
M.GRID /= K; M.GRID_HW /= K; M.MARK_HW /= K


def shrink(objs, arm, k):
    S = Matrix.Scale(k, 4)
    for o in objs:
        o.data.transform(S); o.location = o.location * k
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for eb in arm.data.edit_bones: eb.head = eb.head * k; eb.tail = eb.tail * k
    bpy.ops.object.mode_set(mode="OBJECT")
    M.H = HF
    for n in ("SH_Z", "HIP_Z", "KNEE_Z", "ANK_Z", "UA", "FA", "HD"): setattr(M, n, getattr(M, n) * k)
    bpy.context.view_layer.update()


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs, arm = M.build()
    shrink(objs, arm, K)
    md, sid = bust_setup(next(o for o in objs if o.name == "mnq_chest"))
    hz = max((o.matrix_world @ v.co).z for o in objs for v in o.data.vertices)
    print("HEIGHT", round(hz, 4)); assert abs(hz - HF) < 0.01, hz
    col = M.soft_setup(objs)
    reports = [L.topo_report(o) for o in objs]
    for r in reports: print("TOPO", json.dumps(r, ensure_ascii=False))
    L.save(objs + [arm], outdir, reports)
    w = min(width, 1000)
    L.render_six(objs, outdir, samples, w, aspect=1.0)
    bust_shots(objs, md, sid, outdir, samples, w)
    M.pose_shots(objs, arm, outdir, samples, w)
    M.contact_shots(objs, arm, outdir, samples, w, col)
    L.render_review(objs, outdir, samples, width, [("hero", (0.62, 0.78, 0.25)), ("side", (0.95, 0.25, 0.12))])
    bad = [r for r in reports if r["FAIL"]]
    if bad: print("TOPO FAIL", [(r["name"], r["FAIL"]) for r in bad]); sys.exit(1)
