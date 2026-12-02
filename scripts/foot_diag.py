# 足の現状調査: 骨・メッシュ範囲・シェイプキー、裸足(服を消して)6方向
import bpy, os, json, math
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
info = {"bones": {b.name: [[round(v, 4) for v in b.head_local], [round(v, 4) for v in b.tail_local], b.parent.name if b.parent else None] for b in rig.data.bones if any(k in b.name for k in ("foot", "toe", "shin", "calf", "thigh", "leg", "knee", "ik_"))}}
body = bpy.data.objects["BD_body"]; M = body.matrix_world
info["shape_keys"] = [k.name for k in body.data.shape_keys.key_blocks] if body.data.shape_keys else []
vs = [M @ v.co for v in body.data.vertices if (M @ v.co).z < 0.12]
info["body_low_verts"] = len(vs)
if vs: info["low_bbox"] = [[round(min(v[i] for v in vs), 4) for i in range(3)], [round(max(v[i] for v in vs), 4) for i in range(3)]]
info["objects"] = [(o.name, o.type, len(o.data.vertices) if o.type == "MESH" else 0) for o in bpy.data.objects if o.type == "MESH" and (o.name.startswith("BD_") or "boot" in o.name)]
json.dump(info, open("out/foot_diag.json", "w"), ensure_ascii=False, indent=1)
for o in bpy.data.objects:
    if o.type == "MESH" and o.name not in ("BD_body", "OL_BD_body"): o.hide_render = True
if body.data.shape_keys:
    for k in body.data.shape_keys.key_blocks:
        if k.name == "under_boots": k.value = 0
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 4; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 500
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.4
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
w = sc.world or bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.94, .94, .94, 1); sc.world = w
C = Vector((0.09, 0.0, 0.05))
for vn, d in (("front", (0, -1, 0)), ("back", (0, 1, 0)), ("left", (1, 0, 0)), ("right", (-1, 0, 0)), ("top", (0, -0.001, 1)), ("sole", (0, -0.001, -1))):
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/f_{vn}.png"); bpy.ops.render.render(write_still=True)
