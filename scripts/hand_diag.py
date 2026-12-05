# 親指・小指の診断。blend_job.yml(blend=daily_base.blend)で流す。左手の重みの混ざり方の数値と、指を1本ずつ曲げた画像を out/ へ。
import bpy, os, json, math
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); os.makedirs("out", exist_ok=True)
exec(open(os.path.join(HERE, "pose_fist2.py"), encoding="utf-8").read())
rig = bpy.data.objects["BD_rig"]; sc = bpy.context.scene
exec(open(os.path.join(HERE, "rig_thumb.py"), encoding="utf-8").read())
if rig.animation_data: rig.animation_data.action = None
B = rig.data.bones
CH = {"thumb": ["thumb0", "thumb1", "thumb2", "thumb3"], **{n: [n + "1", n + "2", n + "3"] for n in ("index", "middle", "ring", "pinky")}}
def seg(p, a, b):
    d = b - a; t = max(0.0, min(1.0, (p - a).dot(d) / d.length_squared)); return (p - (a + d * t)).length, t
o = bpy.data.objects["BD_body"]; names = {g.index: g.name for g in o.vertex_groups}; M = rig.matrix_world.inverted() @ o.matrix_world
stat = {n: dict(verts=0, other={}, wrong=0, wrong_to={}) for n in CH}; dump = []
for v in o.data.vertices:
    p = M @ v.co
    if p.x < .47: continue
    w = {names[g.group][:-2]: round(g.weight, 3) for g in v.groups if names[g.group].endswith(".L") and g.weight > .01}
    best = None
    for f, bones in CH.items():
        for b in bones[1 if f == "thumb" else 0:]:
            d, t = seg(p, B[b + ".L"].head_local, B[b + ".L"].tail_local)
            if best is None or d < best[0]: best = (d, f, b, t)
    if best[0] > .014: continue
    d, f, b, t = best; s = stat[f]; s["verts"] += 1
    by = {}
    for k, x in w.items(): by[k.rstrip("0123")] = by.get(k.rstrip("0123"), 0) + x
    for k, x in by.items():
        if k != f: s["other"][k] = round(s["other"].get(k, 0) + x, 2)
    top = max(by, key=by.get) if by else None
    if top not in (f, "hand"): s["wrong"] += 1; s["wrong_to"][str(top)] = s["wrong_to"].get(str(top), 0) + 1
    dump.append([*[round(x, 4) for x in p], f, b, w])
bones = {b.name: [[round(x, 4) for x in b.head_local], [round(x, 4) for x in b.tail_local]] for b in B if b.name.endswith(".L") and (b.name.startswith(tuple(CH)) or b.name == "hand.L")}
json.dump(dict(stat=stat, bones=bones, verts=dump), open("out/weights.json", "w"))
print("STAT", json.dumps(stat), flush=True)
# ---- 画像 ----
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 4; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 400
for x in list(sc.objects):
    if x.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(x)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = .2; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
def reset():
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
def only(f, amount):
    reset(); fist(rig, "L", amount)
    for n, bs in CH.items():
        if n != f:
            for b in bs: pb = rig.pose.bones[b + ".L"]; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
def thumb(ax, ang):
    reset(); mc = B["thumb1.L"].head_local - B["thumb0.L"].head_local
    axis = (mc, mc.cross(Vector((0, 1, 0))), mc.cross(Vector((0, 0, -1))))[("roll", "flex", "abd").index(ax)]
    L = B["thumb0.L"].matrix_local.to_3x3(); rig.pose.bones["thumb0.L"].rotation_quaternion = (L.inverted() @ Matrix.Rotation(math.radians(ang), 3, axis.normalized()) @ L).to_quaternion()
poses = [("open", reset), ("relax", lambda: (reset(), fist(rig, "L", .3))), ("grab", lambda: (reset(), fist(rig, "L", .5))), *[(f + "_only", lambda f=f: only(f, .8)) for f in CH],
         ("fist30", lambda: (reset(), fist(rig, "L", .3))), ("fist60", lambda: (reset(), fist(rig, "L", .6))), ("fist100", lambda: (reset(), fist(rig, "L", 1.0))),
         ("cm_flex", lambda: thumb("flex", 30)), ("cm_abd", lambda: thumb("abd", 32)), ("cm_roll", lambda: thumb("roll", 12))]
C = B["middle1.L"].head_local + Vector((0, 0, 0))
for name, pose in poses:
    pose(); bpy.context.view_layer.update()
    for vn, d in (("back", (0, -.001, 1)), ("palm", (0, -.001, -1)), ("thumbside", (.15, -1, .15))):
        dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
        sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
        cam.location = rig.matrix_world @ C + dv * .6; cd.clip_start = .45; cd.clip_end = .8
        cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/{name}_{vn}.png"); bpy.ops.render.render(write_still=True)
