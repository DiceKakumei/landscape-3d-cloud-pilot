# ADDONS_DIR にあるアドオンを有効にし、それぞれ1回ずつ使えることを確かめる。
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import bpy, addons_lib
on = addons_lib.enable()
r = {}
if "antlandscape" in on:
    bpy.ops.mesh.landscape_add(); r["ant_verts"] = len(bpy.context.active_object.data.vertices)
    assert r["ant_verts"] > 0, r
if "cell_fracture" in on:
    bpy.ops.mesh.primitive_cube_add(location=(10, 0, 0)); cube = bpy.context.active_object
    bpy.ops.object.add_fracture_cell_objects(source_limit=8)
    r["fracture_pieces"] = len([o for o in bpy.data.objects if o.name.startswith(cube.name + "_cell")])
    assert r["fracture_pieces"] > 0, r
if "CityGenerator" in on:
    bpy.ops.cg.import_node_group()
    r["city_nodegroup"] = "City_Generator_2.0" in bpy.data.node_groups
    assert r["city_nodegroup"], r
print("RESULT", r)
