# 足だけのトゥーン描画(EEVEE): 体と同じマテリアル+輪郭(OL_BD_body)。左足(x>0.003, z<0.14)だけ箱のBooleanで切り出す。平行投影・同縮尺
import bpy, os, math, bmesh
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
body = bpy.data.objects["BD_body"]
def lin(c): return tuple(((v / 255 + 0.055) / 1.055) ** 2.4 if v / 255 > 0.04045 else v / 255 / 12.92 for v in c) + (1.0,)
lit = lin((250, 235, 228)); shade = lin((214, 168, 168))   # 体の肌色(以前の描画から)と、その影色
fm = bpy.data.materials.new("T_skin_foot"); fm.use_nodes = True; nt = fm.node_tree; nt.nodes.clear(); L_ = nt.links
out = nt.nodes.new("ShaderNodeOutputMaterial"); d = nt.nodes.new("ShaderNodeBsdfDiffuse"); d.inputs["Color"].default_value = (1, 1, 1, 1)
s2 = nt.nodes.new("ShaderNodeShaderToRGB"); L_.new(d.outputs[0], s2.inputs[0])
cr = nt.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"; els = cr.color_ramp.elements
els[0].position = 0.0; els[0].color = shade; els[1].position = 0.55; els[1].color = lit; L_.new(s2.outputs[0], cr.inputs[0])
g = nt.nodes.new("ShaderNodeNewGeometry"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); L_.new(g.outputs["Position"], sp.inputs[0])
fz = nt.nodes.new("ShaderNodeMath"); fz.operation = "SUBTRACT"; fz.inputs[0].default_value = 0.14; L_.new(sp.outputs[2], fz.inputs[1])
fz2 = nt.nodes.new("ShaderNodeMath"); fz2.operation = "MULTIPLY"; fz2.use_clamp = True; fz2.inputs[1].default_value = 40.0; L_.new(fz.outputs[0], fz2.inputs[0])   # z<0.10 で影あり、0.14 で影なし(足首でなじませる)
mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; L_.new(fz2.outputs[0], mx.inputs[0]); mx.inputs[6].default_value = lit; L_.new(cr.outputs[0], mx.inputs[7])
e = nt.nodes.new("ShaderNodeEmission"); L_.new(mx.outputs[2], e.inputs["Color"]); L_.new(e.outputs[0], out.inputs[0])
body.data.materials.append(fm); fi = len(body.data.materials) - 1
for p in body.data.polygons:
    if sum(body.data.vertices[v].co.z for v in p.vertices) / len(p.vertices) < 0.14 and abs(body.data.vertices[p.vertices[0]].co.x) > 0.005: p.material_index = fi
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_toes.blend"), copy=True)
KEEP = ("BD_body", "OL_BD_body", "BD_footnail", "BD_crease", "BD_soft")
for o in list(bpy.data.objects):
    if o.name not in KEEP: o.hide_render = True; o.hide_viewport = o.type in ("CURVE", "CURVES", "LIGHT", "CAMERA") or o.hide_viewport
for k, (cx, cy, cz, sx, sy, sz) in enumerate(((-0.5, 0, 0.5, 1.0, 2, 1.2), (0.5, 0, 1.14, 2.0, 4, 2.0))):
    me = bpy.data.meshes.new(f"cutbox{k}"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    cb = bpy.data.objects.new(f"cutbox{k}", me); cb.location = (cx + 0.003, cy, cz); cb.scale = (sx, sy, sz); sc.collection.objects.link(cb); cb.hide_render = True
    for n in KEEP:
        o = bpy.data.objects.get(n)
        if o and n == "OL_BD_body": continue
        if o:
            bo = o.modifiers.new(f"cut{k}", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = cb; bo.solver = "EXACT"
ol = bpy.data.objects["OL_BD_body"]; vg = ol.vertex_groups.new(name="footcut")
vg.add([v.index for v in ol.data.vertices if v.co.x > 0.003 and v.co.z < 0.14], 1.0, "REPLACE")
mk = ol.modifiers.new("footmask", "MASK"); mk.vertex_group = "footcut"
with bpy.context.temp_override(object=ol, active_object=ol): bpy.ops.object.modifier_move_to_index(modifier="footmask", index=0)
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 16; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 700
if sc.world is None: sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True; _bg = sc.world.node_tree.nodes["Background"]; _bg.inputs[0].default_value = (0.55, 0.60, 0.68, 1); _bg.inputs[1].default_value = 1.0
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
