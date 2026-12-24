"""内装のひな形を1つずつ、歩道に立つ人の目の高さから撮る。
  blender --background --factory-startup --python rooms_test.py -- OUT day|night [samples] [業種,業種] [幅]
  mode=asset: 全36部屋を1つの blend にまとめる(アセット庫用)。mode=check: その blend を開き直して検査し、業種ごとに撮る"""
import bpy, math, os, sys, time
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_kit as bk, rooms

ARG = sys.argv[sys.argv.index('--') + 1:]; OUT, NIGHT = os.path.abspath(ARG[0]), ARG[1] == 'night'; SMP = int(ARG[2]); KINDS = [k for k in ARG[3].split(',') if k] or list(rooms.MAKE); WIDTH = int(ARG[4]); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; cy.samples = SMP; cy.use_denoising = True; cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.sample_clamp_indirect = 6.
sc.render.resolution_x, sc.render.resolution_y = WIDTH, WIDTH * 9 // 16; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 1.25 if NIGHT else .62; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 90
for k in ('AgX - High Contrast', 'High Contrast', 'AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = k; break
    except TypeError: pass
NAMES = dict(office=('オフィス', '商社ふう', 'IT系', '昔の事務所'), cafe=('カフェ', 'シアトル系', 'サードウェーブ', '純喫茶'), book=('本屋', '木の棚と読書机', '駅前の大型書店', '古書店'), apparel=('服', '大型量販', 'セレクトショップ', '古着屋'), conveni=('コンビニ', '雑誌の棚', '食べる席', '冷凍庫と山積み'), izakaya=('居酒屋', '大衆酒場', '炉端', '立ち飲み'), ramen=('ラーメン', '赤と黒', '木の中華そば', '白いタイル'), drug=('ドラッグストア', '黄色と赤', '化粧品の試し台', '青と黄色'), game=('ゲーム', 'クレーンゲーム', 'ビデオゲーム', 'カプセルトイ'), bakery=('パン屋', 'れんが', '白いタイル', '黒と鉄'), salon=('美容室・医院', '木の美容室', '理容室', '医院の待合'), hotel=('ホテル', '茶', '紺', '緑'))
BLEND = os.path.join(OUT, 'shibuya_rooms.blend')
if ARG[1] == 'asset':                                                         # 前(窓側)=+Y、原点=床の中心。業種ごとにコレクション
    mats = rooms.materials(True)
    for i, k in enumerate(rooms.MAKE):
        c = bpy.data.collections.new('内装_' + NAMES[k][0]); sc.collection.children.link(c)
        for v in range(3):
            me, H = rooms.template(k, v, 3.4, mats); W = rooms.me_w(k); me.transform(Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation((-W / 2, -rooms.D / 2, 0))); me.name = f'{NAMES[k][0]}_{NAMES[k][v + 1]}'; o = bpy.data.objects.new(me.name, me); lo, hi, e = rooms.LIGHT[k]; o.color = (*map(float, rooms.kelvin((lo + hi) / 2) * e), 1); o.location = (v * 9., -i * 14., 0); c.objects.link(o)
    bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True); print('SHIBUYA 保存', os.path.getsize(BLEND) // 1024, 'KB'); sys.exit()
if ARG[1] == 'check':
    bpy.ops.wm.open_mainfile(filepath=BLEND); sc = bpy.context.scene; ob = [o for c in sc.collection.children for o in c.objects]; im = [i for i in bpy.data.images if i.source == 'FILE' and i.users]; ext = [i.name for i in im if not i.packed_file]; tri = {o.name: sum(len(q.vertices) - 2 for q in o.data.polygons) for o in ob}
    assert len(ob) == 36 and len(sc.collection.children) == 12 and not ext and not bpy.data.libraries and all(m and m.use_nodes for o in ob for m in o.data.materials) and im
    bb = [Vector(p) for o in ob for p in o.bound_box]; print('SHIBUYA 検査 物', len(ob), 'コレクション', [c.name for c in sc.collection.children], '材質', len({m.name for o in ob for m in o.data.materials}), '詰めた画像', [i.name for i in im], '外部ファイル', ext, '三角形', sum(tri.values()), '頂点', sum(len(o.data.vertices) for o in ob), '範囲', [round(min(p[a] for p in bb), 2) for a in range(3)], [round(max(p[a] for p in bb), 2) for a in range(3)], flush=True)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = SMP; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = WIDTH, WIDTH * 9 // 16; sc.render.image_settings.file_format = 'JPEG'; sc.view_settings.exposure = .9; cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; w = sc.world = sc.world or bpy.data.worlds.new('w'); w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.5, .5, .5, 1); bg.inputs[1].default_value = .3
    for o in ob: o.hide_render = True
    for c in sc.collection.children:
        for v, o in enumerate(c.objects):
            o.hide_render = False; w2 = o.dimensions.x / 2
            for tag, p, a, f in (('斜め前', (-w2 * .85, 6.6, 1.9), (.5, -.6, 1.25), 68), ('正面', (0, 6.7 * w2 / 3.6, 1.6), (0, 0, 1.5), 78)): p, a = o.location + Vector(p), o.location + Vector(a); cam.location = p; cam.rotation_euler = (a - p).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(f); sc.render.filepath = f'{OUT}/prev_{list(NAMES)[[n[0] for n in NAMES.values()].index(c.name[3:])]}{v}_{"ab"[tag == "正面"]}.jpg'; bpy.ops.render.render(write_still=True)
            o.hide_render = True
    sys.exit()
w = sc.world = bpy.data.worlds.new('w'); w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.72, .85, 1., 1); bg.inputs[1].default_value = .02 if NIGHT else 1.1
wall, nt, o = bk.new_material('wall'); b = bk.principled(nt, Roughness=.7); b.inputs['Base Color'].default_value = (.30, .29, .28, 1); nt.links.new(b.outputs[0], o.inputs[0])


