"""アニメ調キャラの頭に「基本の色から塗る」を付けて描く(元の塗りと比べる)。blend_job.yml で動かす。
gh workflow run blend_job.yml --ref <ブランチ> -f tag=<blendを置いた下書きRelease> -f blend=<名前>.blend -f script=illust_chara_test.py -f zip=chara.zip"""
import os

import bpy
from mathutils import Vector

import illust_look as look

OUT = os.path.abspath("out")
sc, r = bpy.context.scene, bpy.context.scene.render
info = open(os.path.join(OUT, "info.txt"), "w", encoding="utf-8")
r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.film_transparent = "BLENDER_EEVEE", 1200, 900, 100, False
sc.view_settings.view_transform = "Standard"
sc.eevee.taa_render_samples = 32
for o in sc.objects:
    if o.name.startswith("PROBE"):
        o.hide_render = True

# 光は立体のテストと同じ強さ
suns = [o for o in sc.objects if o.type == "LIGHT"]
for o in suns[1:]:
    o.hide_render = True
sun = suns[0]
sun.data.energy, sun.data.angle, sun.data.use_shadow = 4.5, .01, True
sc.world = bpy.data.worlds.new("空")
sc.world.use_nodes = True
next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.15, .15, .15, 1)
back = bpy.data.materials.new("背景")
back.use_nodes = True
back.node_tree.nodes.clear()
e, end = back.node_tree.nodes.new("ShaderNodeEmission"), back.node_tree.nodes.new("ShaderNodeOutputMaterial")
e.inputs[0].default_value = (.8, .8, .8, 1)
back.node_tree.links.new(e.outputs[0], end.inputs[0])
bpy.ops.mesh.primitive_plane_add(size=20)
wall = bpy.context.object
wall.data.materials.append(back)
wall.visible_shadow = False
cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type, cam.data.ortho_scale = "ORTHO", .38


def shot(name, dr):
    dr = Vector(dr).normalized()
    side = Vector((0, 0, 1)).cross(dr)  # 画面の右
    mid = Vector((0, 0, 1.7025))  # 下端が首の切り口より上になる高さ
    cam.location, cam.rotation_euler = mid + dr * 4, dr.to_track_quat("Z", "Y").to_euler()
    wall.location, wall.rotation_euler = mid - dr * 3, dr.to_track_quat("Z", "Y").to_euler()
    sun.rotation_euler = (dr * .55 - side * .65 + Vector((0, 0, .5))).to_track_quat("Z", "Y").to_euler()
    r.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


VIEWS = {"正面": (0, -1, 0), "斜め": (.6, -.8, 0)}
for k, d in VIEWS.items():
    shot(f"a_元の塗り_{k}.png", d)

painted = 0
for m in list(bpy.data.materials):
    if not m.node_tree:
        continue
    nodes = m.node_tree.nodes
    info.write(f"{m.name} users={m.users} {sorted(n.type for n in nodes)}\n")
    em = next((n for n in nodes if n.type == "EMISSION"), None)
    if m.name.startswith("T_skin_baked"):  # 肌は、頬の赤みなどを描いた画像をそのまま基本の色にする
        n = look.set_color(m)
        m.node_tree.links.new(em.inputs["Color"].links[0].from_socket, n.inputs["基本の色"])
    elif any(n.type == "SHADERTORGB" for n in nodes):  # 明暗2色の塗り。明るいほうを基本の色にする
        two = [tuple(s.default_value)[:3] for n in nodes if n.type == "MIX" for s in n.inputs if s.type == "RGBA" and not s.is_linked and s.enabled]
        assert two, m.name
        n = look.set_color(m, max(two, key=sum))
        info.write(f"  基本の色 {max(two, key=sum)}\n")
    else:
        continue
    painted += 1
    for k, v in {"明るさの基準": .75, "光になる割合": 1.55, "色相のずらし": 1.0}.items():
        n.inputs[k].default_value = v
assert painted >= 2, "塗りを付けた材質が足りない"

# モデルに付いている太い輪郭線は消し、アドオンの細い線にする
for o in sc.objects:
    if o.name.startswith("OL_"):
        o.hide_render = True
for m in bpy.data.materials:
    if m.name.startswith("GN_hair") and m.name.endswith("ink"):
        nt = m.node_tree
        nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], nt.get_output_node("EEVEE").inputs["Surface"])
        info.write(f"線を消した {m.name}\n")
STYLE = {"筆の大きさ": 0.0, "絵の具のむら": 0.0, "彩度": 1.0, "明るさの基準": .75, "線の太さ": 0.0, "線の濃さ": .4, "線のゆれ": 0.0, "線の強弱": .7}
for over, tag in ((0.0, "b_色相をずらす"), (1.0, "c_オーバーレイも")):
    look.enable(sc, **STYLE, **{"暖色と寒色の光": over})
    for k, d in VIEWS.items():
        shot(f"{tag}_{k}.png", d)
info.close()
