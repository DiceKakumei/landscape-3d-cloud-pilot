# 握りこぶしの候補をいくつか描く(左手)。角度は 付け根(MCP)/第2関節(PIP)/指先(DIP)。薬指・小指は付け根を少し内側へ振る(指が手首の親指側へ集まる)。
import bpy, os, json, math
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
def setR(name, R):
    b = rig.data.bones[name]; L = b.matrix_local.to_3x3(); rig.pose.bones[name].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
def reset():
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
S = "L"
# 内側(人差し指側)へ振る向き: 小指の根元→人差し指の根元の y 方向
yi = rig.data.bones["index1." + S].head_local.y; yp = rig.data.bones["pinky1." + S].head_local.y; TOWARD = 1 if yi > yp else -1
def fist(mcp, pip, dip, conv, thumb):
    reset()
    for nm, (a, b, c) in zip(("index", "middle", "ring", "pinky"), (mcp, pip, dip) if False else zip(mcp, pip, dip)):
        yaw = math.radians(conv.get(nm, 0)) * TOWARD
        setR(f"{nm}1.{S}", Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(math.radians(a), 3, "Y"))
        setR(f"{nm}2.{S}", Matrix.Rotation(math.radians(b), 3, "Y")); setR(f"{nm}3.{S}", Matrix.Rotation(math.radians(c), 3, "Y"))
    b_, t_ = rig.data.bones["thumb1." + S].head_local, rig.data.bones["thumb3." + S].tail_local
    d = (t_ - b_).normalized(); axis = d.cross(Vector((0, 0.5, -1)).normalized()).normalized()
    for i, ang in zip((1, 2, 3), thumb): setR(f"thumb{i}.{S}", Matrix.Rotation(math.radians(ang), 3, "Y") if False else Matrix.Rotation(math.radians(ang), 3, axis))
V = {
 "A": dict(mcp=(75, 80, 85, 85), pip=(95, 100, 100, 95), dip=(55, 60, 60, 60), conv={"ring": 3, "pinky": 8}, thumb=(25, 30, 35)),
 "B": dict(mcp=(85, 90, 92, 92), pip=(105, 108, 108, 105), dip=(65, 68, 68, 68), conv={"ring": 3, "pinky": 8}, thumb=(25, 30, 35)),
 "C": dict(mcp=(85, 90, 92, 92), pip=(105, 108, 108, 105), dip=(65, 68, 68, 68), conv={"ring": 3, "pinky": 8}, thumb=(40, 45, 45)),
 "D": dict(mcp=(85, 90, 92, 92), pip=(105, 108, 108, 105), dip=(65, 68, 68, 68), conv={"ring": 3, "pinky": 8}, thumb=(-30, 30, 30)),
}
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 4; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 500
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.17
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
w = sc.world or bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.94, .94, .94, 1); sc.world = w
reset(); bpy.context.view_layer.update(); C = rig.matrix_world @ rig.pose.bones["middle1." + S].head
info = {"toward": TOWARD, "yi": round(yi, 4), "yp": round(yp, 4)}
for nm, p in V.items():
    fist(**p); bpy.context.view_layer.update()
    for vn, d in (("side", (0, -1, 0)), ("palm", (0, -0.001, -1)), ("q", (0.4, -0.7, -0.6)), ("top", (0, -0.001, 1))):
        dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
        sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
        cam.location = C + Vector((0.02, 0, 0)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/f_{nm}_{vn}.png"); bpy.ops.render.render(write_still=True)
json.dump(info, open("out/fist_try.json", "w"), indent=1)
