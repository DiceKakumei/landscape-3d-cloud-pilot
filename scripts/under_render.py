# 服(CL_)・ブーツを外した「参照と同じ下着姿」の全身を6方向で描画。足は新しい足(T_skin_foot)。平行投影・同縮尺
import bpy, os, math
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
def lin(c): return tuple(((v / 255 + 0.055) / 1.055) ** 2.4 if v / 255 > 0.04045 else v / 255 / 12.92 for v in c) + (1.0,)
for n in ("BD_body", "OL_BD_body"):
    for m in bpy.data.objects[n].modifiers:
        if m.type == "DISPLACE" and m.name.startswith("under_"): m.show_render = m.show_viewport = False     # 服の下へ引っ込める補正を切る
tb = bpy.data.materials["T_body"]; tb.node_tree.nodes["Mix"].inputs[7].default_value = lin((94, 94, 98))       # 下着の灰色を戻す(元のマスクがそのまま使える)
bd = bpy.data.objects["BD_body"]
for i, m in enumerate(bd.data.materials):
    if m.name == "T_hidden": bd.data.materials[i] = tb                                          # 服の下で透明にしていた面を肌へ戻す
SHOW = ("BD_body", "OL_BD_body", "BD_footnail", "BD_crease", "BD_soft", "BD_nail", "BD_nail_line", "EAR", "OL_jaw")
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE"): continue
    n = o.name; o.hide_render = not (n in SHOW or n.startswith(("HR_", "OL_HR_", "N_", "OL_N_", "FC_", "CL_gl_", "OL_CL_gl_")))
bpy.context.view_layer.update()
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 16; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 1100
sc.world.use_nodes = True; bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0, 0, 0, 1); bg.inputs[1].default_value = 0.0
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 1.9; cd.clip_start = 0.01; cd.clip_end = 100
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
C = Vector((0, 0, 0.85))
for vn, d in (("front", (0, -1, 0)), ("back", (0, 1, 0)), ("left", (1, 0, 0)), ("right", (-1, 0, 0)), ("qf", (-0.7, -1, 0.15)), ("qb", (0.7, 1, 0.15))):
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = C + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/u_{vn}.png"); bpy.ops.render.render(write_still=True)
