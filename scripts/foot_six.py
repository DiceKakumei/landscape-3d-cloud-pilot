# 足だけの六面図(厳密な平行投影・同縮尺): 明るい灰色のクレイ+ambient occlusion風(cavity)+影、背景は暗い灰色。右足・体・髪は箱のBooleanで切って写さない(左足 x>0.003 かつ z<0.14 だけ)
# カメラ: front=+yから(正面)/back=-yから/left=+xから(左足の外側)/right=-xから(左足の内側)/top/sole。foot_all2 の最後に exec する
import bmesh
from mathutils import Quaternion
FOOT = [o for o in bpy.data.objects if o.name in ("BD_body", "BD_footnail")]
for o in bpy.data.objects:
    if o not in FOOT: o.hide_render = True; o.hide_viewport = o.type in ("CURVE", "CURVES")
for o in FOOT: o.hide_render = False
for k, (cx, cy, cz, sx, sy, sz) in enumerate(((-0.5, 0, 0.5, 1.0, 2, 1.2), (0.5, 0, 1.14, 2.0, 4, 2.0))):
    me = bpy.data.meshes.new(f"cutbox{k}"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    cb = bpy.data.objects.new(f"cutbox{k}", me); cb.location = (cx + 0.003, cy, cz); cb.scale = (sx, sy, sz); sc.collection.objects.link(cb); cb.hide_render = True
    for o in FOOT:
        bo = o.modifiers.new(f"cut{k}", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = cb; bo.solver = "EXACT"
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0.5
sh = sc.display.shading; sh.show_xray = False; sh.light = "STUDIO"; sh.color_type = "SINGLE"; sh.single_color = (0.93, 0.93, 0.95)
sh.show_cavity = True; sh.cavity_type = "BOTH"; sh.cavity_ridge_factor = 0.8; sh.cavity_valley_factor = 1.2; sh.show_shadows = True; sh.shadow_intensity = 0.35
sh.background_type = "VIEWPORT"; sh.background_color = (0.13, 0.14, 0.17)
sc.render.resolution_x = sc.render.resolution_y = 700
if sc.world is None: sc.world = bpy.data.worlds.new("w")
sc.world.color = (0.07, 0.08, 0.11); sh.background_type = "WORLD"
VIEWS = (("front", (0, -1, 0)), ("back", (0, 1, 0)), ("left", (1, 0, 0)), ("right", (-1, 0, 0)), ("top", (0, -0.0001, 1)), ("sole", (0, -0.0001, -1)))
C = Vector((0.059, -0.025, 0.07)); cd.ortho_scale = 0.30; cd.clip_start = 0.01; cd.clip_end = 100
def six(prefix):
    for vn, d in VIEWS:
        dv = Vector(d).normalized(); cam.location = C + dv * 3; q_ = (-dv).to_track_quat("-Z", "Y"); q_ = q_ @ Quaternion((0, 0, 1), math.pi) if vn in ("top", "sole") else q_; cam.rotation_euler = q_.to_euler()   # 上・底は参照と同じ向き(指が下/上)
        sc.render.filepath = os.path.abspath(f"out/{prefix}_{vn}.png"); bpy.ops.render.render(write_still=True)
six("s")
# 斜め前方・斜め後方(足首から指先まで入る)
cd.ortho_scale = 0.32; C4 = Vector((0.059, -0.02, 0.06))
for vn, d in (("o_front", (-0.7, -1, 0.45)), ("o_back", (0.7, 1, 0.45))):
    dv = Vector(d).normalized(); cam.location = C4 + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/{vn}.png"); bpy.ops.render.render(write_still=True)
# かかとの確認
cd.ortho_scale = 0.16; C3 = Vector((0.059, 0.05, 0.05))
for vn, d in (("h_q", (0.7, 1, 0.5)), ("h_low", (0.4, 1, -0.35)), ("h_q2", (-0.7, 1, 0.5)), ("h_back", (0, 1, 0.02))):
    dv = Vector(d).normalized(); cam.location = C3 + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/{vn}.png"); bpy.ops.render.render(write_still=True)
# 足指の拡大
cd.ortho_scale = 0.12; C2 = Vector((0.06, -0.09, 0.015))
for vn, d in (("z_q", (0.6, -1, 0.5)), ("z_side", (1, 0, 0.05)), ("z_top", (0, -0.0001, 1)), ("z_q2", (-0.6, -1, 0.5))):
    dv = Vector(d).normalized(); cam.location = C2 + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/{vn}.png"); bpy.ops.render.render(write_still=True)
# ワイヤーフレームの六面図(Subsurf前のケージ+辺)
for m in body.modifiers:
    if m.type in ("SUBSURF", "DISPLACE"): m.show_render = False
wire = body.copy(); wire.data = body.data; wire.name = "wire6"; sc.collection.objects.link(wire); wire.hide_render = False
for m in list(wire.modifiers):
    if m.type in ("SUBSURF", "DISPLACE"): wire.modifiers.remove(m)
wm = wire.modifiers.new("w", "WIREFRAME"); wm.thickness = 0.00035; wm.offset = 1.0; wm.use_even_offset = True
sh.color_type = "OBJECT"; body.color = (0.93, 0.93, 0.95, 1); wire.color = (0.05, 0.05, 0.1, 1); sh.show_shadows = False; sh.show_cavity = False
C = Vector((0.059, -0.025, 0.07)); cd.ortho_scale = 0.30
six("w")

# 爪あり/なしの切り分け(下から・横から)
wire.hide_render = True
for m in body.modifiers:
    if m.type in ("SUBSURF", "DISPLACE"): m.show_render = True
sh.color_type = "SINGLE"; sh.show_shadows = True; sh.show_cavity = True
nl = bpy.data.objects["BD_footnail"]; cd.ortho_scale = 0.12
for tag, hid in (("n1", False), ("n0", True)):
    nl.hide_render = hid
    for vn, d in (("low", (0.3, -1, -0.5)), ("side", (1, 0, 0.0))):
        dv = Vector(d).normalized(); cam.location = C2 + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/{tag}_{vn}.png"); bpy.ops.render.render(write_still=True)
