# キャラが自分でパーカーを脱ぐ: ①両手で襟の前を持って肩から外す ②反対の手で袖口を持ち、腕を袖から抜く(右→左)。
# 腕は2本ボーンIKを自前で解いて毎フレーム姿勢を与える。手が持つ所は Hook(空の物体=手先)+Cloth のピン(重みはVertexWeightMixのmask_constantで入切)。
import bpy, os, math, bmesh, json, time
from mathutils import Vector, Matrix
NOCLOTH = globals().get("NOCLOTH", False); STEP = globals().get("STEP", 1)
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
N = 132; sc.render.fps = 24; sc.frame_start = 1; sc.frame_end = N
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def setR(name, R):
    b = rig.data.bones[name]; L = b.matrix_local.to_3x3(); rig.pose.bones[name].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
for s, sg in (("L", 1), ("R", -1)): setR("upper_arm." + s, Matrix.Rotation(-sg * math.radians(-68), 3, "Y"))
bpy.context.view_layer.update(); log = {}
def upd(): bpy.context.view_layer.update()
# ---- 1) 透明にしていた面を戻す
for o in bpy.data.objects:
    if o.type != "MESH": continue
    ms = o.data.materials
    for i, m in enumerate(ms):
        if m and m.name == "T_hidden":
            ms[i] = bpy.data.materials["T_body"] if o.name == "BD_body" else (ms[0] if ms[0] and ms[0].name != "T_hidden" else ms[i])
# ---- 2) 腕のIK(自前): 肩→肘→手首を、手先(指先)の目標位置から解いて骨の姿勢を直接与える
SIDE = {"L": 1, "R": -1}; rb = rig.data.bones; pbs = rig.pose.bones
Sj = {s: Vector(rb["upper_arm." + s].head_local) for s in "LR"}
ln = lambda n: (Vector(rb[n].tail_local) - Vector(rb[n].head_local)).length
L1 = {s: ln("upper_arm." + s) for s in "LR"}; L2 = {s: ln("forearm." + s) for s in "LR"}; HL = {s: ln("hand." + s) for s in "LR"}
REST3 = {n: rb[n].matrix_local.to_3x3() for n in rb.keys()}; REST_Y = {n: REST3[n] @ Vector((0, 1, 0)) for n in rb.keys()}
rtip = {s: Vector(pbs["hand." + s].tail) for s in "LR"}
def place(n, head, d):
    M = (REST_Y[n].rotation_difference(d).to_matrix() @ REST3[n]).to_4x4(); M.translation = head; return M
def solve(s, tip, apply=True):
    sx = SIDE[s]; Sv = Sj[s]; pole = Sv + Vector((sx * 0.25, 0.1, -0.6)); T = tip.copy()
    def pose(T):
        v = T - Sv; d = min(v.length, L1[s] + L2[s] - 1e-4); u = v.normalized()
        a = (L1[s] ** 2 - L2[s] ** 2 + d * d) / (2 * d); h = math.sqrt(max(L1[s] ** 2 - a * a, 0))
        pv = pole - Sv; pv -= u * pv.dot(u); w = pv.normalized(); E = Sv + u * a + w * h; Tw = Sv + u * d
        return E, Tw, (Tw - E).normalized()
    for _ in range(4):
        E, Tw, dF = pose(T); T = tip - dF * HL[s]
    E, Tw, dF = pose(T)
    if apply:
        pbs["upper_arm." + s].matrix = place("upper_arm." + s, Sv, (E - Sv).normalized()); upd()
        pbs["forearm." + s].matrix = place("forearm." + s, E, dF); upd()
        M = (REST_Y["forearm." + s].rotation_difference(dF).to_matrix() @ REST3["hand." + s]).to_4x4(); M.translation = Tw; pbs["hand." + s].matrix = M; upd()
    return E, Tw, dF
def cuffpos(s, tip): E, Tw, dF = solve(s, tip, False); return Tw - dF * 0.02
# ---- 3) パーカーの布(PK): パーカー本体+フード3枚をコピーして結合
SRC = ["CL_parka", "CL_hood", "CL_hood_neck", "CL_hood_under"]; cps = []
for n in SRC:
    o = bpy.data.objects[n]; c = o.copy(); c.data = o.data.copy(); c.name = "pk_" + n; c.modifiers.clear(); sc.collection.objects.link(c); cps.append(c)
bpy.ops.object.select_all(action="DESELECT")
for c in cps: c.select_set(True)
bpy.context.view_layer.objects.active = cps[0]; bpy.ops.object.join()
PK = bpy.context.view_layer.objects.active; PK.name = "PK"; PK.parent = None; PK.matrix_world = Matrix.Identity(4)
am = PK.modifiers.new("Armature", "ARMATURE"); am.object = rig
for s in "LR": solve(s, rtip[s])                       # 最初の姿勢(腕を下ろす)
upd(); ev = PK.evaluated_get(bpy.context.evaluated_depsgraph_get()); P0 = [v.co.copy() for v in ev.data.vertices]
G = {}; groups = {}
for s in "LR":
    sx = SIDE[s]
    col = [i for i, p in enumerate(P0) if 0.0 < p.x * sx < 0.11 and 1.12 < p.z < 1.25 and p.y < -0.08]
    low = [i for i, p in enumerate(P0) if p.x * sx > 0.17 and p.z < 1.12]; zm = min(P0[i].z for i in low)
    ring = [i for i in low if P0[i].z < zm + 0.03]
    for nm, idx in (("grip" + s, col), ("cuff" + s, ring)):
        vg = PK.vertex_groups.new(name=nm); vg.add(idx, 1.0, "REPLACE"); groups[nm] = len(idx)
        G[nm] = sum((P0[i] for i in idx), Vector()) / len(idx)
