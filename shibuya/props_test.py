"""props.py の確認。 blender --background --factory-startup --python props_test.py -- OUT day|night SAMPLES items|city|<PACK の名前> [視点,視点] [幅]
items = 小物の一覧と屋上、city = 街に組み込んだ姿(人は置かない)。PACK = アセット庫用の blend を書き出し、開き直して調べ、3方向から描く。PATCH が、街側(shibuya_scene.py)に入れる変更そのもの"""
import json, os, random, sys
import numpy as np
from types import SimpleNamespace as NS
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); A = sys.argv[sys.argv.index('--') + 1:]; WHAT = A[3]; ONLY = A[4].split(',') if len(A) > 4 and A[4] else []; WID = A[5] if len(A) > 5 else '1600'
import props
sys.argv = ['x', '--', A[0], A[1], A[2], '', WID]; SRC = open(os.path.join(HERE, 'shibuya_scene.py'), encoding='utf-8').read(); CUT = '# ---------------------------------------------------------------- 実行'


def swap(s, a, b, end=None):
    """a(end があればその手前まで)を b に"""
    assert s.count(a) == 1, (s.count(a), a); i = s.index(a); j = s.index(end, i) if end else i + len(a); return s[:i] + b + s[j:]


PATCH = [
    ('def roofstuff(poly, z, rr, k=1.):', 'def roofstuff(poly, z, rr, k=1.): props.roof(poly, z, rr, k, HP)\n\n\n', 'def quad_disc('),
    ('def signal(p, f, n):', 'def signal(p, f, n): props.signal(p, f, n, HP)\n\n\n', 'def ground():'),
    ("    for k in ('nw', 'ne', 'sw'):                                               # 車道ぎわの防護柵", '', "    p = rl.paint('white')                                      # 停止線"),
    ("    hole = mat('manhole'", '', '    for a, b, w in CROSS:                                                      # 信号機'),
    ('    # 渋東シネタワー', '    for i in (55895868, 355250634): P, h = B(i); roofstuff(P, h, rr)            # 109、駅の上の建物\n    # 渋東シネタワー', None),
    ("fac('dark'), parapet=.8)", "fac('dark'), parapet=.8); roofstuff(P, 24, rr)", None),
    ('    # 地下鉄の出入口・ハチ公・植え込み', '', '\ndef blob('),
    ("    m = mat('lamp', (1., .9, .75)", '', '    if NIGHT:\n        for p in lamp_red'),
    ("        if b['id'] in done or not math.hypot(*(m - (-20, 20))) < 150: continue\n", "        if b['id'] in done or not math.hypot(*(m - (-20, 20))) < 150: continue\n        if b['id'] in props.ENTRANCES: done.add(b['id']); continue\n", None),
    ("box(mat('steel', (.3, .31, .32), .5, .6), p + (-3, .6), (1, 0), .4, .4, h, h + 14)", 'pass', None),
    ("    roofstuff(P, h, rr)\n    # MAGNET", "    roofstuff(P, h, rr); props.billboard(*seq[0], h + 1.2, h + 15.5, HP)\n    # MAGNET", None),
    ("h + 1.4, h + 1.4 + w * .5, .1); n += 1", "h + 1.4, h + 1.4 + w * .5, .1); props.billboard(np.array(a) + d * s, np.array(a) + d * (s + w), h + 1.4, h + 1.4 + w * .5, HP); n += 1", None),
    ('hand = landmarks()', 'HP = SimpleNamespace(ROOT=ROOT, NIGHT=NIGHT, SIDEWALK=SIDEWALK, CROSS=CROSS, VIEWS=VIEWS, ZONE=ZONE, J109=J109)\nhand = landmarks()', None),
    ('night_lights(); farcity();', "night_lights(); HP.TREES = cut['trees']; BUSY = props.street(C, ROOT, NIGHT, HP); farcity();", None),
]
EXTRA = {'island': ((-1, -66, 17), (-16, -42, 0), 48), 'roofs': ((82, -8, 78), (32, 44, 32), 42), 'roofs2': ((-105, -40, 82), (-60, 45, 32), 46), 'dog': ((1.2, -41.8, 1.7), (3.1, -47, 1.55), 48), 'walk1': ((-73, 17.5, 1.75), (-46, 16.6, 1.9), 58), 'walk2': ((30.5, 5.6, 1.75), (52, 3.6, 2.), 58), 'plaza': ((14, -58, 1.8), (2, -30, 2.2), 58), 'terminal': ((-13.3, -31, 1.8), (-20, -52, 1.9), 60), 'gai': ((-24, 23.5, 1.75), (-50, 52, 3.5), 58), 'signal': ((-26, 12.5, 1.75), (-34, 6, 4.2), 60)}
ITEMV = {'eq': ((-13, -87, 9), (-12.3, -99, .6), 52), 'eqeye': ((-7, -93.5, 1.8), (-8.5, -100, 1.2), 62), 'st1': ((52, -93.6, 2.2), (51.6, -99, .9), 74), 'st2': ((108, -91.4, 2.), (107, -100, 2.6), 72), 'dog': ((95.6, -95.4, 1.8), (94.4, -97.4, 1.5), 50), 'sig': ((-141, -92, 2.), (-141.6, -100, 3.2), 56), 'roof1': ((222, -26, 52), (200, 0, 32), 42), 'roof2': ((285, -34, 62), (260, 0, 31), 40), 'back': ((190, 14, 40), (200, -9, 35), 50), 'aerial': ((222, -26, 52), (200, 0, 32), 42)}


