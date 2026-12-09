"""赤い晩餐: 元のblendに、元MV 2:12.7〜2:15 の演出(C3漢字タイル・C4歌詞・深紅の色)をコンポジットで足す
ケツ合わせ: コマn ↔ 元コマ3119+n。C3=65〜88、C4=89〜120。演出のない1〜64は書き出さない。
文字は別シーン「文字」の文字オブジェクト(Tabで直接打ち替えられる)。燭台・マネキンは消さずにレンダーで隠す。
使い方(blend_job): -f blend=rs.blend -f script=rs_comp_build.py → out/rs_comp.blend と確認用の静止画"""
import bpy, os, urllib.request

os.makedirs("out", exist_ok=True)
FD = os.path.abspath("fonts"); os.makedirs(FD, exist_ok=True)
for w in ("Light", "Black"):
    p = os.path.join(FD, f"NotoSerifJP-{w}.otf")
    if not os.path.exists(p):
        urllib.request.urlretrieve(f"https://github.com/notofonts/noto-cjk/raw/main/Serif/SubsetOTF/JP/NotoSerifJP-{w}.otf", p)
F_BLACK = bpy.data.fonts.load(os.path.join(FD, "NotoSerifJP-Black.otf")); F_BLACK.name = "NotoSerifJP-Black"
F_LIGHT = bpy.data.fonts.load(os.path.join(FD, "NotoSerifJP-Light.otf")); F_LIGHT.name = "NotoSerifJP-Light"

KANJI = ["歌", "詞"]
LYRIC = "ここに歌詞が入ります"
K = 2.248                                  # 元動画の測定(854幅) → 1920
TILE = round(256 * K)                      # 576px
T1 = [None, 394, 394, 286, 286, 271, 263, 263, 259, 256, 256, 254, 254,
      253, 253, 253, 254, 256, 256, 262, 262, 273, 295, 300]
T2 = [None] * 11 + [608, 608, 605, 605, 605, 602, 599, 599, 593, 593, 582, 559, 554]
TILE1_MUL = {2: 1.9}                       # 出た瞬間だけ光る
TILE2_MUL = {12: 0.45, 13: 0.45}           # 2枚目は最初の2コマ暗い(漢字なし)
KANJI_FROM = [2, 14]
CROP_CX = [760, 1160]                      # タイルに切り抜く絵の中心x
C3, N = 24, 120
O = N - 32 - C3                            # 64
C4 = O + C3 + 1                            # 89
px = lambda x: 960 + (x - 427) * K
TXT = 2.75                                 # 文字の大きさの補正(実測: 大きさ1 → VSEの1/2.75)

bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
sc = bpy.data.scenes["Scene"]
sc.frame_start, sc.frame_end = O + 1, N

# ---- 燭台・マネキンはレンダーに出さない(消さない) ----
for o in sc.objects:
    if "candelabra" in o.name:
        o.hide_render = o.hide_viewport = True
for c in bpy.data.collections:
    if "マネキン" in c.name:
        c.hide_render = c.hide_viewport = True

# ---- 文字シーン ----
ts = bpy.data.scenes.new("文字")
ts.render.engine = sc.render.engine
ts.render.film_transparent = True
ts.render.resolution_x, ts.render.resolution_y = sc.render.resolution_x, sc.render.resolution_y
ts.render.fps = sc.render.fps
ts.frame_start, ts.frame_end = sc.frame_start, sc.frame_end
ts.view_settings.view_transform = "Standard"
cd = bpy.data.cameras.new("文字カメラ"); cd.type = "ORTHO"; cd.ortho_scale = 19.2   # 1マス=100px
cam = bpy.data.objects.new("文字カメラ", cd); ts.collection.objects.link(cam); cam.location = (0, 0, 10); ts.camera = cam

