import bpy, os, numpy as np
os.makedirs("out", exist_ok=True); open("out/ok.txt", "w").write("ok")
rig = bpy.data.objects["BD_rig"]
hd = bpy.data.objects["N_head"]; B = np.array([d.co[:] for d in hd.data.shape_keys.key_blocks["Basis"].data])
Z = [1.44 + 0.01 * i for i in range(17)]
def halfw(z):
    m = (np.abs(B[:, 2] - z) < 0.006) & (B[:, 1] < -0.02); return float(np.abs(B[m, 0]).max()) if m.any() else 0.0
print("FACEW", [(round(z, 2), round(halfw(z), 4)) for z in Z], flush=True)
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if not o.name.startswith(("HR_", "OL_HR_")) or o.hide_render: continue
    if o.type != "MESH":
        print("OBJ", o.name, o.type, bool(o.data.shape_keys), [m.type for m in o.modifiers]); continue
    me = o.data; V = np.array([v.co[:] for v in me.vertices])
    print("OBJ", o.name, len(V), o.parent_type, o.parent_bone, [m.type for m in o.modifiers], "sk", [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else None,
          "vg", [g.name for g in o.vertex_groups], flush=True)
    if o.name.startswith("OL_"): continue
    adj = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices; adj[a].append(b); adj[b].append(a)
    seen = set(); n = 0
    for s in range(len(V)):
        if s in seen: continue
        comp = [s]; seen.add(s)
        for a in comp:
            for b in adj[a]:
                if b not in seen: seen.add(b); comp.append(b)
        P = V[comp]; w = np.array([halfw(float(z)) for z in P[:, 2]])
        inside = (P[:, 1] < -0.035) & (P[:, 2] > 1.455) & (P[:, 2] < 1.555) & (np.abs(P[:, 0]) < w + 0.004) & (np.abs(P[:, 0]) > 0.02)
        if inside.sum() < 5: continue
        print("COMP", o.name, n, len(comp), "in", int(inside.sum()), "x", round(P[:, 0].min(), 3), round(P[:, 0].max(), 3), "y", round(P[:, 1].min(), 3), round(P[:, 1].max(), 3),
              "z", round(P[:, 2].min(), 3), round(P[:, 2].max(), 3), "depth", round(float((w - np.abs(P[:, 0]))[inside].max()), 4), flush=True)
        n += 1
