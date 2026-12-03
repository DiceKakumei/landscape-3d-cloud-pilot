import bpy, json, os, math
from mathutils import Matrix
os.makedirs("out", exist_ok=True); rig = bpy.data.objects["BD_rig"]; o = bpy.data.objects["BD_body"]; r = {}
gi = {g.index: g.name for g in o.vertex_groups}; cnt = {}
for v in o.data.vertices:
    for g in v.groups:
        n = gi[g.group]
        if n.startswith(("index", "middle", "thumb", "hand")) and n.endswith(".L") and g.weight > 0.3: cnt[n] = cnt.get(n, 0) + 1
r["weights"] = cnt; r["mods"] = [(m.type, m.show_viewport, m.show_render) for m in o.modifiers]
r["drivers"] = len(rig.animation_data.drivers) if rig.animation_data else 0
r["parents"] = {n: rig.data.bones[n].parent.name if rig.data.bones[n].parent else None for n in ("index1.L", "index2.L", "hand.L")}
r["constraints"] = {pb.name: [c.type for c in pb.constraints] for pb in rig.pose.bones if pb.constraints and pb.name.endswith(".L")}
if rig.animation_data: rig.animation_data.action = None
def ev():
    bpy.context.view_layer.update(); m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; return [v.co.copy() for v in m.vertices]
for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
a = ev()
for nm in ("index", "middle", "ring", "pinky"):
    for i, ang in ((1, 60), (2, 70), (3, 45)):
        n = f"{nm}{i}.L"; L = rig.data.bones[n].matrix_local.to_3x3(); rig.pose.bones[n].rotation_quaternion = (L.inverted() @ Matrix.Rotation(math.radians(ang), 3, "Y") @ L).to_quaternion()
b = ev(); d = [(x - y).length for x, y in zip(a, b)]; r["max_disp"] = max(d); r["moved"] = sum(1 for x in d if x > 0.003); r["tail_index3"] = list(rig.pose.bones["index3.L"].tail)
json.dump(r, open("out/finger_diag.json", "w"), indent=1)
r["drv"] = sorted({f.data_path + "[%d]" % f.array_index for f in rig.animation_data.drivers if "index" in f.data_path or "hand.L" in f.data_path})
r["bones"] = {n: {"head": list(rig.data.bones[n].head_local), "tail": list(rig.data.bones[n].tail_local), "posed_tail": list(rig.pose.bones[n].tail), "q": list(rig.pose.bones[n].rotation_quaternion), "scale": list(rig.pose.bones[n].scale)} for n in ("hand.L", "index1.L", "index2.L", "index3.L", "middle3.L")}
json.dump(r, open("out/finger_diag.json", "w"), indent=1)
