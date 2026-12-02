# 腕(体のメッシュ)がパーカーの袖を突き抜けているコマを探す。袖のたるみの効きあり/なしで数える
import bpy, os, json, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
os.makedirs("out", exist_ok=True); sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]
body = bpy.data.objects["BD_body"]; parka = bpy.data.objects["CL_parka"]
arm_groups = {"L": ("upper_arm.L", "forearm.L"), "R": ("upper_arm.R", "forearm.R")}
sel = {}
for s, gs in arm_groups.items():
    idx = [body.vertex_groups[g].index for g in gs if g in body.vertex_groups]
    sel[s] = [v.index for v in body.data.vertices if sum(g.weight for g in v.groups if g.group in idx) > 0.5]
def count(mute):
    for s in "LR": rig.pose.bones["sleeve." + s].constraints["gravity"].mute = mute
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    be = body.evaluated_get(dg); pe = parka.evaluated_get(dg); bm = be.to_mesh(); pm = pe.to_mesh()
    tree = BVHTree.FromPolygons([pe.matrix_world @ v.co for v in pm.vertices], [p.vertices[:] for p in pm.polygons])
    out = {}
    for s in "LR":
        hand = rig.matrix_world @ rig.pose.bones["hand." + s].head; n = 0; worst = 0.0
        for i in sel[s]:
            p = be.matrix_world @ bm.vertices[i].co
            if (p - hand).length < 0.09: continue
            loc, nor, _, dist = tree.find_nearest(p)
            if loc is None: continue
            d = (p - loc).dot(nor)
            if d > 0.002: n += 1; worst = max(worst, d)
        out[s] = [n, round(worst * 1000, 1)]
    be.to_mesh_clear(); pe.to_mesh_clear(); return out
res = {}
for f in range(1, sc.frame_end + 1, 10):
    sc.frame_set(f); res[f] = {"on": count(False), "off": count(True)}
json.dump(res, open("out/poke.json", "w"))
