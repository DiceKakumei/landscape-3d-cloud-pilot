"""アセット庫の自作部品 girl_boots / girl_glasses を、歩く人に載せられる面数まで減らして parts.npz にする(GitHub Actions)。"""
import bpy, sys, os, numpy as np
here = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[sys.argv.index('--') + 1]; os.makedirs(out, exist_ok=True); R = {}
def colour(m):
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.node_tree else None
    return tuple(b.inputs['Base Color'].default_value)[:3] if b else tuple(m.diffuse_color)[:3] if m else (0, 0, 0)
for name, budget in (('girl_boots', 1700), ('girl_glasses', 700)):
    [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
    with bpy.data.libraries.load(os.path.join(here, name + '.blend')) as (a, b): b.objects = a.objects
    obs = [o for o in b.objects if o and o.type in ('MESH', 'CURVE')]; [bpy.context.scene.collection.objects.link(o) for o in b.objects if o and not o.users_scene]; bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); V = []; F = []; C = []; n = 0; info = {}
    for o in obs:
        e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); v = np.array([o.matrix_world @ x.co for x in me.vertices])
        if not len(v): continue
        if name == 'girl_boots' and v[:, 0].mean() < 0: continue                 # 片足だけ取り、反対は鏡映し
        t = np.array([x.vertices for x in me.loop_triangles]); mt = [x.material_index for x in me.loop_triangles]; V.append(v); F.append(t + n); C += [colour(o.material_slots[i].material if i < len(o.material_slots) else None) for i in mt]; n += len(v); k = o.name.split('.')[0]; info[k] = info.get(k, 0) + len(t)
    V, F, C = np.concatenate(V), np.concatenate(F), np.array(C); print('PEOPLE', name, len(V), len(F), 'min', V.min(0).round(3), 'max', V.max(0).round(3), info)
    cols, ci = np.unique(C.round(4), axis=0, return_inverse=True); ci = ci.ravel(); me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F.tolist()); [me.materials.append(bpy.data.materials.new('c%d' % i)) for i in range(len(cols))]; me.polygons.foreach_set('material_index', ci); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    w = o.modifiers.new('w', 'WELD'); w.merge_threshold = 1e-5; d = o.modifiers.new('d', 'DECIMATE'); d.ratio = min(1, budget / len(F)); bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); e.calc_loop_triangles()
    R[name + '_v'] = np.array([x.co for x in e.vertices], np.float32); R[name + '_f'] = np.array([x.vertices for x in e.loop_triangles], np.int32); R[name + '_c'] = cols[[x.material_index for x in e.loop_triangles]].astype(np.float32); print('PEOPLE', name, 'reduced', len(R[name + '_f']), 'colours', cols.tolist())
np.savez_compressed(os.path.join(out, 'parts.npz'), **R)
