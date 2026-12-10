"""赤い晩餐: C5の手前の人物(横から入るマネキン)を取り除く。"""
import bpy, os
sc = bpy.data.scenes["Scene"]; ng = sc.compositing_node_group
bd = ng.nodes["C2_帯"]; to = ng.nodes["文字を重ねる"]
for n in ("人物シーン", "人物_位置", "人物を重ねる"):
    ng.nodes.remove(ng.nodes[n])
ng.links.new(bd.outputs[2], next(i for i in to.inputs if i.identifier == "Background"))
ps = bpy.data.scenes["人物"]
for o in list(bpy.data.collections["マネキン_C5"].all_objects):
    if o.name != "サン": bpy.data.objects.remove(o)
bpy.data.collections.remove(bpy.data.collections["マネキン_C5"])
bpy.data.scenes.remove(ps)
for c in [o for o in bpy.data.objects if o.name == "C5_カメラ"]: bpy.data.objects.remove(c)
assert "人物" not in bpy.data.scenes
os.makedirs("out", exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/rs_chr.blend"))
sc.frame_set(115); sc.render.resolution_percentage = 50
sc.render.filepath = os.path.abspath("out/t_115.png"); bpy.ops.render.render(write_still=True, scene=sc.name)
print("DONE")
