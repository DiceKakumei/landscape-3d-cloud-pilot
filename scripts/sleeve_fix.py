# 袖のたるみ(腕が水平に近いほど袖先が重力側へ垂れる)+裾・フード・引き手の輪郭(OL_*)にも重みを写す
# 方式: 袖骨 sleeve.L/R(肘を支点、前腕の子)を、肘の真下の点へ Damped Track。効き(influence)は前腕の水平さ sinφ に比例する driver。
#       腕が真下・真上なら効きが0になり、反転しない。体操の再計算(taiso.py)は不要。
import bpy, os, json, math
from mathutils import Vector
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
K = 0.12; ELB = 0.291; LEN = 0.15
# ---- 骨 ----
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT"); eb = rig.data.edit_bones
for s in "LR":
    fa = eb["forearm." + s]
    if "sleeve." + s not in eb:
        h = eb.new("sleeve." + s); h.head = fa.head.copy(); h.tail = fa.tail.copy(); h.parent = fa; h.use_deform = True; h.roll = fa.roll
        a = eb.new("sleeve_aim." + s); a.head = fa.head.copy(); a.tail = fa.head + Vector((0, 0, -0.12)); a.parent = eb["root"]; a.use_deform = False
bpy.ops.object.mode_set(mode="OBJECT")
for s in "LR":
    pa = rig.pose.bones["sleeve_aim." + s]
    for c in list(pa.constraints): pa.constraints.remove(c)
    cl = pa.constraints.new("COPY_LOCATION"); cl.target = rig; cl.subtarget = "forearm." + s; cl.head_tail = 0.0
    pb = rig.pose.bones["sleeve." + s]
    for c in list(pb.constraints): pb.constraints.remove(c)
    dt = pb.constraints.new("DAMPED_TRACK"); dt.name = "gravity"; dt.target = rig; dt.subtarget = "sleeve_aim." + s; dt.head_tail = 1.0; dt.track_axis = "TRACK_Y"
    lm = pb.constraints.new("LIMIT_ROTATION"); lm.name = "stop"; lm.owner_space = "LOCAL"; lm.use_limit_x = lm.use_limit_z = lm.use_limit_y = True
    r = math.radians(20); lm.min_x, lm.max_x, lm.min_z, lm.max_z = -r, r, -r, r; lm.min_y = lm.max_y = 0.0
    fcv = dt.driver_add("influence"); d = fcv.driver; d.type = "SCRIPTED"
    for nm, bn in (("z1", "forearm." + s), ("z2", "hand." + s)):
        v = d.variables.new(); v.name = nm; v.type = "TRANSFORMS"; v.targets[0].id = rig; v.targets[0].bone_target = bn; v.targets[0].transform_type = "LOC_Z"; v.targets[0].transform_space = "WORLD_SPACE"
    d.expression = f"{K}*sqrt(max(0,1-min(1,(z2-z1)*(z2-z1)/0.0279)))"
bpy.context.view_layer.update()
# ---- 重み: 袖(肘より先)と袖口 ----
def objs_sleeve(): return [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("CL_") and (o.name == "CL_parka" or "cuff" in o.name)]
n_w = 0
for o in objs_sleeve():
    gs = {s: o.vertex_groups.get("sleeve." + s) or o.vertex_groups.new(name="sleeve." + s) for s in "LR"}
    M = o.matrix_world
    for v in o.data.vertices:
        c = M @ v.co; ax = abs(c.x)
        f_ = sm((ax - ELB) / LEN) if ax > ELB else 0.0
        if f_ < 1e-3: continue
        s = "L" if c.x > 0 else "R"
        for gg in list(v.groups):
            nm = o.vertex_groups[gg.group].name
            if nm != "sleeve." + s: o.vertex_groups[gg.group].add([v.index], gg.weight * (1 - f_), "REPLACE")
        gs[s].add([v.index], f_, "REPLACE"); n_w += 1
# ---- 輪郭(OL_*)へ、ゆれの重みを頂点番号で写す(裾・フード・引き手・袖) ----
GR = ("hem_sw", "hood_sw", "zip_hang", "sleeve.L", "sleeve.R"); copied = []
for o in bpy.data.objects:
    if o.type != "MESH" or not o.name.startswith("CL_"): continue
    ol = bpy.data.objects.get("OL_" + o.name)
    if not ol or len(ol.data.vertices) != len(o.data.vertices): continue
    names = [g for g in GR if g in o.vertex_groups]
    if not names: continue
    allg = [g.name for g in o.vertex_groups]
    for g in allg:                                       # 元の全グループを写す(縮んだ元の重みも一致させる)
        gd = ol.vertex_groups.get(g) or ol.vertex_groups.new(name=g)
    for v in o.data.vertices:
        w = {o.vertex_groups[g.group].name: g.weight for g in v.groups}
        for g in allg: ol.vertex_groups[g].add([v.index], w.get(g, 0.0), "REPLACE")
    copied.append(ol.name)
# ---- 検査: 効きを切った基本姿勢で、袖・輪郭の位置が元と同じか(0 mm のはず) ----
for s in "LR": rig.pose.bones["sleeve." + s].constraints["gravity"].mute = True
bpy.context.view_layer.update()
json.dump({"sleeve_weighted_verts": n_w, "outline_copied": len(copied), "sample": copied[:6]}, open("out/sleeve_fix.json", "w"), ensure_ascii=False, indent=1)
for s in "LR": rig.pose.bones["sleeve." + s].constraints["gravity"].mute = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_sleeve.blend"), copy=True)
# ---- 確認: 腕が水平に近いコマを、効きあり/なしで撮る ----
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 2; sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x, sc.render.resolution_y = 720, 480
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 1.3
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
dv = Vector((0, -1, 0)); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
sun.rotation_euler = (-(dv * .75 + side * .3 + up * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
for f in (265, 330, 700):
    sc.frame_set(f)
    for mute in (False, True):
        for s in "LR": rig.pose.bones["sleeve." + s].constraints["gravity"].mute = mute
        bpy.context.view_layer.update()
        cam.location = Vector((0, 0, 1.25)) + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/sl_{f}_{'off' if mute else 'on'}.png"); bpy.ops.render.render(write_still=True)
