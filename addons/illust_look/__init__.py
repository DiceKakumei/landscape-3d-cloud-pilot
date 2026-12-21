"""イラスト調で出力するアドオン(Blender 5.0以降)

レンダープロパティ >「イラスト調」で「オンにする」を押すと、必要なパスとコンポジットノードを用意する。
ノードの中身は「イラスト調」というノードグループ1つ。コンポジットエディタで開いて手直しもできる。

塗り: 拡散光のパスを平均で割って段に分け、拡散色のパスに掛け直す(セル塗り)
金属: 光沢のパスを桑原フィルターでならして段に分ける
筆  : 塗りの全体に異方性の桑原フィルターと、絵の具のむら
線  : 1/深度のラプラシアン(平らな面では0になる)と、法線のSobel → 太らせる → ノイズで揺らす

スクリプトから使うとき: import illust_look; illust_look.enable(scene, 影の濃さ=.6)
"""
import bpy

GROUP, TREE, BACKUP = "イラスト調", "イラスト調の出力", "illust_look_previous"
OLD = {"Diffuse Direct": "DiffDir", "Diffuse Indirect": "DiffInd", "Diffuse Color": "DiffCol", "Glossy Direct": "GlossDir",
       "Glossy Indirect": "GlossInd", "Glossy Color": "GlossCol", "Emission": "Emit", "Depth": "Z"}
PASSES = [("Image", (0, 0, 0, 1)), ("Depth", 1.0), ("Normal", (0, 0, 1)),
          ("Diffuse Direct", (0, 0, 0, 1)), ("Diffuse Indirect", (0, 0, 0, 1)), ("Diffuse Color", (0, 0, 0, 1)),
          ("Glossy Direct", (0, 0, 0, 1)), ("Glossy Indirect", (0, 0, 0, 1)), ("Glossy Color", (0, 0, 0, 1)),
          ("Emission", (0, 0, 0, 1)), ("Denoising Albedo", (0, 0, 0, 1)), ("Denoising Normal", (0, 0, 0))]
# 名前: (初期値, 最小, 最大, 説明)
SLIDERS = {
    "線の太さ": (3.0, 0, 20, "横2880の画像での画素数。解像度に合わせて自動で変わる"),
    "線の濃さ": (1.0, 0, 1, "0で線なし"),
    "細い線の濃さ": (.55, 0, 1, "浅い段差に引く線"),
    "線のゆれ": (14.0, 0, 60, "手で描いたような線のぶれ"),
    "太い線の段差": (.02, 0, 1, "カメラからの距離に対する割合。小さいほど線が増える"),
    "細い線の段差": (.005, 0, 1, "カメラからの距離に対する割合。小さいほど線が増える"),
    "角の線": (1.1, .1, 6, "面の向きの変化。小さいほど線が増える"),
    "影の濃さ": (.55, 0, 1, "影の段をどれだけ暗くするか"),
    "影の範囲": (.74, 0, 2, "平均の明るさの何倍より暗い所を影にするか"),
    "筆の大きさ": (7.0, 0, 40, "桑原フィルターの大きさ。大きいほど遅い"),
    "絵の具のむら": (.4, 0, 2, "色の濃淡のむら"),
    "彩度": (1.35, 0, 3, "1で元の色"),
}


def _sock(socks, name):
    for n in (name, OLD.get(name)):
        for s in socks:
            if s.name == n and s.enabled:
                return s


