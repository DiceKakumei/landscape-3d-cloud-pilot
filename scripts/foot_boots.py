# ブーツ着用時の確認: 体(肌色)とブーツ(濃色)を半透明で重ねて撮る。右足も同時に写る。
import json
names = [o.name for o in bpy.data.objects if o.type == "MESH" and ("boot" in o.name.lower() or "shoe" in o.name.lower())]
json.dump({"boot_objects": names, "mods": {n: [m.type for m in bpy.data.objects[n].modifiers] for n in names}}, open("out/boots.json", "w"), ensure_ascii=False)
for o in bpy.data.objects:
    if o.type == "MESH": o.hide_render = not (o.name in ("BD_body",) or o.name in names)
for m in body.modifiers:
    if m.type in ("SUBSURF", "DISPLACE"): m.show_render = True
sc.display.shading.color_type = "OBJECT"; sc.display.shading.show_xray = True; sc.display.shading.xray_alpha = 0.45
body.color = (0.95, 0.7, 0.62, 1)
for n in names: bpy.data.objects[n].color = (0.1, 0.1, 0.3, 1)
cd.ortho_scale = 0.3; C2 = Vector((0.0, -0.0, 0.1))
for vn, d in (("b_front", (0, -1, 0)), ("b_left", (1, 0, 0)), ("b_right", (-1, 0, 0)), ("b_back", (0, 1, 0))):
    dv = Vector(d).normalized(); cam.location = C2 + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/{vn}.png"); bpy.ops.render.render(write_still=True)
