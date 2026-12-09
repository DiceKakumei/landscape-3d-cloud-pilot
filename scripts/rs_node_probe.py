"""5.0のコンポジットノードの入出力名を書き出す(作る前の下調べ)"""
import bpy, json, os
os.makedirs("out", exist_ok=True)
s = bpy.context.scene
ng = s.compositing_node_group
r = {}
for t in ["CompositorNodeTranslate", "CompositorNodeCrop", "CompositorNodeBoxMask", "CompositorNodeCurveRGB",
          "CompositorNodeConvertColorSpace", "CompositorNodeAlphaOver", "ShaderNodeMix", "CompositorNodeScale",
          "CompositorNodeRLayers", "CompositorNodeSetAlpha", "CompositorNodeTransform", "CompositorNodeBrightContrast"]:
    try:
        n = ng.nodes.new(t)
        r[t] = {"in": [(i.name, i.identifier, i.type, getattr(i, "default_value", None).__repr__()[:40]) for i in n.inputs],
                "out": [o.name for o in n.outputs],
                "props": [p.identifier for p in n.bl_rna.properties if not p.is_readonly][:40]}
        if t == "CompositorNodeConvertColorSpace":
            r[t]["spaces"] = [i.identifier for i in n.bl_rna.properties["from_color_space"].enum_items]
    except Exception as e:
        r[t] = str(e)
for n in ng.nodes:
    if n.bl_idname in ("CompositorNodeGlare", "CompositorNodeEllipseMask", "CompositorNodeBoxMask", "ShaderNodeMapRange") and n.name in ("Glare", "Ellipse Mask", "Box Mask", "Map Range", "Mix", "Mix.001"):
        r["existing_" + n.name] = [(i.name, getattr(i, "default_value", None).__repr__()[:60]) for i in n.inputs if not i.is_linked]
for n in ng.nodes:
    if n.name in ("Mix", "Mix.001"):
        r["existing_" + n.name] = {"type": n.data_type, "blend": n.blend_type, "in": [(i.name, i.identifier, getattr(i, "default_value", None).__repr__()[:60]) for i in n.inputs if not i.is_linked]}
r["bg_scene"] = {sc.name: {"engine": sc.render.engine, "film_transparent": sc.render.film_transparent, "cam": sc.camera.name if sc.camera else None,
                 "frames": [sc.frame_start, sc.frame_end], "objs": len(sc.objects)} for sc in bpy.data.scenes}
r["rl"] = [(n.name, n.scene.name if n.scene else None, n.layer) for n in ng.nodes if n.bl_idname == "CompositorNodeRLayers"]
r["cam_anim"] = []
for o in s.objects:
    if o.type == "CAMERA":
        r["cam_anim"].append((o.name, o == s.camera, bool(o.animation_data and o.animation_data.action)))
json.dump(r, open("out/nodes.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
