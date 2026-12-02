import bpy, os, math
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 2; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x, sc.render.resolution_y = 600, 600
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 1.6
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
def shot(tag, d):
    dv = Vector(d); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = Vector((0, 0, 1.45)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/{tag}.png"); bpy.ops.render.render(write_still=True)
for f in (790, 830, 870):
    sc.frame_set(f)
    for mute in (False, True):
        for s in "LR": rig.pose.bones["sleeve." + s].constraints["gravity"].mute = mute
        bpy.context.view_layer.update()
        for vn, d in (("f", (0, -1, 0)), ("l", (1, 0, 0))): shot(f"arm_{f}_{vn}_{'off' if mute else 'on'}", d)
