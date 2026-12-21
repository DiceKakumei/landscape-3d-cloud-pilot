"""イラスト調のコンポジットノード(Blender 5.0)。描画の前に setup(scene, 画像の横幅) を1回呼ぶ。

塗り: 拡散光のパスを平均で割って4段に分け、拡散色のパスに掛け直す(セル塗り)
金属: 光沢のパスを桑原フィルターでならして段に分ける
筆 : 塗りの全体に異方性の桑原フィルター
線 : 深度と法線のパスを Sobel → しきい値 → 太らせる → ノイズで揺らす
"""
import bpy

INK = (.012, .014, .045, 1)


def setup(sc, width):
    vl, px = sc.view_layers[0], width / 2880  # 太さと筆の大きさは横2880で決め、解像度に合わせて縮める
    for p in ("z", "normal", "diffuse_direct", "diffuse_indirect", "diffuse_color", "glossy_direct", "glossy_indirect", "glossy_color", "emit"):
        setattr(vl, f"use_pass_{p}", True)
    vl.cycles.denoising_store_passes = True

    g = bpy.data.node_groups.new("イラスト調", "CompositorNodeTree")
    g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = g
    sc.render.use_compositing = True

    def sock(socks, *names):
        for n in names:
            for s in socks:
                if s.name == n and s.enabled:
                    return s
        raise KeyError(f"{names} が無い: {[s.name for s in socks if s.enabled]}")

    def node(kind, label="", inputs=(), **props):
        n = g.nodes.new(kind)
        n.label, n.location = label, (220 * (len(g.nodes) % 14), -330 * (len(g.nodes) // 14))
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in dict(inputs).items():
            s = n.inputs[k] if isinstance(k, int) else sock(n.inputs, k)
            if isinstance(v, bpy.types.NodeSocket):
                g.links.new(v, s)
            else:
                s.default_value = v
        return n

    def math_(op, a, b=0.0, clamp=False):
        return node("ShaderNodeMath", op, {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def mix(fac, a, b, blend="MIX"):
        n = node("ShaderNodeMix", blend, {0: fac, 6: a, 7: b}, data_type="RGBA", blend_type=blend)
        return n.outputs[2]

    def gray(v):  # 数値 → 掛け算に使う灰色
        return node("ShaderNodeCombineXYZ", "灰", {0: v, 1: v, 2: v}).outputs[0]

    def step(v, at, soft):
        return node("ShaderNodeMapRange", f"しきい値 {at}", {"Value": v, "From Min": at - soft, "From Max": at + soft}, clamp=True).outputs[0]

    def bw(c):
        return node("CompositorNodeRGBToBW", "明るさ", {"Image": c}).outputs[0]

    def kuwahara(c, size, **kw):
        return node("CompositorNodeKuwahara", "筆", {"Image": c, "Size": size, "Type": "Anisotropic", **kw}).outputs[0]

    rl = node("CompositorNodeRLayers", "パス")
    print("passes", [s.name for s in rl.outputs if s.enabled])
    P = lambda *n: sock(rl.outputs, *n)
    albedo, dnormal = P("Denoising Albedo"), P("Denoising Normal")

    def clean(c):
        return node("CompositorNodeDenoise", "ノイズ除去", {"Image": c, "Albedo": albedo, "Normal": dnormal}).outputs[0]

    # ---- セル塗り ----
    light = clean(mix(1.0, P("Diffuse Direct", "DiffDir"), P("Diffuse Indirect", "DiffInd"), "ADD"))
    lum = math_("MAXIMUM", bw(light), 1e-4)
    mean = math_("MAXIMUM", sock(node("CompositorNodeLevels", "平均の光", {"Image": light}).outputs, "Mean"), 1e-4)
    tone = math_("DIVIDE", lum, mean)
    band = math_("ADD", .42, math_("MULTIPLY", step(tone, .74, .035), .62))
    band = math_("ADD", band, math_("MULTIPLY", step(tone, 1.45, .06), .5))
    band = math_("ADD", band, math_("MULTIPLY", step(tone, 2.6, .12), .9))
    flat = mix(1.0, light, gray(math_("DIVIDE", band, tone)), "MULTIPLY")
    color = P("Diffuse Color", "DiffCol")
    paint = mix(1.0, kuwahara(color, 5 * px), flat, "MULTIPLY")

    # ---- 金属の照り ----
    gloss = clean(mix(1.0, P("Glossy Color", "GlossCol"), mix(1.0, P("Glossy Direct", "GlossDir"), P("Glossy Indirect", "GlossInd"), "ADD"), "MULTIPLY"))
    gloss = kuwahara(gloss, 9 * px)
    gl = math_("MAXIMUM", bw(gloss), 1e-4)
    gt = math_("DIVIDE", gl, mean)
    gb = math_("ADD", math_("MULTIPLY", step(gt, .10, .02), .14), math_("MULTIPLY", step(gt, .34, .04), .34))
    gb = math_("ADD", gb, math_("MULTIPLY", step(gt, 1.0, .1), .9))
    paint = mix(1.0, paint, mix(1.0, gloss, gray(math_("DIVIDE", gb, gt)), "MULTIPLY"), "ADD")
    paint = mix(1.0, paint, P("Emission", "Emit"), "ADD")

    # ---- 筆あと・絵の具のむら・彩度 ----
    paint = kuwahara(paint, 7 * px, Uniformity=6, Sharpness=.9, Eccentricity=1.6)
    uv = sock(node("CompositorNodeImageCoordinates", "座標", {"Image": P("Image")}).outputs, "Uniform")
    blot = node("ShaderNodeTexNoise", "絵の具のむら", {"Vector": uv, "Scale": 9.0, "Detail": 5.0, "Roughness": .6}).outputs[0]
    paint = mix(1.0, paint, gray(math_("ADD", .80, math_("MULTIPLY", blot, .40))), "MULTIPLY")
    paint = node("CompositorNodeHueSat", "彩度", {"Image": paint, "Saturation": 1.35}).outputs[0]

    # ---- 輪郭線 ----
    def sobel(c):
        return bw(node("CompositorNodeFilter", "輪郭", {"Image": c, "Type": "Sobel"}).outputs[0])

    depth = sobel(P("Depth", "Z"))
    normal = sobel(node("ShaderNodeVectorMath", "法線を正の値に", {0: P("Normal"), 1: (1, 1, 1)}, operation="ADD").outputs[0])
    thick = math_("MAXIMUM", step(depth, .045, .02), step(normal, 1.1, .3))   # 額縁・ランプなど大きな形
    thin = step(depth, .006, .003)                                         # タイルの目地
    thick = node("CompositorNodeDilateErode", "太らせる", {0: thick, "Size": max(1, round(3 * px))}).outputs[0]
    line = math_("MAXIMUM", thick, math_("MULTIPLY", thin, .55))
    line = node("CompositorNodeBlur", "線をなめらかに", {"Image": line, "Size": (1.6 * px, 1.6 * px)}).outputs[0]
    wob = node("ShaderNodeTexNoise", "手のぶれ", {"Vector": uv, "Scale": 22.0, "Detail": 2.0}).outputs[1]
    wob = node("ShaderNodeVectorMath", "ぶれの量", {0: node("ShaderNodeVectorMath", "", {0: wob, 1: (.5, .5, .5)}, operation="SUBTRACT").outputs[0], 1: (14 * px, 14 * px, 0)}, operation="MULTIPLY").outputs[0]
    line = node("CompositorNodeDisplace", "線を揺らす", {"Image": line, "Displacement": wob}).outputs[0]
    # 絵柄のふちは濃い絵の具がたまったように沈める
    edge = math_("MULTIPLY", step(sobel(kuwahara(color, 3 * px)), .35, .25), .35)
    paint = mix(edge, paint, INK)
    out = mix(math_("MINIMUM", line, 1.0), paint, INK)
    g.links.new(out, node("NodeGroupOutput", "出力").inputs["Image"])
