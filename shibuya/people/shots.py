"""確認画像(GitHub Actions)。 blender -b -P people/shots.py -- 出力先 種類(sheet|face|walk|crowd|night|check) サンプル数"""
import bpy, sys, os, math, random, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import people as pp
from mathutils import Vector
out, kind, spp = sys.argv[sys.argv.index('--') + 1:][:3]; os.makedirs(out, exist_ok=True); [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; sc = bpy.context.scene; t = time.time(); P = pp.load(kind == 'night'); print('PEOPLE load %.1fs' % (time.time() - t), flush=True)
if kind == 'check': print('PEOPLE check OK', {k: round(float(v), 5) for k, v in pp.check(P).items()}, 'meshes', len(bpy.data.meshes), 'materials', len(bpy.data.materials)); [print('PEOPLE', p['name'], p['sex'], p['height'], 'stride', p['stride'], 'faces', len(p['walk'][0].polygons), 'tris', sum(len(f.vertices) - 2 for f in p['walk'][0].polygons)) for p in P]; sys.exit()
sc.render.engine = 'CYCLES'; sc.cycles.samples = int(spp); sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'; sc.view_settings.view_transform = 'AgX'; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 93
W = bpy.data.worlds.new('w'); sc.world = W; W.use_nodes = True; bg = next(n for n in W.node_tree.nodes if n.type == 'BACKGROUND')
def put(me, x, y, yaw): o = bpy.data.objects.new('p', me); o.location = (x, y, 0); o.rotation_euler[2] = yaw; sc.collection.objects.link(o); return o
def light(kind, loc, tgt, e, size, col=(1, 1, 1)):
    l = bpy.data.lights.new('l', kind); l.energy = e; l.color = col; o = bpy.data.objects.new('l', l); o.location = loc; o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
    if kind == 'SUN': l.angle = size
    else: l.size = size
def ground(col, z=0.):
    m = bpy.data.materials.new('g'); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = .8; tx = m.node_tree.nodes.new('ShaderNodeTexBrick'); co = m.node_tree.nodes.new('ShaderNodeTexCoord'); m.node_tree.links.new(co.outputs['Object'], tx.inputs['Vector']); tx.inputs['Scale'].default_value = 1.6; tx.inputs['Mortar Size'].default_value = .008; tx.inputs['Color1'].default_value = (*col, 1); tx.inputs['Color2'].default_value = (*[c * .9 for c in col], 1); tx.inputs['Mortar'].default_value = (*[c * .5 for c in col], 1); m.node_tree.links.new(tx.outputs[0], b.inputs['Base Color'])
    me = bpy.data.meshes.new('g'); me.from_pydata([(-60, -60, z), (60, -60, z), (60, 60, z), (-60, 60, z)], [], [(0, 1, 2, 3)]); me.materials.append(m); sc.collection.objects.link(bpy.data.objects.new('g', me))
def shot(name, loc, tgt, w, h, ortho=0., lens=50.):
    c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); o.location = loc; o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o); sc.camera = o; c.lens = lens
    if ortho: c.type = 'ORTHO'; c.ortho_scale = ortho
    sc.render.resolution_x, sc.render.resolution_y = w, h; sc.render.filepath = os.path.join(out, name + '.jpg'); t = time.time(); bpy.ops.render.render(write_still=True); print('PEOPLE', name, '%.0fs' % (time.time() - t), flush=True)
def day(): bg.inputs[0].default_value = (.55, .68, .90, 1); bg.inputs[1].default_value = .9; light('SUN', (0, 0, 9), (4, -5, 0) if kind != 'crowd' else (3.5, 6, 0), 3.6, .009, (1, .95, .87))
def studio(): bg.inputs[0].default_value = (.60, .66, .74, 1); bg.inputs[1].default_value = .75; light('SUN', (0, 0, 9), (4, -7, 0), 2.6, .05, (1, .96, .9))
if kind == 'sheet':                                                           # 10人ずつ、正面・横・後ろ
    studio(); ground((.42, .42, .42))
    for a in range(3):
        [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith('p')]
        for c, p in enumerate(P[a * 10:a * 10 + 10]):
            for r, (yaw, me) in enumerate(((0, p['stand'][0]), (-math.pi / 2, p['walk'][1]), (math.pi, p['stand'][0]))): o = put(me, -c * 1.0, 0, yaw); o.location.z = -r * 2.02
        [setattr(o, 'hide_render', True) for o in bpy.data.objects if o.name.startswith('g')]; shot('sheet_%d' % a, (-4.5, 30, -1.12), (-4.5, 0, -1.12), 1900, 1160, 10.1)
