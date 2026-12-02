# T字ポーズを0°として、腕を -90°(真下)〜+90°(真上)の範囲で上げ下げする。袖のたるみの確認用(前・後ろ・斜め前の3方向)
import bpy, os, json, math
from mathutils import Vector, Matrix, Quaternion
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None          # 体操のアニメは外す(袖の driver は残す)
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
FPS, SEC = 12, 8; N = FPS * SEC
def setR(name, R):                                                # R は骨格空間の回転
    b = rig.data.bones[name]; L = b.matrix_local.to_3x3(); rig.pose.bones[name].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 2; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 540
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 1.5
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
VIEWS = {"front": (0, -1, 0), "back": (0, 1, 0), "q45": (0.7, -0.7, 0)}
angles = []
for k in range(N):
    th = 90.0 * math.sin(2 * math.pi * k / N); angles.append(round(th, 1)); a = math.radians(th)
    lift = math.radians(25) * max(0.0, th) / 90.0                  # 上げる時は肩も少し上がる
    for s, sg in (("L", 1), ("R", -1)):
        setR("upper_arm." + s, Matrix.Rotation(-sg * a, 3, "Y")); setR("shoulder." + s, Matrix.Rotation(-sg * lift, 3, "Y"))
    bpy.context.view_layer.update()
    for vn, d in VIEWS.items():
        dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
        sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
        cam.location = Vector((0, 0, 1.35)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/{vn}_{k:04d}.png"); bpy.ops.render.render(write_still=True)
json.dump({"fps": FPS, "angles": angles}, open("out/angles.json", "w"))