def grid(H):
    """一覧: 3つの列に並べる。(物, 幅)"""
    P = [[(('vrf', 0), 1.6), (('vrf', 1), 1.9), (('split', 0), 1.4), (('split', 1), 1.4), (('cubicle', 3), 4.6), (('tank', 3, 2, 2), 4.4), (('tower', 0), 3.6), (('tower', 1), 3.4), 'n', (('ventfan', 0), 1.8), (('ventfan', 1), 1.), (('ventfan', 2), 1.), (('ventfan', 3), 2.2), (('antenna', 0), 2.), (('antenna', 1), 2.2), (('antenna', 2), 1.8), (('antenna', 3), 2.), (('ductbit', 1), .95), (('ductbit', 0), 1.2), ('pipes', 3.), (('walk', 0), 2.8), ('gondola', 3.), (('garden', 1), 3.4), 'n', ('hato', 1.4), (('panel', 0), 1.5), (('panel', 1), 1.3), (('ductbit', 2), 1.4), (('pipes', 1), 1.2)],
         [(('vending', 'red', 0), 1.15), (('vending', 'white', 1), 1.2), (('vending', 'blue', 0), 1.3), (('bins', 0), 1.4), (('bins', 1), .9), (('nobori', 'red', '営業中'), .9), (('nobori', 'green', '新茶あり'), .9), (('nobori', 'navy', '大売出し'), .9), (('astand', 0), .95), (('astand', 1), .9), (('astand', 2), .9)] + [(('stuff', i), 1.3) for i in (0, 1, 2)] + ['n'] + [(('stuff', i), 1.6) for i in (4, 5, 3)] + [(('planter', i), 1.5) for i in (0, 1, 2)] + [(('planter', 3), 1.9), (('trafo', 0), 1.5), (('bench', 2), 2.1), ('table', 1.5), (('astand', 3), .9), (('bench', 0), 2.4), (('bollard', 0), .6), (('bollard', 1), .7), ('guard', 2.3)],
         [(('shelter', 0), 4.02), (('shelter', 1), 4.02), (('shelter', 2), 5.), (('buspole', '51'), 1.), ('subsign', 1.2), (('board', 0), 2.5), (('board', 1), 1.4), 'n'] + [(('sign', q), 1.1) for q in ('stop', 'nopark', 'speed', 'cross', 'oneway')] + [('hydrant', 1.2), ('polecam', 1.2), (('lamp', 0), 2.4), (('guide', 0), 4.), ('dog', 2.2)]]
    for j, row in enumerate(P):
        x, y = 0., 0.
        for q in row:
            if q == 'n': x, y = 0., y + (4.2 if j == 0 else 2.6) * (-1); continue
            k, w = q; x += w / 2; o = props.put(k, H, -x + j * 60, -y - 100, .0, 0); x += w / 2; k == 'dog' and ITEMV.update(dog=((o.location[0] + 1.3, o.location[1] + 2.5, 1.75), (o.location[0], o.location[1], 1.45), 44))
    for i, k in enumerate((('awning', 3, 'red'), ('cctv', 0), ('cctv', 1), 'wallac', ('conduit', 5), 'hatch')): props.put(k, H, 43 - i * 1.6 + (0 if i else .8), -101.5, 2.6 if i != 4 else 0, 0)
    props.signal((-140, -100), (0, 1), (1, 0), H)
    for k, x, y in ((('tactdot', 8), -140, -97.5), ('tactline', -143, -97.5), (('lid', 0), -142, -96.6), (('lid', 1), -143.4, -96.6), ('grate', -140.5, -96.6)): props.put(k, H, x, y, .008, 0)


