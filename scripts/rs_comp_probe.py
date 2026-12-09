"""赤い晩餐: コンポジット・コマ範囲・カメラの動き・燭台らしき物を書き出す(rs_inspectの補助)"""
import bpy, json, os
os.makedirs("out", exist_ok=True)
s = bpy.context.scene
info = {"frame": [s.frame_start, s.frame_end], "fps": s.render.fps, "res": [s.render.resolution_x, s.render.resolution_y],
        "engine": s.render.engine, "view": s.view_settings.view_transform, "look": s.view_settings.look,
        "use_nodes": getattr(s, "use_nodes", None), "file_format": s.render.image_settings.file_format,
        "scenes": [x.name for x in bpy.data.scenes]}
ng = getattr(s, "compositing_node_group", None) or (s.node_tree if getattr(s, "node_tree", None) else None)
info["comp"] = None if not ng else {"name": ng.name, "nodes": [(n.name, n.bl_idname) for n in ng.nodes],
                                     "links": [(l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name) for l in ng.links]}
info["anim"] = {o.name: [fc.data_path + str(fc.array_index) + f" {fc.keyframe_points[0].co[:]}->{fc.keyframe_points[-1].co[:]}"
                for fc in (o.animation_data.action.fcurves if o.animation_data and o.animation_data.action and hasattr(o.animation_data.action, 'fcurves') else [])]
                for o in s.objects if o.animation_data}
info["candle_like"] = [o.name for o in s.objects if any(k in o.name.lower() for k in ("candle", "燭", "蝋", "candelabra"))]
info["images"] = [(i.name, i.filepath, i.packed_file is not None) for i in bpy.data.images]
info["libs"] = [l.filepath for l in bpy.data.libraries]
json.dump(info, open("out/comp.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(info, ensure_ascii=False)[:8000])
