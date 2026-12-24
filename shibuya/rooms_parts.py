"""アセット庫の部品を軽くして、rooms.py が読む rooms_parts.npz にまとめる(元のファイルは変えない)。
  blender --background --factory-startup --python rooms_parts.py -- 元のblendのフォルダ 出力フォルダ
npz: <名前>_V 点(m、底面の中心が原点、手前=-Y) / _F 三角形 / _M 材質番号 / _N 点の向き / _C 材質ごとの色(線形) / _K 材質名"""
import bpy, math, os, sys
import numpy as np
from mathutils import Matrix
SRC, OUT = sys.argv[sys.argv.index('--') + 1:][:2]; os.makedirs(OUT, exist_ok=True); R = {}
# 名前: (blend, 残すオブジェクト名の一部(空=全部), 目標の三角形, 前が+Yなら回す)
JOBS = {'goblet': ('rs_goblet', 'goblet', 420, 0), 'candelabra': ('rs_candelabra', 'candelabra', 1500, 0), 'seat': ('rs_head_seat', 'chair_', 4200, 0), 'parka': ('parka', '', 3000, 0), 'shirt': ('shirt', '', 2400, 0), 'pants': ('pants', '', 1300, 0), 'boots': ('boots', '', 2600, 0), 'glasses': ('glasses', '', 900, 0),
        'man': ('mannequin', '', 3000, 1), 'woman': ('mannequin_female', '', 3000, 1), 'plant_broad': ('shop_v1_部品', 'plant_broad', 9999, 0), 'plant_shrub': ('shop_v1_部品', 'plant_shrub', 9999, 0), 'plant_narrow': ('shop_v1_部品', 'plant_narrow', 9999, 0)}
SKIP = ('T_outline', 'T_hidden', 'C_seam')                                    # アニメ調の輪郭線と縫い目の線は、写実寄りの店では使わない


def color(m):
    if not m: return (.5, .5, .5)
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED' and not n.inputs['Base Color'].is_linked: return tuple(n.inputs['Base Color'].default_value)[:3]
    return tuple(m.diffuse_color)[:3]


for name, (f, pick, target, turn) in JOBS.items():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SRC, f + '.blend')); sc = bpy.context.scene; cand = {o.name for c in bpy.data.collections if pick and c.name.startswith(pick) for o in c.all_objects}; obs = [o for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and (not pick and not o.hide_render or o.name in cand or pick and o.name.startswith(pick))]
    print('SHIBUYA 部品', name, [(o.name, o.type, len(o.data.materials), [m.type for m in o.modifiers]) for o in obs][:14], '着る位置', sc.get('wear_position'), flush=True)
    for o in obs:                                                              # 分割面は1段まで
        for m in o.modifiers:
            if m.type == 'SUBSURF': m.levels = m.render_levels = 1
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); V, F, M, C, K, n = [], [], [], [], [], 0
    for o in obs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg); me.transform(o.matrix_world); me.calc_loop_triangles(); base = len(K); ms = [s.material for s in o.material_slots] or [None]; K += [m.name if m else '-' for m in ms]; C += [color(m) for m in ms]
        v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); V.append(v.reshape(-1, 3)); keep = [t for t in me.loop_triangles if not (ms[min(t.material_index, len(ms) - 1)] and ms[min(t.material_index, len(ms) - 1)].name.startswith(SKIP))]; F += [tuple(n + i for i in t.vertices) for t in keep]; M += [base + min(t.material_index, len(ms) - 1) for t in keep]; n += len(me.vertices)
    V = np.concatenate(V); used = np.unique(np.array(F)); new = np.full(len(V), -1); new[used] = np.arange(len(used)); V = V[used]; F = new[np.array(F)].tolist(); bpy.ops.object.select_all(action='DESELECT') if bpy.context.object and bpy.context.object.mode == 'OBJECT' else None
    me = bpy.data.meshes.new('q'); me.from_pydata(V.tolist(), [], F); me.polygons.foreach_set('material_index', np.array(M, np.int32)); [me.materials.append(bpy.data.materials.new('k%d' % i)) for i in range(len(K))]; o = bpy.data.objects.new('q', me); sc.collection.objects.link(o)
    w = o.modifiers.new('w', 'WELD'); w.merge_threshold = .0004
    if len(F) > target: d = o.modifiers.new('d', 'DECIMATE'); d.ratio = target / len(F)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); q = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); lo, hi = np.array([v.co for v in q.vertices]).min(0), np.array([v.co for v in q.vertices]).max(0); q.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    if turn: q.transform(Matrix.Rotation(math.pi, 4, 'Z'))
    q.calc_loop_triangles(); R[name + '_V'] = np.array([v.co for v in q.vertices], np.float32); R[name + '_N'] = np.array([v.normal for v in q.vertices], np.float32); R[name + '_F'] = np.array([t.vertices for t in q.loop_triangles], np.int32); R[name + '_M'] = np.array([t.material_index for t in q.loop_triangles], np.int16); R[name + '_C'] = np.array(C, np.float32); R[name + '_K'] = np.array(K)
    print('SHIBUYA 部品', name, len(F), '->', len(R[name + '_F']), '寸法', (hi - lo).round(3).tolist(), '元の底の中心', [round(float((lo[0] + hi[0]) / 2), 3), round(float((lo[1] + hi[1]) / 2), 3), round(float(lo[2]), 3)], '材質', list(zip(K, np.round(C, 2).tolist()))[:12], flush=True)
np.savez_compressed(os.path.join(OUT, 'rooms_parts.npz'), **R)

# 確認の一覧
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; w = sc.world = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[1].default_value = .6
l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = 3; l.rotation_euler = (.8, 0, .6); sc.collection.objects.link(l)
for i, name in enumerate(JOBS):
    V = R[name + '_V']; me = bpy.data.meshes.new(name); s = 1 / max(np.ptp(V, 0)); me.from_pydata((V * s).tolist(), [], R[name + '_F'].tolist()); me.polygons.foreach_set('material_index', R[name + '_M'].astype(np.int32)); me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    for c in R[name + '_C']: m = bpy.data.materials.new('m'); m.use_nodes = True; m.node_tree.nodes[0].inputs[0].default_value = (*map(float, c), 1); me.materials.append(m)
    for k, a in enumerate((0, .7)): o = bpy.data.objects.new(name, me); o.location = (i % 5 * 2.4 + k * 1.15, 0, -(i // 5) * 1.3); o.rotation_euler = (0, 0, a); sc.collection.objects.link(o)
c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); c.data.type = 'ORTHO'; c.data.ortho_scale = 12.4; c.location = (5.4, -20, -.7); c.rotation_euler = (math.pi / 2, 0, 0); sc.collection.objects.link(c); sc.camera = c; sc.render.resolution_x, sc.render.resolution_y = 1900, 640; sc.render.image_settings.file_format = 'JPEG'; sc.render.filepath = os.path.join(OUT, 'rooms_parts.jpg'); bpy.ops.render.render(write_still=True)