# アセット庫用のまとまり: 名前 → [(物, オブジェクト名)]
PACK = {
    'roof': [(('vrf', 0), 'ビル用マルチ室外機_1ファン'), (('vrf', 1), 'ビル用マルチ室外機_2ファン'), (('split', 0), '小型室外機_樹脂台'), (('split', 1), '小型室外機_鉄台'), (('panel', 0), '制御盤_観音開き'), (('panel', 1), '制御盤_片開き'), (('cubicle', 2), 'キュービクル_2台'), (('cubicle', 3), 'キュービクル_3台'), (('tank', 2, 2, 2), '受水槽_2x2x2'), (('tank', 3, 2, 2), '受水槽_3x2x2'), (('tower', 0), '冷却塔_角形'), (('tower', 1), '冷却塔_丸形'), (('ventfan', 0), '排気ファン_箱型'), (('ventfan', 1), 'ベントキャップ'), (('ventfan', 2), '曲がり通気管'), (('ventfan', 3), '厨房排気フード'), (('ductbit', 0), 'ダクト_直管1.2m'), (('ductbit', 1), 'ダクト_立ち下がり'), (('ductbit', 2), 'ダクト_吹き出し口'), ('pipes', '配管ラック_2m'), (('pipes', 1), '配管ラック_端'), ('hato', '配管取り出し口'), ('hatch', '壁の点検口'), (('walk', 0), '点検歩廊_2m'), ('gondola', '清掃用ゴンドラ'), ('drain', 'ルーフドレン'), (('garden', 0), '屋上緑化_コンクリ枠'), (('garden', 1), '屋上緑化_木枠'), (('antenna', 0), '避雷針'), (('antenna', 1), 'テレビアンテナ'), (('antenna', 2), 'パラボラ'), (('antenna', 3), '携帯基地局')],
    'street': [(('lamp', 0), '街灯'), (('sigcar', 'red'), '車用信号灯器'), (('sigped', 'green'), '歩行者用信号灯器'), ('sigbox', '信号制御箱と押しボタン')] + [(('sign', a), '標識_' + b) for a, b in (('stop', '止まれ'), ('nopark', '駐車禁止'), ('speed', '速度40'), ('cross', '横断歩道'), ('oneway', '一方通行'))] + [(('guide', 0), '案内標識_十字路'), (('guide', 1), '案内標識_三差路'), ('hydrant', '消火栓標識'), ('polecam', 'スピーカーと防犯カメラの柱'), ('guard', 'ガードパイプ_2m'), (('bollard', 0), '車止め_金属'), (('bollard', 1), '車止め_石')] + [(('vending', c, i), '自販機_' + n) for c, i, n in (('red', 0, '赤'), ('white', 1, '白'), ('blue', 0, '青'))] + [(('bins', 0), '空き容器回収箱'), (('bins', 1), '網のごみ箱'), (('bench', 0), 'ベンチ_背なし'), (('bench', 2), 'ベンチ_背もたれ'), ('table', '丸テーブルと椅子')] + [(('planter', i), '植栽_' + n) for i, n in enumerate(('石の植え込み', '丸鉢', '細長い鉢', '木箱'))] + [(('trafo', 0), '配電の地上機器_緑'), (('trafo', 1), '配電の地上機器_ベージュ'), (('board', 0), 'ポスター掲示板'), (('board', 1), '周辺案内図')] + [(('nobori', c, t), 'のぼり_' + t) for c, t in (('red', '営業中'), ('green', '新茶あり'), ('navy', '大売出し'))] + [(('astand', i), '立て看板_' + n) for i, n in enumerate(('木枠の黒板', 'メニュー台', '電飾', '黒板'))] + [(('awning', 3, c), '店先テント3m_' + n) for c, n in (('red', '赤'), ('green', '緑'), ('navy', '紺'))] + [(('stuff', i), n) for i, n in enumerate(('段ボールの山', '台車と箱', '飲料ケース', '工事用コーンとバー', 'ポリバケツ', '傘立て'))] + [(('cctv', 0), '壁の防犯カメラ'), (('cctv', 1), '壁のスピーカー'), ('wallac', '壁かけ室外機'), (('conduit', 5), '壁の電線管_5m'), (('lid', 0), 'マンホール蓋'), (('lid', 1), '弱電の蓋'), ('grate', '側溝の格子蓋_1m'), ('tactline', '点字ブロック突起_線状3m'), (('tactdot', 8), '点字ブロック_点状2.4m')],
    'bus': [(('shelter', i), 'バス停上屋4m_' + n) for i, n in enumerate(('ベンチ', '時刻表', '柵と行灯'))] + [(('buspole', '51'), 'バス停標柱'), ('subsign', '地下鉄出入口の柱看板')],
    'dog': [('dog', '待ち合わせの犬の像'), (('ringfence', 2), '像を囲む手すり')]}


