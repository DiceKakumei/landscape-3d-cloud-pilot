"""アニメ調キャラの頭に「基本の色から塗る」を付けて描く(元の塗りと比べる)。blend_job.yml で動かす。
gh workflow run blend_job.yml --ref <ブランチ> -f tag=<blendを置いた下書きRelease> -f blend=<名前>.blend -f script=illust_chara_test.py -f zip=chara.zip"""
import os

import bpy
import numpy as np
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
    sun.rotation_euler = (dr * .65 - side * .5 + Vector((0, 0, .5))).to_track_quat("Z", "Y").to_euler()
    r.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


VIEWS = {"正面": (0, -1, 0), "斜め": (.6, -.8, 0)}
for k, d in VIEWS.items():
    shot(f"a_元の塗り_{k}.png", d)

# 顔は細かい凹凸で塗り分けが割れるので、面の向きを頭の丸みに寄せる。首はあごの影になるよう下向きにする
# 髪は N_head の形に沿って作られるので、元は残して隠し、複製のほうを直す
src = bpy.data.objects["N_head"]
me = bpy.data.meshes.new_from_object(src.evaluated_get(bpy.context.evaluated_depsgraph_get()))
head = bpy.data.objects.new("塗り用の頭", me)
sc.collection.objects.link(head)
head.matrix_world = src.matrix_world
src.hide_render = True
co = np.array([head.matrix_world @ v.co for v in me.vertices])
top = co[co[:, 2] > 1.6]
mid = (top.min(0) + top.max(0)) / 2
info.write(f"頭の範囲 {top.min(0)} {top.max(0)}\n")
ball = (co - mid) * (1, 1, .6)
ball /= np.linalg.norm(ball, axis=1)[:, None] + 1e-9
neck = np.clip((1.6 - co[:, 2]) / .022, 0, 1)[:, None]
under = np.column_stack([ball[:, :2] * .5, np.full(len(co), -1.0)])
own = np.array([v.vector[:] for v in me.vertex_normals])
nor = (ball * .85 + own * .15) * (1 - neck) + under * neck
nor /= np.linalg.norm(nor, axis=1)[:, None]
me.normals_split_custom_set_from_vertices(nor.tolist())
sun.data.use_shadow = False  # 顔に落ちる鼻・まつ毛・前髪の影は、点やざらつきに見える

APPROVED = {"明るさの基準": .75, "光になる割合": 1.55, "色相のずらし": 1.0}
HAIR = {**APPROVED, "色相のずらし": .5}  # 1だと赤い髪の光の面が黄土色になる
SKIN = {**APPROVED, "色相のずらし": .7, "光になる割合": 1.8, "境目のゆれ": .05, "影の暗さ": .05, "影の鮮やかさ": .35}
painted, hair = 0, []
for m in list(bpy.data.materials):
    if not m.node_tree:
        continue
    nodes = m.node_tree.nodes
    info.write(f"{m.name} users={m.users} {sorted(n.type for n in nodes)}\n")
    em = next((n for n in nodes if n.type == "EMISSION"), None)
    style = HAIR
    if m.name.startswith("T_skin"):  # 肌は、頬の赤みなどを描いた画像をそのまま基本の色にする
        n, style = look.set_color(m), SKIN
        m.node_tree.links.new(em.inputs["Color"].links[0].from_socket, n.inputs["基本の色"])
    elif any(n.type == "SHADERTORGB" for n in nodes):  # 明暗2色の塗り。明るいほうを基本の色にする
        two = [tuple(s.default_value)[:3] for n in nodes if n.type == "MIX" for s in n.inputs if s.type == "RGBA" and not s.is_linked and s.enabled]
        assert two, m.name
        n = look.set_color(m, max(two, key=sum))
        hair.append(n)
    else:
        continue
    painted += 1
    for k, v in style.items():
        n.inputs[k].default_value = v
assert painted >= 4, "塗りを付けた材質が足りない"

# モデルに付いている太い輪郭線は消し、アドオンの細い線にする
for o in sc.objects:
    if o.name.startswith("OL_"):
        o.hide_render = True
for m in bpy.data.materials:
    if m.name.startswith("GN_hair") and m.name.endswith("ink"):
        nt = m.node_tree
        nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], nt.get_output_node("EEVEE").inputs["Surface"])
        info.write(f"線を消した {m.name}\n")
STYLE = {"筆の大きさ": 0.0, "絵の具のむら": 0.0, "彩度": 1.0, "明るさの基準": .75, "線の太さ": 0.0, "線の濃さ": .4, "線のゆれ": 0.0, "線の強弱": .7, "角の線": 6.0}  # 角の線を拾うと、まつ毛の下に点が出る
for over, tag in ((0.0, "b_色相をずらす"), (.2, "c_オーバーレイも"), (.2, "d_髪の基本の色を変更")):
    if tag.startswith("d"):
        for n in hair:
            n.inputs["基本の色"].default_value = (.16, .02, .035, 1)
    look.enable(sc, **STYLE, **{"暖色と寒色の光": over})
    for k, d in VIEWS.items():
        shot(f"{tag}_{k}.png", d)
info.close()
