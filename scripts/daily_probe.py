import bpy, json, os
os.makedirs("out", exist_ok=True)
rig = bpy.data.objects["BD_rig"]; rig.animation_data.action = None
for pb in rig.pose.bones: pb.location = (0,0,0); pb.rotation_quaternion = (1,0,0,0)
bpy.context.view_layer.update()
r = lambda v: [round(x, 4) for x in v]
res = {"bones": {b.name: [r(b.head_local), r(b.tail_local), b.parent.name if b.parent else None, b.use_deform] for b in rig.data.bones},
       "actions": [a.name for a in bpy.data.actions],
       "keys": [k.name for k in bpy.data.objects["N_head"].data.shape_keys.key_blocks]}
dg = bpy.context.evaluated_depsgraph_get(); bb = {}
for o in bpy.context.scene.objects:
    if o.type == "MESH" and not o.hide_render:
        e = o.evaluated_get(dg); p = [e.matrix_world @ v.co for v in e.data.vertices]
        if p: bb[o.name] = [r([min(q[i] for q in p) for i in range(3)]), r([max(q[i] for q in p) for i in range(3)]), o.parent_bone]
res["bbox"] = bb
json.dump(res, open("out/probe.json", "w"), ensure_ascii=False)
