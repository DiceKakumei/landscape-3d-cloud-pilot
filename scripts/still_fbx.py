"""2:10の背景(シーン「一枚絵」)を、背景・柵・机・椅子に分けてFBXで書き出す(CLIP STUDIO PAINT用)。
手続き型の材質はFBXに入らないので画像に焼く。面は先に三角化する。4つとも原点が共通(中央の椅子の足元)。"""
import bpy, os, math, json
from mathutils import Matrix, Vector
S = bpy.context.scene; P = bpy.data.scenes["一枚絵"]
CAMX, CAMZ = -49.75, 0.97
OUT = os.path.abspath("out"); os.makedirs(OUT, exist_ok=True)
base = lambda n: n.split(".")[0]
src = [o for o in P.objects if o.type == "MESH" and not o.name.startswith("絵_火の粉")]
assert not [o.name for o in src if "mnq" in o.name], "マネキンが混ざっている"
for o in list(S.collection.all_objects): o.hide_render = True
work = bpy.data.collections.new("work"); S.collection.children.link(work)
for o in src:
    if o.name not in work.objects: work.objects.link(o)
    o.hide_render = False
    if base(o.name) in ("絵_柵",):
        for m in list(o.modifiers):
            if m.type == "SUBSURF": o.modifiers.remove(m)
    for m in o.modifiers:
        if m.type == "SUBSURF": m.levels = m.render_levels = min(m.levels, 1)
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.samples = 4; S.render.bake.margin = 8
TEX = {"絵_空": ("sky", 2048), "絵_街0": ("city_far", 2048), "絵_街1": ("city_mid", 2048), "絵_街2": ("city_near", 2048), "chair_upholstery": ("chair_velvet", 2048),
       "chair_gilt_frame": ("chair_gilt", 2048), "chair_legs": ("chair_legs", 1024), "絵_食卓": ("table_cloth", 1024), "plate": ("plate", 1024),
       "絵_肉0": ("meat0", 512), "絵_肉1": ("meat1", 512), "絵_肉2": ("meat2", 512)}
FLAT = {"絵_柵": (0.012, 0.010, 0.011), "絵_地面": (0.045, 0.006, 0.008), "wine_glass": (0.9, 0.75, 0.75), "絵_ワイン": (0.25, 0.0, 0.01), "絵_ソース": (0.12, 0.002, 0.004), "spoon": (0.6, 0.55, 0.55), "fork": (0.6, 0.55, 0.55), "絵_付け合わせ": (0.02, 0.03, 0.015)}
mats, bakedmesh = {}, {}
def simple(name, color=None, img=None, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Roughness"].default_value = 0.7; b.inputs["Alpha"].default_value = alpha
    if color: b.inputs["Base Color"].default_value = (*color, 1); m.diffuse_color = (*color, alpha)
    if img: t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; nt.links.new(t.outputs[0], b.inputs["Base Color"])
    return m
def baked(o):
    """評価済みメッシュ(モディファイア適用)に色を焼いて返す。同じ部品(脇の椅子)は使い回す"""
    k = base(o.name); key = k if k.startswith("chair") else o.name
    if key in bakedmesh: return bakedmesh[key]
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    fk = next((f for f in FLAT if k.startswith(f)), None)
    if fk:
        if fk not in mats: mats[fk] = simple("m_" + str(list(FLAT).index(fk)), color=FLAT[fk], alpha=0.25 if fk == "wine_glass" else 1.0)
        me.materials.clear(); me.materials.append(mats[fk])
    else:
        nm, res = TEX[k]; t = bpy.data.objects.new("bake_" + nm, me); work.objects.link(t); t.matrix_world = o.matrix_world.copy()
        while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name="UVMap")
        if nm in ("sky",) or nm.startswith("city"):
            ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]; y0, y1, z0, z1 = min(ys), max(ys), min(zs), max(zs)
            for l in me.loops: c = me.vertices[l.vertex_index].co; me.uv_layers[0].data[l.index].uv = ((c.y - y0) / (y1 - y0), (c.z - z0) / (z1 - z0))
        for x in bpy.context.selected_objects: x.select_set(False)
        t.select_set(True); bpy.context.view_layer.objects.active = t
        if not (nm in ("sky",) or nm.startswith("city")):
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004); bpy.ops.object.mode_set(mode="OBJECT")
        img = bpy.data.images.new(nm, res, res); img.filepath_raw = os.path.join(OUT, "_tex", nm + ".png"); img.file_format = "PNG"; os.makedirs(os.path.join(OUT, "_tex"), exist_ok=True)
        for i, m in enumerate(list(me.materials)):
            m = m.copy(); me.materials[i] = m; nt = m.node_tree; ou = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); sh = ou.inputs["Surface"].links[0].from_node
            if sh.type == "BSDF_PRINCIPLED":  # 色だけを光る材質に差し替えて焼く
                e = nt.nodes.new("ShaderNodeEmission"); bc = sh.inputs["Base Color"]
                if bc.links: nt.links.new(bc.links[0].from_socket, e.inputs["Color"])
                else: e.inputs["Color"].default_value = bc.default_value
                nt.links.new(e.outputs[0], ou.inputs["Surface"])
            tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.nodes.active = tn
        hid = [x for x in src if not x.hide_render]
        for x in hid: x.hide_render = True
        bpy.ops.object.bake(type="EMIT", use_clear=True)
        for x in hid: x.hide_render = False
        img.save(); me.materials.clear(); me.materials.append(simple("m_" + nm, img=img))
        for p in me.polygons: p.material_index = 0
        bpy.data.objects.remove(t)
    bakedmesh[key] = me; return me
