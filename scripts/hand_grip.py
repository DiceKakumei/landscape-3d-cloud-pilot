# 握ると指が横に太る(指と指の間が狭まる)。各指の節の曲げ角に比例して、骨の太さ(ローカルX・Z、長さYは据え置き)を増やす driver。
# 曲げ角 = その骨のローカル回転の大きさ(rad)。効きは K(既定12%)、約63°(1.1rad)で満タン。親指は控えめ。
import bpy, os, json, math
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
K = {"index": .12, "middle": .12, "ring": .12, "pinky": .12, "thumb": .08}
def add(nm, s, k):
    for i in (1, 2, 3):
        pb = rig.pose.bones[f"{nm}{i}.{s}"]
        for ch in (0, 2):
            try: pb.driver_remove("scale", ch)
            except Exception: pass
            d = pb.driver_add("scale", ch).driver; d.type = "SCRIPTED"
            for j, ax in enumerate(("ROT_X", "ROT_Y", "ROT_Z")):
                v = d.variables.new(); v.name = "r" + "xyz"[j]; v.type = "TRANSFORMS"
                t = v.targets[0]; t.id = rig; t.bone_target = pb.name; t.transform_type = ax; t.transform_space = "LOCAL_SPACE"
            d.expression = f"1+{k}*min(1,sqrt(rx*rx+ry*ry+rz*rz)/1.1)"
for s in "LR":
    for nm, k in K.items(): add(nm, s, k)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_grip.blend"), copy=True)
# ---- 確認: 開いた手/握った手 × driver あり/なし ----
def setR(name, R):
    b = rig.data.bones[name]; L = b.matrix_local.to_3x3(); rig.pose.bones[name].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
def reset():
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
def fist(s, sx):
    for nm in ("index", "middle", "ring", "pinky"):
        for i, ang in ((1, 60), (2, 70), (3, 45)): setR(f"{nm}{i}.{s}", Matrix.Rotation(math.radians(ang) * sx, 3, "Y"))
    b = rig.data.bones[f"thumb1.{s}"]
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 4; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 600
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.19
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
w = bpy.data.worlds.new("w") if not sc.world else sc.world; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.94, .94, .94, 1); sc.world = w
reset(); bpy.context.view_layer.update()
C = rig.matrix_world @ rig.pose.bones["middle2.L"].head
info = {"center": [round(x, 3) for x in C], "view": {}}
for pose in ("open", "fist"):
    for on in (True, False):
        reset()
        if pose == "fist": fist("L", 1)
        for pb in rig.pose.bones:
            if pb.name.startswith(("index", "middle", "ring", "pinky", "thumb")) and pb.name.endswith(".L"):
                for c in rig.animation_data.drivers if rig.animation_data else []:
                    pass
        if rig.animation_data:
            for fc in rig.animation_data.drivers:
                if "scale" in fc.data_path and any(fc.data_path.startswith(f'pose.bones["{n}') for n in ("index", "middle", "ring", "pinky", "thumb")): fc.mute = not on
        bpy.context.view_layer.update()
        for vn, d in (("top", (0, -0.001, 1)), ("bot", (0, -0.001, -1)), ("q", (0.5, -0.6, -0.5))):
            dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
            sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
            cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.abspath(f"out/g_{pose}_{'on' if on else 'off'}_{vn}.png"); bpy.ops.render.render(write_still=True)
        if pose == "fist":
            info["view"]["fist_" + ("on" if on else "off")] = {n: round(rig.pose.bones[n].scale[0], 3) for n in ("index1.L", "index2.L", "index3.L", "thumb2.L")}
json.dump(info, open("out/hand_grip.json", "w"), indent=1)
