"""時間割JSONどおりに銀髪メガネ少女を動かして描く。
背景がコード組み(set)なら daily_base.blend を開いて実行。アセット庫の背景を使うときは時間割に "bg":"blend名" を書き、
そのblendを開いて実行する(人物は環境変数CHARのblendから足す)。背景はカットごとに1枚(分割番号=plates)、人物は透過で毎コマ描き、cg_compose.py で重ねる。
引数: -- <timeline.json> <FBXのフォルダ> <出力フォルダ> <分割番号(総数は環境変数PARTS)> <コマ指定(空=分割ぶん)> <samples>
時間割: {"fps":24,"dur":秒,"set":"部屋を組むpy(任意)",
  "actor":[{"t":開始秒,"clip":"FBX名","speed":1,"from":0,"loop":false,"at":[x,y],"yaw":度,"blend":0.3,"face":{"微笑み":1},"prop":"can.R"}],   (propは can か phone と持つ手 .L/.R。分割番号=probe は位置の数値だけ出す)
  "cuts":[{"t":開始秒,"pos":[x,y,z],"look":[x,y,z],"lens":50,"to":[x,y,z]}]}   (+Yが奥、人は yaw=0 で -Y を向く)"""
import bpy, sys, os, json, math, random, time
from mathutils import Vector, Quaternion, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
import cg_retarget as T
import cg_hands as H

src, fbx_dir, out, part, only, samples = sys.argv[sys.argv.index("--") + 1:]
TL = json.load(open(src, encoding="utf-8"))
FPS, N = TL["fps"], int(round(TL["dur"] * TL["fps"]))
sc = bpy.context.scene
BG = TL.get("bg")
if BG:
    bg_objects = list(sc.objects)
    bg_colls = list(bpy.context.view_layer.layer_collection.children)
    with bpy.data.libraries.load(os.path.abspath(os.environ["CHAR"])) as (have, take):
        take.collections = ["CHAR_Girl"]
    sc.collection.children.link(take.collections[0])
rig = bpy.data.objects["BD_rig"]
move = bpy.data.objects.get("CHAR_move") or rig
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
    for c in pb.constraints:
        if c.name in ("leg_ik", "leg_rot"): c.influence = 0
move.animation_data_clear(); move.rotation_mode = "XYZ"
R = T.Rig(rig)
CLIPS = {s["clip"]: T.load_clip(os.path.join(fbx_dir, s["clip"] + ".fbx")) for s in TL["actor"]}
sm = lambda x: (lambda c: c * c * (3 - 2 * c))(max(0.0, min(1.0, x)))


def local(seg, t):
    c = CLIPS[seg["clip"]]
    return c, c.at(seg.get("from", 0) + (t - seg["t"]) * seg.get("speed", 1.0), seg.get("loop", False))


def mouth_point():
    """口の位置(リグ座標): 口開きのキーで動く頂点の、いちばん手前あたり"""
    bpy.context.view_layer.update()
    ob = bpy.data.objects["N_head"]; kb = ob.data.shape_keys.key_blocks
    M = rig.matrix_world.inverted() @ ob.matrix_world
    d = [(k.co - b.co).length for k, b in zip(kb["口開き"].data, kb["Basis"].data)]
    pts = [M @ kb["Basis"].data[i].co for i, v in enumerate(d) if v > max(d) * .3]
    front = min(p.y for p in pts)
    near = [p for p in pts if p.y < front + .012]
    m = sum(near, Vector()) / len(near)
    print("MOUTH", [round(v, 3) for v in m], "head", [round(v, 3) for v in R.head["head"]], len(near), flush=True)
    return m


MOUTH = mouth_point()


