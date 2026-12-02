# 甲側の黒い菱形が、メッシュ本体か輪郭(OL_)か: 全部/OLなし/本体のみ/OLのみ で拡大して撮る
import bpy, os, math, json
from mathutils import Vector
exec(open("scripts/pose_fist2.py", encoding="utf-8").read())
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
fist(rig, "L", 1.0); bpy.context.view_layer.update()
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 4; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 500
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.09
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
w = sc.world or bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.94, .94, .94, 1); sc.world = w
C = rig.matrix_world @ rig.pose.bones["middle1.L"].head
vis = {o.name: o.hide_render for o in sc.objects}
def show(f):
    for o in sc.objects:
        if o.type == "MESH": o.hide_render = not f(o.name)
bodies = lambda n: n in ("BD_body",)
for tag, f in (("all", lambda n: n.startswith(("BD_", "OL_BD"))), ("noOL", lambda n: n == "BD_body"), ("olOnly", lambda n: n == "OL_BD_body")):
    show(f)
    for vn, d in (("side", (0, -1, 0)), ("q2", (0.6, 0.5, -0.5)), ("topback", (0.15, -0.5, 1))):
        dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
        sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
        cam.location = C + Vector((0.02, 0, 0)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/d_{tag}_{vn}.png"); bpy.ops.render.render(write_still=True)
json.dump({"objs": [o.name for o in sc.objects if o.type == "MESH" and o.name.startswith(("BD_", "OL_BD"))]}, open("out/fist_diag.json", "w"))
