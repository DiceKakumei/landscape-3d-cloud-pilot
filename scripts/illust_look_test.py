"""アドオン illust_look の動作確認。zip を入れて、透視カメラの別シーンを元の絵・Cycles・EEVEE で描く。
blender --background --python-exit-code 1 --python scripts/illust_look_test.py -- <アドオンのzip> <出力フォルダ>"""
import math
import os
import sys

import bpy

zip_, out = sys.argv[sys.argv.index("--") + 1:]
out = os.path.abspath(out)
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.extensions.package_install_files(filepath=os.path.abspath(zip_), repo="user_default", enable_on_install=True)
import bl_ext.user_default.illust_look as look

sc = bpy.context.scene


def mat(ob, col, metal=0.0, rough=.5, glow=0.0):
    m = bpy.data.materials.new(ob.name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = (*col, 1), metal, rough
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*col, 1), glow
    ob.data.materials.append(m)


O = bpy.ops.mesh
O.primitive_plane_add(size=40); mat(bpy.context.object, (.45, .60, .38))
O.primitive_monkey_add(size=2, location=(0, 0, 1.25), rotation=(-.5, 0, .3)); o = bpy.context.object
o.modifiers.new("s", "SUBSURF").render_levels = 2; bpy.ops.object.shade_smooth(); mat(o, (.80, .33, .20))
O.primitive_cube_add(size=1.4, location=(-2.6, .6, .7), rotation=(0, 0, .5)); mat(bpy.context.object, (.20, .38, .70))
O.primitive_uv_sphere_add(radius=.7, segments=64, ring_count=32, location=(2.3, .2, .7)); bpy.ops.object.shade_smooth(); mat(bpy.context.object, (.95, .70, .25), 1, .25)
O.primitive_uv_sphere_add(radius=.25, location=(1.5, -1.4, .25)); bpy.ops.object.shade_smooth(); mat(bpy.context.object, (1, .8, .4), glow=2)
for i in range(6):
    O.primitive_cylinder_add(radius=.18, depth=3, location=(-6 + i * 2.4, 6, 1.5)); mat(bpy.context.object, (.75, .70, .60))
bpy.ops.object.light_add(type="SUN", rotation=(.75, .2, .7)); bpy.context.object.data.energy = 3
bpy.ops.object.camera_add(location=(0, -8.5, 3.0), rotation=(math.radians(77), 0, 0)); sc.camera = bpy.context.object
sc.world = bpy.data.worlds.new("空"); sc.world.use_nodes = True
next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.45, .65, .85, 1)
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = 960, 540, 100
sc.view_settings.view_transform = "Standard"
sc.cycles.samples, sc.cycles.use_denoising = 32, True


def shot(name):
    r.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)


