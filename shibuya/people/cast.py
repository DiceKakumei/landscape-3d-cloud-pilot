"""30人の配役と焼き込み。 python cast.py → people.npz と wrinkle.png(素の Python + numpy + scipy)"""
import time, zlib, struct
from scipy.ndimage import gaussian_filter
from wear import *


# ---------------------------------------------------------------- しわの高さ図
def wrinkles(S=1024):
    r = np.random.default_rng(7); v, u = np.meshgrid((np.arange(S) + .5) / S, (np.arange(S) + .5) / S, indexing='ij'); no = lambda sv, su, a=1.: (lambda q: a * q / q.std())(gaussian_filter(r.standard_normal((S, S)), (sv * S, su * S), mode='wrap'))
    def crease(L, wrap=True):
        """しわ L=[(u0,v0,u1,v1,太さ,深さ)]。谷の横に丸い山"""
        h = np.zeros((S, S))
        for u0, v0, u1, v1, w, a in L:
            for k in ((-1, 0, 1) if wrap else (0,)):
                x, y = u - u0 - k, (v - v0); dx, dy = u1 - u0, v1 - v0; l2 = dx * dx + dy * dy; t = np.clip((x * dx + y * dy) / l2, 0, 1); bend = .10 * math.sqrt(l2) * np.sin(math.pi * t); d = ((x - t * dx) * -dy + (y - t * dy) * dx) / math.sqrt(l2) - bend * (1 if a > 0 else -1); o = np.hypot(x - t * dx, y - t * dy); e = np.sin(math.pi * np.clip(t * .94 + .03, 0, 1)) ** .7 * np.exp(-np.maximum(o - np.abs(d) - .5 * w, 0) / w); d = np.where(o > 3.6 * w + np.abs(bend), 9, d); h += abs(a) * e * (-np.exp(-(d / w) ** 2) + .8 * np.exp(-((d - 1.7 * w) / (1.3 * w)) ** 2))
        return h
    U = r.uniform; line = lambda x, c, w: np.exp(-((x - c) / w) ** 2); T = {}
    T['plain'] = .5 + no(.03, .03, .008) + no(.004, .004, .005)
    el = [(U(.05, .22) + c, .56 + U(-.11, .11), U(.30, .50) + c, .56 + U(-.13, .13), U(.010, .020), U(.12, .28)) for c in (0, 0, 0, .45) for _ in range(6)]; ar = [(U(0, .9), U(.06, .20), U(0, .9) + .2, U(.12, .34), U(.012, .022), U(.08, .18)) for _ in range(7)]; cu = [(U(0, 1), .86 + U(-.06, .07), U(0, 1) + .3, .86 + U(-.06, .07), U(.010, .016), U(.08, .16)) for _ in range(9)]
    T['sleeve'] = .56 + no(.07, .05, .05) + crease(el + ar + cu) - .10 * line(v, .955, .004) - .05 * line(u, .75, .004)
    b = np.abs(np.sin(math.pi * v * 9)); T['sleeve_down'] = .30 + .32 * b ** .5 + no(.012, .016, .05) * (1 - .5 * b) + no(.05, .006, .05) * np.exp(-b * 5)
    dr = [(U(0, 1), U(.0, .12), U(0, 1) * .04, 0, 0, 0) for _ in range(0)]; dr = [(q := U(0, 1), U(.02, .25), q + U(-.05, .05), U(.35, .60), U(.012, .024), U(.05, .13)) for _ in range(14)]; wa = [(c + U(-.10, .02), .55 + U(-.08, .09), c + U(.05, .14), .55 + U(-.10, .10), U(.008, .015), U(.08, .17)) for c in (.22, .75) for _ in range(7)]; sh = [(c + s_ * .02, .80 + U(-.08, .04), c + s_ * U(.08, .16), .66 + U(-.08, .06), U(.010, .018), U(.06, .14)) for c, s_ in ((.17, 1), (.83, -1), (.30, 1), (.70, -1)) for _ in range(4)]
    T['coat'] = .56 + no(.14, .035, .045) + crease(dr + wa + sh) - .16 * line(u, .5, .0025) - .14 * (line(u, .012, .003)) - .07 * line(v, .018, .003) - .12 * line(u, .5, .006) * (v < .22)
    b = np.abs(np.sin(math.pi * v * 10)); T['down'] = .30 + .32 * b ** .5 + no(.012, .012, .05) * (1 - .5 * b) + no(.05, .004, .05) * np.exp(-b * 5)
    fo = [(q := U(0, 1), .16 + U(0, .26), q + U(.10, .28), .16 + U(0, .26), U(.012, .022), U(.10, .24)) for _ in range(20)]; T['knit'] = np.where(v < .10, .5 + .13 * np.sin(u * math.tau * 110), .56 + no(.05, .05, .045) + crease(fo + sh)) - .12 * line(v, .102, .004)
    kn = [(c + U(-.10, .02), .42 + U(-.09, .08), c + U(.06, .18), .42 + U(-.10, .10), U(.010, .018), U(.06, .15)) for c in (0, 0, .5, .97) for _ in range(5)]; hm = [(U(0, 1), .06 + U(-.03, .09), U(0, 1) + .25, .06 + U(-.03, .10), U(.009, .016), U(.14, .30)) for _ in range(14)]; hp = [(.74 + U(-.03, .03), .74 + U(-.03, .04), .40 + U(-.10, .10), .80 + U(-.07, .10), U(.007, .013), U(.09, .18)) for _ in range(9)] + [(.80, .70 + U(-.05, .05), 1.08 + U(-.05, .05), .72 + U(-.07, .03), U(.008, .014), U(.09, .17)) for _ in range(6)]
    seam = -.10 * line(u, .25, .003) - .08 * line(u, .75, .003); pc = np.maximum(np.abs((u - .10) / .085), np.abs((v - .865) / .055)); T['jeans'] = .56 + no(.05, .05, .045) + crease(kn + hm + hp) + seam - .05 * line(v, .022, .003) + .05 * (pc < 1) - .12 * line(pc, 1, .04) - .10 * line(v, .955, .004) * 1.
    T['slacks'] = .52 + no(.09, .05, .035) + .5 * crease(kn + hp) + .30 * crease(hm) + .16 * (line(u, .5, .012) + line(np.abs(u - .5), .5, .012)) + .6 * seam
    T['rib'] = .5 + .15 * np.sin(u * math.tau * 44) + no(.02, .02, .06); sk = [(q := U(0, 1), U(.0, .1), q + U(-.04, .04), U(.5, .95), U(.012, .022), U(.08, .18)) for _ in range(20)]; T['skirt'] = .55 + no(.2, .03, .05) + crease(sk) - .06 * line(v, .02, .003)
    T['leather'] = .5 + no(.03, .03, .012) + no(.004, .004, .005) + crease([(U(0, 1), .62 + U(-.1, .1), U(0, 1) + .2, .62 + U(-.1, .1), .008, .10) for _ in range(5)]); T['hair'] = .5 + no(.25, .0035, .09) + no(.16, .010, .10) + no(.4, .03, .05)
    A = np.zeros((3 * S, 4 * S)); [A.__setitem__((slice(i // 4 * S, i // 4 * S + S), slice(i % 4 * S, i % 4 * S + S)), T[k]) for k, i in TILES.items()]; return np.clip(A, 0, 1)


def png16(path, A):
    """16bit の白黒PNG(下が v=0)。下位4bit は落として軽くする"""
    q = (A[::-1] * 65535).astype(np.uint16) & 0xfff0; raw = b''.join(b'\x00' + r.astype('>u2').tobytes() for r in q); ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d)); open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', A.shape[1], A.shape[0], 16, 0, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b''))


# ---------------------------------------------------------------- 配役
FAIR, MID, TAN = hexc('e2b491'), hexc('d6a37b'), hexc('bd8963')
BLK, DBR, BRN, LBR, ASH, GRY, WHT = hexc('1d1a1a'), hexc('2b2120'), hexc('4a3024'), hexc('7a5236'), hexc('5d5048'), hexc('6d6b69'), hexc('b9b6b1')
C = dict(black='1e1e21', char='38393d', gray='77787b', lgray='a9a9a8', navy='232c41', camel='b48a5c', beige='c9b697', ivory='e6dfd0', white='eeece6', olive='585940', khaki='8d7f5e', brown='5b4131', dbrown='3a2a22', wine='6a2630', red='a83232', green='2f4d3e', blue='3f5f8c', sky='8fa9c2', indigo='2d3b57', wash='62799a', pink='d3a2a4', lav='a79bb8', mustard='b98a35', orange='bd6530', sax='6f8aa8', mocha='876b57', teal='2f5a62'); C = {k: hexc(v) for k, v in C.items()}
EYE_ = {'d': hexc('3a251b'), 'b': hexc('5b3a26'), 'g': hexc('4a3d33')}


# 顔つきの差。smile=口角、bt=眉の傾き(+は眉頭が上がり、やさしい)、bw=眉の太さ、tilt=目尻の上がり、mouth=口の幅
MOOD = dict(m01=dict(smile=.8, bt=.2), m02=dict(smile=1.5, bt=.4, bw=1.15, tilt=0.), m03=dict(smile=.7, bt=-.3), m04=dict(smile=1.6, bt=.5, tilt=.0004), m05=dict(smile=.9, bt=-.4, bw=1.15, tilt=.0022), m06=dict(smile=1.5, bt=.1, bw=1.1), m07=dict(smile=1.5, bt=.8, tilt=-.0012), m08=dict(bt=.1), m09=dict(smile=1.1, bt=.6, bw=.85, tilt=-.0004), m10=dict(smile=.6, bt=-.2, tilt=.0020),
    m11=dict(smile=1.7, bt=.2, bw=.9, mouth=.98), m12=dict(smile=1.2, bt=.7, tilt=-.0008), m13=dict(smile=.7, bt=-.1, bw=.8, tilt=.0024), m14=dict(smile=1., bt=-.5, bw=1.25, mouth=.94), m15=dict(smile=1.1, bt=.4, tilt=-.0004), f01=dict(smile=1.3, bt=.1), f02=dict(smile=1.2, bt=.6, bw=1.2, tilt=.0004), f03=dict(smile=1.7, bt=.3, bw=1.2, mouth=.88), f04=dict(smile=.8, bt=-.3, tilt=.0030), f05=dict(smile=1., bt=.1, bw=.9, tilt=.0034),
    f06=dict(smile=1.6, bt=.8, tilt=-.0010), f07=dict(smile=1.8, bt=.5, bw=1.25, tilt=.0006, mouth=.9), f08=dict(smile=.7, bt=-.5, tilt=.0036, mouth=.78), f09=dict(smile=1.4, bt=.5, tilt=.0006), f10=dict(smile=1.1, bt=0., bw=.9), f11=dict(bt=.2), f12=dict(smile=1.5, bt=.4, tilt=.0012, mouth=.78), f13=dict(smile=1.2, bt=-.4, bw=1.35, tilt=.0030, mouth=.88), f14=dict(smile=1.8, bt=.6, bw=1.1, tilt=.0002), f15=dict(smile=1.5, bt=.7, tilt=-.0006))
def look(M, tone, lip, brow, iris='d', **k): f = {**k.pop('f', {}), **MOOD[M.g['name'][:3]]}; make_head(M, tone, lip, brow, EYE_[iris], f, **k)
ML, FL = hexc('c18a7a'), hexc('c9766f')
sneak = lambda M, c='white', s='white', c2=None: M.shoes('sneaker', C[c], C[s], None if c2 is None else C[c2])
slim, straight, wide, slack = (lambda q: .006 + .004 * ss(.2, .07, q)), (lambda q: .012 + .016 * ss(.3, .06, q)), (lambda q: .020 + .050 * ss(.46, .10, q)), (lambda q: .012 + .012 * ss(.3, .06, q))
tights = lambda M, c, r=.7: M.legs(lambda q: .001, np.asarray(c), 'plain', CLOTH, r, hem=False, z1=.56)


def bare(M, tone, sock, zs):
    M.legs(lambda q: .001, tone, 'plain', SKIN, .5, hem=False, z1=.56); M.legs(lambda q: .0045, sock, 'plain', CLOTH, .9, hem=False, z1=zs, nr=12)


def cast():
    """1人ずつ: (設定, 着せる関数)。顔つき・髪・体格・服の組を重ねない"""
    L = []; add = lambda name, sex, h, fn, **g: L.append((dict(name=name, sex=sex, height=h, seed=len(L) + 11, **g), fn)); P, S, St, F = 'pocket', 'swing', 'strap', 'front'
    # ---- 男性
    def f(M): look(M, FAIR, ML, BLK, f=dict(w=.94, long=.2, smile=.6, jaw=.88, chin=.85)); i = inner(M, 'turtle', C['ivory']); G = outer(M, 'chester', C['char']); M.legs(slim, C['black'], 'jeans'); sneak(M); hair(M, 'mash', DBR); earbud(M)
    add('m01_学生_チェスターコート', 'm', 1.74, f, fat=-.08, arms=(P, P), stand_arms=(S, P))
    def f(M): look(M, MID, ML, BLK, f=dict(w=1.07, jaw=1.15, eye=.86, brow=1.4, nose=1.1, nosew=1.2, long=-.2), stubble=.15); G = outer(M, 'down', C['black']); M.legs(straight, C['indigo'], 'jeans'); sneak(M, 'gray', 'white', 'black'); hair(M, 'short', BLK)
    add('m02_黒ダウン', 'm', 1.78, f, fat=.12, abd=.030, arms=(S, S), stand_arms=(P, P))
    def f(M): look(M, MID, ML, DBR, f=dict(w=.97, age=.5, nose=1.2, eye=.86, long=.8, cheek=1.1), stubble=.22); i = inner(M, 'shirt', C['white'], tcol=C['navy']); G = outer(M, 'chester', C['navy'], zv=.69); M.legs(slack, C['char'], 'slacks'); M.shoes('leather', C['black'], C['black']); hair(M, 'side', BLK); handbag(M, C['black'], 'R', 'brief')
    add('m03_会社員_紺コート', 'm', 1.71, f, fat=.10, arms=('hold', S), stand_arms=('hold', S), ph=1)
    def f(M): look(M, FAIR, ML, LBR, 'b', f=dict(w=.98, jaw=.8, eye=1.15, brow=.7, smile=.9, long=-.4, chin=.8)); G = outer(M, 'hoodie', C['lgray']); M.legs(wide, C['wash'], 'jeans'); sneak(M, 'white', 'white', 'green'); hair(M, 'center', LBR); headphone(M, C['black'])
    add('m04_グレーパーカー', 'm', 1.69, f, fat=-.05, arms=(S, S), stand_arms=(P, S))
    def f(M): look(M, TAN, ML, BLK, f=dict(w=1.02, jaw=1.1, nose=1.1), stubble=.30); G = outer(M, 'ma1', C['olive'], C['olive'] * .8); M.legs(slim, C['black'], 'jeans'); M.shoes('boot', C['dbrown'], C['black']); hair(M, 'two', BLK)
    add('m05_MA1', 'm', 1.76, f, fat=.05, abd=.012, arms=(S, S), stand_arms=(S, P))
    def f(M): look(M, FAIR, ML, BLK, f=dict(w=1.0, jaw=.85, eye=1.08, nose=.8, long=-.4, chin=.9)); i = inner(M, 'shirt', C['white'], tcol=C['wine']); G = outer(M, 'blazer', C['navy'], patch=C['mustard']); M.legs(slack, C['gray'] * .8, 'slacks'); M.shoes('leather', C['black'], C['black']); muffler(M, G, C['wine']); hair(M, 'short', BLK, top=.011); backpack(M, G, C['black'])
    add('m06_男子高校生', 'm', 1.70, f, fat=-.10, foot=1.02, arms=(St, S), stand_arms=(St, S), ph=1)
    def f(M): look(M, MID, ML * .95, GRY, f=dict(w=1.03, age=1., eye=.86, nose=1.18, long=.5, jaw=1.05), browt=.9); i = inner(M, 'shirt', C['sax']); G = outer(M, 'soutien', C['khaki']); M.legs(straight, C['brown'], 'slacks'); M.shoes('leather', C['brown'], C['dbrown']); hair(M, 'thin', WHT); glasses(M, C['dbrown'], 'half'); muffler(M, G, C['char'], 0)
    add('m07_白髪の男性', 'm', 1.64, f, fat=.14, stoop=.22, arms=(S, P), stand_arms=(S, P), arm=.6, pace=.60)
    def f(M): look(M, TAN, ML, BLK, f=dict(w=1.06, jaw=1.2, age=.55, nose=1.2, eye=.88, brow=1.4), stubble=.28); i = inner(M, 'shirt', C['white'], tcol=C['char']); G = outer(M, 'suit', C['char']); M.legs(slack, C['char'], 'slacks'); M.shoes('leather', C['black'], C['black']); hair(M, 'crop', BLK); mask(M); backpack(M, G, C['black'], k=.92)
    add('m08_スーツとリュック', 'm', 1.73, f, fat=.28, arms=(S, S), stand_arms=(St, S))
    def f(M): look(M, FAIR, ML, BRN, 'b', f=dict(w=.98, long=.3)); i = inner(M, 'crew', C['white']); G = outer(M, 'boa', C['beige'], C['brown']); M.legs(straight, C['khaki'], 'slacks'); sneak(M, 'black', 'white', 'black'); hair(M, 'mash', BRN, top=.020); glasses(M, C['black'], 'wel')
    add('m09_ボアブルゾン', 'm', 1.72, f, abd=.012, arms=(P, S), stand_arms=(P, P))
    def f(M): look(M, MID, ML, BLK, f=dict(w=1., jaw=1.05, eye=.95)); G = outer(M, 'longdown', C['black'], hem=.36); M.legs(slim, C['char'], 'jeans'); sneak(M, 'red', 'white', 'black'); beanie(M, C['char']); hair(M, 'short', BLK)
    add('m10_ニット帽とロングダウン', 'm', 1.80, f, abd=.030, arms=(P, P), stand_arms=(P, P))
    def f(M): look(M, FAIR, ML, BLK, f=dict(w=.99, nose=1.05, smile=.7)); i = inner(M, 'crew', C['gray']); G = outer(M, 'denim', C['wash']); M.legs(wide, C['ivory'] * .95, 'jeans'); M.shoes('boot', C['camel'], C['dbrown']); hair(M, 'spiky', ASH); crossbody(M, G, C['black'])
    add('m11_デニムジャケット', 'm', 1.75, f, fat=-.04, arms=(S, S), stand_arms=(S, P))
    def f(M): look(M, MID, ML, BLK, f=dict(w=1.04, age=.7, long=.5, nose=1.1, eye=.9), stubble=.18); i = inner(M, 'shirt', C['sky'], tcol=C['wine']); G = outer(M, 'soutien', C['beige'], hem=.35); M.legs(slack, C['navy'], 'slacks'); M.shoes('leather', C['dbrown'], C['black']); hair(M, 'bald', DBR); glasses(M, C['gray'], 'half'); handbag(M, C['dbrown'], 'L', 'brief')
    add('m12_ベージュコートの会社員', 'm', 1.68, f, fat=.32, arms=(S, 'hold'), stand_arms=(S, 'hold'))
    def f(M): look(M, FAIR, ML, BLK, f=dict(w=.96, jaw=.95, eye=1.05, smile=.2)); G = outer(M, 'coach', C['green'], btn=(.9, .9, .88)); M.legs(straight, C['black'], 'slacks'); sneak(M, 'white', 'white', 'navy'); hair(M, 'center', BLK, top=.017); tote(M, G, C['ivory'], 'L')
    add('m13_コーチジャケットとトート', 'm', 1.70, f, fat=-.08, arms=(S, St), stand_arms=(P, St))
    def f(M): look(M, TAN, ML, DBR, f=dict(w=1.02, jaw=1.15, brow=1.2), stubble=.45); i = inner(M, 'turtle', C['black']); G = outer(M, 'leather', C['black']); M.legs(slim, C['indigo'], 'jeans'); M.shoes('boot', C['black'], C['black']); hair(M, 'two', DBR, top=.018)
    add('m14_革ジャン', 'm', 1.77, f, fat=.04, arms=(S, S), stand_arms=(P, S))
    def f(M): look(M, MID, ML, GRY, f=dict(w=1., age=.85, nose=1.12, eye=.9, long=.3), browt=1.1); G = outer(M, 'down', C['navy'], hood=0, nb=9); M.legs(straight, C['char'], 'slacks'); sneak(M, 'gray', 'white', 'navy'); ballcap(M, C['char']); hair(M, 'crop', GRY, top=.009)
    add('m15_キャップと紺ダウン', 'm', 1.66, f, fat=.22, abd=.030, stoop=.10, arms=(S, S), stand_arms=(P, S), arm=.8, pace=.66)
    # ---- 女性
    e0 = fl(.02); bk_ = lambda M, x=.012, r=.078: back(M, M.G['ez'], x, r)
    def f(M): look(M, FAIR, FL, BRN, 'b', f=dict(w=.96), makeup=.8); i = inner(M, 'turtle', C['ivory']); G = outer(M, 'chester', C['camel'], hem=.29); M.legs(straight, C['ivory'], 'slacks'); M.shoes('boot', C['dbrown'], C['black']); hair(M, 'long', BRN, bk_(M, .034), bang='side'); tote(M, G, C['dbrown'], 'R', False)
    add('f01_キャメルコート', 'f', 1.61, f, fat=-.05, sole=.035, arms=(St, S), stand_arms=(St, S), ph=1)
    def f(M): look(M, FAIR, FL, DBR, f=dict(w=1.04, eye=1.18, chin=.72, long=-.4), makeup=.6); G = outer(M, 'down', C['ivory']); skirt(M, C['mocha'], .16, .05); tights(M, C['black']); M.shoes('boot', C['black'], C['black']); hair(M, 'bob', DBR, bk_(M, .02), bang='full')
    add('f02_白ダウンとボブ', 'f', 1.56, f, abd=.030, sole=.040, arms=(S, S), stand_arms=(P, P))
    def f(M): look(M, FAIR, FL, BLK, f=dict(w=1.01, eye=1.1, long=-.3, nose=.75), makeup=.2); i = inner(M, 'shirt', C['white'], tcol=C['navy']); G = outer(M, 'blazer', C['navy']); skirt(M, C['gray'] * .75, .345, .055, 20); bare(M, FAIR, C['navy'], .235); M.shoes('leather', C['dbrown'], C['black']); muffler(M, G, C['camel']); hair(M, 'pony', BLK, bk_(M), bang='see', ln=.17); tote(M, G, C['navy'], 'L')
    add('f03_女子高校生_マフラー', 'f', 1.57, f, fat=-.05, arms=(S, St), stand_arms=(S, St))
    def f(M): look(M, MID, FL, DBR, f=dict(w=1.02, age=.35, long=.2, nose=1.), makeup=.7); i = inner(M, 'crew', C['black']); G = outer(M, 'trench', C['beige'], hem=.28); tights(M, C['black']); M.shoes('pump', C['black'], C['black']); hair(M, 'semi', DBR, bk_(M, .03), bang='part'); handbag(M, C['black'], 'L')
    add('f04_会社員_トレンチ', 'f', 1.60, f, sole=.035, arms=(S, 'hold'), stand_arms=(S, 'hold'))
    def f(M): look(M, FAIR, hexc('c4695e'), LBR, 'b', f=dict(w=.95, eye=1.22), makeup=1.); G = outer(M, 'hoodie', C['black'], hem=.43, cord=(.8, .8, .8)); M.legs(wide, C['wash'], 'jeans'); sneak(M, 'white', 'white', 'black'); hair(M, 'wave', LBR, bk_(M, .045), bang='see'); headphone(M, C['ivory'])
    add('f05_黒パーカー', 'f', 1.58, f, fat=-.06, sole=.035, arms=(P, S), stand_arms=(P, P))
    def f(M): look(M, MID, FL * .92, GRY, f=dict(w=1.05, age=1., eye=.85, nose=1.1), makeup=.1); G = outer(M, 'down', C['wine'], hem=.42, hood=0, nb=10); M.legs(straight, C['char'], 'slacks'); sneak(M, 'gray', 'white', 'gray'); hair(M, 'perm', GRY, vol=.020, bang='side'); handbag(M, C['brown'], 'R')
    add('f06_白髪まじりの女性', 'f', 1.50, f, fat=.22, abd=.030, stoop=.24, arms=('hold', S), stand_arms=('hold', S), arm=.6, pace=.58, ph=1)
    def f(M): look(M, FAIR, FL, BRN, f=dict(w=1.05, eye=1.12, smile=.9, long=-.4), makeup=.5); G = outer(M, 'duffle', C['navy'], hem=.36); M.legs(slim, C['indigo'], 'jeans'); M.shoes('boot', C['camel'], C['dbrown']); hair(M, 'twin', BRN, bk_(M, .03), bang='full', ln=.13); backpack(M, G, C['mustard'], C['brown'], .86)
    add('f07_ダッフルコート', 'f', 1.55, f, arms=(S, S), stand_arms=(St, S))
    def f(M): look(M, FAIR, hexc('b85450'), BLK, f=dict(w=.94, eye=1.1, long=.3), makeup=1.); i = inner(M, 'turtle', C['black']); G = outer(M, 'double', C['black'], hem=.24); M.legs(slim, C['black'], 'plain', rough=.5); M.shoes('long', C['black'], C['black']); hair(M, 'long', BLK, bk_(M, .034), bang='part', ln=.30); crossbody(M, G, C['black'])
    add('f08_黒ロングコート', 'f', 1.66, f, fat=-.08, sole=.045, arms=(S, S), stand_arms=(P, S))
    def f(M): look(M, MID, FL, DBR, f=dict(w=1.01, eye=1.05), makeup=.4); G = outer(M, 'knit', C['mustard'], neck='turtle'); skirt(M, C['green'], .17, .09, 22); tights(M, C['black']); M.shoes('boot', C['dbrown'], C['black']); hair(M, 'bun', BRN, bk_(M), bang='see'); glasses(M, C['brown'], 'round'); tote(M, G, C['ivory'], 'L')
    add('f09_からし色ニット', 'f', 1.59, f, sole=.035, arms=(S, St), stand_arms=(S, St))
    def f(M): look(M, FAIR, FL, ASH, 'g', f=dict(w=.98, eye=1.15), makeup=.7); i = inner(M, 'crew', C['white']); G = outer(M, 'boa', C['ivory'], C['mocha']); M.legs(wide, C['black'], 'slacks'); sneak(M, 'white', 'white', 'lav'); hair(M, 'bob', ASH, bk_(M, .02), bang='side', ln=.045, flick=.018); crossbody(M, G, C['lav'], 'R')
    add('f10_ボアジャケット', 'f', 1.54, f, sole=.035, abd=.012, arms=(S, S), stand_arms=(S, P))
    def f(M): look(M, MID, FL, BLK, f=dict(w=1.03, age=.55, nose=1.05, eye=.95), makeup=.4); inner(M, 'crew', C['black']); G = outer(M, 'soutien', C['gray'], hem=.31); M.legs(slack, C['black'], 'slacks'); M.shoes('pump', C['black'], C['black']); mask(M); hair(M, 'semi', DBR, bk_(M, .03), bang='side', ln=.08); tote(M, G, C['black'], 'R', False); muffler(M, G, C['lgray'], 0)
    add('f11_マスクとグレーコート', 'f', 1.58, f, fat=.10, arms=(St, S), stand_arms=(St, S), ph=1)
    def f(M): look(M, FAIR, FL, LBR, 'b', f=dict(w=.96, eye=1.2, chin=.8), makeup=.9); i = inner(M, 'turtle', C['white']); G = outer(M, 'chester', C['pink'], hem=.34); skirt(M, C['ivory'], .20, .07, 20); tights(M, C['ivory'] * .55); M.shoes('boot', C['black'], C['black']); hair(M, 'wave', LBR, bk_(M, .034), bang='full', ln=.19); handbag(M, C['ivory'], 'L')
    add('f12_くすみピンクのコート', 'f', 1.57, f, sole=.045, fat=-.05, arms=(S, 'hold'), stand_arms=(S, 'hold'))
    def f(M): look(M, TAN, FL, BLK, f=dict(w=1., jaw=.95, eye=1.05), makeup=.5); G = outer(M, 'ma1', C['black'], C['char']); M.legs(straight, C['olive'], 'slacks'); sneak(M, 'black', 'white', 'black'); hair(M, 'pixie', BLK, bang='side', vol=.012); earbud(M); backpack(M, G, C['char'], k=.88)
    add('f13_ショートとMA1', 'f', 1.63, f, abd=.012, arms=(S, S), stand_arms=(P, S))
    def f(M): look(M, FAIR, FL, BRN, f=dict(w=1.08, eye=1.08, smile=1., long=-.5, chin=.9, nosew=1.05), makeup=.4); G = outer(M, 'longdown', C['mocha'], hem=.30); M.legs(slim, C['black'], 'jeans'); sneak(M, 'white', 'white', 'beige'); beanie(M, C['ivory']); hair(M, 'semi', BRN, bk_(M, .035), bang='see', ln=.10)
    add('f14_ロングダウンとニット帽', 'f', 1.60, f, abd=.030, sole=.035, arms=(P, P), stand_arms=(P, P))
    def f(M): look(M, MID, FL * .95, DBR, f=dict(w=1.02, age=.75, eye=.92, nose=1.05), makeup=.4); i = inner(M, 'turtle', C['lav']); G = outer(M, 'chester', C['teal'], hem=.31); M.legs(slack, C['char'], 'slacks'); M.shoes('boot', C['black'], C['black']); hair(M, 'pixie', DBR, bang='side', vol=.017); handbag(M, C['ivory'], 'R', 'paper'); muffler(M, G, C['ivory'], 1)
    add('f15_買い物帰りの女性', 'f', 1.55, f, fat=.16, arms=('hold', S), stand_arms=('hold', S), ph=1, pace=.68)
    return L


def build(g, fn):
    M = Man(g); g.setdefault('ph', 0); fn(M); [M.hand(q, M.tone) for q in 'RL']; phone(M, 'RL'[g['ph']]); d = M.b.done(); H = g['height']; g.update(M.foot); g['stride'] = round(g.pop('pace', .735) * H, 4); g['face'] = [float(M.org[1]), float(M.org[2]), float(M.k)]; g['chest'] = float(.735 * H); pp.fit_gait(M.J, g); d['J'] = M.J.astype(np.float32); d['legr'] = np.array(M.legr, np.float32); return g, d


def one(i): g, fn = cast()[i]; return build(g, fn)


def bake(names=None):
    from multiprocessing import Pool
    t = time.time(); z, meta = {}, []; ids = [i for i, (g, _) in enumerate(cast()) if not names or g['name'][:3] in names]
    with Pool(min(2, len(ids))) as p:
        for g, d in p.imap(one, ids): z.update({'%02d_%s' % (len(meta), k): v for k, v in d.items()}); meta.append(g); print(g['name'], len(d['v']), 'verts', len(d['f']), 'faces', flush=True)
    np.savez_compressed(os.path.join(HERE, 'people.npz'), meta=json.dumps(meta, ensure_ascii=False), **z); print('bake %.1fs' % (time.time() - t), os.path.getsize(os.path.join(HERE, 'people.npz')) / 1e6, 'MB')


if __name__ == '__main__':
    bake([a for a in sys.argv[1:] if a != 'png'])
    if 'png' in sys.argv or not os.path.exists(os.path.join(HERE, 'wrinkle.png')): png16(os.path.join(HERE, 'wrinkle.png'), wrinkles()); print('png', os.path.getsize(os.path.join(HERE, 'wrinkle.png')) / 1e6, 'MB')
