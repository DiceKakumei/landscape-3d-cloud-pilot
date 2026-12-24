"""props.py の確認。 blender --background --factory-startup --python props_test.py -- OUT day|night SAMPLES items|city [視点,視点] [幅]
items = 小物の一覧と屋上、city = 街に組み込んだ姿(人は置かない)。PATCH が、街側(shibuya_scene.py)に入れる変更そのもの"""
import json, os, random, sys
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


def run():
    s = SRC
    for a, b, e in PATCH: s = swap(s, a, b, e)
    s = s.replace('import numpy as np\n', 'import numpy as np\nimport props\nfrom types import SimpleNamespace\n', 1); ns = {'__name__': 'scene', '__file__': os.path.join(HERE, 'shibuya_scene.py')}
    if WHAT == 'items':
        exec(compile(s[:s.index(CUT)], 'shibuya_scene.py', 'exec'), ns); bpy = ns['bpy']; bpy.ops.wm.read_factory_settings(use_empty=True); root = ns['ROOT'] = bpy.data.objects.new('R', None); bpy.context.scene.collection.objects.link(root); H = NS(ROOT=root, NIGHT=ns['NIGHT']); grid(H)
        ns['box'](ns['mat']('floor', (.20, .20, .195), .8), (0, 0), (1, 0), 900, 900, -1, 0)
        for i, (w, d) in enumerate(((26, 18), (40, 24), (12, 9))): x = 200 + i * 60; P = [(x - w / 2, -d / 2), (x + w / 2, -d / 2), (x + w / 2, d / 2 - 3), (x + w / 4, d / 2), (x - w / 2, d / 2)]; ns['prism'](P, -.9, 31, ns['CONC'](), parapet=1.); props.roof(P, 31, random.Random(i + 6), 1., H); i or props.billboard(P[0], P[1], 32.4, 40, H)
        ns['VIEWS'].clear(); ns['VIEWS'].update(ITEMV); ns['world'](); ns['flush'](root); ns['rl'].soften(); ns['rl'].haze(ns['NIGHT'])
    else:                                                                      # 人は置かない。絵は面数の検査のあとに描く
        s = s.replace('people())', '[])').replace("'rooms' in VIEWS and", '0 and'); s = s[:s.rindex('json.dump(')]; exec(compile(s, 'shibuya_scene.py', 'exec'), ns); ns['VIEWS'].update(EXTRA); ns['log']('よける場所', len(ns['BUSY']))
    r = props.report(); json.dump(r, open(f"{ns['OUT']}/props_{WHAT}_{ns['MODE']}.json", 'w'), ensure_ascii=False, indent=1); print('SHIBUYA props', {k: v for k, v in r.items() if k != 'shared'}, '屋上', len(props.ROOFS), flush=True)
    ns['ONLY'][:] = [k for k in ONLY if k in ns['VIEWS']] or (list(ITEMV)[:-1] if WHAT == 'items' else []); ns['walk'] = ns.get('walk') or NS(N=1); ns['render'](); ns['log']('done')


run()
