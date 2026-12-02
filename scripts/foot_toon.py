# 足だけのトゥーン描画(EEVEE): 体と同じマテリアル+輪郭(OL_BD_body)。左足(x>0.003, z<0.14)だけ箱のBooleanで切り出す。平行投影・同縮尺
import bpy, os, math, bmesh
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
KEEP = ("BD_body", "OL_BD_body", "BD_footnail", "BD_crease", "BD_soft")
for o in list(bpy.data.objects):
    if o.name not in KEEP: o.hide_render = True; o.hide_viewport = o.type in ("CURVE", "CURVES", "LIGHT", "CAMERA") or o.hide_viewport
for k, (cx, cy, cz, sx, sy, sz) in enumerate(((-0.5, 0, 0.5, 1.0, 2, 1.2), (0.5, 0, 1.14, 2.0, 4, 2.0))):
    me = bpy.data.meshes.new(f"cutbox{k}"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    cb = bpy.data.objects.new(f"cutbox{k}", me); cb.location = (cx + 0.003, cy, cz); cb.scale = (sx, sy, sz); sc.collection.objects.link(cb); cb.hide_render = True
    for n in KEEP:
        o = bpy.data.objects.get(n)
        if o and n != "BD_footnail" or (o and n == "BD_footnail"):
            bo = o.modifiers.new(f"cut{k}", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = cb; bo.solver = "EXACT"
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 16; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 700
if sc.world is None: sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = False; sc.world.color = (0.86, 0.88, 0.92)
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.32; cd.clip_start = 0.01; cd.clip_end = 100
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
C = Vector((0.059, -0.02, 0.06))
for vn, d in (("front", (0, -1, 0)), ("back", (0, 1, 0)), ("left", (1, 0, 0)), ("right", (-1, 0, 0)), ("qf", (-0.7, -1, 0.45)), ("qb", (0.7, 1, 0.45))):
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/toon_{vn}.png"); bpy.ops.render.render(write_still=True)
cd.ortho_scale = 0.13; C2 = Vector((0.06, -0.09, 0.015))
for vn, d in (("zq", (-0.6, -1, 0.5)), ("ztop", (0, -0.0001, 1))):
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = C2 + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/toon_{vn}.png"); bpy.ops.render.render(write_still=True)
