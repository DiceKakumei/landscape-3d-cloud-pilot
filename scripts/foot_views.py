# 比較用の正射影: 左足だけが写るように、前/上/底を撮る(上と底は足首の高さ z=0.125 で切る)。foot_all2 の後に exec する
for o in bpy.data.objects:
    if o.type == "MESH" and o.name in ("wire",): o.hide_render = True
for m in body.modifiers:
    if m.type in ("SUBSURF", "DISPLACE"): m.show_render = True
sc.display.shading.color_type = "SINGLE"; cd.ortho_scale = 0.26
cd.clip_start = 0.01; cd.clip_end = 100
C = Vector((0.059, -0.0, 0.08))
for vn, d, clip in (("v_front", (0, -1, 0), None), ("v_back", (0, 1, 0), None), ("v_top", (0, -0.0001, 1), 0.125), ("v_sole", (0, -0.0001, -1), 0.125)):
    dv = Vector(d).normalized(); cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    cd.clip_start = 0.01; cd.clip_end = 100
    if clip is not None:
        dist = abs((clip - C.z)) if dv.z > 0 else abs(clip - C.z)
        if dv.z > 0: cd.clip_start = 3 - (clip - C.z)         # 上から: z>clip を切る
        else: cd.clip_end = 3 + (clip - C.z)                  # 下から: z>clip を切る(奥側)
    sc.render.filepath = os.path.abspath(f"out/{vn}.png"); bpy.ops.render.render(write_still=True)
