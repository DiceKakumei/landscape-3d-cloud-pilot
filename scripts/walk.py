# 歩行: その場ループ(walk_loop)と前進版(walk_move)を taiso_toes.blend のリグに付け、3方向を透過で描画して別名保存。前は -y。
import bpy, os, json, math
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
FPS, CYC, STRIDE, DUTY = 30, 32, 0.96, 0.60          # 1周期32コマ(2歩)、2歩で進む距離(m)、足が地面にある割合
SPEED = STRIDE / (CYC / FPS); A = DUTY * STRIDE / 2   # 前進速度 m/s、接地中の足の前後の振れ幅
MOVE_CYC = 5; FLOOR = -0.027
if rig.animation_data: rig.animation_data.action = None       # 体操のアニメを外す(袖の driver は残る)
# 表示する物を指定(taiso_toes.blend は足の作業時の非表示設定のまま保存されている)
SHOWP = ("HR_", "OL_HR_", "N_", "OL_N_", "FC_", "CL_", "OL_CL_")
SHOWN = ("BD_body", "OL_BD_body", "BD_footnail", "BD_crease", "BD_soft", "BD_nail", "BD_nail_line", "EAR", "OL_jaw")
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE"): o.hide_render = o.name == "N_eyes" or not (o.name in SHOWN or o.name.startswith(SHOWP))   # N_eyes は旧い目の板。表示するとまぶたの手前に出る
# ブーツの中の素足は描かない(歩くと靴の甲と先から突き抜ける)
hid = bpy.data.materials["T_hidden"]; nfoot = 0
for o in bpy.data.objects:
    if o.name == "BD_footnail": o.hide_render = True
    if o.name in ("BD_body", "OL_BD_body", "BD_soft", "BD_crease"):
        me = o.data
        if hid.name not in [m.name for m in me.materials if m]: me.materials.append(hid)
        hi = [m.name if m else "" for m in me.materials].index(hid.name)
        for pl in me.polygons:
            if pl.center.z < .20: pl.material_index = hi; nfoot += 1
print("FOOT_HIDDEN", nfoot, flush=True)
nshow = sum(1 for o in sc.objects if o.type in ("MESH", "CURVE") and not o.hide_render); print("SHOW", nshow, flush=True); assert nshow > 100
BLINK = [o.data.shape_keys for o in sc.objects if o.type == "MESH" and o.data.shape_keys and "まばたき" in o.data.shape_keys.key_blocks]
for k in BLINK:
    if k.animation_data: k.animation_data.action = None
    k.key_blocks["まばたき"].value = 0
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
for s in "LR":
    rig.pose.bones["shin." + s].constraints["leg_ik"].influence = 1; rig.pose.bones["foot." + s].constraints["leg_rot"].influence = 1
B = rig.data.bones; L3 = {b.name: b.matrix_local.to_3x3() for b in B}; HEAD = {b.name: b.head_local.copy() for b in B}
assert B["hips"].parent and B["hips"].parent.name == "root" and B["ik_foot.L"].parent.name == "root"
PREV = {}
def setR(n, R):
    q = (L3[n].inverted() @ R @ L3[n]).to_quaternion()
    if n in PREV: q.make_compatible(PREV[n])
    PREV[n] = q; rig.pose.bones[n].rotation_quaternion = q
