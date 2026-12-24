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
elif kind == 'face':
    studio(); ground((.42, .42, .42)); [setattr(o, 'hide_render', True) for o in bpy.data.objects if o.name.startswith('g')]
    for a in range(3):
        [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith('p')]
        for c, p in enumerate(P[a * 10:a * 10 + 10]):
            for r, yaw in enumerate((0, -.75)): o = put(p['walk'][6], -c * .5, -r * 6, yaw); o.location.z = -p['height'] - r * .56
        for r in range(2): shot('face_%d%s' % (a, 'ab'[r]), (-2.25, 5.9 - r * 6 if r else 30, -.17 - r * .56), (-2.25, -r * 6, -.17 - r * .56), 1900, 480, 5.05)
elif kind == 'walk':                                                          # 24コマ、横から
    studio(); bg.inputs[1].default_value = 1.
    for r, i in enumerate((0, 15, 17, 21)):
        [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith('p')]
        for k in range(24): o = put(P[i]['walk'][k], -(k % 12) * 1.25, 0, -math.pi / 2); o.location.z = -(k // 12) * 1.95
        shot('walk_' + P[i]['name'][:3], (-6.9, 30, -.08), (-6.9, 0, -.08), 1900, 510, 15.2)
else:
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
        shot('near', (0, 0, 1.6), (0, 3.5, 1.08), 1600, 900, lens=30)
