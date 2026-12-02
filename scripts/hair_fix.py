# 髪の輪郭線(OL_HR_*)も、髪と同じゆれ骨で動かす。輪郭が置き去りで黒く突き出ていた
import bpy, os, json, math
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
HAIR_SW = {"hair_back": (["back", "nape"], 0.85), "hair_sideL": (["sideL"], 0.85), "hair_sideR": (["sideR"], 0.85), "hair_bangs": (["bangs"], 0.85)}
rep = {}
for bone, (names, fr) in HAIR_SW.items():
    hr = [bpy.data.objects["HR_" + n] for n in names]
    wv = [o.matrix_world @ v.co for o in hr for v in o.data.vertices]
    zt = max(c.z for c in wv); zb = min(c.z for c in wv); hh = zt - zb
    pv = rig.matrix_world @ rig.data.bones[bone].head_local
    for n in names:
        o = bpy.data.objects["OL_HR_" + n]; M = o.matrix_world.copy()
        before = [M @ v.co for v in o.data.vertices]
        o.parent_type = "OBJECT"; o.parent_bone = ""; o.parent = rig; o.matrix_parent_inverse = rig.matrix_world.inverted() @ M @ o.matrix_basis.inverted()
        gh = o.vertex_groups.get("head") or o.vertex_groups.new(name="head"); gb = o.vertex_groups.get(bone) or o.vertex_groups.new(name=bone)
        for v in o.data.vertices:
            c = M @ v.co; f_ = sm((pv.z - c.z) / (hh * fr)) if c.z < pv.z else 0.0
            gh.add([v.index], 1 - f_, "REPLACE"); gb.add([v.index], f_, "REPLACE")
        if "hair_sway" not in o.modifiers:
            am = o.modifiers.new("hair_sway", "ARMATURE"); am.object = rig; o.modifiers.move(len(o.modifiers) - 1, 0)
        bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = e.to_mesh()
        mv = max((o.matrix_world @ a.co - b).length for a, b in zip(me.vertices, before)); e.to_mesh_clear()
        rep[n] = {"verts": len(before), "rest_move_mm": round(mv * 1000, 3)}
json.dump(rep, open("out/hair_fix.json", "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_fixed.blend"), copy=True)
# 確認: 前屈の2コマを撮る
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 2; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x, sc.render.resolution_y = 480, 720
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 1.0
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
for f in (569, 621, 300):
    sc.frame_set(f); c = rig.matrix_world @ rig.pose.bones["head"].head
    for tag, d in (("s", (1, 0, 0)), ("f", (0, -1, 0))):
        dv = Vector(d); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
        sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
        cam.location = c + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/fix_{f}_{tag}.png"); bpy.ops.render.render(write_still=True)
