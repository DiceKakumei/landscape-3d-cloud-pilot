"""Meshyで作った深きものども(assets/deep_one_meshy.glb)を、身長1.75mにそろえて6方向から撮るだけ(形は変えない)。
実行: gh workflow run model.yml -f script=view_deep_one_meshy -f tag=deepone-meshy-v1"""
import bpy, sys, os
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(os.path.dirname(__file__), "..", "assets", "deep_one_meshy.glb"))
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
for o in bpy.context.scene.objects: o.select_set(o.type == "MESH")
bpy.context.view_layer.objects.active = objs[0]
for o in objs:   # 親(軸変換のEmpty)を焼き込んで外す
    m = o.matrix_world.copy(); o.parent = None; o.matrix_world = m
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
lo, hi = L.bounds(objs); k = 1.75 / (hi.z - lo.z)
for o in objs:
    o.scale = (k, k, k); o.location = (o.location - (lo + hi) / 2 * 0) * k
bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
lo, hi = L.bounds(objs); c = (lo + hi) / 2
for o in objs: o.location.x -= c.x; o.location.y -= c.y; o.location.z -= lo.z
print("DIMS", [round(x, 3) for x in (hi - lo)], "faces", sum(len(o.data.polygons) for o in objs))
L.render_six(objs, outdir, samples, width, flip=True, aspect=4 / 3, dist=3.2)
