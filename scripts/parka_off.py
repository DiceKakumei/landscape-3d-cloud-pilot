# パーカーを脱ぐ: 腕を下ろした姿で、パーカー(胴+フード)を布シミュレーション。襟の後ろを「取っ手(Empty)」で引いて脱がせ、離して床へ落とす。
# ファスナー・袖口リブ・縁取り・輪郭はパーカー(PK)に Surface Deform で追従。シャツの「パーカーの下で透明だった面」は戻す。静止リグ(アニメは取っ手とピンの強さだけ)。
import bpy, os, math, bmesh, json, time
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
N = 96; sc.render.fps = 24; sc.frame_start = 1; sc.frame_end = N
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def setR(name, R):
    b = rig.data.bones[name]; L = b.matrix_local.to_3x3(); rig.pose.bones[name].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
for s, sg in (("L", 1), ("R", -1)): setR("upper_arm." + s, Matrix.Rotation(-sg * math.radians(-68), 3, "Y"))     # 腕を下ろす(静止)
bpy.context.view_layer.update()
log = {}
# ---- 1) 透明にしていた面を戻す(パーカーの下で見えない面)
for o in bpy.data.objects:
    if o.type != "MESH": continue
    ms = o.data.materials
    for i, m in enumerate(ms):
        if m and m.name == "T_hidden":
            ms[i] = bpy.data.materials["T_body"] if o.name == "BD_body" else (ms[0] if ms[0] and ms[0].name != "T_hidden" else ms[i])
# ---- 2) パーカーの布(PK): パーカー本体+フード3枚をコピーして結合
SRC = ["CL_parka", "CL_hood", "CL_hood_neck", "CL_hood_under"]
cps = []
for n in SRC:
    o = bpy.data.objects[n]; c = o.copy(); c.data = o.data.copy(); c.name = "pk_" + n; c.modifiers.clear(); sc.collection.objects.link(c); cps.append(c)
bpy.ops.object.select_all(action="DESELECT")
for c in cps: c.select_set(True)
bpy.context.view_layer.objects.active = cps[0]; bpy.ops.object.join()
PK = bpy.context.view_layer.objects.active; PK.name = "PK"; PK.hide_render = True; PK.parent = None
PK.matrix_world = Matrix.Identity(4)
vg = PK.vertex_groups.new(name="pull"); n_pull = 0
for v in PK.data.vertices:
    x, y, z = v.co.x, v.co.y, v.co.z
    w = sm((z - 1.27) / 0.08) * sm((0.20 - abs(x)) / 0.05) * sm((y + 0.01) / 0.06)
    if w > 1e-3: vg.add([v.index], w, "REPLACE"); n_pull += 1