elif kind in ('face', 'ba_day', 'ba_night'):                                   # face=30人の顔(5人ずつ、正面と斜め45度)。ba=イラスト調にする前(337458c)と後を同じ構図で
    def lamp():
        if kind != 'ba_night': bg.inputs[0].default_value = (.55, .68, .90, 1); bg.inputs[1].default_value = .8; light('SUN', (0, 0, 9), (3.2, -5, 3.6), 3.6, .009, (1, .95, .87)) if kind != 'face' else studio()
        else: bg.inputs[0].default_value = (.02, .025, .05, 1); bg.inputs[1].default_value = .8; light('AREA', (-2.2, 3., 1.6), (0, 0, -.1), 60, 1.2, (1, .72, .42)); light('AREA', (2.4, 1.5, .8), (0, 0, -.1), 40, 1.2, (.55, .75, 1)); light('AREA', (0, 4, .3), (0, 0, -.1), 22, 1.5, (1, .92, .85))
    def grid_(cells, n, m, name, w, h):
        [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith('p')]
        for p, y, c, r in cells: q = [v.co for v in p['walk'][6].vertices if v.co.z > p['height'] * .92]; mx = (min(v.x for v in q) + max(v.x for v in q)) / 2; my = (min(v.y for v in q) + max(v.y for v in q)) / 2; o = put(p['walk'][6], -c * .31 - mx * math.cos(y) + my * math.sin(y), 0, y); o.location.z = -p['height'] - r * .31; o.modifiers.new('m', 'MASK').vertex_group = head(o, p['height'])
        t = (-(n - 1) * .155, 0, -.125 - (m - 1) * .155); shot(name, (t[0], 6, t[2]), t, w, h, .31 * n)
    def head(o, hh):                                                          # 首から下を隠して、並べても重ならないようにする
        g = o.vertex_groups.get('h') or o.vertex_groups.new(name='h'); g.add([v.index for v in o.data.vertices if v.co.z > hh * .835 and abs(v.co.x) < .15], 1., 'REPLACE'); return 'h'
    lamp()
    if kind == 'face':
        for a in range(6):
            grid_([(p, y, c, r) for r, y in enumerate((0, -.785)) for c, p in enumerate(P[a * 5:a * 5 + 5])], 5, 2, 'face_%d' % a, 1900, 760)
    else:
        import subprocess, numpy as np; root = os.path.dirname(os.path.dirname(pp.DATA)); d0 = os.path.abspath('before'); os.makedirs(d0, exist_ok=True); sha = '337458cdbabcbcf8bd8a4a9f18d49fa1d62119d0'
        subprocess.run(['git', 'fetch', '-q', '--depth', '1', 'origin', sha], cwd=root, check=True); open(d0 + '/people.npz', 'wb').write(subprocess.run(['git', 'show', sha + ':shibuya/people/people.npz'], cwd=root, check=True, capture_output=True).stdout); import shutil; shutil.copy(pp.DATA + '/wrinkle.png', d0); new = pp.DATA; pp.DATA = d0; P0 = pp.load(kind == 'ba_night'); pp.DATA = new
        for i in (0, 2, 16, 18, 20): grid_([(q[i], y, c, r) for r, q in enumerate((P0, P)) for c, y in enumerate((0, -.785, -math.pi / 2))], 3, 2, '%s_%s' % (kind, P[i]['name'][:3]), 2700, 1800)