def build():
    """ノードグループ「イラスト調」を作って返す"""
    g = bpy.data.node_groups.new(GROUP, "CompositorNodeTree")
    face = g.interface
    for name, v in PASSES:
        kind = "NodeSocketFloat" if isinstance(v, float) else "NodeSocketVector" if len(v) == 3 else "NodeSocketColor"
        s = face.new_socket(name, in_out="INPUT", socket_type=kind)
        s.default_value, s.hide_value = v, True
    for name, (v, lo, hi, text) in SLIDERS.items():
        s = face.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")
        s.default_value, s.min_value, s.max_value, s.description = v, lo, hi, text
    s = face.new_socket("線の色", in_out="INPUT", socket_type="NodeSocketColor")
    s.default_value = (.012, .014, .045, 1)
    for name in ("Image", "線"):
        face.new_socket(name, in_out="OUTPUT", socket_type="NodeSocketColor")

    def node(kind, label="", inputs=(), **props):
        n = g.nodes.new(kind)
        n.label, n.location = label, (220 * (len(g.nodes) % 14), -330 * (len(g.nodes) // 14))
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in dict(inputs).items():
            s = n.inputs[k] if isinstance(k, int) else _sock(n.inputs, k)
            if s is None:
                raise KeyError(f"{kind} に {k} が無い: {[i.name for i in n.inputs]}")
            if isinstance(v, bpy.types.NodeSocket):
                g.links.new(v, s)
            else:
                s.default_value = v
        return n

    def calc(op, a, b=0.0, clamp=False):
        return node("ShaderNodeMath", "", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def mix(fac, a, b, blend="MIX"):
        return node("ShaderNodeMix", "", {0: fac, 6: a, 7: b}, data_type="RGBA", blend_type=blend).outputs[2]

    def gray(v):  # 数値 → 掛け算に使う灰色
        return node("ShaderNodeCombineXYZ", "灰", {0: v, 1: v, 2: v}).outputs[0]

    def step(v, at, soft):
        """at の前後 at*soft でなめらかに 0→1"""
        return node("ShaderNodeMapRange", "しきい値", {"Value": v, "From Min": calc("MULTIPLY", at, 1 - soft), "From Max": calc("MULTIPLY", at, 1 + soft)}, clamp=True).outputs[0]

    def bw(c):
        return node("CompositorNodeRGBToBW", "明るさ", {"Image": c}).outputs[0]

    def kuwahara(c, size, **kw):
        return node("CompositorNodeKuwahara", "筆", {"Image": c, "Size": size, "Type": "Anisotropic", **kw}).outputs[0]

    def edge(c, kind):
        return bw(node("CompositorNodeFilter", "輪郭", {"Image": c, "Type": kind}).outputs[0])

    def size2(v):
        return node("ShaderNodeCombineXYZ", "", {0: v, 1: v}).outputs[0]

    I = node("NodeGroupInput", "入力").outputs
    dim = node("ShaderNodeSeparateXYZ", "", {0: _sock(node("CompositorNodeImageInfo", "画像の大きさ", {"Image": I["Image"]}).outputs, "Dimensions")}).outputs
    px = calc("DIVIDE", calc("MAXIMUM", dim[0], dim[1]), 2880.0)
    uv = _sock(node("CompositorNodeImageCoordinates", "座標", {"Image": I["Image"]}).outputs, "Uniform")

    def clean(c):
        return node("CompositorNodeDenoise", "ノイズ除去", {"Image": c, "Albedo": I["Denoising Albedo"], "Normal": I["Denoising Normal"]}).outputs[0]

    # ---- セル塗り ----
    light = clean(mix(1.0, I["Diffuse Direct"], I["Diffuse Indirect"], "ADD"))
    # 段の境目がざらつかないように、影のふちを残したままならす
    light = node("CompositorNodeKuwahara", "光をならす", {"Image": light, "Size": calc("MULTIPLY", px, 10.0), "Type": "Classic"}).outputs[0]
    lum = calc("MAXIMUM", bw(light), 1e-4)
    mean = calc("MAXIMUM", _sock(node("CompositorNodeLevels", "平均の光", {"Image": light}).outputs, "Mean"), 1e-4)
    tone = calc("DIVIDE", lum, mean)
    band = calc("ADD", calc("SUBTRACT", 1.04, calc("MULTIPLY", I["影の濃さ"], 1.13)), calc("MULTIPLY", step(tone, I["影の範囲"], .05), calc("MULTIPLY", I["影の濃さ"], 1.13)))
    band = calc("MAXIMUM", band, .04)
    band = calc("ADD", band, calc("MULTIPLY", step(tone, 1.45, .04), .5))
    band = calc("ADD", band, calc("MULTIPLY", step(tone, 2.6, .05), .9))
    paint = mix(1.0, I["Diffuse Color"], mix(1.0, light, gray(calc("DIVIDE", band, tone)), "MULTIPLY"), "MULTIPLY")

    # ---- 金属の照り ----
    gloss = clean(mix(1.0, I["Glossy Color"], mix(1.0, I["Glossy Direct"], I["Glossy Indirect"], "ADD"), "MULTIPLY"))
    gloss = kuwahara(gloss, calc("MULTIPLY", I["筆の大きさ"], calc("MULTIPLY", px, 1.3)))
    shine = calc("DIVIDE", calc("MAXIMUM", bw(gloss), 1e-4), mean)
    cut = calc("ADD", calc("MULTIPLY", step(shine, .10, .2), .14), calc("MULTIPLY", step(shine, .34, .12), .34))
    cut = calc("ADD", cut, calc("MULTIPLY", step(shine, 1.0, .1), .9))
    paint = mix(1.0, paint, mix(1.0, gloss, gray(calc("DIVIDE", cut, shine)), "MULTIPLY"), "ADD")
    paint = mix(1.0, paint, I["Emission"], "ADD")

    # ---- 筆あと・むら・彩度 ----
    paint = kuwahara(paint, calc("MULTIPLY", I["筆の大きさ"], px), Uniformity=6, Sharpness=.9, Eccentricity=1.6)
    blot = node("ShaderNodeTexNoise", "絵の具のむら", {"Vector": uv, "Scale": 9.0, "Detail": 5.0, "Roughness": .6}).outputs[0]
    paint = mix(1.0, paint, gray(calc("ADD", 1.0, calc("MULTIPLY", calc("SUBTRACT", blot, .5), I["絵の具のむら"]))), "MULTIPLY")
    paint = node("CompositorNodeHueSat", "彩度", {"Image": paint, "Saturation": I["彩度"]}).outputs[0]
    # 面が無い所(空・背景)は塗り直しようがないので、元の絵をそのまま使う。深度の「遠い」の値はエンジンで違うので法線で見分ける
    size = node("ShaderNodeVectorMath", "面があるか", {0: I["Normal"]}, operation="LENGTH")
    paint = mix(calc("LESS_THAN", _sock(size.outputs, "Value"), .1), paint, I["Image"])

    # ---- 輪郭線 ----
    near = calc("DIVIDE", 1.0, calc("MAXIMUM", I["Depth"], 1e-6))
    # 段差の割合。ラプラシアンの中心の重み1・周り-1/8×8なので、まっすぐな段差での値は段差の3/8
    drop = calc("DIVIDE", calc("ABSOLUTE", edge(near, "Laplace")), calc("MULTIPLY", calc("MAXIMUM", near, 1e-9), .375))
    turn = edge(node("ShaderNodeVectorMath", "法線を正の値に", {0: I["Normal"], 1: (1, 1, 1)}, operation="ADD").outputs[0], "Sobel")
    thick = calc("MAXIMUM", step(drop, I["太い線の段差"], .4), step(turn, I["角の線"], .3))
    thin = calc("MULTIPLY", step(drop, I["細い線の段差"], .5), I["細い線の濃さ"])
    reach = calc("ROUND", calc("MULTIPLY", I["線の太さ"], px))
    line = calc("MAXIMUM", node("CompositorNodeDilateErode", "太らせる", {0: thick, "Size": reach}).outputs[0], thin)
    line = node("CompositorNodeBlur", "線をなめらかに", {"Image": line, "Size": size2(calc("MULTIPLY", px, 1.6))}).outputs[0]
    wob = node("ShaderNodeTexNoise", "手のぶれ", {"Vector": uv, "Scale": 22.0, "Detail": 2.0}).outputs[1]
    wob = node("ShaderNodeVectorMath", "", {0: wob, 1: (.5, .5, .5)}, operation="SUBTRACT").outputs[0]
    wob = node("ShaderNodeVectorMath", "", {0: wob, 1: size2(calc("MULTIPLY", I["線のゆれ"], px))}, operation="MULTIPLY").outputs[0]
    line = node("CompositorNodeDisplace", "線を揺らす", {"Image": line, "Displacement": wob}).outputs[0]
    line = calc("MULTIPLY", line, I["線の濃さ"], clamp=True)

    out = node("NodeGroupOutput", "出力")
    ink = mix(1.0, I["線の色"], mix(1.0, paint, (.4, .4, .4, 1), "MULTIPLY"), "DARKEN")  # 暗い場面で線のほうが明るくならないように
    g.links.new(mix(line, paint, ink), out.inputs["Image"])
    g.links.new(line, out.inputs["線"])
    return g


def look_node(scene):
    """このシーンのイラスト調ノード(つまみの本体)。オフなら None"""
    t = scene.compositing_node_group
    return next((n for n in t.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith(GROUP)), None) if t else None


def enable(scene, **sliders):
    """イラスト調をオンにして、つまみのノードを返す。使っていたコンポジットは残しておき、disable() で戻す"""
    n = look_node(scene)
    for vl in scene.view_layers:
        for p in ("z", "normal", "diffuse_direct", "diffuse_indirect", "diffuse_color", "glossy_direct", "glossy_indirect", "glossy_color", "emit"):
            setattr(vl, f"use_pass_{p}", True)
        if hasattr(vl, "cycles"):
            vl.cycles.denoising_store_passes = True
    if n is None:
        before = scene.compositing_node_group
        if before:
            before.use_fake_user = True
        scene[BACKUP] = before.name if before else ""
        t = bpy.data.node_groups.new(TREE, "CompositorNodeTree")
        t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        scene.compositing_node_group = t
        n = t.nodes.new("CompositorNodeGroup")
        n.node_tree, n.width = bpy.data.node_groups.get(GROUP) or build(), 240
        rl, out = t.nodes.new("CompositorNodeRLayers"), t.nodes.new("NodeGroupOutput")
        rl.scene, rl.location, out.location = scene, (-400, 0), (400, 0)
        for name, _ in PASSES:
            s = _sock(rl.outputs, name)
            if s:  # EEVEE には無いパスがある。つながない入力は黒のまま働く
                t.links.new(s, n.inputs[name])
        t.links.new(n.outputs["Image"], out.inputs["Image"])
    scene.render.use_compositing = True
    for k, v in sliders.items():
        n.inputs[k].default_value = v
    return n


def disable(scene):
    if look_node(scene):
        t = scene.compositing_node_group
        scene.compositing_node_group = bpy.data.node_groups.get(scene.get(BACKUP, ""))
        if t.name.startswith(TREE) and not t.users:
            bpy.data.node_groups.remove(t)
    if BACKUP in scene:
        del scene[BACKUP]


class ILLUST_OT_toggle(bpy.types.Operator):
    """イラスト調のコンポジットをオン・オフする。オフにすると、前のコンポジットに戻る"""
    bl_idname, bl_label, bl_options = "illust_look.toggle", "イラスト調の切り替え", {"REGISTER", "UNDO"}

    def execute(self, context):
        (disable if look_node(context.scene) else enable)(context.scene)
        return {"FINISHED"}


class ILLUST_OT_reset(bpy.types.Operator):
    """つまみを初期値に戻す"""
    bl_idname, bl_label, bl_options = "illust_look.reset", "初期値に戻す", {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return look_node(context.scene) is not None

    def execute(self, context):
        enable(context.scene, **{k: v[0] for k, v in SLIDERS.items()})
        return {"FINISHED"}


class ILLUST_PT_panel(bpy.types.Panel):
    bl_idname, bl_label = "ILLUST_PT_panel", "イラスト調"
    bl_space_type, bl_region_type, bl_context = "PROPERTIES", "WINDOW", "render"

    def draw(self, context):
        lay, n = self.layout, look_node(context.scene)
        lay.operator("illust_look.toggle", text="オフにする" if n else "オンにする", icon="BRUSH_DATA", depress=bool(n))
        if not n:
            return
        if context.scene.view_settings.view_transform != "Standard":
            lay.label(text="色がくすむときは、ビュー変換を Standard に", icon="INFO")
        col = lay.column()
        col.use_property_split = True
        for k in ("線の色", *SLIDERS):
            col.prop(n.inputs[k], "default_value", text=k)
        lay.operator("illust_look.reset", icon="LOOP_BACK")


CLASSES = (ILLUST_OT_toggle, ILLUST_OT_reset, ILLUST_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
