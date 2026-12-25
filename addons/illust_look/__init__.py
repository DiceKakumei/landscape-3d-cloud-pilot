"""イラスト調で出力するアドオン(Blender 5.0以降)

レンダープロパティ >「イラスト調」で「オンにする」を押すと、必要なパスとコンポジットノードを用意する。
ノードの中身は「イラスト調」というノードグループ1つ。コンポジットエディタで開いて手直しもできる。

塗りは2通りで、レンダーエンジンに合わせて選ばれる。
EEVEE : 全部の材質に「イラスト塗り」ノードを差し込む(Shader to RGB)。速く、ざらつかない。オフで元に戻る
Cycles: 材質は触らず、コンポジットで塗り直す(Shader to RGB が使えないため)

塗り: 拡散光のパスを平均で割って段に分け、拡散色のパスに掛け直す(セル塗り)
金属: 光沢のパスを桑原フィルターでならして段に分ける
筆  : 塗りの全体に異方性の桑原フィルターと、絵の具のむら
色  : 影は青へ、光は暖色へ色相を回す(色相のずらし)。その上に、光は暖色・影は寒色をオーバーレイで重ねる(暖色と寒色の光)
線  : 1/深度のラプラシアン(平らな面では0になる)と、法線のSobel → 太らせる → ノイズで揺らす

「イラスト塗り」ノードは単体でも使える: シェーダーエディタの 追加(Shift+A) >「イラスト塗り」。
どんなシェーダー(BSDF・発光・Mix など)でも Shader に受け取り、イラスト調にして出す。Cycles では元のシェーダーがそのまま出る。

色を1つ決めるだけでも塗れる: マテリアルプロパティ >「イラスト調の色」で「基本の色」を選ぶと、
光が当たる面と当たらない面の色が自動で決まる(EEVEEだけ。Cycles では基本の色のふつうの材質になる)。

輪郭線は材質ごとにも付けられる: マテリアルプロパティ >「イラスト調の輪郭線」。その材質の面だけを少しふくらませ、
裏返して縁だけ見せる(ジオメトリノード)。コンポジットは要らず、EEVEE でも Cycles でも出る。

スクリプトから使うとき: import illust_look; illust_look.enable(scene, 影の濃さ=.6)
"""
import math

import bpy

GROUP, TREE, BACKUP, PAINT, COLOR = "イラスト調", "イラスト調の出力", "illust_look_previous", "イラスト塗り", "基本の色から塗る"
OUTLINE, INK, INK_COLOR = "イラスト調の輪郭線", "illust_look_ink", (.012, .014, .045)
LIGHT = "illust_light"  # 材質側の塗り分けをコンポジットへ渡すAOV。光=1、影=-1、中間=0
# 「色相のずらし」の行き先と最大の回転(色相は0〜1)。https://youtu.be/PbnemKNwERU の画面の色を測って決めた
COOL_HUE, WARM_HUE, TURN = 235 / 360, 50 / 360, 50 / 360
WARM, COOL = (.992, .718, .561, 1), (.290, .467, .784, 1)  # オーバーレイの色(sRGBの値のまま)。同じ動画の値
OLD = {"Diffuse Direct": "DiffDir", "Diffuse Indirect": "DiffInd", "Diffuse Color": "DiffCol", "Glossy Direct": "GlossDir",
       "Glossy Indirect": "GlossInd", "Glossy Color": "GlossCol", "Emission": "Emit", "Depth": "Z"}
PASSES = [("Image", (0, 0, 0, 1)), ("Depth", 1.0), ("Normal", (0, 0, 1)),
          ("Diffuse Direct", (0, 0, 0, 1)), ("Diffuse Indirect", (0, 0, 0, 1)), ("Diffuse Color", (0, 0, 0, 1)),
          ("Glossy Direct", (0, 0, 0, 1)), ("Glossy Indirect", (0, 0, 0, 1)), ("Glossy Color", (0, 0, 0, 1)),
          ("Emission", (0, 0, 0, 1)), (LIGHT, 0.0), ("Denoising Albedo", (0, 0, 0, 1)), ("Denoising Normal", (0, 0, 0))]