def pack(ns, bpy, H):
    """PACK[WHAT] を並べて保存 → 開き直して検査 → 描画の用意"""
    from mathutils import Vector
    import math
    x = y = row = 0.; W = {'roof': 26, 'street': 24, 'bus': 14, 'dog': 9}[WHAT]; P = []
    for k, n in sorted(PACK[WHAT], key=lambda q: max(v.co.z for v in props.mesh(q[0], H).vertices)) if WHAT in ('roof', 'street') else PACK[WHAT]:      # 低い物を手前に
        o = props.put(k, H, 0, 0, 0); o.name = n; o.data.name = n; o.parent = None; a, b = np.array(o.bound_box)[[0, 6]]; w = b[0] - a[0] + .7
        if x + w > W: x, y, row = 0., y - row - 1.1, 0.
        o.location = (-(x + w / 2 + (a[0] + b[0]) / 2) + W / 2, y - b[1], max(0., -a[2])); x += w; row = max(row, b[1] - a[1]); P.append((n, [round(float(q), 3) for q in b - a], sum(len(f.vertices) - 2 for f in o.data.polygons)))
        if WHAT == 'dog': o.location = (0, 0 if k == 'dog' else -.1, 0)
    if WHAT == 'bus':
        for i, (n, q) in enumerate((('A8', (4.4, 9.)), ('A2', (3.4, 7.)))): props.entrance([(sx * q[0] / 2, sy * q[1] / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], n, H, (0, 99)); o = bpy.context.scene.collection.objects[-1]; o.name = o.data.name = '地下出入口上屋_' + '大小'[i]; o.parent = None; o.location = (3.4 - i * 6.5, -14, 0); P.append((o.name, [round(float(v), 3) for v in np.array(o.bound_box)[6] - np.array(o.bound_box)[0]], sum(len(f.vertices) - 2 for f in o.data.polygons)))
    if WHAT == 'street':
        props.signal((0, 0), (0, 1), (1, 0), H); C = bpy.context.scene.collection.objects; o = next(q for q in C if q.data and q.data.name.startswith('pr_pole')); o.name = o.data.name = '信号柱_腕つき'; keep = [q for q in C if q.parent == H.ROOT and q != o]; [bpy.data.objects.remove(q) for q in keep]; o.parent = None; o.location = (W / 2 + 2, y - 2, 0); P.append((o.name, [round(float(v), 3) for v in np.array(o.bound_box)[6] - np.array(o.bound_box)[0]], sum(len(f.vertices) - 2 for f in o.data.polygons)))
    if WHAT == 'roof':
        Q = [(-13, -9), (13, -9), (13, 6), (6.5, 9), (-13, 9)]; props.roof([(a, b - 45) for a, b in Q], 0, random.Random(6), 1., H); G = bpy.data.collections.new('屋上の組み合わせ例_26x18m'); bpy.context.scene.collection.children.link(G)
        for o in list(bpy.context.scene.collection.objects):
            if o.parent == H.ROOT: o.parent = None; G.objects.link(o); bpy.context.scene.collection.objects.unlink(o)
        next(o for o in G.objects if o.data.name.startswith('pr_roof')).name = '屋上の床と塔屋'; b = props.billboard((-9, -66), (9, -66), 1.5, 9, H); b.parent = None; b.name = b.data.name = '広告板裏の鉄骨_18m'
    bpy.data.objects.remove(H.ROOT); ns['rl'].soften(); [o.asset_mark() for o in bpy.context.scene.collection.objects if o.type == 'MESH']; bpy.ops.outliner.orphans_purge(do_recursive=True); [i.pack() for i in bpy.data.images if i.source == 'FILE' and not i.packed_file]
    f = f"{ns['OUT']}/shibuya_props_{WHAT}.blend"; n = len(bpy.data.objects); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f), compress=True); bpy.ops.wm.open_mainfile(filepath=os.path.abspath(f))
    M = [o for o in bpy.data.objects if o.type == 'MESH']; bad = [o.name for o in M if not o.data.materials or None in list(o.data.materials)]; ext = [i.name for i in bpy.data.images if i.source == 'FILE' and not i.packed_file] + [l.name for l in bpy.data.libraries]
    r = dict(file=os.path.basename(f), bytes=os.path.getsize(f), blender=bpy.app.version_string, objects=len(bpy.data.objects), saved_objects=n, meshes=len(bpy.data.meshes), materials=len(bpy.data.materials), no_material=bad, external=ext, parts=P); assert len(bpy.data.objects) == n and not bad and not ext, (n, len(bpy.data.objects), bad, ext); print('SHIBUYA 開き直し 合格', {k: v for k, v in r.items() if k != 'parts'}, flush=True); json.dump(r, open(f"{ns['OUT']}/pack_{WHAT}.json", 'w'), ensure_ascii=False, indent=1)
    B = np.array([o.matrix_world @ Vector(c) for o in M if WHAT != 'roof' or o.location[1] > -30 for c in o.bound_box]); a, b = B.min(0), B.max(0); c = (a + b) / 2; c[2] = min(c[2], 1.3); R = max(b[0] - a[0], (b[1] - a[1]) * 1.2) * .5; V = {}
    if WHAT == 'dog': c, R = np.array((0, 0, 1.15)), 1.9
    for k, (az, el, q) in {'1_front': (30, 22, 1.75), '2_left': (-35, 22, 1.75), '3_back': (190, 30, 1.85), '4_side': (90, 14, 1.8), '5_top': (0, 62, 1.8), '6_eye': (8, 7, 1.7)}.items(): u = np.array((math.sin(math.radians(az)) * math.cos(math.radians(el)), math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el)))); V[f'{WHAT}_{k}'] = (tuple(c + u * R * q * 1.1), tuple(c), 36)
    if WHAT == 'roof': V['roof_7_example'] = ((15, -18, 21), (0, -45, 0), 40); V['roof_8_billboard'] = ((8, -82, 9), (0, -66, 4), 60)
    ns['VIEWS'].clear(); ns['VIEWS'].update(V)


