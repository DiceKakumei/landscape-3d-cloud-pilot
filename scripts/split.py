# walk.blend から服・小物を1点ずつの静止 .blend に書き出し、確認画像を描画する(体だけの出力はしない)
import bpy, os, json, math
from mathutils import Vector, Matrix
os.makedirs("out", exist_ok=True)
SRC = bpy.data.filepath
def prep():
    sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
    if rig.animation_data: rig.animation_data.action = None
    for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
    sc.frame_set(1); bpy.context.view_layer.update(); return sc
def base(n): return n[3:] if n.startswith("OL_") else n
def mats(o): return {m.name for m in o.data.materials if m and m.name != "T_hidden"}
def item_of(o):
    n = base(o.name)
    if n.startswith("HR_"): return "hair"
    if not n.startswith("CL_"): return None
    if n.startswith("CL_gl_"): return "glasses"
    if n.startswith("CL_tag") or n.startswith("CL_chain"): return "dogtag"
    if n.startswith(("CL_belt", "CL_buckle", "CL_keeper", "CL_hole")): return "belt"
    if n.startswith(("CL_parka", "CL_hood", "CL_zip", "CL_facing_")) or n in ("CL_facing_L", "CL_facing_R"): return "parka"
    m = mats(bpy.data.objects.get(n, o))                       # 輪郭(OL_)は本体の材質で分ける
    for key, names in (("boots", ("C_boot", "C_sole", "C_seam_boot", "C_lace")), ("parka", ("C_parka", "C_seam_pk", "C_rib")),
                       ("shirt", ("C_shirt", "C_seam_s", "C_button")), ("pants", ("C_pants", "C_seam_t", "C_button_p")),
                       ("belt", ("C_belt", "C_bag"))):
        if m & set(names): return key
    if m & {"C_silver"} and n.startswith("CL_eyelet"): return "boots"
    return "unknown"
ITEMS = ["parka", "shirt", "pants", "belt", "boots", "glasses", "dogtag", "hair"]
def setup():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 8; sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 600
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
    if not sc.world: sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True; bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0, 0, 0, 1); bg.inputs[1].default_value = 0.0
    ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
    sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
    cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    return sc, sun, cam
VIEWS = {"q45": (-.7, -.7, .2), "front": (0, -1, 0), "side": (1, 0, 0), "back": (0, 1, 0)}
def shoot(S, d, c, scale, path):
    sc, sun, cam = S; dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
    sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale; cam.location = c + dv * 4; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True)
info = {}
# ---- 全身 6方向
sc = prep(); S = setup()
for vn, d in list(VIEWS.items()) + [("q135", (.7, .7, .2)), ("left", (-1, 0, 0))]:
    shoot(S, d, Vector((0, 0, .83)), 1.9, f"out/char_{vn}.png")
vis = [o for o in sc.objects if o.type in ("MESH", "CURVE") and not o.hide_render]
dg = bpy.context.evaluated_depsgraph_get(); pts = []; tris = 0
for o in vis:
    ev = o.evaluated_get(dg); me = ev.to_mesh(); pts += [ev.matrix_world @ v.co for v in me.vertices]; me.calc_loop_triangles(); tris += len(me.loop_triangles); ev.to_mesh_clear()
lo = [min(p[i] for p in pts) for i in range(3)]; hi = [max(p[i] for p in pts) for i in range(3)]
info["character"] = {"objects": len(vis), "tris": tris, "size_m": [round(hi[i] - lo[i], 3) for i in range(3)], "z_min": round(lo[2], 4),
                     "actions": [a.name for a in bpy.data.actions]}
# ---- 服・小物
for item in ITEMS:
    bpy.ops.wm.open_mainfile(filepath=SRC); sc = prep()
    for o in bpy.data.objects:                                  # 服の下で透明にしていた面を戻す(服のみ。体は触らない)
        if o.type == "MESH" and base(o.name).startswith("CL_") and "mi_keep" in o.data:
            for p, i in zip(o.data.polygons, o.data["mi_keep"]): p.material_index = i
    bpy.context.view_layer.update()
    src = [o for o in sc.objects if o.type in ("MESH", "CURVE") and not o.hide_render and item_of(o) == item]
    assert src, item
    dg = bpy.context.evaluated_depsgraph_get(); made = []
    for o in src:
        ev = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
        made.append((o.name, me, ev.matrix_world.copy()))
    pts = [M @ v.co for _, me, M in made for v in me.vertices]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    org = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    col = bpy.data.collections.new("ITEM_" + item); new = []
    for n, me, M in made:
        me.transform(Matrix.Translation(-org) @ M); bpy.data.objects[n].name = "_src_" + n
        o = bpy.data.objects.new(n, me); col.objects.link(o); new.append(o)
    for o in list(bpy.data.objects):
        if o not in new: bpy.data.objects.remove(o)
    for c in list(bpy.data.collections):
        if c != col: bpy.data.collections.remove(c)
    for a in list(bpy.data.actions): bpy.data.actions.remove(a)
    sc.collection.children.link(col)
    sc["wear_position"] = list(org)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    assert not any(o.name.startswith(("BD_", "OL_BD_")) for o in bpy.data.objects)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"out/{item}.blend"), copy=True, compress=True)
    t = 0
    for o in new: o.data.calc_loop_triangles(); t += len(o.data.loop_triangles)
    size = hi - lo
    info[item] = {"objects": len(new), "tris": t, "size_m": [round(x, 3) for x in size], "wear_position": [round(x, 4) for x in org], "names": sorted(o.name for o in new if not o.name.startswith("OL_"))}
    S = setup()
    for vn, d in VIEWS.items(): shoot(S, d, Vector((0, 0, size.z / 2)), max(size) * 1.3, f"out/{item}_{vn}.png")
    print("ITEM", item, len(new), t, flush=True)
bpy.ops.wm.open_mainfile(filepath=SRC)
info["unknown"] = sorted(o.name for o in bpy.data.objects if o.type in ("MESH", "CURVE") and not o.hide_render and item_of(o) == "unknown")
json.dump(info, open("out/split.json", "w"), ensure_ascii=False, indent=1)
print("UNKNOWN", info["unknown"])
