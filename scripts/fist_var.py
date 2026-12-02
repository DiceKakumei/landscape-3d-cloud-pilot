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
VAR = {"A": ((85,90,92,92),(88,90,90,88),(50,48,50,50)), "B": ((85,90,92,92),(98,100,100,96),(58,56,58,58)), "C": ((88,92,94,94),(105,106,106,104),(65,63,65,65))}
for vn_, (m, p, dd) in VAR.items():
    FING["mcp"], FING["pip"], FING["dip"] = m, p, dd
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
    fist(rig, "L", 1.0); bpy.context.view_layer.update()
    C = rig.matrix_world @ rig.pose.bones["middle1.L"].head
    for vn, d in (("palm", (0, -0.001, -1)), ("thumbside", (0, -1, 0.05)), ("pinkyside", (0, 1, 0.05)), ("back", (0, -0.001, 1)), ("knuckle", (1, -0.3, -0.2))):
        dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
        sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
        cam.location = C + Vector((0.02, 0, 0)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/v_{vn_}_{vn}.png"); bpy.ops.render.render(write_still=True)
