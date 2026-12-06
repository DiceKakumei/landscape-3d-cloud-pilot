"""赤い晩餐: 受け取った.blendの中身を書き出す(オブジェクト・変形・寸法・カメラ・描画設定)+カメラ視点と真上の確認画像"""
import bpy, json, os, math
from mathutils import Vector
os.makedirs("out", exist_ok=True)
s = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
info = {"scene": s.name, "camera": s.camera.name if s.camera else None,
        "res": [s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage],
        "engine": s.render.engine, "frame": [s.frame_start, s.frame_end], "objects": []}
for o in s.objects:
    lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
    if o.type == "MESH":
        for c in o.evaluated_get(dg).bound_box:
            w = o.matrix_world @ Vector(c); lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    d = {"name": o.name, "type": o.type, "data": o.data.name if o.data else None,
         "cols": [c.name for c in o.users_collection], "parent": o.parent.name if o.parent else None,
         "loc": [round(x, 4) for x in o.matrix_world.translation], "rot_deg": [round(math.degrees(x), 2) for x in o.matrix_world.to_euler()],
         "scale": [round(x, 4) for x in o.matrix_world.to_scale()], "hide_render": o.hide_render,
         "mods": [m.type for m in o.modifiers]}
    if o.type == "MESH": d["bbox"] = [[round(x, 3) for x in lo], [round(x, 3) for x in hi]]
    if o.type == "CAMERA":
        cd = o.data; d["cam"] = {"lens": cd.lens, "sensor": [cd.sensor_width, cd.sensor_height, cd.sensor_fit], "type": cd.type,
                                 "shift": [cd.shift_x, cd.shift_y], "clip": [cd.clip_start, cd.clip_end]}
    if o.type == "LIGHT": d["light"] = {"type": o.data.type, "energy": o.data.energy}
    info["objects"].append(d)
info["collections"] = {c.name: [o.name for o in c.objects] for c in bpy.data.collections}
info["world"] = s.world.name if s.world else None
json.dump(info, open("out/scene.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(info, ensure_ascii=False)[:20000])
# 確認画像(Workbench・形だけ)
s.render.engine = "BLENDER_WORKBENCH"
s.display.shading.light = "STUDIO"; s.display.shading.color_type = "MATERIAL"
s.render.resolution_percentage = 100
if s.camera:
    s.render.filepath = os.path.abspath("out/cam_view.png"); bpy.ops.render.render(write_still=True)
# 真上
lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
for o in s.objects:
    if o.type == "MESH":
        for c in o.evaluated_get(dg).bound_box:
            w = o.matrix_world @ Vector(c); lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
c = (lo + hi) / 2
cd = bpy.data.cameras.new("top"); cd.type = "ORTHO"; cd.ortho_scale = max(hi.x - lo.x, hi.y - lo.y) * 1.1; cd.clip_end = 1e4
co = bpy.data.objects.new("top", cd); s.collection.objects.link(co); co.location = (c.x, c.y, hi.z + 10)
old = s.camera; s.camera = co; rx, ry = s.render.resolution_x, s.render.resolution_y
s.render.resolution_x = s.render.resolution_y = 1400
s.render.filepath = os.path.abspath("out/top_view.png"); bpy.ops.render.render(write_still=True)
