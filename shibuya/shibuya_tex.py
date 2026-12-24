"""看板・大型ビジョンの絵を作る(すべて架空。実在の広告・商標は使わない)。 python3 shibuya_tex.py <out_dir>"""
import glob, math, os, random, sys
from PIL import Image, ImageDraw, ImageFont
O = sys.argv[1]; os.makedirs(O, exist_ok=True); R = random.Random(7)
FP = [f for f in glob.glob('/usr/share/fonts/**/NotoSansCJK-B*.ttc', recursive=True)] or ['C:/Windows/Fonts/YuGothB.ttc']
F = lambda s: ImageFont.truetype(FP[0], int(s))
PAL = [('#d7141a', '#fff'), ('#ffd400', '#111'), ('#fff', '#c4001d'), ('#0a53a8', '#fff'), ('#fff', '#0a3d91'), ('#0b8f45', '#fff'), ('#111', '#ffdf4a'), ('#ff7a00', '#fff'), ('#e5007f', '#fff'), ('#fff', '#111'), ('#5b2a86', '#fff'), ('#00a7b5', '#fff')]
WORDS = '居酒屋 カラオケ ラーメン 焼肉 喫茶店 くすり 古本 古着 めがね 美容室 寿司 歯科 英会話 占い 楽器 餃子'.split()
HW = ['カラオケ 24時間', '居酒屋 渋谷横丁', '薬 DRUG STORE', '焼肉ホルモン', 'COFFEE & BAR', '古着 USED', 'ラーメン 大盛無料', 'めがね 即日', 'まんが喫茶', '回転寿司', 'スポーツジム', 'GAME CENTER', '占いの館', '本・雑誌', '餃子とビール', 'コンタクト', '美容クリニック', '学習塾', 'スープカレー', '靴とかばん', 'DINING 8F', 'レコード', '写真館', '花と緑']

im = Image.new('RGB', (16 * 128, 768))                        # 縦の袖看板 16枚
for i, w in enumerate(WORDS):
    bg, fg = PAL[i % len(PAL)]; d = ImageDraw.Draw(im); x = i * 128; d.rectangle([x, 0, x + 127, 767], fill=bg); d.rectangle([x + 5, 5, x + 122, 762], outline=fg, width=4)
    s = min(104, 700 // len(w))
    for k, ch in enumerate(w):
        d.text((x + 64, 384 + (k - (len(w) - 1) / 2) * s * 1.05), {'ー': '｜'}.get(ch, ch), font=F(s * .95), fill=fg, anchor='mm')
im.save(f'{O}/sign_v.png')
im = Image.new('RGB', (4 * 512, 6 * 128))                     # 横の看板 24枚
for i, w in enumerate(HW):
    bg, fg = PAL[(i * 5 + 3) % len(PAL)]; x, y = i % 4 * 512, i // 4 * 128; d = ImageDraw.Draw(im); d.rectangle([x, y, x + 511, y + 127], fill=bg)
    s = 84
    while d.textlength(w, font=F(s)) > 470: s -= 4
    d.text((x + 256, y + 62), w, font=F(s), fill=fg, anchor='mm')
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