log["groups"] = groups; log["G"] = {k: [round(x, 3) for x in v] for k, v in G.items()}
PK.vertex_groups.new(name="pin")
log["pk_verts"] = len(P0)
# ---- 4) 手先の軌道(キー間は滑らかに補間)
def lw(s, x, y, z): return Vector((SIDE[s] * x, y, z))
def traj(keys):
    def f_(f):
        if f <= keys[0][0]: return keys[0][1].copy()
        for (f0, p0), (f1, p1) in zip(keys, keys[1:]):
            if f <= f1: return p0.lerp(p1, sm((f - f0) / (f1 - f0)))
        return keys[-1][1].copy()
    return f_
FR = {s: lw(s, 0.05, -0.20, 1.18) for s in "LR"}                # 前に出した腕(袖口を持たせる/抜く)
cuffR = cuffpos("R", FR["R"]); cuffL = cuffpos("L", FR["L"])
SIDE_OUT = lambda s: lw(s, 0.22, 0.02, 1.05); AWAY = lambda s: lw(s, 0.27, -0.05, 1.05); EXT = lambda s: lw(s, 0.12, -0.40, 1.32)
keys = {
 "L": [(1, rtip["L"]), (12, G["gripL"]), (26, SIDE_OUT("L")), (28, SIDE_OUT("L")), (46, cuffR), (60, cuffR), (70, AWAY("L")), (72, AWAY("L")), (84, FR["L"]), (86, FR["L"]), (100, EXT("L")), (112, rtip["L"])],
 "R": [(1, rtip["R"]), (12, G["gripR"]), (26, SIDE_OUT("R")), (28, SIDE_OUT("R")), (42, FR["R"]), (46, FR["R"]), (60, EXT("R")), (72, lw("R", 0.20, -0.02, 1.10)), (86, cuffL), (100, cuffL), (106, AWAY("R")), (118, rtip["R"])]}
TJ = {s: traj(keys[s]) for s in "LR"}
tipat = lambda s, f: (lambda E, Tw, dF: Tw + dF * HL[s])(*solve(s, TJ[s](f), False))
# ---- 5) ピン(つかむ所): Hook(手先の空物体)+ピン重み(mask_constantで入切)
hand = {}
for s in "LR":
    h = bpy.data.objects.new("hand_" + s, None); h.empty_display_type = "PLAIN_AXES"; h.location = rtip[s]; sc.collection.objects.link(h); hand[s] = h
GRAB = [("gripL", "L", 12, 10, 13, 27, 30), ("gripR", "R", 12, 10, 13, 27, 30), ("cuffR", "L", 46, 44, 47, 71, 74), ("cuffL", "R", 86, 84, 87, 105, 108)]
for nm, s, fg, on0, on1, off0, off1 in GRAB:
    mx = PK.modifiers.new("Mix_" + nm, "VERTEX_WEIGHT_MIX"); mx.vertex_group_a = "pin"; mx.vertex_group_b = nm; mx.mix_mode = "ADD"; mx.mix_set = "B"; mx.default_weight_a = 0.0
    for f, v in ((on0 - 1, 0.0), (on0, 0.0), (on1, 1.0), (off0, 1.0), (off1, 0.0)): mx.mask_constant = v; mx.keyframe_insert("mask_constant", frame=max(1, f))
    p = tipat(s, fg); hk = PK.modifiers.new("Hook_" + nm, "HOOK"); hk.object = hand[s]; hk.vertex_group = nm; hk.matrix_inverse = Matrix.Translation(-p); hk.center = p
    hk.strength = 0.0; hk.keyframe_insert("strength", frame=max(1, fg - 1)); hk.strength = 1.0; hk.keyframe_insert("strength", frame=fg)
if not NOCLOTH:
    cl = PK.modifiers.new("Cloth", "CLOTH"); cs = cl.settings
    cs.quality = 6; cs.mass = 0.25; cs.tension_stiffness = 25; cs.compression_stiffness = 25; cs.shear_stiffness = 12; cs.bending_stiffness = 1.0
    cs.tension_damping = 6; cs.compression_damping = 6; cs.shear_damping = 6; cs.bending_damping = 0.6; cs.air_damping = 0.8
    cs.vertex_group_mass = "pin"; cs.pin_stiffness = 1.0
    co = cl.collision_settings; co.use_collision = True; co.distance_min = 0.006; co.collision_quality = 3; co.use_self_collision = True; co.self_distance_min = 0.005; co.self_friction = 5.0
    cl.point_cache.frame_start = 1; cl.point_cache.frame_end = N
