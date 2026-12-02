# 足本体の整形 → 足指 → 6方向(Workbench)。参照: 足の六面図
import bpy, os, math
from mathutils import Vector
exec(open("scripts/foot_rebuild.py", encoding="utf-8").read())
exec(open("scripts/foot_toes.py", encoding="utf-8").read())
exec(open("scripts/foot_nails.py", encoding="utf-8").read())
for pb in rig.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update(); cd.ortho_scale = 0.26
for o in bpy.data.objects:
    if o.type == "MESH" and o.name in ("BD_body", "BD_toes"): o.hide_render = False
C = Vector((0.059, 0.0, 0.08))
for vn, d in (("front", (0, -1, 0.1)), ("back", (0, 1, 0.1)), ("left", (1, 0, 0.05)), ("right", (-1, 0, 0.05)), ("top", (0, -0.001, 1)), ("sole", (0, -0.001, -1))):
    dv = Vector(d).normalized(); cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/a_{vn}.png"); bpy.ops.render.render(write_still=True)

# トポロジー(ケージの線): Subsurf を切った元の面+ワイヤーを重ねて撮る
for m in body.modifiers:
    if m.type in ("SUBSURF", "DISPLACE"): m.show_render = False
wire = body.copy(); wire.data = body.data; wire.name = "wire"; sc.collection.objects.link(wire)
for m in list(wire.modifiers):
    if m.type in ("SUBSURF", "DISPLACE"): wire.modifiers.remove(m)
wm = wire.modifiers.new("w", "WIREFRAME"); wm.thickness = 0.0004; wm.offset = 1.0; wm.use_even_offset = True
sc.display.shading.color_type = "OBJECT"; body.color = (0.93, 0.78, 0.72, 1); wire.color = (0.08, 0.05, 0.12, 1)
cd.ortho_scale = 0.2
for vn, d in (("t_left", (1, 0, 0.05)), ("t_front", (0, -1, 0.35)), ("t_top", (0, -0.001, 1)), ("t_sole", (0, -0.001, -1))):
    dv = Vector(d).normalized(); cam.location = C + Vector((0, -0.02, -0.03)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/{vn}.png"); bpy.ops.render.render(write_still=True)

exec(open("scripts/foot_views.py", encoding="utf-8").read())
exec(open("scripts/foot_boots.py", encoding="utf-8").read())
exec(open("scripts/foot_six.py", encoding="utf-8").read())