def solve():
    """全コマの (姿勢, 腰のずれ, 関節位置, 立ち位置, 向き, 表情) を時刻順に解く"""
    segs = sorted(TL["actor"], key=lambda s: s["t"])
    frames, base, yaw, k = [], Vector((0, 0, 0)), 0.0, -1
    for n in range(N):
        t = n / FPS
        while k + 1 < len(segs) and segs[k + 1]["t"] <= t:
            k += 1
            s = segs[k]
            if "at" in s: base = Vector((*s["at"], 0))
            elif frames: base = frames[-1]["root"].copy()
            yaw = math.radians(s.get("yaw", math.degrees(yaw)))
        s = segs[k]
        c, f = local(s, t)
        start = c.at(s.get("from", 0))["hips"]
        d = (f["hips"] - start) * (R.leg / c.leg); d.z = 0
        f["hips"] = Vector((0, 0, f["hips"].z))
        root = base + Quaternion((0, 0, 1), yaw) @ d
        w = sm((t - s["t"]) / s.get("blend", 0.3))
        if k and w < 1 and "at" not in s:
            _, old = local(segs[k - 1], t)
            old["hips"] = Vector((0, 0, old["hips"].z))
            f = T.mix(old, f, w)
        W, hips, P = R.pose(c, f)
        # 大げさな首や胴は弱める(calm)。静止画に見えないように呼吸とわずかな首の揺れを常に足す
        k_ = s.get("calm", 1.0)
        wave_ = lambda per, deg: math.radians(deg) * math.sin(2 * math.pi * t / per)
        W, P = R.adjust(W, P, {b_: k_ for b_ in ("spine", "chest", "neck", "head")},
                        {"chest": Quaternion((1, 0, 0), wave_(3.8, 1.3)),
                         "head": Quaternion((0, 0, 1), wave_(6.1, 2.0)) @ Quaternion((1, 0, 0), wave_(4.7, 1.2))})
        lift = Vector((0, 0, s.get("lift", 0)))   # 座面などに合わせて体ごと上下
        hips += lift; P = {k_: v + lift for k_, v in P.items()}
        H.apply(R, W, P, s, t, MOUTH)
        frames.append(dict(seg=s, W=W, hips=hips, P=P, root=root, yaw=yaw, face=(s.get("face", {}), segs[k - 1].get("face", {}) if k else {}, w)))
    return frames


FR = solve()
if part == "probe":
    # クリップごとの中身: 腰の高さと、手から頭までの距離(どの区間を使うか・どちらの手かを決める)
    for name, c in CLIPS.items():
        for i in range(int(c.dur / .25) + 1):
            W, hips, P = R.pose(c, c.at(i * .25))
            print("PROBE", name, i * .25, "/", round(c.dur, 2), "hipz", round(P["hips"].z, 2), "xy", [round(hips.x, 2), round(hips.y, 2)],
                  *(f"{s_}={(P['middle1.' + s_] - P['head']).length:.2f}" for s_ in "LR"), "relR", [round(v,2) for v in (P['middle1.R']-P['head'])], "relL", [round(v,2) for v in (P['middle1.L']-P['head'])], flush=True)
    # 足音の時刻: 歩きの区間で、足首が下がりきった瞬間
    for side in "LR":
        z = [f["P"]["foot." + side].z for f in FR]
        low = min(z)
        for n in range(1, N):
            if "Walk" in FR[n]["seg"]["clip"] and z[n - 1] > low + .02 >= z[n]: print("STEP", round(n / FPS, 3), side, flush=True)
    for n in range(0, N, 12):
        f = FR[n]; print("HEAD", round(n / FPS, 1), [round(v, 2) for v in f["root"] + Quaternion((0, 0, 1), f["yaw"]) @ f["P"]["head"]], flush=True)
    sys.exit(0)

# 揺れ物(髪・タグ・フード・裾)。daily_lib.py の振り子と同じ式
GRAVS = [("tag_aim", (0, -0.060, 1.385), "chest", .20, .15), ("hood_aim", (0, .056, 1.418), "chest", .14, .25),
         ("zip_aim", tuple(R.head.get("zip_hang", (0, 0, 1))), "hips", .045, .5), ("hem_aim", (0, 0, .97), "hips", .15, .3)]
for b, l in (("hair_back", .15), ("hair_sideL", .12), ("hair_sideR", .12), ("hair_bangs", .06)):
    if b in R.head: GRAVS.append((b + "_aim", tuple(R.head[b]), "head", l, .3))
GRAVS = [g for g in GRAVS if g[0] in R.head]