def setL(n, v): rig.pose.bones[n].location = L3[n].inverted() @ v
RX = lambda d: Matrix.Rotation(math.radians(d), 3, "X"); RY = lambda d: Matrix.Rotation(math.radians(d), 3, "Y"); RZ = lambda d: Matrix.Rotation(math.radians(d), 3, "Z")
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
LEG = (HEAD["shin.L"] - HEAD["thigh.L"]).length + (HEAD["foot.L"] - HEAD["shin.L"]).length
ANK = HEAD["foot.L"]; TOE_Y = HEAD["toe.L"].y - .015; HEEL_Y = ANK.y + .06
STRIKE, OFF = -14.0, 34.0                             # 着地時のつま先上げ、蹴り出しのかかと上げ(度)
def stance(p):                                        # p: 0..DUTY。戻り値: 足首の(前後ずれ dy, 高さ, 足の角度)
    dy = -A + 2 * A * p / DUTY; u = p / DUTY
    if u < .2: ang, py = STRIKE * (1 - sm(u / .2)), HEEL_Y
    elif u < .62: ang, py = 0.0, TOE_Y
    else: ang, py = OFF * ((u - .62) / .38) ** 1.6, TOE_Y
    piv = Vector((0, py, FLOOR)); a = piv + RX(ang) @ (Vector((0, ANK.y, ANK.z)) - piv)
    return a.y - ANK.y + dy, a.z, ang
def foot(p):
    p %= 1.0
    if p < DUTY: return stance(p)
    s = (p - DUTY) / (1 - DUTY); y0, z0, a0 = stance(DUTY - 1e-6); y1, z1, a1 = stance(0.0)
    m = 2 * A / DUTY * (1 - DUTY); s2, s3 = s * s, s * s * s       # 両端の速度を接地中とそろえる
    y = (2*s3 - 3*s2 + 1) * y0 + (s3 - 2*s2 + s) * m + (-2*s3 + 3*s2) * y1 + (s3 - s2) * m
    ang = a0 + (a1 - a0) * sm(s / .8); z = z0 + (z1 - z0) * sm(s) + .055 * math.sin(math.pi * s) ** 1.5
    for py in (TOE_Y, HEEL_Y):                                    # 振り出し中に靴底が床へ入らない高さ
        low = (RX(ang) @ Vector((0, py - ANK.y, FLOOR - ANK.z))).z
        z = max(z, FLOOR - low + .004 * math.sin(math.pi * s))
    return y, z, ang
def pelvis(p):
    c = math.cos(2 * math.pi * p)
    return RZ(-4.5 * c) @ RY(-1.5 * math.sin(2 * math.pi * p)) @ RX(1.0)
def hip_limit(p, Rh, x):                                          # 脚が目標に届く腰の高さの上限
    lim = 9.0
    for s, sx, off in (("L", 1, 0.0), ("R", -1, .5)):
        y, z, _ = foot(p + off); hj = HEAD["hips"] + Rh @ (HEAD["thigh." + s] - HEAD["hips"])
        hor = math.hypot(hj.x + x - sx * ANK.x, hj.y - (ANK.y + y)); lim = min(lim, z + math.sqrt(max((LEG * .998) ** 2 - hor ** 2, .01)) - hj.z)
    return lim
