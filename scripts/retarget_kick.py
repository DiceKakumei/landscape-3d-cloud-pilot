"""取り込んだ蹴りをマネキンに移して、v4の蹴りカットと同じ場面・カメラで描く。
引数: -- <mixamo|video> <入力ファイル> <出力フォルダ> <コマ指定(空=全部)> <samples>
どちらの入力も「関節の位置の列」にしてから、同じ処理でマネキンの骨を向ける。"""
import bpy, sys, os, math, json
sys.path.append(os.path.dirname(__file__))
import anim_abys as A
from mathutils import Vector, Matrix, Quaternion

M, X, Y, Z = A.M, A.X, A.Y, A.Z
NAMES = "hip sh el wr kn an toe".split()
DUR = 2.6


def load_video(path):
    d = json.load(open(path))
    ids = dict(sh=(11, 12), el=(13, 14), wr=(15, 16), hip=(23, 24), kn=(25, 26), an=(27, 28), toe=(31, 32), ear=(7, 8))
    raw = [f["w"] for f in d["frames"] if f]
    out = []
    for i in range(len(raw)):   # 前後2コマで平均して震えを取る
        win = raw[max(i - 2, 0):i + 3]
        p = lambda n: sum((Vector((f[n][0], f[n][2], -f[n][1])) for f in win), Vector()) / len(win)
        j = {k + s: p(n) for k, pair in ids.items() for s, n in zip("LR", pair)}
        mid = (j["earL"] + j["earR"]) / 2
        j["headR"] = j["earR"] - j["earL"]
        j["headU"] = j["headR"].cross(p(0) - mid)
        out.append(j)
    return out, d["fps"], 2.5, 0.9   # スロー映像なので2.5倍速。蹴りの頂点は0.9秒


def load_mixamo(path):
    bpy.ops.import_scene.fbx(filepath=os.path.abspath(path))
    src = next(o for o in bpy.context.selected_objects if o.type == "ARMATURE")
    pb = {b.name.split(":")[-1]: b for b in src.pose.bones}
    names = dict(hip="UpLeg", sh="Arm", el="ForeArm", wr="Hand", kn="Leg", an="Foot", toe="ToeBase")
    f0, f1 = (int(v) for v in src.animation_data.action.frame_range)
    fps = bpy.context.scene.render.fps
    out = []
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        p = lambda n: src.matrix_world @ pb[n].head
        j = {k + s: p(side + n) for k, n in names.items() for s, side in (("L", "Left"), ("R", "Right"))}
        j["headU"] = p("HeadTop_End") - p("Head")
        j["headR"] = j["shR"] - j["shL"]
        out.append(j)
    for o in list(bpy.context.selected_objects): bpy.data.objects.remove(o)
    return out, fps, 1.0, 0.7


def kick_peak(seq):
    """片足がもう片方よりいちばん高いコマと、蹴り足の側"""
    i = max(range(len(seq)), key=lambda i: abs(seq[i]["anL"].z - seq[i]["anR"].z))
    return i, "L" if seq[i]["anL"].z > seq[i]["anR"].z else "R"


def lerp_frame(seq, x):
    x = max(0.0, min(x, len(seq) - 1.0))
    i = min(int(x), len(seq) - 2)
    return {k: seq[i][k].lerp(seq[i + 1][k], x - i) for k in seq[0]}


def perp(v, axis):
    return v - axis * (v.dot(axis) / axis.length_squared)


def pose(rig, j, sword, core):
    J, arm = rig.J, rig.arm
    mid = lambda k: (j[k + "L"] + j[k + "R"]) / 2
    up = mid("sh") - mid("hip")
    quat = lambda u, r: (A.frame(u, r) @ A.frame(Z, X).transposed()).to_quaternion()
    Qp = rig.put("pelvis", Quaternion(), quat(up, j["hipR"] - j["hipL"]))
    Qs = rig.put("spine", Qp, quat(up, j["shR"] - j["shL"]))
    look = quat(j["headU"], j["headR"])
    Qn = rig.put("neck", Qs, Qs.slerp(look, 0.5))
    rig.put("head", Qn, look)
    for s, sx in (("L", -1), ("R", 1)):
        a, k, b, t = (j[n + s] for n in ("hip", "kn", "an", "toe"))
        # ひざ・ひじの向き: 曲がっていればその向き、伸びていれば足先(胴の前後)から決める
        bend = perp(k - a, b - a) / 0.05 + (t - b).normalized() * 0.5
        Qt = rig.seg(f"thigh.{s}", Qp, f"hip.{s}", f"kn.{s}", k - a, Y, perp(bend, k - a))
        Qsh = rig.seg(f"shin.{s}", Qt, f"kn.{s}", f"an.{s}", b - k, Y, perp(bend, b - k))
        rig.seg(f"foot.{s}", Qsh, f"an.{s}", f"toe.{s}", t - b, Z, perp(k - b, t - b))
        a, k, b = (j[n + s] for n in ("sh", "el", "wr"))
        bend = perp(k - a, b - a) / 0.05 + Qs @ Vector((0.25 * sx, -0.5, -0.2))
        Qu = rig.seg(f"upper_arm.{s}", Qs, f"sh.{s}", f"el.{s}", k - a, -Y, perp(bend, k - a))
        fore = (b - k).normalized()
        Qf = (A.frame(fore, perp(bend, fore)) @ A.frame(J[f"wr.{s}"] - J[f"el.{s}"], -Y).transposed()).to_quaternion()
        if s == "R":   # 右手は剣を握る(v4の蹴りと同じ持ち方)
            sd = (Qs @ Vector((0.7, -0.35, -0.62))).normalized()   # 外・後ろ下へ逃がす
            c = fore.dot(sd)
            if abs(c) > 0.64:
                sd = fore * math.copysign(0.64, c) + perp(sd, fore).normalized() * math.sqrt(1 - 0.64 ** 2)
            rest_h = A.hand_axes(J, s)[0]
            Qf = (A.frame(fore, sd) @ A.frame(J[f"wr.{s}"] - J[f"el.{s}"], Y).transposed()).to_quaternion()
            rig.put(f"forearm.{s}", Qu, Qf)
            Qh = rig.put(f"hand.{s}", Qf, (A.frame(perp(fore, sd), sd) @ A.frame(rest_h, Y).transposed()).to_quaternion())
            M.curl(arm, s, 75, thumb=34)
            for name, gq in rig.grip.items(): arm.pose.bones[name].rotation_quaternion = gq
        else:
            rig.put(f"forearm.{s}", Qu, Qf)
            rig.put(f"hand.{s}", Qf, Qf)
            M.curl(arm, s, 60, thumb=27)
    bpy.context.view_layer.update()