log["pk_verts"] = len(PK.data.vertices); log["pull_verts"] = n_pull
am = PK.modifiers.new("Armature", "ARMATURE"); am.object = rig
h = bpy.data.objects.new("pull_handle", None); h.empty_display_type = "PLAIN_AXES"; h.location = (0, 0.05, 1.35); sc.collection.objects.link(h)
hk = PK.modifiers.new("Hook", "HOOK"); hk.object = h; hk.vertex_group = "pull"; hk.matrix_inverse = h.matrix_world.inverted(); hk.center = h.location; hk.strength = 1.0
cl = PK.modifiers.new("Cloth", "CLOTH"); cs = cl.settings
cs.quality = 6; cs.mass = 0.25; cs.tension_stiffness = 25; cs.compression_stiffness = 25; cs.shear_stiffness = 12; cs.bending_stiffness = 1.0
cs.tension_damping = 6; cs.compression_damping = 6; cs.shear_damping = 6; cs.bending_damping = 0.6; cs.air_damping = 1.2
cs.vertex_group_mass = "pull"; cs.pin_stiffness = 1.0
co = cl.collision_settings; co.use_collision = True; co.distance_min = 0.006; co.collision_quality = 3; co.use_self_collision = True; co.self_distance_min = 0.005; co.self_friction = 5.0
cl.point_cache.frame_start = 1; cl.point_cache.frame_end = N
sc.use_gravity = True; sc.gravity = (0, 0, -9.81)
# ---- 3) 衝突体: 体(手を除く)・シャツ・パンツ・床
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
collider("BD_body", "COL_body", True); collider("CL_shirt", "COL_shirt"); collider("CL_pants", "COL_pants")
fl = bpy.data.meshes.new("COL_floor"); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=3.0); bm.to_mesh(fl); bm.free()
fo = bpy.data.objects.new("COL_floor", fl); fo.location = (0, 0.3, 0.0); sc.collection.objects.link(fo); fo.modifiers.new("Collision", "COLLISION"); fo.collision.cloth_friction = 8.0; fo.hide_render = True
# ---- 4) 付属品を PK に追従(Surface Deform。フレーム1=初期の形で結合)
bpy.context.view_layer.update(); sc.frame_set(1)
ACC_PRE = ("CL_facing", "CL_zip", "CL_ziptape", "CL_rib", "CL_cuffrib", "CL_kpocket", "CL_ktop", "CL_hood_rim", "CL_hood_center", "CL_hole")
acc = [o for o in bpy.data.objects if o.type == "MESH" and (o.name in SRC or o.name.startswith(ACC_PRE) or o.name in ("OL_CL_parka", "OL_CL_hood") or o.name.startswith("OL_CL_facing"))]
bound = {}
for o in acc:
    ms = [m for m in o.modifiers if m.type == "SUBSURF"]
    sd = o.modifiers.new("SD", "SURFACE_DEFORM"); sd.target = PK; sd.falloff = 4.0
    with bpy.context.temp_override(object=o, active_object=o): bpy.ops.object.surfacedeform_bind(modifier="SD")
    bound[o.name] = bool(sd.is_bound)
    # SD を Armature の直後・細分化の前へ
    idx = 1 if o.modifiers[0].type == "ARMATURE" else 0
    with bpy.context.temp_override(object=o, active_object=o): bpy.ops.object.modifier_move_to_index(modifier="SD", index=idx)
log["acc_n"] = len(acc); log["acc_unbound"] = [k for k, v in bound.items() if not v]
# ---- 5) アニメ: 取っ手とピンの強さ
def key_h(f, loc): h.location = (0, 0.05 + loc[0], 1.35 + loc[1]); h.keyframe_insert("location", frame=f)
h.location = (0, 0.05, 1.35); h.keyframe_insert("location", frame=1)
key_h(10, (0, 0)); key_h(34, (0.14, -0.12)); key_h(60, (0.26, -0.55)); key_h(66, (0.30, -0.60))
cs.pin_stiffness = 1.0; cs.keyframe_insert("pin_stiffness", frame=62); cs.pin_stiffness = 0.0; cs.keyframe_insert("pin_stiffness", frame=67)
for fc in (h.animation_data.action.fcurves if h.animation_data else []):
    for kp in fc.keyframe_points: kp.interpolation = "BEZIER"
# ---- 6) 描画設定(下着描画と同じ)
SHOWP = ("HR_", "OL_HR_", "N_", "OL_N_", "FC_", "CL_", "OL_CL_")
SHOWN = ("BD_body", "OL_BD_body", "BD_footnail", "BD_crease", "BD_soft", "BD_nail", "BD_nail_line", "EAR", "OL_jaw")
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE"): continue
    if o.name == "PK" or o.name.startswith(("COL_", "pk_")): o.hide_render = True; continue
    o.hide_render = not (o.name in SHOWN or o.name.startswith(SHOWP))
for o in ("CL_parka", "CL_hood", "CL_hood_neck", "CL_hood_under"): bpy.data.objects[o].hide_render = False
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
    sc.frame_set(f)
    for vn, d in VIEWS:
        dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
        sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
        cam.location = C + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/p_{vn}_{f:03d}.png"); bpy.ops.render.render(write_still=True)
    if f % 8 == 0 or f in (1, N):
        ev = PK.evaluated_get(bpy.context.evaluated_depsgraph_get()); zs = [v.co.z for v in ev.data.vertices]; ys = [v.co.y for v in ev.data.vertices]
        stats.append({"f": f, "zmin": round(min(zs), 3), "zmax": round(max(zs), 3), "ymax": round(max(ys), 3), "t": round(time.time() - t0, 1)})
log["stats"] = stats
json.dump(log, open("out/parka_off.json", "w"), ensure_ascii=False, indent=1)