# 名前: (初期値, 最小, 最大, 説明)
SLIDERS = {
    "線の太さ": (3.0, 0, 20, "横2880の画像での画素数。解像度に合わせて自動で変わる"),
    "線の濃さ": (1.0, 0, 1, "0で線なし"),
    "細い線の濃さ": (.55, 0, 1, "浅い段差に引く線"),
    "線のゆれ": (14.0, 0, 60, "手で描いたような線のぶれ"),
    "線の強弱": (0.0, 0, 1, "線の太さ・濃さのむら。0で均一"),
    "太い線の段差": (.02, 0, 1, "カメラからの距離に対する割合。小さいほど線が増える"),
    "細い線の段差": (.005, 0, 1, "カメラからの距離に対する割合。小さいほど線が増える"),
    "角の線": (1.1, .1, 6, "面の向きの変化。小さいほど線が増える"),
    "影の濃さ": (.55, 0, 1, "影の段をどれだけ暗くするか"),
    "影の範囲": (.74, 0, 2, "平均の明るさの何倍より暗い所を影にするか"),
    "筆の大きさ": (7.0, 0, 40, "桑原フィルターの大きさ。大きいほど遅い"),
    "絵の具のむら": (.4, 0, 2, "色の濃淡のむら"),
    "彩度": (1.35, 0, 3, "1で元の色"),
    "色相のずらし": (0.0, 0, 1, "影を青へ、光を暖色へ寄せて色数を増やす。元の色の印象は残る"),
    "暖色と寒色の光": (0.0, 0, 1, "光の部分に暖色、影の部分に寒色を、ぼかしてオーバーレイで重ねる"),
    "コンポジットで塗る": (1.0, 0, 1, "0にすると、描いた絵の塗りをそのまま使う(EEVEEで材質側が塗るとき)"),
}


# 「イラスト塗り」ノードのつまみ。名前: (初期値, 最大, 説明)。最初の5つは、パネルから全部の材質をまとめて変えられる
PAINT_SLIDERS = {
    "明るさの基準": (.8, 10, "日なたの明るさ。影だらけになるなら下げ、影が出ないなら上げる"),
    "影になる割合": (.6, 1, "基準の何倍より暗い所を影にするか"),
    "影の暗さ": (.5, 1, "影の段をどれだけ暗くするか"),
    "仕上がりの明るさ": (.9, 10, "日なたを塗る明るさ"),
    "色相のずらし": (0.0, 1, SLIDERS["色相のずらし"][3]),
    "金属の照り": (0.0, 1, "映り込みを3段の明るさに分ける。金属は1、ふつうの物は0"),
    "そのまま通す": (0.0, 1, "1で塗り分けない。光る物・ガラスのように、当たる光で明るさが決まらない物に使う"),
}
# 「基本の色から塗る」ノードのつまみ
COLOR_SLIDERS = {
    "色相のずらし": (1.0, 1, "0で同じ色の濃淡だけ。1で、光の面を暖色へ、影の面を青へ寄せる"),
    "影の暗さ": (.5, 1, "光が当たらない面をどれだけ暗くするか"),
    "境目のゆれ": (.2, 1, "光・中間・影の境目を、手で塗ったように少し曲げる。0でまっすぐ"),
    "明るさの基準": PAINT_SLIDERS["明るさの基準"],
    "影になる割合": (.6, 10, "基準の何倍より暗い面を、光が当たらない面とするか"),
    "光になる割合": (1.5, 10, "基準の何倍より明るい面を、光が当たる面とするか"),
    "影の鮮やかさ": (0.0, 3, "影の面の色を濃くする。肌など淡い色の影が灰色っぽくなるときに上げる"),
}
SHARED = list(PAINT_SLIDERS)[:5]


def _sock(socks, name):
    for n in (name, OLD.get(name)):
        for s in socks:
            if s.name == n and s.enabled:
                return s


def _group(name, make, sliders):
    """ノードグループを返す。無ければ作る。前の版で保存したファイルの、つまみが足りないものは名前を変えて残し、作り直す"""
    g = bpy.data.node_groups.get(name)
    if g and all(k in g.interface.items_tree for k in sliders):
        return g
    if g:
        g.name = name + "(旧)"
    return make()