HX = [.016 * math.sin(2 * math.pi * k / CYC) for k in range(CYC)]
LIM = [hip_limit(k / CYC, pelvis(k / CYC), HX[k]) for k in range(CYC)]
HZ = [min(-.036 - .016 * math.cos(4 * math.pi * (k / CYC - .05)), LIM[k]) for k in range(CYC)]
for _ in range(3): HZ = [min(LIM[k], (HZ[k - 1] + 2 * HZ[k] + HZ[(k + 1) % CYC]) / 4) for k in range(CYC)]
def apply(k):
    k %= CYC; p = k / CYC; c = math.cos(2 * math.pi * p)
    Rh = pelvis(p); Rs = RZ(3.5 * c) @ RY(.8 * math.sin(2 * math.pi * p)) @ RX(1.5); Rc = RZ(4.0 * c) @ RX(1.0)
    setR("hips", Rh); setR("spine", Rs); setR("chest", Rc)
    C = Rh @ Rs @ Rc; look = RZ(C.to_euler().z * -57.3 * .5) @ RX(-1.6); setR("neck", look); setR("head", look)
    for s, sx, sw_sign in (("L", 1, -1), ("R", -1, 1)):
        sw = sw_sign * math.cos(2 * math.pi * (p - .03))          # +1 で腕が前
        d = Vector((sx * .25, -(.30 if sw > 0 else .22) * sw, -.96)).normalized()
        e = Vector((sx * .19, d.y - .17 - .20 * max(sw, 0), -.94)).normalized()
        ru = (HEAD["forearm." + s] - HEAD["upper_arm." + s]).normalized(); rf = (HEAD["hand." + s] - HEAD["forearm." + s]).normalized()
        lift = 30 * sm((d.z + .20) / 1.15); Ps = RY(-lift * sx)
        Aq = ru.rotation_difference(d).to_matrix(); setR("shoulder." + s, Ps); setR("upper_arm." + s, Ps.inverted() @ Aq)
        st = (Aq @ rf).normalized(); F = st.rotation_difference(e).to_matrix() @ Aq; setR("forearm." + s, Aq.inverted() @ F)
    for s, sx, off in (("L", 1, 0.0), ("R", -1, .5)):
        y, z, ang = foot(p + off); setL("ik_foot." + s, Vector((sx * ANK.x, ANK.y + y, z)) - HEAD["ik_foot." + s]); setR("ik_foot." + s, RX(ang))
        setR("toe." + s, RX(-max(ang, 0.0) * (1.0 if (p + off) % 1 < DUTY else 1 - sm(((p + off) % 1 - DUTY) / .1))))
        setL("knee." + s, Vector((0, 0, 0)))
    want = Vector((HX[k], 0, HZ[k])); setL("hips", want)
    return {"chest": Rc, "spine": Rs, "hips": Rh, "neck": look, "head": look}, want
# ---- 重力で揺れる部品(タグ・フード・引き手・裾・髪)。3周期ならしてから使うのでループがつながる
GRAVS = [("tag_hang", "tag_aim", (0, -0.060, 1.385), ("chest", "spine", "hips"), 0.20, 0.15), ("hood_sw", "hood_aim", (0, 0.056, 1.418), ("chest", "spine", "hips"), 0.14, 0.25),
         ("zip_hang", "zip_aim", tuple(HEAD.get("zip_hang", (0, 0, 0))), ("hips",), 0.045, 0.5), ("hem_sw", "hem_aim", (0, 0.0, 0.97), ("hips",), 0.15, 0.3)]
for b, l, z in (("hair_back", .15, .3), ("hair_sideL", .12, .3), ("hair_sideR", .12, .3), ("hair_bangs", .06, .3)):
    if b in HEAD: GRAVS.append((b, b + "_aim", tuple(HEAD[b]), ("head", "neck", "chest", "spine", "hips"), l, z))
GRAVS = [g for g in GRAVS if g[0] in HEAD and g[1] in HEAD]
PIV = {g[0]: [] for g in GRAVS}
for k in range(CYC):
    Rs_, want = apply(k)
    for hang, aim, pv, chain, l, zt in GRAVS:
        q = Vector(pv)
        for n in chain: q = HEAD[n] + Rs_[n] @ (q - HEAD[n])
        PIV[hang].append(q + want)
PEND = {}
for hang, aim, pv, chain, l, zt in GRAVS:
    P_ = PIV[hang]; acc = [(P_[(k + 1) % CYC] - 2 * P_[k] + P_[k - 1]) * FPS * FPS for k in range(CYC)]
    ph = [0.0, 0.0]; vel = [0.0, 0.0]; cd = 2 * zt * math.sqrt(9.8 / l); out = [None] * CYC
    for c in range(4):
        for k in range(CYC):
            out[k] = tuple(ph); a0, a1 = acc[k], acc[(k + 1) % CYC]
            for i in range(16):
                a = a0.lerp(a1, i / 16); dt = 1 / FPS / 16
                for j in (0, 1):
                    vel[j] += (-(9.8 / l) * ph[j] - max(-15, min(15, a[j])) / l - cd * vel[j]) * dt; ph[j] = max(-1.0, min(1.0, ph[j] + vel[j] * dt))
    PEND[hang] = out