def mat(name, rgb):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*rgb, 1); em.inputs["Strength"].default_value = 1
    nt.links.new(em.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m
M_BLACK, M_WHITE = mat("文字_黒", (0, 0, 0)), mat("文字_白", (1, 1, 1))

def text(name, body, font, size, m):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body; cu.font = font; cu.size = size
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    o = bpy.data.objects.new(name, cu); ts.collection.objects.link(o); o.data.materials.append(m)
    return o

def show(o, a, b):  # [a, b) だけレンダーに出す
    for f, h in ((1, True), (a, False), (b, True)):
        o.hide_render = h; o.keyframe_insert("hide_render", frame=f)

# ---- 合成ノード(元の最後のノードとGroup Outputの間に足す) ----
ng = sc.compositing_node_group
out = next(n for n in ng.nodes if n.bl_idname == "NodeGroupOutput")
ln = next(l for l in ng.links if l.to_node == out)
src = ln.from_socket; ng.links.remove(ln)
frame = ng.nodes.new("NodeFrame"); frame.label = "演出(深紅・C3タイル・文字)"
x0 = out.location.x; out.location.x += 2600
def node(t, label, x, y):
    n = ng.nodes.new(t); n.label = label; n.name = label; n.location = (x0 + x, out.location.y + y); n.parent = frame
    return n
def inp(n, ident):
    return next(i for i in n.inputs if i.identifier == ident)
L = ng.links.new

# 深紅: sRGBに直してカーブ(g1の値) → 戻す
spaces = [i.identifier for i in bpy.types.CompositorNodeConvertColorSpace.bl_rna.properties["from_color_space"].enum_items]
SRGB = "sRGB" if "sRGB" in spaces else next(s for s in spaces if "sRGB" in s)
c1 = node("CompositorNodeConvertColorSpace", "深紅_sRGBへ", 0, 0); c1.from_color_space, c1.to_color_space = "Linear Rec.709", SRGB
cv = node("CompositorNodeCurveRGB", "深紅_カーブ", 250, 0)
GRADE = [[(0, 0), (.196, .118), (.635, .686), (.824, .922), (1, 1)],
         [(0, .055), (.027, .071), (.133, .153), (.404, .125), (1, .118)],
         [(0, .059), (.020, .075), (.122, .173), (.365, .157), (1, .157)]]
for ci, pts in enumerate(GRADE):
    c = cv.mapping.curves[ci]
    c.points[0].location, c.points[1].location = pts[0], pts[-1]
    for p in pts[1:-1]:
        c.points.new(*p)
cv.mapping.update()
c2 = node("CompositorNodeConvertColorSpace", "深紅_リニアへ", 550, 0); c2.from_color_space, c2.to_color_space = SRGB, "Linear Rec.709"
L(src, c1.inputs[0]); L(c1.outputs[0], cv.inputs["Image"]); L(cv.outputs[0], c2.inputs[0])
G = c2.outputs[0]

# C3: タイル2枚を黒地に重ねる(絵をずらし、四角のマスクで抜く)
prev = None
for i, (xs, mul) in enumerate(((T1, TILE1_MUL), (T2, TILE2_MUL))):
    y = -300 - i * 300; a = 1 + next(k for k, v in enumerate(xs) if v is not None)
    mu = node("ShaderNodeMix", f"タイル{i+1}_明るさ", 800, y); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"
    inp(mu, "Factor_Float").default_value = 1
    tr = node("CompositorNodeTranslate", f"タイル{i+1}_絵の位置", 1050, y)
    bm = node("CompositorNodeBoxMask", f"タイル{i+1}_形と位置", 1050, y - 150)
    bm.inputs["Size"].default_value[0] = bm.inputs["Size"].default_value[1] = TILE / 1920   # 5.0のSizeは縦横とも画面幅が基準
    mx = node("ShaderNodeMix", f"タイル{i+1}_重ね", 1300, y); mx.data_type = "RGBA"
    if prev is None:
        inp(mx, "A_Color").default_value = (0, 0, 0, 1)
    else:
        L(prev, inp(mx, "A_Color"))
    L(G, inp(mu, "A_Color")); L(mu.outputs[2], tr.inputs["Image"]); L(tr.outputs[0], inp(mx, "B_Color")); L(bm.outputs[0], inp(mx, "Factor_Float"))
    vis = bm.inputs["Value"]; pos = bm.inputs["Position"]; bc = inp(mu, "B_Color")
    vis.default_value = 0; vis.keyframe_insert("default_value", frame=1)
    k = text(f"漢字{i+1}", KANJI[i], F_BLACK, 6.0 * TXT, M_BLACK); show(k, O + KANJI_FROM[i], C4)
    for f in range(a, C3 + 1):
        x = px(xs[f - 1])
        vis.default_value = 1; vis.keyframe_insert("default_value", frame=O + f)
        pos.default_value[0] = x / 1920; pos.default_value[1] = 0.5; pos.keyframe_insert("default_value", frame=O + f)
        m = mul.get(f, 0.85); bc.default_value = (m, m, m, 1); bc.keyframe_insert("default_value", frame=O + f)
        tr.inputs["X"].default_value = x - CROP_CX[i]; tr.inputs["X"].keyframe_insert("default_value", frame=O + f)
        k.location = ((x - 960) / 100, 0, 0); k.keyframe_insert("location", frame=O + f)
    prev = mx.outputs[2]

sw = node("ShaderNodeMix", "C3に切り替え", 1800, 0); sw.data_type = "RGBA"
L(G, inp(sw, "A_Color")); L(prev, inp(sw, "B_Color"))
sf = inp(sw, "Factor_Float")
for f, v in ((1, 0), (O + 1, 1), (C4, 0)):
    sf.default_value = v; sf.keyframe_insert("default_value", frame=f)

# 文字を一番上に重ねる
rl = node("CompositorNodeRLayers", "文字シーン", 1800, -350); rl.scene = ts
to = node("CompositorNodeAlphaOver", "文字を重ねる", 2100, 0)
L(sw.outputs[2], inp(to, "Background")); L(rl.outputs["Image"], inp(to, "Foreground")); L(to.outputs[0], out.inputs[0])

# C4: 歌詞(字間がゆっくり広がる=大きさ64→70px)
ly = text("歌詞", LYRIC, F_LIGHT, 0.64 * TXT, M_WHITE); show(ly, C4, N + 1)
ly.scale = (1, 1, 1); ly.keyframe_insert("scale", frame=C4)
ly.scale = (70 / 64,) * 3; ly.keyframe_insert("scale", frame=N)
act = ly.animation_data.action
fcs = getattr(act, "fcurves", None) or [fc for l in act.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
for fc in fcs:
    if fc.data_path == "scale":
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

def all_fcurves(idb):
    ad = idb.animation_data
    if not (ad and ad.action):
        return []
    act = ad.action
    return list(getattr(act, "fcurves", None) or [fc for l in act.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves])
for idb in [ng] + list(ts.objects):
    for fc in all_fcurves(idb):
        lin = idb.name == "歌詞" and fc.data_path == "scale"   # 歌詞の広がりだけなめらか
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR" if lin else "CONSTANT"
for f in bpy.data.fonts:
    if f.filepath and f.filepath != "<builtin>" and not f.packed_file:
        f.pack()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/rs_comp.blend"))

import json
bm0 = ng.nodes.new("CompositorNodeBoxMask")
dbg = {"boxmask_default": [list(bm0.inputs["Position"].default_value), list(bm0.inputs["Size"].default_value)]}
ng.nodes.remove(bm0)
ad = ng.animation_data
dbg["has_anim"] = bool(ad and ad.action)
fcs2 = []
if ad and ad.action:
    act2 = ad.action
    fcs2 = getattr(act2, "fcurves", None) or [fc for l in act2.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
dbg["paths"] = sorted({fc.data_path for fc in fcs2})
for f in (66, 72, 80, 90):
    sc.frame_set(f)
    dbg[f] = {n.name: [(i.identifier, list(i.default_value) if hasattr(i.default_value, "__len__") else i.default_value)
                       for i in n.inputs if not i.is_linked and i.identifier in ("Factor_Float", "Value", "Position", "Size", "X", "B_Color")]
              for n in ng.nodes if n.parent == frame}
json.dump(dbg, open("out/dbg.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
for f in (66, 72, 80, 90):
    sc.frame_set(f); sc.render.filepath = os.path.abspath(f"out/t_{f:03d}.png")
    bpy.ops.render.render(write_still=True, scene=sc.name)
print("DONE")
