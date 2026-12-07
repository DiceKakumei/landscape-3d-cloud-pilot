"""
女性のマネキン(関節が球のデッサン人形型・身長1.58m)。男性版 mdl_mannequin.py の部品・リグ・接触の変形をそのまま使い、
体形だけを変える。胸は胴体の面をジオメトリノード(モディファイア bust の Size: 0=平ら、1=標準、2=大きい)でふくらませる(デッサン人形と同じ、なめらかな面だけ)。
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

# 胸: 胴体(mnq_chest)の面をジオメトリノード(モディファイア bust、入力 Size)でふくらませる。別の球は付けない。
# デッサン人形と同じ、なめらかな面だけ。乳頭点の高さ=身長の0.72、左右の間隔14.5cm。上はゆるやかに、下は短く丸く落ちる。
# 値は男性版の寸法の単位(身長1.75m)。縮めたあとの実寸は K 倍
BZ, BX, BA = 0.72 * 1.75, 0.08, 0.038    # 中心の高さ・横の位置・Size=1 の前への出っ張り
BRX, BRU, BRD = 0.06, 0.085, 0.055       # ふくらみの横・上・下の半径(Size=1)


def bust_tree(waist_z, k):
    """静止姿勢の座標(リグより前)で、胸の前面を押し出す。Size=0 で平ら、1 で標準、2 で大きい"""
    t = bpy.data.node_groups.new("mnq_bust", "GeometryNodeTree"); io = t.interface
    io.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    sz = io.new_socket("Size", in_out="INPUT", socket_type="NodeSocketFloat"); sz.default_value = 1.0; sz.min_value = 0.0; sz.max_value = 2.0
    io.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = t.nodes.new; Kl = t.links.new
    gi = N("NodeGroupInput"); go = N("NodeGroupOutput")

    def m(op, a, b=None):
        n = N("ShaderNodeMath"); n.operation = op
        for i_, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i_].default_value = v
            else: Kl(v, n.inputs[i_])
        return n.outputs[0]
    sep = N("ShaderNodeSeparateXYZ"); Kl(N("GeometryNodeInputPosition").outputs[0], sep.inputs[0])
    x, y, z = sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]
    S = gi.outputs["Size"]; rs = m("ADD", 0.75, m("MULTIPLY", S, 0.25))      # 大きいほど裾も少し広がる
    dz = m("SUBTRACT", z, (BZ - waist_z) * k)
    rz = m("ADD", BRD * k, m("MULTIPLY", m("GREATER_THAN", dz, 0.0), (BRU - BRD) * k))
    qx = m("DIVIDE", m("SUBTRACT", m("ABSOLUTE", x), BX * k), m("MULTIPLY", rs, BRX * k))
    qz = m("DIVIDE", dz, m("MULTIPLY", rs, rz))
    q = m("ADD", m("MULTIPLY", qx, qx), m("MULTIPLY", qz, qz))
    f = m("POWER", m("MAXIMUM", m("SUBTRACT", 1.0, q), 0.0), 2.0)
    f = m("MULTIPLY", f, m("MINIMUM", m("DIVIDE", m("MAXIMUM", y, 0.0), 0.03 * k), 1.0))   # 背中側は0、脇は弱く
    amt = m("MULTIPLY", m("MULTIPLY", f, S), BA * k)
    cx = N("ShaderNodeCombineXYZ"); Kl(m("MULTIPLY", m("SIGN", x), 0.12), cx.inputs[0]); cx.inputs[1].default_value = 1.0; cx.inputs[2].default_value = -0.06
    nv = N("ShaderNodeVectorMath"); nv.operation = "NORMALIZE"; Kl(cx.outputs[0], nv.inputs[0])
    sc = N("ShaderNodeVectorMath"); sc.operation = "SCALE"; Kl(nv.outputs["Vector"], sc.inputs[0]); Kl(amt, sc.inputs[3])
    sp = N("GeometryNodeSetPosition"); Kl(gi.outputs["Geometry"], sp.inputs["Geometry"]); Kl(sc.outputs["Vector"], sp.inputs["Offset"])
    Kl(sp.outputs[0], go.inputs[0])
    return t


def bust_setup(chest, k):
    t = bust_tree(1.13, k)   # 1.13 = 胴体の原点(腰の関節)の高さ(男性版の単位)
    md = chest.modifiers.new("bust", "NODES"); md.node_group = t
    chest.modifiers.move(len(chest.modifiers) - 1, 0)   # リグより前(静止姿勢で形を作ってから曲げる)
    return md, next(it.identifier for it in t.interface.items_tree if getattr(it, "name", "") == "Size")


def bust_shots(objs, md, sid, outdir, samples, width):
    s = L.sc(); lo, hi = L.studio(objs, face=(0.6, 0.8, 0.3))
    s.render.engine = "CYCLES"; s.cycles.samples = samples; s.cycles.use_denoising = True; s.view_settings.view_transform = "Standard"
    c = Vector((0, 0.02, 1.13 * K + 0.12)); d = Vector((0.75, 0.6, 0.12))
    L.aim_lights(c, d); cam = L.camera("c", c + d.normalized() * 2.2, c, lens=85)
    for v in (0.0, 1.0, 1.6):
        md[sid] = v; chest = md.id_data; chest.data.update(); bpy.context.view_layer.update()
        L.shoot(cam, f"{outdir}/extra_bust_{v:.1f}.png", (width // 2, width // 2))
    md[sid] = 1.0; chest.data.update(); bpy.data.objects.remove(cam)
    for n in ("backdrop", "key", "fill", "rim"): bpy.data.objects.remove(s.objects[n])
    bpy.context.view_layer.update()


def part(name, prof, *a, **k):
    b = name.split(".")[0]
    if b in PROF: prof = PROF[b]
    elif b in R: prof = [(r * R[b], z) for r, z in prof]
    elif b in BALL: prof = [(r * BALL[b], z * BALL[b]) for r, z in prof]
    if b in SY: k["sy"] = SY[b]
    if b != "mnq_chest": return _part(name, prof, *a, **k)
    # 胴体は細かく(周48・縦32の輪)する(胸のふくらみをなめらかに出すため)
    prof = [(p.x, p.y) for p in L.catmull([Vector((r, z, 0)) for r, z in prof], 32)]
    sg = M.SEGS; M.SEGS = 48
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
    md, sid = bust_setup(next(o for o in objs if o.name == "mnq_chest"), K)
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