ANIM = ["root", "hips", "spine", "chest", "neck", "head"] + [f"{n}.{s}" for n in ("shoulder", "upper_arm", "forearm", "ik_foot", "toe", "knee") for s in "LR"] + [g[1] for g in GRAVS]
def pose(f, move):                                                # f は1始まり
    apply(f - 1)
    for hang, aim, pv, chain, l, zt in GRAVS:
        d = Vector((*PEND[hang][(f - 1) % CYC], -1.0)).normalized() * .12; setL(aim, PIV[hang][(f - 1) % CYC] + d - HEAD[aim])
    setL("root", Vector((0, -SPEED * (f - 1) / FPS if move else 0.0, 0)))
def bake(name, n, move):
    PREV.clear(); act = bpy.data.actions.new(name); act.use_fake_user = True
    if not rig.animation_data: rig.animation_data_create()
    rig.animation_data.action = act
    for f in range(1, n + 1):
        pose(f, move)
        for b in ANIM:
            pb = rig.pose.bones[b]; pb.keyframe_insert("rotation_quaternion", frame=f, group=b); pb.keyframe_insert("location", frame=f, group=b)
    for fc in act.layers[0].strips[0].channelbags[0].fcurves:
        m = fc.modifiers.new("CYCLES")
        if fc.data_path == 'pose.bones["root"].location': m.mode_before = m.mode_after = "REPEAT_OFFSET"
    return act
