"""赤い晩餐: 人物カット(C1・C2・C5)をマネキンで足す。トレス元(描き込み用の下絵)用。
元動画のコマn ↔ 3119+n。C1=1〜40、C2=41〜64(細い帯)、C5=108〜120(人物が左から入る)。人物は1人。
入力: rs_comp_build.py で作った blend(rs.blend)。ポーズとカメラは live で合わせた値(rs_chr_pose.json)。"""
import bpy, json, os
from mathutils import Vector, Euler

P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rs_chr_pose.json"), encoding="utf-8"))
os.makedirs("out", exist_ok=True)
bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
sc = bpy.data.scenes["Scene"]; bg = bpy.data.scenes["背景"]; ts = bpy.data.scenes["文字"]
N = 120; C2A, C3A, C5A = 41, 65, 108
for s in (sc, bg, ts):
    s.frame_start, s.frame_end = 1, N
TXT = 2.75
def tsize(px):  # 文字の高さ(px) → 文字オブジェクトの大きさ
    return px / 100 * TXT

# ---- ポーズ(頬杖) ----
rig = bpy.data.objects["mannequin_rig"]; rig.location = P["rig_loc"]
for n, q in P["pose"].items():
    rig.pose.bones[n].rotation_quaternion = q
g = bpy.data.objects.get("goblet")
if g: g.hide_render = g.hide_viewport = True
src = bpy.data.collections["マネキン"]; src.hide_render = src.hide_viewport = False
MNQ = [o.name for o in src.all_objects]   # 先に名前で控える(複製後に参照が変わるため)

# ---- C5用の複製(別シーン「人物」。ポーズは後から別に変えられる) ----
dst = bpy.data.collections.new("マネキン_C5")
mp = {}
for o in [bpy.data.objects[n] for n in MNQ]:
    c = o.copy(); c.name = o.name + "_C5"; dst.objects.link(c); mp[o] = c
for o, c in mp.items():
    if o.parent in mp:
        c.parent = mp[o.parent]; c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    for m in c.modifiers:
        if getattr(m, "object", None) in mp: m.object = mp[m.object]
ps = bpy.data.scenes.new("人物")
ps.collection.children.link(dst)
sun = bpy.data.objects.get("サン")
if sun: ps.collection.objects.link(sun)
ps.world = sc.world; ps.render.engine = sc.render.engine; ps.render.film_transparent = True
ps.render.resolution_x, ps.render.resolution_y, ps.render.fps = 1920, 1080, 24
ps.frame_start, ps.frame_end = 1, N; ps.view_settings.view_transform = sc.view_settings.view_transform

# 本編のマネキンは1〜64コマ目だけ(C3以降は出さない)
for o in [bpy.data.objects[n] for n in MNQ]:
    if o.type == "MESH":
        for f, h in ((1, False), (C3A, True)):
            o.hide_render = h; o.keyframe_insert("hide_render", frame=f)

# ---- カメラ(マーカーで切り替え。背景シーンも同じ) ----
def cam(name, d, scenes):
    cd = bpy.data.cameras.new(name); cd.lens = d["lens"]
    o = bpy.data.objects.new(name, cd); o.location = d["loc"]; o.rotation_euler = Euler(d["rot"])
    for s in scenes: s.collection.objects.link(o)
    return o
C1 = cam("C1_カメラ", P["cams"]["C1_カメラ"], (sc, bg)); C2 = cam("C2_カメラ", P["cams"]["C2_カメラ"], (sc, bg))
c5d = dict(P["cams"]["C1_カメラ"]); C5 = cam("C5_カメラ", c5d, (ps,))
ps.camera = C5   # C1と同じ構図で撮り、合成で左へずらす
# C2は顔が切れないよう少し引く(目が帯の中央に来る高さ)
hb = rig.matrix_world @ rig.pose.bones["head"].head; ht = rig.matrix_world @ rig.pose.bones["head"].tail
face = hb + (ht - hb) * 0.5 + Vector((0.05, 0, 0))
C2.location = face + Vector((1.25, 0.05, 0.0)); C2.rotation_euler = (face + Vector((0, 0.32, 0)) - C2.location).to_track_quat("-Z", "Y").to_euler()
# 人物シーンも本編と同じ赤いシルエットで描く
vl = sc.view_layers.get("赤シルエット")
if vl is not None and vl.material_override is not None:
    ps.view_layers[0].material_override = vl.material_override
print("SIL", vl.name if vl else None, vl.material_override.name if vl and vl.material_override else None)
main_cam = bpy.data.objects["カメラ.001"]
for s in (sc, bg):
    for name, f, c in (("C1", 1, C1), ("C2", C2A, C2), ("C3", C3A, main_cam)):
        m = s.timeline_markers.new(name, frame=f); m.camera = c

# ---- 合成ノード ----
ng = sc.compositing_node_group
sw = ng.nodes["C3に切り替え"]; to = ng.nodes["文字を重ねる"]; frame = sw.parent
def inp(n, ident):
    return next(i for i in n.inputs if i.identifier == ident)
