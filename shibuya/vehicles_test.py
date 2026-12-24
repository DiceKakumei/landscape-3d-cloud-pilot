"""vehicles.py の確認用。 blender --background --factory-startup --python vehicles_test.py -- OUT day|night [samples] [view,view] [幅]
街側の補助関数(mat・box・ribbon・quad・world)は shibuya_scene.py から定義だけを抜き出して使う(本番と同じ条件にするため)。"""
import ast, bpy, json, math, os, random, sys, time, types
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import city_kit as ck, building_kit as bk, real as rl, vehicles as vh

A = sys.argv[sys.argv.index('--') + 1:]; OUT, MODE = os.path.abspath(A[0]), A[1]; SAMPLES = int(A[2]) if len(A) > 2 else 48; ONLY = [v for v in A[3].split(',') if v] if len(A) > 3 else []; WIDTH = int(A[4]) if len(A) > 4 else 1600
NIGHT = MODE == 'night'; os.makedirs(OUT, exist_ok=True); rl.NIGHT = NIGHT; MATS = {}; log = lambda *a: print('SHIBUYA', *a, flush=True)
src = open(os.path.join(HERE, 'shibuya_scene.py'), encoding='utf-8').read(); want = {'mat', 'quad', 'box', 'ribbon', 'world'}; tree = ast.parse(src); tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in want]; assert len(tree.body) == len(want); exec(compile(tree, 'scene', 'exec'), globals())
CONC = lambda: rl.wall('conc', (.42, .42, .40), 'conc', .9)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; ROOT = bpy.data.objects.new('root', None); sc.collection.objects.link(ROOT); world()
# ---------------------------------------------------------------- アセット庫用の書き出し(MODE=export。1分類ずつ別の Blender で作り、保存したものを開き直して調べる)
JP = dict(sedan='セダン', liftback='リフトバック', hatch='ハッチバック', suv='SUV', minivan='ミニバン', kei='軽自動車', van='配送バン', truck='箱トラック', taxi='タクシー', bus='路線バス', bicycle='自転車', scooter='スクーター', motorcycle='バイク', white='白', black='黒', silver='銀', grey='灰', navy='紺', red='赤', beige='ベージュ', blue='青', mint='ミント', teal='青緑', wine='えんじ', indigo='藍')
def export(cat):
    s0 = bpy.context.scene; rows = {}
    def add(coll, name, me, x, y, z=0., only=None):
        c = bpy.data.collections.get(coll) or bpy.data.collections.new(coll)
        if c.name not in s0.collection.children: s0.collection.children.link(c)
        o = bpy.data.objects.new(name, me); c.objects.link(o); o.location = (x, y, z); lo, hi = vh.bounds(me); rows[o.name] = dict(size=[round(float(v), 3) for v in hi - lo], faces=len(me.polygons), tris=sum(len(p.vertices) - 2 for p in me.polygons)); return o
    if cat in ('cars', 'bus', 'bikes'):
        K = vh.load(False); L = {'cars': [m for m, *_ in K['cars']] + K['taxi'], 'bus': K['bus'], 'bikes': [m for v in K['parked'].values() for m in v]}[cat]; seen = {}
        for me in L:
            q = me.name.split('_'); k = q[1]; col = q[-1] if len(q) > 2 else 'indigo' if k == 'taxi' else 'white'; i = seen[k] = seen.get(k, -1) + 1; add(JP[k], JP[k] + '_' + JP[col], me, i * (4. if cat == 'bus' else 3. if cat == 'cars' else 1.2), -(len(seen) - 1) * (7.5 if cat == 'cars' else 2.6))
    elif cat == 'trains':
        for j, (l, t) in enumerate(vh.trains(False).items()):
            n = dict(green='緑の通勤電車', orange='橙の通勤電車', blue='水色の通勤電車', yellow='黄色の地下鉄')[l]
            for i, (k, w) in enumerate((('lead', '先頭車'), ('mid', '中間車'), ('panto', 'パンタグラフ付き中間車'), ('tail', '最後尾車_尾灯'))):
                if k == 'panto' and t[k] is t['mid']: continue
                add(n, n + '_' + w, t[k], j * 5., -i * 22.)
    else:
        n = '線路'; add(n, '線路パネル6m_在来線', vh.track_panel(.5665), 0, 0); add(n, '線路パネル6m_地下鉄_第三軌条', vh.track_panel(.7505, third=True), 6, 0)
        g = vh.Geo(); vh.gantry(g, np.array([0., 0.]), np.array([0., 1.]), [-1.9, 1.9], 0., 0); add('架線柱', '架線柱_複線_門型', g.mesh('veh_gantry'), 14, 0)
        b, v, sg = vh.furniture(); [add('ホームの備品', w, m, 24 + i * 3, 0) for i, (w, m) in enumerate((('ベンチ4席', b), ('飲料自販機_赤', v[0]), ('飲料自販機_白', v[1]), ('駅名標_両面', sg)))]
        P = lambda x: vh.Path(np.array([(x, -40.), (x, 40.)])); g = vh.Geo(); r = bpy.data.objects.new('仮', None); s0.collection.objects.link(r); vh.platform(g, P(-6.), P(6.), .18, r, (20., 60.), (b, v, sg)); me = g.mesh('veh_platform'); me.transform(__import__('mathutils').Matrix.Translation((0, 0, 0))); h = add('ホーム', '島式ホーム_36m_上屋つき', me, 46, 0)
        for o in [o for o in bpy.data.objects if o.parent == r]: [c.objects.unlink(o) for c in list(o.users_collection)]; bpy.data.collections['ホーム'].objects.link(o); o.parent = h; o.name = 'ホーム_' + {'veh_bench': 'ベンチ', 'veh_ekimei': '駅名標'}.get(o.data.name, '自販機')
        bpy.data.objects.remove(r)
    [bpy.data.objects.remove(o) for o in list(s0.collection.objects)]; s0.world = None; sun = bpy.data.lights.new('太陽', 'SUN'); sun.energy = 3.; o = bpy.data.objects.new('太陽', sun); o.rotation_euler = (.8, .2, .6); s0.collection.objects.link(o); s0.render.engine = 'CYCLES'
    for f in list(bpy.data.fonts): bpy.data.fonts.remove(f)
    bpy.data.orphans_purge(do_recursive=True); bpy.ops.file.pack_all(); f = f'{OUT}/shibuya_{cat}.blend'; bpy.ops.wm.save_as_mainfile(filepath=f, compress=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.open_mainfile(filepath=f); O = [o for o in bpy.data.objects if o.type == 'MESH']; ext = [i.name for i in bpy.data.images if i.source == 'FILE' and not i.packed_file]
    assert set(rows) <= {o.name for o in O} and not ext and not bpy.data.libraries and all(o.data.materials and all(m and m.node_tree for m in o.data.materials) for o in O), (cat, ext, len(O), len(rows))
    json.dump(rows, open(f'{OUT}/export_{cat}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0); log('開き直し', cat, 'objects', len(O), 'meshes', len({o.data for o in O}), 'materials', len(bpy.data.materials), 'images', [i.name for i in bpy.data.images], '外部', bpy.utils.blend_paths(packed=False), round(os.path.getsize(f) / 1e6, 1), 'MB')


if MODE == 'export':
    import subprocess
    for c in ('cars', 'bus', 'bikes', 'trains', 'railway'): subprocess.run([bpy.app.binary_path, '--background', '--factory-startup', '--python-exit-code', '1', '--python', os.path.abspath(__file__), '--', OUT, 'export_' + c], check=True)
    sys.exit(0)
if MODE.startswith('export_'): export(MODE[7:]); sys.exit(0)
C = json.load(open(os.path.join(HERE, 'shibuya_city.json'), encoding='utf-8')); t0 = time.time()


def put(me, x, y, rot=0., z=.0): return vh.put(me, ROOT, x, y, z, rot)
def plane(x, y, s, col=(.075, .075, .08), z=0.): quad(mat('road%s' % (col,), col, .85), [(x - s, y - s, z), (x + s, y - s, z), (x + s, y + s, z), (x - s, y + s, z)])


K = vh.load(NIGHT); log('load', round(time.time() - t0, 1), 's'); rows = []
seen = {}
for me, w, L in K['cars']: seen.setdefault(me.name.split('_')[1], []).append(me)
def info(me): lo, hi = vh.bounds(me); s = hi - lo; rows.append((me.name, len(me.polygons), sum(len(p.vertices) - 2 for p in me.polygons), *[round(float(v), 3) for v in s], round(float(lo[2]), 3))); log('型', *rows[-1])
for k, v in seen.items(): info(v[0])
for me in K['taxi'][:1] + K['bus'][:1] + [v[0] for v in K['parked'].values()]: info(me)
TR = vh.trains(NIGHT)
for l, t in TR.items(): [info(t[k]) for k in ('lead', 'mid', 'panto')]
VIEWS = {}
def group(i): X = 3000. * i; plane(X, 0, 400); return X
def cam(n, X, p, t, f): VIEWS[n] = ((X + p[0], p[1], p[2]), (X + t[0], t[1], t[2]), f)
types_ = [seen[k][j] for k, j in (('sedan', 0), ('liftback', 2), ('hatch', 3), ('suv', 1), ('minivan', 0), ('kei', 3), ('van', 0), ('truck', 0))] + [K['taxi'][0]]
for n, i, rot in (('car_front', 1, math.pi + .62), ('car_rear', 2, .62), ('car_top', 3, math.pi / 2)):                    # 9型を3列
    X = group(i)
    for k, me in enumerate(types_): put(me, X + (k % 3 - 1) * 6.4, (k // 3 - 1) * 5.6, rot)
    cam(n, X, (0, -34, 15), (0, -.2, .3), 24) if n != 'car_top' else cam(n, X, (0, -.01, 42), (0, 0, 0), 23)
for n, i, me, d in (('close_a', 4, types_[0], (-4.6, 5.6)), ('close_b', 5, types_[8], (-4.4, 5.4)), ('close_c', 6, types_[4], (-4.2, -5.8))): X = group(i); put(me, X, 0); cam(n, X, (*d, 1.7), (0, 0, .75), 32)
X = group(7); [put(K['bus'][k], X + (k - 1) * 6.6, 0, math.pi + .5) for k in range(3)]; cam('bus_front', X, (0, -30, 5), (0, 0, 1.4), 30); X = group(8); [put(K['bus'][k], X + (k - 1) * 6.6, 0, -.5) for k in range(3)]; cam('bus_rear', X, (0, -24, 11), (0, 0, 1.2), 27)
X = group(9); k = 0
for v in K['parked'].values():
    for me in v: put(me, X + (k - 3) * 1.25, 0, math.pi * .5 + .75 + (math.pi if k % 2 else 0)); k += 1
cam('bikes', X, (0, -12, 2.6), (0, 0, .5), 24)
X = group(10); [put(TR[l]['tail' if k == 3 else 'lead'], X + (k - 1.5) * 5.2, 6, math.pi + .28) for k, l in enumerate(('green', 'orange', 'yellow', 'blue'))]; cam('train_front', X, (3.5, -26, 6), (1.5, 0, 1.7), 34)
X = group(11); put(TR['green']['panto'], X, 0, math.pi / 2); put(TR['orange']['mid'], X, 6, math.pi / 2); cam('train_side', X, (-5, -16, 3.0), (0, 0, 2.2), 36); cam('train_roof', X, (-4, -14, 16), (0, 1, 3), 40)
# 街の座標: 線路一式と道路の車(建物なし)
quad(mat('road_city', (.075, .075, .08), .85), [(-700, -700, 0), (700, -700, 0), (700, 700, 0), (-700, 700, 0)]); H_ = types.SimpleNamespace(ck=ck, ribbon=ribbon, box=box, CONC=CONC, mat=mat); t = time.time(); S = vh.rails(C, ROOT, NIGHT, H_); log('rails', S['faces'], round(time.time() - t, 1), 's')
rl.flush(ROOT); R = random.Random(4); cars_, W = [c for c, w, l in K['cars']], [w for c, w, l in K['cars']]; lane = mat('line_w', (.8, .8, .78), .7)
for y, s in ((-6.6, 1), (-3.3, 1), (3.3, -1), (6.6, -1)):                                                                 # 道玄坂の向きの4車線
    x = -175 + R.uniform(0, 6)
    while x < 32:
        q = R.random(); me, l = (R.choice(K['bus']), 11) if q < .10 else (R.choice(K['taxi']), 4.4) if q < .28 else (R.choices(cars_, W)[0], 5.)
        put(me, x + l / 2, y, -s * math.pi / 2, .01); x += l + R.uniform(1.8, 9)
for x in np.arange(-175, 32, 8.): [box(lane, (x, y), (1, 0), 4, .14, 0, .012) for y in (-5, 5)]; box(lane, (x, 0), (1, 0), 8, .15, 0, .012)
for k in range(26): kind = ('bicycle', 'scooter', 'motorcycle')[(k // 5) % 3]; put(R.choice(K['parked'][kind]), -60 + k * .75, 11.2, R.uniform(-.1, .1), .0)
rl.flush(ROOT)
VIEWS.update(aerial=((103, -99, 205), (-34, 34, 0), 36), road=((-22, 5.0, 6.), (-137, 0, 1.), 40), eye=((-52, 12.5, 1.7), (-75, 3, 1.0), 45), rail_low=((40, 60, 17), (66, 120, 6), 45), rail_near=((74, 30, 10.5), (62, 75, 7.), 50), home=((61.3, -2, 8.6), (62.5, -40, 7.6), 60), rail_top=((90, 40, 75), (66, 95, 5), 36), gantry=((80, 40, 15.5), (64, 62, 11.), 45), ginza=((60, -125, 22), (60, -75, 12), 45))
rl.soften(); rl.haze(NIGHT)
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; cy.samples = SAMPLES; cy.use_adaptive_sampling = True; cy.use_denoising = True; cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.sample_clamp_indirect = 6.
sc.render.resolution_x = WIDTH; sc.render.resolution_y = WIDTH * 9 // 16; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 1.25 if NIGHT else .62; sc.render.use_persistent_data = True; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 92
for k in ('AgX - High Contrast', 'AgX - Medium High Contrast'):
    try: sc.view_settings.look = k; break
    except TypeError: pass
json.dump(rows, open(f'{OUT}/specs_{MODE}.json', 'w'), ensure_ascii=False, indent=0); log('objects', len(bpy.data.objects), 'meshes', len(bpy.data.meshes), 'polys', sum(len(m.polygons) for m in bpy.data.meshes))
cd = bpy.data.cameras.new('c'); cd.sensor_fit = 'VERTICAL'; cd.clip_start = .1; cd.clip_end = 20000; o = bpy.data.objects.new('c', cd); sc.collection.objects.link(o); sc.camera = o
for k in ONLY or VIEWS:
    p, t, f = VIEWS[k]; o.location = p; o.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cd.angle = math.radians(f); sc.render.filepath = f'{OUT}/{MODE}_{k}.jpg'; t1 = time.time(); bpy.ops.render.render(write_still=True); log('render', k, round(time.time() - t1), 's')
log('done')
