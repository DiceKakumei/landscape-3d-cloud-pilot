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
    w, h = im.size; g = Image.new('L', (w // 16 + 1, h // 16 + 1)); g.putdata([int(255 * (1 - k - R.random() * k)) for _ in range(g.width * g.height)]); g = g.resize((w, h), Image.BICUBIC); return ImageChops.multiply(im, Image.merge('RGB', (g, g, g)))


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


def grad(w, h, a, b, ang):
    im = Image.new('RGB', (w, h)); p = im.load(); c, s = math.cos(ang), math.sin(ang)
    for y in range(h):
        for x in range(w):
            t = min(1, max(0, (x / w * c + y / h * s))); p[x, y] = tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))
    return im


S = Image.new('RGB', (3 * 1024, 2 * 576))                     # 大型ビジョン 6枚
spec = [((255, 40, 120), (60, 20, 160), 'SHIBUYA', '渋谷で、会おう。'), ((0, 200, 230), (0, 60, 190), '青い冬。', 'WINTER 2026'), ((255, 190, 0), (240, 60, 20), 'NEW BEAT', '音楽は、街で鳴る。'),
        ((20, 160, 110), (180, 240, 90), '抹茶ラテ', 'ほっと、ひと息。'), ((30, 20, 60), (240, 90, 200), 'NIGHT CITY', '眠らない交差点'), ((245, 245, 245), (190, 215, 255), 'しろくま', '冬の動物図鑑')]
for i, (a, b, t1, t2) in enumerate(spec):
    g = grad(1024, 576, a, b, .6); d = ImageDraw.Draw(g, 'RGBA')
    for _ in range(26):
        x, y, r = R.randint(0, 1024), R.randint(0, 576), R.randint(20, 170); c = R.choice([a, b, (255, 255, 255)]); d.ellipse([x - r, y - r, x + r, y + r], fill=(*c, R.randint(25, 80)))
    if i == 5:                                                # しろくまの顔
        for x, y, r, c in [(700, 190, 60, '#fff'), (900, 190, 60, '#fff'), (800, 320, 190, '#fff'), (800, 385, 80, '#eef'), (730, 290, 17, '#223'), (870, 290, 17, '#223'), (800, 350, 28, '#223')]: d.ellipse([x - r, y - r, x + r, y + r], fill=c)
    fg = '#123' if i == 5 else '#fff'; x = 330 if i == 5 else 512
    s = 190
    while d.textlength(t1, font=F(s)) > (560 if i == 5 else 900): s -= 6
    d.text((x, 250), t1, font=F(s), fill=fg, anchor='mm'); d.text((x, 440), t2, font=F(62), fill=fg, anchor='mm')
    S.paste(g, (i % 3 * 1024, i // 3 * 576))
S.save(f'{O}/screen.png')
