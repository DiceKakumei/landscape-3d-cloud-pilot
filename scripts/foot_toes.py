# 足指を作る: 土踏まずの先を縮め、足指(親指=2節、他=3節)を別メッシュで足し、骨 big/t2..t5 を付ける。参照: 足の六面図
import bpy, os, json, math, bmesh
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]; body = bpy.data.objects["BD_body"]
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
YB = -0.077                                                  # 足指の付け根の線(y)
# 1) 足の先端を縮める(頂点を動かすだけ。位相は変えない)
n_sq = 0
if not globals().get('NEWFOOT'):
    n_sq = 0
    for v in body.data.vertices:
        if v.co.z < 0.075 and v.co.y < YB + 0.002 and abs(v.co.x) > 0.005:
            v.co.y = YB + 0.002 + (v.co.y - (YB + 0.002)) * 0.0; n_sq += 1
    for v in body.data.vertices:
        if v.co.z < 0.095 and v.co.y < YB + 0.07 and abs(v.co.x) > 0.005:
            f_ = sm((YB + 0.07 - v.co.y) / 0.07); v.co.z = 0.0035 + (v.co.z - 0.0035) * (1 - 0.3 * f_)
# 2) 足指の設計(左足。x は内側(親指)→外側)
TOES = [  # 名前, x, yオフセット, 開き角(度,+で外), 半幅, 半高, 長さ, 節の境(比)
    ("big", 0.0265, 0.000, -2, 0.0125, 0.0125, 0.040, (0.0, 0.52, 1.0)),
    ("t2", 0.0450, 0.001, 0, 0.0088, 0.0098, 0.034, (0.0, 0.38, 0.68, 1.0)),
    ("t3", 0.0610, 0.004, 3, 0.0080, 0.0090, 0.031, (0.0, 0.38, 0.68, 1.0)),
    ("t4", 0.0750, 0.008, 6, 0.0073, 0.0082, 0.027, (0.0, 0.38, 0.68, 1.0)),
    ("t5", 0.0875, 0.013, 9, 0.0067, 0.0074, 0.022, (0.0, 0.38, 0.68, 1.0))]
TOES = [t_[:8] for t_ in globals().get('TOES_NEW', TOES)]
def bname(t, k, s): return f"{t}{k+1}.{s}"
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT"); eb = rig.data.edit_bones
for s, sx in (("L", 1), ("R", -1)):
    for t, x, yo, ang, rw, rh, L, J in TOES:
        a = math.radians(ang) * sx; ax = Vector((math.sin(a), -math.cos(a), 0)); base = Vector((x * sx, YB + yo, rh + 0.0035))
        parent = eb["toe." + s]
        for k in range(len(J) - 1):
            nm = bname(t, k, s)
            if nm in eb: parent = eb[nm]; continue
            b = eb.new(nm); b.head = base + ax * L * J[k]; b.tail = base + ax * L * J[k + 1]; b.parent = parent; b.use_connect = False; b.use_deform = True
            b.align_roll(Vector((0, 0, 1))); parent = b