r.engine = "CYCLES"
mine = bpy.data.node_groups.new("前からあった合成", "CompositorNodeTree")  # 使用中のコンポジットが消えずに戻るか
mine.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
a, b = mine.nodes.new("CompositorNodeRLayers"), mine.nodes.new("NodeGroupOutput")
mine.links.new(a.outputs["Image"], b.inputs["Image"])
sc.compositing_node_group = mine
shot("0_元の絵.png")
bpy.ops.illust_look.toggle()
n = look.look_node(sc)
assert n and sum(s.is_linked for s in n.inputs) == len(look.PASSES), "Cyclesでつながらないパスがある"
shot("1_イラスト調_Cycles.png")
n.inputs["線の太さ"].default_value = 9
bpy.ops.illust_look.reset()
assert n.inputs["線の太さ"].default_value == look.SLIDERS["線の太さ"][0], "初期値に戻らない"
bpy.ops.illust_look.toggle()
assert sc.compositing_node_group == mine and not look.look_node(sc), "前のコンポジットに戻らない"
bpy.ops.illust_look.toggle()
blend = os.path.join(out, "見本.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
bpy.ops.wm.open_mainfile(filepath=blend)
sc, r = bpy.context.scene, bpy.context.scene.render
assert look.look_node(sc), "保存して開き直すと消える"
r.engine = "BLENDER_EEVEE"
bpy.ops.illust_look.toggle()
look = sys.modules["bl_ext.user_default.illust_look"]
wires = lambda: {(m.name, l.from_node.name, l.to_node.name) for m in bpy.data.materials for l in m.node_tree.links}
was = wires()
bpy.ops.illust_look.toggle()
assert wires() != was and look.paint_nodes(), "材質に塗りが入らない"
sc.illust_look.p2 = .3
assert all(abs(n.inputs["影の暗さ"].default_value - .3) < 1e-6 for _, n in look.paint_nodes()), "パネルのつまみが材質に届かない"
bpy.ops.illust_look.reset()
assert all(abs(n.inputs["影の暗さ"].default_value - .5) < 1e-6 for _, n in look.paint_nodes()), "初期値に戻らない"
bpy.ops.illust_look.toggle()
assert wires() == was, "オフにしても材質が元に戻らない"
bpy.ops.illust_look.toggle()
shot("2_イラスト調_EEVEE.png")

# ---- 「イラスト塗り」ノード単体: 種類の違うシェーダー7つに挟む(コンポジットなし) ----
bpy.ops.illust_look.toggle()
sc.compositing_node_group = None
for o in [o for o in sc.objects if o.type == "MESH" and o.name != "Plane"]:
    bpy.data.objects.remove(o)
kinds = [("ShaderNodeBsdfPrincipled", (.8, .3, .2)), ("ShaderNodeBsdfDiffuse", (.2, .45, .8)), ("ShaderNodeBsdfAnisotropic", (.95, .7, .25)),
         ("ShaderNodeBsdfGlass", (.7, .9, .95)), ("ShaderNodeSubsurfaceScattering", (.9, .6, .5)), ("ShaderNodeEmission", (1, .7, .3)), ("ShaderNodeMixShader", (.4, .7, .35))]
trees = []
for i, (kind, col) in enumerate(kinds):
    bpy.ops.mesh.primitive_monkey_add(size=1.5, location=(-4.2 + i * 1.4, .2 * (i % 2), .85), rotation=(-.35, 0, 0))
    ob = bpy.context.object
    ob.modifiers.new("s", "SUBSURF").render_levels = 2
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    b, end = nt.nodes.new(kind), nt.nodes.new("ShaderNodeOutputMaterial")
    if kind == "ShaderNodeMixShader":  # 市松で、色の面と透明を混ぜる
        ck, d, t = nt.nodes.new("ShaderNodeTexChecker"), nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeBsdfTransparent")
        ck.inputs["Scale"].default_value, d.inputs[0].default_value = 6, (*col, 1)
        for a, z in ((ck.outputs[1], b.inputs[0]), (d.outputs[0], b.inputs[1]), (t.outputs[0], b.inputs[2])):
            nt.links.new(a, z)
    else:
        b.inputs[0].default_value = (*col, 1)
    nt.links.new(b.outputs[0], end.inputs["Surface"])
    ob.data.materials.append(m)
    trees.append((nt, b))
sc.camera.location = (0, -15, 4.2)
r.resolution_x, r.resolution_y = 1280, 420
shot("3_ノード前_EEVEE.png")
r.engine = "CYCLES"
shot("5_ノード前_Cycles.png")
for nt, b in trees:
    n = look.add_paint(nt, b.outputs[0])
    assert n.inputs["Shader"].links[0].from_node == b and n.outputs[0].links[0].to_node.type == "OUTPUT_MATERIAL", "つなぎ方が違う"
auto = lambda i, k: next(n for n in trees[i][0].nodes if n.type == "GROUP").inputs[k].default_value
assert auto(2, "金属の照り") == auto(3, "そのまま通す") == auto(5, "そのまま通す") == 1 and auto(1, "そのまま通す") == 0, "種類ごとの初期値が違う"
shot("6_ノード後_Cycles.png")
r.engine = "BLENDER_EEVEE"
shot("4_ノード後_EEVEE.png")
import numpy as np


def px(name):
    im = bpy.data.images.load(os.path.join(out, name))
    a = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(a)
    return a


gap = float(np.abs(px("5_ノード前_Cycles.png") - px("6_ノード後_Cycles.png")).mean())
print("Cyclesでの差", gap)
assert gap < .01, "Cyclesで元のシェーダーが出ていない"

# ---- 材質ごとの輪郭線(コンポジットなし) ----
def faces(ob):
    return len(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)


heads = [o for o in sc.objects if o.name.startswith("Suzanne")]
mats = [o.data.materials[0] for o in heads]
plain, HEAD = faces(heads[0]), heads[0].name
mats[0].illust_outline.on = True
assert faces(heads[0]) == plain * 2 and faces(heads[1]) == plain, "線が、その材質の物だけに付いていない"
mats[0].illust_outline.on = False
assert faces(heads[0]) == plain and not any(m.type == "NODES" for m in heads[0].modifiers), "オフにしても線が残る"
heads[1].data.materials.append(mats[0])  # 1つの物に材質が2つ。線は片方の面だけに付く
for f in heads[1].data.polygons:
    f.material_index = int(f.center.x > 0)
half = sum(f.material_index for f in heads[1].evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
mats[0].illust_outline.on = True
assert faces(heads[1]) == plain + half, "材質2つの物で、線の付く面が違う"
for i, w, c in ((2, .02, None), (3, .03, (.3, .02, .02)), (4, .01, None), (6, .05, (.02, .15, .05))):
    o = mats[i].illust_outline
    o.on, o.width = True, w
    if c:
        o.color = c
shot("7_材質の輪郭線_EEVEE.png")
r.engine = "CYCLES"
shot("8_材質の輪郭線_Cycles.png")
bpy.ops.illust_look.toggle()  # 全体のイラスト調と一緒に使っても、線の材質には塗りが入らない
bpy.ops.illust_look.toggle()
r.engine = "BLENDER_EEVEE"
bpy.ops.illust_look.toggle()
assert not any(n.type == "GROUP" for m in bpy.data.materials if m.name.startswith(look.OUTLINE) for n in m.node_tree.nodes), "線の材質に塗りが入った"
bpy.ops.illust_look.toggle()
blend = os.path.join(out, "ノードと輪郭線の見本.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
bpy.ops.wm.open_mainfile(filepath=blend)
m = bpy.data.materials["ShaderNodeBsdfPrincipled"]
m.illust_outline.width = .04
assert m.illust_outline.on and faces(bpy.data.objects[HEAD]) == plain * 2, "保存して開き直すと線が消える"
m.illust_outline.on = False
assert faces(bpy.data.objects[HEAD]) == plain, "開き直したあと、線を外せない"
print("OK: 入れる・オン・オフ・初期値・保存して開き直す")
