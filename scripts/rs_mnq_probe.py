"""赤い晩餐: マネキンの骨・置き場所・席の位置を書き出す(人物カットの下調べ)"""
import bpy, json, os
from mathutils import Vector
os.makedirs("out", exist_ok=True)
s = bpy.data.scenes["Scene"]
r = {}
rig = bpy.data.objects.get("mannequin_rig")
if rig:
    r["rig"] = {"loc": list(rig.matrix_world.translation), "rot": list(rig.matrix_world.to_euler()), "scale": list(rig.matrix_world.to_scale()),
                "bones": [(b.name, b.parent.name if b.parent else None, [round(x, 3) for x in (rig.matrix_world @ b.head)], [round(x, 3) for x in (rig.matrix_world @ b.tail)]) for b in rig.pose.bones],
                "action": rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None}
for n in ("head_seat", "table_top", "floor", "goblet", "fence_panel"):
    o = bpy.data.objects.get(n)
    if o:
        dg = bpy.context.evaluated_depsgraph_get(); bb = [o.matrix_world @ Vector(c) for c in o.evaluated_get(dg).bound_box]
        r[n] = {"min": [round(min(v[i] for v in bb), 3) for i in range(3)], "max": [round(max(v[i] for v in bb), 3) for i in range(3)],
                "mods": [(m.type, getattr(m, "count", None)) for m in o.modifiers]}
cam = s.camera
r["cam"] = {"name": cam.name, "lens": cam.data.lens}
for f in (1, 60, 120):
    s.frame_set(f); r["cam"][f] = [list(cam.matrix_world.translation), list(cam.matrix_world.to_euler())]
json.dump(r, open("out/mnq.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