def node(t, label, x, y):
    n = ng.nodes.new(t); n.label = n.name = label; n.location = (sw.location.x + x, sw.location.y + y); n.parent = frame; return n
L = ng.links.new
lnk = next(l for l in ng.links if l.to_node == to and l.to_socket.identifier == "Background"); ng.links.remove(lnk)
# C2の帯(元動画で測った帯の高さ。画面の高さに対する割合)
BAND = [44, 38, 36, 34, 34, 32, 32, 32, 32, 32, 32, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 28, 26, 22]   # /90、コマ41〜64
bm = node("CompositorNodeBoxMask", "C2_帯の形", 250, -250)
bm.inputs["Size"].default_value[0] = 2.0
bd = node("ShaderNodeMix", "C2_帯", 250, 0); bd.data_type = "RGBA"
inp(bd, "A_Color").default_value = (0, 0, 0, 1)
L(sw.outputs[2], inp(bd, "B_Color")); L(bm.outputs[0], inp(bd, "Factor_Float"))
sz = bm.inputs["Size"]
for f, h in [(1, None)] + [(C2A + i, v) for i, v in enumerate(BAND)] + [(C3A, None)]:
    sz.default_value[1] = 2.0 if h is None else h / 90 * 1080 / 1920
    sz.keyframe_insert("default_value", index=1, frame=f)
# C5の人物(左から入る)
rl = node("CompositorNodeRLayers", "人物シーン", 250, -550); rl.scene = ps
tr = node("CompositorNodeTranslate", "人物_位置", 500, -550)
ao = node("CompositorNodeAlphaOver", "人物を重ねる", 500, 0)
L(rl.outputs["Image"], tr.inputs["Image"]); L(bd.outputs[2], inp(ao, "Background")); L(tr.outputs[0], inp(ao, "Foreground"))
L(ao.outputs[0], inp(to, "Background"))
fac = inp(ao, "Fac"); tx = tr.inputs["X"]
for f, v in ((1, 0), (C5A, 1)):
    fac.default_value = v; fac.keyframe_insert("default_value", frame=f)
for f, v in ((C5A, -480), (N, -170)):
    tx.default_value = v; tx.keyframe_insert("default_value", frame=f)
to.location.x += 800

# ---- 仮の歌詞(C1・C2)。文字シーンの文字オブジェクトを打ち替える ----
def mat(name, rgb):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*rgb, 1)
    nt.links.new(em.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"]); return m
FB, FL = bpy.data.fonts["NotoSerifJP-Black"], bpy.data.fonts["NotoSerifJP-Light"]
def text(name, body, font, px, m, loc, a, b):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body; cu.font = font; cu.size = tsize(px)
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    o = bpy.data.objects.new(name, cu); ts.collection.objects.link(o); o.data.materials.append(m)
    o.location = ((loc[0] - 960) / 100, (540 - loc[1]) / 100, 0)
    for f, h in ((1, True), (a, False), (b, True)):
        o.hide_render = h; o.keyframe_insert("hide_render", frame=f)
    return o
text("C1_大きい漢字", "歌", FB, 560, mat("文字_赤", (0.8, 0.0, 0.02)), (800, 560), 16, 19)
text("C1_縦の歌詞", "\n".join("ここに歌詞"), FL, 70, bpy.data.materials["文字_白"], (960, 540), 20, C2A)
text("C2_歌詞", "ここに歌詞", FL, 34, bpy.data.materials["文字_白"], (1190, 540), C2A, C3A)

# 一定補間(人物のスライドだけなめらか)
def fcs(idb):
    ad = idb.animation_data
    if not (ad and ad.action): return []
    a = ad.action
    return list(getattr(a, "fcurves", None) or [fc for l in a.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves])
for idb in [ng] + list(ts.objects) + [bpy.data.objects[n] for n in MNQ]:
    for fc in fcs(idb):
        lin = "人物_位置" in fc.data_path or (idb.name == "歌詞" and fc.data_path == "scale")
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR" if lin else "CONSTANT"

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/rs_chr.blend"))

# ---- トレス用の下絵(灰色・輪郭つき) ----
def trace(s, cam_o, f, name):
    s.camera = cam_o; s.frame_set(f); old = (s.render.engine, s.render.use_compositing, s.render.film_transparent)
    s.render.engine = "BLENDER_WORKBENCH"; s.render.use_compositing = False; s.render.film_transparent = False
    sh = s.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; s.display.shading.show_object_outline = True
    s.render.filepath = os.path.abspath(f"out/trace_{name}.png"); bpy.ops.render.render(write_still=True, scene=s.name)
    s.render.engine, s.render.use_compositing, s.render.film_transparent = old
trace(sc, C1, 10, "C1"); trace(sc, C2, 50, "C2"); trace(ps, C5, 115, "C5")
sc.camera = C1
for f in (10, 17, 30, 45, 60, 100, 112, 120):
    sc.frame_set(f); sc.render.filepath = os.path.abspath(f"out/t_{f:03d}.png"); bpy.ops.render.render(write_still=True, scene=sc.name)
print("DONE")