# 椅子の足元が原点、正面が手前(-Y)になるように置き直す
W = Matrix.Rotation(-math.pi / 2, 4, "Z") @ Matrix.Translation((52.13, 0, 0))
CAMP = Vector((CAMX, 0, CAMZ))
def shrink(d, d2): return Matrix.Translation(CAMP) @ Matrix.Scale(d2 / d, 4) @ Matrix.Translation(-CAMP)
NEAR = {"絵_空": shrink(150.25, 15.0), "絵_街0": shrink(130, 13.6), "絵_街1": shrink(85, 12.2), "絵_街2": shrink(50, 10.8)}
JP = {"絵_空": "空", "絵_街0": "街_遠", "絵_街1": "街_中", "絵_街2": "街_近", "絵_地面": "地面", "絵_柵": "柵", "絵_食卓": "机_クロス", "plate": "皿", "spoon": "スプーン", "fork": "フォーク", "wine_glass": "グラス", "絵_ワイン": "ワイン", "chair_upholstery": "ビロード", "chair_gilt_frame": "金の枠", "chair_legs": "脚"}
G = {"背景": [], "柵": [], "机": [], "椅子": []}; food = []
import bmesh
for o in src:
    k = base(o.name); me = baked(o).copy(); me.transform((NEAR.get(k, Matrix.Identity(4))) @ o.matrix_world); 
    if k.startswith("絵_街") or k == "絵_空":
        zb = min(v.co.z for v in me.vertices); lim = zb + (0.06 if k != "絵_空" else 0.001)
        for v in me.vertices:
            if v.co.z <= lim: v.co.z = 0.0 if k != "絵_空" else -0.5
    if k == "絵_地面":
        for v in me.vertices: v.co = (max(v.co.x, -64.5) if v.co.x < -60 else -47.0, max(-10, min(10, v.co.y)), 0)
    me.transform(W); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update()
    if k.startswith("chair"):
        pn = o.parent.name if o.parent else ""; nm = ("椅子_" + ("中央" if pn == "絵_椅子" else "左端" if "-1" in pn else "右端")) + "_" + JP[k]; g = "椅子"
    elif k == "絵_柵": nm, g = "柵", "柵"
    elif k in NEAR or k == "絵_地面": nm, g = JP[k], "背景"
    else: nm, g = JP.get(k, k.replace("絵_", "料理_")), "机"
    q = bpy.data.objects.new(nm, me); S.collection.objects.link(q); G[g].append(q)
rep = {}
for g, obs in G.items():
    d = os.path.join(OUT, g); os.makedirs(d, exist_ok=True)
    for x in bpy.context.selected_objects: x.select_set(False)
    for q in obs: q.hide_render = False; q.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]; bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=os.path.join(d, g + ".fbx"), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="FACE", path_mode="COPY", embed_textures=False, bake_anim=False)
    co = [q.matrix_world @ v.co for q in obs for v in q.data.vertices]
    rep[g] = {"tris": sum(len(q.data.polygons) for q in obs), "size": [round(max(c[i] for c in co) - min(c[i] for c in co), 2) for i in range(3)], "objs": [q.name for q in obs], "files": sorted(os.listdir(d))}
# ---- 書き出したFBXを空のファイルに読み戻して、元の構図で描く ----
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; cols = {}
for g in rep:
    b4 = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, g, g + ".fbx")); cols[g] = [o for o in bpy.data.objects if o not in b4]
    rep[g]["back"] = [len(cols[g]), sum(len(o.data.polygons) for o in cols[g] if o.type == "MESH")]
    rep[g]["tex_ok"] = [i.name for i in bpy.data.images if i.size[0] == 0]
cd = bpy.data.cameras.new("c"); cd.lens = 45; c = bpy.data.objects.new("c", cd); S.collection.objects.link(c); S.camera = c
S.render.engine = "BLENDER_WORKBENCH"; S.render.resolution_x, S.render.resolution_y = 1280, 720; S.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("w"); S.world = w; w.color = (0.5, 0.5, 0.5); sh = S.display.shading; sh.color_type = "TEXTURE"; sh.light = "FLAT"; sh.show_object_outline = True
def view(name, loc, tgt, lens, only=None, light="FLAT"):
    sh.light = light; cd.lens = lens; c.location = loc; c.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    for g, obs in cols.items():
        for o in obs: o.hide_render = bool(only) and g != only
    S.render.filepath = os.path.join(OUT, name + ".png"); bpy.ops.render.render(write_still=True)
eye = (0, -2.38, 0.97)
view("all", eye, (0, 0, 0.97 + 2.38 * math.tan(math.radians(0.3))), 45)
view("v_bg", eye, (0, 0, 0.98), 45, "背景"); view("v_fence", (3, -2, 2.2), (0, 6.9, 0.8), 32, "柵", "STUDIO"); view("v_table", (1.2, -2.6, 2.0), (0, -0.7, 0.75), 40, "机", "STUDIO"); view("v_chair", (1.1, -2.9, 1.5), (0, 0, 0.75), 35, "椅子", "STUDIO")
json.dump(rep, open(os.path.join(OUT, "rep.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
os.system(f'cd "{OUT}" && zip -qr fbx_all.zip 背景 柵 机 椅子')
print("DONE")
