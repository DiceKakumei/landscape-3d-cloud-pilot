# 髪の黒い影の原因調べ: 輪郭(OL_HR_*)の親・変形、前屈コマを輪郭あり/なしで撮る
import bpy, os, json, math
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene
info = {o.name: {"parent": o.parent.name if o.parent else None, "ptype": o.parent_type, "pbone": o.parent_bone, "mods": [m.type for m in o.modifiers], "vg": o.vertex_groups.keys()[:4]}
        for o in bpy.data.objects if o.name.startswith("OL_HR") or o.name in ("HR_back", "HR_cap", "hairB")}
json.dump(info, open("out/diag.json", "w"), ensure_ascii=False, indent=1)
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 2; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
sc.render.resolution_x, sc.render.resolution_y = 480, 720
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 1.0
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
def shoot(tag, f, d, c):
    sc.frame_set(f); dv = Vector(d); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = Vector(c) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/{tag}.png"); bpy.ops.render.render(write_still=True)
OLH = [o for o in bpy.data.objects if o.name.startswith("OL_HR")]
for f in (569, 621):
    head = bpy.data.objects["BD_rig"].pose.bones["head"]; c = bpy.data.objects["BD_rig"].matrix_world @ head.head
    sc.frame_set(f); c = bpy.data.objects["BD_rig"].matrix_world @ head.head
    for hide in (False, True):
        for o in OLH: o.hide_render = hide
        shoot(f"hair_{f}_{'nool' if hide else 'ol'}", f, (1, 0, 0), c)
