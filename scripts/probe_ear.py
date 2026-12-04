import bpy, os, math
from mathutils import Vector
os.makedirs("out", exist_ok=True)
sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 8; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
line = bpy.data.objects["OL_ear_front"]
for tag, hide in (("after", False), ("before", True)):
    line.hide_render = hide
    for sn, s in (("R", -1), ("L", 1)):
        for a in (0, 25, 45, 65, 90):
            r = math.radians(a); dv = Vector((s * math.sin(r), -math.cos(r), .05)).normalized()
            up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
            sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
            cd.ortho_scale = .16; cam.location = Vector((s * .035, -.02, 1.52)) + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
            sc.render.resolution_x = sc.render.resolution_y = 600
            sc.render.filepath = os.path.abspath(f"out/{tag}_{sn}_{a:02d}.png"); bpy.ops.render.render(write_still=True)
assert len([f for f in os.listdir("out") if f.endswith(".png")]) == 20
