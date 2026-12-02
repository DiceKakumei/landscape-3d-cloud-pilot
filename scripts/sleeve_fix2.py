# 袖の重みを「袖口(手首)で0に戻る山形」へ作り直す。手首は手の骨のまま、袖の途中だけが垂れる。
# 現在の sleeve.L/R の重み w_s から元の重みを復元(others/(1-w_s))し、新しい f2 で再配分。w_s≈1 の頂点は残りを forearm へ。
import bpy, os, json, math
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
ELB, LEN = 0.291, 0.15
WR = abs((rig.matrix_world @ rig.data.bones["hand.L"].head_local).x); FADE = 0.10
info = {"wrist_x": round(WR, 3)}
def f2(ax): return sm((ax - ELB) / LEN) * (1 - sm((ax - (WR - FADE)) / FADE)) if ax > ELB else 0.0
cnt = 0
for o in [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("CL_") and (o.name == "CL_parka" or "cuff" in o.name)]:
    M = o.matrix_world; vg = o.vertex_groups
    for v in o.data.vertices:
        c = M @ v.co; s = "L" if c.x > 0 else "R"; nm = "sleeve." + s
        if nm not in vg: continue
        w = {vg[g.group].name: g.weight for g in v.groups}; ws = w.get(nm, 0.0)
        if ws < 1e-3 and f2(abs(c.x)) < 1e-3: continue
        oth = {k: x for k, x in w.items() if k != nm}
        if ws < 0.98:
            sc_ = 1.0 / (1 - ws); oth = {k: x * sc_ for k, x in oth.items()}
        else:
            oth = {"forearm." + s: 1.0}
        f = f2(abs(c.x))
        for k, x in oth.items():
            (vg.get(k) or vg.new(k)).add([v.index], x * (1 - f), "REPLACE")
        vg[nm].add([v.index], f, "REPLACE"); cnt += 1
# 輪郭(OL_*)へ頂点番号で写す
GR = ("sleeve.L", "sleeve.R", "forearm.L", "forearm.R", "hand.L", "hand.R"); cp = 0
for o in bpy.data.objects:
    if o.type != "MESH" or not o.name.startswith("CL_") or not (o.name == "CL_parka" or "cuff" in o.name): continue
    ol = bpy.data.objects.get("OL_" + o.name)
    if not ol or len(ol.data.vertices) != len(o.data.vertices): continue
    for g in GR:
        if g in o.vertex_groups and g not in ol.vertex_groups: ol.vertex_groups.new(name=g)
    for v in o.data.vertices:
        w = {o.vertex_groups[g.group].name: g.weight for g in v.groups}
        for g in GR:
            if g in ol.vertex_groups: ol.vertex_groups[g].add([v.index], w.get(g, 0.0), "REPLACE")
    cp += 1
info.update(reweighted=cnt, outlines=cp)
json.dump(info, open("out/sleeve_fix2.json", "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_sleeve2.blend"), copy=True)
# 確認: T字(0°)・+45°・-45° を前から、右腕の寄りで
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 4; sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 700
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.9
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
dv = Vector((0, -1, 0)); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
if rig.animation_data: rig.animation_data.action = None
def setR(name, R):
    b = rig.data.bones[name]; L = b.matrix_local.to_3x3(); rig.pose.bones[name].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
for th in (0, 45, -45, 80):
    for s, sg in (("L", 1), ("R", -1)):
        setR("upper_arm." + s, Matrix.Rotation(-sg * math.radians(th), 3, "Y"))
    bpy.context.view_layer.update()
    cam.location = Vector((0.40, 0, 1.30)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"out/s2_{th}.png"); bpy.ops.render.render(write_still=True)