def pendulum(piv, l, zt):
    ph, vel, out_ = [0.0, 0.0], [0.0, 0.0], []
    cd = 2 * zt * math.sqrt(9.8 / l)
    for k in range(len(piv)):
        a = (piv[k + 1] - 2 * piv[k] + piv[k - 1]) * FPS * FPS if 0 < k < len(piv) - 1 else Vector((0, 0, 0))
        out_.append(tuple(ph))
        for _ in range(16):
            dt = 1 / FPS / 16
            for j in (0, 1):
                vel[j] += (-(9.8 / l) * ph[j] - max(-15, min(15, a[j])) / l - cd * vel[j]) * dt
                ph[j] = max(-1.0, min(1.0, ph[j] + vel[j] * dt))
    return out_


SWING = []
for aim, pv, bone, l, zt in GRAVS:
    piv = [f["root"] + Quaternion((0, 0, 1), f["yaw"]) @ (f["P"][bone] + f["W"][bone] @ (Vector(pv) - R.head[bone])) for f in FR]
    SWING.append((aim, piv, pendulum(piv, l, zt)))

head_keys = bpy.data.objects["N_head"].data.shape_keys
BLINK = [o.data.shape_keys for o in sc.objects if o.type == "MESH" and o.data.shape_keys and "まばたき" in o.data.shape_keys.key_blocks]
for k in BLINK + [head_keys]:
    if k.animation_data: k.animation_data.action = None
rnd, t, blinks = random.Random(1), 1.2, []
while t < TL["dur"]:
    blinks.append(t); t += 2.2 + rnd.random() * 1.8
FACES = {n for s in TL["actor"] for n in s.get("face", {})}


