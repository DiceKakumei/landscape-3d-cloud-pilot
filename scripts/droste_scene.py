"""Drosteの原版を描くBlenderの見本(書斎の壁の額縁)。自分の場面に変えるときは build() と LIGHTS を書き換える。

blender --background --python-exit-code 1 --python scripts/droste_scene.py -- 出力フォルダ 何枚目 標本数 横幅
出力: 0.png(何枚目) と hole.txt(枠の内側の画素。droste.py の --hole に渡す)
既存の場面に足すときは、hole() と write_hole() の2つだけをコピーする。
"""
import math
import pathlib
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

out, no, samples, width = pathlib.Path(sys.argv[-4]), int(sys.argv[-3]), int(sys.argv[-2]), int(sys.argv[-1])
# 窓の光の色・強さ、部屋の明るさの色・強さ、ランプの強さ。1行=1枚。段ごとに順に変わる
LIGHTS = [((1, .93, .82), 3.2, (.75, .85, 1), .55, 12), ((1, .45, .18), 2.6, (.95, .60, .50), .32, 40), ((.35, .45, 1), .35, (.16, .22, .55), .22, 130)]
R = random.Random(3)


def mat(name, col, rough=.6, metal=0, glow=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*col, 1), glow
    return m


def box(size, loc, m, bevel=.008):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False)
    o.data.materials.append(m)
    b = o.modifiers.new("R", "BEVEL")
    b.width, b.segments = min(bevel, min(size) * .4), 4
    return o


def cone(r1, r2, h, loc, m):
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=r1, radius2=r2, depth=h, location=loc)
    o = bpy.context.object
    bpy.ops.object.shade_smooth_by_angle()
    o.data.materials.append(m)
    return o


def hole(w, h, x, y, z):
    """次の段が入る面。枠の一番手前の縁と同じ奥行きに、カメラに正対させて置く(奥まらせると、枠の厚みが面に重なる)"""
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x, y, z), rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object
    o.name, o.scale = "hole", (w, h, 1)
    o.data.materials.append(mat("hole", (.5, .5, .5), 1))
    return o


def write_hole(o, path):
    """枠の内側を画素で書き出す"""
    s = bpy.context.scene
    bpy.context.view_layer.update()
    W, H = (v * s.render.resolution_percentage / 100 for v in (s.render.resolution_x, s.render.resolution_y))
    p = [world_to_camera_view(s, s.camera, o.matrix_world @ v.co) for v in o.data.vertices]
    x, y = sorted(q.x * W for q in p), sorted((1 - q.y) * H for q in p)
    assert max(x[1] - x[0], x[3] - x[2], y[1] - y[0], y[3] - y[2]) < .5, "枠がカメラに正対していない"
    pathlib.Path(path).write_text(f"{x[0]:.2f},{y[0]:.2f},{x[3]:.2f},{y[3]:.2f}")


def build(lamp):
    """壁は y=0、カメラは -y 側。枠の中心は (0, 1.6)"""
    wall, panel, wood = mat("壁", (.10, .26, .25), .9), mat("腰板", (.30, .15, .075), .5), mat("机", (.36, .17, .075), .45)
    gold, dark = mat("金", (.85, .55, .16), .3, .8), mat("黒檀", (.05, .028, .02), .4)
    box((8, .1, 5), (0, .05, 1.6), wall)
    for i in range(17):  # 腰板
        box((.43, .05, .95), (-3.6 + i * .45, -.025, .45), panel, .015)
    box((8, .09, .07), (0, -.045, .96), panel, .02)
    w, h = 1.28, .72  # 枠の内側。16:9
    for t, d, m in ((.10, .10, dark), (.035, .13, gold)):  # 外の縁と内の縁。手前の面は内の縁が y=-.13
        for s in (-1, 1):
            box((w + 2 * t, d, t), (0, -d / 2, 1.6 + s * (h + t) / 2), m)
            box((t, d, h), (s * (w + t) / 2, -d / 2, 1.6), m)  # 横の板と重ねない(重なると角が黒くなる)
    o = hole(w, h, 0, -.1301, 1.6)
    box((3.6, .55, .06), (0, -.30, .93), wood, .015)  # 飾り棚
    cols = [(.55, .09, .06), (.10, .20, .42), (.70, .50, .16), (.16, .33, .18), (.62, .56, .45)]
    books = [mat(f"本{i}", c, .7) for i, c in enumerate(cols)]
    for x0, n in ((-1.62, 9), (.98, 5)):
        x = x0
        for _ in range(n):
            t, k = R.uniform(.035, .065), R.uniform(.22, .33)
            box((t, .2, k), (x + t / 2, -.30, .96 + k / 2), R.choice(books), .006)
            x += t + .003
    cone(.09, .07, .03, (1.45, -.32, .975), gold)
    cone(.014, .014, .34, (1.45, -.32, 1.15), gold)
    cone(.17, .10, .20, (1.45, -.32, 1.40), mat("傘", (1, .72, .36), .8, 0, lamp / 40))
    for z, e in ((1.22, .5), (1.58, .25)):
        bpy.ops.object.light_add(type="POINT", location=(1.45, -.36, z))
        bpy.context.object.data.energy, bpy.context.object.data.color, bpy.context.object.data.shadow_soft_size = lamp * e, (1, .62, .28), .08
    cone(.075, .10, .17, (-.92, -.32, 1.045), mat("鉢", (.62, .24, .12), .8))  # 鉢植え
    leaf = mat("葉", (.09, .30, .10), .6)
    for i in range(26):
        a, r = i * 2.4, .05 + .10 * (i / 26)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=.05, location=(-.92 + r * math.cos(a), -.32 + r * math.sin(a), 1.17 + .16 * (1 - i / 26)))
        l = bpy.context.object
        l.scale, l.rotation_euler = (1.5, .6, .22), (0, -.7 + .5 * i / 26, a)
        bpy.ops.object.shade_smooth()
        l.data.materials.append(leaf)
    for x, z, a in ((-1.75, 1.95, .34), (1.78, 2.05, .30)):  # 小さい額
        box((a, .05, a * 1.25), (x, -.025, z), gold)
        box((a * .78, .06, a), (x, -.03, z), R.choice(books))
    return o


bpy.ops.wm.read_homefile(use_empty=True)
sc = bpy.context.scene
sun, power, sky, amb, lamp = LIGHTS[no]
frame = build(lamp)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (*sky, 1), amb
bpy.ops.object.light_add(type="SUN", rotation=Vector((.5, .8, -.55)).to_track_quat("-Z", "Y").to_euler())
bpy.context.object.data.color, bpy.context.object.data.energy, bpy.context.object.data.angle = sun, power, .02
# カメラは枠の中心の高さから、まっすぐ正面を見る。枠が画面の中央にあると、0秒のコマが普通の1カットと同じ絵になる
bpy.ops.object.camera_add(location=(0, -5.2, 1.6), rotation=(math.pi / 2, 0, 0))
sc.camera = bpy.context.object
sc.camera.data.lens = 50
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = width, width * 9 // 16, 100
sc.render.engine = "CYCLES"
sc.cycles.samples, sc.cycles.use_denoising = samples, True
import illust_look  # Actions では自動で登録される(templates/illust-look)。写実にするならこの2行を消す

illust_look.enable(sc)
out.mkdir(parents=True, exist_ok=True)
write_hole(frame, out / "hole.txt")
sc.render.filepath = str((out / f"{no}.png").resolve())
bpy.ops.render.render(write_still=True)
