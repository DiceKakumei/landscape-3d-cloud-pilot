"""fight.json(fight_choreo.pyの出力=2人の関節位置)をマネキン2体に移して描く。
引数: -- <fight.json> <出力フォルダ> <分割0-7> <コマ指定(空=分割ぶん)> <samples>"""
import bpy, sys, os, json, math
sys.path.append(os.path.dirname(__file__))
import anim_abys as A
from mathutils import Vector, Quaternion

M, X, Y, Z = A.M, A.X, A.Y, A.Z
perp = lambda v, a: v - a * (v.dot(a) / a.length_squared)
UPR = lambda up, r: (A.frame(up, r) @ A.frame(Z, X).transposed()).to_quaternion()


def pose(rig, j, scale, sword):
    J, arm = rig.J, rig.arm
    mid = lambda k: (j[k + "L"] + j[k + "R"]) / 2
    up = mid("sh") - mid("hip")
    Qp = rig.put("pelvis", Quaternion(), UPR(up, j["hipR"] - j["hipL"]))
    Qs = rig.put("spine", Qp, UPR(up, j["shR"] - j["shL"]))
    look = UPR(j["top"] - j["head"], j["shR"] - j["shL"])
    Qn = rig.put("neck", Qs, Qs.slerp(look, 0.5))
    rig.put("head", Qn, look)
    for s, sx in (("L", -1), ("R", 1)):
        a, k, b, t = (j[n + s] for n in ("hip", "kn", "an", "toe"))
        bend = perp(k - a, b - a) / 0.05 + (t - b).normalized() * 0.5
        Qt = rig.seg(f"thigh.{s}", Qp, f"hip.{s}", f"kn.{s}", k - a, Y, perp(bend, k - a))
        Qsh = rig.seg(f"shin.{s}", Qt, f"kn.{s}", f"an.{s}", b - k, Y, perp(bend, b - k))
        rig.seg(f"foot.{s}", Qsh, f"an.{s}", f"toe.{s}", t - b, Z, perp(k - b, t - b))
        a, k, b = (j[n + s] for n in ("sh", "el", "wr"))
        bend = perp(k - a, b - a) / 0.05 + Qs @ Vector((0.25 * sx, -0.5, -0.2))
        Qu = rig.seg(f"upper_arm.{s}", Qs, f"sh.{s}", f"el.{s}", k - a, -Y, perp(bend, k - a))
        fore = (b - k).normalized()
        hd = (j["mid" + s] - b).normalized()
        side = perp(j["idx" + s] - j["pky" + s], hd).normalized()   # 親指側(右手は剣先の向き)
        rest_f, rest_h = J[f"wr.{s}"] - J[f"el.{s}"], A.hand_axes(J, s)[0]
        Qf = (A.frame(fore, side) @ A.frame(rest_f, Y).transposed()).to_quaternion()
        rig.put(f"forearm.{s}", Qu, Qf)
        Qh = rig.put(f"hand.{s}", Qf, (A.frame(hd, side) @ A.frame(rest_h, Y).transposed()).to_quaternion())
        M.curl(arm, s, 70, thumb=31)
        if s == "R":
            for name, gq in rig.grip.items(): arm.pose.bones[name].rotation_quaternion = gq
            held = Qh, side
    bpy.context.view_layer.update()
    # 腰を元の位置(水平)に置き、高さは「いちばん低い所」を床に合わせる(跳んでいる分は元の高さを足す)
    pb = arm.pose.bones
    low = min([min(pb[f"foot.{s}"].head.z - A.ANK, pb[f"foot.{s}"].tail.z - 0.02) for s in "LR"]
              + [pb[n].head.z - 0.08 for n in ("pelvis", "head", "hand.L", "hand.R", "shin.L", "shin.R")])
    air = max(0.0, min([j["an" + s].z - 0.1 * scale for s in "LR"] + [j["toe" + s].z - 0.03 * scale for s in "LR"]
                       + [j[n].z - 0.12 * scale for n in ("hips", "head", "wrL", "wrR", "knL", "knR")]))
    P = pb["pelvis"].head
    arm.location = (j["hips"].x - P.x * scale, j["hips"].y - P.y * scale, -low * scale + air)
    Qh, side = held
    rest_h, n = A.hand_axes(J, "R")[:2]
    sword.location = Vector(arm.location) + (pb["hand.R"].head + Qh @ (rest_h * A.GRIP_D + n * A.GRIP_N)) * scale
    sword.rotation_quaternion = Z.rotation_difference(Qh @ Y)
    return Vector(arm.location) + (pb["spine"].head + Qs @ (Vector((0, 0.108, 1.32)) - J["waist"])) * scale