def turn_hue(node, kind, c, shade, lit, k, **props):
    """影(shade)の色相を青へ、光(lit)の色相を暖色へ回す。差の sin に比例させるので、行き先の反対側の色でも急に飛ばない"""
    def calc(op, a, b=0.0):
        return node("ShaderNodeMath", {0: a, 1: b}, operation=op).outputs[0]

    def pull(to, mask):
        return calc("MULTIPLY", calc("SINE", calc("MULTIPLY", calc("SUBTRACT", to, h), math.tau)), mask)

    h, s, v = node(kind + "SeparateColor", {0: c}, **props).outputs[:3]
    turn = calc("MULTIPLY", calc("ADD", pull(COOL_HUE, shade), pull(WARM_HUE, lit)), calc("MULTIPLY", k, TURN))
    s = calc("MULTIPLY", s, calc("SUBTRACT", 1.0, calc("MULTIPLY", calc("MULTIPLY", lit, k), .3)))
    v = calc("MULTIPLY", v, calc("SUBTRACT", 1.0, calc("MULTIPLY", calc("MULTIPLY", shade, k), .4)))
    return node(kind + "CombineColor", {0: calc("FRACT", calc("ADD", h, turn)), 1: s, 2: v}, **props).outputs[0]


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
    shade, lit = calc("SUBTRACT", 1.0, step(tone, I["影の範囲"], .05)), step(tone, 1.45, .04)
    paint = turn_hue(lambda kind, inputs, **p: node(kind, "", inputs, **p), "CompositorNode", paint, shade, lit, I["色相のずらし"], mode="HSV")

    # ---- 金属の照り ----
    gloss = clean(mix(1.0, I["Glossy Color"], mix(1.0, I["Glossy Direct"], I["Glossy Indirect"], "ADD"), "MULTIPLY"))
    gloss = kuwahara(gloss, calc("MULTIPLY", I["筆の大きさ"], calc("MULTIPLY", px, 1.3)))
    shine = calc("DIVIDE", calc("MAXIMUM", bw(gloss), 1e-4), mean)
    cut = calc("ADD", calc("MULTIPLY", step(shine, .10, .2), .14), calc("MULTIPLY", step(shine, .34, .12), .34))
    cut = calc("ADD", cut, calc("MULTIPLY", step(shine, 1.0, .1), .9))
    paint = mix(1.0, paint, mix(1.0, gloss, gray(calc("DIVIDE", cut, shine)), "MULTIPLY"), "ADD")
    paint = mix(1.0, paint, I["Emission"], "ADD")

    paint = mix(I["コンポジットで塗る"], I["Image"], paint)

    # ---- 筆あと・むら・彩度 ----
    paint = kuwahara(paint, calc("MULTIPLY", I["筆の大きさ"], px), Uniformity=6, Sharpness=.9, Eccentricity=1.6)
    blot = node("ShaderNodeTexNoise", "絵の具のむら", {"Vector": uv, "Scale": 9.0, "Detail": 5.0, "Roughness": .6}).outputs[0]
    paint = mix(1.0, paint, gray(calc("ADD", 1.0, calc("MULTIPLY", calc("SUBTRACT", blot, .5), I["絵の具のむら"]))), "MULTIPLY")
    paint = node("CompositorNodeHueSat", "彩度", {"Image": paint, "Saturation": I["彩度"]}).outputs[0]

    # ---- 暖色と寒色の光(オーバーレイ)。お絵かきソフトと同じ結果になるよう、sRGBに近い明るさに直してから重ねる ----
    side = calc("ADD", I[LIGHT], calc("MULTIPLY", I["コンポジットで塗る"], calc("SUBTRACT", calc("SUBTRACT", lit, shade), I[LIGHT])))
    side = node("CompositorNodeBlur", "エアブラシ", {"Image": side, "Size": size2(calc("MULTIPLY", px, 120.0))}).outputs[0]
    side = calc("MULTIPLY", side, I["暖色と寒色の光"])
    paint = node("ShaderNodeGamma", "", {0: paint, 1: 1 / 2.2}).outputs[0]
    paint = mix(calc("MAXIMUM", side, 0.0), paint, WARM, "OVERLAY")
    paint = mix(calc("MAXIMUM", calc("MULTIPLY", side, -1.0), 0.0), paint, COOL, "OVERLAY")
    paint = node("ShaderNodeGamma", "", {0: paint, 1: 2.2}).outputs[0]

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
    press = step(node("ShaderNodeTexNoise", "筆圧", {"Vector": uv, "Scale": 14.0, "Detail": 1.0}).outputs[0], .5, .35)
    line = calc("MULTIPLY", line, calc("SUBTRACT", 1.0, calc("MULTIPLY", press, I["線の強弱"])))
    line = calc("MULTIPLY", line, I["線の濃さ"], clamp=True)

    out = node("NodeGroupOutput", "出力")
    ink = mix(1.0, I["線の色"], mix(1.0, paint, (.4, .4, .4, 1), "MULTIPLY"), "DARKEN")  # 暗い場面で線のほうが明るくならないように
    g.links.new(mix(line, paint, ink), out.inputs["Image"])
    g.links.new(line, out.inputs["線"])
    return g