sc.use_gravity = True; sc.gravity = (0, 0, -9.81)
# ---- 6) 衝突体: 体(手を除く)・シャツ・パンツ・床
def collider(src, name, drop_hands=False):
    o = bpy.data.objects[src]; c = o.copy(); c.data = o.data.copy(); c.name = name; c.modifiers.clear(); c.parent = None; sc.collection.objects.link(c)
    if drop_hands:
        bm = bmesh.new(); bm.from_mesh(c.data); gi = {g.index: g.name for g in c.vertex_groups}; dl = []
        for v in bm.verts:
            for g in c.data.vertices[v.index].groups:
                if gi[g.group].startswith(("hand.", "thumb", "index", "middle", "ring", "pinky", "f_")) and g.weight > 0.3: dl.append(v); break
        bmesh.ops.delete(bm, geom=list(set(dl)), context="VERTS"); bm.to_mesh(c.data); bm.free()
    a = c.modifiers.new("Armature", "ARMATURE"); a.object = rig
    c.modifiers.new("Collision", "COLLISION"); c.collision.thickness_outer = 0.004; c.collision.cloth_friction = 6.0; c.hide_render = True
    return c
if not NOCLOTH:
    collider("BD_body", "COL_body", True); collider("CL_shirt", "COL_shirt"); collider("CL_pants", "COL_pants")
    fl = bpy.data.meshes.new("COL_floor"); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=3.0); bm.to_mesh(fl); bm.free()
    fo = bpy.data.objects.new("COL_floor", fl); fo.location = (0, 0.3, 0.0); sc.collection.objects.link(fo); fo.modifiers.new("Collision", "COLLISION"); fo.collision.cloth_friction = 8.0; fo.hide_render = True
# ---- 7) 描画用: 輪郭(反転した外殻)と細分化
sub0 = bpy.data.objects["CL_parka"].modifiers["sub"]
olm = bpy.data.objects["OL_CL_parka"].data.materials[0]; lnm = [m for m in bpy.data.objects["OL_CL_parka"].modifiers if m.name == "line"]
for _ in range(2): PK.data.materials.append(olm)
so = PK.modifiers.new("Outline", "SOLIDIFY"); so.thickness = abs(lnm[0].strength) if lnm else 0.0016; so.offset = 1.0; so.use_flip_normals = True; so.use_rim = False; so.material_offset = 2
sb = PK.modifiers.new("Subsurf", "SUBSURF"); sb.levels = sub0.levels; sb.render_levels = sub0.render_levels
acc = [o for o in bpy.data.objects if o.type == "MESH" and (o.name in SRC or o.name.startswith(("CL_facing", "CL_zip", "CL_ziptape", "CL_rib", "CL_cuffrib", "CL_kpocket", "CL_ktop", "CL_hood_", "CL_hole", "OL_CL_parka", "OL_CL_hood", "OL_CL_facing")))]
SHOWP = ("HR_", "OL_HR_", "N_", "OL_N_", "FC_", "CL_", "OL_CL_")
SHOWN = ("BD_body", "OL_BD_body", "BD_footnail", "BD_crease", "BD_soft", "BD_nail", "BD_nail_line", "EAR", "OL_jaw")
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE"): continue
    if o.name.startswith(("COL_", "pk_")): o.hide_render = True; continue
    if o.name == "PK": o.hide_render = False; continue
    if o in acc: o.hide_render = True; continue
    o.hide_render = not (o.name in SHOWN or o.name.startswith(SHOWP))
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 8; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 640
sc.world.use_nodes = True; bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0, 0, 0, 1); bg.inputs[1].default_value = 0.0
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 1.9; cd.clip_start = 0.01; cd.clip_end = 100
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
C = Vector((0, 0.1, 0.85)); VIEWS = (("side", (1, 0, 0.05)), ("front", (-0.6, -0.8, 0.15)))
t0 = time.time(); stats = []
for f in range(1, N + 1):
    for s in "LR":
        E, Tw, dF = solve(s, TJ[s](f)); hand[s].location = Tw + dF * HL[s]
    sc.frame_set(f)
    if f % STEP == 0 or f == N:
        for vn, d in VIEWS:
            dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
            sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
            cam.location = C + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.abspath(f"out/p_{vn}_{f:03d}.png"); bpy.ops.render.render(write_still=True)
    if f % 8 == 0 or f in (1, N):
        e2 = PK.evaluated_get(bpy.context.evaluated_depsgraph_get()); zs = [v.co.z for v in e2.data.vertices]
        stats.append({"f": f, "zmin": round(min(zs), 3), "zmax": round(max(zs), 3), "t": round(time.time() - t0, 1), "tipL": [round(x, 3) for x in hand["L"].location], "tipR": [round(x, 3) for x in hand["R"].location]})
log["stats"] = stats
json.dump(log, open("out/parka_off2.json", "w"), ensure_ascii=False, indent=1)
