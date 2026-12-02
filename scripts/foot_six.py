# 足だけの六面図(平行投影・同縮尺・足以外は写さない): 評価後メッシュを複製し、左足(x>0.003)かつ z<0.14 だけ残して撮る。foot_all2 の後に exec する
import bmesh
for o in bpy.data.objects:
    if o is not body: o.hide_render = True; o.hide_viewport = o.type in ("CURVE", "CURVES")
body.hide_render = False
for k, (cx, cy, cz, sx, sy, sz) in enumerate(((-0.5, 0, 0.5, 1.0, 2, 1.2), (0.5, 0, 1.14, 2.0, 4, 2.0))):   # 右半分(x<0.003)と z>0.14 を切り落とす箱
    me = bpy.data.meshes.new(f"cutbox{k}"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    cb = bpy.data.objects.new(f"cutbox{k}", me); cb.location = (cx + 0.003, cy, cz); cb.scale = (sx, sy, sz); sc.collection.objects.link(cb); cb.hide_render = True
    bo = body.modifiers.new(f"cut{k}", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = cb; bo.solver = "EXACT"
fo = body
sc.display.shading.color_type = "SINGLE"; sc.display.shading.single_color = (0.95, 0.80, 0.74); cd.ortho_scale = 0.30
C = Vector((0.059, -0.025, 0.07))
for vn, d in (("front", (0, -1, 0)), ("back", (0, 1, 0)), ("left", (1, 0, 0)), ("right", (-1, 0, 0)), ("top", (0, -0.0001, 1)), ("sole", (0, -0.0001, -1))):
    dv = Vector(d).normalized(); cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    cd.clip_start = 0.01; cd.clip_end = 100
    sc.render.filepath = os.path.abspath(f"out/s_{vn}.png"); bpy.ops.render.render(write_still=True)

# 足指の拡大(斜め前・横・上)
cd.ortho_scale = 0.12; C2 = Vector((0.06, -0.09, 0.015))
for vn, d in (("z_q", (0.6, -1, 0.5)), ("z_side", (1, 0, 0.05)), ("z_top", (0, -0.0001, 1)), ("z_q2", (-0.6, -1, 0.5))):
    dv = Vector(d).normalized(); cam.location = C2 + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/{vn}.png"); bpy.ops.render.render(write_still=True)
