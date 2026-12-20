"""
古のもの(Elder Things。ラヴクラフト「狂気の山脈にて」1936年)。Meshy製 assets/elder_things_meshy.glb を、四角形にリメッシュ → 色を焼き付け。
骨は入れない: 翼5枚・触手5組で自動の重みが崩れやすく、ショートでは体ごと揺らすだけ。色はMeshyのまま。
座標: 底の中心が原点、+Z=上、正面は-Y。横幅1.2m。
実行: gh workflow run model.yml -f script=rig_elder_things -f tag=elder-things-v1
出力: six.png(6方向) model.glb model.blend
"""
import bpy, bmesh, sys, os, math
import numpy as np
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector as V

PI = math.pi
TEX = 2048


def load():
    bpy.ops.import_scene.gltf(filepath=os.path.join(os.path.dirname(__file__), "..", "assets", "elder_things_meshy.glb"))
    ms = [o for o in L.sc().objects if o.type == "MESH"]
    for o in L.sc().objects: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    for o in L.sc().objects:
        if o.type != "MESH": bpy.data.objects.remove(o)
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    if len(ms) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = "meshy_src"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    lo, hi = L.bounds([o]); k = 1.2 / max(hi.x - lo.x, hi.y - lo.y)
    o.scale = (k, k, k); bpy.ops.object.transform_apply(scale=True)
    lo, hi = L.bounds([o]); o.location = (-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)
    bpy.ops.object.transform_apply(location=True)
    return o


def remesh(src):
    o = src.copy(); o.data = src.data.copy(); L.sc().collection.objects.link(o); o.name = "elder_things"
    for x in L.sc().objects: x.select_set(x == o)
    bpy.context.view_layer.objects.active = o
    o.data.remesh_voxel_size = 0.004; bpy.ops.object.voxel_remesh()
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0001); bpy.ops.mesh.dissolve_degenerate(threshold=0.0001)
    for i in range(4):   # 細い爪・水かきが触れ合う所の非多様体を消して穴をふさぐ(QuadriFlowは非多様体を受け付けない)
        bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.mesh.select_non_manifold()
        bm = bmesh.from_edit_mesh(o.data); bad = sum(1 for v in bm.verts if v.select); print("NONMANIFOLD", i, bad)
        if not bad: break
        bpy.ops.mesh.delete(type="VERT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.fill_holes(sides=0)
        bpy.ops.mesh.remove_doubles(threshold=0.0001)
    bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.separate(type="LOOSE"); bpy.ops.object.mode_set(mode="OBJECT")
    parts = [x for x in L.sc().objects if x.type == "MESH" and x.name.startswith("elder_things")]
    o = max(parts, key=lambda x: len(x.data.polygons))
    for x in parts:   # 小さな切れ端は捨て、残りは1つに
        if x is not o and len(x.data.polygons) < 300: bpy.data.objects.remove(x)
    keep = [x for x in L.sc().objects if x.type == "MESH" and x.name.startswith("elder_things")]
    for x in L.sc().objects: x.select_set(x in keep)
    bpy.context.view_layer.objects.active = o
    if len(keep) > 1: bpy.ops.object.join()
    o.name = "elder_things"
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.mesh.select_non_manifold()
    print("NONMANIFOLD left", sum(1 for v in bmesh.from_edit_mesh(o.data).verts if v.select)); bpy.ops.object.mode_set(mode="OBJECT")
    # QuadriFlowは、select_non_manifoldで0でも「多様体でない」と言って動かなかった(2026-12-18、2回)。
    # ボクセルの出力はそれだけで四角形の格子なので、粒(10mm)で面の数を決めて使う。
    q = sum(1 for p in o.data.polygons if len(p.vertices) == 4); print("REMESH faces", len(o.data.polygons), "quads", q)
    for p in o.data.polygons: p.use_smooth = True
    # UVを作り、元の色を焼き付ける
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003); bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("elder_col", TEX, TEX); o.data.materials.clear()
    m = bpy.data.materials.new("elder_skin"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.links.new(tn.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.3; b.inputs["Coat Weight"].default_value = 0.5; b.inputs["Coat Roughness"].default_value = 0.25
    o.data.materials.append(m); nt.nodes.active = tn
    s = L.sc(); s.render.engine = "CYCLES"; s.cycles.samples = 1; s.cycles.device = "CPU"
    bk = s.render.bake; bk.use_selected_to_active = True; bk.cage_extrusion = 0.02; bk.max_ray_distance = 0.05; bk.margin = 8
    for x in s.objects: x.select_set(x in (o, src))
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})
    img.pack(); print("BAKED", TEX)
    return o


if __name__ == "__main__":
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = load()
    o = remesh(src); bpy.data.objects.remove(src)
    lo, hi = L.bounds([o]); print("DIMS", [round(x, 3) for x in (hi - lo)], "faces", len(o.data.polygons))
    L.render_six([o], outdir, samples, width, flip=True, aspect=4 / 3, dist=3.2)
    for x in L.sc().objects: x.select_set(x == o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=f"{outdir}/model.glb", use_selection=True, export_animations=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend"))
    print("DONE")
