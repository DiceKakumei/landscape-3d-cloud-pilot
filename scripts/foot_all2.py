# 足本体の整形 → 足指 → 6方向(Workbench)。参照: 足の六面図
import bpy, os, math
from mathutils import Vector
exec(open("scripts/foot_rebuild.py", encoding="utf-8").read())
exec(open("scripts/foot_toes.py", encoding="utf-8").read())
for pb in rig.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update(); cd.ortho_scale = 0.26
for o in bpy.data.objects:
    if o.type == "MESH" and o.name in ("BD_body", "BD_toes"): o.hide_render = False
C = Vector((0.059, 0.0, 0.08))
for vn, d in (("front", (0, -1, 0.1)), ("back", (0, 1, 0.1)), ("left", (1, 0, 0.05)), ("right", (-1, 0, 0.05)), ("top", (0, -0.001, 1)), ("sole", (0, -0.001, -1))):
    dv = Vector(d).normalized(); cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/a_{vn}.png"); bpy.ops.render.render(write_still=True)