def run():
    s = SRC
    for a, b, e in PATCH: s = swap(s, a, b, e)
    s = s.replace('import numpy as np\n', 'import numpy as np\nimport props\nfrom types import SimpleNamespace\n', 1); ns = {'__name__': 'scene', '__file__': os.path.join(HERE, 'shibuya_scene.py')}
    if WHAT != 'city':
        exec(compile(s[:s.index(CUT)], 'shibuya_scene.py', 'exec'), ns); bpy = ns['bpy']; bpy.ops.wm.read_factory_settings(use_empty=True); root = ns['ROOT'] = bpy.data.objects.new('R', None); bpy.context.scene.collection.objects.link(root); H = NS(ROOT=root, NIGHT=ns['NIGHT']); grid(H) if WHAT == 'items' else pack(ns, bpy, H)
        if WHAT != 'items': root = ns['ROOT'] = bpy.data.objects.new('R', None); bpy.context.scene.collection.objects.link(root)
        ns['box'](ns['mat']('floor', (.20, .20, .195), .8), (0, 0), (1, 0), 900, 900, -1, -.004)
        for i, (w, d) in enumerate(((26, 18), (40, 24), (12, 9)) if WHAT == 'items' else ()): x = 200 + i * 60; P = [(x - w / 2, -d / 2), (x + w / 2, -d / 2), (x + w / 2, d / 2 - 3), (x + w / 4, d / 2), (x - w / 2, d / 2)]; ns['prism'](P, -.9, 31, ns['CONC'](), parapet=1.); props.roof(P, 31, random.Random(i + 6), 1., H); i or props.billboard(P[0], P[1], 32.4, 40, H)
        if WHAT == 'items': ns['VIEWS'].clear(); ns['VIEWS'].update(ITEMV)
        else: ns['VIEWS']['aerial'] = next(iter(ns['VIEWS'].values()))
        ns['world'](); ns['flush'](root); ns['rl'].soften(); ns['rl'].haze(ns['NIGHT'])
    else:                                                                      # 人は置かない。絵は面数の検査のあとに描く
        s = s.replace('people())', '[])').replace("'rooms' in VIEWS and", '0 and'); s = s[:s.rindex('json.dump(')]; exec(compile(s, 'shibuya_scene.py', 'exec'), ns); ns['VIEWS'].update(EXTRA); ns['log']('よける場所', len(ns['BUSY']))
    if WHAT in ('items', 'city'): r = props.report(); json.dump(r, open(f"{ns['OUT']}/props_{WHAT}_{ns['MODE']}.json", 'w'), ensure_ascii=False, indent=1); print('SHIBUYA props', {k: v for k, v in r.items() if k != 'shared'}, '屋上', len(props.ROOFS), flush=True)
    ns['ONLY'][:] = [k for k in ONLY if k in ns['VIEWS']] or (list(ITEMV)[:-1] if WHAT == 'items' else [] if WHAT == 'city' else [k for k in ns['VIEWS'] if k != 'aerial']); ns['walk'] = ns.get('walk') or NS(N=1); ns['render'](); ns['log']('done')


run()