bpy.ops.object.mode_set(mode="OBJECT")
if not globals().get('NEWFOOT'):
    # 3) メッシュ
    me = bpy.data.meshes.new("BD_toes"); bm = bmesh.new(); NR = 10
    vg = {}
    def ring(c, ax, rw, rh):
        xs = ax.cross(Vector((0, 0, 1))).normalized(); up = xs.cross(ax).normalized()
        return [c + xs * rw * math.cos(2 * math.pi * i / NR) + up * rh * math.sin(2 * math.pi * i / NR) for i in range(NR)]
    for s, sx in (("L", 1), ("R", -1)):
        for t, x, yo, ang, rw, rh, L, J in TOES:
            a = math.radians(ang) * sx; ax = Vector((math.sin(a), -math.cos(a), 0)); base = Vector((x * sx, YB + yo, rh + 0.0035))
            prof = [(-0.006, 1.0), (0.0, 1.0)] + [(L * j, 1.0) for j in J[1:-1]] + [(L * 0.86, 0.9), (L * 0.95, 0.68), (L, 0.36)]
            prof.sort(key=lambda p: p[0])
            rings = []
            for tt, f in prof:
                pts = ring(base + ax * tt, ax, rw * f, rh * f * (1.0 if tt < L * 0.9 else 0.9)); vs = [bm.verts.new(p) for p in pts]; rings.append((tt, vs))
            for (t0, a_), (t1, b_) in zip(rings[:-1], rings[1:]):
                for i in range(NR):
                    f_ = (a_[i], a_[(i + 1) % NR], b_[(i + 1) % NR], b_[i]); bm.faces.new(f_ if sx > 0 else f_[::-1])
            cap = rings[-1][1]; bm.faces.new(cap if sx > 0 else cap[::-1])
            cp = rings[0][1]; bm.faces.new(cp[::-1] if sx > 0 else cp)
            ns = len(J) - 1
            for tt, vs in rings:
                ws = [1.0] * ns
                for k in range(ns - 1):                        # 節の境で滑らかに切り替え
                    u = sm((tt - L * J[k + 1]) / 0.008 + 0.5)
                    for kk in range(ns):
                        if kk <= k: ws[kk] *= (1 - u)
                        elif kk == k + 1: ws[kk] *= u
                tot = sum(ws) or 1.0
                for v in vs:
                    for k in range(ns):
                        if ws[k] / tot > 1e-4: vg.setdefault(bname(t, k, s), []).append((v, ws[k] / tot))
    bm.verts.index_update(); vg = {n_: [(v.index, w) for v, w in l] for n_, l in vg.items()}; bm.normal_update(); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("BD_toes", me); sc.collection.objects.link(ob)
    for n_, lst in vg.items():
        g = ob.vertex_groups.new(name=n_)
        for i, w in lst: g.add([i], w, "REPLACE")
    for m in body.data.materials: me.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    am = ob.modifiers.new("Armature", "ARMATURE"); am.object = rig
    sub = [m for m in body.modifiers if m.type == "SUBSURF"][0]
    sb = ob.modifiers.new("Subsurf", "SUBSURF"); sb.levels = sub.levels; sb.render_levels = sub.render_levels
    # 輪郭(体の輪郭と同じ作り)
    olb = bpy.data.objects["OL_BD_body"]; me2 = me.copy(); me2.name = "OL_BD_toes"; me2.flip_normals(); me2.materials.clear()
    for m in olb.data.materials: me2.materials.append(m)
    ol = bpy.data.objects.new("OL_BD_toes", me2); sc.collection.objects.link(ol); ol.visible_shadow = False
    for n_, lst in vg.items():
        g = ol.vertex_groups.new(name=n_)
        for i, w in lst: g.add([i], w, "REPLACE")
    last = olb.modifiers[-1]
    for m in olb.modifiers:
        if m.type in ("ARMATURE", "SUBSURF") or (m is last and m.type == "DISPLACE"):
            nm_ = ol.modifiers.new(m.name, m.type)
            for p in m.bl_rna.properties:
                if p.identifier in ("name", "type", "rna_type", "is_override_data", "show_expanded") or p.is_readonly: continue
                try: setattr(nm_, p.identifier, getattr(m, p.identifier))
                except Exception: pass
    json.dump({"squashed": n_sq, "bones": [b.name for b in rig.data.bones if b.name.startswith(("big", "t2", "t3", "t4", "t5"))], "ol_mods": [m.type for m in ol.modifiers], "mats": [m.name for m in me.materials]}, open("out/foot_toes.json", "w"), ensure_ascii=False, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_toes.blend"), copy=True)

else:
    ob = None; bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_toes.blend"), copy=True)
# 4) 確認(Workbench)
for o in bpy.data.objects:
    if o.type == "MESH" and o.name not in ("BD_body", "BD_toes"): o.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "SINGLE"; sc.display.shading.single_color = (0.95, 0.75, 0.68); sc.render.film_transparent = False
sc.render.resolution_x = sc.render.resolution_y = 500
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 0.2
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
def R(name, Rm):
    b = rig.data.bones[name]; L_ = b.matrix_local.to_3x3(); rig.pose.bones[name].rotation_quaternion = (L_.inverted() @ Rm @ L_).to_quaternion()
def shots(tag):
    C = Vector((0.06, -0.09, 0.02))
    for vn, d in (("front", (0, -1, 0.35)), ("right", (-1, 0, 0.05)), ("top", (0, -0.001, 1)), ("sole", (0, -0.001, -1))):
        dv = Vector(d).normalized()
        cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/t_{tag}_{vn}.png"); bpy.ops.render.render(write_still=True)
shots("rest")
for s in "LR":
    for t, *_r, J in TOES:
        for k in range(len(J) - 1): R(bname(t, k, s), Matrix.Rotation(math.radians((28, 30, 24)[k] if t != "big" else (24, 30)[k]), 3, "X"))
bpy.context.view_layer.update()
if ob is not None:
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); zs = [v.co.z for v in ev.data.vertices]
    json.dump({"toes_ev_zmin_curl": min(zs), "n": len(zs), "vgroups": len(ob.vertex_groups), "arm_mod": [(m.type, getattr(getattr(m, "object", None), "name", None), m.show_viewport) for m in ob.modifiers], "pose_q_big1": list(rig.pose.bones["big1.L"].rotation_quaternion), "tip_rest": list(ob.data.vertices[NR * 7 - 1].co), "tip_ev": list(ev.data.vertices[NR * 7 - 1].co), "tip_w": [(ob.vertex_groups[g.group].name, round(g.weight, 3)) for g in ob.data.vertices[NR * 7 - 1].groups], "arm_use_vg": ob.modifiers[0].use_vertex_groups, "pb_matrix": [list(r) for r in rig.pose.bones["big1.L"].matrix], "use_deform": rig.data.bones["big1.L"].use_deform, "ob_parent": str(ob.parent), "rig_pose_position": rig.data.pose_position}, open("out/dbg.json", "w"))
shots("curl")
for pb in rig.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0)
for s in "LR": R("toe." + s, Matrix.Rotation(math.radians(-35), 3, "X"))
bpy.context.view_layer.update(); shots("up")