# カメラ: (開始秒, 基準(mid/A/B), 位置始, 位置終, 注視の高さ, レンズ)。柱がx=±8にあるのでx<7.6
CAMS = [(0.0, "mid", (7.4, -1.0, 1.8), (7.4, 0.0, 1.5), 1.0, 28),
        (2.0, "B", (3.0, -4.2, 0.7), (2.4, -3.6, 0.8), 1.3, 34),
        (4.9, "mid", (7.4, 0.0, 1.2), (6.4, 0.0, 1.2), 1.05, 30),
        (6.5, "mid", (5.4, -2.4, 1.5), (5.8, -1.0, 1.4), 1.1, 38),
        (9.3, "mid", (6.0, 1.8, 0.7), (6.0, 0.8, 0.8), 1.05, 38),
        (11.9, "mid", (7.4, -1.5, 1.8), (7.0, -0.5, 1.5), 1.05, 32),
        (14.2, "A", (3.4, 1.0, 0.7), (2.9, 0.7, 1.0), 1.0, 42),
        (17.6, "mid", (5.6, -2.8, 1.7), (6.0, -1.6, 1.5), 1.05, 36),
        (20.75, "mid", (6.8, -0.8, 0.55), (6.4, 0.6, 0.7), 1.15, 32),
        (23.2, "mid", (4.4, -3.4, 2.4), (3.0, -4.2, 1.8), 0.7, 36)]


def main():
    path, outdir, part, frames, samples = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(outdir, exist_ok=True)
    data = {w: [{k: Vector(v) for k, v in f.items()} for f in fr] for w, fr in json.load(open(path)).items()}
    total = len(data["A"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    objs, arm = M.build()
    A.stage()
    sword, core = A.make_sword(), A.make_core()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    rig = A.Rig(arm)
    foe_base, foe_arm = A.make_foe()
    foe_arm.parent = None; bpy.data.objects.remove(foe_base)
    foe_rig = A.Rig(foe_arm)
    foe_sword = A.make_sword()
    blade = A.mat("foe_blade", (0.9, 0.22, 0.04), rough=0.35, glow=0.9)
    for o in [foe_sword] + list(foe_sword.children): o.data.materials[0] = blade
    SB = 1.18
    foe_arm.scale = (SB,) * 3; foe_sword.scale = (SB,) * 3

    def anchor(kind, i):   # 前後0.4秒の平均でカメラの揺れを抑える
        win = range(max(i - 10, 0), min(i + 11, total))
        whos = "AB" if kind == "mid" else kind
        p = sum((data[w][k]["hips"] for k in win for w in whos), Vector()) / (len(win) * len(whos))
        return Vector((p.x, p.y, 0))

    for i in range(total):
        f, t = i + 1, i / A.FPS
        chest = pose(rig, data["A"][i], 1.0, sword)
        pose(foe_rig, data["B"][i], SB, foe_sword)
        core.location = chest
        core.scale = (0.6 + 2.8 * max(0.0, min((t - 15.4) / 1.0, 1.0, (19.0 - t) / 1.5)),) * 3
        for o in (arm, foe_arm):
            for pb in o.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=f)
            o.keyframe_insert("location", frame=f)
        for o, paths in ((sword, ("location", "rotation_quaternion")), (foe_sword, ("location", "rotation_quaternion")),
                         (core, ("location", "scale"))):
            for p in paths: o.keyframe_insert(p, frame=f)
        k = max(n for n, c in enumerate(CAMS) if c[0] <= t)
        t0, kind, p0, p1, h, lens = CAMS[k]
        t1 = CAMS[k + 1][0] if k + 1 < len(CAMS) else total / A.FPS
        u = (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u)
        base = anchor(kind, i)
        pos = base + Vector(p0).lerp(Vector(p1), u)
        pos.x = min(pos.x, 7.6)
        cam.location = pos
        cam.rotation_euler = (base + Vector((0, 0, h)) - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        for p in ("location", "rotation_euler"): cam.keyframe_insert(p, frame=f)
        cam.data.keyframe_insert("lens", frame=f)

    sc.render.fps = A.FPS; sc.frame_start = 1; sc.frame_end = total
    print("TOTAL", total)
    r = sc.render
    r.engine = "CYCLES"; sc.cycles.transparent_max_bounces = 32; sc.cycles.samples = int(samples); sc.cycles.use_denoising = True; r.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    r.resolution_x, r.resolution_y = 960, 540
    part = int(part)
    for n in ([int(x) for x in frames.split(",")] if frames else range(total * part // 8 + 1, total * (part + 1) // 8 + 1)):
        sc.frame_set(n)
        r.filepath = os.path.abspath(f"{outdir}/f{n:04d}.png")
        bpy.ops.render.render(write_still=True)


main()
