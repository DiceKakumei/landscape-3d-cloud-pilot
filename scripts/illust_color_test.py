"""「色相のずらし」と「暖色と寒色の光」の確認。https://youtu.be/PbnemKNwERU の円柱を5色で描き、色相を測る。
blender --background --factory-startup --python-exit-code 1 --python scripts/illust_color_test.py -- <出力フォルダ>"""
import colorsys
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "addons"))
import illust_look as look

look.register()
out = os.path.abspath(sys.argv[-1])
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc, r = bpy.context.scene, bpy.context.scene.render
COLORS = {"黄緑": (.125, .552, .087), "ピンク": (1, .184, .815), "橙": (.85, .25, .05), "青": (.06, .20, .70), "肌": (.90, .52, .36)}


def paint(ob, col):
    m = bpy.data.materials.new(ob.name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Specular IOR Level"].default_value = (*col, 1), 0
    ob.data.materials.append(m)


bpy.ops.mesh.primitive_plane_add(size=200)
paint(bpy.context.object, (.9, .9, .9))
columns = []
for i, col in enumerate(COLORS.values()):
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=.6, depth=2.6, location=((i - 2) * 2.5, 0, 1.3))
    bpy.ops.object.shade_smooth_by_angle()
    paint(bpy.context.object, col)
    columns.append(bpy.context.object)
to_sun = Vector((-math.sin(math.radians(60)), -math.cos(math.radians(60)), math.tan(math.radians(40))))
bpy.ops.object.light_add(type="SUN", rotation=to_sun.to_track_quat("Z", "Y").to_euler())
bpy.context.object.data.energy, bpy.context.object.data.angle = 4.5, .01
sc.world = bpy.data.worlds.new("空")
sc.world.use_nodes = True
next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.15, .15, .15, 1)
bpy.ops.object.camera_add(location=(0, -20, 11.5), rotation=(math.radians(62), 0, 0))
sc.camera = bpy.context.object
sc.camera.data.lens = 58
r.resolution_x, r.resolution_y, r.engine = 1600, 560, "BLENDER_EEVEE"
sc.view_settings.view_transform = "Standard"
CLEAN = {"筆の大きさ": 0.0, "絵の具のむら": 0.0, "彩度": 1.0, "明るさの基準": .65}


def shot(name, **sliders):
    look.enable(sc, **CLEAN, **sliders)
    r.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(r.filepath)
    w, h = im.size
    data = im.pixels[:]

    def at(p):  # その点の色相(度)・彩度・明るさ
        u = world_to_camera_view(sc, sc.camera, Vector(p))
        i = (int(u.y * h) * w + int(u.x * w)) * 4
        q = colorsys.rgb_to_hsv(*data[i:i + 3])
        return round(q[0] * 360), round(q[1], 2), round(q[2], 2)

    got = {}
    for i, k in enumerate(COLORS):
        x = (i - 2) * 2.5
        got[k] = {n: at((x + .6 * math.sin(a), -.6 * math.cos(a), 1.3)) for n, a in (("光", -.8), ("地", 0), ("影", .8))}
    got["床の影"] = at((2 * 2.5 + 1.3, .75, 0))
    print(name, got, flush=True)
    return got


def gap(a, b):
    return abs((a - b + 180) % 360 - 180)


a = shot("c1_同系色だけ.png", **{"色相のずらし": 0.0, "暖色と寒色の光": 0.0})
b = shot("c2_色相をずらす.png", **{"色相のずらし": 1.0})
c = shot("c3_オーバーレイも.png", **{"暖色と寒色の光": 1.0})
for k in COLORS:
    assert gap(a[k]["影"][0], a[k]["地"][0]) < 6 and gap(a[k]["光"][0], a[k]["地"][0]) < 6, f"0なのに色相が動いた: {k} {a[k]}"
    assert gap(b[k]["地"][0], a[k]["地"][0]) < 6, f"元の色が変わった: {k} {b[k]}"
assert 140 < b["黄緑"]["影"][0] < 190 and 55 < b["黄緑"]["光"][0] < 90, b["黄緑"]
assert 235 < b["ピンク"]["影"][0] < 285 and gap(b["ピンク"]["光"][0], 350) < 25, b["ピンク"]
assert 190 < c["床の影"][0] < 240 and c["床の影"][1] > .2, f"影に寒色が乗っていない: {c['床の影']}"
r.engine, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", 16, True
look.disable(sc)
d = shot("c4_Cycles.png", **{"色相のずらし": 1.0, "暖色と寒色の光": 0.0, "影の範囲": .5})
assert 140 < d["黄緑"]["影"][0] < 190, d["黄緑"]
look.disable(sc)
r.engine = "BLENDER_EEVEE"

# 同じ5色のまま、形を 立方体・円柱・球・円すい・ドーナツ に替えて描く
M = bpy.ops.mesh
for ob, make, z in zip(columns, (lambda: M.primitive_cube_add(size=1.5, rotation=(0, 0, .6)), None, lambda: M.primitive_uv_sphere_add(segments=96, ring_count=48, radius=.95),
                                 lambda: M.primitive_cone_add(vertices=128, radius1=.9, depth=2.2), lambda: M.primitive_torus_add(major_segments=96, minor_segments=48, major_radius=.7, minor_radius=.32)),
                       (.75, 1.3, .95, 1.1, .32)):
    if make:
        make()
        new = bpy.context.object
        bpy.ops.object.shade_smooth_by_angle()
        new.data.materials.append(ob.data.materials[0])
        new.location = ob.location.x, 0, z
        bpy.data.objects.remove(ob)
for name, k in (("s1_同系色だけ.png", (0.0, 0.0)), ("s2_色相をずらす.png", (1.0, 0.0)), ("s3_オーバーレイも.png", (1.0, 1.0))):
    look.enable(sc, **CLEAN, **dict(zip(("色相のずらし", "暖色と寒色の光"), k)))
    r.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)
print("OK: 色相のずらし・暖色と寒色の光")
