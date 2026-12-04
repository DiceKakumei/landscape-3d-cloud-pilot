import bpy, os
from mathutils import Vector
from mathutils.bvhtree import BVHTree
os.makedirs("out", exist_ok=True); open("out/ok.txt", "w").write("ok")
sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
names = ["N_head", "N_lash", "N_lines", "FC_sclera_L", "FC_iris_L", "OL_N_head"]
I = rig.matrix_world.Identity(4)
for n in names:
    o = bpy.data.objects[n]; k = o.data.shape_keys
    dr = [(f.data_path, f.driver.variables[0].targets[0].data_path) for f in k.animation_data.drivers] if k and k.animation_data else []
    print("DIAG", n, o.parent_type, o.parent_bone, "Moff", [round(v, 4) for r in (o.matrix_world - I) for v in r if abs(v) > 1e-5],
          "ndrv", len(dr), [d for d in dr if "まばたき" in d[0]], k.animation_data.action if k and k.animation_data else None, "mods", [m.type for m in o.modifiers], flush=True)
kb = bpy.data.objects["N_head"].data.shape_keys.key_blocks
print("DIAG keys", [(b.name, b.relative_key.name, b.vertex_group, b.mute, b.value) for b in kb if b.name in ("Basis", "まばたき")])
for val in (0.0, 1.0):
    kb["まばたき"].value = val; bpy.data.objects["N_head"].data.shape_keys.update_tag(); sc.frame_set(1); bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); trees = {}
    for n in names[:5]:
        o = bpy.data.objects[n]; ev = o.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world
        trees[n] = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [list(p.vertices) for p in me.polygons]); ev.to_mesh_clear()
    for x in (0.030, 0.043, 0.055):
        for z in (1.540, 1.546, 1.551, 1.556):
            hits = []
            for n, t in trees.items():
                h = t.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)), 1.0)
                if h[0] is not None: hits.append((round(h[0].y, 4), n))
            print("RAY", val, x, z, sorted(hits)[:4], flush=True)
