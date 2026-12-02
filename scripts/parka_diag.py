import bpy, bmesh, json, os
os.makedirs("out", exist_ok=True); r = {}
for n in ("CL_parka", "CL_hood", "CL_hood_neck", "CL_hood_under", "CL_shirt", "CL_zip_L", "CL_zip_R", "CL_ziptape_L", "CL_placket", "CL_zip_slider", "CL_pocket", "CL_rib1", "CL_cuff0_1", "CL_hem"):
    o = bpy.data.objects.get(n)
    if not o: r[n] = None; continue
    bm = bmesh.new(); bm.from_mesh(o.data)
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    r[n] = {"v": len(bm.verts), "f": len(bm.faces), "open_edges": sum(1 for e in bm.edges if e.is_boundary), "bbox": [[round(min(a), 3), round(max(a), 3)] for a in (xs, ys, zs)], "mods": [(m.name, m.type) for m in o.modifiers], "vgs": [g.name for g in o.vertex_groups][:40], "parent": str(o.parent.name if o.parent else None), "mats": [m.name for m in o.data.materials], "hide": o.hide_render}
    bm.free()
r["rig_bones_cl"] = [b.name for b in bpy.data.objects["BD_rig"].data.bones if any(k in b.name for k in ("sleeve", "hem", "hood", "zip", "shoulder", "upper_arm", "forearm", "hand.L", "spine", "chest", "neck"))]
r["all_CL_count"] = len([o for o in bpy.data.objects if o.name.startswith("CL_")])
r["clothed_names_big"] = sorted([(len(o.data.vertices), o.name) for o in bpy.data.objects if o.name.startswith("CL_") and o.type == "MESH"], reverse=True)[:12]
r["frame"] = [bpy.context.scene.frame_start, bpy.context.scene.frame_end, bpy.context.scene.render.fps]
json.dump(r, open("out/parka_diag.json", "w"), ensure_ascii=False, indent=0)
