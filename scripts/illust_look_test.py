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
assert wires() != was and look.painted(), "材質に塗りが入らない"
bpy.ops.illust_look.toggle()
assert wires() == was, "オフにしても材質が元に戻らない"
bpy.ops.illust_look.toggle()
shot("2_イラスト調_EEVEE.png")
print("OK: 入れる・オン・オフ・初期値・保存して開き直す")