def build_paint(from_color=False):
    """シェーダーを受け取り、イラスト調にして出すノードグループ「イラスト塗り」を作って返す。
    from_color: シェーダーの代わりに色を1つ受け取る「基本の色から塗る」を作る"""
    g = bpy.data.node_groups.new(COLOR if from_color else PAINT, "ShaderNodeTree")
    if from_color:
        g.interface.new_socket("基本の色", in_out="INPUT", socket_type="NodeSocketColor").default_value = (.125, .552, .087, 1)
    g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader").hide_value = True  # from_color では、外すときに戻す元の材質
    for name, (v, hi, text) in (COLOR_SLIDERS if from_color else PAINT_SLIDERS).items():
        s = g.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")
        s.default_value, s.min_value, s.max_value, s.description = v, 0, hi, text
    g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")

    def node(kind, inputs=(), **props):
        n = g.nodes.new(kind)
        n.location = (220 * (len(g.nodes) % 12), -300 * (len(g.nodes) // 12))
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in dict(inputs).items():
            if isinstance(v, bpy.types.NodeSocket):
                g.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n

    def calc(op, a, b=0.0):
        return node("ShaderNodeMath", {0: a, 1: b}, operation=op).outputs[0]

    def scale(c, v):
        return node("ShaderNodeVectorMath", {0: c, "Scale": v}, operation="SCALE").outputs[0]

    def mix(fac, a, b, blend="MIX"):
        return node("ShaderNodeMix", {0: fac, 6: a, 7: b}, data_type="RGBA", blend_type=blend).outputs[2]

    def step(v, at, soft=.04):
        return node("ShaderNodeMapRange", {0: v, 1: at if isinstance(at, float) else calc("SUBTRACT", at, soft), 2: calc("ADD", at, soft)}, clamp=True).outputs[0]

    def value(rgb):  # いちばん明るい成分
        s = node("ShaderNodeSeparateColor", {0: rgb}).outputs
        return calc("MAXIMUM", calc("MAXIMUM", calc("MAXIMUM", s[0], s[1]), s[2]), 1e-4)

    I = node("NodeGroupInput").outputs
    base = calc("MAXIMUM", I["明るさの基準"], 1e-4)

    # 白い面に当たる光を測り、段に分ける
    white = node("ShaderNodeBsdfDiffuse", {"Color": (1, 1, 1, 1)})
    if from_color:  # 面の向きをゆるく乱すと、境目だけが曲がる。落ちた影のふちには効かない
        wob = node("ShaderNodeTexNoise", {"Vector": node("ShaderNodeTexCoord").outputs["Generated"], "Scale": 3.0, "Detail": 1.0}).outputs[1]
        wob = node("ShaderNodeVectorMath", {0: wob, 1: (.5, .5, .5)}, operation="SUBTRACT").outputs[0]
        wob = node("ShaderNodeVectorMath", {0: node("ShaderNodeNewGeometry").outputs["Normal"], 1: scale(wob, I["境目のゆれ"])}, operation="ADD").outputs[0]
        g.links.new(node("ShaderNodeVectorMath", {0: wob}, operation="NORMALIZE").outputs[0], white.inputs["Normal"])
    light = node("ShaderNodeShaderToRGB", {0: white.outputs[0]}).outputs
    v = value(light["Color"])
    tone = calc("DIVIDE", v, base)

    def finish_up(source, paint):
        """Cycles には Shader to RGB が無く、つないだ先は「つないでいないときの値」になる。それを0にしておき、0なら source を通す"""
        works = node("ShaderNodeMath", {1: .5}, operation="GREATER_THAN")
        works.inputs[0].default_value = 0
        g.links.new(light["Alpha"], works.inputs[0])
        g.links.new(node("ShaderNodeMixShader", {0: works.outputs[0], 1: source, 2: paint}).outputs[0], node("NodeGroupOutput").inputs[0])
        return g

    if from_color:
        shade, lit = calc("SUBTRACT", 1.0, step(tone, I["影になる割合"])), step(tone, I["光になる割合"])
        fill = turn_hue(node, "ShaderNode", I["基本の色"], shade, lit, I["色相のずらし"], mode="HSV")
        fill = node("ShaderNodeHueSaturation", {"Color": fill, "Saturation": calc("ADD", 1.0, calc("MULTIPLY", shade, I["影の鮮やかさ"]))}).outputs[0]
        # 元から明るい色は1.35倍にすると白飛びして色が転ぶ。1を超えない所で止め、足りない分は白へ寄せる
        top = value(I["基本の色"])
        gain = calc("MINIMUM", 1.35, calc("MAXIMUM", 1.0, calc("DIVIDE", 1.0, top)))
        fill = mix(calc("MULTIPLY", lit, calc("SUBTRACT", 1.0, calc("DIVIDE", gain, 1.35))), fill, scale((1, 1, 1), top))
        fill = scale(fill, calc("ADD", calc("SUBTRACT", 1.0, calc("MULTIPLY", shade, I["影の暗さ"])), calc("MULTIPLY", lit, calc("SUBTRACT", gain, 1.0))))
        node("ShaderNodeOutputAOV", {"Value": calc("SUBTRACT", lit, shade)}, aov_name=LIGHT)
        return finish_up(node("ShaderNodeBsdfDiffuse", {"Color": I["基本の色"]}).outputs[0], node("ShaderNodeEmission", {0: fill}).outputs[0])

    finish = I["仕上がりの明るさ"]
    band = calc("SUBTRACT", 1.0, calc("MULTIPLY", calc("SUBTRACT", 1.0, step(tone, I["影になる割合"])), I["影の暗さ"]))
    band = calc("ADD", band, calc("MULTIPLY", step(tone, 1.5), .35))
    band = calc("ADD", band, calc("MULTIPLY", step(tone, 2.8), .7))
    lit = calc("MULTIPLY", band, finish)

    # 元のシェーダーの色を「当たっている光」で割り、段に分けた光を掛け直す。物の色・模様・光の色みは残る
    seen = node("ShaderNodeShaderToRGB", {0: I["Shader"]}).outputs
    own = value(seen["Color"])
    # 光より明るく見えている所(発光・照り返し)まで持ち上げない
    gain = calc("MINIMUM", calc("DIVIDE", lit, v), calc("MAXIMUM", 1.0, calc("DIVIDE", lit, own)))
    gain = calc("ADD", gain, calc("MULTIPLY", calc("SUBTRACT", 1.0, gain), I["そのまま通す"]))
    fill = scale(seen["Color"], gain)
    own_light = calc("SUBTRACT", 1.0, I["そのまま通す"])  # 光る物・ガラスには色の細工をしない
    shade, lit = calc("SUBTRACT", 1.0, step(tone, I["影になる割合"])), step(tone, 1.5)
    fill = turn_hue(node, "ShaderNode", fill, shade, lit, calc("MULTIPLY", I["色相のずらし"], own_light), mode="HSV")
    node("ShaderNodeOutputAOV", {"Value": calc("MULTIPLY", calc("SUBTRACT", lit, shade), own_light)}, aov_name=LIGHT)
    # 金属は映り込みの明るさを3段に
    s = calc("DIVIDE", own, base)
    glint = calc("ADD", calc("ADD", .45, calc("MULTIPLY", step(s, .35), .4)), calc("MULTIPLY", step(s, 1.2), 1.1))
    metal = scale(seen["Color"], calc("DIVIDE", calc("MULTIPLY", glint, finish), own))
    paint = node("ShaderNodeEmission", {0: mix(I["金属の照り"], fill, metal)}).outputs[0]
    hole = node("ShaderNodeBsdfTransparent", {0: scale((1, 1, 1), calc("SUBTRACT", 1.0, seen["Alpha"]))}).outputs[0]  # 透けている分
    paint = node("ShaderNodeAddShader", {0: paint, 1: hole}).outputs[0]
    return finish_up(I["Shader"], paint)


def color_node(mat):
    """材質の「基本の色から塗る」ノード。無ければ None"""
    return next((n for n in mat.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith(COLOR)), None) if mat.node_tree else None


def set_color(mat, color=None, **sliders):
    """材質 mat を「基本の色」1つから塗る。color を省くと、初回は元の材質の色を使う。元の材質は残り、unset_color() で戻る"""
    mat.use_nodes = True
    nt, n = mat.node_tree, color_node(mat)
    if n is None:
        end = nt.get_output_node("EEVEE") or nt.nodes.new("ShaderNodeOutputMaterial")
        src = end.inputs["Surface"].links[0].from_socket if end.inputs["Surface"].is_linked else None
        n = nt.nodes.new("ShaderNodeGroup")
        n.node_tree, n.width = _group(COLOR, lambda: build_paint(True), COLOR_SLIDERS), 200
        n.location = end.location.x - 240, end.location.y
        if src:
            nt.links.new(src, n.inputs["Shader"])
            if color is None and src.node.type == "BSDF_PRINCIPLED":
                color = src.node.inputs["Base Color"].default_value
        nt.links.new(n.outputs[0], end.inputs["Surface"])
    if color is not None:
        n.inputs["基本の色"].default_value = (*color[:3], 1)
    for k, v in sliders.items():
        n.inputs[k].default_value = v
    return n


def unset_color(mat):
    n = color_node(mat)
    src = n.inputs["Shader"].links
    if src:
        for to in [l.to_socket for l in n.outputs[0].links]:
            mat.node_tree.links.new(src[0].from_socket, to)
    mat.node_tree.nodes.remove(n)


def add_paint(nt, source=None):
    """ノードツリー nt に「イラスト塗り」を足す。source(シェーダーの出力ソケット)を渡すと、そのすぐ後ろに挟む"""
    n = nt.nodes.new("ShaderNodeGroup")
    n.node_tree, n.width = _group(PAINT, build_paint, PAINT_SLIDERS), 200
    if source:
        b = source.node
        n.location = b.location.x + b.width + 40, b.location.y
        for to in [l.to_socket for l in source.links]:
            nt.links.new(n.outputs[0], to)
        nt.links.new(source, n.inputs["Shader"])
        if b.type == "BSDF_PRINCIPLED":
            m = b.inputs["Metallic"]
            n.inputs["金属の照り"].default_value = m.default_value
            if m.is_linked:
                nt.links.new(m.links[0].from_socket, n.inputs["金属の照り"])
            e = b.inputs["Emission Strength"]
            if e.is_linked or e.default_value > 0 or b.inputs["Transmission Weight"].default_value > .5:
                n.inputs["そのまま通す"].default_value = 1
        elif b.type in {"EMISSION", "BSDF_GLASS", "BSDF_REFRACTION", "BSDF_TRANSPARENT"}:
            n.inputs["そのまま通す"].default_value = 1
        elif b.type in {"BSDF_GLOSSY", "BSDF_ANISOTROPIC"}:
            n.inputs["金属の照り"].default_value = 1
    return n


def paint_nodes():
    return [(m.node_tree, n) for m in bpy.data.materials if m.node_tree and not m.library
            for n in m.node_tree.nodes if n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith(PAINT)]


def paint_materials():
    """全部の材質に「イラスト塗り」を挟む。Principled BSDF があればその後ろ、無ければ出力の手前。手で入れてある材質は触らない"""
    done = {nt for nt, _ in paint_nodes()}
    for m in bpy.data.materials:
        nt = m.node_tree
        if m.library or not nt or nt in done or m.name.startswith(OUTLINE) or color_node(m):
            continue
        ends = [b.outputs[0] for b in nt.nodes if b.type == "BSDF_PRINCIPLED" and b.outputs[0].is_linked]
        if not ends:
            ends = {l.from_socket for o in nt.nodes if o.type == "OUTPUT_MATERIAL" for l in o.inputs["Surface"].links if l.from_node.type != "EMISSION"}
        for s in ends:
            add_paint(nt, s)["auto"] = True


def unpaint_materials():
    """paint_materials() が挟んだノードだけを外す"""
    for nt, n in paint_nodes():
        if "auto" in n:
            src = n.inputs["Shader"].links
            for to in [l.to_socket for l in n.outputs[0].links]:
                if src:
                    nt.links.new(src[0].from_socket, to)
            nt.nodes.remove(n)


def set_paint(name, v):
    """つまみを、全部の材質でそろえる。このあと足すノードの初期値にもなる"""
    g = _group(PAINT, build_paint, PAINT_SLIDERS)
    next(i for i in g.interface.items_tree if i.name == name).default_value = v
    for _, n in paint_nodes():
        if name in n.inputs:  # 前の版のノードには無いつまみがある
            n.inputs[name].default_value = v


def build_outline():
    """材質「材質」の面を太さの分ふくらませ、裏返して「線の材質」にし、元の形に足すジオメトリノード"""
    g = bpy.data.node_groups.new(OUTLINE, "GeometryNodeTree")
    g.is_modifier = True
    for name, kind in (("Geometry", "Geometry"), ("材質", "Material"), ("線の材質", "Material"), ("太さ", "Float")):
        g.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocket" + kind)
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    def node(kind, inputs=(), **props):
        n = g.nodes.new(kind)
        n.location = 200 * len(g.nodes), 0
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in dict(inputs).items():
            g.links.new(v, n.inputs[k])
        return n

    I = node("NodeGroupInput").outputs
    size = node("GeometryNodeObjectInfo", {"Object": node("GeometryNodeSelfObject").outputs[0]}).outputs["Scale"]  # 物の拡大縮小で線の太さが変わらないように
    push = node("ShaderNodeVectorMath", {0: node("GeometryNodeInputNormal").outputs[0], 1: size}, operation="DIVIDE").outputs[0]
    push = node("ShaderNodeVectorMath", {0: push, "Scale": I["太さ"]}, operation="SCALE").outputs[0]
    fat = node("GeometryNodeSetPosition", {"Geometry": I["Geometry"], "Offset": push}).outputs[0]
    pick = node("GeometryNodeMaterialSelection", {"Material": I["材質"]}).outputs[0]
    fat = node("GeometryNodeSeparateGeometry", {"Geometry": fat, "Selection": pick}, domain="FACE").outputs[0]
    fat = node("GeometryNodeFlipFaces", {0: fat}).outputs[0]
    fat = node("GeometryNodeSetMaterial", {"Geometry": fat, "Material": I["線の材質"]}).outputs[0]
    both = node("GeometryNodeJoinGeometry", {0: I["Geometry"]})
    g.links.new(fat, both.inputs[0])
    g.links.new(both.outputs[0], node("NodeGroupOutput").inputs[0])
    return g


def build_ink(mat):
    """線の材質。カメラから見て裏の面(=手前側のふくらみ)と、影・映り込みには出ない"""
    ink = bpy.data.materials.new(f"{OUTLINE}_{mat.name}")
    ink.use_nodes = True
    ink.use_backface_culling = True
    nt = ink.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    back, ray, em, clear, mix, out = (N("ShaderNode" + k) for k in ("NewGeometry", "LightPath", "Emission", "BsdfTransparent", "MixShader", "OutputMaterial"))
    show = N("ShaderNodeMath")
    show.operation = "SUBTRACT"
    show.use_clamp = True
    for i, n in enumerate((back, ray, show, em, clear, mix, out)):
        n.location = 200 * i, 0
    for a, b in ((ray.outputs["Is Camera Ray"], show.inputs[0]), (back.outputs["Backfacing"], show.inputs[1]), (show.outputs[0], mix.inputs[0]),
                 (clear.outputs[0], mix.inputs[1]), (em.outputs[0], mix.inputs[2]), (mix.outputs[0], out.inputs["Surface"])):
        nt.links.new(a, b)
    return ink


def set_outline(mat, on=True, width=.02, color=INK_COLOR):
    """材質 mat が付いた物すべてに、輪郭線を付ける・外す。width は実寸(m)"""
    g = bpy.data.node_groups.get(OUTLINE) or build_outline()
    ids = {i.name: i.identifier for i in g.interface.items_tree if i.in_out == "INPUT"}
    ink = mat.get(INK)
    if on:
        if ink is None:
            ink = mat[INK] = build_ink(mat)
        next(n for n in ink.node_tree.nodes if n.type == "EMISSION").inputs[0].default_value = (*color[:3], 1)
    for ob in bpy.data.objects:
        if ob.type != "MESH" or ob.library:
            continue
        mod = next((m for m in ob.modifiers if m.type == "NODES" and m.node_group == g and m[ids["材質"]] == mat), None)
        if on and any(s.material == mat for s in ob.material_slots):
            if mod is None:
                mod = ob.modifiers.new(OUTLINE, "NODES")
                mod.node_group = g
                mod[ids["材質"]], mod[ids["線の材質"]] = mat, ink
            mod[ids["太さ"]] = width
            ob.update_tag()
        elif mod:
            ob.modifiers.remove(mod)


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
        if LIGHT not in vl.aovs:
            a = vl.aovs.add()
            a.name, a.type = LIGHT, "VALUE"
    if n is None:
        before = scene.compositing_node_group
        if before:
            before.use_fake_user = True
        scene[BACKUP] = before.name if before else ""
        t = bpy.data.node_groups.new(TREE, "CompositorNodeTree")
        t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        scene.compositing_node_group = t
        n = t.nodes.new("CompositorNodeGroup")
        n.node_tree, n.width = _group(GROUP, build, SLIDERS), 240
        rl, out = t.nodes.new("CompositorNodeRLayers"), t.nodes.new("NodeGroupOutput")
        rl.scene, rl.location, out.location = scene, (-400, 0), (400, 0)
        for name, _ in PASSES:
            s = _sock(rl.outputs, name)
            if s:  # EEVEE には無いパスがある。つながない入力は黒のまま働く
                t.links.new(s, n.inputs[name])
        t.links.new(n.outputs["Image"], out.inputs["Image"])
    scene.render.use_compositing = True
    eevee = "EEVEE" in scene.render.engine
    n.inputs["コンポジットで塗る"].default_value = 0.0 if eevee else 1.0
    if eevee:
        paint_materials()
    for k, v in sliders.items():
        if k in PAINT_SLIDERS:
            set_paint(k, v)
            if hasattr(scene, "illust_look"):  # パネルの表示もそろえる
                setattr(scene.illust_look, f"p{SHARED.index(k)}", v)
        if k in SLIDERS or k not in PAINT_SLIDERS:
            n.inputs[k].default_value = v
    return n


def disable(scene):
    unpaint_materials()
    if look_node(scene):
        t = scene.compositing_node_group
        scene.compositing_node_group = bpy.data.node_groups.get(scene.get(BACKUP, ""))
        if t.name.startswith(TREE) and not t.users:
            bpy.data.node_groups.remove(t)
    if BACKUP in scene:
        del scene[BACKUP]


def _shared(i, name):
    v, hi, text = PAINT_SLIDERS[name]
    return bpy.props.FloatProperty(name=name, default=v, min=0, max=hi, description=text, update=lambda self, context: set_paint(name, getattr(self, f"p{i}")))


class ILLUST_PG_paint(bpy.types.PropertyGroup):
    __annotations__ = {f"p{i}": _shared(i, k) for i, k in enumerate(SHARED)}


class ILLUST_OT_add_paint(bpy.types.Operator):
    """シェーダーを受け取り、イラスト調にして出すノードを足す。シェーダーのノードを選んでいれば、その後ろに挟む"""
    bl_idname, bl_label, bl_options = "illust_look.add_paint", "イラスト塗り", {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        sp = context.space_data
        return sp and sp.type == "NODE_EDITOR" and sp.tree_type == "ShaderNodeTree" and sp.edit_tree and not sp.edit_tree.library

    def invoke(self, context, event):
        context.space_data.cursor_location_from_region(event.mouse_region_x, event.mouse_region_y)
        return self.execute(context)

    def execute(self, context):
        nt = context.space_data.edit_tree
        b = nt.nodes.active
        source = next((s for s in b.outputs if s.type == "SHADER" and s.enabled), None) if b and b.select else None
        n = add_paint(nt, source)
        if not source:
            n.location = context.space_data.cursor_location
        for o in nt.nodes:
            o.select = o == n
        nt.nodes.active = n
        return {"FINISHED"}


def menu(self, context):
    if context.space_data.tree_type == "ShaderNodeTree":
        self.layout.separator()
        self.layout.operator_context = "INVOKE_DEFAULT"
        self.layout.operator("illust_look.add_paint", icon="BRUSH_DATA")


def _outline(self, context):
    set_outline(self.id_data, self.on, self.width, self.color)


class ILLUST_PG_outline(bpy.types.PropertyGroup):
    on: bpy.props.BoolProperty(name="輪郭線", description="この材質が付いた物に輪郭線を付ける", update=_outline)
    width: bpy.props.FloatProperty(name="太さ", default=.02, min=0, soft_max=.2, step=.1, precision=4, subtype="DISTANCE", update=_outline)
    color: bpy.props.FloatVectorProperty(name="色", default=INK_COLOR, size=3, min=0, max=1, subtype="COLOR", update=_outline)


class ILLUST_OT_outline_refresh(bpy.types.Operator):
    """あとからこの材質を付けた物にも、輪郭線を付ける"""
    bl_idname, bl_label, bl_options = "illust_look.outline_refresh", "同じ材質の物に付け直す", {"REGISTER", "UNDO"}

    def execute(self, context):
        _outline(context.material.illust_outline, context)
        return {"FINISHED"}


class ILLUST_PT_outline(bpy.types.Panel):
    bl_idname, bl_label = "ILLUST_PT_outline", "イラスト調の輪郭線"
    bl_space_type, bl_region_type, bl_context = "PROPERTIES", "WINDOW", "material"

    @classmethod
    def poll(cls, context):
        return context.material and not context.material.library

    def draw_header(self, context):
        self.layout.prop(context.material.illust_outline, "on", text="")

    def draw(self, context):
        o, col = context.material.illust_outline, self.layout.column()
        col.use_property_split, col.active = True, o.on
        col.prop(o, "width")
        col.prop(o, "color")
        if o.on:
            col.operator("illust_look.outline_refresh", icon="FILE_REFRESH")


class ILLUST_OT_color(bpy.types.Operator):
    """色を1つ選ぶだけで、光が当たる面と当たらない面の色を自動で決める。もう一度押すと元の材質に戻る"""
    bl_idname, bl_label, bl_options = "illust_look.color", "基本の色から塗る", {"REGISTER", "UNDO"}

    def execute(self, context):
        (unset_color if color_node(context.material) else set_color)(context.material)
        return {"FINISHED"}


class ILLUST_PT_color(bpy.types.Panel):
    bl_idname, bl_label = "ILLUST_PT_color", "イラスト調の色"
    bl_space_type, bl_region_type, bl_context = "PROPERTIES", "WINDOW", "material"

    @classmethod
    def poll(cls, context):
        return context.material and not context.material.library

    def draw(self, context):
        n, col = color_node(context.material), self.layout.column()
        col.operator("illust_look.color", text="元の材質に戻す" if n else "基本の色から塗る", icon="COLOR", depress=bool(n))
        if n:
            col.use_property_split = True
            for k in ("基本の色", *COLOR_SLIDERS):
                col.prop(n.inputs[k], "default_value", text=k)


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
        first = {k: v[0] for k, v in SLIDERS.items() if k != "コンポジットで塗る" and k in look_node(context.scene).inputs}
        if paint_nodes():
            first.update({k: PAINT_SLIDERS[k][0] for k in SHARED})
        enable(context.scene, **first)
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
        own = n.inputs["コンポジットで塗る"].default_value == 0  # 材質側が塗っている
        if own:
            for i in range(len(SHARED)):
                col.prop(context.scene.illust_look, f"p{i}")
        for k in ("線の色", *SLIDERS):
            if k not in n.inputs or own and k in ("影の濃さ", "影の範囲", "色相のずらし"):  # 前の版のノードに無い。または、材質側が塗るときは効かない
                continue
            col.prop(n.inputs[k], "default_value", text=k)
        lay.operator("illust_look.reset", icon="LOOP_BACK")


CLASSES = (ILLUST_PG_paint, ILLUST_PG_outline, ILLUST_OT_outline_refresh, ILLUST_OT_toggle, ILLUST_OT_reset, ILLUST_OT_add_paint, ILLUST_OT_color, ILLUST_PT_panel, ILLUST_PT_color, ILLUST_PT_outline)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.illust_look = bpy.props.PointerProperty(type=ILLUST_PG_paint)
    bpy.types.Material.illust_outline = bpy.props.PointerProperty(type=ILLUST_PG_outline)
    bpy.types.NODE_MT_add.append(menu)


def unregister():
    bpy.types.NODE_MT_add.remove(menu)
    del bpy.types.Scene.illust_look, bpy.types.Material.illust_outline
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