elif kind == 'asset':                                                         # アセット庫へ渡す blend。保存して開き直し、中身を確かめてから撮る
    import numpy as np
    def child(name, parent): c = bpy.data.collections.new(name); parent.children.link(c); return c
    root = child('渋谷の通行人30人', sc.collection)
    for i, p in enumerate(P):
        k = p['name']; c = child(k, root); x = -(i % 10) * 1.1; y = -(i // 10) * 5.; me = p['stand'][0]; me.name = k; obs = {}
        for n, g in (('立ち', 0), ('スマホ', 1), ('歩き', 0)):
            o = obs[n] = bpy.data.objects.new(k + '_' + n, me); c.objects.link(o); o.location = (x, y - len(obs) * 1.4, 0); o['stride_m'] = p['stride']; o['height_m'] = p['height']; o['sex'] = p['sex']
        for j, q in enumerate([me, p['stand'][1]] + p['walk']):                  # 1つのメッシュに 立ち・スマホ・歩き24コマ をシェイプキーで持つ。座標は0.49mm刻み(頭は0.24mm)に丸めて圧縮を効かせる
            v = np.empty(len(q.vertices) * 3, np.float32); q.vertices.foreach_get('co', v); q_ = np.repeat(np.where(v[2::3] > .82 * p['height'], 4096, 2048), 3); kb = obs['立ち'].shape_key_add(name=('立ち', 'スマホ')[j] if j < 2 else '歩き%02d' % (j - 1), from_mix=False); kb.points.foreach_set('co', np.round(v * q_) / q_ if j else v)
            kb.value = 0.
            if j < 2: continue
            f = j - 1
            for t, w in sorted({1: float(f == 1), 25: float(f == 1), max(f - 1, 1): float(f == 1), f: 1., f + 1: 0. if f < 24 else 0., **({24: 0.} if f == 1 else {})}.items()): kb.value = w; kb.keyframe_insert('value', frame=t)
        for n, g in (('立ち', 0), ('スマホ', 1)): obs[n].show_only_shape_key = True; obs[n].active_shape_key_index = g
        obs['歩き'].show_only_shape_key = False
        ac = me.shape_keys.animation_data.action; ac.name = k + '_歩き'
        for fc in ac.layers[0].strips[0].channelbag(me.shape_keys.animation_data.action_slot).fcurves:
            fc.modifiers.new('CYCLES')
            for q in fc.keyframe_points: q.interpolation = 'LINEAR'
    sc.render.fps = 24; sc.frame_start = 1; sc.frame_end = 24; bpy.ops.file.pack_all(); f = os.path.abspath(os.path.join(out, 'shibuya_people_30.blend')); bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=f, compress=True); print('PEOPLE blend %.1fMB' % (os.path.getsize(f) / 1e6), flush=True)
    bpy.ops.wm.open_mainfile(filepath=f); sc = bpy.context.scene; D = bpy.data; root = D.collections['渋谷の通行人30人']; ims = [m for m in D.images if m.source == 'FILE']
    assert len(root.children) == 30 and not D.libraries and all(m.packed_file for m in ims), 'reopen'
    def low(o, f): sc.frame_set(f); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; v = np.empty(len(e.vertices) * 3, np.float32); e.vertices.foreach_get('co', v); return v.reshape(-1, 3)
    for i, c in enumerate(root.children):
        O = {o.name.rsplit('_', 1)[1]: o for o in c.objects}; me = O['歩き'].data; assert len(O) == 3 and len(me.shape_keys.key_blocks) == 26 and me.materials and all(me.materials), c.name
        for f in (1, 7, 24, 31): e = np.abs(low(O['歩き'], f) - np.array([q.co for q in me.shape_keys.key_blocks['歩き%02d' % ((f - 1) % 24 + 1)].points])).max(); assert e < 3e-4, (c.name, f, e)      # 31コマ目=2周目の7コマ目
        for n in ('立ち', 'スマホ'): assert np.abs(low(O[n], 7) - np.array([q.co for q in me.shape_keys.key_blocks[n].points])).max() < 1e-5, n
    print('PEOPLE reopen OK 人', len(root.children), 'メッシュ', len(D.meshes), '材質', len(D.materials), '外部', len(D.libraries), '画像', [(m.name, bool(m.packed_file)) for m in ims], '三角形', sum(len(q.vertices) - 2 for c in root.children for q in c.objects[0].data.polygons), flush=True)
    W = D.worlds.new('w'); sc.world = W; W.use_nodes = True; bg = next(n for n in W.node_tree.nodes if n.type == 'BACKGROUND'); studio(); bg.inputs[1].default_value = 1.; ground((.42, .42, .42)); sc.render.engine = 'CYCLES'; sc.cycles.samples = int(spp); sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 92
    for c in root.children:
        i = list(root.children).index(c)
        for o in c.objects: o.location = (-(i % 10) * .95 + (i // 10 % 2) * .47, -(i // 10) * 1.3, 0); o.hide_render = not o.name.endswith('立ち')
    shot('01_naname', (1.6, 10.5, 2.7), (-3.75, -1.2, .80), 1600, 900, lens=45)
    for n, y in (('02_shomen', 0), ('03_yoko', math.pi / 2), ('04_ushiro', math.pi)):
        for c in root.children:
            i = list(root.children).index(c)
            for o in c.objects: o.location = (-(i % 10), 0, -(i // 10) * 2.05); o.rotation_euler[2] = y; o.hide_render = not o.name.endswith('歩き' if n == '03_yoko' else '立ち')
        [setattr(o, 'hide_render', True) for o in D.objects if o.name.startswith('g')]; shot(n, (-4.5, 30, -1.12), (-4.5, 0, -1.12), 1600, 1000, 10.2)
    for c in root.children:
        for o in c.objects: o.rotation_euler[2] = .4; o.hide_render = not o.name.endswith('スマホ')
    shot('05_sumaho', (-4.5, 30, -1.12), (-4.5, 0, -1.12), 1600, 1000, 10.2)
    for c in root.children:
        for o in c.objects: o.hide_render = True
    for j in range(24):
        sc.frame_set(j + 1); q = put(bpy.data.meshes.new_from_object(root.children[0].objects[2].evaluated_get(bpy.context.evaluated_depsgraph_get())), -(j % 12) * 1.25, 0, -math.pi / 2); q.location.z = -(j // 12) * 1.95
    shot('06_aruki', (-6.9, 30, -.08), (-6.9, 0, -.08), 1600, 430, 15.2)
elif kind == 'walk':                                                          # 24コマ、横から
    studio(); bg.inputs[1].default_value = 1.
    for r, i in enumerate((0, 15, 17, 21)):
        [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith('p')]
        for k in range(24): o = put(P[i]['walk'][k], -(k % 12) * 1.25, 0, -math.pi / 2); o.location.z = -(k // 12) * 1.95
        shot('walk_' + P[i]['name'][:3], (-6.9, 30, -.08), (-6.9, 0, -.08), 1900, 510, 15.2)
elif kind in ('crowd', 'night'):
    ground((.40, .39, .38) if kind == 'crowd' else (.10, .10, .11)); r = random.Random(5); pts = []
    if kind == 'crowd': day()
    else:
        bg.inputs[0].default_value = (.02, .025, .05, 1); bg.inputs[1].default_value = .6
        for x, y, z, e, c in ((-5, 3, 4.5, 260, (1, .72, .42)), (5, 7, 5, 300, (.65, .8, 1)), (-4, 11, 4, 260, (1, .35, .55)), (3, 0, 5, 140, (1, .85, .65)), (0, 16, 6, 500, (.9, .95, 1))): light('AREA', (x, y, z), (0, 6, 1), e, 2.2, c)
    ids = list(range(30)) * 3; r.shuffle(ids)
    for i in ids:
        for _ in range(60):
            y = r.uniform(2.6, 13 if len(pts) < 34 else 26); x = r.uniform(-.52, .52) * y
            if all((x - a) ** 2 + (y - b) ** 2 > .8 for a, b in pts): break
        else: continue
        pts.append((x, y)); st = r.random() < .22; toward = r.random() < .68; put(r.choice(P[i]['stand']) if st else r.choice(P[i]['walk']), x, y, (math.pi if toward else 0) + r.uniform(-.45, .45))
    shot(kind, (0, 0, 1.7), (0, 8, 1.25), 1600, 900, lens=35)
    if kind == 'crowd':
        [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith('p')]
        for j, i in enumerate((0, 16, 6, 18, 9, 22, 27)): put(P[i]['stand'][1] if j == 3 else P[i]['walk'][(j * 5) % 24], (j - 3) * .72, 3.3 + (j % 2) * .7, math.pi + (j - 3) * .1)
        shot('near', (0, 0, 1.7), (0, 3.5, 1.08), 1600, 900, lens=30)