def block(x0, x1, y0, y1, z0, z1):
    me = bpy.data.meshes.new('b'); P = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; me.from_pydata(P, [], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.materials.append(wall); q = bpy.data.objects.new('b', me); sc.collection.objects.link(q); return q


mats = rooms.materials(NIGHT); cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; block(-60, 60, -30, 0, -.3, -.12)
for k in KINDS:
    W = rooms.me_w(k); fr = [block(-9, -.02, -.25, 0, -.2, 6), block(W + .02, W + 9, -.25, 0, -.2, 6), block(0, W, -.25, 0, 3.45, 6), block(0, W, -.2, 0, -.2, .03)]
    for v in range(3):
        t = time.time(); me, H = rooms.template(k, v, 3.4 if k in ('office', 'hotel') else 4.7, mats); t1 = time.time() - t; o = bpy.data.objects.new('r', me); lo, hi, e = rooms.LIGHT[k]; o.color = (*map(float, rooms.kelvin((lo + hi) / 2) * e * (1. if k in ('office', 'hotel') else 1.15)), 1); sc.collection.objects.link(o)
        for tag, p, a, f in (('a', (W / 2, -3.9 * W / 7.2, 1.62), (W / 2, 3, 1.5), 84), ('b', (W * .16, -1.25, 1.55), (W * .60, 3., 1.15), 78)):
            cam.location = p; cam.rotation_euler = (Vector(a) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(f); sc.render.filepath = f'{OUT}/{ARG[1]}_{k}{v}{tag}.jpg'; t = time.time(); bpy.ops.render.render(write_still=True); print('SHIBUYA 内装', k, v, tag, '面', len(me.polygons), '焼き込み %.1f秒' % t1, '描画 %.1f秒' % (time.time() - t), flush=True)
        bpy.data.objects.remove(o)
    [bpy.data.objects.remove(q) for q in fr]
