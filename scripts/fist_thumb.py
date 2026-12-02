# 握りこぶし(左手): 指は B 案(付け根85-92°/第2関節105-108°/指先65-68°、薬指3°・小指8°を内側へ振る)。
# 親指は、先端(パッド)が「曲げた人差し指と中指の中節の背側」に載るよう、3本の骨の回転(各3軸)を数値探索で決める。
import bpy, os, json, math, random
from mathutils import Vector, Matrix
random.seed(1)
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
if rig.animation_data: rig.animation_data.action = None
S = "L"; B = rig.data.bones
def L3(n): return B[n].matrix_local.to_3x3()
def setR(name, R):
    rig.pose.bones[name].rotation_quaternion = (L3(name).inverted() @ R @ L3(name)).to_quaternion()
def reset():
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
yi = B["index1." + S].head_local.y; yp = B["pinky1." + S].head_local.y; TOWARD = 1 if yi > yp else -1
FING = dict(mcp=(85, 90, 92, 92), pip=(105, 108, 108, 105), dip=(65, 68, 68, 68)); CONV = {"ring": 3, "pinky": 8}
SPLAY = {}
def fingers():
    # 曲げ軸は指ごとの向き(開いた時の広がり)に垂直な軸 = ẑ×d。付け根で、広がりの60%を内側へ戻す(握ると指が揃う)
    for k, nm in enumerate(("index", "middle", "ring", "pinky")):
        d = (B[f"{nm}3.{S}"].tail_local - B[f"{nm}1.{S}"].head_local); d.z = 0; d.normalize()
        ax = Vector((0, 0, 1)).cross(d).normalized(); phi = math.atan2(d.y, d.x) * (1 if d.x > 0 else -1); SPLAY[nm] = round(math.degrees(phi), 1)
        yaw = -(math.atan2(d.y, d.x) - (0 if d.x > 0 else math.pi)) * .6 if d.x > 0 else 0
        setR(f"{nm}1.{S}", Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(math.radians(FING["mcp"][k]), 3, ax))
        setR(f"{nm}2.{S}", Matrix.Rotation(math.radians(FING["pip"][k]), 3, ax)); setR(f"{nm}3.{S}", Matrix.Rotation(math.radians(FING["dip"][k]), 3, ax))
exec(open('scripts/pose_fist2.py',encoding='utf-8').read())
reset(); fist(rig, S, 1.0); bpy.context.view_layer.update()
W = rig.matrix_world
def pt(n, t): pb = rig.pose.bones[n]; return W @ (pb.head.lerp(pb.tail, t))
mi, mm = pt(f"index2.{S}", .5), pt(f"middle2.{S}", .5)
a = (W @ rig.pose.bones[f"middle2.{S}"].tail) - (W @ rig.pose.bones[f"middle2.{S}"].head); a.normalize()
n = a.cross(Vector((0, 1, 0))).normalized(); n = n if n.z < 0 else -n
TARGET = (mi + mm) / 2 + n * 0.016
# 親指の順運動学(手の骨は動かさない): 各骨 M = M親 @ (Rest親^-1 @ Rest自) @ basis
def fk(p):
    M = B["hand." + S].matrix_local.copy(); Rp = B["hand." + S].matrix_local; out = {}
    for i, nm in enumerate((f"thumb1.{S}", f"thumb2.{S}", f"thumb3.{S}")):
        x, y, z = [math.radians(v) for v in p[3 * i:3 * i + 3]]
        R = Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(x, 3, "X")
        basis = (L3(nm).inverted() @ R @ L3(nm)).to_4x4()
        M = M @ (Rp.inverted() @ B[nm].matrix_local) @ basis; Rp = B[nm].matrix_local; out[nm] = M
    t3 = B[f"thumb3.{S}"]; ln = (t3.tail_local - t3.head_local).length
    return W @ (M @ Vector((0, ln * .75, 0)))
def cost(p): return (fk(p) - TARGET).length_squared * 1e4 + 1e-6 * sum(v * v for v in p)
LIM = [(-40, 80)] * 3 + [(-20, 80)] * 6
p = [0.0] * 9; best = cost(p); step = 20.0
for it in range(6000):
    q = [min(max(v + random.gauss(0, step), LIM[k][0]), LIM[k][1]) if random.random() < .4 else v for k, v in enumerate(p)]
    c = cost(q)
    if c < best: p, best = q, c
    if it % 1000 == 999: step *= .6
err = (fk(p) - TARGET).length
rot3 = lambda i: Matrix.Rotation(math.radians(p[3*i+2]), 3, "Z") @ Matrix.Rotation(math.radians(p[3*i+1]), 3, "Y") @ Matrix.Rotation(math.radians(p[3*i]), 3, "X")
for i, nm in enumerate((f"thumb1.{S}", f"thumb2.{S}", f"thumb3.{S}")): setR(nm, rot3(i))
bpy.context.view_layer.update()
def _pen():
    reset(); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); ob = bpy.data.objects["BD_body"]; eo = ob.evaluated_get(dg); me = eo.to_mesh(); pts = []
    for v, vo in zip(me.vertices, ob.data.vertices):
        if sum(g.weight for g in vo.groups if ob.vertex_groups[g.group].name == "hand." + S) > .7: pts.append(eo.matrix_world @ v.co)
    eo.to_mesh_clear(); return pts
_P = _pen(); reset(); fist(rig, S, 1.0)
for i, nm in enumerate((f"thumb1.{S}", f"thumb2.{S}", f"thumb3.{S}")): setR(nm, rot3(i))
bpy.context.view_layer.update(); PEN = {}
for nm in ("index", "middle", "ring", "pinky", "thumb"):
    tip = W @ rig.pose.bones[f"{nm}3.{S}"].tail; near = [q.z for q in _P if (q.x - tip.x) ** 2 + (q.y - tip.y) ** 2 < .014 ** 2]
    PEN[nm] = None if len(near) < 3 else {"above_palm_mm": round((tip.z - min(near)) * 1000, 1), "above_back_mm": round((tip.z - max(near)) * 1000, 1)}
info = {"pen": PEN, "target": [round(v, 4) for v in TARGET], "tip_err_mm": round(err * 1000, 2), "thumb_xyz_deg": [round(v, 1) for v in p], "toward": TOWARD, "splay_deg": SPLAY,
        "tip_after_pose": [round(v, 4) for v in pt(f"thumb3.{S}", .75)]}
json.dump(info, open("out/fist_thumb.json", "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_fist.blend"), copy=True)
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 4; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 500
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.17
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
w = sc.world or bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.94, .94, .94, 1); sc.world = w
C = W @ rig.pose.bones["middle1." + S].head
for vn, d in (("side", (0, -1, 0)), ("palm", (0, -0.001, -1)), ("q", (0.4, -0.7, -0.6)), ("top", (0, -0.001, 1)), ("knuckle", (1, -0.3, -0.2)), ("back", (0, 1, 0)), ("q2", (0.6, 0.5, -0.5)), ("front", (0.3, -1, 0.3))):
    dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.location = C + Vector((0.02, 0, 0)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/t_{vn}.png"); bpy.ops.render.render(write_still=True)
