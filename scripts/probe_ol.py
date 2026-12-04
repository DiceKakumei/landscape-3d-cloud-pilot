import bpy, os
os.makedirs("out", exist_ok=True); open("out/ok.txt", "w").write("ok")
for n in ("CL_pants", "OL_CL_pants", "CL_boot_L", "OL_CL_boot_L", "OL_CL_shirt", "OL_CL_parka"):
    o = bpy.data.objects[n]
    print("OLM", n, o.type, o.data.name, [(s.link, s.material.name if s.material else None) for s in o.material_slots], "keys", list(o.data.keys()), [m.type for m in o.modifiers], flush=True)
