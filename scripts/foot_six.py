# 足だけの六面図(平行投影・同縮尺・足以外は写さない): 評価後メッシュを複製し、左足(x>0.003)かつ z<0.14 だけ残して撮る。foot_all2 の後に exec する
import bmesh
dg = bpy.context.evaluated_depsgraph_get(); parts = []
for nm in ("BD_body", "BD_nail", "BD_nail_line"):
    o = bpy.data.objects.get(nm)
    if not o: continue
    ev = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev); me.transform(o.matrix_world); parts.append(me)
bm = bmesh.new()
for me in parts: bm.from_mesh(me)
for pl, nr in (((0.003, 0, 0), (1, 0, 0)), ((0, 0, 0.14), (0, 0, -1))):   # nr 側を残す
    g = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=g, plane_co=pl, plane_no=nr, clear_inner=True)
fm = bpy.data.meshes.new("footonly"); bm.to_mesh(fm); bm.free()
fo = bpy.data.objects.new("footonly", fm); sc.collection.objects.link(fo)
for p in fm.polygons: p.use_smooth = True
for o in bpy.data.objects:
    if o.type == "MESH" and o is not fo: o.hide_render = True
fo.hide_render = False
sc.display.shading.color_type = "SINGLE"; sc.display.shading.single_color = (0.95, 0.80, 0.74); cd.ortho_scale = 0.30
C = Vector((0.059, -0.025, 0.07))
for vn, d in (("front", (0, -1, 0)), ("back", (0, 1, 0)), ("left", (1, 0, 0)), ("right", (-1, 0, 0)), ("top", (0, -0.0001, 1)), ("sole", (0, -0.0001, -1))):
    dv = Vector(d).normalized(); cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    cd.clip_start = 0.01; cd.clip_end = 100
    sc.render.filepath = os.path.abspath(f"out/s_{vn}.png"); bpy.ops.render.render(write_still=True)