move = bake("walk_move", CYC + 1, True)
solo = [o for o in sc.objects if o.type != "ARMATURE" and not o.hide_viewport]
for o in solo: o.hide_viewport = True                             # 検査中は骨だけ評価(速い)
slip = 0.0; miss = 0.0; first = {}
for f in range(1, CYC * MOVE_CYC + 2):
    sc.frame_set(f)
    for s, off in (("L", 0.0), ("R", .5)):
        ph = ((f - 1) / CYC + off); u = (ph % 1) / DUTY; key = (s, int(ph // 1))
        miss = max(miss, (rig.pose.bones["foot." + s].matrix.translation - rig.pose.bones["ik_foot." + s].matrix.translation).length)
        if .22 < u < .6:
            w = rig.pose.bones["foot." + s].matrix.translation.copy(); first.setdefault(key, w); slip = max(slip, (w - first[key]).length)
for o in solo: o.hide_viewport = False
# ---- 置き去り検査: 1周期後、表示する全頂点がちょうど歩幅ぶん前へ進むこと。進まない部品は骨に付け直す
def stuck():
    pos = {}
    for f in (1, CYC + 1):
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
        for o in sc.objects:
            if o.type not in ("MESH", "CURVE") or o.hide_render: continue
            ev = o.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world
            pos.setdefault(o.name, []).append([M @ v.co for v in me.vertices]); ev.to_mesh_clear()
    bad = {}
    for n, v in pos.items():
        if len(v) < 2 or not v[0]: continue
        k = [i for i, (a, b) in enumerate(zip(*v)) if abs((b - a).y + STRIDE) > .03]
        if k: bad[n] = (len(k), len(v[0]), sum((v[0][i] for i in k), Vector()) / len(k))
    return bad
rig.animation_data.action = move; rig.animation_data.action_slot = move.slots[0]
bad = stuck()
for n, (nk, nall, c) in bad.items():
    o = bpy.data.objects[n]
    print("STUCK", n, nk, nall, [round(x, 3) for x in c], "parent", o.parent.name if o.parent else None, o.parent_type, o.parent_bone, [(m.type) for m in o.modifiers], [x.type for x in o.constraints], flush=True)
rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
for n, (nk, nall, c) in bad.items():
    o = bpy.data.objects[n]; bone = "head" if c.z > 1.35 else "root"
    if any(m.type == "ARMATURE" for m in o.modifiers) and o.type == "MESH":
        free = [v.index for v in o.data.vertices if not any(g.weight > 1e-4 and o.vertex_groups[g.group].name in B for g in v.groups)]
        if free: (o.vertex_groups.get(bone) or o.vertex_groups.new(name=bone)).add(free, 1.0, "REPLACE")
    else:
        M = o.matrix_world.copy(); o.parent = rig; o.parent_type = "BONE"; o.parent_bone = bone; o.matrix_world = M
    bpy.context.view_layer.update()
rig.animation_data.action = move; rig.animation_data.action_slot = move.slots[0]
left = stuck(); print("STUCK_AFTER", {n: v[:2] for n, v in left.items()}, flush=True)
assert not left, "置き去りの部品が残っている"
loop = bake("walk_loop", CYC + 1, False)
sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = CYC * MOVE_CYC
res = {"fps": FPS, "cycle_frames": CYC, "stride_m": STRIDE, "speed_m_s": round(SPEED, 3), "foot_slip_mm": round(slip * 1000, 2),
       "ik_miss_mm": round(miss * 1000, 2), "hip_z_range": [round(min(HZ), 3), round(max(HZ), 3)], "pendulums": [g[0] for g in GRAVS]}
json.dump(res, open("out/walk.json", "w"), indent=1); print("RESULT", res)
# ---- 別シーンへ持ち込む形にまとめる: コレクション CHAR_Girl、全体を動かす空オブジェクト CHAR_move
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
col = bpy.data.collections.new("CHAR_Girl"); sc.collection.children.link(col)
for o in list(sc.objects):
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o)
    if o.type != "ARMATURE": o.hide_viewport = o.hide_render
root = bpy.data.objects.new("CHAR_move", None); root.empty_display_size = .4; col.objects.link(root)
for o in list(col.objects):
    if o != root and o.parent is None: o.parent = root; o.matrix_parent_inverse = Matrix.Identity(4)
rig.animation_data.action = move; rig.animation_data.action_slot = move.slots[0]
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/walk.blend"), copy=True, compress=True)
assert slip < .005 and miss < .01, res                            # 足すべりと届かなさの検査
def setup():
    global sc, sun, cam
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 8; sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 720
    ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
    sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
    cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 1.9
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    VIEWS = {"side": (1, 0, 0), "front": (0, -1, 0), "q45": (-.7, -.7, .12)}
def shoot(d, center, path, scale=1.9):
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale; cam.location = Vector(center) + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True)
VIEWS = {"side": (1, 0, 0), "front": (0, -1, 0), "q45": (-.7, -.7, .12)}
setup()
rig.animation_data.action = loop; rig.animation_data.action_slot = loop.slots[0]
for f in range(1, CYC + 1):
    sc.frame_set(f)
    for vn, d in VIEWS.items(): shoot(d, (0, 0, .83), f"out/{vn}_{f:03d}.png")
    print("rendered", f, flush=True)
# ---- 持ち込み検査: 空のシーンに CHAR_Girl を追加し、向きと位置を変え、2周期目以降を描画
bpy.ops.wm.read_factory_settings(use_empty=True)
path = os.path.abspath("out/walk.blend")
with bpy.data.libraries.load(path) as (src, dst): dst.collections = ["CHAR_Girl"]; dst.actions = ["walk_loop"]
col = dst.collections[0]; bpy.context.scene.collection.children.link(col)
mv = col.objects["CHAR_move"]; mv.location = (2.0, 1.0, 0.0); mv.rotation_euler = (0, 0, math.radians(90))
setup()
for f in (1, 41, 97):                       # 正面向き(-y)を +90度回したので +x へ歩く
    sc.frame_set(f); shoot((0, -1, 0), (2.0 + 1.4, 1.0, .83), f"out/append_{f:03d}.png", 4.2)
print("APPEND OK", flush=True)
