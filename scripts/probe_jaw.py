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
def shoot(d, path):
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cd.ortho_scale = .2; cam.location = Vector((0, -.02, 1.52)) + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x = sc.render.resolution_y = 700; sc.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True)
hair = [o for o in bpy.data.objects if o.name.startswith(("HR_", "OL_HR_", "CL_gl", "OL_CL_gl"))]
for o in hair: o.hide_render = True
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE") and not o.hide_render and o.name.startswith(("N_", "OL_N", "OL_jaw", "EAR", "FC_")):
        print("SHOWN", o.name, o.type, [m.name for m in (o.data.materials or [])], [m.type for m in o.modifiers], flush=True)
V = {"q45": (-.6, -.8, .05), "q45L": (.6, -.8, .05), "side": (-1, 0, 0), "front": (0, -1, 0)}
def pas(tag, hide):
    old = {n: bpy.data.objects[n].hide_render for n in hide}
    for n in hide: bpy.data.objects[n].hide_render = True
    for vn, d in V.items(): shoot(d, f"out/{tag}_{vn}.png")
    for n, v in old.items(): bpy.data.objects[n].hide_render = v
pas("all", [])
pas("noear", ["EAR"])
pas("nojaw", ["OL_jaw"])
pas("noline", ["OL_N_head"])
