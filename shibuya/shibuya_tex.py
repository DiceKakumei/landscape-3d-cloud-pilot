"""看板・大型ビジョンの絵を作る(すべて架空。実在の広告・商標は使わない)。 python3 shibuya_tex.py <out_dir>"""
import glob, math, os, random, sys
from PIL import Image, ImageDraw, ImageFont
O = sys.argv[1]; os.makedirs(O, exist_ok=True); R = random.Random(7)
FP = [f for f in glob.glob('/usr/share/fonts/**/NotoSansCJK-B*.ttc', recursive=True)] or ['C:/Windows/Fonts/YuGothB.ttc']
F = lambda s: ImageFont.truetype(FP[0], int(s))
PAL = [('#d7141a', '#fff'), ('#ffd400', '#111'), ('#fff', '#c4001d'), ('#0a53a8', '#fff'), ('#fff', '#0a3d91'), ('#0b8f45', '#fff'), ('#111', '#ffdf4a'), ('#ff7a00', '#fff'), ('#e5007f', '#fff'), ('#fff', '#111'), ('#5b2a86', '#fff'), ('#00a7b5', '#fff')]
WORDS = '居酒屋 カラオケ ラーメン 焼肉 喫茶店 くすり 古本 古着 めがね 美容室 寿司 歯科 英会話 占い 楽器 餃子'.split()
HW = ['カラオケ 24時間', '居酒屋 渋谷横丁', '薬 DRUG STORE', '焼肉ホルモン', 'COFFEE & BAR', '古着 USED', 'ラーメン 大盛無料', 'めがね 即日', 'まんが喫茶', '回転寿司', 'スポーツジム', 'GAME CENTER', '占いの館', '本・雑誌', '餃子とビール', 'コンタクト', '美容クリニック', '学習塾', 'スープカレー', '靴とかばん', 'DINING 8F', 'レコード', '写真館', '花と緑']


from PIL import ImageFilter, ImageChops
SUB = ['OPEN 11:00-23:00', '3F', 'B1F', '当店 5F', '年中無休', 'TEL 00-0000-0000', '2F 受付', '深夜営業', '初回無料', '予約受付中', '駅前店', '渋谷店']
EN = ['SINCE 1987', 'TOKYO', 'BAR & GRILL', 'CLINIC', 'STUDIO', 'SHIBUYA', 'STORE', 'LOUNGE']


def fit(d, w, size, maxw):
    while d.textlength(w, font=F(size)) > maxw: size -= 2
    return size


