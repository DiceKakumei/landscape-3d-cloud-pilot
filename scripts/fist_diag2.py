# 甲の黒い菱形はどの骨の曲げで出るか: 骨ごとに握りを戻して比べる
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
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.11
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
w = sc.world or bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.94, .94, .94, 1); sc.world = w
def clear_bones(prefixes):
    for pb in rig.pose.bones:
        if pb.name.startswith(prefixes) and pb.name.endswith(".L"): pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
CASES = {"full": (), "noThumb": ("thumb",), "thumbOnly": ("index", "middle", "ring", "pinky"), "indexOnly": ("middle", "ring", "pinky", "thumb"), "pinkyOnly": ("index", "middle", "ring", "thumb"),
         "mcpOnly": None}
for nm, off in CASES.items():
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
    fist(rig, "L", 1.0)
    if off is None:
        for pb in rig.pose.bones:
            if pb.name[:-2].rstrip("123") in ("index", "middle", "ring", "pinky", "thumb") and pb.name[-3] in "23": pb.rotation_quaternion = (1, 0, 0, 0)
    elif off: clear_bones(off)
    bpy.context.view_layer.update(); C = rig.matrix_world @ rig.pose.bones["middle1.L"].head
    for vn, d in (("side", (0, -1, 0.2)), ("front", (0.35, -1, 0.3)), ("topback", (0.1, -0.3, 1))):
        dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
        sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
        cam.location = C + Vector((0.0, 0, 0)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/e_{nm}_{vn}.png"); bpy.ops.render.render(write_still=True)
