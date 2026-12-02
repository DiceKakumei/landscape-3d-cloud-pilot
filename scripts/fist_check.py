import bpy, os, math
from mathutils import Vector
exec(open("scripts/pose_fist2.py", encoding="utf-8").read())
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 4; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 500
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.17
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
w = sc.world or bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.94, .94, .94, 1); sc.world = w
for amt in (1.0,):
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
    for s in "LR": fist(rig, s, amt)
    bpy.context.view_layer.update()
    for s in "LR":
        C = rig.matrix_world @ rig.pose.bones[f"middle1.{s}"].head; sg = 1 if s == "L" else -1
        for vn, d in (("palm", (0, -0.001, -1)), ("knuckle", (sg, -0.3, -0.2)), ("front", (0.3 * sg, -1, 0.3)), ("top", (0, -0.001, 1)), ("pinky", (0, sg, 0.05))):
            dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
            sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
            cam.location = C + Vector((0.02 * sg, 0, 0)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.abspath(f"out/c_{s}_{amt}_{vn}.png"); bpy.ops.render.render(write_still=True)
