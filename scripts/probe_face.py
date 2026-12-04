import bpy
for o in bpy.data.objects:
    if o.type == "MESH" and (o.name.startswith(("N_", "FC_", "OL_N", "OL_jaw", "EAR"))):
        k = o.data.shape_keys
        me = o.data
        print("OBJ", o.name, len(me.vertices), [m.type for m in o.modifiers], [b.name for b in k.key_blocks] if k else None, o.parent_bone, o.hide_render)
    if o.type == "CURVE" and o.name.startswith("OL_"):
        print("CRV", o.name, bool(o.data.shape_keys))
for n in ("N_lines", "N_lash"):
    me = bpy.data.objects[n].data
    adj = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices; adj[a].append(b); adj[b].append(a)
    seen = set()
    for s in range(len(me.vertices)):
        if s in seen: continue
        comp = [s]; seen.add(s)
        for a in comp:
            for b in adj[a]:
                if b not in seen: seen.add(b); comp.append(b)
        c = [me.vertices[i].co for i in comp]
        print("COMP", n, len(comp), *[(round(min(v[i] for v in c), 4), round(max(v[i] for v in c), 4)) for i in range(3)])
print("EYEBONES", [(b.name, [round(x, 3) for x in b.head_local]) for b in bpy.data.objects["BD_rig"].data.bones if "eye" in b.name])

import os
os.makedirs("out",exist_ok=True); open("out/ok.txt","w").write("ok")