def aged(im, k=.10):
    """内照式の看板らしい明るさのむらと汚れ"""
    w, h = im.size; g = Image.new('L', (w // 64 + 2, h // 64 + 2)); g.putdata([int(255 * (1 - k - R.random() * k)) for _ in range(g.width * g.height)]); g = g.resize((w, h), Image.BICUBIC); return ImageChops.multiply(im, Image.merge('RGB', (g, g, g)))


W, H = 192, 1152                                              # 縦の袖看板 16枚
im = Image.new('RGB', (16 * W, H))
for i, w in enumerate(WORDS):
    bg, fg = PAL[i % len(PAL)]; t = Image.new('RGB', (W, H), bg); d = ImageDraw.Draw(t)
    if i % 3 == 0:                                            # 上=ロゴの帯、中=店名、下=階数
        d.rectangle([0, 0, W, 190], fill=fg); d.ellipse([46, 45, 146, 145], fill=bg); d.text((96, 94), w[0], font=F(64), fill=fg, anchor='mm'); y0, y1 = 210, 960
    elif i % 3 == 1: y0, y1 = 40, 940; d.line([14, 0, 14, H], fill=fg, width=5); d.line([W - 14, 0, W - 14, H], fill=fg, width=5)
    else: y0, y1 = 150, 950; d.text((96, 80), EN[i % 8].split()[0], font=F(fit(d, EN[i % 8].split()[0], 44, 165)), fill=fg, anchor='mm'); d.line([20, 125, W - 20, 125], fill=fg, width=4)
    s = min(160, (y1 - y0) / len(w) * .96)
    for k, ch in enumerate(w): d.text((96, (y0 + y1) / 2 + (k - (len(w) - 1) / 2) * s * 1.02), {'ー': '｜'}.get(ch, ch), font=F(s * .92), fill=fg, anchor='mm')
    d.rectangle([0, 990, W, H], fill=fg); d.text((96, 1070), f'{i % 7 + 2}F', font=F(100), fill=bg, anchor='mm'); im.paste(aged(t), (i * W, 0))
im.save(f'{O}/sign_v.png')
W, H = 768, 192                                               # 横の看板 24枚
im = Image.new('RGB', (4 * W, 6 * H))
for i, w in enumerate(HW):
    bg, fg = PAL[(i * 5 + 3) % len(PAL)]; t = Image.new('RGB', (W, H), bg); d = ImageDraw.Draw(t); a, *b = w.split(' ', 1); k = i % 4
    if k == 0: d.rectangle([0, 0, 190, H], fill=fg); d.text((95, 94), a[0], font=F(120), fill=bg, anchor='mm'); x0, x1 = 205, W - 15
    elif k == 1: d.polygon([(W - 230, H), (W - 150, 0), (W, 0), (W, H)], fill=fg); d.text((W - 85, 94), f'{i % 8 + 1}F', font=F(84), fill=bg, anchor='mm'); x0, x1 = 20, W - 240
    elif k == 2: d.rectangle([8, 8, W - 9, H - 9], outline=fg, width=5); x0, x1 = 26, W - 26
    else: d.rectangle([0, H - 46, W, H], fill=fg); d.text((W / 2, H - 24), SUB[i % 12] + '　' + SUB[(i + 5) % 12], font=F(30), fill=bg, anchor='mm'); x0, x1 = 20, W - 20
    cy = 68 if k == 3 else 78 if b or k != 3 else 94; s = fit(d, a, 112 if k != 3 else 100, x1 - x0); d.text(((x0 + x1) / 2, cy), a, font=F(s), fill=fg, anchor='mm')
    if k != 3: q = (b[0] if b else SUB[i % 12]) + '  ' + EN[i % 8]; d.text(((x0 + x1) / 2, 156), q, font=F(fit(d, q, 34, x1 - x0)), fill=fg, anchor='mm')
    im.paste(aged(t, .07), (i % 4 * W, i // 4 * H))
im.save(f'{O}/sign_h.png')


import numpy as np
N = np.random.default_rng(5); W, H = 1280, 720; Y, X = np.mgrid[0:H, 0:W] / np.array([H, W]).reshape(2, 1, 1); C3 = lambda *c: np.array(c, float) / 255


def fbm1(n, seed, r=.55, k0=3):
    """山の稜線"""
    g = np.random.default_rng(seed); y = np.zeros(n); a = 1.
    for o in range(8): k = k0 * 2 ** o + 2; y += a * np.interp(np.linspace(0, k - 1, n), np.arange(k), g.uniform(-1, 1, k)); a *= r
    return y


def fbm2(seed, k0=4):
    g = np.random.default_rng(seed); o = np.zeros((H, W)); a = 1.
    for i in range(6): k = k0 * 2 ** i; o += a * np.asarray(Image.fromarray(g.uniform(0, 1, (k // 2 + 2, k + 2)).astype(np.float32)).resize((W, H), Image.BICUBIC)); a *= .5
    return (o - o.min()) / (o.max() - o.min())


def sky(top, bot): return C3(*top) * (1 - Y[..., None]) + C3(*bot) * Y[..., None]


def ridges(im, cols, base, amp, snow=0):
    for i, c in enumerate(cols):
        y = base[i] + amp[i] * fbm1(W, 20 + i); m = Y > y[None]; col = np.broadcast_to(C3(*c), im.shape).copy(); f = fbm2(40 + i, 10)
        if snow and i < snow: s = np.clip((1 - (Y - y[None]) / .22) * 1.5 + (f - .55) * 3.2, 0, 1)[..., None] * m[..., None]; col = col * (1 - s) + C3(238, 226, 236) * (.72 + .38 * f[..., None]) * s
        im = np.where(m[..., None], col * (.86 + .28 * f[..., None]), im)
    return im


def bokeh(bg, cols, n, r0, r1, seed, ylo=0., yhi=1.):
    g = np.random.default_rng(seed); im = bg.copy()
    for _ in range(n):
        x, y, r = g.uniform(0, W), g.uniform(ylo, yhi) * H, g.uniform(r0, r1); y0, y1, x0, x1 = max(0, int(y - r)), min(H, int(y + r) + 1), max(0, int(x - r)), min(W, int(x + r) + 1); d = np.hypot(X[y0:y1, x0:x1] * W - x, Y[y0:y1, x0:x1] * H - y); k = np.clip((r - d) / 3, 0, 1) * (.65 + .5 * np.clip(d / r, 0, 1) ** 4) * g.uniform(.08, .5); im[y0:y1, x0:x1] = 1 - (1 - im[y0:y1, x0:x1]) * (1 - k[..., None] * C3(*cols[g.integers(len(cols))]))
    return im


def water(im, y0, seed):
    k = int(y0 * H); src = im[:k][::-1]; w = np.asarray(Image.fromarray(np.random.default_rng(seed).uniform(0, 1, (150, 40)).astype(np.float32)).resize((W, H), Image.BICUBIC))     # 横に長いさざ波
    for y in range(k, H): t = (y - k) / (H - k); im[y] = np.roll(src[min(int((y - k) * .9), k - 1)], int((w[y, 0] - .5) * 90 * t), axis=0) * (.50 + .7 * w[y][:, None]) * C3(205, 215, 240)
    return im


a0 = ridges(sky((70, 90, 150), (250, 170, 150)), [(120, 110, 150), (62, 66, 104), (24, 30, 50)], (.46, .64, .82), (.13, .10, .05), 2)
sun = np.exp(-((X - .68) ** 2 * 3.2 + (Y - .52) ** 2) / .004)[..., None]; a1 = np.clip(sky((30, 60, 130), (255, 150, 70)) + sun * C3(255, 220, 150) * 1.3 + (fbm2(3)[..., None] - .5) * .25 * C3(255, 150, 120), 0, 1); a1 = water(a1, .62, 8)
a2 = bokeh(sky((14, 8, 30), (70, 20, 60)), [(255, 120, 60), (255, 60, 140), (255, 200, 120), (90, 120, 255)], 130, 14, 85, 4)
lf = fbm2(11, 5); a3 = bokeh(np.clip(C3(40, 92, 30) * (.45 + 1.3 * lf[..., None]), 0, 1), [(200, 240, 120), (240, 255, 200), (120, 200, 80)], 90, 20, 110, 6)
a4 = bokeh(sky((8, 12, 34), (30, 22, 60)), [(255, 190, 110), (255, 230, 190), (90, 180, 255), (255, 70, 110)], 260, 5, 40, 9, .45, 1.)
au = sum(np.exp(-((X - .5 - .28 * np.sin(Y * 3 + p) - .09 * q[None]) / .055) ** 2) * np.clip(1.15 - Y * 1.5, 0, 1) for p, q in ((0, fbm1(W, 71)), (1.3, fbm1(W, 72)), (2.4, fbm1(W, 73)))); a5 = sky((6, 10, 34), (22, 46, 80)) + au[..., None] * C3(60, 230, 150) * .55 + (N.random((H, W)) > .9992)[..., None] * .8; a5 = ridges(np.clip(a5, 0, 1), [(20, 34, 56), (8, 14, 26)], (.72, .86), (.08, .05), 1)
S = Image.new('RGB', (3 * W, 2 * H)); spec = [(a0, '冬の旅', '白い山と、湯けむり。', 'l'), (a1, '海まで90分', '週末、列車で。', 'l'), (a2, 'SHIBUYA SOUND', '12.31 COUNTDOWN LIVE', 'c'), (a3, '抹茶日和', '石臼びき、ひと口目の香り。', 'c'), (a4, 'NIGHT CITY', '眠らない街の、眠らないラジオ。', 'c'), (a5, 'オーロラ', '星空の写真展　1.10 - 2.28', 'r')]
for i, (a, t1, t2, al) in enumerate(spec):
    g = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)); s = 150; d = ImageDraw.Draw(g)
    while d.textlength(t1, font=F(s)) > W * .62: s -= 4
    x, an = {'l': (70, 'lm'), 'c': (W / 2, 'mm'), 'r': (W - 70, 'rm')}[al]; y = 190 if al != 'c' else 330; sh = Image.new('L', (W, H)); q = ImageDraw.Draw(sh); q.text((x, y), t1, font=F(s), fill=150, anchor=an); q.text((x, y + s * .85), t2, font=F(46), fill=150, anchor=an); g = Image.composite(Image.new('RGB', (W, H)), g, sh.filter(ImageFilter.GaussianBlur(14))); d = ImageDraw.Draw(g)
    d.text((x, y), t1, font=F(s), fill='#fff', anchor=an); d.text((x, y + s * .85), t2, font=F(46), fill='#fff', anchor=an); S.paste(g, (i % 3 * W, i // 3 * H))
S.save(f'{O}/screen.png')
