"""
女性のマネキン(関節が球のデッサン人形型・身長1.58m)。男性版 mdl_mannequin.py の部品・リグ・接触の変形をそのまま使い、
体形だけを変える。胸は胴体のメッシュをふくらませて作る(デッサン人形と同じ、なめらかな面だけ。乳首などの細部は作らない)。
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
_mat = M.body_mat

# 胸: 胴体(mnq_chest)のメッシュそのものをふくらませて作る(別の球は付けない)。デッサン人形と同じ、なめらかな面だけ。
# 乳頭点の高さ=身長の0.72、左右の間隔16cm(実寸14.5cm)。上はゆるやかに、下は短く丸く落ちる
BZ, BX, BA = 0.72 * M.H, 0.08, 0.038     # 中心の高さ・横の位置・前への出っ張り(男性版の寸法の単位)
BRX, BRU, BRD = 0.06, 0.085, 0.055       # ふくらみの横・上・下の半径


def bust(o):
    pv = o.location
    for v in o.data.vertices:
        w = v.co + pv
        if w.y <= 0: continue
        dz = w.z - BZ; q = ((abs(w.x) - BX) / BRX) ** 2 + (dz / (BRU if dz > 0 else BRD)) ** 2
        if q >= 1: continue
        f = (1 - q) ** 2 * min(1.0, w.y / 0.03)   # 脇に近い所(前後の厚みが少ない所)は弱く
        v.co += Vector((0.12 * math.copysign(1, w.x), 1, -0.06)).normalized() * BA * f


def part(name, prof, *a, **k):
    b = name.split(".")[0]
    if b in PROF: prof = PROF[b]
    elif b in R: prof = [(r * R[b], z) for r, z in prof]
    elif b in BALL: prof = [(r * BALL[b], z * BALL[b]) for r, z in prof]
    if b in SY: k["sy"] = SY[b]
    if b != "mnq_chest": return _part(name, prof, *a, **k)
    # 胴体は細かく(周48・縦32の輪)してから胸をふくらませる
    prof = [(p.x, p.y) for p in L.catmull([Vector((r, z, 0)) for r, z in prof], 32)]
    sg = M.SEGS; M.SEGS = 48
    try: o = _part(name, prof, *a, **k)
    finally: M.SEGS = sg
    bust(o); return o


def body_mat(name, lines=(), axes="XYZ"):
    # 胴体は前後方向(Y)の格子面を描かない: 胸のふくらみを横切ると丸い輪になるため
    return _mat(name, lines, "XZ" if name.startswith("mnq_chest") else axes)


M.part = part
M.body_mat = body_mat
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
    hz = max((o.matrix_world @ v.co).z for o in objs for v in o.data.vertices)
    print("HEIGHT", round(hz, 4)); assert abs(hz - HF) < 0.01, hz
    col = M.soft_setup(objs)
    reports = [L.topo_report(o) for o in objs]
    for r in reports: print("TOPO", json.dumps(r, ensure_ascii=False))
    L.save(objs + [arm], outdir, reports)
    w = min(width, 1000)
    L.render_six(objs, outdir, samples, w, aspect=1.0)
    M.pose_shots(objs, arm, outdir, samples, w)
    M.contact_shots(objs, arm, outdir, samples, w, col)
    L.render_review(objs, outdir, samples, width, [("hero", (0.62, 0.78, 0.25)), ("side", (0.95, 0.25, 0.12))])
    bad = [r for r in reports if r["FAIL"]]
    if bad: print("TOPO FAIL", [(r["name"], r["FAIL"]) for r in bad]); sys.exit(1)