def make_prop(kind):
    """手に持たせる小物。can=185ml缶(直径53mm・高さ104mm)、phone=147x71x8mm"""
    def mat(name, rgb):
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = .45
        return m
    def part_(verts_op, scale, z, m, **kw):
        verts_op(**kw); o = bpy.context.object
        o.scale = scale; o.location = (0, 0, z); bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
        o.data.materials.append(m); return o
    cyl, box = bpy.ops.mesh.primitive_cylinder_add, bpy.ops.mesh.primitive_cube_add
    if kind == "can":
        body = part_(cyl, (1, 1, 1), 0, mat("can_body", (.02, .22, .3)), vertices=32, radius=.0265, depth=.098)
        extra = [part_(cyl, (1, 1, 1), z, mat("can_rim", (.6, .62, .65)), vertices=32, radius=.025, depth=.004) for z in (.051, -.051)]
        extra.append(part_(box, (.0045, .008, .0008), .0538, mat("can_tab", (.45, .47, .5)), size=2))
        extra.append(part_(cyl, (1, 1.5, 1), .0534, mat("can_hole", (.01, .01, .01)), vertices=16, radius=.006, depth=.0006))
        extra[-1].data.transform(Matrix.Translation((0, -.013, 0)))
        extra.append(part_(cyl, (1, 1, 1), .005, mat("can_band", (.8, .75, .6)), vertices=32, radius=.0268, depth=.03))
    else:
        body = part_(box, (.0355, .004, .0735), 0, mat("phone_body", (.03, .035, .05)), size=2)
        bev = body.modifiers.new("r", "BEVEL"); bev.width = .003; bev.segments = 3
        extra = [part_(box, (.014, .001, .014), 0, mat("phone_lens", (.25, .27, .3)), size=2)]
        extra[0].location = (-.017, -.0045, .052)
        scr = part_(box, (.0325, .0004, .069), 0, mat("phone_screen", (.55, .75, 1.0)), size=2)   # 光る画面(顔のほうを向く面)
        scr.location = (0, .0042, 0)
        sm_ = scr.data.materials[0]; bb = next(x for x in sm_.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        bb.inputs["Emission Color"].default_value = (.35, .55, .85, 1); bb.inputs["Emission Strength"].default_value = 1.0
        extra.append(scr)
        for (bx, bz, bw, bh, col) in ((0, .06, .03, .003, (.05, .08, .15)), (-.008, .02, .022, .016, (.9, .93, 1)), (.008, -.015, .022, .016, (.9, .93, 1)), (-.008, -.05, .022, .01, (.9, .93, 1))):
            blk = part_(box, (bw, .0003, bh), 0, mat("phone_ui", col), size=2); blk.location = (bx, .0046, bz); extra.append(blk)
    for o in extra: o.parent = body
    return body


PROPS = {p: make_prop(p.split(".")[0]) for p in {s_["prop"] for s_ in TL["actor"] if s_.get("prop")}}


def hold(ob, kind, side):
    pb = rig.pose.bones; M = rig.matrix_world
    if kind == "phone":   # 両手の間に置き、画面を顔へ向ける
        at = sum((M @ pb[f"{b_}.{s_}"].head for b_ in ("thumb2", "middle2") for s_ in "LR"), Vector()) / 4 + Vector((0, 0, .02))
        y = (M @ pb["head"].head + Vector((0, 0, .08)) - at).normalized()
        z = (Vector((0, 0, 1)) - y * y.z).normalized()
        at = at + y * .015   # 背面に指が回るよう、端末を指の前(顔のほう)へ出す
        ob.matrix_world = Matrix.Translation(at) @ Matrix((y.cross(z), y, z)).transposed().to_4x4()
        return
    h = lambda n: M @ pb[f"{n}.{side}"].head
    along = (h("middle1") - h("hand")).normalized()
    across = (h("index1") - h("pinky1")).normalized()
    palm = across.cross(along).normalized() * (-1 if side == "L" else 1)
    if kind == "phone1":
        # 片手で下げて持つスマホ(調査: リサーチ/2026-12-09_スマホの持ち方.md): 長辺が前腕に沿い、背面が手のひら・指に当たり、画面は手のひらと反対向き
        zz = along; yy = (-palm - zz * (-palm).dot(zz)).normalized(); xx = yy.cross(zz)
        hl = (h("middle1") - h("hand")).length
        at = h("middle1") - along * max(0.0, min(.05, hl - .0735 - .01)) + palm * .010   # 下端が袖口に入らない位置
        ob.matrix_world = Matrix.Translation(at) @ Matrix((xx, yy, zz)).transposed().to_4x4()
        return
    z = (across - palm * across.dot(palm)).normalized(); x = palm
    at = h("middle1") - along * .025 + palm * .031   # 缶を手のひら寄りに
    y = z.cross(x).normalized(); x = y.cross(z)
    at = at + z * GRIP_SHIFT   # 缶の下のほうを握る(飲み口が口に届くように)
    ob.matrix_world = Matrix.Translation(at) @ Matrix((x, y, z)).transposed().to_4x4()


GRIP_SHIFT = TL.get("grip_shift", .04)
REL = {}


def fall_pose(dt):
    """手を離した缶: 離した瞬間の速度で落ち、床で小さく跳ねて数cm転がり、横に寝る"""
    p0, v, q0 = REL["p"], REL["v"], REL["q"]
    land = .0265
    a, b, c = -4.9, v.z, p0.z - land
    tl = (-b - math.sqrt(max(b * b - 4 * a * c, 0))) / (2 * a)
    k = min(dt, tl)
    p = p0 + v * k + Vector((0, 0, -4.9 * k * k))
    p.z = max(p.z, land)
    if dt > tl:   # 1回だけ小さく跳ねて、ころがって止まる
        vz = .3 * abs(v.z - 9.8 * tl); th = 2 * vz / 9.8; u = dt - tl
        p.z = land + (vz * u - 4.9 * u * u if u < th else 0)
        roll = .06 * sm(u / (th + .3)); p.x += roll * (1 if v.x >= 0 else -1) + .01; p.y += roll * .3
    ax = q0 @ Vector((0, 0, 1)); h = Vector((ax.x, ax.y, 0))
    h = h.normalized() if h.length > 1e-3 else Vector((1, 0, 0))
    q = q0.slerp(Vector((0, 0, 1)).rotation_difference(h), sm(k / tl) if tl > 0 else 1)
    return Matrix.Translation(p) @ q.to_matrix().to_4x4()


def make_release():
    seg = next((s_ for s_ in TL["actor"] if "release" in s_), None)
    if not seg: return
    n0 = int(round(seg["release"] * FPS)); mats = []
    for n in (n0 - 1, n0):
        show(n); mats.append(PROPS[seg["prop"]].matrix_world.copy())
    REL.update(p=mats[1].to_translation(), v=(mats[1].to_translation() - mats[0].to_translation()) * FPS * Vector((.25, .25, 1)), q=mats[1].to_quaternion(), t=seg["release"])


def show(n):
    f = FR[n]
    sc.frame_set(1)
    move.location = f["root"]; move.rotation_euler = (0, 0, f["yaw"])
    R.prev.clear()
    R.apply(f["W"], f["hips"])
    inv = Quaternion((0, 0, 1), -f["yaw"])
    for aim, piv, ph in SWING:
        d = Vector((*ph[n], -1.0)).normalized() * .12
        rig.pose.bones[aim].location = R.L[aim].inverted() @ (inv @ (piv[n] + d - f["root"]) - R.head[aim])
    new, old, w = f["face"]
    for name in FACES:
        head_keys.key_blocks[name].value = old.get(name, 0) + (new.get(name, 0) - old.get(name, 0)) * w
    b = max([0.0] + [sm(1 - abs(n / FPS - x) / .12) for x in blinks])
    for k in BLINK:
        k.key_blocks["まばたき"].value = b
    bpy.context.view_layer.update()
    for key, ob in PROPS.items():
        on = f["seg"].get("prop") == key
        for o in [ob, *ob.children]: o.hide_render = not on
        if on: hold(ob, *key.split("."))
        if on and key.startswith("can"):
            f_mouth = move.matrix_world @ (f["P"]["head"] + f["W"]["head"] @ (MOUTH - R.head["head"]))
            top = ob.matrix_world @ Vector((0, 0, .051)); d = (f_mouth - top)
            wgt = sm((.09 - d.length) / .05)   # 口に近い間だけ、残りの隙間を小さく寄せる(最大2.5cm)
            if wgt > 0:
                off = d * wgt
                if off.length > .025: off = off.normalized() * .025
                ob.matrix_world = Matrix.Translation(off) @ ob.matrix_world
            if REL and n / FPS >= REL["t"]:
                ob.matrix_world = fall_pose(n / FPS - REL["t"])


make_release()
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = int(samples)
if not BG:
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
sc.render.resolution_x, sc.render.resolution_y = 960, 540
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.clip_end = 2000; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
if TL.get("set"):
    exec(open(os.path.join(HERE, TL["set"]), encoding="utf-8").read())
CUTS = sorted(TL["cuts"], key=lambda c: c["t"])


def camera(n):
    t = n / FPS
    i = max(i for i, c in enumerate(CUTS) if c["t"] <= t)
    c = CUTS[i]
    end = CUTS[i + 1]["t"] if i + 1 < len(CUTS) else TL["dur"]
    pos = Vector(c["pos"]).lerp(Vector(c.get("to", c["pos"])), sm((t - c["t"]) / (end - c["t"])))
    aim = Vector(c["look"]) - pos
    cam.location = pos; cd.lens = c.get("lens", 50)
    cam.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    d = (-aim).normalized(); side = Vector((0, 0, 1)).cross(d).normalized(); up = d.cross(side)
    sun.rotation_euler = (-(d * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()




def render(path):
    bpy.context.view_layer.update()
    sc.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)


def plate(i, rt):
    """人物を隠して、カットiの背景を1枚(背景blendの色と線の設定のまま。カットごとに別ジョブ)"""
    sun.hide_render = True
    for o in sc.objects:
        if o not in bg_objects and o is not cam: o.hide_render = True
    sc.eevee.use_raytracing = rt
    camera(int(round(CUTS[i]["t"] * FPS)))
    render(f"{out}/plate{i:02d}.png")


def actor_only():
    """背景は抜き(手前の物はそのまま人物を隠す)、背景の光は切って、人物の見た目を保つ"""
    for lc in bg_colls: lc.holdout = True
    for o in bg_objects:
        if o.name in sc.collection.objects: o.is_holdout = True
        if o.type == "LIGHT": o.hide_render = True
    sun.hide_render = False
    sc.render.film_transparent = True
    sc.render.use_compositing = False
    sc.eevee.use_raytracing = False; sc.eevee.use_shadows = False
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0.0
    # 抜きは形だけでいいので材質を1つにまとめる(背景の材質の組み立てが重い)
    flat = bpy.data.materials.new("flat")
    boxes = []
    for o in bg_objects:
        if o.type in ("MESH", "CURVE", "FONT"):
            for slot in o.material_slots: slot.material = flat
        if o.type in ("MESH", "CURVE", "FONT") or o.instance_collection:
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            lo = Vector(map(min, zip(*pts))); hi = Vector(map(max, zip(*pts)))
            boxes.append((o, lo, hi, bool(o.instance_collection), o.hide_render))
    return boxes


def cull(boxes, hips):
    """カメラと人物の間に入りうる物だけ残す(床より下は人物を隠さない)"""
    pts = [cam.location, hips + Vector((0, 0, .9)), hips - Vector((0, 0, .9))]
    lo = Vector(map(min, zip(*pts))) - Vector((.8, .8, 0)); hi = Vector(map(max, zip(*pts))) + Vector((.8, .8, 0))
    for o, a, b, inst, was in boxes:
        near = inst or (b.z > .03 and all(a[i] <= hi[i] and b[i] >= lo[i] for i in range(3)))
        o.hide_render = was or not near


def contact_shadow():
    m = bpy.data.materials.new("contact"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes.new, nt.links.new
    tc = N("ShaderNodeTexCoord"); ln = N("ShaderNodeVectorMath"); ln.operation = "LENGTH"; L(tc.outputs["Object"], ln.inputs[0])
    mr = N("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; L(ln.outputs["Value"], mr.inputs["Value"])
    for k, v in (("From Min", .05), ("From Max", .3), ("To Min", .55), ("To Max", 0.0)): mr.inputs[k].default_value = v
    em = N("ShaderNodeEmission"); em.inputs["Color"].default_value = (.01, .008, .012, 1)
    tr = N("ShaderNodeBsdfTransparent"); mx = N("ShaderNodeMixShader"); o = N("ShaderNodeOutputMaterial")
    L(mr.outputs["Result"], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(em.outputs[0], mx.inputs[2]); L(mx.outputs[0], o.inputs[0])
    m.surface_render_method = "BLENDED"
    me = bpy.data.meshes.new("contact")
    me.from_pydata([(-.32, -.26, 0), (.32, -.26, 0), (.32, .26, 0), (-.32, .26, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(m)
    ob = bpy.data.objects.new("contact", me); sc.collection.objects.link(ob)
    return ob


if BG:
    CONTACT = contact_shadow()
    kinds = {}
    for o in bg_objects: kinds[o.type] = kinds.get(o.type, 0) + 1
    print("BGSET", sc.render.engine, "freestyle", sc.render.use_freestyle, "raytracing", sc.eevee.use_raytracing, "compositing", sc.render.use_compositing, kinds, flush=True)
    sc.render.use_freestyle = False   # 輪郭線はコンポジタで引いている。Freestyleが入っていると非常に遅い
os.makedirs(out, exist_ok=True)
parts = int(os.environ.get("PARTS") or 1)
T0 = time.time()
if part == "canprobe":
    # 缶と口・手の関係を時刻ごとに測る(飲む・置く・捨てる動きの確認用)
    for n in range(0, N, 3):
        f = FR[n]
        if not f["seg"].get("prop"): continue
        show(n)
        ob = next(o for o in PROPS.values() if not o.hide_render)
        top = ob.matrix_world @ Vector((0, 0, .051)); mid = ob.matrix_world @ Vector((0, 0, 0))
        mo = move.matrix_world @ (f["P"]["head"] + f["W"]["head"] @ (MOUTH - R.head["head"]))
        hd = rig.matrix_world @ rig.pose.bones["hand.R"].head
        print("CAN", round(n / FPS, 2), "top-mouth_cm", round((top - mo).length * 100, 1), "mid-mouth_cm", round((mid - mo).length * 100, 1),
              "hand-mid_cm", round((hd - mid).length * 100, 1), "can_xyz", [round(v, 2) for v in mid], "hips", [round(v, 2) for v in f["root"]], "hand_z", round(hd.z, 2), flush=True)
    sys.exit(0)
if part.startswith("plate"):
    plate(int(part[5:].rstrip("rt")), part.endswith("rt"))
    print("PLATE", part, round(time.time() - T0), "s", flush=True)
else:
    boxes = actor_only() if BG else None
    if only.startswith("h,"):   # "h,番号,番号…": 手元を6方向から寄って描く(添削用。背景なし・640x640、h<コマ>_<方向>.png)
        for o in bg_objects: o.hide_render = True
        CONTACT.hide_render = True
        sc.render.resolution_x = sc.render.resolution_y = 640
        pb = rig.pose.bones; M = rig.matrix_world
        VIEWS = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (1, 0, 0), "right": (-1, 0, 0), "top": (0, 0, 1), "bottom": (0, 0, -1)}
        for n in [int(x) - 1 for x in only.split(",")[1:]][int(part)::parts]:
            show(n); f = FR[n]; q = Quaternion((0, 0, 1), f["yaw"])
            hands = [M @ pb["hand." + s_].head for s_ in "LR"]
            on = [o for o in PROPS.values() if not o.hide_render]
            near = [o.matrix_world.to_translation() for o in on if min((o.matrix_world.to_translation() - h_).length for h_ in hands) < .2]
            tgt = near[0] if near else (hands[0] + hands[1]) / 2
            dist = .6 if (not near or (hands[0] - hands[1]).length < .3 and len(on) and "phone" in next(k for k, v in PROPS.items() if v is on[0])) else .5
            for name, v in VIEWS.items():
                w = q @ Vector(v); cam.location = tgt + w * dist; cd.lens = 70
                aim = tgt - cam.location
                cam.rotation_euler = (Quaternion((0, 0, 1), f["yaw"]) @ Quaternion((1, 0, 0), 0 if name == "top" else math.pi)).to_euler() if name in ("top", "bottom") else aim.to_track_quat("-Z", "Y").to_euler()
                d_ = (-aim).normalized(); sd = Vector((0, 0, 1)).cross(d_); sd = sd.normalized() if sd.length > 1e-3 else Vector((1, 0, 0)); up_ = d_.cross(sd)
                sun.rotation_euler = (-(d_ * .75 + sd * .3 + up_ * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
                render(f"{out}/h{n + 1:04d}_{name}.png")
            print("HANDS", n + 1, flush=True)
        sys.exit(0)
    if "-" in only:   # "217-312" はその範囲を分割数で手分け(1カットだけの描き直し)
        lo_, hi_ = map(int, only.split("-")); todo = range(lo_ - 1 + int(part), hi_, parts)
    else:
        if only.startswith("s,"):   # "s,12,24,..." は番号の列を分割数で手分け(添削用のコマだけを並列で描く)
            todo = [int(x) - 1 for x in only.split(",")[1:]][int(part)::parts]
        else:
            todo = [int(x) - 1 for x in only.split(",")] if only else range(int(part), N, parts)
    for n in todo:
        T0 = time.time()
        show(n); camera(n)
        if BG:
            h = move.location + Quaternion((0, 0, 1), FR[n]["yaw"]) @ FR[n]["P"]["hips"]
            CONTACT.location = (h.x, h.y, .016)
            cull(boxes, h)
        render(f"{out}/{'g' if BG else 'f'}{n + 1:04d}.png")
        print("TIME", n + 1, round(time.time() - T0, 1), "s", flush=True)
        pb = rig.pose.bones
        # 移し替えの点検: 解いた足首の位置と、実際の骨の位置のずれ
        miss = max((pb["foot." + s].head - FR[n]["P"]["foot." + s]).length for s in "LR")
        print("FRAME", n + 1, "ankle_miss_mm", round(miss * 1000, 1), "foot_z", [round(pb["foot." + s].head.z, 3) for s in "LR"], flush=True)