def place(rig, sword, core, state):
    """低い方の足を床に置き、その足が滑らないように体を動かす"""
    arm, J = rig.arm, rig.J
    pb = arm.pose.bones
    low = {s: min(pb[f"foot.{s}"].head.z - A.ANK, pb[f"foot.{s}"].tail.z - 0.02) for s in "LR"}
    s = min(low, key=low.get)
    local = pb[f"foot.{s}"].head.copy()
    if state:
        prev = state["root"] + state["feet"][s]
        root = Vector((prev.x - local.x, prev.y - local.y, -low[s]))
    else:
        root = Vector((0, 0, -low[s]))
    state.update(root=root, feet={k: pb[f"foot.{k}"].head.copy() for k in "LR"})
    arm.location = root
    h, n = pb["hand.R"], A.hand_axes(J, "R")[1]
    Qh = h.matrix.to_quaternion() @ arm.data.bones["hand.R"].matrix_local.to_quaternion().inverted()
    sword.location = root + h.head + Qh @ (A.hand_axes(J, "R")[0] * A.GRIP_D + n * A.GRIP_N)
    sword.rotation_quaternion = Z.rotation_difference(Qh @ Y)
    sp = pb["spine"]
    Qs = sp.matrix.to_quaternion() @ arm.data.bones["spine"].matrix_local.to_quaternion().inverted()
    core.location = root + sp.head + Qs @ (Vector((0, 0.108, 1.32)) - J["waist"])
    core.scale = (0.8,) * 3


def main():
    kind, path, outdir, frames, samples = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    seq, fps, speed, tkick = (load_mixamo if kind == "mixamo" else load_video)(path)
    ipk, leg = kick_peak(seq)
    d = seq[ipk]["an" + leg] - (seq[ipk]["hipL"] + seq[ipk]["hipR"]) / 2
    turn = Quaternion(Z, math.atan2(d.x, d.y))   # 蹴りが相手(+Y)へ向くように回す
    seq = [{k: turn @ v for k, v in j.items()} for j in seq]
    i0 = max(0.0, ipk - tkick * fps * speed)
    tkick = (ipk - i0) / (fps * speed)
    print("SOURCE frames", len(seq), "fps", fps, "peak", ipk, "leg", leg, "tkick", round(tkick, 2))

    objs, arm = M.build()
    A.stage()
    sword, core = A.make_sword(), A.make_core()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    rig = A.Rig(arm)
    foe_base, foe_arm = A.make_foe()
    foe_rig = A.Rig(foe_arm)

    n = round(DUR * A.FPS)
    state, reach = {}, []
    for f in range(1, n + 1):
        t = (f - 1) / A.FPS
        pose(rig, lerp_frame(seq, i0 + t * fps * speed), sword, core)
        place(rig, sword, core, state)
        if tkick - 0.3 <= t <= tkick + 0.4:
            reach.append((arm.location + arm.pose.bones[f"foot.{leg}"].head, t))
        for pb in arm.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=f)
        for o, paths in ((arm, ("location",)), (sword, ("location", "rotation_quaternion")), (core, ("location", "scale"))):
            for p in paths: o.keyframe_insert(p, frame=f)
    foot, thit = max(reach, key=lambda r: r[0].y)   # 足がいちばん前へ出たコマで当たる
    print("KICK_FOOT", [round(v, 2) for v in foot], "thit", round(thit, 2))
    shot = A.SHOTS[14]
    A.use(A.OPPS[14])
    for f in range(1, n + 1):
        t = (f - 1) / A.FPS
        tt = max(0.0, t - (thit - 0.4))   # 相手は蹴りが当たる瞬間に合わせて反応する
        at = A.sample("at", tt)
        foe_base.location = (at.x + foot.x, at.y + foot.y + 0.15 - 0.78, 0)
        foe_rig.pose(tt, None, None)
        foe_base.keyframe_insert("location", frame=f)
        for pb in foe_arm.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=f)
        for p in ("location", "rotation_euler"): foe_arm.keyframe_insert(p, frame=f)
        A.camera_at(shot, t, cam, Vector())
        for p in ("location", "rotation_euler"): cam.keyframe_insert(p, frame=f)
        cam.data.keyframe_insert("lens", frame=f)

    r = sc.render
    r.engine = "CYCLES"; sc.cycles.transparent_max_bounces = 32; sc.cycles.samples = int(samples); sc.cycles.use_denoising = True; r.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    r.resolution_x, r.resolution_y = 960, 540
    for fr in ([int(x) for x in frames.split(",")] if frames else range(1, n + 1)):
        sc.frame_set(fr)
        r.filepath = os.path.abspath(f"{outdir}/f{fr:04d}.png")
        bpy.ops.render.render(write_still=True)


main()
