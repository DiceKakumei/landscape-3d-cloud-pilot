import bpy, os, json
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
b = bpy.data.objects["BD_body"]; dg = bpy.context.evaluated_depsgraph_get(); ev = b.evaluated_get(dg).data
res = {"cage": {}, "eval": {}}
for name, vs in (("cage", [v.co.copy() for v in b.data.vertices]), ("eval", [v.co.copy() for v in ev.vertices])):
    vs = [v for v in vs if v.x > 0.005 and v.x < 0.2 and v.z < 0.16]
    for k in range(-13, 12):
        y0 = k * 0.01; sl = [v for v in vs if y0 <= v.y < y0 + 0.01]
        if sl: res[name][f"y{y0:+.2f}"] = {"n": len(sl), "x": [round(min(v.x for v in sl), 3), round(max(v.x for v in sl), 3)], "z": [round(min(v.z for v in sl), 3), round(max(v.z for v in sl), 3)]}
    for k in range(0, 16):
        z0 = k * 0.01; sl = [v for v in vs if z0 <= v.z < z0 + 0.01]
        if sl: res[name][f"z{z0:.2f}"] = {"n": len(sl), "x": [round(min(v.x for v in sl), 3), round(max(v.x for v in sl), 3)], "y": [round(min(v.y for v in sl), 3), round(max(v.y for v in sl), 3)]}
json.dump(res, open("out/foot_slices.json", "w"), indent=0)
