import bpy, json, os
os.makedirs("out", exist_ok=True)
nt = bpy.data.materials["T_body"].node_tree
r = {"links": [(l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier) for l in nt.links], "ramp": [(e.position, list(e.color)) for e in nt.nodes["Color Ramp"].color_ramp.elements], "ramp_interp": nt.nodes["Color Ramp"].color_ramp.interpolation, "attrs": [(n.name, n.attribute_name, n.attribute_type) for n in nt.nodes if n.bl_idname == "ShaderNodeAttribute"], "ops": {n.name: (n.operation, [round(i.default_value, 4) for i in n.inputs[:2]]) for n in nt.nodes if n.bl_idname == "ShaderNodeMath"}}
json.dump(r, open("out/under_diag.json", "w"), ensure_ascii=False, indent=0)
