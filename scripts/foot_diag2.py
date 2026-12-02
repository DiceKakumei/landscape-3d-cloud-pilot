import bpy, os, json, math
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
res = {}
for o in bpy.data.objects:
    if o.type != "MESH": continue
    M = o.matrix_world; vs = [M @ v.co for v in o.data.vertices]
    if not vs: continue
    res[o.name] = {"n": len(vs), "min": [round(min(v[i] for v in vs), 3) for i in range(3)], "max": [round(max(v[i] for v in vs), 3) for i in range(3)], "hide_render": o.hide_render, "hide_vp": o.hide_get(), "mods": [m.type for m in o.modifiers]}
b = bpy.data.objects["BD_body"]; M = b.matrix_world
foot = [M @ v.co for v in b.data.vertices if (M @ v.co).z < 0.06 and (M @ v.co).x > 0]
res["body_z<0.06_x>0"] = {"n": len(foot), "min": [round(min(v[i] for v in foot), 3) for i in range(3)] if foot else None, "max": [round(max(v[i] for v in foot), 3) for i in range(3)] if foot else None}
res["vgroups_foot"] = [g.name for g in b.vertex_groups if any(k in g.name for k in ("foot", "toe", "shin"))]
json.dump(res, open("out/foot_diag2.json", "w"), ensure_ascii=False, indent=1)
for o in bpy.data.objects:
    if o.type == "MESH" and o.name != "BD_body": o.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "SINGLE"; sc.display.shading.single_color = (0.9, 0.7, 0.6); sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 500
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.32
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
C = Vector((0.06, -0.01, 0.07))
for vn, d in (("front", (0, -1, 0.05)), ("right", (-1, 0, 0.05)), ("left", (1, 0, 0.05)), ("back", (0, 1, 0.05)), ("top", (0, -0.001, 1)), ("sole", (0, -0.001, -1))):
    dv = Vector(d); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/g_{vn}.png"); bpy.ops.render.render(write_still=True)
