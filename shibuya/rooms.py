"""窓の奥の内装。12業種×3種類の部屋を立体で作り(ひな形)、コピーして並べる。参考にした実在の店は 内装の参考.md。
決まり: 同じ建物の同じ階は、業種・型・照明をそろえる(1階の路面店だけは店ごとに変える)。
部屋の座標: x=壁に沿う向き、y=窓から奥、z=上。原点=窓側・床の左端。単位 m。
明かり: ひな形を作るときに、照明器具の位置から面ごとの明るさ(影・すみの暗さ・照り返し)を計算して焼き込む(Lit)。物の色 o.color = 部屋の照明の色と強さ。
表紙・品書き・商品・画面の絵(店名や商品名はすべて架空)は draw_atlas が1枚の画像に描く。 python3 rooms.py <tex フォルダ> でも作れる"""
import contextlib, json, math, os, random, subprocess, sys
import numpy as np
try: import bpy; import building_kit as bk
except ImportError: bpy = bk = None                                            # 絵を描くときと、面数・はみ出しの検査は Blender なしで動く

HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, 'tex')


# ================================================================ 絵(1枚の画像にまとめる)
def draw_atlas(out):
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    import glob
    R = random.Random(11); S = 4096; cells = []; pal = ['#c8161d', '#f2b600', '#0a4d9c', '#0b7a3e', '#e4007f', '#f47b00', '#6a3a8e', '#0097a7', '#222222', '#f4f1e8', '#8a1f2b', '#3d5a40', '#d9c7a0', '#e8505b', '#4a6fa5', '#b5651d']
    bold = (glob.glob('/usr/share/fonts/**/NotoSansCJK-B*.ttc', recursive=True) + ['C:/Windows/Fonts/YuGothB.ttc'])[0]; serif = (glob.glob('/usr/share/fonts/**/NotoSerifCJK-B*.ttc', recursive=True) + [bold])[0]
    F = lambda s, f=bold: ImageFont.truetype(f, max(6, int(s)))
    ink = lambda c: '#111' if sum(int(c[i:i + 2], 16) * k for i, k in ((1, .3), (3, .59), (5, .11))) > 140 else '#fff'

    def text(d, x, y, t, s, col, maxw=9999, f=bold, anchor='mm'):
        while s > 7 and d.textlength(t, font=F(s, f)) > maxw: s -= 1
        d.text((x, y), t, font=F(s, f), fill=col, anchor=anchor)

    def vtext(d, x, y, t, s, col, f=bold):
        for ch in t: d.text((x, y), {'ー': '｜', '〜': '｜'}.get(ch, ch), font=F(s, f), fill=col, anchor='mm'); y += s * 1.06

    def new(name, w, h, bg='#ffffff'): im = Image.new('RGB', (w, h), bg); cells.append((name, im)); return im, ImageDraw.Draw(im)

    def scene(w, h, k):
        """写真ふうの絵: 空・山・街・人・静物を色の面とぼかしで作る"""
        a, b = R.sample(['#f3c9a5', '#1f3a5f', '#e9ddc7', '#7fa6b8', '#c96f4a', '#2f4f3e', '#d8a24a', '#51344d', '#ddd6cc', '#8fb0a0'], 2); im = Image.new('RGB', (w, h), a); d = ImageDraw.Draw(im)
        A, B = [np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float) for c in (a, b)]; t = np.linspace(0, 1, h)[:, None, None]; im = Image.fromarray(np.broadcast_to(A + (B - A) * t, (h, w, 3)).astype(np.uint8)); d = ImageDraw.Draw(im); c = R.choice(pal)
        if k % 4 == 0:                                                         # 山なみ
            for j in range(4):
                y = h * (.45 + j * .13); p = [(0, h)] + [(x, y + R.uniform(-h, h) * .07) for x in range(0, w + 1, max(8, w // 9))] + [(w, h)]; d.polygon(p, fill=tuple(int(v * (1 - .18 * j)) for v in B))
            d.ellipse([w * .62, h * .13, w * .62 + w * .18, h * .13 + w * .18], fill='#fff4dc')
        elif k % 4 == 1:                                                       # 人物(肩から上)
            sk = R.choice(['#e8bf9f', '#d9a986', '#f0cdb2']); hr = R.choice(['#1c1512', '#3b2418', '#5a3a22']); cx = w * .5; r = w * .17; y = h * .36; d.ellipse([cx - r * 1.35, y - r * 1.55, cx + r * 1.35, y + r * 1.9], fill=hr); d.polygon([(cx - w * .42, h), (cx - w * .30, y + r * 2.1), (cx + w * .30, y + r * 2.1), (cx + w * .42, h)], fill=c); d.rectangle([cx - r * .42, y + r * .8, cx + r * .42, y + r * 2.3], fill=sk); d.ellipse([cx - r, y - r * 1.15, cx + r, y + r * 1.3], fill=sk); d.pieslice([cx - r * 1.12, y - r * 1.5, cx + r * 1.12, y + r * .7], 180, 360, fill=hr); [d.ellipse([cx + q * r * .42 - 2, y - 1, cx + q * r * .42 + 2, y + 4], fill='#221') for q in (-1, 1)]; d.line([cx - r * .22, y + r * .75, cx + r * .22, y + r * .75], fill='#a8433f', width=max(1, w // 90))
        elif k % 4 == 2:                                                       # 静物(器・瓶・果物)
            d.rectangle([0, h * .68, w, h], fill=tuple(int(v * .7) for v in B))
            for j in range(4): x = w * (.18 + .21 * j); q = w * R.uniform(.07, .12); u = h * R.uniform(.12, .32); e = R.choice(pal); d.rounded_rectangle([x - q, h * .74 - u, x + q, h * .74], int(q * .6), fill=e); d.line([x - q * .5, h * .74 - u * .9, x - q * .5, h * .74 - u * .2], fill='#ffffff', width=max(1, w // 80))
        else:                                                                  # 夜の街の光
            for _ in range(70): x, y, q = R.uniform(0, w), R.uniform(h * .3, h), R.uniform(.01, .05) * w; d.ellipse([x - q, y - q, x + q, y + q], fill=R.choice(['#ffd27a', '#ff6b6b', '#7fd1ff', '#ffffff', '#c792ff', c]))
        return im.filter(ImageFilter.GaussianBlur(max(1, w / 160)))

    TI = '街の灯り 静かな朝 海辺の本屋 坂道の記録 夜の地図 十二の窓 冬の台所 旅する珈琲 路地裏の猫 風の設計 遠い汽笛 木の椅子 小さな庭 光の写真 雨の図鑑 数の話 渋谷断章 月と電車 暮らしの工夫 島の時間 言葉の庭 星を測る 鉄の橋 川を歩く'.split()
    for i in range(96):                                                        # 本の背
        c = R.choice(pal + ['#efe9dc', '#ddd5c3', '#e7e7e4', '#f7f3ea', '#c9c2b4', '#39424e', '#5b2333']); im, d = new('spine', 40, 256, c); f = ink(c); vtext(d, 20, 30, TI[i % 24], 24, f, serif if i % 3 else bold)
        if i % 4 == 0: d.rectangle([0, 196, 40, 256], fill=R.choice(pal))
        d.line([4, 186, 36, 186], fill=f); vtext(d, 20, 202, R.choice(['青木', '佐野', '水谷', '北川', '小町']), 15, f); d.line([1, 0, 1, 256], fill='#00000'[:4]); d.rectangle([14, 236, 26, 248], outline=f)
    MG = 'MODE CITY URBAN CAMP CAFE HOUSE TRIP SOUND BIKE FOOD CRAFT PLANTS'.split()
    for i in range(48):                                                        # 表紙(雑誌・本)
        c = R.choice(pal); im, d = new('mag' if i < 24 else 'cover', 144, 192, c)
        if i < 24:
            im.paste(scene(144, 192, i), (0, 0)); t = R.choice(['#fff', '#fff', '#ffe14a', '#e4007f', '#111']); text(d, 72, 26, MG[i % 12], 46, t, 134); [text(d, 8, 80 + j * 26, w, 13, '#fff', 100, anchor='lm') for j, w in enumerate(R.sample(['渋谷の新しい店', '冬の旅', '珈琲と本', '特集 部屋づくり', '服の選びかた', '小さな台所', '週末の山'], 3))]; text(d, 118, 176, f'{R.randint(6, 9)}80円', 11, '#fff')
        else:
            if i % 3 == 0: im.paste(scene(144, 110, i), (0, 82))
            elif i % 3 == 1: d.ellipse([32, 80, 112, 160], fill=R.choice(pal))
            f = ink(c); text(d, 72, 34, TI[i % 24], 30, f, 128, serif); text(d, 72, 62, R.choice(['青木 遥', '佐野 健', '水谷 京', '北川 渚']), 13, f)
    PK = '塩バター こく旨 さくさく 濃厚 のど飴 うるおい 薬用 炭酸 緑茶 チョコ 柿の種 海苔 カレー 焼そば 洗剤 風邪 胃腸 目薬 歯みがき 化粧水 乳液 保湿 入浴剤 せんべい'.split()
    for i in range(96):                                                        # 商品の箱と袋
        g = ('snack', 'drug', 'cosme')[i // 32]; c = R.choice(pal) if g != 'cosme' else R.choice(['#f7d9e0', '#ffffff', '#e8eef4', '#f1e4d3', '#222222', '#d8b7c6', '#cfe3df', '#e4007f']); im, d = new(g, 120, 144, c); f = ink(c); c2 = R.choice(pal); w = R.choice(PK[:13] if g == 'snack' else PK[14:20] if g == 'drug' else PK[19:23])
        if g == 'snack': d.pieslice([-20, 60, 140, 220], 180, 360, fill=c2); [d.ellipse([x, y, x + 34, y + 26], fill=R.choice(['#d99a3c', '#b5651d', '#e8c27a', '#7a3b12'])) for x, y in ((18, 88), (50, 78), (70, 100), (36, 110))]; text(d, 60, 36, w, 40, f, 112); text(d, 60, 64, R.choice(['増量中', '新発売', 'うまい', '大袋']), 14, f)
        elif g == 'drug': d.rectangle([0, 92, 120, 144], fill=c2); d.rectangle([0, 86, 120, 92], fill='#fff'); text(d, 60, 44, w, 42, f, 112); text(d, 60, 116, R.choice(['第2類', '薬用', '医薬部外品', '40錠']), 17, ink(c2)); d.ellipse([88, 6, 114, 32], fill='#ffd400')
        else: d.rectangle([12, 14, 108, 130], outline=f); text(d, 60, 48, R.choice(['LUMI', 'SORA', 'HADA', 'MOIST', 'NOA', 'Petale']), 26, f, 90, serif); text(d, 60, 84, w, 16, f); d.line([36, 104, 84, 104], fill=f)
    for i in range(32):                                                        # 缶・ボトルのラベル
        c = R.choice(pal); im, d = new('can', 64, 112, c); f = ink(c); c2 = R.choice(pal); d.polygon([(0, 60), (64, 36), (64, 74), (0, 98)], fill=c2); vtext(d, 32, 16, R.choice(['緑茶', '麦茶', '珈琲', '水', '炭酸', '麦酒', '果汁', '乳']), 26, f)
    for i in range(16):                                                        # 弁当・おにぎり・惣菜(上から見た絵)
        im, d = new('bento', 128, 88, '#1b1614'); d.rectangle([6, 8, 66, 80], fill='#f5f1e6'); d.ellipse([28, 36, 42, 50], fill='#b3202a'); [d.ellipse([x, y, x + R.randint(16, 30), y + R.randint(12, 22)], fill=R.choice(['#b5651d', '#d99a3c', '#5f8f3a', '#e8c14a', '#8a3b1c', '#e07b54'])) for x in (70, 92) for y in (8, 30, 54)]; d.rectangle([0, 66, 128, 88], fill=R.choice(['#c8161d', '#0b7a3e', '#f2b600'])); text(d, 64, 77, R.choice(['からあげ弁当', '幕の内', '鮭おにぎり', '焼さば', 'のり弁']) + f' {R.randint(3, 6)}98円', 14, '#fff', 122)
    PT = [('珈琲の時間', '自家焙煎 480円から'), ('冬の新作', 'WINTER COLLECTION'), ('夜を歩く', '写真展 1.15-2.28'), ('生ビール', '中ジョッキ 480円'), ('渋谷音楽祭', '全12組 出演'), ('木のある暮らし', '家具と道具の展示'), ('NEW ARRIVAL', '古着 毎週入荷'), ('髪を整える', 'カット 4,400円'), ('SALE', '最大50%OFF'), ('限定味噌', '1日20杯'), ('SCORE', '最新作 稼働中'), ('朝のパン', '7時から焼きたて')]
    for i in range(24):                                                        # ポスター
        a, b = PT[i % 12]; im, d = new('poster', 288, 400); im.paste(scene(288, 400, i + i // 12), (0, 0)); f = R.choice(['#fff', '#fff', '#ffe9b0'])
        if i % 3 == 0: d.rectangle([0, 296, 288, 400], fill=R.choice(pal)); text(d, 144, 332, a, 50, '#fff', 264); text(d, 144, 374, b, 20, '#fff', 260)
        elif i % 3 == 1: vtext(d, 248, 40, a, min(46, 330 // len(a)), f, serif); text(d, 20, 378, b, 18, f, 220, anchor='lm')
        else: text(d, 144, 60, a, 56, f, 268, serif); text(d, 144, 104, b, 19, f, 260); d.rectangle([14, 14, 274, 386], outline=f, width=2)
    for i in range(8):                                                         # 額の絵
        im, d = new('art', 256, 192, '#efe9dd'); 
        if i % 2: im.paste(scene(256, 192, 0 if i % 4 == 1 else 2), (0, 0))
        else: [d.ellipse([x, y, x + q, y + q], fill=R.choice(['#c96f4a', '#2f4f3e', '#d8a24a', '#39424e', '#b9a58a'])) if R.random() < .5 else d.rectangle([x, y, x + q, y + q * .6], fill=R.choice(['#c96f4a', '#2f4f3e', '#d8a24a', '#39424e', '#b9a58a'])) for x, y, q in [(R.uniform(10, 170), R.uniform(10, 110), R.uniform(40, 90)) for _ in range(5)]]
    for t, c in (('雑誌', '#0a4d9c'), ('お弁当', '#c8161d'), ('冷たい飲みもの', '#0097a7'), ('くすり', '#0b7a3e'), ('化粧品', '#e4007f'), ('日用品', '#f47b00'), ('文芸', '#3a2a1e'), ('旅と地図', '#3a2a1e'), ('芸術', '#3a2a1e'), ('新刊', '#8a1f2b'), ('話題の本', '#c8161d'), ('コミック', '#0a4d9c'), ('レジ', '#222222'), ('LADIES', '#222222'), ('MEN', '#222222'), ('お酒', '#8a1f2b'), ('アイス', '#0a4d9c'), ('お菓子', '#c8161d'), ('食券', '#222222')):
        im, d = new('cat', 384, 80, c); text(d, 192, 38, t, 50, '#fff', 350)
    for t, c, g in (('珈琲 すずかけ', '#2a1a12', '#e9d9b8'), ('NORTH LANE COFFEE', '#10241c', '#f4f1e8'), ('KUMO ROASTERS', '#e8e3d8', '#222222'), ('灯書房', '#1d1712', '#e9d9b8'), ('ヒカリ書店', '#0a4d9c', '#ffffff'), ('FIELD & THREAD', '#ececec', '#222222'), ('NOTCH', '#141414', '#d8b26a'), ('古着 マルヨシ', '#7a1f1f', '#ffe9b0'), ('ミチマート', '#0b7a3e', '#ffffff'), ('デイリー24', '#0a4d9c', '#ffd400'), ('ポケマ', '#f47b00', '#ffffff'), ('大衆酒場 まるげん', '#8f1410', '#fff4d8'), ('炉端 しおかぜ', '#1f2a36', '#f4f1e8'), ('立呑 とまり木', '#e9dfc8', '#8f1410'), ('らーめん 一灯', '#a3120e', '#ffffff'), ('中華そば 杉や', '#ece0c6', '#2a1a12'), ('麺 SHIRO', '#f4f4f2', '#222222'), ('くすりの若葉', '#ffd400', '#c8161d'), ('コスメ&ドラッグ ルル', '#e4007f', '#ffffff'), ('GAME パレット', '#1a1040', '#5ff0ff'), ('カプセル広場', '#ffd400', '#e4007f'), ('BAKERY むぎの音', '#ede2cc', '#5a3418'), ('hair Lin', '#eeeae2', '#333333'), ('BARBER 1962', '#1b1b1b', '#e9d9b8'), ('若葉内科クリニック', '#f3f6f4', '#1f7a6a')):
        im, d = new('name', 512, 96, c); text(d, 256, 46, t, 58, g, 480, serif if g != '#ffffff' else bold)                # 店名の板
    SH = [('ブレンド', 480), ('カフェラテ', 560), ('カプチーノ', 560), ('水出し珈琲', 580), ('抹茶ラテ', 620), ('アメリカーノ', 460), ('紅茶', 520), ('チーズケーキ', 580), ('焼きドーナツ', 320), ('トースト', 420), ('プリン', 480), ('クリームソーダ', 680)]
    for k, (bg, f, h) in enumerate((('#1d211e', '#f1eee4', 'COFFEE'), ('#efe9dd', '#2a221b', 'おしながき'), ('#12100e', '#e9c98a', 'DRINKS'), ('#20352c', '#f1eee4', 'TODAY'))):     # 喫茶の品書き
        im, d = new('menu', 448, 320, bg); text(d, 224, 34, h, 34, f, 400, serif); d.line([30, 60, 418, 60], fill=f, width=2)
        for j, (a, p) in enumerate(R.sample(SH, 10)): x = 28 + (j // 5) * 210; y = 90 + (j % 5) * 46; text(d, x, y, a, 21, f, 130, anchor='lm'); text(d, x + 182, y, str(p), 19, f, anchor='rm')
    IZ = '生ビール480 冷奴280 枝豆300 もつ煮480 刺身盛980 焼鳥5本680 ポテサラ380 ハイボール390 レモンサワー390 熱燗450 焼さば580 だし巻380 からあげ480 塩辛320 おでん120 〆の茶漬380 梅酒420 ホッピー450 串カツ120 ねぎま160'.split()
    for i in range(20): im, d = new('tan', 48, 256, R.choice(['#f6efd9', '#f6efd9', '#fff', '#f7e27a', '#f3c9c9'])); n = IZ[i].rstrip('0123456789'); vtext(d, 24, 24, n, min(34, 150 // len(n)), '#1a1512' if i % 4 else '#b3202a', serif); vtext(d, 24, 190, IZ[i][len(n):], 20, '#b3202a')
    for i, t in enumerate(('大衆酒場', '焼鳥', 'おでん', 'もつ焼')): im, d = new('lantern', 128, 192, '#b81a12'); [d.line([0, y, 128, y], fill='#8f120c', width=2) for y in range(6, 192, 12)]; vtext(d, 64, 96 - (len(t) - 1) * 21, t, 42, '#120a08', serif)
    for t, c in (('酒', '#1f2a4a'), ('炉端', '#e9dfc8'), ('立呑', '#8f1410'), ('中華そば', '#a3120e'), ('麺', '#f4f1e8'), ('湯気', '#2a1a12')):
        im, d = new('noren', 512, 176, c); g = ink(c); [d.line([x, 24, x, 176], fill='#00000030'[:7], width=4) for x in (128, 256, 384)]; [text(d, 256 + (j - (len(t) - 1) / 2) * (128 if len(t) > 2 else 200), 96, ch, 104, g, f=serif) for j, ch in enumerate(t)]
    for i in range(10):                                                        # パソコンの画面
        dark = i % 3 == 1; im, d = new('scr', 256, 160, '#1d2430' if dark else '#eef1f4'); d.rectangle([0, 0, 256, 12], fill='#2f3b4c' if dark else '#2b579a' if i % 2 else '#217346')
        if dark: [d.line([18 + R.randint(0, 4) * 8, y, 40 + R.randint(20, 150), y], fill=R.choice(['#7fd1ff', '#c3e88d', '#f78c6c', '#aab4c4']), width=3) for y in range(20, 154, 7)]; d.rectangle([200, 12, 256, 160], fill='#161b24')
        elif i % 3 == 0:
            [d.line([0, y, 256, y], fill='#c9d0d6') for y in range(20, 160, 9)]; [d.line([x, 12, x, 160], fill='#c9d0d6') for x in range(0, 256, 32)]; [d.line([x + 4, y + 5, x + R.randint(10, 26), y + 5], fill='#555', width=2) for x in range(0, 256, 32) for y in range(20, 150, 9)]
        else: d.rectangle([10, 22, 120, 90], fill='#fff'); [d.rectangle([18 + k * 20, 86 - q, 32 + k * 20, 86], fill=R.choice(pal)) for k, q in enumerate(R.sample(range(14, 60), 5))]; d.pieslice([140, 24, 206, 90], 0, 230, fill='#4a6fa5'); d.pieslice([140, 24, 206, 90], 230, 360, fill='#f2b600'); [d.line([12, y, 60 + R.randint(40, 180), y], fill='#777', width=3) for y in range(102, 154, 10)]
    for i, t in enumerate(('きょうの天気', '街の話題', '旅の朝ごはん')): im, d = new('tv', 256, 144); im.paste(scene(256, 144, (0, 2, 1)[i]), (0, 0)); d.rectangle([0, 108, 256, 138], fill='#f4f4f2'); d.rectangle([0, 108, 10, 138], fill='#c8161d'); text(d, 132, 122, t, 22, '#222', 230); text(d, 28, 14, '7:4%d' % i, 16, '#fff', f=bold)
    for i in range(8):                                                         # ゲーム・テレビの画面
        im, d = new('game', 256, 192, '#0a0a24'); im.paste(scene(256, 192, 3 if i % 2 else 0).filter(ImageFilter.GaussianBlur(1)), (0, 0)); [d.rectangle([x, y, x + 14, y + 14], fill=R.choice(['#5ff0ff', '#ff4fa0', '#ffe14a', '#7bff6b'])) for x, y in [(R.randrange(8, 240, 16), R.randrange(60, 180, 16)) for _ in range(26)]]; d.rectangle([0, 0, 256, 24], fill='#000'); text(d, 60, 12, f'SCORE {R.randint(1000, 99999)}', 16, '#ffe14a'); text(d, 206, 12, 'STAGE ' + str(R.randint(1, 9)), 14, '#fff')
    for t, c in (('とれるまで あと1回', '#e4007f'), ('ぬいぐるみ 入荷', '#0097a7'), ('1PLAY 100円', '#f2b600'), ('RHYTHM ZONE', '#6a3a8e'), ('カプセルトイ 400円', '#0a4d9c'), ('新台', '#c8161d')): im, d = new('marq', 384, 96, c); d.rectangle([5, 5, 379, 91], outline='#fff', width=4); text(d, 192, 46, t, 48, '#fff', 350)
    for i in range(24):                                                        # 値段の札
        c = ('#fff', '#ffe14a', '#c8161d')[i % 3]; im, d = new('pop', 112, 80, c); f = '#c8161d' if i % 3 < 2 else '#ffe14a'; text(d, 56, 18, R.choice(['お買得', '新商品', 'おすすめ', '人気', '20%引', '本日限り']), 20, '#222' if i % 3 < 2 else '#fff', 104); text(d, 56, 52, f'{R.choice([98, 128, 158, 198, 298, 398, 498, 980])}円', 36, f, 104)
    for i in range(3):                                                         # 棚の前の値札の帯
        im, d = new('rail', 1024, 32, ('#f4f4f2', '#ffe14a', '#e8eef4')[i]); [(d.rectangle([x, 3, x + 44, 29], fill='#fff', outline='#999'), text(d, x + 22, 16, str(R.choice([98, 108, 128, 158, 198, 248, 298])), 19, R.choice(['#c8161d', '#111']))) for x in range(6, 1010, R.choice([64, 80]))]
    for i in range(3):                                                         # 色ガラス
        im, d = new('glassart', 192, 320, '#1a120c'); g = ['#c8161d', '#e8b83a', '#2f7a4a', '#2b5aa0', '#e8dcb0', '#d9772f', '#7fb4a0']
        for y in range(4, 316, 26):
            x = 4 + (y // 26 % 2) * -14
            while x < 188: q = R.randint(20, 40); d.rectangle([max(4, x), y, min(188, x + q - 3), y + 23], fill=R.choice(g[2:] if i else g)); x += q
        for r_, c in ((58, '#1a120c'), (54, '#e8b83a'), (40, '#1a120c'), (37, '#c8161d'), (18, '#1a120c'), (15, '#e8dcb0')): d.ellipse([96 - r_, 140 - r_, 96 + r_, 140 + r_], fill=c)
    im, d = new('exit', 192, 96, '#0b9a4e'); d.rectangle([96, 0, 192, 96], fill='#f4fff8'); d.rectangle([116, 14, 164, 96], fill='#0b9a4e'); d.ellipse([30, 10, 46, 26], fill='#fff'); d.line([38, 28, 44, 56, 60, 84], fill='#fff', width=9); d.line([44, 56, 24, 80], fill='#fff', width=9); d.line([20, 44, 40, 34, 64, 46], fill='#fff', width=7)
    im, d = new('clock', 96, 96, '#f4f2ec'); d.ellipse([2, 2, 94, 94], outline='#222', width=5); [d.line([48 + 34 * math.cos(a), 48 + 34 * math.sin(a), 48 + 40 * math.cos(a), 48 + 40 * math.sin(a)], fill='#222', width=3) for a in np.arange(12) * math.tau / 12]; d.line([48, 48, 48, 20], fill='#111', width=4); d.line([48, 48, 68, 56], fill='#111', width=5)
    im, d = new('white', 512, 256, '#f3f5f4'); [d.line([20 + R.randint(0, 40), y, 140 + R.randint(0, 80), y], fill=R.choice(['#1c3a7a', '#222', '#b3202a']), width=3) for y in range(30, 230, 20)]; [d.rectangle([270 + (k % 3) * 72, 30 + (k // 3) * 60, 326 + (k % 3) * 72, 74 + (k // 3) * 60], fill=R.choice(['#ffe97a', '#ffb3c7', '#b8e6ff', '#c9f0b0'])) for k in range(9)]; d.line([236, 40, 236, 220], fill='#1c3a7a', width=3); text(d, 400, 230, '今週の予定', 24, '#1c3a7a')
    im, d = new('ticket', 256, 384, '#d9d9d6'); d.rectangle([0, 0, 256, 60], fill='#a3120e'); text(d, 128, 30, '食券', 44, '#fff'); [(d.rectangle([12 + (k % 4) * 60, 74 + (k // 4) * 44, 64 + (k % 4) * 60, 110 + (k // 4) * 44], fill=R.choice(['#ffe14a', '#fff', '#ffb3a0', '#b8e6ff'])), text(d, 38 + (k % 4) * 60, 92 + (k // 4) * 44, R.choice(['醤油', '味噌', '塩', '餃子', '大盛', '味玉', '麦酒']), 18, '#111')) for k in range(20)]; d.rectangle([20, 306, 236, 370], fill='#55585a'); d.rectangle([150, 320, 220, 334], fill='#111')
    im, d = new('keys', 256, 88, '#1c1d20'); [d.rounded_rectangle([5 + k * 16.6, 6 + j * 16, 18 + k * 16.6, 19 + j * 16], 2, fill='#33353a') for k in range(15) for j in range(5)]
    im, d = new('rug', 384, 256, '#5a1a1a'); [d.rectangle([k, k, 384 - k, 256 - k], outline=c, width=5) for k, c in ((6, '#d8b26a'), (18, '#1f2a4a'), (32, '#d8b26a'), (52, '#8a3b1c'))]; [d.polygon([(x, 128 - 34), (x + 26, 128), (x, 128 + 34), (x - 26, 128)], fill=c) for x, c in ((110, '#d8b26a'), (192, '#1f2a4a'), (274, '#d8b26a'))]
    for i in range(8): im, d = new('chest', 96, 96, '#808080'); c = R.choice(pal); text(d, 48, 30, R.choice(['TOKYO', 'ROCK', 'VARSITY', '1987', 'WOLF', 'SURF']), 30, c, 92); (d.ellipse if i % 2 else d.rectangle)([24, 46, 72, 90], fill=c)
    # 高さの順に詰める
    at = Image.new('RGB', (S, S), '#888'); x = y = rowh = 0; meta = {}
    for name, im in sorted(cells, key=lambda c: (-c[1].height, c[0])):
        w, h = im.size
        if x + w + 4 > S: x = 0; y += rowh; rowh = 0
        at.paste(im.resize((w + 4, h + 4)), (x, y)); at.paste(im, (x + 2, y + 2)); a = (np.asarray(im, float) / 255) ** 2.2; meta.setdefault(name, []).append([(x + 3) / S, 1 - (y + h + 1) / S, (x + w + 1) / S, 1 - (y + 3) / S, *[round(float(v), 4) for v in np.median(a.reshape(-1, 3), 0)]]); x += w + 4; rowh = max(rowh, h + 4)
    assert y + rowh <= S, '絵が1枚に入りきらない'
    os.makedirs(out, exist_ok=True); at.save(os.path.join(out, 'rooms_atlas.png')); json.dump(meta, open(os.path.join(out, 'rooms_atlas.json'), 'w')); print('SHIBUYA 内装の絵', len(cells), '枚 高さ', y + rowh, flush=True)


ATLAS = {}; PARTS = {}


def atlas():
    """絵の一覧。まだ無ければ、Blender の外の python3(Pillow 入り)で描く"""
    if not ATLAS:
        f = os.path.join(TEX, 'rooms_atlas.json')
        if not os.path.exists(f): subprocess.run(['python3', os.path.abspath(__file__), TEX], check=True)
        ATLAS.update(json.load(open(f)))
    return ATLAS


# ================================================================ 部品
D = 5.5                                                                       # 部屋の奥行き
WALLS = []; TEMPL = {}
WIDTH = dict(office=6., hotel=3.4, gap=5.5)                                            # 1部屋の幅。ほかは店の間口 7.2
FLOORS = (3.4, 4.7)                                                           # ひな形を作る階高。ほかの階高は上下に伸び縮みさせる
MATS = ['paint', 'wood', 'plank', 'tile', 'brick', 'conc', 'cloth', 'metal', 'gloss', 'glass', 'mirror', 'print']      # 材質。階高と同じく、数を抑えるため全部の部屋で共有する
lin = lambda h: tuple(round((int(h[i:i + 2], 16) / 255) ** 2.2, 4) for i in (1, 3, 5))
OAK, PINE, WALNUT, EBONY, BIRCH = lin('#a97b4c'), lin('#c79c66'), lin('#6b4529'), lin('#33221a'), lin('#d3b488')
WHITE, CREAM, BLACK, CHAR, GREY, LGREY = lin('#d9d8d3'), lin('#d6c9b0'), lin('#1c1c1e'), lin('#38393c'), lin('#85888a'), lin('#b9bbba')
STEEL, BRASS, COPPER, IRON = lin('#b9bcbe'), lin('#b08a4a'), lin('#b06a45'), lin('#4a4b4e')
RED, NAVY, GREEN, MUSTARD, TEAL, BRICK = lin('#a3201c'), lin('#26334d'), lin('#2f4a3a'), lin('#c08a2c'), lin('#2f6a6c'), lin('#8d5038')
WEAR = [lin(c) for c in ('#1f2023', '#dcd6ca', '#8a6b4c', '#2a3750', '#77777a', '#b9a88c', '#4d573c', '#8e3230', '#5b7590', '#c99a4b', '#3c2f2c', '#c9c9c9', '#6d2f45', '#2f5a55')]
WARM, SOFT, COOL = (1., .90, .75), (1., .96, .89), (.93, .97, 1.)
UP = np.array([0., 0., 1.])


class Room:
    def __init__(s, W, H, seed, corner=False):
        s.corner, s.mute = corner, False; s.W, s.H, s.r = W, H, random.Random(seed); s.T = (0., 0., 0., 1., 0.); s.amb = .30; s.key = .20; s.hc = H - .5
        s.V, s.F, s.C, s.M, s.U, s.G, s.SM, s.CS, s.SP, s.SN, s.L, s.OP = [], [], [], [], [], [], [], [], [], [], [], []

    # ---- 座標
    @contextlib.contextmanager
    def at(s, x, y, a=0., z=0.):
        """x,y を原点に、角度 a だけ回して部品を置く"""
        o = s.T; c, n = math.cos(a), math.sin(a); s.T = (o[0] + o[3] * x - o[4] * y, o[1] + o[4] * x + o[3] * y, o[2] + z, o[3] * c - o[4] * n, o[4] * c + o[3] * n)
        try: yield
        finally: s.T = o

    @contextlib.contextmanager
    def wall(s, k):
        """壁を正面に見た座標にする。x=壁沿い(右が+)、y=0 が壁の面で手前が −"""
        m = s.mute; s.mute = m or (s.corner and k == 'R')                       # 角の部屋は右どなりもガラス。右の壁につくものは作らない
        try:
            with s.at(0, D - .07) if k == 'B' else s.at(.05, 0, math.pi / 2) if k == 'L' else s.at(s.W - .05, D, -math.pi / 2): yield
        finally: s.mute = m

    def p(s, q): x, y, z, c, n = s.T; return (x + c * q[0] - n * q[1], y + n * q[0] + c * q[1], z + q[2])

    def dirn(s, q): _, _, _, c, n = s.T; return (c * q[0] - n * q[1], n * q[0] + c * q[1], q[2])

    # ---- 面
    def add(s, P, faces, col, m='paint', uv=None, nrm=None, glow=0., flat=None):
        """P=点。nrm があれば丸い面(点ごとに明るさを計算)、なければ面の中心で計算"""
        if s.mute: return
        n = len(s.V); k = len(s.SP); P = [s.p(q) for q in P]; s.V += P; mi = MATS.index(m); o = glow == 0 and m not in ('glass',)
        if nrm is not None: s.SP += P; s.SN += [s.dirn(q) for q in nrm]
        for i, f in enumerate(faces):
            s.F.append(tuple(n + j for j in f)); s.C.append(col); s.M.append(mi); s.G.append(glow); s.OP.append(o); s.SM.append(nrm is not None and flat is None); s.U += uv[i] if uv else [(0., 0.)] * len(f)
            if nrm is not None: s.CS += [k + j for j in f]
            else:
                a, b, c, d = P[f[0]], P[f[1]], P[f[2]], P[f[-1]]; u = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); v = (d[0] - a[0], d[1] - a[1], d[2] - a[2])
                if abs(u[0]) + abs(u[1]) + abs(u[2]) < 1e-7: u = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
                w = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]); l = math.sqrt(w[0] ** 2 + w[1] ** 2 + w[2] ** 2) or 1.; q = len(f); s.CS += [len(s.SP)] * q; s.SP.append(tuple(sum(P[j][t] for j in f) / q for t in range(3))); s.SN.append((w[0] / l, w[1] / l, w[2] / l))

    def q(s, A, B, C_, D_, col, m='paint', us=(1., 1.), cell=.5, glow=0., uvr=None):
        """四角の面(左下・右下・右上・左上)。大きい面は細かく割って、明かりのむらを出す。us=模様の1目の大きさ(m)、uvr=絵の範囲"""
        A, B, C_, D_ = (np.array(v, float) for v in (A, B, C_, D_)); lu, lv = math.dist(A, B), math.dist(A, D_); nu, nv = (max(1, math.ceil(l / cell - .25)) for l in (lu, lv)); swap = m == 'wood' and lv > lu; ou, ov = (s.r.random() * 40, s.r.random() * 40) if m in ('wood', 'cloth', 'conc') else (0., 0.)
        def U(i, j):
            if uvr: return (uvr[0] + (uvr[2] - uvr[0]) * i / nu, uvr[1] + (uvr[3] - uvr[1]) * j / nv)
            a, b = lu * i / nu, lv * j / nv; return ((b if swap else a) / us[0] + ou, (a if swap else b) / us[1] + ov)
        if nu == nv == 1: s.add([A, B, C_, D_], [(0, 1, 2, 3)], col, m, [[U(0, 0), U(1, 0), U(1, 1), U(0, 1)]], glow=glow); return
        P = [tuple((A * (1 - i / nu) + B * (i / nu)) * (1 - j / nv) + (D_ * (1 - i / nu) + C_ * (i / nu)) * (j / nv)) for j in range(nv + 1) for i in range(nu + 1)]; n = np.cross(B - A, D_ - A); n = tuple(n / (np.linalg.norm(n) or 1)); w = nu + 1
        s.add(P, [(j * w + i, j * w + i + 1, j * w + w + i + 1, j * w + w + i) for j in range(nv) for i in range(nu)], col, m, [[U(i, j), U(i + 1, j), U(i + 1, j + 1), U(i, j + 1)] for j in range(nv) for i in range(nu)], [n] * len(P), glow, True)

    def box(s, x, y, z, w, d, h, col, m='paint', e=.008, skip='', us=(1., 1.), glow=0., front=None, top=None):
        """x,y=中心、z=底。辺は e だけ面を取る。skip: b底 k奥 f前 l左 r右 t上。front/top=(色,材質) か絵の名前"""
        a, b = w / 2, d / 2; e = min(e, w * .3, d * .3, h * .3) if min(w, d, h) > .035 else 0.; x0, x1, y0, y1, z1 = x - a, x + a, y - b, y + b, z + h; k = dict(us=us, glow=glow)
        def face(A, B, C_, D_, sp):
            if sp is None: s.q(A, B, C_, D_, col, m, **k)
            elif isinstance(sp, str): s.q(A, B, C_, D_, (1, 1, 1), 'print', uvr=s.cell(sp), glow=glow)
            else: s.q(A, B, C_, D_, sp[0], sp[1], us=us)
        if 'f' not in skip: face((x0 + e, y0, z), (x1 - e, y0, z), (x1 - e, y0, z1 - e), (x0 + e, y0, z1 - e), front)
        if 'k' not in skip: s.q((x1 - e, y1, z), (x0 + e, y1, z), (x0 + e, y1, z1 - e), (x1 - e, y1, z1 - e), col, m, **k)
        if 'l' not in skip: s.q((x0, y1 - e, z), (x0, y0 + e, z), (x0, y0 + e, z1 - e), (x0, y1 - e, z1 - e), col, m, **k)
        if 'r' not in skip: s.q((x1, y0 + e, z), (x1, y1 - e, z), (x1, y1 - e, z1 - e), (x1, y0 + e, z1 - e), col, m, **k)
        if 't' not in skip: face((x0 + e, y0 + e, z1), (x1 - e, y0 + e, z1), (x1 - e, y1 - e, z1), (x0 + e, y1 - e, z1), top)
        if 'b' not in skip and z > .3: s.q((x0, y1, z), (x1, y1, z), (x1, y0, z), (x0, y0, z), col, m, **k)
        if e and not glow:
            t = z1 - e; P = [(x0 + e, y0, z), (x0, y0 + e, z), (x1, y0 + e, z), (x1 - e, y0, z), (x0 + e, y0, t), (x0, y0 + e, t), (x1, y0 + e, t), (x1 - e, y0, t), (x0 + e, y0 + e, z1), (x1 - e, y0 + e, z1), (x0, y1 - e, t), (x1, y1 - e, t), (x0 + e, y1 - e, z1), (x1 - e, y1 - e, z1)]
            s.add(P, [(1, 0, 4, 5), (3, 2, 6, 7), (4, 7, 9, 8), (5, 8, 12, 10), (6, 11, 13, 9), (5, 4, 8), (7, 6, 9)], col, m if m != 'print' else 'paint')

    def turn(s, x, y, z, prof, col, m='gloss', n=10, cap=True, glow=0., oval=1., uvr=None, wob=0.):
        """回転体。prof=[(半径, 高さ)...] 下から上"""
        P, N, k = [], [], len(prof); cs = [(math.cos(i / n * math.tau), math.sin(i / n * math.tau)) for i in range(n + (1 if uvr else 0))]; c = len(cs)
        for j, (r, h) in enumerate(prof):
            a, b = prof[max(j - 1, 0)], prof[min(j + 1, k - 1)]; dr, dh = b[0] - a[0], b[1] - a[1]; l = math.hypot(dr, dh) or 1.
            for i, (u, v) in enumerate(cs): t = r * (1 + wob * math.sin(i * 2.4 + j * .5)); P.append((x + t * u, y + t * v * oval, z + h)); N.append((u * dh / l, v * dh / l, -dr / l))
        ix = lambda i: i if uvr else i % n; F_ = [(j * c + ix(i), j * c + ix(i + 1), j * c + c + ix(i + 1), j * c + c + ix(i)) for j in range(k - 1) for i in range(n)]
        uv = [[(uvr[0] + (uvr[2] - uvr[0]) * a / n * 2 % 1.0001, uvr[1] + (uvr[3] - uvr[1]) * b / (k - 1)) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))] for j in range(k - 1) for i in range(n)] if uvr else [[(i / n * 4, j), (i / n * 4 + .3, j), (i / n * 4 + .3, j + 1), (i / n * 4, j + 1)] for j in range(k - 1) for i in range(n)]
        if uvr: uv = [[(uvr[0] + (uvr[2] - uvr[0]) * ((i % (n // 2)) + d) / (n // 2), uvr[1] + (uvr[3] - uvr[1]) * (j + e) / (k - 1)) for d, e in ((0, 0), (1, 0), (1, 1), (0, 1))] for j in range(k - 1) for i in range(n)]
        s.add(P, F_, col, m, uv, N, glow)
        if cap and prof[-1][0] > .004: s.add(P[(k - 1) * c:(k - 1) * c + n], [tuple(range(n))], col, m if m != 'print' else 'paint', None, None, glow)

    def cyl(s, x, y, z, r, h, col, m='paint', r2=None, n=10, glow=0., cap=True): s.turn(x, y, z, [(r, 0), (r if r2 is None else r2, h)], col, m, n, cap, glow)

    def tube(s, pts, r, col, m='metal', n=6, glow=0.):
        """折れ線にそった丸棒"""
        P, N = [], []; pts = [np.array(q, float) for q in pts]
        for i, q in enumerate(pts):
            t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; t = t / (np.linalg.norm(t) or 1); u = np.cross(t, UP if abs(t[2]) < .9 else (1., 0, 0)); u /= np.linalg.norm(u); v = np.cross(t, u)
            for k in range(n): a = k / n * math.tau; w = u * math.cos(a) + v * math.sin(a); P.append(tuple(q + w * r)); N.append(tuple(w))
        s.add(P, [(j * n + i, j * n + (i + 1) % n, j * n + n + (i + 1) % n, j * n + n + i) for j in range(len(pts) - 1) for i in range(n)], col, m, None, N, glow)

    def loft(s, rings, col, m='cloth', n=12, cap=True):
        """だ円の輪を重ねた形。rings=[(x,y,z,rx,ry)...]"""
        P, N = [], []; k = len(rings)
        for j, (x, y, z, a, b) in enumerate(rings):
            q, w = rings[max(j - 1, 0)], rings[min(j + 1, k - 1)]; dz = w[2] - q[2] or 1e-3; sl = -((w[3] - q[3]) + (w[4] - q[4])) / 2 / dz
            for i in range(n): u, v = math.cos(i / n * math.tau), math.sin(i / n * math.tau); P.append((x + a * u, y + b * v, z)); l = math.sqrt(1 + sl * sl); N.append((u / l, v / l, sl / l))
        s.add(P, [(j * n + i, j * n + (i + 1) % n, j * n + n + (i + 1) % n, j * n + n + i) for j in range(k - 1) for i in range(n)], col, m, [[(i / n, j * .2), (i / n + .08, j * .2), (i / n + .08, j * .2 + .2), (i / n, j * .2 + .2)] for j in range(k - 1) for i in range(n)], N)
        if cap: s.add(P[-n:], [tuple(range(n))], col, m)

    def blob(s, x, y, z, a, b, h, col, m='paint', n=8): s.turn(x, y, z, [(a * .72, 0), (a, h * .35), (a * .86, h * .75), (a * .35, h)], col, m, n, True, 0., b / a)

    # ---- 絵
    def cell(s, name):
        """'pop' なら無作為、'pop:3' なら3番"""
        g, _, i = name.partition(':'); c = atlas()[g]; return (c[int(i) % len(c)] if i else s.r.choice(c))

    def card(s, x, y, z, w, h, name, frame=None, glow=0., lean=0., t=.018):
        """手前(−y)を向いた板に絵を貼る。x=中心、z=下端"""
        c = s.cell(name)
        if frame is not None: s.box(x, y + t / 2 + .002, z - .02, w + .04, t, h + .04, frame, 'wood' if frame in (OAK, PINE, WALNUT, EBONY, BIRCH) else 'paint', skip='k')
        s.q((x - w / 2, y - .003, z), (x + w / 2, y - .003, z), (x + w / 2, y - .003 + lean, z + h), (x - w / 2, y - .003 + lean, z + h), (1, 1, 1), 'print', cell=.9, uvr=c, glow=glow)
        if frame is None and name.startswith('poster') and not lean: [s.box(x + i * (w / 2 - .025), y - .006, z + (h - .025 if j else .025) - .005, .010, .006, .010, (BRASS, STEEL)[j], 'metal', e=0) for i in (-1, 1) for j in (0, 1)]          # 画びょう

    def flatcard(s, x, y, z, w, d, name): s.q((x - w / 2, y - d / 2, z), (x + w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z), (x - w / 2, y + d / 2, z), (1, 1, 1), 'print', uvr=s.cell(name), cell=.6)

    # ---- 明かり
    def lite(s, x, y, z, p=1., aim=None, cone=0., col=(1., 1., 1.)):
        """点の明かり。aim=向き、cone=広がりの半角(度)。0 なら全方向"""
        if s.mute: return
        q = s.p((x, y, z)); a = s.dirn(aim) if aim else (0., 0., 0.); l = math.sqrt(sum(v * v for v in a)) or 1.; s.L.append((q, tuple(v / l for v in a), math.cos(math.radians(cone)) if cone else -2., p, col))

    def down(s, x, y, p=1., r=.05, col=(1, 1, 1)):
        """埋め込みのダウンライト"""
        z = s.hc; s.turn(x, y, z - .012, [(r + .022, 0), (r + .022, .012)], WHITE, 'paint', 12, False); s.add([(x + (r + .02) * math.cos(i * math.tau / 12), y - (r + .02) * math.sin(i * math.tau / 12), z - .011) for i in range(12)], [tuple(range(12))], WHITE); s.add([(x + r * math.cos(i * math.tau / 12), y - r * math.sin(i * math.tau / 12), z - .014) for i in range(12)], [tuple(range(12))], col, glow=2.4); s.lite(x, y, z - .03, p, (0, 0, -1), 55, col)

    def track(s, x0, x1, y, aims, p=1., col=BLACK, tint=(1, 1, 1), z=None, cone=30):
        """ライティングレールとスポット。aims=[(レール上の x, 当てる点)...]"""
        z = z or s.hc; s.box((x0 + x1) / 2, y, z - .035, x1 - x0, .035, .035, col, 'paint', e=0)
        for x, t in aims:
            q = np.array([x, y, z - .16]); d = np.array(t, float) - q; d /= np.linalg.norm(d); s.cyl(x, y, z - .13, .012, .10, col, n=6); a, b = q - d * .06, q + d * .08; s.tube([a, b], .035, col, 'paint', 8); s.tube([a - d * .012, a], .025, col, 'paint', 8); [s.tube([a - d * (.018 + .010 * k), a - d * (.022 + .010 * k)], .032, col, 'paint', 8) for k in range(3)]; s.tube([q - UP * -.055, q], .008, col, 'paint', 5); s.box(x, y, z - .055, .10, .034, .022, col, e=0)
            u = np.cross(d, UP); u /= (np.linalg.norm(u) or 1); v = np.cross(d, u); f = b + d * .001; s.add([tuple(f + (u * math.cos(k * math.tau / 8) + v * math.sin(k * math.tau / 8)) * .030) for k in range(8)], [tuple(range(8))], tint, glow=2.6); s.lite(*(q + d * .12), p, tuple(d), cone, tint)

    def panel(s, x, y, w, d, p=1., z=None, col=(1, 1, 1), frame=WHITE, g=1.9):
        """天井の照明パネル(枠つき)"""
        z = z or s.hc; a, b = w / 2, d / 2; s.box(x, y, z - .022, w + .05, d + .05, .02, frame, skip='t'); s.q((x - a, y + b, z - .024), (x + a, y + b, z - .024), (x + a, y - b, z - .024), (x - a, y - b, z - .024), col, cell=9, glow=g)
        n = max(1, round(w / .7)); [s.lite(x - a + (i + .5) * w / n, y, z - .06, p / n, (0, 0, -1), 88, col) for i in range(n)]

    def strip(s, x0, x1, y, z, p=.12, col=(1, .9, .72), aim=(0, -.35, -1), g=1.7):
        """棚下灯(細い光の線)"""
        s.box((x0 + x1) / 2, y, z - .012, x1 - x0, .018, .012, col, glow=g, skip='k'); n = max(1, round((x1 - x0) / .8)); [s.lite(x0 + (i + .5) * (x1 - x0) / n, y - .03, z - .03, p, aim, 80, col) for i in range(n)]

    def pend(s, x, y, z, kind='cone', col=BLACK, p=.5, r=.15, tint=WARM):
        """つり下げ灯。z=笠の下端"""
        s.cyl(x, y, s.hc - .03, .045, .03, col, n=8); top = z + (r * 1.1 if kind != 'bulb' else .12); s.cyl(x, y, top, .004, s.hc - top - .02, BLACK, n=4, cap=False)
        s.cyl(x, y, top - .012, .020, .05, BRASS if col != BLACK else BLACK, 'metal', n=8)
        if kind == 'cone': s.turn(x, y, z, [(r, 0), (r * .96, r * .16), (r * .42, r * .72), (r * .16, r * .85), (r * .16, r * 1.1)], col, 'gloss', 14); s.turn(x, y, z + .004, [(r * .95, 0), (r * .4, r * .6)], WHITE, 'paint', 14, False)
        elif kind == 'globe': s.turn(x, y, z, [(r * .3, 0), (r * .8, r * .25), (r, r * .8), (r * .95, r * 1.15), (r * .8, r * 1.4), (r * .3, r * 1.7)], tint, 'paint', 20, True, 1.2); s.lite(x, y, z - .05, p, col=tint); return
        elif kind == 'drum': s.turn(x, y, z, [(r, 0), (r, r * .9)], col, 'cloth', 16, True, .55); s.lite(x, y, z - .05, p, col=tint); return
        elif kind == 'tiffany': s.turn(x, y, z, [(r, 0), (r * .92, r * .3), (r * .6, r * .7), (r * .15, r * .95)], (1, 1, 1), 'print', 16, True, .8, uvr=s.cell('glassart:1')); s.lite(x, y, z - .05, p, col=tint); return
        s.turn(x, y, z - .03, [(.012, 0), (.026, .010), (.033, .030), (.028, .058), (.014, .09)], tint, 'paint', 12, True, 2.4); s.lite(x, y, z - .06, p, (0, 0, -1), 86 if kind == 'cone' else 0, tint)

    # ---- 部屋の外側
    def shell(s, floor, back, side, ceil, hc=None, base=None, part=True, slab=CHAR):
        """床・奥の壁・横の壁・天井。それぞれ (色, 材質, 目の大きさ)"""
        W, H = s.W, s.H; s.part = part; s.floor, s.ceil = floor, ceil; s.hc = hc = hc or min(H - .42, 3.35); f = lambda t: dict(col=t[0], m=t[1], us=t[2] if len(t) > 2 else (1, 1))
        s.q((0, 0, .06), (W, 0, .06), (W, D, .06), (0, D, .06), **f(floor), cell=.36); s.q((0, 0, 0), (W, 0, 0), (W, 0, .06), (0, 0, .06), IRON, 'metal', cell=9); s.q((0, D - .07, .06), (W, D - .07, .06), (W, D - .07, hc), (0, D - .07, hc), **f(back), cell=.36); s.q((0, D, hc), (W, D, hc), (W, 0, hc), (0, 0, hc), **f(ceil), cell=.5)
        s.q((0, .02, hc - .01), (W, .02, hc - .01), (W, .02, H), (0, .02, H), slab, cell=9); s.q((0, D, H - .002), (W, D, H - .002), (W, 0, H - .002), (0, 0, H - .002), slab, cell=9); s.q((0, D, 0), (W, D, 0), (W, D, H), (0, D, H), slab, cell=9)
        if part: s.q((.05, 0, .06), (.05, D, .06), (.05, D, hc), (.05, 0, hc), **f(side), cell=.36); s.corner or s.q((W - .05, D, .06), (W - .05, 0, .06), (W - .05, 0, hc), (W - .05, D, hc), **f(side), cell=.36); [s.q((x, 0, .0), (x + .05, 0, 0), (x + .05, 0, H), (x, 0, H), slab, cell=9) for x in (0, W - .05)[:2 - s.corner]]
        if s.corner: s.q((W, 0, hc - .01), (W, D, hc - .01), (W, D, H), (W, 0, H), slab, cell=9); s.q((W, 0, 0), (W, D, 0), (W, D, .06), (W, 0, .06), IRON, 'metal', cell=9)
        if base:
            with s.wall('B'): s.box(W / 2, -.008, .06, W, .016, .09, base, skip='klr')
            if part:
                for k in 'LR':
                    with s.wall(k): s.box(D / 2, -.008, .06, D, .016, .09, base, skip='klr')

    def skeleton(s, pipe=STEEL, tray=True, duct=2.1):
        """天井を張らない店の、むき出しのダクト・配線ラック・配管"""
        z = s.hc
        if duct:
            r = .16; y = duct; s.tube([(.06, y, z - .28), (s.W - .06, y, z - .28)], r, pipe, 'metal', 14); [s.turn_x(x, y, z - .28, r + .012, .02, pipe) for x in np.arange(.5, s.W, .95)]
            for x in (s.W * .3, s.W * .72): s.box(x, y, z - .28 - r - .05, .42, .16, .05, pipe, 'metal'); [s.box(x + k * .09, y, z - .28 - r - .056, .05, .13, .008, BLACK, e=0) for k in (-1.5, -.5, .5, 1.5)]
        if tray:
            y = 3.9; [s.box(s.W / 2, y + k * .13, z - .16, s.W - .12, .02, .05, IRON, 'metal', e=0) for k in (-1, 1)]; [s.box(x, y, z - .15, .02, .26, .015, IRON, 'metal', e=0) for x in np.arange(.3, s.W - .1, .4)]; [s.tube([(.06, y + k * .04, z - .125), (s.W - .06, y + k * .04, z - .125)], .012, c, 'paint', 5) for k, c in ((-1.6, BLACK), (0, WHITE), (1.4, NAVY))]
        s.tube([(.06, 1.2, z - .10), (s.W - .06, 1.2, z - .10)], .024, RED if pipe is not BLACK else BLACK, 'paint', 8); [(s.cyl(x, 1.2, z - .19, .012, .08, STEEL, 'metal', n=6), s.cyl(x, 1.2, z - .20, .03, .008, STEEL, 'metal', n=8)) for x in np.arange(1.2, s.W, 2.4)]

    def turn_x(s, x, y, z, r, w, col): s.tube([(x - w / 2, y, z), (x + w / 2, y, z)], r, col, 'metal', 14)

    def ac(s, x, y):
        """天井の4方向エアコン"""
        z = s.hc; s.box(x, y, z - .03, .90, .90, .028, WHITE, skip='t'); [s.box(x + a * .36, y + b * .36, z - .034, .07 if a else .56, .07 if b else .56, .006, CHAR, e=0) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]; [s.box(x, y - .2 + k * .057, z - .034, .44, .03, .006, LGREY, e=0) for k in range(8)]

    def bits(s, exit_=True):
        """感知器・スピーカー・非常口の表示"""
        W = s.W; z = s.hc; s.cyl(W * .36, 2.7, z - .04, .05, .04, WHITE, n=10); s.cyl(W * .8, 1.6, z - .008, .09, .008, LGREY, n=14); s.cyl(W * .16, 3.4, z - .03, .035, .03, WHITE, n=8)
        for k, x in (('L', 1.15), ('R', D - 1.55)) if s.part else ():                           # コンセント・スイッチ・差し込んだ線
            with s.wall(k): s.box(x, -.004, .36, .075, .008, .12, WHITE, e=0); [s.box(x + i * .012, -.009, .385 + j * .045, .003, .003, .012, BLACK, e=0) for i in (-1, 1) for j in (0, 1)]; s.box(x, -.02, .42, .03, .028, .03, BLACK, e=.004); s.tube([(x, -.03, .43), (x + .02, -.05, .25), (x + .06, -.03, .09), (x + .5, -.03, .08)], .004, BLACK, 'gloss', 4); s.box(x + .3, -.004, 1.2, .075, .008, .12, WHITE, e=0); [s.box(x + .3, -.010, 1.215 + j * .045, .04, .006, .035, LGREY, e=0) for j in (0, 1)]
        if exit_:
            with s.wall('B'): s.card(W - .55, -.05, min(z - .28, 2.45), .34, .17, 'exit', WHITE, 1.0, t=.04)

    def grid(s, step=.64, col=LGREY):
        """システム天井の目地"""
        z = s.hc - .002; [s.box(x, D / 2, z - .004, .018, D - .1, .004, col, e=0, skip='tfk') for x in np.arange(step, s.W - .1, step)]; [s.box(s.W / 2, y, z - .004, s.W - .1, .018, .004, col, e=0, skip='tlr') for y in np.arange(step, D - .1, step)]

    # ---- 商品
    def row(s, x0, x1, y, z, h, group, w=(.07, .13), d=.10, run=(2, 5), full=.95, gap=.004, m='paint'):
        """棚板の上に、絵のついた箱を前面 y でそろえて並べる"""
        x = x0
        while x < x1 - w[0]:
            g = s.r.choice(group) if isinstance(group, (list, tuple)) else group; q = s.r.uniform(*w); c = s.cell(g); k = h * s.r.uniform(.70, .96); n = s.near(x, y)
            for _ in range(s.r.randint(*run)):
                if x + q > x1: return
                if s.r.random() < full:
                    yy = y + s.r.uniform(0, .012)
                    if g == 'snack' and q > .06 and k > .07: s.pouch(x + q / 2, yy, z, q - gap, min(d, .07), k, c)
                    elif g == 'can' and n and q < .08: s.can(x + q / 2, yy + q / 2, z, q / 2 - .002, min(k, .16), c)
                    else: s.pack(x + q / 2, yy, z, q - gap, d, k, c, m)
                x += q

    def pack(s, x, y, z, w, d, h, c, m='paint'):
        a = w / 2; col = tuple(c[4:7]); P = [(x - a, y, z), (x + a, y, z), (x + a, y, z + h), (x - a, y, z + h), (x - a, y + d, z), (x + a, y + d, z), (x + a, y + d, z + h), (x - a, y + d, z + h)]
        s.add(P[:4], [(0, 1, 2, 3)], (1, 1, 1), 'print', [[(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])]]); s.add(P, [(3, 2, 6, 7), (4, 0, 3, 7), (1, 5, 6, 2)], col, m)
        if s.near(x, y) and h > .06: s.box(x, y - .0012, z + h * .86, w, .002, .0025, tuple(v * .35 for v in col), e=0, skip='kblrt')            # ふたの合わせ目

    def pouch(s, x, y, z, w, d, h, c):
        """菓子の袋: 中ほどがふくらみ、上下の端は平たく圧着され、ギザギザ"""
        rows = ((0, .10), (.07, .18), (.32, .95), (.62, 1.), (.90, .20), (1., .06)); cs = ((-1., 0.), (-.55, .85), (0., 1.), (.55, .85), (1., 0.)); P, U, N = [], [], []; t = s.r.uniform(-.004, .004)
        for f, k in rows:
            for u, v in cs: P.append((x + u * w / 2 * (1 - .06 * k), y + d / 2 - v * k * d / 2 + f * t, z + f * h)); U.append((c[0] + (c[2] - c[0]) * (u + 1) / 2, c[1] + (c[3] - c[1]) * f)); N.append((u * .8 * k, -1., (.5 - f) * -.9 * k))
        F_ = [(j * 5 + i, j * 5 + i + 1, j * 5 + i + 6, j * 5 + i + 5) for j in range(5) for i in range(4)]; s.add(P, F_, (1, 1, 1), 'print', [[U[i] for i in f] for f in F_], N); s.add([P[4], (x + w / 2, y + d, z), (x + w / 2, y + d, z + h), P[29]], [(0, 1, 2, 3)], tuple(c[4:7])); col = tuple(.5 + .5 * v for v in c[4:7])
        for f in (.03, .97): s.box(x, y + d / 2 - .006 * 1., z + h * f - .002, w * .98, .003, .004, col, 'gloss', e=0, skip='kblr')

    def can(s, x, y, z, r, h, c):
        """缶: 絵を巻いた胴と、すぼまった上下、ふたのつまみ"""
        s.turn(x, y, z, [(r * .86, 0), (r, h * .06)], STEEL, 'metal', 10, False); s.turn(x, y, z + h * .06, [(r, 0), (r, h * .84)], (1, 1, 1), 'print', 10, False, uvr=c); s.turn(x, y, z + h * .90, [(r, 0), (r * .84, h * .08), (r * .84, h * .10), (r * .78, h * .09)], STEEL, 'metal', 10); s.box(x, y - .004, z + h * .995, .010, .018, .002, STEEL, 'metal', e=0)

    def near(s, x, y): return s.p((x, y, 0))[1] < 2.0                          # 窓から2m以内は細かく作る

    def books(s, x0, x1, y, z, h, w=(.018, .042), d=.16, full=.97, face=.0):
        """背表紙を1冊ずつ。face=表紙を見せて置く割合"""
        x = x0; pages = lin('#e6dfcc')
        while x < x1 - w[1]:
            if s.r.random() < face and x + .15 < x1: s.pack(x + .075, y + .02, z, .13, .03, min(h * .92, .19), s.cell('cover')); x += .155; continue
            q = s.r.uniform(*w); k = h * s.r.choice((.72, .78, .84, .84, .9)); c = s.cell('spine')
            if s.r.random() < full:
                a, b = x, x + q - .001; t = s.r.uniform(0, .012); s.add([(a, y + t, z), (b, y + t, z), (b, y + t, z + k), (a, y + t, z + k), (b, y + d, z + k), (a, y + d, z + k)], [(0, 1, 2, 3)], (1, 1, 1), 'print', [[(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])]]); s.add([(a, y + t, z + k), (b, y + t, z + k), (b, y + d, z + k), (a, y + d, z + k)], [(0, 1, 2, 3)], pages); s.add([(b, y + t, z), (b, y + d, z), (b, y + d, z + k), (b, y + t, z + k)], [(0, 1, 2, 3)], tuple(c[4:7]))
            x += q

    def bottle(s, x, y, z, h=.29, col=GREEN, label=True, n=8, r=None):
        r = r or h * .125; nr = s.near(x, y); n = max(n, 11) if nr else n
        s.turn(x, y, z, [(r * .92, 0), (r, h * .03), (r, h * .56), (r * .86, h * .64), (r * .42, h * .74), (r * .36, h * .90)] if nr else [(r, 0), (r, h * .60), (r * .42, h * .74), (r * .36, h * .90)], col, 'gloss', n, False); s.turn(x, y, z + h * .90, [(r * .46, 0), (r * .46, h * .08), (r * .38, h * .10)], s.r.choice((BRASS, RED, WHITE, BLACK)), 'metal', n)
        if label: c = s.cell('can'); n += n % 2; s.turn(x, y, z + h * .16, [(r + .0015, 0), (r + .0015, h * .32)], (1, 1, 1), 'print', n, False, uvr=c)

    def bottles(s, x0, x1, y, z, h=.29, cols=None, step=.085):
        for x in np.arange(x0 + .04, x1 - .02, step):
            if s.r.random() < .92: s.bottle(x, y + s.r.uniform(-.01, .01), z, h * s.r.uniform(.86, 1.05), s.r.choice(cols or [lin('#2f4a2a'), lin('#4a2a14'), lin('#c9c4b4'), lin('#1d2a22'), lin('#7a4a1c')]), n=7)

    def pet(s, x0, x1, y, z, h=.21, step=.068, d=1):
        """飲みものの列(ラベルを正面に)"""
        x = x0
        while x < x1 - step:
            c = s.cell('can'); col = tuple(.35 + .65 * v for v in c[4:7])
            for _ in range(s.r.randint(2, 5)):
                if x > x1 - step: break
                s.pack(x + step / 2, y, z + h * .18, step * .86, .05, h * .48, c, 'gloss'); s.box(x + step / 2, y + .026, z, step * .82, .046, h * .18, col, 'gloss', skip='bk', e=0); s.box(x + step / 2, y + .026, z + h * .66, step * .6, .036, h * .16, col, 'gloss', skip='bk', e=0); s.box(x + step / 2, y + .026, z + h * .82, step * .36, .025, h * .10, s.r.choice([WHITE, RED, NAVY, GREEN]), skip='bk', e=0); x += step

    def cup(s, x, y, z, col=WHITE, r=.04, saucer=True):
        if saucer: s.turn(x, y, z, [(r * .9, 0), (r * 1.8, .012)], col, 'gloss', 10)
        s.turn(x, y, z + .008, [(r * .55, 0), (r * .95, r * .8), (r, r * 1.5)], col, 'gloss', 10, False); s.add([(x + r * .93 * math.cos(i * math.tau / 8), y + r * .93 * math.sin(i * math.tau / 8), z + .008 + r * 1.3) for i in range(8)], [tuple(range(8))], lin('#3a2216'), 'gloss')

    def plate(s, x, y, z, col=WHITE, r=.10, food=None):
        s.turn(x, y, z, [(r * .55, 0), (r, .018)], col, 'gloss', 12)
        if food: [s.blob(x + s.r.uniform(-.4, .4) * r, y + s.r.uniform(-.4, .4) * r, z + .012, r * .32, r * .26, .03, food, n=6) for _ in range(4)]

    def mug(s, x, y, z):
        """生ビール"""
        s.turn(x, y, z, [(.036, 0), (.040, .10)], lin('#d9952a'), 'gloss', 10, False, .35); s.turn(x, y, z + .10, [(.040, 0), (.041, .032)], lin('#f4ead2'), 'paint', 10); s.tube([(x + .04, y, z + .025), (x + .075, y, z + .035), (x + .075, y, z + .09), (x + .04, y, z + .10)], .007, lin('#e0d8c4'), 'gloss', 5)

    # ---- 服
    def garment(s, x, y, z, col, L=.72, W_=.44, kind=0):
        """ハンガーにかかった服。x の向きに薄く、y の向きに広い。z=バーの高さ"""
        t = s.r.uniform(.012, .022); w = W_ / 2; j = s.r.uniform(-.012, .012); s.tube([(x, y, z + .012), (x, y + .012, z - .03), (x, y, z - .05)], .003, STEEL, n=4)
        rows = [(-.05, .06, .4), (-.075, w * .72, .9), (-.13, w * 1.0, 1.), (-.34, w * .92, 1.15), (-L * .75, w * .95, 1.3), (-L, w * (1.15 if kind == 1 else .98), 1.5)]; P, F_ = [], []
        for h, a, k in rows: P += [(x - t * k + j * -h, y - a, z + h), (x + t * k + j * -h, y - a, z + h), (x + t * k + j * -h, y + a, z + h), (x - t * k + j * -h, y + a, z + h)]
        for i in range(len(rows) - 1): F_ += [(4 * i + a, 4 * i + 4 + a, 4 * i + 4 + b, 4 * i + b) for a, b in ((0, 1), (1, 2), (2, 3), (3, 0))]
        s.add(P, F_, col, 'cloth', [[(P[i][1] * 1., P[i][2]) for i in f] for f in F_])
        if s.near(x, y):                                                       # 前たて・えり・すその縫い目・値札
            e = tuple(v * .55 for v in col); s.tube([(x + math.cos(a) * .022, y + math.sin(a) * w * .30, z - .062 + .012 * math.cos(a)) for a in np.linspace(0, math.tau, 9)], .008, tuple(v * .8 for v in col), 'cloth', 5); s.box(x, y, z - L + .02, t * 2.9, w * 1.92, .004, e, 'cloth', e=0, skip='tb'); s.r.random() < .4 and s.box(x + t, y - w * .8, z - .30, .003, .03, .05, WHITE, e=0)
            s.tube([(x, y - w * .72, z - .068), (x, y, z - .036), (x, y + w * .72, z - .068)], .006, OAK, 'wood', 5)
        if kind != 2:                                                          # そで
            for q in (-1, 1): a = y + q * w * 1.02; l = .56 if kind == 0 else .30; s.add([(x - t, a - .012, z - .12), (x + t * 1.4, a - .012, z - .12), (x + t * 1.4, a + .05, z - .17), (x - t, a + .05, z - .17), (x - t * .7, a - .03, z - .12 - l), (x + t * 1.6, a - .03, z - .12 - l), (x + t * 1.6, a + .035, z - .14 - l), (x - t * .7, a + .035, z - .14 - l)], [(0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0), (0, 1, 2, 3)], tuple(v * .92 for v in col), 'cloth')

    def rack(s, x0, x1, y, z=1.55, frame=STEEL, cols=None, L=(.62, .95), legs=True, step=(.034, .055), wheels=False):
        """服をかけたハンガーラック(x の向きに並ぶ)"""
        s.tube([(x0, y, z), (x1, y, z)], .012, frame)
        if legs:
            for x in (x0, x1): s.tube([(x, y, .09), (x, y, z)], .012, frame); s.tube([(x, y - .24, .085), (x, y + .24, .085)], .012, frame); [s.blob(x, y + k * .23, .06, .025, .02, .04, BLACK, n=6) for k in (-1, 1)] if wheels else None
        x = x0 + .06; c = s.r.choice(cols or WEAR); l = s.r.uniform(*L); k = s.r.choice((0, 0, 1))
        while x < x1 - .05:
            if s.r.random() < .28: c = s.r.choice(cols or WEAR); l = s.r.uniform(*L); k = s.r.choice((0, 0, 0, 1, 2)); x += .015
            s.garment(x, y + s.r.uniform(-.012, .012), z, tuple(v * s.r.uniform(.9, 1.08) for v in c), min(l, z - .16), kind=k); x += s.r.uniform(*step)

    def fold(s, x, y, z, w, d, n, cols, t=.034, collar=False):
        """たたんで積んだ服。前の辺を丸める。y=前面"""
        for i in range(n):
            c = cols if isinstance(cols[0], float) else s.r.choice(cols); c = tuple(v * s.r.uniform(.88, 1.06) for v in c); a = w / 2 * s.r.uniform(.96, 1.); e = s.r.uniform(-.006, .006); b = t * .3; y0 = y + s.r.uniform(0, .008); P = [(x + q * a + e, yy, z + zz) for yy, zz in ((y0 + .012, 0), (y0, b), (y0, t - b), (y0 + .014, t - .002), (y0 + d, t - .002)) for q in (-1, 1)]
            s.add(P, [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 7, 6), (6, 7, 9, 8)], c, 'cloth', [[(0, 0), (.3, 0), (.3, .1), (0, .1)]] * 4); s.add([P[0], P[2], P[4], P[6], P[8], (P[8][0], P[8][1], z)], [(5, 0, 1, 2, 3, 4)], c, 'cloth'); s.add([P[1], P[3], P[5], P[7], P[9], (P[9][0], P[9][1], z)], [(0, 5, 4, 3, 2, 1)], c, 'cloth')
            if s.near(x, y): k = tuple(v * .5 for v in c); s.add([(x - a * .97 + e, y0 - .0012, z + t * .46), (x + a * .97 + e, y0 - .0012, z + t * .50), (x + a * .97 + e, y0 - .0012, z + t * .56), (x - a * .97 + e, y0 - .0012, z + t * .52)], [(0, 1, 2, 3)], k, 'cloth')          # 折り目
            z += t
        if n and (collar or s.near(x, y)):                                     # いちばん上の1枚: えり・前たて・ボタン・たたみじわ
            k = tuple(v * .72 for v in c); b = (z - t * 0 + .0005); s.tube([(x + math.sin(q) * w * .16, y + d * .20 - math.cos(q) * d * .10, b + .006) for q in np.linspace(-2.6, 2.6, 8)], .007, k, 'cloth', 5); s.box(x, y + d * .05, b, .022, d * .10, .002, k, 'cloth', e=0); [s.box(x + q * w * .34, y + d * .45, b, .003, d * .8, .002, k, 'cloth', e=0, skip='kb') for q in (-1, 1)]; s.r.random() < .5 and s.box(x + w * .30, y - .004, z - t * 1.6, .03, .002, .045, WHITE, e=0)

    def tee(s, x, y, z, col, w=.50, h=.68, chest=False, sleeve=.20):
        """正面を見せてかけた服。z=すその高さ"""
        a = w / 2; prof = [(0, a), (h * .5, a * .96), (h * .72, a * .98), (h * .92, a * .80), (h, a * .30)]; P, F_ = [], []; m = 6
        for q, b in prof:
            for i in range(m + 1): u = i / m * 2 - 1; P.append((x + b * u, y - .045 * math.sqrt(max(0, 1 - u * u)) - .006 * math.sin(i * 2.3 + q * 7), z + q))
        for j in range(4):
            for i in range(m): k = m + 1; F_.append((j * k + i, j * k + i + 1, j * k + k + i + 1, j * k + k + i))
        s.add(P, F_, col, 'cloth', [[(P[i][0], P[i][2]) for i in f] for f in F_], [(math.sin((p[0] - x) / a * 1.1), -math.cos((p[0] - x) / a * 1.1), 0.) for p in P])
        for q in (-1, 1): A = [(x + q * a * .80, y - .02, z + h * .93), (x + q * (a + sleeve * .75), y - .005, z + h * .93 - sleeve * 1.15), (x + q * (a + sleeve * .35), y - .005, z + h * .93 - sleeve * 1.6), (x + q * a * .97, y - .02, z + h * .66)]; s.add(A, [(0, 1, 2, 3) if q < 0 else (3, 2, 1, 0)], tuple(v * .9 for v in col), 'cloth')
        s.tube([(x - a * .5, y - .01, z + h - .03), (x, y - .01, z + h + .05), (x + a * .5, y - .01, z + h - .03)], .004, STEEL, n=4)
        if chest: s.card(x, y - .054, z + h * .48, w * .42, w * .42, 'chest')

    def mannequin(s, x, y, a=0., cols=None, skin=lin('#cfc8bc'), skirt=None, coat=None):
        """服を着たマネキン(高さ約1.8m)。足もとの台つき"""
        r = s.r; c, l, o = cols or r.sample(WEAR, 3); skirt = r.random() < .45 if skirt is None else skirt; coat = r.random() < .55 if coat is None else coat
        with s.at(x, y, a, .06):
            s.turn(0, 0, 0, [(.20, 0), (.20, .012)], STEEL, 'metal', 18); s.cyl(.0, .05, .01, .008, .5, STEEL, 'metal', n=6); k = .095
            for q in (-1, 1):
                s.loft([(q * k, -.02, .015, .045, .11), (q * k, -.01, .07, .045, .10), (q * k, .02, .12, .045, .055)], BLACK if q else BLACK, 'gloss', 8)
                s.loft([(q * k, .02, .11, .05 if skirt else .072, .05 if skirt else .078), (q * k, .02, .30, .058 if skirt else .076, .06 if skirt else .08), (q * k, .01, .50, .055 if skirt else .080, .06 if skirt else .085), (q * k * .95, 0, .86, .09, .10)], skin if skirt else l, 'gloss' if skirt else 'cloth', 10, False)
            if skirt: s.loft([(0, 0, .50, .29, .22), (0, 0, .70, .24, .18), (0, 0, .98, .155, .115)], l, 'cloth', 18, False)
            s.loft([(0, 0, .88, .192, .150), (0, 0, .96, .176, .134), (0, 0, 1.08, .145, .105), (0, 0, 1.25, .175, .115), (0, 0, 1.38, .19, .10), (0, 0, 1.45, .13, .075), (0, 0, 1.48, .06, .055)], c, 'cloth', 14)
            if coat:                                                           # 前の開いた上着
                L = r.choice((.52, .80)); n = 12; P, F_, N = [], [], []; rg = [(L, .25, .175), (.95, .205, .15), (1.10, .185, .135), (1.27, .205, .135), (1.40, .215, .115), (1.475, .10, .075)]
                for h, u, v in rg:
                    for i in range(n + 1): t = -math.pi / 2 + .42 + i / n * (math.tau - .84); f = 1 + .035 * math.sin(i * 2.6) * (1.5 - h); P.append((u * f * math.cos(t), v * f * math.sin(t), h)); N.append((math.cos(t), math.sin(t), .1))
                for j in range(5): F_ += [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for i in range(n)]
                s.add(P, F_, o, 'cloth', [[(i * .1, j * .2), (i * .1 + .1, j * .2), (i * .1 + .1, j * .2 + .2), (i * .1, j * .2 + .2)] for j in range(5) for i in range(n)], N)
            for q in (-1, 1): e = r.uniform(.0, .10); s.loft([(q * .27, -.05 - e, .84, .032, .035), (q * .265, -.03 - e * .5, 1.02, .042, .045), (q * .245, .01, 1.20, .050, .053), (q * .205, .01, 1.40, .055, .055), (q * .17, .01, 1.45, .03, .03)], o if coat else c, 'cloth', 8); s.loft([(q * .272, -.07 - e, .70, .018, .02), (q * .27, -.055 - e, .78, .032, .02), (q * .27, -.05 - e, .85, .024, .026)], skin, 'gloss', 7)
            s.loft([(0, 0, 1.46, .05, .05), (0, 0, 1.54, .045, .048), (0, -.01, 1.57, .055, .07), (0, -.015, 1.64, .072, .092), (0, -.01, 1.72, .072, .090), (0, 0, 1.78, .045, .055), (0, 0, 1.795, .012, .015)], skin, 'gloss', 12)
            if r.random() < .5: s.loft([(0, 0, 1.43, .115, .10), (0, 0, 1.49, .10, .092), (0, 0, 1.53, .075, .075)], r.choice(WEAR), 'cloth', 12, False)

    # ---- アセット庫の部品(rooms_parts.npz)
    def asset(s, name, x, y, z, a=0., k=1., cols=(), bend=0., keep=None, edit=None):
        """k=倍率。cols={材質名の頭: (色, 材質)}、'' はその他。bend: 水平に広げたそでを下ろす角度"""
        if not PARTS: PARTS.update(np.load(os.path.join(HERE, 'rooms_parts.npz')))
        V, N, F_, M_, K = (PARTS[f'{name}_{q}'] for q in 'VNFMK'); V, N = V.astype(float), N.astype(float)
        if name == 'seat': ok = V[F_][:, :, 0].max(1) < 0; F_, M_ = F_[ok], M_[ok]; V[:, 0] -= (V[F_][:, :, 0].min() + V[F_][:, :, 0].max()) / 2          # 2脚1組の片方だけ
        if bend:                                                               # 肩を中心に回し、そでをマネキンの腕の長さへのばす
            x0 = V[:, 0].copy(); zs, w0 = (.342, .155) if name == 'shirt' else (.505, .18); g = np.sign(x0); u = np.abs(x0); w = w0; t = np.clip((u - w) / .07, 0, 1); an = np.radians(bend) * t * t * (3 - 2 * t); l = np.maximum(u - w, 0) * (1 + .42 * t); dz = V[:, 2] - zs; ca, sa = np.cos(an), np.sin(an); V[:, 0] = g * (np.minimum(u, w) + l * ca + dz * sa); V[:, 2] = zs - l * sa + dz * ca; nx = N[:, 0] * g; N[:, 0], N[:, 2] = g * (nx * ca + N[:, 2] * sa), -nx * sa + N[:, 2] * ca
        if edit: V = edit(V)
        if keep: ok = keep(V[F_].mean(1)); F_, M_ = F_[ok], M_[ok]
        with s.at(x, y, a, z):
            for i in sorted(set(M_.tolist())):
                nm = str(K[i]); c = next((v for q, v in dict(cols).items() if q and nm.startswith(q)), dict(cols).get('', (WHITE, 'gloss'))); f = F_[M_ == i]; ids, inv = np.unique(f, return_inverse=True); P = (V[ids] * k).tolist(); f = inv.reshape(-1, 3).tolist(); s.add(P, f, c[0], c[1], [[(P[j][0] + P[j][1], P[j][2]) for j in q] for q in f], N[ids].tolist())

    def outfit(s, x, y, a=0., cols=None, top=None, skin=lin('#dedad2'), z=.06):
        """アセット庫のマネキン(女性)に、シャツかパーカー・パンツ・編み上げ靴を着せる"""
        c, l, b = cols or s.r.sample(WEAR, 3); top = top or s.r.choice(('shirt', 'parka')); dark = tuple(v * .45 for v in c)
        with s.at(x, y, a, z):
            def grip(V): V = V.copy(); q = (abs(V[:, 0]) > .2) & (V[:, 2] < .95); V[q] += np.stack([np.sign(V[q, 0]) * hx, np.full(q.sum(), hy), np.full(q.sum(), hz)], 1); return V          # 手をそで口へ寄せる
            sh = top == 'shirt'; hx, hy, hz = (-.052, -.005, .065) if sh else (-.055, -.045, .115); s.turn(0, 0, 0, [(.19, 0), (.19, .012)], STEEL, 'metal', 18)
            s.asset('woman', 0, -.055, .03, 0, 1.06, {'': (skin, 'gloss')}, 0., lambda c: (c[:, 2] > 1.36) | ((c[:, 2] > 1.312) & (abs(c[:, 0]) < .05)) | (abs(c[:, 0]) > .19) & (c[:, 2] < .75 + hz), grip)          # 服から出る頭・首・手だけ
            s.asset('pants', 0, -.035, .10, 0, 1.0, {'': (l, 'cloth'), 'C_button': (STEEL, 'metal')}); s.asset('boots', 0, -.063, .012, 0, 1.0, {'': (b, 'gloss'), 'C_lace': (CREAM, 'cloth'), 'C_sole': (BLACK, 'gloss'), 'C_silver': (STEEL, 'metal')})
            sh or s.asset('shirt', 0, -.02, .955, 0, 1.08, {'': (s.r.choice((WHITE, CREAM, NAVY)), 'cloth'), 'C_button': (WHITE, 'gloss')}, 0., lambda c: (abs(c[:, 0]) < .12) & (c[:, 1] < .03))          # パーカーの下に見えるシャツ
            s.asset(top, 0, -.035, .955 if sh else .835, 0, 1.12 if sh else 1.02, {'': (c, 'cloth'), 'C_rib': (dark, 'cloth'), 'C_silver': (STEEL, 'metal'), 'C_button': (WHITE, 'gloss')}, 80, (lambda c: (c[:, 2] > .04) | (abs(c[:, 0]) > .16)) if sh else None)

    def hang(s, x, y, z, col, top='shirt', k=1.05):
        """壁に正面を見せてかけた服(アセット庫のシャツ・パーカー)。z=すそ"""
        h = (.436 if top == 'shirt' else .617) * k; s.asset(top, x, y - .13 * k, z, 0, k, {'': (col, 'cloth'), 'C_rib': (tuple(v * .6 for v in col), 'cloth'), 'C_silver': (STEEL, 'metal'), 'C_button': (WHITE, 'gloss')}, 68); s.tube([(x - .15, y - .12, z + h * .84), (x, y - .12, z + h * .97), (x + .15, y - .12, z + h * .84)], .007, OAK, 'wood', 5); s.tube([(x, y - .12, z + h * .97), (x, y - .10, z + h + .06), (x, y - .01, z + h + .07)], .004, STEEL, 'metal', 5)

    def boots(s, x, y, z, a=0., col=BLACK): s.asset('boots', x, y, z, a, 1., {'': (col, 'gloss'), 'C_lace': (CREAM, 'cloth'), 'C_sole': (BLACK, 'gloss'), 'C_silver': (BRASS, 'metal')})

    # ---- 小物
    def turn_y(s, x, y, z, r, w, col, m='metal', n=16):
        """手前を向いた円盤・つまみ(中心 y、厚み w)"""
        s.tube([(x, y + w / 2, z), (x, y - w / 2, z)], r, col, m, n); s.add([(x + r * math.cos(i * math.tau / n), y - w / 2, z + r * math.sin(i * math.tau / n)) for i in range(n)], [tuple(range(n))], col, m)

    def rail(s, x0, x1, y, z):
        """値札の入った棚の前縁"""
        c = s.cell('rail'); s.q((x0, y, z - .012), (x1, y, z - .012), (x1, y + .006, z + .028), (x0, y + .006, z + .028), (1, 1, 1), 'print', cell=9, uvr=(c[0], c[1], c[0] + (c[2] - c[0]) * min(1, (x1 - x0) / 2.4), c[3]))

    def stack(s, x, y, z, n, group='cover', h=.06, w=.135, d=.195):
        """本・雑誌を n 冊積む(高さ h)。上は表紙、横は紙の束と表紙の線"""
        t = max(h, .006) / n; pg = lin('#e6dfcc'); c = s.cell(group)
        for k in range(n):
            q = c if s.r.random() < .8 else s.cell(group); a, b = x + s.r.uniform(-.004, .004), y + s.r.uniform(-.004, .004); col = tuple(q[4:7]); s.box(a + .001, b, z + k * t, w - .004, d - .006, t * .86, pg, e=0, skip='tb'); s.box(a - w / 2 + .001, b, z + k * t, .003, d, t * .97, col, e=0, skip='b'); s.q((a - w / 2, b - d / 2 - .001, z + k * t + t * .86), (a + w / 2, b - d / 2 - .001, z + k * t + t * .86), (a + w / 2, b - d / 2 - .001, z + (k + 1) * t), (a - w / 2, b - d / 2 - .001, z + (k + 1) * t), col); c = q if k == n - 1 else c
        s.q((x - w / 2, y - d / 2, z + n * t), (x + w / 2, y - d / 2, z + n * t), (x + w / 2, y + d / 2, z + n * t), (x - w / 2, y + d / 2, z + n * t), (1, 1, 1), 'print', cell=9, uvr=c)

    def sugar(s, x, y, z):
        """砂糖つぼ・紙ナプキン"""
        s.turn(x, y, z, [(.026, 0), (.034, .02), (.034, .045), (.026, .055)], CREAM, 'gloss', 10); s.turn(x, y, z + .055, [(.028, 0), (.020, .010), (.007, .014), (.008, .024)], BRASS, 'metal', 10); s.box(x + .08, y, z, .06, .09, .055, STEEL, 'metal', e=.005); s.box(x + .08, y - .004, z + .05, .045, .07, .018, WHITE, 'cloth', e=.003)

    def soda(s, x, y, z):
        """クリームソーダ: 足つきグラス・緑の液・アイス・さくらんぼ・ストロー"""
        s.turn(x, y, z, [(.030, 0), (.028, .005), (.006, .012), (.006, .04), (.026, .055)], (.8, .86, .86), 'gloss', 10, False); s.turn(x, y, z + .05, [(.022, 0), (.032, .05), (.035, .10)], lin('#3fae5a'), 'gloss', 12, True, .25); s.blob(x, y, z + .145, .029, .029, .034, lin('#f3ead0'), 'paint', 10); s.blob(x + .010, y - .006, z + .176, .009, .009, .016, lin('#b3121e'), 'gloss', 7); s.tube([(x - .01, y, z + .07), (x - .03, y + .004, z + .24)], .0035, RED, 'paint', 5)

    def sake(s, x, y, z, big=False):
        """とっくりとおちょこ。big=一升瓶"""
        if big: s.bottle(x, y, z, .395, s.r.choice((lin('#1d3a22'), lin('#4a2a14'), lin('#223044'))), True, 12, .052); return
        c = s.r.choice((WHITE, NAVY, lin('#6a5a48'), CREAM)); s.turn(x, y, z, [(.026, 0), (.034, .03), (.033, .065), (.013, .10), (.012, .115), (.019, .130)], c, 'gloss', 12, False); s.turn(x, y, z + .05, [(.0350, 0), (.0350, .004)], NAVY if c != NAVY else WHITE, 'gloss', 12, False); s.turn(x + .06, y - .03, z, [(.012, 0), (.022, .012), (.026, .030)], c, 'gloss', 10, False); s.turn(x + .06, y - .03, z, [(.022, .024)] * 2, (.75, .78, .72), 'gloss', 10)

    def crate(s, x, y, z, seat=False, kind=0):
        """酒びんの通い箱: 格子の側面・持ち手・瓶の頭。seat=座布団つき"""
        c = (lin('#c98a12'), lin('#a3201c'))[kind]; w, d, h = .44, .34, .29; s.box(x, y, z, w - .02, d - .02, .02, c, e=0); [s.box(x + i * (w / 2 - .012), y + j * (d / 2 - .012), z, .024, .024, h, c, 'gloss', e=0) for i in (-1, 1) for j in (-1, 1)]
        for k in ((0, .06), (.12, .035), (.22, .07)): [s.box(x, y + j * (d / 2 - .006), z + k[0], w - .02, .012, k[1], c, 'gloss', e=0) for j in (-1, 1)]; [s.box(x + i * (w / 2 - .006), y, z + k[0], .012, d - .02, k[1], c, 'gloss', e=0) for i in (-1, 1)]
        [s.box(x + i * .10, y - d / 2 + .006, z, .016, .012, h, c, 'gloss', e=0) for i in (-1, 0, 1)]; s.card(x, y - d / 2 - .002, z + .225, .22, .055, 'cat:15')
        if seat: s.box(x, y, z + h, w - .02, d + .02, .055, s.r.choice((RED, NAVY, lin('#6a4a2c'))), 'cloth', e=.022)
        else: [s.turn(x - .16 + i * .107, y - .105 + j * .105, z + .02, [(.032, 0), (.032, .17), (.013, .22), (.013, .265), (.016, .268), (.016, .278)], lin('#3a2210'), 'gloss', 7) for i in range(4) for j in range(3)]

    def plush(s, x, y, z, r, near=False):
        """ぬいぐるみ: 胴・頭・耳・鼻先・目・手足"""
        c = lin(s.r.choice(('#f2c4d0', '#f4ead6', '#a8d8e8', '#f6d24a', '#c9a27a', '#b9e0b0', '#d8c4ec', '#8a6a52'))); n = 9 if near else 7; k = 1. if near else .8; a = s.r.uniform(-.6, .6)
        with s.at(x, y, a, z):
            s.turn(0, 0, 0, [(r * .5, 0), (r * .82, r * .4), (r * .70, r * .95), (r * .3, r * 1.2)], c, 'cloth', n); s.turn(0, -r * .08, r * .95, [(r * .35, 0), (r * .78, r * .35), (r * .80, r * .75), (r * .42, r * 1.25), (r * .05, r * 1.35)], c, 'cloth', n)
            t = s.r.choice((0, 1)); [s.blob(q * r * .5, 0, r * 1.95, r * (.24 if t else .15), r * .12, r * (.42 if t else .95), c, 'cloth', 6) for q in (-1, 1)]; [s.blob(q * r * .27, -r * .80, r * 1.55, r * .08, r * .05, r * .16, BLACK, 'gloss', 5) for q in (-1, 1)]; s.blob(0, -r * .84, r * 1.28, r * .22, r * .14, r * .22, WHITE, 'cloth', 6)
            if near: s.blob(0, -r * .98, r * 1.42, r * .07, r * .05, r * .08, BLACK, 'gloss', 5); [s.blob(q * r * .72, -r * .28, r * .55, r * .22, r * .22, r * .5, c, 'cloth', 6) for q in (-1, 1)]; [s.blob(q * r * .42, -r * .70, 0, r * .27, r * .36, r * .34, c, 'cloth', 6) for q in (-1, 1)]

    def lamp(s, x, y, z, h=.38, r=.12):
        """卓上灯: 台・柱・布の笠・線"""
        s.turn(x, y, z, [(r * .62, 0), (r * .60, .010), (.012, .022)], BRASS, 'metal', 14); s.cyl(x, y, z + .015, .007, h - .06, BRASS, 'metal', n=6); k = min(.17, h * .55); s.turn(x, y, z + h - k, [(r, 0), (r * .66, k)], (1., .86, .62), 'cloth', 16, True, .95); s.turn(x, y, z + h - k - .004, [(r + .002, 0), (r + .002, .008)], BRASS, 'metal', 16, False); s.tube([(x, y + r * .5, z + .006), (x + .04, y + r, z + .005), (x + .05, y + r + .04, z - .02)], .003, BLACK, 'gloss', 4); s.lite(x, y - .02, z + h - k - .04, .28, (0, 0, -1), 80, WARM); s.lite(x, y - .02, z + h + .05, .14, (0, 0, 1), 70, WARM)

    def sconce(s, x, z, col=BRASS):
        """壁の灯り(壁の座標)"""
        s.turn_y(x, -.012, z, .045, .024, col, n=14); s.tube([(x, -.02, z), (x, -.09, z - .02), (x, -.12, z + .03)], .008, col); s.turn(x, -.12, z + .03, [(.02, 0), (.055, .05), (.07, .13)], (1., .84, .60), 'paint', 14, False, 1.1); s.turn(x, -.12, z + .02, [(.024, 0), (.024, .02)], col, 'metal', 10); s.lite(x, -.16, z + .22, .22, col=WARM); s.lite(x, -.16, z - .06, .12, col=WARM)

    def board(s, x, y, name='menu:0', wood=OAK):
        """立て看板(A型)。ちょうつがいと鎖"""
        with s.at(x, y, .12, .06):
            [s.box(q * .235, -.10, 0, .03, .03, 0.02, wood, 'wood', e=0) for q in (-1, 1)]; [s.tube([(q * .24, k * .20, 0), (q * .24, k * .02, .98)], .015, wood, 'wood', 5) for q in (-1, 1) for k in (-1, 1)]; c = s.cell(name); s.q((-.235, -.185, .10), (.235, -.185, .10), (.235, -.035, .92), (-.235, -.035, .92), (1, 1, 1), 'print', uvr=c); s.q((.235, .185, .10), (-.235, .185, .10), (-.235, .035, .92), (.235, .035, .92), BLACK); [s.tube([(-.24, k * f - .012, zz), (.24, k * f - .012, zz)], .015, wood, 'wood', 5) for k, f, zz in ((-1, .187, .09), (-1, .032, .93))]; s.tube([(.25, -.12, .40), (.25, 0, .36), (.25, .12, .40)], .004, STEEL, 'metal', 4)

    # ---- 家具
    def chair(s, x, y, a=0., col=OAK, seat=None, h=.44, back=True, arms=False):
        """木の椅子。背は奥(+y)側"""
        with s.at(x, y, a, .06):
            for i in (-1, 1): s.tube([(i * .20, -.19, 0), (i * .175, -.165, h)], .015, col, 'wood'); s.tube([(i * .20, .20, 0), (i * .175, .175, h), (i * .18, .235, h + .36)], .015, col, 'wood')
            s.box(0, 0, h - .012, .42, .41, .028, col, 'wood', e=.01)
            if s.near(0, 0): [s.tube([(i * .19, -.18, h * .42), (i * .19, .19, h * .42)], .010, col, 'wood', 5) for i in (-1, 1)]; s.tube([(-.19, 0, h * .42), (.19, 0, h * .42)], .010, col, 'wood', 5); [s.box(0, j * .175, h - .055, .34, .02, .045, col, 'wood', e=0) for j in (-1, 1)]; [s.cyl(i * .20, j * .195, 0, .018, .008, BLACK, n=6) for i in (-1, 1) for j in (-1, 1)]; not seat and s.turn(0, .0, h + .0162, [(.15, 0), (.03, .0006)], tuple(v * .88 for v in col), 'wood', 14, True)
            if seat: s.box(0, 0, h + .014, .38, .37, .04, seat, 'cloth', e=.015)
            if back: P = [(math.sin(t) * .20, .185 + .05 * math.cos(t * 1.4) + dz * .13, h + .20 + dz * .16) for dz in (0, 1) for t in np.linspace(-1.1, 1.1, 7)]; [s.add([(p[0], p[1] + o, p[2]) for p in P], [(i, i + 1, i + 8, i + 7) if o == 0 else (i + 7, i + 8, i + 1, i) for i in range(6)], col, 'wood', [[(0, 0), (.1, 0), (.1, .1), (0, .1)]] * 6, [(0, -1 if o == 0 else 1, 0)] * 14) for o in (0, .016)]
            if arms: [s.box(i * .21, .02, h + .19, .035, .36, .02, col, 'wood') for i in (-1, 1)]

    def stool(s, x, y, h=.68, col=OAK, leg=BLACK, m='wood', kind='4'):
        with s.at(x, y, 0, .06):
            s.turn(0, 0, h - .03, [(.155, 0), (.17, .010), (.172, .022), (.163, .034), (.10, .030), (.02, .027)], col, m, 18); s.cyl(0, 0, h - .045, .10, .016, leg, 'metal', n=10)
            if kind == '4': [s.tube([(i * .175, j * .175, 0), (i * .09, j * .09, h - .03)], .010, leg) for i in (-1, 1) for j in (-1, 1)]; s.tube([(math.cos(t) * .195, math.sin(t) * .195, h * .34) for t in np.linspace(0, math.tau, 13)], .007, leg)
            else: s.turn(0, 0, 0, [(.20, 0), (.19, .02), (.035, .05), (.028, h - .03)], leg, 'metal', 14, False)

    def table(s, x, y, w, d, h=.70, col=OAK, leg='c', m='wood', a=0., lc=BLACK):
        """leg: c=1本脚、4=四角い脚、t=T字の板脚"""
        with s.at(x, y, a, .06):
            s.box(0, 0, h - .032, w, d, .032, col, m, e=.006)
            if leg == 'c': s.cyl(0, 0, .02, .032, h - .06, lc, 'metal', n=10, cap=False); s.turn(0, 0, 0, [(min(w, d) * .34, 0), (min(w, d) * .33, .014), (.05, .03)], lc, 'metal', 16)
            elif leg == '4': [s.box(i * (w / 2 - .045), j * (d / 2 - .045), 0, .045, .045, h - .032, lc, m if lc == col else 'metal') for i in (-1, 1) for j in (-1, 1)]; [s.box(0, j * (d / 2 - .045), h - .092, w - .13, .02, .06, lc, m if lc == col else 'metal') for j in (-1, 1)]
            else: [(s.box(i * (w / 2 - .14), 0, .03, .05, .05, h - .06, lc, 'metal'), s.box(i * (w / 2 - .14), 0, 0, .06, d * .8, .03, lc, 'metal')) for i in (-1, 1)]

    def rtable(s, x, y, r=.32, h=.70, col=OAK, m='wood', lc=BLACK): s.turn(x, y, .06 + h - .03, [(r - .01, 0), (r, .008), (r, .024), (r - .006, .03)], col, m, 22); s.cyl(x, y, .08, .026, h - .05, lc, 'metal', n=10, cap=False); s.turn(x, y, .06, [(r * .68, 0), (r * .66, .012), (.05, .03)], lc, 'metal', 18)

    def sofa(s, x, y, a=0., w=1.6, col=TEAL, tuft=False, m='cloth', d=.72, back=.80, wood=None):
        with s.at(x, y, a, .06):
            s.box(0, 0, 0 if wood else .10, w, d, .22 if wood else .14, wood or col, 'wood' if wood else m, e=.012); n = max(1, round(w / .62)); q = w / n
            if not wood: [s.cyl(i * (w / 2 - .06), j * (d / 2 - .06), 0, .016, .10, BLACK, 'metal', n=6) for i in (-1, 1) for j in (-1, 1)]
            for i in range(n):
                cx = -w / 2 + (i + .5) * q; s.box(cx, -.06, .24 if not wood else .22, q - .012, d - .14, .18, col, m, e=.035); s.box(cx, d / 2 - .11, .42, q - .012, .17, back - .42, col, m, e=.04)
                if tuft: [s.blob(cx + u * q * .28, d / 2 - .20, .50 + v * .13, .011, .008, .014, tuple(k * .45 for k in col), n=5) for u in (-1, 0, 1) for v in range(3)]

    def office_chair(s, x, y, a=0., col=CHAR, mesh=True):
        with s.at(x, y, a, .06):
            for k in range(5): t = k * math.tau / 5 + .3; s.tube([(0, 0, .09), (math.cos(t) * .28, math.sin(t) * .28, .055)], .018, BLACK, 'gloss', 5); s.blob(math.cos(t) * .28, math.sin(t) * .28, 0, .028, .02, .05, BLACK, n=6)
            s.cyl(0, 0, .09, .025, .30, STEEL, 'metal', n=8, cap=False); s.loft([(0, 0, .39, .19, .19), (0, -.01, .42, .245, .235), (0, -.01, .455, .245, .235), (0, -.01, .475, .20, .19)], col, 'cloth', 14); P = [(math.sin(t) * .22, .205 + .06 * math.cos(t * 1.5) + dz * .12 - .05 * math.sin(dz * 3.1), .53 + dz * .50) for dz in np.linspace(0, 1, 4) for t in np.linspace(-1.05, 1.05, 7)]
            [s.add([(p[0], p[1] + o, p[2]) for p in P], [(j * 7 + i, j * 7 + i + 1, j * 7 + i + 8, j * 7 + i + 7) for j in range(3) for i in range(6)], col, 'cloth', [[(i * .06, j * .1), (i * .06 + .06, j * .1), (i * .06 + .06, j * .1 + .1), (i * .06, j * .1 + .1)] for j in range(3) for i in range(6)], [(0, 1 if o else -1, .1)] * 28) for o in (0, .02)]; s.tube([(0, .02, .40), (0, .25, .44), (0, .27, .66)], .018, BLACK, 'gloss')
            for i in (-1, 1): s.tube([(i * .22, .05, .42), (i * .28, .05, .46), (i * .28, .03, .64)], .012, BLACK, 'gloss', 5); s.box(i * .28, 0, .64, .06, .24, .025, BLACK, 'gloss')

    def screen(s, x, y, z, w=.54, a=0., name='scr', on=.9):
        """モニター。画面は手前(−y)向き"""
        with s.at(x, y, a, z): h = w * .60; s.box(0, .012, .12, w, .024, h, BLACK, e=.004); s.card(0, 0, .13, w - .02, h - .02, name, glow=on if on else 0.); s.box(0, .05, .0, .05, .025, .2, BLACK, e=0); s.box(0, .04, 0, .22, .17, .012, BLACK, e=0); s.box(w * .44, -.004, .124, .006, .003, .003, GREEN, e=0, glow=.8); s.tube([(0, .075, .16), (.03, .12, .04), (.06, .20, .006)], .004, BLACK, 'gloss', 4)

    def pos(s, x, y, z, a=0.):
        """レジ: 画面・引き出し・伝票の印刷機・カード端末"""
        with s.at(x, y, a, z): s.box(0, 0, 0, .40, .42, .10, CHAR, e=.006); s.box(0, -.212, .03, .10, .004, .02, STEEL, 'metal', e=0); s.box(0, -.02, .10, .06, .06, .14, BLACK); s.screen(0, -.02, .10, .36, 0, 'scr:2', .8); s.box(.34, .02, 0, .14, .18, .13, BLACK, e=.012); s.box(.34, -.05, .13, .09, .002, .07, WHITE, e=0); s.box(-.32, -.10, 0, .08, .15, .05, CHAR, e=.01); s.box(-.32, -.065, .05, .06, .05, .002, (.5, .7, .8), e=0, glow=.7); [s.box(-.342 + (k % 3) * .022, -.115 - (k // 3) * .016, .05, .015, .011, .004, LGREY if k < 9 else (RED, MUSTARD, GREEN)[k - 9], e=0) for k in range(12)]; s.cyl(.06, .10, .10, .012, .34, CHAR, n=6); s.box(.06, .13, .42, .20, .03, .09, BLACK, e=.006); s.q((.15, .147, .432), (-.03, .147, .432), (-.03, .147, .50), (.15, .147, .50), (.45, .85, .95), cell=9, glow=.8); s.box(-.18, .06, .10, .05, .05, .10, BLACK, e=.006); s.tube([(-.18, .06, .20), (-.18, -.02, .24), (-.18, -.06, .22)], .016, BLACK, 'gloss'); s.tube([(-.18, .08, .13), (-.24, .14, .04), (-.22, .20, .01), (-.05, .21, .03)], .004, BLACK, 'gloss', 4); s.tube([(.34, .11, .03), (.30, .18, .01), (.12, .21, .02)], .004, BLACK, 'gloss', 4); s.box(-.46, -.02, 0, .16, .22, .02, CHAR, 'gloss', e=.006)

    def plant(s, x, y, h=1.5, kind=0, pot=CREAM, r=.16, z=0.):
        """0=フィカス(幹と葉の茂み) 1=モンステラ・ドラセナ(長い葉) 2=小さな鉢"""
        R = s.r; pz = .06 if kind < 2 else z; ph = r * 2. if kind < 2 else r * 1.3
        with s.at(x, y, R.uniform(0, 6), pz):
            s.turn(0, 0, 0, [(r * .72, 0), (r * .95, ph * .8), (r, ph), (r * .9, ph)], pot, 'gloss' if kind else 'conc', 14); s.add([(r * .88 * math.cos(i * math.tau / 10), r * .88 * math.sin(i * math.tau / 10), ph - .02) for i in range(10)], [tuple(range(10))], lin('#2a1d14')); g = [lin(c) for c in ('#2f5a2c', '#3d6b34', '#264a28', '#55803f')]
            if kind == 2: s.asset('plant_narrow', 0, 0, ph - .03, 0, (h - ph) / .30 * .9, dict(leaf1=(g[0], 'gloss'), leaf3=(g[3], 'gloss'))); return
            if kind == 1 and h > .8 and R.random() < .6: s.asset('plant_broad', 0, 0, ph - .04, 0, min((h - ph) / .67, 1.25), dict(leaf1=(g[0], 'gloss'), leaf2=(g[1], 'gloss'), stem=(g[2], 'gloss'))); return
            if kind == 0:
                s.tube([(0, 0, ph - .03), (.02, .01, h * .45), (-.01, .03, h * .62)], .016, lin('#5a4632'), 'wood', 6)
                for _ in range(int(60 + h * 25)): t = R.uniform(0, 6.3); e = R.uniform(-1.2, 1.4); q = (h - ph) * .30 * R.uniform(.5, 1.); u = np.array([math.cos(t) * math.cos(e) * .8, math.sin(t) * math.cos(e) * .8, math.sin(e)]); c = np.array([0, 0, h * .74]) + u * q; w = np.array([-math.sin(t), math.cos(t), R.uniform(-.4, .4)]) * .038; o = u * .06 + np.array([0, 0, -.05]); s.add([tuple(c - o), tuple(c + w), tuple(c + o * 1.2), tuple(c - w)], [(0, 1, 2, 3)], R.choice(g), 'gloss')
            else:
                for _ in range(22 if kind == 1 else 14):
                    t = R.uniform(0, 6.3); l = (h - ph) * R.uniform(.55, 1.) * (1 if kind == 1 else .9); sp = R.uniform(.12, .55); u = np.array([math.cos(t), math.sin(t), 0]); w = np.array([-math.sin(t), math.cos(t), 0]) * (.045 if kind == 1 else .02); P = []; c = R.choice(g)
                    for k in range(5): f = k / 4; b = np.array([0, 0, ph - .02]) + u * l * sp * f ** 1.4 + UP * l * (f - .45 * f ** 3 * sp * 1.6); g_ = math.sin(math.pi * min(.97, f * .85 + .12)); P += [tuple(b - w * g_), tuple(b + w * g_)]
                    s.add(P, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(4)], c, 'gloss')

    # ---- 壁ぎわ・売場の什器
    def shelves(s, x0, x1, y, z0, z1, rows, d=.30, col=OAK, m='wood', back=None, bay=.9, led=0., t=.024, tint=(1, .88, .68), top=True):
        """壁ぎわの棚(壁の座標で。奥=y、手前へ d)。段の (底の高さ, すき間) を返す"""
        n = max(1, round((x1 - x0) / bay)); b = (x1 - x0) / n; g = (z1 - z0) / rows
        s.q((x0, y - .008, z0), (x1, y - .008, z0), (x1, y - .008, z1), (x0, y - .008, z1), back or tuple(v * .8 for v in col), m, cell=.45)
        for i in range(n + 1): s.box(x0 + i * b, y - d / 2, z0, t, d, z1 - z0, col, m, e=.002, skip='kb')
        out = []
        for k in range(rows + (1 if top else 0)):
            z = z0 + k * g; s.box((x0 + x1) / 2, y - d / 2, z, x1 - x0, d - .004, t, col, m, e=.002, skip='klr')
            if k < rows: out.append((z + t, g - t))
            if led and k: s.strip(x0 + .03, x1 - .03, y - d + .035, z - .001, led, tint)
        return out, [(x0 + i * b + t / 2 + .004, x0 + (i + 1) * b - t / 2 - .004) for i in range(n)]

    def bookcase(s, x0, x1, y, z0, z1, rows, d=.26, col=OAK, led=0., face=.05, bay=.9, base=None, m='wood', full=.97):
        rs, bs = s.shelves(x0, x1, y, z0, z1, rows, d, col, m, led=led, bay=bay); [s.books(a, b - (s.r.random() < .25) * .12, y - d + .05, z, g - .02, face=face if k else .5, full=full) for k, (z, g) in enumerate(rs) for a, b in bs]
        if base: s.box((x0 + x1) / 2, y - d / 2 - .02, .06, x1 - x0, d + .04, z0 - .06, col, m)

    def gondola(s, x, y, w, h=1.35, rows=4, group='snack', a=0., col=WHITE, end=None, two=True, sizes=(.07, .14), rail='rail', head=None):
        """両面の陳列棚(ゴンドラ)。有孔の背板・傾いた値札・エンド"""
        with s.at(x, y, a, .06):
            s.box(0, 0, 0, w, .80 if two else .42, .12, CHAR, e=.004); s.box(0, 0, .12, w, .03, h - .12, col, e=0); [s.box(i * w / 2, 0, .0, .035, .05, h + .02, col) for i in (-1, 1)]; g = (h - .14) / rows
            for q in (0, math.pi) if two else (0,):
                with s.at(0, 0, q):
                    for k in range(rows):
                        z = .13 + k * g; d = .38 if k == 0 else .32; s.box(0, -d / 2 - .015, z, w - .03, d, .02, col, skip='kb', e=.003); s.q((-w / 2 + .02, -d - .022, z - .018), (w / 2 - .02, -d - .022, z - .018), (w / 2 - .02, -d - .016, z + .022), (-w / 2 + .02, -d - .016, z + .022), (1, 1, 1), 'print', cell=9, uvr=(lambda c: (c[0], c[1], c[0] + (c[2] - c[0]) * min(1, w / 2.4), c[3]))(s.cell(rail)))
                        s.row(-w / 2 + .03, w / 2 - .03, -d + .005, z + .02, g - .05, group, sizes, .16)
                        if s.r.random() < .8: s.card(s.r.uniform(-w / 2 + .2, w / 2 - .2), -d - .03, z - .05, .13, .09, 'pop')
            if head: s.card(0, -.03, h + .02, min(w, 1.3), .24, head, col)
            if end:
                for q in (-1, 1):
                    with s.at(q * (w / 2 + .02), 0, q * math.pi / 2): s.box(0, -.16, 0, .78, .34, .14, CHAR); s.box(0, -.01, .14, .78, .02, h + .05, col, e=0); [(s.box(0, -.16, .14 + k * g, .76, .32, .02, col, skip='kb', e=.003), s.row(-.36, .36, -.30, .16 + k * g, g - .05, end, sizes, .16)) for k in range(rows)]; s.card(0, -.04, h + .02, .74, .22, 'pop')

    def fridge(s, x0, x1, y, h=2.0, rows=5, fill='pet', col=CHAR, doors=True, head='cat:2', d=.62):
        """冷蔵の壁面ケース(壁の座標)。棚の奥と縦の光、ガラス扉と取っ手"""
        w = x1 - x0; n = max(1, round(w / .72)); q = w / n; y0 = y - d; s.box((x0 + x1) / 2, y - d / 2, .06, w, d, .16, col, e=.01); s.box((x0 + x1) / 2, y - d / 2, h, w, d, .28, col, e=.01); s.card((x0 + x1) / 2, y0 - .004, h + .04, min(w * .8, 1.6), .20, head, glow=.8); s.q((x0, y - .03, .22), (x1, y - .03, .22), (x1, y - .03, h), (x0, y - .03, h), (.80, .88, .92), cell=9, glow=.55); [s.box(x, y - d / 2, .22, .03, d, h - .22, WHITE, skip='kb') for x in (x0 + .015, x1 - .015)]; g = (h - .26) / rows
        s.box((x0 + x1) / 2, y0 + .06, h - .03, w - .06, .03, .02, COOL, glow=2.0, e=0); [s.lite(x0 + (i + .5) * q, y0 + .10, h - .08, .30, (0, .3, -1), 85, COOL) for i in range(n)]
        for k in range(rows):
            z = .24 + k * g; s.box((x0 + x1) / 2, y - d / 2 + .04, z, w - .06, d - .12, .014, STEEL, 'metal', e=0, skip='kb'); s.q((x0 + .03, y0 + .092, z - .014), (x1 - .03, y0 + .092, z - .014), (x1 - .03, y0 + .092, z + .022), (x0 + .03, y0 + .092, z + .022), (1, 1, 1), 'print', cell=9, uvr=s.cell('rail'))
            if fill == 'pet': s.pet(x0 + .05, x1 - .05, y0 + .11, z + .015, min(.23, g - .05)); s.pet(x0 + .05, x1 - .05, y0 + .20, z + .015, min(.23, g - .05)) if k > 2 else None
            else: s.row(x0 + .05, x1 - .05, y0 + .11, z + .015, g - .07, fill, (.10, .16), .2)
        if doors:
            s.q((x0, y0 + .02, .24), (x1, y0 + .02, .24), (x1, y0 + .02, h), (x0, y0 + .02, h), (.9, .95, .95), 'glass', cell=9)
            for i in range(n + 1): s.box(x0 + i * q, y0 + .015, .22, .045, .03, h - .22, col, e=.004)
            [s.tube([(x0 + (i + .88) * q, y0 - .03, .85), (x0 + (i + .88) * q, y0 - .03, 1.45)], .010, STEEL) for i in range(n)]

    def case(s, x, y, w, d=.6, h=1.15, a=0., body=OAK, m='wood', fill=None, rows=2, glow=.35, zb=.45):
        """ガラスの対面ショーケース。fill(部屋, x0, x1, 前面y, z) が中身を並べる"""
        with s.at(x, y, a, .06):
            s.box(0, 0, 0, w - .06, d - .06, .08, BLACK); s.box(0, 0, .08, w, d, zb - .08, body, m, e=.008); s.box(0, 0, h - .03, w, d, .03, STEEL, 'metal', e=.004); g = (h - zb - .03) / rows; s.q((-w / 2, d / 2 - .02, zb), (w / 2, d / 2 - .02, zb), (w / 2, d / 2 - .02, h), (-w / 2, d / 2 - .02, h), CHAR, cell=9)
            for k in range(rows): z = zb + k * g; s.box(0, .02, z, w - .03, d - .06, .012, WHITE if k == 0 else (.8, .85, .85), 'gloss', e=0, skip='kb'); fill and fill(s, -w / 2 + .05, w / 2 - .05, -d / 2 + .07, z + .012)
            s.strip(-w / 2 + .03, w / 2 - .03, -d / 2 + .05, h - .03, glow, SOFT, (0, .35, -1)); s.q((-w / 2, -d / 2, zb), (w / 2, -d / 2, zb), (w / 2, -d / 2, h - .03), (-w / 2, -d / 2, h - .03), (.92, .96, .95), 'glass', cell=9); [s.box(i * (w / 2 - .008), -d / 2 + .008, zb, .016, .016, h - zb, STEEL, 'metal', e=0) for i in (-1, 1)]

    def bread(s, x0, x1, y, z, d=.34, kind=None):
        """パンを1列ずつ並べる"""
        R = s.r; k = R.randrange(5) if kind is None else kind; c = [lin(q) for q in ('#a8642c', '#c08440', '#8a4c22', '#cf9a55', '#b87838')]; sz = [(.05, .04, .05), (.075, .045, .055), (.045, .045, .06), (.10, .05, .07), (.04, .15, .05)][k]; x = x0 + sz[0]
        while x < x1 - sz[0] * .9:
            for yy in np.arange(y + sz[1], y + d - sz[1] * .8, sz[1] * 2.15): s.blob(x + R.uniform(-.006, .006), yy, z, sz[0], sz[1], sz[2] * R.uniform(.9, 1.1), tuple(v * R.uniform(.82, 1.12) for v in c[(k + R.randrange(2)) % 5]), 'gloss', 8)
            x += sz[0] * 2.12

    def tray(s, x, y, z, w=.40, d=.34, kind=None, tag=True, basket=True):
        s.box(x, y, z, w, d, .02, lin('#9a7448') if basket else BIRCH, 'cloth' if basket else 'wood', e=0); [s.box(x, y + q * d / 2, z, w, .012, .045, lin('#8a6238'), 'cloth', e=0) for q in (-1, 1)] if basket else None; s.bread(x - w / 2 + .02, x + w / 2 - .02, y - d / 2 + .02, z + .02, d - .03, kind)
        if tag: s.card(x, y - d / 2 - .012, z + .005, .10, .065, 'pop')

    def espresso(s, x, y, z, a=0., col=STEEL):
        """エスプレッソマシンとミル"""
        with s.at(x, y, a, z):
            s.box(0, .04, .10, .74, .44, .34, col, 'metal', e=.02); s.box(0, 0, .0, .70, .50, .08, CHAR, 'gloss', e=.01); [s.cyl(i * .30, j * .18, .0, .02, .02, BLACK, n=6) for i in (-1, 1) for j in (-1, 1)]; s.box(0, -.10, .44, .72, .30, .02, STEEL, 'metal'); [s.cup(-.28 + k * .08, -.10 + j * .10, .46, saucer=False, r=.032) for k in range(8) for j in range(2)]
            s.box(0, -.188, .34, .66, .012, .07, BLACK, 'gloss', e=0); [s.turn_y(q, -.20, .375, .022, .014, WHITE, 'paint', 12) for q in (-.05, .05)]; [s.box(q, -.2085, .372, .003, .002, .018, RED, e=0) for q in (-.05, .05)]; [s.box(q + k * .028, -.197, .37, .018, .006, .010, WHITE, e=0, glow=.8) for q in (-.26, .17) for k in range(4)]; [s.turn_y(q, -.20, .33, .020, .03, BLACK, 'gloss', 8) for q in (-.345, .345)]
            for i in (-.2, .2): s.cyl(i, -.20, .22, .036, .06, STEEL, 'metal', n=12); s.tube([(i, -.20, .235), (i, -.36, .215)], .013, BLACK, 'gloss'); s.cup(i, -.20, .082, saucer=False, r=.034)
            [s.tube([(i, -.20, .32), (i * 1.05, -.27, .26), (i * 1.05, -.27, .12)], .006, STEEL, n=5) for i in (-.34, .34)]
            for i in (.56, .78): s.box(i, 0, 0, .17, .26, .30, BLACK if i < .6 else col, 'gloss', e=.02); s.turn(i, 0, .30, [(.05, 0), (.095, .13), (.095, .19)], lin('#3a2416'), 'gloss', 12); s.cyl(i, 0, .49, .098, .012, BLACK, 'gloss', n=12); s.tube([(i, -.13, .12), (i, -.23, .11)], .012, BLACK)

    def lantern(s, x, y, z, i=0, r=.15, h=.40):
        """赤ちょうちん。z=下端"""
        s.cyl(x, y, z, r * .55, .03, BLACK, n=14); s.turn(x, y, z + .03, [(r * .55, 0), (r * .92, h * .18), (r, h * .5), (r * .92, h * .82), (r * .55, h)], (1, .85, .75), 'print', 20, False, .95, uvr=s.cell(f'lantern:{i}')); s.cyl(x, y, z + .03 + h, r * .55, .03, BLACK, n=14); s.cyl(x, y, z + h + .06, .004, max(.02, s.hc - z - h - .06), BLACK, n=4, cap=False); s.lite(x, y, z - .05, .16, col=(1., .42, .22)); s.lite(x, y - r - .08, z + h / 2, .10, col=(1., .42, .22))

    def noren(s, x0, x1, y, z, h=.45, i=0, rod=WALNUT):
        """のれん。布のたるみをつける"""
        c = s.cell(f'noren:{i}'); w = x1 - x0; rep = max(1, round(w / (h * (c[2] - c[0]) / (c[3] - c[1])))); n = 8 * rep; P = [(x0 + w * k / n, y - .012 * math.sin(k * 1.55) * (1 - j * .8), z + h * j) for j in (0, 1) for k in range(n + 1)]; s.add(P, [(k, k + 1, k + n + 2, k + n + 1) for k in range(n)], (1, 1, 1), 'print', [[(c[0] + (c[2] - c[0]) * (k % 8 + a) / 8, (c[1], c[3])[b]) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))] for k in range(n)], [(.2 * math.cos(k * 1.55), -1, 0) for _ in (0, 1) for k in range(n + 1)]); s.tube([(x0 - .06, y, z + h), (x1 + .06, y, z + h)], .014, rod, 'wood')

    def hood(s, x, y, w, d=.7, z=1.95):
        """厨房のステンレスの排気フード"""
        t = min(s.hc, z + .55); a, b = w / 2, d / 2; P = [(x - a, y - b, z), (x + a, y - b, z), (x + a, y + b, z), (x - a, y + b, z), (x - a, y - b, z + .12), (x + a, y - b, z + .12), (x + a, y + b, z + .12), (x - a, y + b, z + .12), (x - a * .8, y, t), (x + a * .8, y, t), (x + a * .8, y + b, t), (x - a * .8, y + b, t)]; s.add(P, [(0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7), (4, 5, 9, 8), (5, 6, 10, 9), (7, 4, 8, 11)], STEEL, 'metal'); s.strip(x - a + .1, x + a - .1, y, z + .02, .5, SOFT, (0, -.1, -1))

    def kitchen(s, x0, x1, y, z=.85, stock=True):
        """ガス台・寸胴・調理道具・調味料(y=台の中心)"""
        w = x1 - x0; s.box((x0 + x1) / 2, y, .06, w, .62, z - .06, STEEL, 'metal', e=.01); [s.box(x, y - .315, .30, .03, .012, .42, IRON, 'metal', e=0) for x in np.arange(x0 + .4, x1, .6)]; [s.turn_y(x, y - .325, z - .06, .022, .025, BLACK, 'gloss', 8) for x in np.arange(x0 + .15, x1 - .1, .23)]; x = x0 + .3
        while x < x1 - .2:
            s.turn(x, y, z, [(.15, 0), (.15, .025), (.10, .035)], BLACK, 'metal', 12)
            if stock: h = s.r.choice((.34, .40, .22)); s.turn(x, y, z + .03, [(.17, 0), (.175, h), (.185, h + .008)], STEEL, 'metal', 18, s.r.random() < .6); [s.tube([(x + i * .175, y - .04, z + h * .8), (x + i * .215, y, z + h * .8), (x + i * .175, y + .04, z + h * .8)], .007, STEEL, n=4) for i in (-1, 1)]
            else: s.turn(x, y, z + .03, [(.06, 0), (.15, .05), (.16, .06)], IRON, 'metal', 14, False); s.tube([(x + .15, y - .02, z + .08), (x + .36, y - .06, z + .11)], .012, BLACK)
            x += .46

    def bowls(s, x0, x1, y, z, col=WHITE, r=.075, n=6):
        for x in np.arange(x0 + r, x1 - r * .5, r * 2.25): [s.turn(x, y, z + k * .026, [(r * .4, 0), (r * .9, r * .5), (r, r * .72)], col, 'gloss', 10, k == n - 1) for k in range(s.r.randint(2, n))]

    def condiments(s, x, y, z):
        """卓上の調味料と箸立て"""
        s.box(x, y, z, .30, .13, .012, lin('#4a2c1a'), 'wood', e=0); [s.turn(x - .11 + k * .055, y, z + .012, [(.02, 0), (.022, .06), (.012, .085), (.012, .10)], c, 'gloss', 8) for k, c in enumerate((lin('#2a1510'), lin('#b3261c'), lin('#e8e2d0')))]; [s.turn(x - .11 + k * .055, y, z + .108, [(.014, 0), (.014, .012), (.005, .020)], c, 'gloss', 8) for k, c in enumerate((RED, BLACK, STEEL))]; s.near(x, y) and (s.box(x + .20, y, z, .09, .12, .07, STEEL, 'metal', e=.006), s.box(x + .20, y - .01, z + .066, .06, .09, .014, WHITE, 'cloth', e=.004)); s.cyl(x + .09, y, z + .012, .034, .10, lin('#7a4a28'), 'wood', n=10, cap=False); [s.tube([(x + .09 + s.r.uniform(-.02, .02), y + s.r.uniform(-.02, .02), z + .03), (x + .09 + s.r.uniform(-.035, .035), y + s.r.uniform(-.03, .03), z + .23)], .0035, s.r.choice((BIRCH, OAK)), 'paint', 4) for _ in range(9)]

    # ---- 明るさの焼き込み
    def bake(s):
        """面ごとの明るさ = 天井・壁の照り返し x すみの暗さ + 照明器具からの直接光(影つき)。平均が s.key になるよう全体をそろえ、明るすぎる所は抑える"""
        P, N = np.array(s.SP), np.array(s.SN); n = len(P); N[np.linalg.norm(N, axis=1) < 1e-6] = (0., 0., 1.); CS = np.array(s.CS); LP, LA, LC, LW, LT = (np.array(v, float) for v in zip(*s.L))
        ao = np.ones(n); tree = None
        if bpy:
            from mathutils import Vector
            from mathutils.bvhtree import BVHTree
            tree = BVHTree.FromPolygons(s.V, [f for f, o in zip(s.F, s.OP) if o])
        K = np.zeros((n, len(LP)))
        for j in range(len(LP)):
            d = LP[j] - P; r2 = (d * d).sum(1); r = np.sqrt(r2); c = np.clip((N * d).sum(1) / (r + 1e-6), 0, 1); k = c / (r2 + .06)
            if LC[j] > -1.5: g = -(d @ LA[j]) / (r + 1e-6); k *= np.clip((g - LC[j]) / (1 - LC[j]) * 2.2, 0, 1)
            K[:, j] = k * LW[j]
        if tree:
            tot = K.sum(1) + 1e-9; m = min(4, len(LP)); top = np.argpartition(-K, m - 1, 1)[:, :m]; Pv, Nv = P + N * .006, N
            tilt = [(0., 0., 1.), (.8, 0., .6), (-.4, .69, .6), (-.4, -.69, .6)]; ray = tree.ray_cast
            for i in range(n):
                o = Vector(Pv[i])
                for j in top[i]:
                    if K[i, j] > .10 * tot[i] and K[i, j] > .01:
                        d = LP[j] - Pv[i]; r = math.sqrt(d @ d)
                        if r > .12 and ray(o, Vector(d / r), r - .10)[0] is not None: K[i, j] *= .10
                nx, ny, nz = Nv[i]; ux, uy = (1., 0.) if abs(nx) < .8 else (0., 1.); tx, ty, tz = uy * nz, -ux * nz, ux * ny - uy * nx; l = math.sqrt(tx * tx + ty * ty + tz * tz); tx, ty, tz = tx / l, ty / l, tz / l; bx, by, bz = ny * tz - nz * ty, nz * tx - nx * tz, nx * ty - ny * tx; q = 0.
                for a, b, c in tilt: t = ray(o, Vector((tx * a + bx * b + nx * c, ty * a + by * b + ny * c, tz * a + bz * b + nz * c)), .9)[3]; q += 1. if t is None else t / .9
                ao[i] = q / 4
        E = K @ (LT * 1.); ln = np.array([len(f) for f in s.F]); f0 = np.concatenate([[0], np.cumsum(ln)[:-1]]); fs = CS[f0]; V = np.array(s.V); a = np.array([[f[0], f[1], f[2], f[-1]] for f in s.F]); area = .5 * np.linalg.norm(np.cross(V[a[:, 2]] - V[a[:, 0]], V[a[:, 3]] - V[a[:, 1]]), axis=1); G = np.array(s.G); C = np.array(s.C); see = (G == 0) & (V[a[:, 0]][:, 2] < s.hc + .01) & (V[a[:, 0]][:, 1] > .05)
        w = area * see; bounce = (E[fs] * C * w[:, None]).sum(0) / w.sum(); mean = E[fs][see].mean(); amb = (bounce / max(bounce.mean(), 1e-6) * .6 + .4) * (E[fs] * w[:, None]).sum() / w.sum() / 3 * s.amb * 2.2       # 照り返しは部屋の色に少し染まる
        E += amb * (.78 + .22 * N[:, 2:3]) * (ao[:, None] ** 1.3); lum = (E[fs] * C).mean(1); E *= s.key / ((lum * w).sum() / w.sum()); y = E.max(1); k = .85; mx = 1.7; y2 = np.where(y > k, k + (mx - k) * (1 - np.exp(-(y - k) / (mx - k))), y); E *= (y2 / np.maximum(y, 1e-6))[:, None]; L = E[CS]; g = np.repeat(G, ln); L[g > 0] = g[g > 0, None]; return L, ln


# ================================================================ 部屋(業種ごとに3種類)。窓から 1〜2m を最も細かく、奥は軽く
def counter(s, x0, x1, y, d=.62, h=.98, front=(OAK, 'wood'), top=(OAK, 'wood'), lip=.05):
    """台。前板・幅木・張り出した天板"""
    x, w = (x0 + x1) / 2, x1 - x0; s.box(x, y + .03, .06, w - .04, d - .06, .09, BLACK, e=0); s.box(x, y, .15, w, d, h - .19, front[0], front[1], us=front[2] if len(front) > 2 else (1, 1)); s.box(x, y - lip / 2, h - .04, w + lip, d + lip, .04, *top[:2], e=.006)


def slats(s, x0, x1, y, z0, z1, col=OAK, step=.075, w=.035): [s.box(x, y, z0, w, .03, z1 - z0, col, 'wood', e=0, skip='kbt') for x in np.arange(x0 + w / 2, x1, step)]


def shoes(s, x, y, z, col, a=0.):
    for q in (-.055, .055):
        with s.at(x + q, y, a, z): s.box(0, 0, 0, .085, .27, .022, s.r.choice((WHITE, BLACK, CREAM)), e=.004); s.loft([(0, 0, .02, .042, .13), (0, .02, .05, .042, .11), (0, .06, .09, .036, .06)], col, 'gloss', 10); [s.tube([(-.022, -.03 + k * .025, .062 + k * .010), (.022, -.03 + k * .025, .062 + k * .010)], .003, WHITE, 'paint', 3) for k in range(4)]


def bag(s, x, y, z, col, w=.32, h=.24): s.box(x, y, z, w, .13, h, col, 'gloss', e=.025); s.box(x, y - .066, z + h * .52, w * .92, .006, h * .42, tuple(v * .85 for v in col), 'gloss', e=0); s.tube([(x + math.cos(t) * w * .28, y, z + h + math.sin(t) * h * .55) for t in np.linspace(0, math.pi, 9)], .009, tuple(v * .7 for v in col), 'gloss', 6); s.box(x, y - .074, z + h * .50, .05, .008, .03, BRASS, 'metal', e=0); [s.blob(x + q * w * .28, y - .066, z + h - .02, .009, .006, .014, BRASS, 'metal', 6) for q in (-1, 1)]


def tablebooks(s, x, y, w, d, col, h=.72, m='wood'):
    """平積みの台"""
    s.box(x, y, .06, w - .10, d - .10, .10, BLACK); s.box(x, y, .16, w, d, h - .16, col, m, e=.012); nx, ny = int(w / .165), int(d / .22)
    for i in range(nx):
        for j in range(ny):
            if s.r.random() < .95: s.stack(x - w / 2 + (i + .5) * w / nx, y - d / 2 + (j + .5) * d / ny, h, s.r.randint(1, 7) if y < 1.6 else 1, s.r.choice(('cover', 'mag')), s.r.uniform(.03, .20))
    [s.card(x + s.r.uniform(-.4, .4) * w, y - d / 2 - .012, h + .02, .16, .11, 'pop') for _ in range(2)]


def deskset(s, x, y, a=0., scr=2, w=1.4, papers=1):
    """1人分の机の上: モニター・キーボード・書類・湯のみ・電話・配線"""
    with s.at(x, y, a, .78):
        on = lambda: s.r.choice((.8, .8, .8, 0))
        if scr == 2: s.screen(-.30, .10, 0, .52, .12, on=on()); s.screen(.27, .10, 0, .52, -.12, on=on())
        else: s.screen(0, .10, 0, .56, on=on())
        s.box(-.02, -.14, 0, .42, .14, .018, BLACK, top='keys', e=0); s.blob(.28, -.14, 0, .03, .05, .03, BLACK, n=6); s.tube([(.28, -.09, .008), (.24, .02, .006), (.10, .12, .006), (.06, .30, .006), (.06, .34, -.25)], .004, BLACK, 'gloss', 4)
        for _ in range(s.r.randint(papers, papers + 2)): s.box(s.r.choice((-1, 1)) * s.r.uniform(.42, w / 2 - .16), s.r.uniform(-.15, .10), 0, .21, .29, s.r.uniform(.008, .07), lin('#e9e7e0'), e=0)
        s.cyl(s.r.uniform(.40, .55), -.18, 0, .037, .09, s.r.choice((WHITE, NAVY, MUSTARD, RED)), 'gloss', n=9)
        if s.r.random() < .5: s.box(-w / 2 + .15, .12, 0, .16, .20, .05, CHAR, 'gloss', e=.012); s.box(-w / 2 + .11, .12, .05, .05, .20, .03, BLACK, 'gloss', e=.012); [s.box(-w / 2 + .16 + (k % 3) * .02, .07 + (k // 3) * .025, .05, .014, .017, .004, LGREY, e=0) for k in range(9)]       # 電話
        if s.r.random() < .5: s.cyl(w / 2 - .12, .16, 0, .035, .10, BLACK, 'gloss', n=8, cap=False); [s.tube([(w / 2 - .12, .16, .02), (w / 2 - .12 + s.r.uniform(-.04, .04), .16 + s.r.uniform(-.03, .03), .17)], .004, s.r.choice((RED, NAVY, BLACK, MUSTARD)), 'gloss', 4) for _ in range(4)]


def office(s, v):
    W = s.W
    if v == 0:                                                                # 商社ふう: システム天井、島の机、布の仕切り
        s.shell((lin('#5d666e'), 'cloth'), (lin('#c9ccca'), 'paint'), (WHITE, 'paint'), (lin('#c4c5c2'), 'paint'), base=CHAR, part=False); s.grid(); s.key = .23; s.amb = .45; s.ac(3., 2.24); s.bits()
        for x in (1.28, 4.48):
            for y in (1.28, 3.2, 4.48): s.panel(x, y, 1.24, .26, 1.2, col=COOL)
        for y in (1.75, 3.75):
            s.box(W / 2, y, .74, W - .02, 1.42, .03, lin('#cfcdc6'), 'paint'); s.box(W / 2, y, .50, W, .03, .62, lin('#6e8794'), 'cloth'); [s.box(x, y, .06, .05, 1.3, .68, STEEL, 'metal') for x in np.arange(.75, W, 1.5)]
            for i in range(4):
                x = .75 + i * 1.5
                for f in (1, -1): deskset(s, x + s.r.uniform(-.06, .06), y - f * .38, 0 if f > 0 else math.pi, s.r.choice((1, 2))); s.office_chair(x + s.r.uniform(-.12, .12), y - f * .92, (math.pi if f > 0 else 0) + s.r.uniform(-.4, .4), CHAR); i % 2 and s.box(x + .52, y - f * .35, .08, .40, .5, .56, LGREY)
        with s.wall('B'):
            for i in range(7): x = .43 + i * .86; s.box(x, -.23, .06, .84, .42, 1.06, lin('#c2c4c2'), e=.006); s.box(x, -.445, .10, .006, .004, .98, CHAR, e=0); [s.box(x + q * .05, -.45, .55, .012, .012, .12, STEEL, 'metal', e=0) for q in (-1, 1)]; i not in (2, 3) and s.books(x - .40, x + .38, -.36, 1.12, .32, (.05, .08), .24)
            s.card(2.15, -.012, 1.35, 1.7, .9, 'white', STEEL); s.card(4.6, -.02, 2.0, .3, .3, 'clock'); s.card(5.4, -.02, 1.6, .5, .7, 'poster', LGREY); s.box(1.75, -.24, 1.12, .5, .4, .32, LGREY, e=.02); s.box(1.75, -.445, 1.32, .30, .01, .07, BLACK, e=0)
        s.plant(.25, 5.0, 1.6, 0, WHITE); s.plant(3.0, .38, .55, 1, WHITE, .11)
    elif v == 1:                                                              # IT系: 天井を張らず、木の大机・向かい合うソファ・ガラスの会議室・緑
        s.shell((OAK, 'plank', (1.2, .15)), (lin('#5a6a64'), 'paint'), (CREAM, 'paint'), (lin('#4a4b4d'), 'conc'), s.H - .22, base=BLACK, part=False); s.skeleton(); s.key = .19; s.bits(False)
        for y in (1.55, 3.0): z = s.hc - .62; s.box(W / 2, y, z, W, .05, .06, BLACK, e=0); s.q((0, y + .02, z - .002), (W, y + .02, z - .002), (W, y - .02, z - .002), (0, y - .02, z - .002), (1, 1, 1), cell=9, glow=2.); [(s.lite(x, y, z - .04, .9, (0, 0, -1), 85, SOFT), s.tube([(x, y, z + .06), (x, y, s.hc)], .003, BLACK, n=4)) for x in np.arange(.5, W, 1.)]
        s.table(1.9, 1.55, 3.0, 1.15, .72, OAK, 't')
        for x in (.8, 1.55, 2.3, 3.0):
            for f in (-1, 1): s.chair(x, 1.55 + f * .82, 0 if f > 0 else math.pi, s.r.choice((OAK, BLACK)), s.r.choice((TEAL, MUSTARD, lin('#8c8f88'), lin('#a5533a'))))
            if s.r.random() < .8: s.box(x, 1.40, .78, .31, .22, .014, STEEL, 'metal', top='keys', e=0); s.card(x, 1.51, .79, .31, .20, 'scr', glow=.8, lean=.05); s.box(x, 1.53, .785, .32, .008, .21, STEEL, 'metal', e=0); s.cup(x + .26, 1.35, .78); s.tube([(x + .15, 1.42, .785), (x + .22, 1.6, .785), (1.9, 1.65, .785)], .003, WHITE, 'paint', 4)
        s.plant(1.9, 1.66, .42, 2, WHITE, .08, z=.78)
        for x, a in ((4.45, math.pi / 2), (5.65, -math.pi / 2)): s.sofa(x, 1.55, a, 1.8, TEAL if x < 5 else lin('#3f5a5c'), back=1.15)
        s.table(5.05, 1.55, .55, 1.3, .68, OAK); s.pend(5.05, 1.55, 1.85, 'cone', MUSTARD, .5, .2); s.cup(5.0, 1.3, .74); s.stack(5.05, 1.8, .74, 3, 'mag', .02)
        y = 3.75; s.q((.1, y, .1), (3.4, y, .1), (3.4, y, 2.55), (.1, y, 2.55), (.88, .95, .94), 'glass', cell=9); [s.box(x, y, .06, .045, .05, 2.55, BLACK, 'metal', e=0) for x in (.1, .93, 1.75, 2.58, 3.4)]; [s.box(1.75, y, z, 3.3, .05, .045, BLACK, 'metal', e=0) for z in (.06, 1.05, 2.56)]        # 会議室
        s.table(1.7, 4.6, 2.2, .85, .72, WHITE, 't', 'paint'); [s.office_chair(x, 3.98, math.pi, MUSTARD) for x in (1.0, 1.75, 2.5)]; s.pend(1.7, 4.6, 2.0, 'globe', BLACK, .5, .13, SOFT)
        with s.wall('B'): s.card(1.7, -.03, 1.15, 1.35, .78, 'scr:2', BLACK, .9); slats(s, 3.5, W, -.03, .06, min(s.hc, 3.), WALNUT); s.bookcase(3.7, 5.8, -.05, .5, 2.1, 4, .28, OAK, .05, .3, 1.05)
        s.plant(3.75, 3.2, 1.9, 0, CHAR, .2); s.plant(5.6, .45, 1.2, 1, WHITE); s.plant(.35, .45, 1.0, 1, lin('#b5694a')); s.plant(3.7, .5, 1.5, 0, WHITE)
    else:                                                                     # 昔ながらの事務所: スチール机、書類の山、むき出しの蛍光灯
        s.shell((lin('#6d7d6b'), 'tile', (.30, .30)), (lin('#c6bfa8'), 'paint'), (lin('#c6bfa8'), 'paint'), (lin('#bdb9ab'), 'paint'), base=lin('#4a3a2c'), part=False); s.grid(.45, lin('#a5a194')); s.key = .19; st = lin('#7f8a86')
        for x in (1.5, 4.5):
            for y in (1.4, 3.4): s.box(x, y, s.hc - .07, 1.3, .20, .05, WHITE); [s.tube([(x - .60, y + q, s.hc - .10), (x + .60, y + q, s.hc - .10)], .016, WHITE, 'paint', 6) for q in (-.06, .06)]; s.box(x, y, s.hc - .118, 1.2, .16, .004, COOL, glow=2.2); [s.lite(x + q, y, s.hc - .14, 1., (0, 0, -1), 88, COOL) for q in (-.35, .35)]
        for x0 in (1.0, 3.9):
            for j in range(3):
                for f in (0, 1):
                    x, y = x0 + f * .74, 1.25 + j * 1.06; a = math.pi / 2 if f else -math.pi / 2; dr = (1,) if j % 2 else (-1, 1)
                    with s.at(x, y, a):                                       # 引き出しつきの机。座る側が −y
                        s.box(0, 0, .74, 1.02, .70, .03, lin('#8f968f'), 'paint'); s.box(0, .32, .16, .98, .02, .58, st); [s.box(q * .33, 0, .10, .32, .64, .62, st, e=.006) for q in dr]; [(s.box(q * .33, -.325, .14 + k * .20, .29, .008, .17, tuple(1.1 * c for c in st), e=0), s.tube([(q * .33 - .06, -.33, .25 + k * .20), (q * .33 - .055, -.35, .25 + k * .20), (q * .33 + .055, -.35, .25 + k * .20), (q * .33 + .06, -.33, .25 + k * .20)], .005, STEEL, n=4)) for q in dr for k in range(3)]; deskset(s, 0, .06, 0, 1, 1.0)
                        for k in range(3): xx = s.r.uniform(-.42, .42); [s.box(xx + s.r.uniform(-.02, .02), .22 + s.r.uniform(-.02, .02), .77 + i * .045, .22, .20, .043, s.r.choice((lin('#e6e2d6'), lin('#d9cfae'), lin('#8fa3b0'), lin('#c98f7a'))), e=0) for i in range(s.r.randint(1, 7))]
                    s.office_chair(x + (.72 if f else -.72), y, a + math.pi + s.r.uniform(-.4, .4), lin('#4a5a6a'))
        with s.wall('B'):
            for i in range(7): x = .43 + i * .86; s.box(x, -.23, .06, .84, .42, 1.78, lin('#9a9f98'), e=.006); [(s.box(x, -.445, .10 + k * .44, .78, .008, .41, lin('#a6aba4'), e=0), s.box(x, -.452, .42 + k * .44, .10, .012, .02, STEEL, 'metal', e=0), s.box(x + .25, -.45, .42 + k * .44, .10, .004, .04, WHITE, e=0)) for k in range(4)]; [s.box(x - .2 + q * .4, -.24, 1.84, .36, .34, s.r.uniform(.2, .34), lin('#a98256'), 'paint', e=.004) for q in range(2) if s.r.random() < .8]
            s.card(3., -.02, 2.22, .32, .32, 'clock')
        s.box(5.55, 4.45, .06, .62, .60, 1.02, lin('#c9c8c0'), e=.02); [s.box(5.55, 4.145, .15 + k * .17, .54, .008, .15, LGREY, e=0) for k in range(4)]; s.box(5.55, 4.42, 1.08, .56, .50, .10, CHAR, e=.02); s.box(5.40, 4.12, .95, .24, .06, .10, BLACK, e=.004); s.plant(2.8, 4.7, 1.3, 1, lin('#b5694a')); [s.box(2.75 + i * .42, .5, .06, .38, .3, .26 + .1 * i, lin('#a98256')) for i in range(2)]; s.bits()


def cafe(s, v):
    W = s.W
    if v == 0:                                                                # シアトル系: 濃い木と光る品書き、壁ぎわのベンチ、窓のカウンター席
        s.shell((lin('#5a3c28'), 'plank', (1.2, .14)), (lin('#33463d'), 'paint'), (lin('#7a4f35'), 'wood'), (lin('#2c2522'), 'paint'), base=EBONY); s.key = .13
        counter(s, 3.3, 7.0, 3.55, .7, 1.02, (WALNUT, 'wood'), (lin('#4a4642'), 'gloss')); slats(s, 3.3, 7.0, 3.18, .16, .96, WALNUT, .06, .03); s.strip(3.35, 6.95, 3.15, .97, .10, (1, .75, .48), (0, -.2, -1))
        s.case(3.95, 3.45, 1.2, .62, 1.35, body=WALNUT, zb=.72, fill=lambda q, a, b, y, z: [q.tray(a + .19 + i * .37, y + .2, z, .33, .34) for i in range(3)]); s.espresso(5.4, 3.62, 1.02); s.pos(4.78, 3.5, 1.02); [s.cup(6.5 + i * .09, 3.5, 1.02 + k * .05, saucer=False) for i in range(4) for k in range(3)]; s.turn(6.35, 3.72, 1.02, [(.09, 0), (.09, .25), (.05, .30)], STEEL, 'metal', 12)
        with s.wall('B'):
            s.q((3.2, -.01, .06), (7.1, -.01, .06), (7.1, -.01, 1.9), (3.2, -.01, 1.9), lin('#d9d2c3'), 'brick', (.20, .075), .4); s.box(5.15, -.25, .06, 3.8, .45, .90, EBONY, 'wood'); s.box(5.15, -.25, .96, 3.8, .47, .03, STEEL, 'metal')
            for z in (1.35, 1.68): s.box(5.15, -.15, z, 3.7, .26, .03, WALNUT, 'wood'); s.strip(3.35, 6.95, -.27, z, .10); s.bottles(3.4, 5.0, -.15, z + .03, .25) if z > 1.5 else s.bowls(3.4, 5.0, -.15, z + .03, CREAM, .06); s.row(5.1, 6.9, -.22, z + .03, .24, ('snack', 'can'), (.09, .12), .1)
            [s.card(3.85 + k * 1.28, -.05, 2.02, 1.2, .74, f'menu:{(0, 2, 3)[k]}', EBONY, .55) for k in range(3)]; s.card(1.55, -.03, 1.95, 2.1, .42, 'name:1', EBONY, .5); s.lite(1.5, -.8, 2.5, .8, (0, 1, -.6), 45, WARM)
        [s.pend(x, 3.35, 1.95, 'cone', lin('#b0662c'), .55, .14) for x in (3.7, 4.65, 5.6, 6.55)]
        with s.wall('L'): s.sofa(2.75, -.40, 0, 3.6, lin('#5a3a28'), True, 'gloss', .66, .95); [s.card(1.35 + i * .72, -.03, 1.45 + (i % 2) * .22, .52, .40 if i % 2 else .62, 'art' if i % 2 else 'poster', s.r.choice((EBONY, OAK))) for i in range(5)]; s.track(1.0, 4.6, -1.0, [(1.4 + i * .8, (1.4 + i * .8, 0, 1.6)) for i in range(4)], .9, tint=WARM)
        for y in (1.6, 2.7, 3.8): s.rtable(1.22, y, .30, .70, WALNUT); s.chair(1.82, y, -math.pi / 2, WALNUT, lin('#2f4a3a')); s.cup(1.15, y + .05, .76); s.plate(1.32, y - .1, .76, food=lin('#a8642c'))
        for x in (3.1, 4.6): s.rtable(x, 1.75, .36, .70, WALNUT); [s.chair(x + q * .60, 1.75, -q * math.pi / 2, WALNUT) for q in (-1, 1)]; s.cup(x, 1.7, .76); s.sugar(x + .15, 1.85, .76); s.pend(x, 1.75, 1.9, 'cone', BLACK, .45, .16)
        s.box(4.9, .42, 1.0, 3.9, .40, .045, WALNUT, 'wood', e=.01); [s.box(x, .42, .06, .05, .30, .94, BLACK, 'metal') for x in (3.05, 4.9, 6.75)]; [s.stool(x, .92, .70, OAK) for x in np.arange(3.4, 6.7, .68)]; [s.cup(x, .42, 1.045) for x in (3.6, 5.3, 6.2)]; s.plate(4.2, .42, 1.045, food=lin('#c08440')); [s.sugar(x, .52, 1.045) for x in (4.0, 5.7)]; s.stack(4.7, .42, 1.045, 2, 'cover', .02); s.box(5.05, .42, 1.045, .31, .22, .012, STEEL, 'metal', top='keys', e=0); [s.pend(x, .45, 2.0, 'bulb', BLACK, .3) for x in (3.6, 4.6, 5.6, 6.4)]
        with s.wall('R'): s.box(D - 1.75, -.02, .06, 2.7, .04, 1.0, EBONY, 'wood'); rs, bs = s.shelves(D - 2.9, D - .7, 0, 1.15, 2.45, 4, .24, WALNUT, led=.12, bay=.73, tint=WARM); [(s.row(a, b, -.21, z, g - .05, 'cosme', (.09, .11), .12) if (i + k) % 3 else s.bowls(a, b, -.12, z, CREAM, .045, 4)) for k, (z, g) in enumerate(rs) for i, (a, b) in enumerate(bs)]; s.card(D - 3.7, -.03, 1.35, .62, .86, 'poster:3', EBONY); s.track(1.6, 4.9, -1.0, [(D - 1.2, (D - 1.2, 0, 1.7)), (D - 2.3, (D - 2.3, 0, 1.7)), (2.0, (D - 3.7, 0, 1.7))], .8, tint=WARM)
        s.plant(.5, .55, 1.7, 0, CHAR, .2); s.plant(6.75, 1.9, 1.4, 1, CREAM); s.box(2.3, .55, .06, .5, .42, .5, WALNUT, 'wood'); s.row(2.07, 2.53, .36, .56, .22, 'snack', (.10, .12), .1); s.board(1.45, .55, 'menu:3', EBONY); s.bits()
    elif v == 1:                                                              # サードウェーブ: 丸く回るタイルのカウンター、コンクリート、明るい木
        s.shell((lin('#9a9892'), 'conc'), (lin('#cfc9bd'), 'conc'), (lin('#d8d3c8'), 'paint'), (lin('#8b8a86'), 'conc'), s.H - .22); s.skeleton(STEEL, False, 4.6); s.key = .20; s.amb = .4; tl = lin('#8a4a2c'); n = 15; cx, cy, r = 4.75, 4.05, 1.55; ar = lambda t, k: (cx + 1.35 * r * k * math.cos(t), cy + r * k * math.sin(t))
        for i in range(n):                                                    # だ円の弧のカウンター
            a0, a1 = (math.pi * (1.02 + .96 * (i + k) / n) for k in (0, 1)); p, q, p2, q2, p3, q3 = ar(a0, 1), ar(a1, 1), ar(a0, 1.03), ar(a1, 1.03), ar(a0, .62), ar(a1, .62)
            s.q((*p, .12), (*q, .12), (*q, .97), (*p, .97), tl, 'tile', (.075, .22), .5); s.q((*p2, .965), (*q2, .965), (*q2, 1.0), (*p2, 1.0), BIRCH, 'wood'); s.q((*p2, 1.0), (*q2, 1.0), (*q3, 1.0), (*p3, 1.0), BIRCH, 'wood', cell=.6); s.q((*p, .06), (*q, .06), (*q, .12), (*p, .12), BLACK)
        s.espresso(4.0, 2.86, 1.0, 0, WHITE); s.pos(5.35, 2.85, 1.0); s.tray(5.95, 3.1, 1.0, .46, .3, 3, False); [(s.turn(4.85 + i * .12, 2.78, 1.0, [(.05, 0), (.055, .08), (.02, .11), (.05, .18)], lin('#4a2c18') if i else (.75, .8, .8), 'gloss', 12)) for i in range(2)]
        z = s.hc - .75; s.box(cx, 3.2, z, 3.9, .06, .05, BLACK); s.box(cx, 3.2, z - .006, 3.8, .05, .006, SOFT, glow=2.1); [(s.lite(cx + q, 3.2, z - .05, .8, (0, 0, -1), 80, SOFT), s.tube([(cx + q, 3.2, z + .05), (cx + q, 3.2, s.hc)], .003, BLACK, n=4)) for q in (-1.5, -.5, .5, 1.5)]
        with s.wall('B'):
            s.box(4.75, -.25, .06, 4.2, .45, .88, BIRCH, 'wood'); s.box(4.75, -.25, .94, 4.25, .48, .035, STEEL, 'metal'); [s.box(x, -.48, .12, .004, .006, .76, BLACK, e=0) for x in np.arange(3.2, 6.8, .6)]
            for z in (1.42, 1.80): s.box(4.75, -.14, z, 4.1, .24, .028, BIRCH, 'wood'); s.strip(2.8, 6.7, -.24, z, .12, SOFT)
            s.row(2.8, 4.2, -.2, 1.45, .24, 'cosme', (.10, .12), .08, full=.9); s.bowls(4.4, 6.6, -.14, 1.45, WHITE, .055, 5); s.bowls(3.4, 6.0, -.14, 1.83, lin('#8d8a80'), .07, 3); s.card(5.9, -.03, 2.2, 1.2, .78, 'menu:1', BIRCH, .35); s.card(3.5, -.03, 2.35, 2.3, .43, 'name:2')
        with s.wall('L'): s.box(2.6, -.25, .06, 4.2, .48, .40, BIRCH, 'wood', e=.01); s.box(2.6, -.25, .46, 4.1, .44, .06, lin('#8c8f84'), 'cloth', e=.02); s.box(2.6, -.05, .60, 4.1, .07, .42, lin('#8c8f84'), 'cloth', e=.02); s.card(2.2, -.03, 1.45, .9, .68, 'art:2', BIRCH); s.card(3.5, -.03, 1.45, .52, .72, 'poster:2', BIRCH); s.track(1.2, 4.2, -1.1, [(1.7, (2.2, 0, 1.7)), (2.8, (3.5, 0, 1.7)), (3.6, (3.9, -.5, .7))], .9, WHITE, SOFT)
        for y in (1.5, 2.6, 3.7): s.rtable(1.0, y, .27, .66, BIRCH, lc=WHITE); s.stool(1.55, y, .44, BIRCH, WHITE); s.cup(1.0, y, .72, lin('#bfb8a8'))
        s.box(4.3, .45, .96, 5.0, .38, .05, BIRCH, 'wood', e=.01); [s.box(x, .45, .06, .05, .3, .9, WHITE) for x in (1.9, 4.3, 6.7)]; [s.chair(x, 1.0, 0, BIRCH, h=.66) for x in (2.4, 3.3, 4.2, 5.1, 6.0)]; [s.cup(x, .45, 1.01, lin('#bfb8a8')) for x in (2.6, 4.9, 5.8)]; s.plate(3.4, .45, 1.01, lin('#8d8a80'), food=lin('#c08440')); s.stack(4.1, .47, 1.01, 3, 'mag', .015); s.plant(4.5, .47, .30, 2, WHITE, .06, z=1.01)
        with s.wall('R'): [s.box(D - 1.8, -.13, z, 2.3, .24, .03, BIRCH, 'wood') for z in (1.05, 1.5, 1.95)]; [s.tube([(x, -.02, z - .10), (x, -.2, z)], .008, BLACK) for x in (D - 2.7, D - .9) for z in (1.05, 1.5, 1.95)]; s.row(D - 2.9, D - 1.6, -.2, 1.08, .26, 'cosme', (.10, .13), .1); s.bowls(D - 1.5, D - .7, -.13, 1.08, WHITE, .06, 4); s.stack(D - 2.6, -.13, 1.53, 3, 'mag', .02); s.plant(D - 2.0, -.13, .34, 2, WHITE, .065, z=1.53); [s.turn(D - 1.5 + i * .2, -.13, 1.53, [(.05, 0), (.055, .08), (.02, .11), (.05, .18)], (.75, .8, .8), 'gloss', 12) for i in range(3)]; s.bottles(D - 2.9, D - .8, -.13, 1.98, .24, [lin('#4a2c18'), WHITE, lin('#8d8a80')], .12); slats(s, D - 2.95, D - .65, -.02, .06, .98, BIRCH, .09, .05); s.track(2.4, 5.0, -1.1, [(3.0, (3.1, 0, 1.6)), (4.3, (4.3, 0, 1.6))], .9, WHITE, SOFT)
        s.plant(.55, .6, 2.0, 0, lin('#8d8a80'), .24); s.plant(6.7, 2.0, 1.5, 0, WHITE, .2); s.lite(1.0, 2.6, 2.4, .8, (0, 0, -1), 70, SOFT); s.track(2., 6.4, 1.3, [(2.4 + i * 1.2, (2.4 + i * 1.2, .5, .9)) for i in range(4)], .8, WHITE, SOFT); s.board(1.35, .6, 'menu:1', BIRCH); s.bits(False)
    else:                                                                     # 純喫茶: 赤いベルベット、れんが、色ガラス、つり下げ灯
        red = lin('#8f1f22'); br = (BRICK, 'brick', (.21, .07)); s.shell((lin('#5c1c1e'), 'cloth'), br, br, (lin('#5a4030'), 'wood'), base=EBONY); s.key = .115; [s.box(x, D / 2, s.hc - .14, .14, D - .1, .13, EBONY, 'wood') for x in (.95, 2.7, 4.45, 6.2)]
        for k in 'LR':
            with s.wall(k): s.box(D / 2, -.02, .06, D - .1, .03, .95, WALNUT, 'wood', skip='k'); s.box(D / 2, -.03, 1.0, D - .1, .06, .05, EBONY, 'wood'); [s.box(x, -.04, .18, .62, .02, .7, WALNUT, 'wood') for x in np.arange(.6, D - .3, .85)]
        with s.wall('L'): [(s.card(x, -.05, 1.30, .72, 1.15, 'glassart', EBONY, .85, t=.05), s.lite(x, -.35, 1.8, .22, col=(1, .75, .4))) for x in (1.3, 2.75, 4.2)]; [s.sconce(x, 1.62) for x in (2.03, 3.48)]
        with s.wall('R'): [s.card(x, -.04, 1.4, .62, .47, 'art:%d' % (1 + 2 * i), BRASS) for i, x in enumerate((1.6, 2.6, 3.6))]
        for y in (1.35, 2.95):
            for x, a in ((.95, math.pi / 2), (2.45, -math.pi / 2)): s.sofa(x, y, a, 1.2, red, True, d=.64, back=.92)
            s.table(1.7, y, .60, 1.05, .66, WALNUT, 'c', 'gloss', lc=BRASS); [s.cup(1.62 + q * .1, y + q * .3, .72, CREAM) for q in (-1, 1)]; s.soda(1.78, y + .05, .72); s.sugar(1.58, y, .72); s.box(1.85, y - .38, .72, .10, .02, .16, EBONY, front='menu:1', e=0); s.pend(1.7, y, 1.62, 'tiffany', BRASS, .5, .22)
        for x in (3.55, 5.5): [s.sofa(x + q, 1.3, a, 1.15, red, True, d=.62, back=.92) for q, a in ((-.72, math.pi / 2), (.78, -math.pi / 2))]; s.table(x + .03, 1.3, .60, 1.0, .66, WALNUT, 'c', 'gloss', lc=BRASS); s.cup(x, 1.1, .72, CREAM); s.plate(x + .1, 1.45, .72, CREAM, food=lin('#d9a441')); s.soda(x - .12, 1.4, .72); s.sugar(x + .15, 1.2, .72); s.pend(x + .03, 1.3, 1.62, 'tiffany', BRASS, .5, .22)
        s.box(4.55, 1.3, .06, .07, 1.2, 1.20, WALNUT, 'wood')
        with s.at(4.55, 1.3, math.pi / 2): s.q((-.5, .0, 1.27), (.5, 0, 1.27), (.5, 0, 1.55), (-.5, 0, 1.55), (1, 1, 1), 'print', uvr=s.cell('glassart:2'), glow=.4); [s.box(q * .52, 0, 1.26, .04, .05, .32, WALNUT, 'wood') for q in (-1, 1)]; s.box(0, 0, 1.55, 1.08, .06, .04, WALNUT, 'wood')
        counter(s, 3.3, 7.0, 3.75, .55, 1.04, (WALNUT, 'wood'), (EBONY, 'gloss')); [s.box(x, 3.46, .24, .60, .02, .62, lin('#7d4a2c'), 'wood') for x in np.arange(3.7, 6.9, .72)]; [s.stool(x, 3.12, .70, red, BRASS, 'cloth', 'c') for x in np.arange(3.7, 6.7, .66)]
        for x in (3.8, 4.3, 4.8): s.turn(x, 3.72, 1.04, [(.05, 0), (.012, .04), (.055, .12), (.055, .17), (.012, .21), (.05, .26), (.05, .38)], (.55, .42, .32), 'gloss', 12); s.tube([(x + .09, 3.72, 1.04), (x + .09, 3.72, 1.40), (x, 3.72, 1.28)], .008, BRASS)            # サイフォン
        s.pos(6.3, 3.75, 1.04); s.case(5.5, 3.72, .7, .42, 1.55, body=EBONY, zb=1.02, rows=2, fill=lambda q, a, b, y, z: [q.plate(a + .12 + i * .2, y + .12, z, food=lin(c)) for i, c in enumerate(('#e8c98a', '#7a3b1c', '#d98a8a'))])
        with s.wall('B'): rs, bs = s.shelves(3.3, 7.0, -.02, 1.1, 2.4, 4, .26, WALNUT, led=.10, bay=.92); [(s.bowls(a, b, -.14, z, s.r.choice((CREAM, WHITE, NAVY)), .055, 4) if (k + i) % 2 else s.bottles(a, b, -.14, z, g * .9)) for k, (z, g) in enumerate(rs) for i, (a, b) in enumerate(bs)]; s.box(5.15, -.25, .06, 3.7, .42, .95, WALNUT, 'wood'); s.card(1.6, -.04, 2.0, 1.9, .36, 'name:0', BRASS, .5); s.card(1.05, -.04, 1.1, .56, .72, 'poster:0', EBONY); s.card(2.1, -.04, 1.2, .8, .57, 'menu:1', EBONY); s.card(2.95, -.06, 1.7, .36, .36, 'clock', WALNUT); s.lite(1.6, -.8, 2.4, .6, (0, 1, -.6), 50, WARM)
        [s.pend(x, 3.6, 2.0, 'globe', BRASS, .4, .11) for x in (4.0, 5.2, 6.4)]
        gilt = {'gilt': (BRASS, 'metal'), 'walnut': (WALNUT, 'wood'), 'velvet': (red, 'cloth')}; s.rtable(3.1, .38, .27, .68, WALNUT, 'gloss', BRASS); s.asset('candelabra', 3.1, .44, .74, 0, 1., {'': (BRASS, 'metal')}); [s.asset('goblet', 3.1 + q * .14, .30, .74, 0, .8, {'': ((.62, .20, .22), 'gloss')}) for q in (-1, 1)]; [s.asset('seat', 3.1 + q * .60, .38, .06, a, .84, gilt) for q, a in ((-1, math.pi / 2), (1, -math.pi / 2))]
        s.plant(6.75, 2.35, 1.5, 0, BRASS, .17); s.plant(.42, .42, 1.2, 1, CREAM); s.case(6.45, .45, .9, .40, 1.35, 0, WALNUT, rows=2, zb=.55, fill=lambda q, a, b, y, z: [(q.soda(a + .08 + i * .19, y + .1, z) if i % 2 else q.plate(a + .08 + i * .19, y + .1, z, CREAM, .075, lin('#d9a441'))) for i in range(5)]); s.plant(4.55, .46, 1.0, 1, lin('#b5694a')); s.bits()      # 食品見本のケース


def book(s, v):
    W = s.W
    if v == 0:                                                                # 天井までの濃い木の棚と棚下灯、低い平台、読書席
        s.shell((lin('#6a4a34'), 'plank', (1.2, .14)), (EBONY, 'wood'), (EBONY, 'wood'), (lin('#2a211c'), 'paint'), base=BLACK); s.key = .15; h = min(s.hc - .1, 3.0); [s.box(x, D / 2, s.hc - .06, .05, D - .15, .06, WALNUT, 'wood', e=0, skip='t') for x in np.arange(.15, W, .17)]
        with s.wall('B'): s.bookcase(.08, W - .08, 0, .5, h, 7, .30, WALNUT, .16, .08, .9, True); [s.card(x, -.32, h - .16, .8, .16, c, EBONY, .3) for x, c in ((1.4, 'cat:6'), (3.6, 'cat:7'), (5.8, 'cat:8'))]
        for k in 'LR':
            with s.wall(k): s.bookcase(.35, D - .35, 0, .5, h, 7, .28, WALNUT, .16, .10, .93, True)
        for x, y, w, d in ((1.75, 1.05, 1.5, .85), (3.65, 1.05, 1.5, .85), (5.5, 1.05, 1.4, .85), (5.0, 2.75, 1.7, .85)): tablebooks(s, x, y, w, d, WALNUT, .66)
        for x in (1.75, 3.65, 5.5): s.box(x, .74, .86, .62, .10, .02, WALNUT, 'wood'); [s.pack(x - .22 + i * .22, .72, .88, .14, .02, .19, s.cell('cover')) for i in range(3)]
        s.table(2.4, 3.1, 2.5, .8, .72, WALNUT, '4'); [s.chair(x, 3.1 + f * .62, 0 if f > 0 else math.pi, EBONY, lin('#5a3a28'), arms=True) for x in (1.7, 2.4, 3.1) for f in (-1, 1)]
        for x in (1.75, 3.05): s.lamp(x, 3.1, .78, .38)
        s.books(2.05, 2.7, 3.02, .78, .22, face=.2); s.track(.6, W - .6, 1.75, [(x, (x, .95, .7)) for x in (1.3, 2.2, 3.2, 4.1, 5.1, 5.9)], 1.1, tint=SOFT); s.track(.6, W - .6, 3.9, [(x, (x + .1, D - .3, 1.5)) for x in (1., 2.2, 3.4, 4.6, 5.8)], .9, tint=SOFT); s.plant(6.6, 3.9, 1.7, 0, CHAR, .19); s.plant(.6, 4.6, 1.5, 0, CHAR); s.card(3.6, .12, s.hc - .42, 2.2, .36, 'name:3', EBONY, .8); s.bits(False)
    elif v == 1:                                                              # 駅前の大きな書店: 白い棚、分類の札、雑誌、山積みの新刊
        s.shell((lin('#a9a294'), 'tile', (.45, .45)), (WHITE, 'paint'), (WHITE, 'paint'), (WHITE, 'paint'), base=GREY); s.grid(.6); s.key = .25; s.amb = .45; s.ac(2.4, 2.0); sw = lin('#cfccc4')
        for x in (1.2, 3.6, 6.0):
            for y in (1.2, 2.7, 4.2): s.panel(x, y, 1.18, .28, 1.1, col=(1, .98, .94))
        with s.wall('B'): s.bookcase(.08, W - .08, 0, .35, 2.25, 7, .28, sw, .05, .06, .9, True, 'paint'); [s.card(.95 + i * 1.33, -.30, 2.28, 1.2, .25, f'cat:{(6, 7, 8, 11, 9)[i]}') for i in range(5)]
        with s.wall('L'): s.bookcase(.9, D - .35, 0, .35, 2.1, 6, .28, sw, 0, .10, .9, True, 'paint'); s.card(2.8, -.30, 2.13, 1.6, .33, 'cat:10')
        with s.wall('R'): s.bookcase(.35, D - 1.7, 0, .35, 2.1, 6, .28, sw, 0, .10, .9, True, 'paint'); s.card(2.0, -.30, 2.13, 1.6, .33, 'cat:0'); s.card(4.6, -.02, 1.0, .8, 1.1, 'poster:2', STEEL)
        for y in (2.55, 3.85):
            for x in (2.35, 4.75):
                for f in (0, math.pi):
                    with s.at(x, y, f): s.box(0, -.16, .06, 2.0, .32, .12, CHAR); s.bookcase(-1., 1., 0, .18, 1.42, 4, .28, sw, 0, .10, 1., None, 'paint')
                s.box(x, y, 1.44, .02, .02, .22, STEEL, 'metal', e=0); s.card(x, y - .02, 1.62, .9, .20, s.r.choice(('cat:6', 'cat:7', 'cat:9', 'cat:11')), WHITE)
        [tablebooks(s, x, 1.0, 1.35, .9, lin('#c9b898'), .60) for x in (1.45, 5.75)]
        s.box(3.6, .95, .06, 1.7, .9, .42, sw); [s.stack(2.9 + i * .235, .95 + j * .28 - .28, .48, 3 + 2 * j, 'mag', .06 + .10 * j, .20, .26) for i in range(7) for j in range(3)]; s.card(3.6, 1.36, 1.02, 1.2, .30, 'cat:9', WHITE); s.box(3.6, 1.38, .48, .03, .03, .56, STEEL, 'metal', e=0)
        [s.tube([(3.6 + q * .8, .32, s.hc - .36), (3.6 + q * .8, .32, s.hc)], .004, STEEL, n=4) for q in (-1, 1)]; s.card(3.6, .32, s.hc - .72, 2.0, .36, 'name:4', WHITE, .7); s.bits()
    else:                                                                     # 町の古書店: 明るい木の棚、裸電球、じゅうたん、木箱
        s.shell((lin('#8a6444'), 'plank', (1.0, .12)), (lin('#c9bfa6'), 'paint'), (lin('#7f8f7c'), 'paint'), (lin('#b8ac94'), 'paint'), base=WALNUT); s.key = .16; [s.box(W / 2, y, s.hc - .15, W - .1, .13, .14, WALNUT, 'wood') for y in (1., 2.4, 3.8)]
        with s.wall('B'): s.bookcase(.08, 5.0, 0, .16, 2.3, 7, .28, PINE, 0, .06, .82, None, full=.93); counter(s, 5.3, 7.0, -.75, .55, .95, (PINE, 'wood'), (WALNUT, 'wood')); s.pos(6.5, -.75, .95); s.books(5.4, 6.0, -.85, .95, .24, face=.2); s.bookcase(5.25, 7.05, 0, 1.25, 2.3, 3, .22, PINE, 0, .3, .9)
        with s.wall('L'): s.bookcase(.5, D - .35, 0, .16, 2.45, 7, .26, PINE, 0, .08, .84, None, full=.93); [s.tube([(x, -.75, .06), (x, -.30, 2.3)], .022, OAK, 'wood') for x in (2.7, 3.12)]; [s.tube([(2.7, -.75 + .45 * k / 8, .06 + 2.24 * k / 8), (3.12, -.75 + .45 * k / 8, .06 + 2.24 * k / 8)], .015, OAK, 'wood') for k in range(1, 8)]      # はしご
        with s.wall('R'): s.bookcase(1.9, D - .6, 0, .9, 2.0, 3, .24, PINE, 0, .5, .9); s.box(3.4, -.2, .06, 2.9, .38, .76, PINE, 'wood'); [s.card(2.2 + i * .62, -.03, 2.1, .42, .56, 'poster', s.r.choice((OAK, BLACK))) for i in range(5)]
        s.flatcard(3.9, 2.9, .068, 2.6, 1.7, 'rug'); s.table(3.7, 2.9, 1.6, .9, .70, WALNUT, '4', lc=WALNUT); [s.stack(3.05 + i * .26, 2.65 + j * .26, .76, s.r.randint(1, 5), 'cover', s.r.uniform(.03, .16)) for i in range(6) for j in range(3) if s.r.random() < .85]; s.sofa(5.7, 2.6, -math.pi / 2, .8, lin('#a0522d'), True, 'gloss', .74, .86); s.rtable(5.6, 1.75, .22, .5, WALNUT); s.cup(5.6, 1.75, .56)
        for x in (.95, 1.65, 2.35, 4.6, 5.3, 6.0):                             # 窓ぎわの木箱と本
            for k in range(2 if x < 2 or x > 5 else 1): z = .06 + k * .26; s.box(x, .75, z, .60, .38, .03, PINE, 'wood', e=0); [[s.box(x, .75 + q * .185, z + .01 + j * .12, .60, .015, .10, PINE, 'wood', e=0) for j in (0, 1)] for q in (-1, 1)]; [s.box(x + q * .29, .75, z, .02, .38, .24, PINE, 'wood', e=0) for q in (-1, 1)]; s.books(x - .27, x + .27, .60, z + .05, .26, face=.1, d=.15)
        s.box(3.45, .75, .06, .9, .5, .62, WALNUT, 'wood'); [s.pack(3.12 + i * .22, .66, .68, .15, .03, .21, s.cell('cover')) for i in range(4)]; s.card(3.45, .49, .30, .7, .22, 'cat:9')
        [s.pend(x, y, 2.05, 'bulb', BLACK, .75) for x, y in ((1.3, 1.6), (2.7, 1.6), (4.1, 1.6), (5.5, 1.6), (1.6, 3.2), (5.6, 3.3), (3.4, 4.3), (6.3, 4.2))]; s.pend(3.7, 2.9, 2.05, 'cone', GREEN, .75, .2)
        s.plant(6.7, .6, 1.5, 0, lin('#b5694a'), .19); s.plant(.45, .5, .9, 1, CREAM); s.bits()


def apparel(s, v):
    W = s.W
    if v == 0:                                                                # 大型量販: 色の棚、たたんだ服の島、台の上のマネキン
        s.shell((lin('#b08d64'), 'plank', (1.5, .15)), (WHITE, 'paint'), (WHITE, 'paint'), (lin('#cfcdc8'), 'paint'), base=GREY); s.key = .23; h = min(2.75, s.hc - .1); hue = [lin(c) for c in ('#1c2a44', '#2f5f9a', '#6f9cc4', '#cfd8dc', '#efeadd', '#d9b44a', '#d9772f', '#b8322c', '#7a2440', '#4d3a5c', '#2f5a45', '#8a8f86', '#3a3a3c')]
        def cubby(x0, x1, z0, z1, rows, off=0): rs, bs = s.shelves(x0, x1, 0, z0, z1, rows, .36, PINE, bay=.36); [s.fold((a + b) / 2, -.35, z, b - a - .02, .30, max(1, int((g - .03) / .034) - s.r.randint(0, 2)), hue[(i + off) % 13]) for z, g in rs for i, (a, b) in enumerate(bs)]
        with s.wall('B'): cubby(.1, 2.6, 1.35, h, 6); cubby(4.6, W - .1, 1.35, h, 6, 6); [s.rack(a, b, -.30, 1.25, STEEL, [hue[(i + 3) % 13] for i in range(j, j + 4)], (.55, .75), False) for j, (a, b) in enumerate(((.15, 1.3), (1.4, 2.6), (4.65, 5.8), (5.9, 7.0)))]; s.box(3.6, -.06, .06, 1.9, .10, h, PINE, 'wood'); s.card(3.6, -.13, .55, 1.25, 1.75, 'poster:1', None, .55); s.card(3.6, -.13, h - .34, 1.7, .32, 'name:5', None, .5)
        for k in 'LR':
            with s.wall(k): b = .55 if k == 'L' else D - .55; s.box(b, -.05, .06, .8, .08, 2.55, PINE, 'wood'); s.card(b, -.10, .55, .68, .95, 'poster:1' if k == 'L' else 'poster:7', None, .35); s.card(b, -.10, 1.7, .68, .48, 'art', None, .2); a = .85 if k == 'R' else 1.1; cubby(a, a + 3.5, .12, 2.1, 7, 3 if k == 'L' else 8); s.card(a + 1.8, -.34, 2.16, 2.0, .42, 'cat:13' if k == 'L' else 'cat:14')
        for x, y in ((2.2, 2.9), (4.9, 2.9)):                                    # 島: たたんだ服の台
            s.box(x, y, .06, 1.7, 1.0, .08, CHAR); [s.box(x, y, z, 1.8, 1.1, .03, PINE, 'wood') for z in (.14, .46, .78)]; [s.box(x + i * .88, y + j * .53, .06, .03, .03, .74, STEEL, 'metal', e=0) for i in (-1, 1) for j in (-1, 1)]
            for z, q in ((.17, 7), (.49, 7), (.81, 4)):
                for i in range(5): s.fold(x - .72 + i * .36, y - .54, z, .32, .34, q + s.r.randint(-1, 1), hue[(i * 2 + int(x)) % 13], collar=z > .7); z > .7 and s.fold(x - .72 + i * .36, y + .02, z, .32, .34, q + 1 + s.r.randint(-1, 1), hue[(i * 2 + 5) % 13], collar=True)
            s.card(x, y - .57, .30, .3, .2, 'pop'); s.box(x, y + .45, .81, .02, .02, .5, STEEL, 'metal', e=0); s.card(x, y + .44, 1.25, .42, .30, 'pop', WHITE)
        [s.rack(x, x + .92, y, 1.35, STEEL, WEAR, (.6, .9)) for x, y in ((3.1, 3.9), (.95, 4.2))]
        for i, (x, y, z, a) in enumerate(((1.0, 1.0, .20, .2), (1.75, 1.25, .38, -.1), (3.35, .95, .20, .1), (4.05, 1.2, .38, 0), (4.75, .95, .20, -.2), (6.2, 1.1, .30, -.1))):
            s.box(x, y, .06, .68, .68, z, PINE, 'wood', e=.012); s.card(x, y - .35, .06 + z * .2, .16, .11, 'pop')
            with s.at(0, 0, 0, z): s.outfit(x, y, a, (hue[(i * 3 + 1) % 13], (NAVY, CREAM, CHAR)[i % 3], CHAR), ('shirt', 'parka')[i // 2 % 2]) if i in (0, 2, 5) else s.mannequin(x, y, a, skin=lin('#dedad2'))
        for y, t, z in ((1.9, .95, 1.2), (3.7, D - .1, 1.2), (2.2, 3.0, .8)): s.track(.5, W - .5, y, [(x, (x, t, z)) for x in (1.0, 1.8, 2.9, 4.0, 5.1, 6.2)], 1.1, WHITE, (1, .97, .92))
        s.ac(3.6, 4.4); s.bits()
    elif v == 1:                                                              # セレクトショップ: 暗い壁、真ちゅうの棒、少ない品数、石の台、大きな鏡
        s.shell((lin('#7c7a76'), 'conc'), (lin('#3b3a3a'), 'conc'), (lin('#59564f'), 'conc'), (lin('#222223'), 'paint'), s.H - .22); s.skeleton(BLACK, False, 3.4); s.key = .125; pal = [lin(c) for c in ('#24262b', '#e2ddd2', '#a58b68', '#5b5f58', '#2c3a55', '#7c3f34', '#b9b6af')]
        with s.wall('B'):
            for a, b in ((.4, 2.2), (4.9, 6.8)): s.box((a + b) / 2, -.03, .5, b - a, .05, 1.95, WALNUT, 'wood'); s.rack(a + .1, b - .1, -.32, 1.72, BRASS, pal, (.7, 1.05), False, (.06, .10)); [s.tube([(x, -.02, 1.72), (x, -.32, 1.72)], .012, BRASS) for x in (a + .1, b - .1)]; s.box((a + b) / 2, -.18, 2.02, b - a, .32, .035, WALNUT, 'wood'); s.strip(a + .05, b - .05, -.30, 2.018, .30, WARM); [bag(s, a + .35 + i * .55, -.18, 2.055, s.r.choice(pal)) for i in range(3)]
            s.q((2.6, -.05, .10), (3.9, -.05, .10), (3.9, -.05, 2.5), (2.6, -.05, 2.5), (.92, .93, .92), 'mirror', cell=9); [s.box(x, -.04, .08, .04, .06, 2.45, BRASS, 'metal') for x in (2.58, 3.92)]; [s.box(3.25, -.04, z, 1.38, .06, .04, BRASS, 'metal') for z in (.07, 2.5)]; s.card(5.85, -.02, 2.45, 1.5, .28, 'name:6', None, .7)
        with s.wall('L'): s.rack(1.3, 3.4, -.34, 1.68, BRASS, pal, (.75, 1.1), True, (.06, .10)); s.card(4.1, -.03, 1.2, .8, 1.1, 'poster:1', BLACK); [s.box(2.35, -.16, z, 2.2, .28, .035, WALNUT, 'wood') for z in (1.95, 2.3)]; [shoes(s, 1.5 + i * .34, -.17, 1.985, s.r.choice(pal), math.pi) for i in range(6)]; s.strip(1.3, 3.4, -.27, 1.948, .25, WARM); [s.fold(1.5 + i * .4, -.29, 2.335, .32, .25, 4, s.r.choice(pal)) for i in range(5)]
        with s.wall('R'): s.rack(.9, 2.9, -.34, 1.68, BRASS, pal, (.75, 1.1), True, (.06, .10)); s.sofa(4.2, -.5, 0, 1.4, lin('#6b3f28'), True, 'gloss'); s.card(4.2, -.03, 1.3, .9, .68, 'art:0', BRASS)
        s.box(3.6, 2.6, .06, 2.0, .9, .72, lin('#8f8c86'), 'conc', e=.01); s.box(3.6, 2.6, .78, 2.1, 1.0, .05, lin('#5a5a5c'), 'gloss'); [s.fold(2.85 + i * .38, 2.2, .83, .32, .3, 3 + i % 2, pal[i % 7], collar=True) for i in range(3)]; bag(s, 4.1, 2.5, .83, lin('#7c3f34'), .36, .26); [shoes(s, 2.85 + i * .36, 2.85, .83, pal[i], .3) for i in range(3)]; s.plant(4.4, 2.85, .45, 2, CHAR, .07, z=.83)
        s.outfit(1.05, 1.0, .25, (pal[0], pal[1], BLACK), 'shirt', lin('#1b1b1c')); s.outfit(6.15, .95, -.25, (pal[4], pal[2], lin('#4a2c1a')), 'parka', lin('#b9aa92')); s.case(2.75, 1.55, .7, .4, 1.05, 0, WALNUT, rows=1, zb=.72, fill=lambda q, a, b, y, z: [q.asset('glasses', a + .13 + i * .21, y + .12, z + .005, .2, 1., {'': (q.r.choice((BLACK, BRASS, lin('#5a3018'))), 'gloss')}) for i in range(3)])
        for x, y, a in ((1.85, 1.35, 0.), (5.35, 1.3, .1)): s.mannequin(x, y, a, tuple(s.r.sample(pal, 3)), lin('#1b1b1c') if x < 3 else lin('#b9aa92'), coat=True)
        s.box(3.6, .85, .06, 1.5, .5, .42, WALNUT, 'wood', e=.012); s.boots(3.15, .85, .48, .3, lin('#4a2a18')); s.boots(3.55, .85, .48, .2, BLACK); bag(s, 4.1, .85, .48, pal[2], .30, .22)
        for y, z, q in ((2.0, 1.2, .95), (4.2, 1.2, D - .2), (3.4, .8, 2.6)): s.track(.6, W - .6, y, [(x, (x + .1, q, z)) for x in ((1.05, 1.85, 3.5, 5.3, 6.1) if q != 2.6 else (3., 3.7, 4.3))], 1.25, tint=WARM, cone=24)
        for k, xs in (('L', (1.8, 2.9, 4.1)), ('R', (1.4, 2.4, 4.2))):
            with s.wall(k): s.track(.8, 4.6, -1.0, [(x, (x, -.15, 1.25)) for x in xs], .8, tint=WARM)
        s.plant(6.7, 2.2, 1.9, 0, lin('#4a4a48'), .22); s.bits(False)
    else:                                                                     # 古着屋: れんがと鉄管、ぎゅうぎゅうのラック、壁にかけた服、がらくた
        s.shell((lin('#7a5a40'), 'plank', (1.0, .11)), (lin('#9a5a40'), 'brick', (.21, .07)), (lin('#c9bda4'), 'paint'), (lin('#6a4c36'), 'wood'), base=EBONY); s.key = .17; pal = [lin(c) for c in ('#3a5a86', '#7a2a2a', '#c99a3c', '#3f5f45', '#d9cdb4', '#8a5a34', '#4b3b5a', '#c4562f', '#24262b', '#7fa0a8', '#a83a52', '#5f6b3a')]; tall = s.hc > 2.85
        with s.wall('B'):
            [s.rack(.3, 4.4, y, z, IRON, pal, (.6, .85), False) for y, z in ((-.32, 1.02), (-.30, 1.98))]; [s.tube([(x, -.02, z), (x, -.32, z)], .016, IRON) for x in (.3, 1.7, 3.1, 4.4) for z in (1.02, 1.98)]; tall and [s.tee(.65 + i * .66, -.08, s.hc - .86, pal[(i * 5) % 12], .5, .68, True) for i in range(6)]
            counter(s, 5.0, 7.0, -.85, .55, .98, (WALNUT, 'wood'), (OAK, 'wood')); s.pos(6.4, -.85, .98); [s.box(5.25 + i * .13, -.9, .98, .09, .09, .05, s.r.choice(pal), 'gloss') for i in range(4)]; rs, bs = s.shelves(5.0, 7.0, 0, 1.2, 2.5, 4, .30, WALNUT, bay=.66); [(s.fold((a + b) / 2, -.28, z, .34, .24, 5, pal) if (i + k) % 3 else bag(s, (a + b) / 2, -.16, z, s.r.choice(pal), .3, .16)) for k, (z, g) in enumerate(rs) for i, (a, b) in enumerate(bs)]; tall and s.card(6.0, -.05, 2.56, 1.7, .32, 'name:7', EBONY, .4)
        with s.wall('L'): s.rack(.9, 5.0, -.34, 1.55, IRON, pal, (.65, .95), True); s.box(2.95, -.18, 1.72, 4.1, .34, .03, OAK, 'wood'); [s.fold(1.1 + i * .38, -.34, 1.75, .33, .3, s.r.randint(3, 6), pal) for i in range(10)]; tall and [s.hang(1.55 + i * 1.1, 0, 2.12, pal[(i * 7 + 2) % 12], ('shirt', 'parka')[i % 2], 1.25 if i % 2 == 0 else 1.0) for i in range(3)]
        with s.wall('R'): s.rack(.5, 4.6, -.34, 1.0, IRON, pal, (.55, .8), True); s.rack(.5, 4.6, -.30, 1.95, IRON, pal, (.6, .8), False); tall and [s.card(.9 + i * .7, -.02, 2.05, .46, .62, 'poster', BLACK) for i in range(5)]
        s.rack(1.3, 3.2, 2.5, 1.30, IRON, pal, (.6, .85), wheels=True); s.rack(4.0, 5.9, 3.2, 1.30, IRON, pal, (.6, .85), wheels=True); s.table(4.9, 1.95, 1.7, .75, .74, WALNUT, '4', lc=WALNUT); [s.fold(4.28 + i * .36, y, .80, .32, .30, s.r.randint(4, 8), pal, collar=True) for i in range(4) for y in (1.62, 1.98)]
        s.case(1.1, 1.75, .9, .45, 1.0, .0, WALNUT, rows=2, fill=lambda q, a, b, y, z: [q.blob(a + .06 + i * .11, y + .12, z, .035, .035, .05, q.r.choice((BRASS, STEEL, RED, NAVY)), 'metal') for i in range(7)])
        s.outfit(.85, .85, .3, (pal[8], pal[0], pal[5]), 'parka', lin('#c9a883')); s.outfit(6.3, .9, -.3, (pal[2], pal[4], pal[8]), 'shirt', lin('#c9a883')); s.boots(6.75, 1.25, .06, -.4, pal[5])
        for x, y, a in ((3.3, .9, 0.),): s.mannequin(x, y, a, tuple(s.r.sample(pal, 3)), lin('#c9a883'), coat=True)
        s.rack(1.5, 2.7, .75, 1.35, IRON, pal, (.6, .85), wheels=True); s.box(4.7, .7, .06, .8, .45, .5, lin('#5a3a24'), 'wood', e=.02); [s.box(4.7, .7 , .06 + z, .82, .47, .03, IRON, 'metal', e=0) for z in (.06, .42)]; s.box(4.7, .7, .56, .7, .4, .22, lin('#7a4a2c'), 'gloss', e=.03); [s.box(4.45 + i * .5, .49, .56, .03, .01, .22, BRASS, 'metal', e=0) for i in range(2)]; s.tube([(4.6, .49, .72), (4.62, .46, .74), (4.78, .46, .74), (4.8, .49, .72)], .008, lin('#4a2c1a'), 'gloss', 5); s.boots(5.35, .7, .06, .2, pal[5]); shoes(s, 4.0, .65, .06, pal[1], -.1); s.flatcard(3.6, 1.5, .068, 1.9, 1.2, 'rug')
        [s.pend(x, y, 2.15, 'bulb', BLACK, .8) for x, y in ((1.2, 1.3), (3.3, 1.5), (5.2, 1.9), (2.2, 3.4), (4.4, 3.6), (6.0, 4.1))]
        s.track(.5, W - .5, 3.7, [(x, (x, D - .2, 1.6)) for x in (.9, 2.0, 3.1, 4.2, 5.6, 6.4)], .9, tint=WARM); s.track(1., W - 1., 1.9, [(1.4, (.4, 1.9, 1.5)), (2.2, (.9, .8, 1.4)), (3.4, (3.3, .8, 1.3)), (5.6, (6.3, .8, 1.3)), (5.9, (6.9, 2.4, 1.5))], .9, tint=WARM); s.plant(5.75, .5, 1.1, 1, lin('#b5694a')); s.bits()


def conveni(s, v):
    W = s.W; ac = (lin('#0b7a3e'), lin('#0a4d9c'), lin('#f47b00'))[v]; ac2 = (lin('#f2b600'), WHITE, lin('#c8161d'))[v]; s.shell((lin('#b9b6ad'), 'tile', (.60, .60)), (WHITE, 'paint'), (WHITE, 'paint'), (WHITE, 'paint'), base=GREY); s.grid(.6); s.key = .30; s.amb = .5
    [s.panel(W / 2, y, W - .7, .10, 3.2, col=(1, .99, .96), g=2.) for y in (1.0, 2.2, 3.4, 4.5)]; s.ac(2.1, 1.6); s.ac(5.1, 2.8); s.bits(False)
    with s.wall('B'):
        s.fridge(.12, 5.0, -.02, 2.02, 5, 'pet', CHAR if v != 1 else LGREY); s.box(W / 2, -.05, 2.40, W - .1, .08, .22, ac); s.box(W / 2, -.055, 2.36, W - .1, .08, .04, ac2); s.box(6.1, -.03, .06, 1.9, .04, 2.3, lin('#5a4030'), 'wood'); rs, bs = s.shelves(5.3, 7.0, -.02, 1.05, 2.05, 5, .20, WHITE, 'paint', bay=.85); [s.row(a, b, -.20, z, g, 'can', (.05, .056), .05, (3, 6)) for z, g in rs for a, b in bs]            # レジ奥の小箱の棚
    with s.wall('L'):                                                         # おにぎり・弁当の棚(扉なし、棚ごとに光る)
        s.box(2.9, -.35, .06, 3.9, .7, .34, CHAR, e=.01); s.box(2.9, -.05, .40, 3.9, .08, 1.7, WHITE); s.box(2.9, -.35, 2.05, 3.9, .7, .10, CHAR); s.card(2.9, -.71, 2.06, 2.0, .24, 'cat:1', None, .8); [s.box(x, -.33, .40, .03, .62, 1.65, LGREY) for x in (.96, 4.84)]
        for k in range(4): z = .42 + k * .41; d = .62 - k * .10; s.box(2.9, -d / 2 - .06, z, 3.84, d, .02, WHITE, skip='kb'); s.rail(.99, 4.81, -d - .064, z - .02); s.row(1.0, 4.8, -d - .03, z + .02, .14, 'bento', (.13, .19), .12, (1, 4)); s.row(1.0, 4.8, -d + .12, z + .02, .20, 'bento', (.13, .19), .12, (1, 4)); s.strip(1.0, 4.8, -d - .02, z + .40 if k < 3 else 2.04, .11, (1, .97, .92))
    for i, y in enumerate((2.15, 3.45)): s.gondola(2.95, y, 3.1, 1.38, 4, ('snack', 'drug') if i else 'snack', 0, WHITE if v else LGREY, end='snack', head=('cat:17', 'cat:5')[i])
    s.box(6.05, 2.75, .06, .68, 3.0, .88, lin('#4a3226') if v != 1 else LGREY, 'wood' if v != 1 else 'paint'); s.box(6.05, 2.75, .94, .78, 3.1, .045, lin('#d9d5cc'), 'gloss'); s.box(5.70, 2.75, .62, .012, 3.0, .10, ac, e=0)        # レジの台
    for y in (2.3, 3.3): s.pos(6.1, y, .985, -math.pi / 2); s.box(5.85, y - .38, .985, .22, .30, .02, ac, e=0); s.row(5.76, 5.90, y + .28, .985, .10, 'snack', (.04, .05), .05)
    with s.at(6.05, 1.52, 0, .925): s.case(0, 0, .70, .50, .62, 0, CHAR, 'paint', lambda q, a, b, y, z: q.bread(a, b, y, z, .28), 2, .45, .06)      # 揚げものの保温ケース
    s.card(6.05, 1.24, 1.62, .66, .2, 'pop'); [s.box(6.88, 2.0 + i * .62, .06, .5, .55, .95, STEEL, 'metal') for i in range(4)]
    for i in range(3): s.box(6.88, 2.0 + i * .62, 1.01, .40, .46, .30, BLACK if i < 2 else CHAR, 'gloss', e=.02); s.box(6.675, 1.95 + i * .62, 1.05, .008, .30, .20, IRON, 'gloss', e=0); s.box(6.67, 2.17 + i * .62, 1.05, .008, .08, .20, LGREY, e=0)      # 電子レンジ
    with s.wall('R'): [s.card(.9 + i * .95, -.02, 1.75, .85, .55, f'menu:{i % 4}', CHAR, .7) for i in range(4)]; s.box(D / 2, -.03, 2.4, D - .1, .05, .22, ac); [s.card(D - .45 - i * .68, -.02, 1.35, .56, .78, 'poster', LGREY) for i in range(2)]; s.box(D - .5, -.15, .06, .7, .28, .95, WHITE); s.row(D - .82, D - .18, -.27, .5, .22, 'mag', (.15, .17), .02); s.row(D - .82, D - .18, -.27, .2, .22, 'mag', (.15, .17), .02)
    with s.wall('L'): [s.card(.5, -.02, z, .56, .78, 'poster', LGREY) for z in (1.35,)]; s.box(D / 2, -.03, 2.4, D - .1, .05, .22, ac)
    for i in range(2): x = 5.35 + i * .56; s.box(x, .72, .06, .48, .5, 1.45, BLACK if i else CHAR, 'gloss', e=.02); s.card(x, .455, .95, .38, .26, 'scr:2' if i else 'menu:0', glow=.9); s.box(x, .45, .72, .22, .02, .16, BLACK, e=0); s.cup(x, .43, .72, saucer=False); [s.cyl(x - .12 + k * .06, .452, 1.28, .001, .001, WHITE) for k in ()]; [s.box(x - .14 + k * .07, .455, 1.27, .045, .008, .03, q, 'gloss', glow=.7) for k, q in enumerate((RED, GREEN, WHITE, MUSTARD, NAVY))]; s.tube([(x + .22, .9, .2), (x + .24, .97, .08), (x + .10, 1.0, .07)], .008, BLACK, 'gloss', 5)       # コーヒーの機械・端末
    if v == 0:                                                                # 窓ぎわ: 雑誌の棚(表紙は両側)
        s.box(2.6, .60, .06, 3.9, .42, .3, WHITE); s.box(2.6, .42, .06, 3.9, .02, 1.12, LGREY)
        for k in range(3): z = .38 + k * .28; s.box(2.6, .50 + k * .06, z, 3.9, .10, .015, WHITE, e=0)
        with s.at(2.6, .56, math.pi): [s.card(-1.8 + i * .2, -.12 + .12 * k, .40 + k * .28, .17, .23, 'mag', lean=.06) for i in range(19) for k in range(2)]
        [s.card(.80 + i * .192, .405, .92, .17, .23, 'mag') for i in range(20)]; [s.card(.9 + i * .85, .405, .10, .56, .78, 'poster') for i in range(5)]
    elif v == 1:                                                              # 窓ぎわ: 食べる席
        s.box(2.7, .45, 1.0, 4.2, .42, .04, OAK, 'wood'); [s.box(x, .45, .06, .05, .32, .94, STEEL, 'metal') for x in (.75, 2.7, 4.65)]; [s.stool(x, .98, .70, ac, STEEL, 'gloss', 'c') for x in np.arange(1.1, 4.6, .7)]; s.cup(1.9, .45, 1.04, saucer=False); s.box(3.3, .45, 1.04, .2, .14, .05, WHITE, top='bento'); s.bottle(3.5, .5, 1.04, .21, (.7, .8, .8)); s.bottle(2.1, .5, 1.04, .21, lin('#5a8a4a')); [(s.card(x, .1, 1.95, .5, .35, 'pop'), [s.tube([(x + q * .2, .1, 2.3), (x + q * .2, .1, s.hc)], .003, STEEL, n=4) for q in (-1, 1)]) for x in (1., 4.4)]; [s.box(x, .58, 1.04, .09, .04, .05, WHITE, e=.006) for x in (1.45, 2.85, 4.2)]
    else:                                                                     # 窓ぎわ: 平たい冷凍庫と山積み
        for x in (1.35, 3.0): s.box(x, .75, .06, 1.5, .75, .62, WHITE, e=.02); s.box(x, .75, .68, 1.5, .75, .02, COOL, glow=.5); [s.box(x + q * .73, .75, .68, .05, .75, .14, LGREY, e=.01) for q in (-1, 1)]; [s.box(x, .75 + q * .36, .68, 1.42, .04, .14, LGREY, e=.01) for q in (-1, 1)]; s.card(x, .37, .22, 1.2, .25, 'cat:16'); [s.pack(x - .56 + i * .16, .50 + j * .19, .70, .14, .12, .14, s.cell('snack')) for i in range(8) for j in range(3)]
        s.box(4.4, .72, .06, .8, .6, .5, lin('#a98256')); s.row(4.02, 4.78, .44, .56, .26, 'snack', (.12, .15), .14); s.row(4.02, 4.78, .60, .56, .40, 'snack', (.12, .15), .14); s.card(4.4, .40, .2, .6, .3, 'pop')
    for k in range(5): z = .06 + k * .07; [s.box(.45, .8 + q * .22, z, .34, .015, .20, ac, e=0) for q in (-1, 1)]; [s.box(.45 + q * .165, .8, z, .012, .44, .20, ac, e=0) for q in (-1, 1)]       # 買いもののかご
    s.card(3.4, .10, s.hc - .40, 2.6, .36, f'name:{8 + v}', None, .8)


def izakaya(s, v):
    W = s.W; wd = (EBONY, OAK, WALNUT)[v]
    if v == 0: s.shell((lin('#5b5148'), 'conc'), (lin('#a98a5c'), 'wood'), (lin('#a98a5c'), 'wood'), (lin('#3a2a20'), 'wood'), base=EBONY); s.key = .135; ft = (lin('#7a4a2a'), 'wood')                    # 大衆酒場: 赤ちょうちん、短冊、ビールの空き箱
    elif v == 1: s.shell((lin('#6b5a4a'), 'tile', (.3, .3)), (lin('#b59a72'), 'wood'), (lin('#c9b38c'), 'paint'), (lin('#7d5f40'), 'wood'), base=WALNUT); s.key = .155; ft = (lin('#b98a58'), 'wood')     # 炉端: 白木、氷の上の魚、のれん、つるした杓
    else: tl = (lin('#d6d2c4'), 'tile', (.10, .10)); s.shell((lin('#77736c'), 'conc'), tl, tl, (lin('#4a3a2e'), 'paint'), base=RED); s.key = .165; ft = (STEEL, 'metal')                                # 立ち飲み: 白タイル、たる、ステンレス
    [s.box(x, D / 2, s.hc - .12, .11, D - .12, .11, wd, 'wood') for x in (1.2, 2.8, 4.4, 6.)]; food = [lin(c) for c in ('#a8642c', '#5f8f3a', '#d9b44a', '#c9483a')]
    with s.wall('B'):                                                         # 厨房の奥: 棚・瓶・器・短冊
        s.box(W / 2, -.24, .06, W - .3, .44, .86, STEEL, 'metal'); rs, bs = s.shelves(.2, W - .2, -.01, 1.15, 2.05, 3, .28, wd, bay=.95, led=.16, tint=WARM); [(s.bottles(a, b, -.17, z, g * .97) if (i + k) % 3 else s.bowls(a, b, -.15, z, s.r.choice((WHITE, NAVY, CREAM, lin('#5a4a3a'))), .06, 5)) for k, (z, g) in enumerate(rs) for i, (a, b) in enumerate(bs)]; [s.card(.28 + i * .168, -.03 - .004 * (i % 2), 2.12 + .01 * (i % 3), .135, .56, f'tan:{i * 7 % 20}') for i in range(40)]
    y = 3.75; zt = 1.03 if v != 2 else 1.09; counter(s, .9, W - .5, y, .55, zt - .01, ft, (lin('#c08a52') if v < 2 else STEEL, 'wood' if v < 2 else 'metal')); s.box((W + .4) / 2, y + .32, 1.02, W - 1.4, .24, .22, wd, 'wood', e=.01); [s.condiments(x, y - .02, zt) for x in (1.6, 3.2, 4.8, 6.2)]
    if v != 1: s.case(4.9, y + .32, 1.5, .28, 1.62, body=wd, rows=1, zb=1.20, fill=lambda q, a, b, yy, z: [q.plate(a + .1 + i * .2, yy + .06, z, WHITE, .08, q.r.choice((RED, lin('#d98a6a'), lin('#c9c4b4')))) for i in range(7)])
    else:                                                                     # 氷の台に魚と野菜
        s.box(3.9, y + .30, 1.22, 4.4, .34, .05, PINE, 'wood')
        with s.at(3.9, y + .26, 0, 1.27):
            for i in range(19):
                x = -2.1 + i * .232; s.box(x, .02, 0, .22, .30, .04, (.75, .82, .85), 'gloss', e=0)
                if i % 3: s.loft([(x, .0, .04, .05, .13), (x, 0, .065, .055, .14), (x, 0, .09, .02, .09)], s.r.choice((lin('#b5483a'), lin('#8a98a5'), lin('#c9a07a'))), 'gloss', 10); s.add([(x, .10, .06), (x - .05, .20, .06), (x + .05, .20, .06)], [(0, 2, 1)], lin('#7a8894'), 'gloss')
                else: [s.blob(x + q * .05, p * .07, .04, .035, .035, .06, s.r.choice((lin('#4d7a34'), lin('#d9772f'), lin('#8a3a5a'))), 'gloss', 7) for q in (-1, 1) for p in (-1, 1)]
    for x in np.arange(1.35, W - .6, .62):
        if v < 2: s.stool(x, y - .62, .72, lin('#8f1f1a') if v == 0 else OAK, wd if v else BLACK, 'gloss' if v == 0 else 'wood')
        s.mug(x + .12, y - .14, zt) if s.r.random() < .5 else s.sake(x + .1, y - .14, zt); s.plate(x - .1, y - .12, zt, s.r.choice((WHITE, NAVY, CREAM)), .075, s.r.choice(food)); s.tube([(x - .12, y - .23, zt + .006), (x + .08, y - .23, zt + .006)], .004, BIRCH, 'paint', 4)
    if v < 2:                                                                 # テーブル席
        for x in (1.35, 3.55, 5.75):
            ty = 1.55; s.table(x, ty, 1.25, .72, .70, lin('#a0703f') if v == 0 else BIRCH, '4', lc=wd); s.condiments(x + .38, ty + .2, .76); s.box(x - .5, ty + .22, .76, .16, .02, .24, wd, 'wood', e=0, front='menu:1')
            for q in (-1, 1):
                for f in (-1, 1): s.crate(x + q * .3, ty + f * .60, .06, True) if v == 0 else s.chair(x + q * .3, ty + f * .62, 0 if f > 0 else math.pi, WALNUT, NAVY)
            for i in range(9): a, b = x - .46 + (i % 5) * .19 + s.r.uniform(-.02, .02), ty - .22 + (i // 5) * .2 + s.r.uniform(-.03, .03); r = s.r.random(); s.mug(a, b, .76) if r < .35 else s.sake(a, b, .76) if r < .45 else s.plate(a, b, .76, s.r.choice((WHITE, NAVY, CREAM)), s.r.uniform(.06, .085), s.r.choice(food))
            s.pend(x, ty, 1.75, 'cone' if v else 'bulb', lin('#d9c49a') if v else BLACK, .75, .17)
    else:
        for x in (1.1, 2.75, 4.4, 6.05):                                      # たるの立ち席
            s.turn(x, 1.5, .06, [(.24, 0), (.30, .22), (.31, .42), (.30, .62), (.24, .84)], WALNUT, 'wood', 18); [s.turn(x, 1.5, .06 + z, [(r, 0), (r + .003, .04)], IRON, 'metal', 18, False) for z, r in ((.10, .276), (.28, .306), (.54, .308), (.72, .278))]; s.turn(x, 1.5, .90, [(.36, 0), (.37, .015), (.36, .035)], OAK, 'wood', 22); s.condiments(x + .1, 1.65, .94)
            for i in range(5): t = i * 1.0 + 3.4; q = .22; s.mug(x + q * math.cos(t), 1.46 + q * math.sin(t), .94) if s.r.random() < .5 else s.plate(x + q * math.cos(t), 1.46 + q * math.sin(t), .94, CREAM, .07, s.r.choice(food))
            s.pend(x, 1.5, 1.95, 'cone', lin('#a3201c'), .75, .18)
        [s.crate(x, .62, .06 + k * .30, False, k % 2) for x in (.55, 6.6) for k in range(4)]
    for k in 'LR':
        with s.wall(k): s.box(D / 2, -.015, .06, D - .1, .03, .95, wd if v < 2 else OAK, 'wood'); s.box(D / 2, -.02, 1.0, D - .1, .05, .04, wd, 'wood'); [s.card(.7 + i * .165 + (.25 if k == 'R' else 0), -.02, 1.75, .13, .52, f'tan:{(i * 3 + ord(k)) % 20}') for i in range(18)]; [s.card(.95 + i * 1.02, -.02, 1.12, .40, .55, 'poster:%d' % (3 if i % 2 else 15 + i), s.r.choice((None, wd))) for i in range(4)]; s.track(.9, 4.3, -.8, [(1.2 + i * 1.3, (1.2 + i * 1.3, 0, 1.6)) for i in range(3)], .55, tint=WARM)
    if v == 0: [s.lantern(.55 + i * .87, .42, 1.95, i % 4, .155, .42) for i in range(8)]; [s.lantern(1.0 + i * 1.05, 3.1, 2.12, i + 1, .13, .34) for i in range(6)]; s.box(3.4, 4.45, 2.28, .72, .05, .44, BLACK); s.card(3.4, 4.42, 2.30, .68, .40, 'tv:2', glow=.7)
    elif v == 1: s.noren(.8, W - .8, 3.25, 1.95, .42, 1, OAK); [s.lantern(x, .42, 1.95, 1, .17, .42) for x in (.6, 6.6)]; [(s.tube([(1.6 + i * .34, 4.35, 1.72), (1.6 + i * .34, 4.35, 2.2)], .008, OAK, 'wood'), s.blob(1.6 + i * .34, 4.35, 1.66, .05, .05, .05, OAK, 'wood')) for i in range(14)]; [s.sake(x, .55, .96, big=True) for x in (1.9, 2.15, 2.4, 4.8, 5.05, 5.3)]; [s.box(x, .55, .06, .95, .36, .90, WALNUT, 'wood') for x in (2.15, 5.05)]
    else: s.noren(1.0, W - 1.0, 3.2, 2.0, .42, 2, OAK); [s.lantern(1.3 + i * 1.55, .42, 1.98, (0, 3)[i % 2], .155, .42) for i in range(4)]
    s.strip(.95, W - .55, y - .30, min(2.55, s.hc - .13), .55, WARM, (0, .1, -1)) if v != 1 else [s.down(x, 3.7, .7, col=WARM) for x in (1.4, 2.4, 4.0, 5.6)]
    s.card(3.6, .10, s.hc - .34, 2.3, .34, f'name:{11 + v}', wd, .55); s.plant(6.8, 2.7, 1.2, 1, lin('#5a4a3a')); s.bits()


def ramen(s, v):
    W = s.W
    if v == 0: s.shell((lin('#7d3a30'), 'tile', (.2, .2)), (lin('#e0dcd0'), 'tile', (.10, .10)), (lin('#d8ccb0'), 'paint'), (lin('#d0cabb'), 'paint'), base=BLACK); s.key = .18; [s.box(x, D / 2, 2.05, .03, D - .1, .14, lin('#a3120e')) for x in (.065, W - .065)]; f, t, st = (lin('#a3120e'), 'gloss'), (lin('#2a2320'), 'gloss'), lin('#c8161d')           # 町中華: 赤と黒
    elif v == 1: s.shell((lin('#5d574f'), 'conc'), (lin('#8a6a45'), 'wood'), (lin('#cdbd9c'), 'paint'), (lin('#4b3626'), 'wood'), base=EBONY); s.key = .14; f, t, st = (WALNUT, 'wood'), (lin('#b07c48'), 'wood'), WALNUT                                           # 木の中華そば店
    else: s.shell((lin('#9d9b95'), 'conc'), (lin('#e8e6df'), 'brick', (.15, .075)), (lin('#e3e0d8'), 'paint'), (lin('#d9d7d0'), 'paint'), base=GREY); s.key = .22; f, t, st = (lin('#d9d6cc'), 'brick', (.15, .05)), (BIRCH, 'wood'), BIRCH                        # 白いタイルの新しい店
    bw = (RED, NAVY, WHITE)[v]; fr = (BLACK, EBONY, BIRCH)[v]; tp = (lin('#2a2320'), WALNUT, BIRCH)[v]; counter(s, 1.7, W - .3, 2.75, .55, 1.0, f, t); s.box(4.3, 3.02, 1.0, 5.2, .26, .18, f[0], f[1], e=.01, us=f[2] if v == 2 else (1, 1)); s.box(4.3, 3.0, 1.18, 5.3, .32, .035, *t[:2])
    def noodle(x, y, z): s.turn(x, y, z, [(.05, 0), (.10, .06), (.115, .085)], bw, 'gloss', 16, False); s.blob(x, y, z + .045, .095, .095, .022, lin('#c98a3c'), 'gloss', 12); [s.blob(x - .04 + k * .035, y - .03, z + .062, .032, .03, .014, lin('#c98f74'), n=8) for k in range(2)]; s.blob(x + .045, y + .04, z + .062, .028, .028, .02, lin('#e8c070'), 'gloss', 8); s.box(x - .03, y + .06, z + .06, .06, .004, .08, BLACK, e=0); [s.tube([(x + .06 + q * .012, y - .13, z + .092), (x - .02 + q * .012, y + .11, z + .10)], .0035, OAK, 'paint', 4) for q in (0, 1)]
    for i, x in enumerate(np.arange(2.1, W - .5, .66)):
        s.stool(x, 2.15, .70, st, STEEL if v != 1 else BLACK, 'gloss' if v == 0 else 'wood', 'c'); i % 2 and s.condiments(x + .33, 2.86, 1.0); noodle(x, 2.62, 1.0) if i % 3 == 0 else s.turn(x, 2.64, 1.0, [(.028, 0), (.034, .11)], (.75, .82, .85), 'gloss', 10, False)
    s.bowls(2.0, 6.6, 3.02, 1.215, bw, .085, 5); s.kitchen(2.2, 6.0, 4.05, .82); s.hood(4.0, 4.1, 3.9, .75, 1.98)
    with s.wall('B'):
        s.box(4.2, -.25, .06, 5.6, .46, .86, STEEL, 'metal'); s.fridge(.15, 1.3, -.02, 1.85, 5, 'pet', LGREY, head='cat:2', d=.55); [s.box(4.4, -.15, z, 5.0, .28, .025, STEEL, 'metal') for z in (1.35, 1.72)]; s.bowls(2.0, 4.2, -.15, 1.375, WHITE, .08, 6); s.bottles(4.4, 6.8, -.16, 1.375, .27); s.row(2.0, 6.8, -.26, 1.745, .24, ('drug', 'snack', 'can'), (.10, .16), .15)
        s.box(4.3, -.05, 2.15, 5.2, .06, .46, fr, 'wood' if v else 'paint'); [s.card(1.95 + i * .30, -.085, 2.19, .24, .38, f'tan:{i * 3 % 20}') if v == 1 else s.card(2.35 + i * .98, -.085, 2.17, .92, .42, f'menu:{(i, 0, 1)[v] % 4}', None, .6) for i in range(16 if v == 1 else 5)]
        [(s.tube([(3. + i * .22, -.62, 1.55), (3. + i * .22, -.62, 1.88)], .006, STEEL, n=5), s.blob(3. + i * .22, -.62, 1.49, .05, .05, .06, STEEL, 'metal')) for i in range(9)]; s.tube([(2.8, -.62, 1.9), (5.0, -.62, 1.9)], .010, STEEL)            # つるした玉じゃくし
    s.box(.55, 1.55, .06, .66, .48, 1.72, lin('#d9d9d6'), e=.02); s.card(.55, 1.305, .52, .60, .96, 'ticket', None, .35); s.card(.55, 1.30, 1.52, .60, .20, 'cat:18', None, .7); s.box(.55, 1.28, .50, .34, .03, .10, IRON, 'metal', e=.004); s.box(.72, 1.295, .80, .05, .02, .03, STEEL, 'metal', e=0)      # 券売機
    with s.wall('R'): s.box(D / 2, -.015, .06, D - .1, .03, 1.0, (BLACK, WALNUT, BIRCH)[v], 'wood'); [s.card(1.1 + i * .85, -.03, 1.35, .56, .78, 'poster:%d' % (9 if i % 2 else 13 + i * 4), fr) for i in range(4)]; s.track(1., 4., -.9, [(1.3 + i * .9, (1.3 + i * .9, 0, 1.7)) for i in range(3)], .7, tint=SOFT)
    with s.wall('L'): s.box(D / 2, -.015, .06, D - .1, .03, 1.0, (BLACK, WALNUT, BIRCH)[v], 'wood'); s.card(3.0, -.03, 1.3, .8, 1.1, 'poster:21', fr); [s.card(2.1 + i * .2, -.02, 1.9, .15, .55, f'tan:{i}') for i in range(3)]; s.card(4.0, -.03, 2.0, .32, .32, 'clock')
    for x in (2.3, 4.1, 5.9):                                                 # 窓ぎわの2人席
        s.table(x, .95, .70, .62, .70, tp, 'c', 'gloss' if v == 0 else 'wood'); s.condiments(x, 1.16, .76); noodle(x - .17, .90, .76); s.plate(x + .18, .92, .76, WHITE, .08, lin('#d9b070')); s.turn(x + .06, .80, .76, [(.028, 0), (.034, .11)], (.75, .82, .85), 'gloss', 10, False); [s.chair(x + q * .62, .95, -q * math.pi / 2, (BLACK, WALNUT, BIRCH)[v], (RED, NAVY, lin('#8c8f84'))[v]) for q in (-1, 1)]; s.pend(x, .95, 1.8, ('cone', 'drum', 'globe')[v], (lin('#c8161d'), CREAM, WHITE)[v], .6, (.18, .17, .14)[v])
    z = min(2.5, s.hc - .05); s.strip(1.8, W - .4, 2.55, z, .8, SOFT, (0, .1, -1)); s.box(4.3, 2.55, z, 5.2, .10, .05, BLACK); [s.tube([(x, 2.55, z), (x, 2.55, s.hc)], .005, BLACK, n=4) for x in (2.2, 4.3, 6.4)]; s.noren(2.2, 6.4, 1.62, s.hc - .62, .42, (3, 5, 4)[v], EBONY); [s.tube([(x, 1.62, s.hc - .2), (x, 1.62, s.hc)], .005, BLACK, n=4) for x in (2.3, 6.3)]; s.card(3.6, .10, s.hc - .36, 2.4, .36, f'name:{14 + v}', None, .7); s.lite(1., 2., s.hc - .1, .8, (0, 0, -1), 80, SOFT); s.plant(.45, .5, 1.1, 1, (RED, CREAM, WHITE)[v]); s.bits(); v == 0 and [s.lantern(x, .42, 1.95, 1, .15, .4) for x in (1.45, 6.75)]


def drug(s, v):
    W = s.W; ac, ac2 = ((lin('#ffd400'), lin('#c8161d')), (lin('#e4007f'), WHITE), (lin('#0a4d9c'), lin('#f2b600')))[v]; s.shell((lin('#c4c1b8'), 'tile', (.45, .45)), (WHITE, 'paint'), (WHITE, 'paint'), (WHITE, 'paint'), base=GREY); s.grid(.6); s.key = .29; s.amb = .48; g1, g2 = (('drug', 'cosme'), ('cosme', 'drug'), ('drug', 'snack'))[v]; day = (1, .97, .93)
    [s.panel(W / 2, y, W - .6, .12, 3., col=(1, .98, .95), g=2.) for y in (.95, 2.0, 3.1, 4.2)]; s.ac(3.6, 1.45); s.bits(); h = 2.1; hd = ac2 if v != 1 else ac
    with s.wall('B'): rs, bs = s.shelves(.1, W - .1, 0, .16, h, 6, .32, LGREY, 'paint', bay=.9, led=.12, tint=day); [(s.row(a, b, -.30, z, q - .03, g1 if i % 3 else g2, (.055, .11), .14), s.rail(a, b, -.322, z - .026)) for z, q in rs for i, (a, b) in enumerate(bs)]; s.box(W / 2, -.18, h + .03, W - .1, .34, .36, ac); [s.card(1.3 + i * 2.3, -.355, h + .07, 1.5, .28, f'cat:{(3, 4, 5)[i]}', None, .7) for i in range(3)]
    for k in 'LR':
        with s.wall(k): a, b = (.9, D - .4) if k == 'L' else (.4, D - 1.0); rs, bs = s.shelves(a, b, 0, .16, 1.95, 6, .30, LGREY, 'paint', bay=.9, led=.10, tint=day); [(s.row(x, y, -.28, z, q - .03, g2 if k == 'L' else g1, (.05, .10), .14), s.rail(x, y, -.302, z - .026)) for z, q in rs for x, y in bs]; s.box((a + b) / 2, -.16, 2.0, b - a, .30, .32, hd); s.card((a + b) / 2, -.315, 2.03, 1.4, .26, 'cat:4' if k == 'L' else 'cat:3', None, .7)
    for i, (x, y) in enumerate(((2.35, 2.55), (4.85, 2.55), (2.35, 3.85), (4.85, 3.85))): s.gondola(x, y, 1.75, 1.42, 5, g1 if i % 2 else g2, 0, WHITE, end=g2, sizes=(.055, .10), head=f'cat:{(4, 3, 5, 4)[i]}', rail=f'rail:{1 if v == 0 else 0}')
    for k in 'LR':
        with s.wall(k): b = .45 if k == 'L' else D - .5; s.card(b, -.02, 1.3, .62, .86, 'poster', LGREY, .3); s.card(b, -.02, 2.25, .7, .3, 'cat:4', None, .6)
    if v == 1:                                                                # 化粧品の試し台(鏡と光)
        for x in (1.6, 3.6, 5.6):
            s.box(x, .95, .06, 1.5, .55, .80, WHITE, 'gloss', e=.02); s.box(x, 1.18, .86, 1.5, .05, .62, WHITE, 'gloss'); s.q((x - .28, 1.152, 1.02), (x + .28, 1.152, 1.02), (x + .28, 1.152, 1.40), (x - .28, 1.152, 1.40), (.9, .9, .9), 'mirror'); s.strip(x - .7, x + .7, 1.13, 1.47, .4, SOFT); s.box(x, 1.18, 1.48, 1.5, .10, .24, ac); s.card(x, 1.125, 1.49, 1.3, .21, 'cat:4', None, .8)
            for j in range(3):
                if j: s.box(x, .75 + j * .13, .86, 1.46, .13, .045 * j, LGREY, e=0)
                for k in range(26):                                           # 口紅・瓶・筒を1本ずつ
                    px, py, pz = x - .70 + k * .056, .75 + j * .13, .861 + .045 * j; c = s.r.choice([lin(q) for q in ('#c8304a', '#e4a0b0', '#8a2a3a', '#d9b48a', '#f3e6da', '#5a3a6a')])
                    if j == 0: s.cyl(px, py, pz, .010, .035, BLACK if k % 2 else BRASS, 'gloss', n=7); s.cyl(px, py, pz + .035, .007, .022, c, 'gloss', .004, 6)
                    elif k % 2 == 0: s.bottle(px, py, pz, s.r.uniform(.09, .13), c, False, 8, .020)
            [s.card(x + q * .5, 1.15, .98, .34, .46, 'poster:%d' % (1 + 8 * (q > 0))) for q in (-1, 1)]
    else:                                                                     # 店先の山積み: 紙の束・特売
        for x in (1.3, 3.0, 4.7, 6.1):
            s.box(x, .85, .06, 1.2, .62, .16, lin('#8a6238'), 'wood')
            for k in range(3 if x < 4 else 2):
                for i in range(4): c = s.r.choice((WHITE, lin('#cfe3f0'), lin('#f3d7dd'), lin('#dcebcf'))); z = .22 + k * .25; [s.turn(x - .42 + i * .28 + a * .068, .62 + b, z, [(.062, 0), (.066, .02), (.066, .10), (.060, .115), (.060, .125), (.066, .14), (.066, .21), (.02, .235)], c, 'gloss', 10) for a in (-1, 1) for b in (0, .14)] if x in (3.0, 6.1) else s.box(x - .42 + i * .28, .85, z, .27, .5, .24, c, 'gloss', e=.03, front='drug:%d' % s.r.randint(0, 9))
            s.box(x, 1.12, .22, .03, .03, 1.25, STEEL, 'metal', e=0); s.card(x, 1.10, 1.22, .62, .44, 'pop', ac2)
    [(s.tube([(x, .5, s.hc - .30), (x, .5, s.hc)], .003, STEEL, n=4), s.card(x, .5, s.hc - .72, .38, .42, 'pop')) for x in (1.2, 2.4, 4.8, 6.)]; s.card(3.6, .10, s.hc - .40, 2.6, .38, f'name:{17 + v % 2}', None, .8); [[s.box(.42, .8 + q * .22, .06 + k * .06, .32, .015, .18, hd, e=0) for q in (-1, 1)] + [s.box(.42 + q * .155, .8, .06 + k * .06, .012, .44, .18, hd, e=0) for q in (-1, 1)] for k in range(6)]


def game(s, v):
    W = s.W; neon = lambda pts, c, r=.012: (s.tube(pts, r, c, 'paint', 6, 1.5), [s.lite(*((np.array(a) + b) / 2 - np.array([0, .10, 0])), .12, col=c) for a, b in zip(pts, pts[1:])])

    def crane(x, y, a, c, near=False):
        """クレーンゲーム: 下の台・操作盤・ガラスの箱・ぬいぐるみの山・光る看板"""
        with s.at(x, y, a, .06):
            w, d = .92, .86; s.box(0, 0, 0, w, d, .78, WHITE, 'gloss', e=.02); s.box(0, -d / 2 - .004, .12, w - .16, .012, .44, c, 'gloss', e=0); s.box(.20, -d / 2 - .012, .18, .30, .012, .26, BLACK, 'gloss', e=0); s.box(-.22, -d / 2 - .012, .30, .10, .012, .14, STEEL, 'metal', e=0); s.box(0, -d / 2 - .09, .66, w, .20, .12, c, 'gloss', e=.02); [s.cyl(-.26 + k * .16, -d / 2 - .11, .78, .028, .018, q, 'gloss', n=10, glow=1.) for k, q in enumerate((lin('#ff4fa0'), lin('#5ff0ff')))]; s.card(.22, -d / 2 - .193, .67, .30, .09, 'pop')
            s.box(0, 0, .78, w - .06, d - .06, .06, s.r.choice((lin('#7fd0b8'), lin('#f3b8d0'))), e=0); [s.box(i * (w / 2 - .025), j * (d / 2 - .025), .78, .05, .05, .92, WHITE, 'gloss', e=.006) for i in (-1, 1) for j in (-1, 1)]; s.q((-w / 2, -d / 2 + .004, .80), (w / 2, -d / 2 + .004, .80), (w / 2, -d / 2 + .004, 1.68), (-w / 2, -d / 2 + .004, 1.68), (.93, .96, .97), 'glass', cell=9)
            for i in range(20 if near else 13): s.plush(s.r.uniform(-.34, .34), s.r.uniform(-.32, .26), .84 + s.r.choice((0, 0, .09)), s.r.uniform(.055, .095), near)
            s.tube([(-.4, 0, 1.62), (.4, 0, 1.62)], .012, STEEL); s.cyl(.1, 0, 1.40, .05, .14, STEEL, 'metal', n=10); s.tube([(.1, 0, 1.54), (.1, 0, 1.62)], .008, BLACK); [s.tube([(.1, 0, 1.42), (.1 + .09 * math.cos(t), .09 * math.sin(t), 1.34), (.1 + .05 * math.cos(t), .05 * math.sin(t), 1.24)], .008, STEEL, n=5) for t in (0, 2.1, 4.2)]
            s.box(0, 0, 1.70, w, d, .28, c, 'gloss', e=.02); s.card(0, -d / 2 - .006, 1.72, w - .06, .24, 'marq:%d' % s.r.randint(0, 2), None, 1.0); s.box(0, -d / 2 + .06, 1.685, w - .14, .02, .012, COOL, glow=2.2); s.lite(0, -.25, 1.62, .40, (0, .1, -1), 85, COOL); [s.box(i * (w / 2 - .006), -d / 2 - .004, .84, .012, .010, .80, c, glow=.9) for i in (-1, 1)]

    def cab(x, y, a, c):
        """ビデオゲームの筐体"""
        with s.at(x, y, a, .06):
            s.box(0, .05, 0, .66, .72, .70, BLACK, 'gloss', e=.02); s.box(0, -.32, .60, .68, .34, .12, c, 'gloss', e=.02); s.box(0, .10, .70, .66, .52, .85, BLACK, 'gloss', e=.03); s.card(0, -.225, .90, .54, .44, 'game', None, .8, .10); s.box(0, -.06, 1.42, .70, .30, .24, c, 'gloss', e=.02); s.card(0, -.214, 1.44, .64, .20, 'marq', None, 1.1); s.tube([(-.18, -.34, .72), (-.18, -.34, .80)], .008, STEEL); s.blob(-.18, -.34, .79, .02, .02, .035, RED, 'gloss')
            [s.cyl(.02 + (k % 3) * .06, -.36 + (k // 3) * .06, .72, .018, .012, lin(q), 'gloss', n=8, glow=.8) for k, q in enumerate(('#ff4fa0', '#ffe14a', '#5ff0ff', '#7bff6b', '#ff6b4a', '#ffffff'))]; s.box(.15, -.314, .28, .16, .008, .22, IRON, 'metal', e=0); [s.box(.11 + q * .08, -.320, .42, .035, .006, .05, RED, 'gloss', glow=.8) for q in (0, 1)]; [s.box(q * .335, .02, .10, .006, .60, 1.35, c, 'gloss', e=0) for q in (-1, 1)]; s.lite(0, -.55, 1.1, .16, col=(.6, .75, 1.)); s.lite(0, -.45, 1.35, .10, col=(1, .7, .8))
    if v == 0:                                                                # クレーンゲームの並ぶ明るい店
        s.shell((lin('#c9a86a'), 'tile', (.5, .5)), (lin('#d94a7a'), 'paint'), (lin('#5a3a8e'), 'paint'), (lin('#d9d5cf'), 'paint'), base=WHITE); s.key = .25; pal = [lin(c) for c in ('#e4007f', '#0097a7', '#f2b600', '#6a3a8e', '#0a4d9c')]
        [crane(.75 + i * 1.14, 4.75, 0, pal[i % 5]) for i in range(6)]; [crane(1.9 + i * 1.14, 2.75, 0, pal[(i + 2) % 5]) for i in range(4)]; [crane(x, y, a, pal[int(y)], y < 2) for x, y, a in ((.62, 3.3, math.pi / 2), (6.58, 3.3, -math.pi / 2), (.62, 1.4, math.pi / 2), (6.58, 1.4, -math.pi / 2))]; crane(2.75, 1.05, .0, pal[1], True); crane(4.45, 1.05, 0., pal[0], True); [s.panel(x, y, 1.2, .3, 1., col=(1, .95, .96)) for x in (1.2, 3.6, 6.0) for y in (1.7, 3.7)]
        with s.wall('B'): s.box(W / 2, -.04, 2.15, W - .1, .06, .5, lin('#ffd400')); [s.card(1.3 + i * 2.3, -.08, 2.18, 1.9, .44, f'marq:{i}', None, .9) for i in range(3)]
        for k in 'LR':
            with s.wall(k): s.box(D / 2, -.02, .06, D - .1, .03, .5, WHITE); [s.card(.7 + i * 1.02, -.02, 1.75, .62, .86, 'poster', lin('#ffd400'), .25) for i in range(5)]
        for i in range(8): x = .4 + i * .78; s.tube([(x + t * .39, 1.9, s.hc - .06 - .16 * math.sin(math.pi * t / 2)) for t in (0, 1, 2)], .006, WHITE); [s.add([(x + k * .16, 1.9, s.hc - .19), (x + k * .16 + .11, 1.9, s.hc - .19), (x + k * .16 + .055, 1.9, s.hc - .36)], [(0, 1, 2)], s.r.choice(pal), 'cloth') for k in range(4)]
    elif v == 1:                                                              # 暗いビデオゲームの店: 画面と蛍光色の線
        s.shell((lin('#2a2140'), 'cloth'), (lin('#1c1a2e'), 'paint'), (lin('#1f1b33'), 'paint'), (lin('#121118'), 'paint'), base=lin('#3a2a6a')); s.key = .085; s.amb = .5; pal = [lin(c) for c in ('#6a3a8e', '#0a4d9c', '#c8161d', '#0097a7')]; pk, cy = (1., .18, .55), (.15, .75, 1.)
        for y, a, xs in ((4.75, 0, np.arange(.7, W - .3, .82)), (2.9, 0, np.arange(1.6, W - 1.2, .82)), (2.05, math.pi, np.arange(1.6, W - 1.2, .82))): [(cab(x, y, a, pal[i % 4]), s.stool(x, y - .75 * math.cos(a), .45, BLACK, STEEL, 'gloss', 'c') if i % 2 == 0 else None) for i, x in enumerate(xs)]
        with s.wall('B'): neon([(.2, -.05, 2.05), (W - .2, -.05, 2.05)], pk); neon([(.2, -.05, 2.18), (W - .2, -.05, 2.18)], cy); s.hc > 2.75 and s.card(3.6, -.03, 2.26, 2.4, .42, 'name:19', None, 1.2)
        for k in 'LR':
            with s.wall(k): neon([(.2, -.04, 2.05), (D - .2, -.04, 2.05)], pk); neon([(.2, -.04, .30), (D - .2, -.04, .30)], cy); [s.card(.9 + i * .95, -.02, .95, .62, .86, 'poster', BLACK, .35) for i in range(4)]
        for y in (1.3, 3.2): neon([(.4, y, s.hc - .05), (2.6, y, s.hc - .05), (3.4, y + .6, s.hc - .05), (W - .4, y + .6, s.hc - .05)], cy if y > 2 else pk, .016)
        for x in (1.2, 5.9):                                                  # 窓ぎわの大型機
            with s.at(x, .95, 0, .06): s.box(0, .1, 0, 1.25, .8, .20, lin('#22222a'), 'gloss', e=.02); [s.box(-.42 + i * .28, -.05, .201, .24, .36, .006, q, glow=.9) for i, q in enumerate((pk, cy, pk, cy))]; [s.tube([(q * .5, .0, .2), (q * .5, .0, 1.0), (q * .3, .0, 1.05)], .022, STEEL, n=8) for q in (-1, 1)]; s.box(0, .38, .20, 1.2, .26, 1.75, BLACK, 'gloss', e=.03); s.card(0, .245, .95, 1.05, .70, 'game', None, .7); s.card(0, .24, 1.68, 1.1, .24, 'marq:3', None, 1.2); s.lite(0, -.1, 1.2, .3, col=(.7, .6, 1.)); [s.turn(q * .45, .25, .40, [(.12, 0), (.02, .001)], IRON, 'metal', 14, False) for q in ()]
        [s.down(x, y, .35, col=(1., .75, .9)) for x in (1.2, 3.6, 6.0) for y in (1.4, 3.6)]; cab(3.1, .95, 0, pal[3]); cab(4.0, .95, 0, pal[2])
    else:                                                                     # カプセルトイの壁
        s.shell((lin('#d9d6cf'), 'tile', (.6, .6)), (lin('#ffd400'), 'paint'), (WHITE, 'paint'), (WHITE, 'paint'), base=lin('#e4007f')); s.key = .28; s.amb = .45

        def gacha(x0, n, y, rows=3, near=False):
            """カプセルトイの機械: 絵の窓・回すつまみ・硬貨の口・取り出し口"""
            for i in range(n):
                for k in range(rows):
                    x, z = x0 + (i + .5) * .31, .14 + k * .50; c = lin(s.r.choice(('#ffffff', '#ffffff', '#c8161d', '#0a4d9c', '#e4007f', '#0097a7'))); s.box(x, y - .20, z, .296, .38, .485, c, 'gloss', e=.012, skip='kb'); s.card(x, y - .393, z + .235, .262, .225, s.r.choice(('snack', 'cosme', 'cover', 'game')), None, .35)
                    s.turn_y(x - .055, y - .392, z + .135, .042, .03, LGREY, n=14 if near else 8); s.box(x - .055, y - .428, z + .128, .07, .012, .014, CHAR, e=0); s.box(x + .075, y - .392, z + .04, .10, .008, .11, BLACK, e=0); near and s.box(x + .07, y - .394, z + .175, .05, .010, .025, STEEL, 'metal', e=0); s.r.random() < .3 and s.blob(x + .075, y - .42, z + .045, .03, .03, .06, s.r.choice((RED, NAVY, MUSTARD, TEAL)), 'gloss', 8)
            w = n * .31; s.box(x0 + w / 2, y - .20, .06, w, .36, .08, CHAR); s.box(x0 + w / 2, y - .20, .14 + rows * .50, w, .40, .05, WHITE)
        with s.wall('B'): gacha(.12, 22, 0, 4); s.box(W / 2, -.05, 2.25, W - .1, .06, .42, lin('#e4007f')); s.card(3.6, -.09, 2.28, 2.6, .36, 'marq:4', None, .9)
        with s.wall('L'): gacha(.9, 13, 0, 4); s.card(3., -.03, 2.28, 1.9, .36, 'marq:4', None, .8)
        with s.wall('R'): gacha(.5, 14, 0, 4); s.card(2.4, -.03, 2.28, 1.9, .36, 'marq:4', None, .8)
        for f in (0, math.pi):
            with s.at(3.6, 2.9, f): gacha(-2.02, 13, 0, 3)
        s.box(3.6, 2.9, 1.70, 4.1, .1, .35, lin('#0097a7')); s.card(3.6, 2.84, 1.72, 2.2, .30, 'marq:4', None, .9)
        for x in (1.75, 5.35):
            with s.at(x, 1.25, 0): gacha(-.93, 6, 0, 2, True); s.card(0, -.2, 1.22, 1.3, .32, 'marq:4', WHITE, .8)
        s.turn(3.55, .95, .06, [(.40, 0), (.40, .55), (.42, .60)], lin('#e4007f'), 'gloss', 22, False)
        for t in np.arange(0, 60, .55): q = .35 * math.sqrt(s.r.random()); x, y, z = 3.55 + q * math.cos(t), .95 + q * math.sin(t), .56 + s.r.choice((0, .05, .10)) * (q < .28); s.turn(x, y, z, [(.012, 0), (.030, .012), (.036, .034)], (.85, .88, .9), 'gloss', 8, False); s.turn(x, y, z + .034, [(.037, 0), (.032, .020), (.012, .035)], lin(s.r.choice(('#c8161d', '#0a4d9c', '#ffd400', '#0b7a3e', '#e4007f', '#f47b00'))), 'gloss', 8)      # カプセルの山
        [s.panel(x, y, 1.6, .12, 1.2, col=(1, .98, .96)) for x in (1.2, 3.6, 6.0) for y in (1.3, 2.4, 4.0)]
    s.card(3.6, .10, s.hc - .40, 2.4, .38, f'name:{19 + (v == 2)}', None, 1.); s.bits()


def bakery(s, v):
    W = s.W; wd = (OAK, PINE, lin('#5b4636'))[v]
    if v == 0: s.shell((lin('#9a7650'), 'plank', (1.2, .14)), (lin('#b98f6a'), 'brick', (.21, .07)), (lin('#d9cdb4'), 'paint'), (lin('#cfc4ae'), 'paint'), base=WALNUT); s.key = .19
    elif v == 1: s.shell((lin('#b8ab94'), 'tile', (.30, .30)), (lin('#e6e2d6'), 'brick', (.15, .075)), (lin('#dfd6c4'), 'paint'), (lin('#d3b98e'), 'wood'), base=PINE); s.key = .225
    else: s.shell((lin('#6e6a64'), 'conc'), (lin('#33302d'), 'paint'), (lin('#7f4a34'), 'brick', (.21, .07)), (lin('#2b2623'), 'paint'), s.H - .22, base=BLACK); s.key = .14; s.skeleton(BLACK, False, 4.4)
    with s.wall('B'):                                                         # 奥: 窓ごしの工房と、かごの棚
        s.q((.35, -.02, 1.0), (3.15, -.02, 1.0), (3.15, -.02, 2.15), (.35, -.02, 2.15), lin('#c9c6bd'), 'tile', (.1, .1)); [s.box(1.75, -.06, z, 2.9, .07, .06, wd, 'wood') for z in (.95, 2.16)]; [s.box(x, -.06, 1.0, .05, .07, 1.2, wd, 'wood') for x in (.33, 1.75, 3.17)]; s.box(1.05, -.10, 1.05, .95, .10, .85, STEEL, 'metal', e=.02); [(s.box(1.05, -.155, 1.12 + k * .27, .8, .01, .20, (1., .55, .22), glow=.9), s.tube([(.7, -.18, 1.34 + k * .27), (1.4, -.18, 1.34 + k * .27)], .010, STEEL)) for k in range(3)]; s.lite(1.05, -.5, 1.5, .25, col=(1, .6, .3))
        [s.box(2.35, -.10, 1.05 + k * .13, .75, .12, .012, STEEL, 'metal', e=0) for k in range(8)]; [s.bread(2.0, 2.7, -.16, 1.062 + k * .13, .11, k % 4) for k in range(7)]; [s.box(2.35 + q * .38, -.10, 1.0, .02, .12, 1.15, STEEL, 'metal', e=0) for q in (-1, 1)]
        rs, bs = s.shelves(3.5, 7.05, 0, .95, 2.25, 4, .34, wd, led=.20, bay=.88, tint=WARM); [s.tray((a + b) / 2 + q * .2, -.18, z, .38, .29, tag=k % 2 == 0) for k, (z, g) in enumerate(rs) for a, b in bs for q in (-1, 1)]; s.box(5.27, -.2, .06, 3.55, .40, .88, wd, 'wood'); s.card(5.2, -.03, 2.36, 2.0, .36, 'name:21', wd, .4)
    for x, y, w in ((2.0, 2.55, 2.1), (4.75, 2.55, 2.1)):                     # 中央の平台(2段)
        s.box(x, y, .06, w - .1, .85, .10, BLACK); s.box(x, y, .16, w, .95, .56, wd, 'wood', e=.012); s.box(x, y, .72, w + .06, 1.0, .035, BIRCH if v < 2 else OAK, 'wood'); [s.tray(x - w / 2 + .24 + i * .41, y - .26, .755, .37, .40) for i in range(5)]; s.box(x, y + .24, .92, w - .1, .42, .03, wd, 'wood'); [s.box(x + i * (w / 2 - .12), y + .24, .755, .04, .36, .17, wd, 'wood') for i in (-1, 1)]; [s.tray(x - w / 2 + .28 + i * .39, y + .24, .95, .36, .36) for i in range(5)]
        [s.pend(x + q * .6, y, 1.85, ('cone', 'globe', 'cone')[v], (lin('#b8322c'), WHITE, BLACK)[v], .75, .16, WARM if v != 1 else SOFT) for q in (-1, 1)]
    for x, w in ((1.7, 2.2), (5.2, 2.2)): s.box(x, .72, .06, w, .55, .60, wd, 'wood', e=.012); s.box(x, .72, .66, w + .06, .60, .035, BIRCH, 'wood'); [s.tray(x - w / 2 + .27 + i * .42, .70, .695, .38, .44) for i in range(5)]; [s.pend(x + q, .75, 1.95, 'bulb', BLACK, .6) for q in (-.5, .5)]        # 窓ぎわの台
    [s.tube([(3.45 + q * .06, .75 + q * .03, .30), (3.42 + q * .10, .72 + q * .05, 1.02)], .035, lin('#b87838'), 'gloss', 8) for q in (-1, 0, 1, 2)]; s.turn(3.5, .75, .06, [(.17, 0), (.20, .4), (.205, .42)], lin('#8a6238'), 'cloth', 16, False)          # バゲットのかご
    counter(s, 4.6, 6.9, 4.1, .5, .95, (wd, 'wood') if v != 1 else (lin('#e6e2d6'), 'tile', (.1, .1)), (BIRCH, 'wood')); s.pos(5.3, 4.1, .95); s.case(6.35, 4.08, .95, .45, 1.32, 0, wd, zb=.96, rows=1, fill=lambda q, a, b, y, z: q.bread(a, b, y, z, .28)); [s.box(4.85, 4.1, .95 + k * .012, .34, .26, .01, lin('#c9a26a'), 'wood', e=0) for k in range(8)]
    with s.wall('L'): [s.box(2.6, -.15, z, 2.9, .28, .03, wd, 'wood') for z in (1.45, 1.85)]; s.row(1.2, 4.0, -.26, 1.48, .24, ('cosme', 'snack', 'can'), (.08, .11), .1, full=.85); [s.plant(1.4 + i * .8, -.14, .32, 2, s.r.choice((WHITE, lin('#b5694a'))), .065, z=1.88) for i in range(4)]; [s.tray(1.5 + i * .55, -.28, .92, .46, .36) for i in range(5)]; s.box(2.6, -.28, .06, 2.9, .46, .84, wd, 'wood'); s.box(2.6, -.28, .89, 2.95, .5, .03, BIRCH, 'wood'); s.strip(1.2, 4.0, -.27, 1.448, .25, WARM); s.track(1.2, 4., -1.0, [(1.6 + i * .9, (1.6 + i * .9, 0, 1.5)) for i in range(3)], .7, tint=WARM)
    with s.wall('R'): slats(s, .5, D - .1, -.02, .06, 1.0, wd, .10, .055); s.box(D / 2 + .2, -.03, 1.06, D - .6, .06, .04, wd, 'wood'); s.box(D - .95, -.14, 1.75, 1.1, .26, .03, wd, 'wood'); s.row(D - 1.45, D - .45, -.24, 1.78, .24, 'cosme', (.09, .12), .1); s.box(D - .95, -.14, 1.4, 1.1, .26, .03, wd, 'wood'); s.bottles(D - 1.45, D - .45, -.14, 1.43, .24, [lin('#7a4a1c'), lin('#8a1f2b'), lin('#c9a24a')], .1); s.card(2.6, -.03, 1.35, .95, .68, 'menu:%d' % (3, 1, 0)[v], wd); s.card(3.55, -.03, 1.3, .5, .7, 'poster:11', wd); s.card(1.5, -.03, 1.4, .6, .45, 'art:0', wd); s.track(1.2, 4., -.9, [(1.6 + i * .9, (1.6 + i * .9, 0, 1.5)) for i in range(3)], .8, tint=WARM)
    s.track(3.4, 7.0, 3.7, [(x, (x, D - .2, 1.6)) for x in (3.9, 5.0, 6.1)], .8, tint=WARM); s.plant(6.75, 1.7, 1.6, 0, CREAM, .19); s.plant(.42, .5, 1.2, 0, lin('#b5694a')); s.box(3.45, 1.45, .06, .55, .42, .8, wd, 'wood'); [s.box(3.45, 1.45, .86 + k * .014, .42, .30, .011, lin('#a8804e'), 'wood', e=0) for k in range(9)]; [s.tube([(3.38 + k * .05, 1.35, 1.0), (3.38 + k * .05, 1.55, 1.0), (3.39 + k * .05, 1.35, 1.03)], .004, STEEL, n=4) for k in range(3)]; s.board(6.7, .65, 'menu:3', wd); s.bits(v != 2)


def salon(s, v):
    W = s.W
    if v == 2:                                                                # 医院の待合: 木の格子、丸い受付、間接照明、いす
        s.shell((lin('#c2ab88'), 'plank', (1.4, .16)), (lin('#ded8cb'), 'paint'), (lin('#d9d4c6'), 'paint'), (lin('#dcd8ce'), 'paint'), base=OAK); s.key = .225; s.amb = .45; n = 14; tc = (TEAL, lin('#c9a98c'))
        slats(s, 3.5, 7.05, 5.35, .06, s.hc, OAK, .10, .045); s.box(5.3, 5.2, s.hc - .10, 3.5, .10, .08, WHITE); s.strip(3.6, 7.0, 5.3, s.hc - .10, .5, WARM, (0, .5, -1)); f = lambda t, k=1.: (5.3 + 1.6 * k * math.copysign(abs(math.cos(t)) ** .6, math.cos(t)), 4.5 - .85 * k * abs(math.sin(t)) ** .6)
        for i in range(n): a0, a1 = (math.pi * (1. + (i + k) / n) for k in (0, 1)); p, q, g0, g1, h0, h1 = f(a0), f(a1), f(a0, 1.03), f(a1, 1.03), f(a0, .72), f(a1, .72); s.q((*p, .16), (*q, .16), (*q, 1.02), (*p, 1.02), lin('#efece4'), 'gloss', cell=.5); s.q((*g0, 1.02), (*g1, 1.02), (*g1, 1.06), (*g0, 1.06), OAK, 'wood'); s.q((*g0, 1.06), (*g1, 1.06), (*h1, 1.06), (*h0, 1.06), OAK, 'wood'); s.q((*p, .06), (*q, .06), (*q, .16), (*p, .16), CHAR)
        s.pos(4.7, 3.95, 1.06); s.screen(5.9, 4.0, 1.06, .42); s.plant(5.35, 3.85, .42, 2, WHITE, .07, z=1.06); s.card(5.3, 5.30, 1.75, 1.9, .36, 'name:24', None, .6); s.box(6.4, 3.95, 1.06, .16, .22, .03, WHITE, top='menu:1', e=0)
        for y in (1.25, 2.55):
            for i in range(4):
                with s.at(.9 + i * .66, y, 0, .06): s.box(0, 0, .34, .56, .50, .11, tc[i % 2], 'cloth', e=.035); s.box(0, .23, .42, .56, .11, .42, tc[i % 2], 'cloth', e=.035); [s.tube([(a * .22, b * .18, 0), (a * .20, b * .16, .35)], .014, OAK, 'wood') for a in (-1, 1) for b in (-1, 1)]; [s.tube([(a * .29, .20, .36), (a * .29, .20, .60), (a * .29, -.18, .60), (a * .29, -.18, .36)], .012, OAK, 'wood') for a in (-1, 1)]
        s.sofa(5.1, 1.45, math.pi, 1.9, lin('#8fa09a')); s.rtable(5.1, 2.3, .34, .40, OAK); [s.stack(5.0 + i * .1, 2.25 + i * .06, .46 + i * .01, 1, 'mag', .008, .19, .26) for i in range(3)]
        with s.wall('B'): s.card(1.75, -.05, 1.35, 1.35, .78, 'tv:1', BLACK, .85, t=.04); s.card(.65, -.03, 1.4, .5, .7, 'poster:5', OAK); s.card(2.95, -.03, 1.4, .5, .7, 'poster:14', OAK)
        with s.wall('L'): s.bookcase(3.2, 4.8, 0, .16, 1.25, 3, .28, OAK, .08, .45, .8); s.box(1.9, -.02, .85, 2.0, .03, .10, OAK, 'wood'); s.card(1.4, -.03, 1.3, .8, .6, 'art:1', OAK); s.card(2.5, -.03, 1.3, .8, .6, 'art:3', OAK); s.box(4.4, -.18, 1.29, .28, .28, .32, WHITE, 'gloss', e=.03); s.turn(4.4, -.18, 1.61, [(.10, 0), (.12, .12), (.05, .30)], (.7, .82, .88), 'gloss', 14)
        with s.wall('R'): s.box(1.55, -.03, .06, .95, .06, 2.05, OAK, 'wood'); s.box(1.93, -.07, 1.0, .03, .05, .16, STEEL, 'metal', e=0); s.card(3.2, -.03, 1.25, .8, 1.05, 'poster:8', OAK)
        [s.down(x, y, .9, .05, SOFT) for x in (1., 2.4, 3.8, 5.2, 6.5) for y in (1.2, 2.6, 4.)]; [s.pend(3.75 + i * .28, 3.0 + (i % 2) * .3, 2.0 + .18 * (i % 3), 'globe', WHITE, .3, .09 + .02 * (i % 2), SOFT) for i in range(4)]; s.plant(6.7, 2.9, 1.8, 0, WHITE, .2); s.plant(.45, .55, 1.6, 0, WHITE, .18); s.plant(6.7, .5, 1.1, 1, CREAM); s.ac(2.4, 1.9); s.bits(); return
    if v == 0: s.shell((lin('#b8976c'), 'plank', (1.2, .15)), (lin('#d3ccbf'), 'conc'), (lin('#dcd6ca'), 'paint'), (lin('#d6d2c8'), 'paint'), base=OAK); s.key = .215; wd, seat, mt = OAK, lin('#8c8a7c'), BLACK                                    # 自然な木の美容室
    else: s.shell((lin('#4a382c'), 'plank', (1.2, .14)), (lin('#2d3234'), 'paint'), (lin('#8a4c36'), 'brick', (.21, .07)), (lin('#1f1e1e'), 'paint'), s.H - .22, base=BLACK); s.skeleton(BLACK, False, 3.0); s.key = .125; wd, seat, mt = WALNUT, lin('#3a1c14'), BRASS     # 革いすの理容室
    lt = (SOFT, WARM)[v]; tr = (WHITE, BLACK)[v]

    def seatset(x, y, a):
        """足のせ・肘かけつきの油圧いす。背は −y"""
        with s.at(x, y, a, .06):
            s.turn(0, 0, 0, [(.31, 0), (.30, .025), (.06, .05), (.05, .30)], STEEL, 'metal', 20, False); s.box(0, 0, .32, .56, .54, .14, seat, 'gloss', e=.045); s.box(0, -.27, .44, .54, .13, .68 if v else .56, seat, 'gloss', e=.045); v and (s.box(0, -.30, 1.14, .28, .10, .16, seat, 'gloss', e=.035), [s.blob(i * .13, -.345, .60 + j * .13, .012, .008, .014, BRASS, 'metal', 6) for i in (-1, 0, 1) for j in range(4)])
            [(s.box(i * .31, .03, .54, .07, .44, .05, seat if v else mt, 'gloss', e=.015), s.tube([(i * .31, .2, .36), (i * .31, .2, .54)], .016, STEEL), s.tube([(i * .31, -.16, .36), (i * .31, -.16, .54)], .016, STEEL)) for i in (-1, 1)]; s.tube([(-.16, .24, .30), (-.16, .46, .12), (.16, .46, .12), (.16, .24, .30)], .014, STEEL); s.box(0, .46, .10, .36, .10, .02, STEEL, 'metal'); s.tube([(.05, .05, .15), (.30, .12, .12)], .012, STEEL)

    def station(x):
        """壁の座標: 鏡・棚・道具(瓶、ブラシ、ドライヤーと線)"""
        if v == 0: s.q((x - .36, -.035, .95), (x + .36, -.035, .95), (x + .36, -.035, 2.05), (x - .36, -.035, 2.05), (.92, .94, .94), 'mirror', cell=9); [s.box(x + q * .38, -.025, .92, .045, .05, 1.17, wd, 'wood') for q in (-1, 1)]; [s.box(x, -.025, z, .80, .05, .045, wd, 'wood') for z in (.92, 2.05)]
        else: s.turn_y(x, -.03, 1.52, .43, .05, BRASS, n=24); s.add([(x + .40 * math.cos(i * math.tau / 24), -.058, 1.52 + .40 * math.sin(i * math.tau / 24)) for i in range(24)], [tuple(range(24))], (.92, .92, .90), 'mirror')
        s.box(x, -.17, .82, .95, .32, .04, wd, 'wood', e=.01); s.box(x + .32, -.16, .60, .28, .28, .22, wd, 'wood'); [s.turn(x - .38 + i * .075, -.10, .86, [(.022, 0), (.022, .11), (.008, .13), (.008, .17)], s.r.choice((BLACK, WHITE, BRASS, lin('#6a4a34'))), 'gloss', 8) for i in range(5)]; s.tube([(x + .30, -.2, .88), (x + .42, -.24, .98)], .028, BLACK, 'gloss', 8); s.tube([(x + .34, -.2, .88), (x + .36, -.17, .95)], .014, BLACK, 'gloss', 6); s.tube([(x + .30, -.2, .87), (x + .2, -.30, .80), (x + .28, -.28, .5), (x + .4, -.05, .35)], .005, BLACK, 'gloss', 4)
    with s.wall('B'):
        [station(1.0 + i * 1.3) for i in range(5)]
        if v: s.box(W / 2, -.03, .06, W - .1, .05, .72, wd, 'wood'); [s.sconce(1.65 + i * 1.3, 1.62) for i in range(4)]; s.card(3.6, -.03, 2.25, 2.0, .36, 'name:23', BRASS, .5)
        else: s.card(3.6, -.03, 2.25, 1.7, .32, 'name:22', None, .3)
    [seatset(1.0 + i * 1.3, 4.35, s.r.uniform(-.2, .2)) for i in range(5)]; s.track(.6, W - .6, 3.6, [(1.0 + i * 1.3, (1.0 + i * 1.3, D - .15, 1.35)) for i in range(5)], .9, tr, lt); s.track(.6, W - .6, 2.5, [(1.0 + i * 1.3, (1.0 + i * 1.3, 4.3, .5)) for i in range(5)], .9, tr, lt)
    for x in (2.3, 4.9):                                                      # 道具のワゴン
        [s.box(x, 3.7, .16 + k * .22, .34, .28, .03, BLACK if v else WHITE, 'gloss', e=.004) for k in range(4)]; [s.tube([(x + i * .16, 3.7 + j * .13, .09), (x + i * .16, 3.7 + j * .13, .88)], .008, STEEL, n=5) for i in (-1, 1) for j in (-1, 1)]; [s.bottle(x - .10 + i * .07, 3.68, .85, .15, s.r.choice((WHITE, BLACK, BRASS)), False, 8, .02) for i in range(4)]
    counter(s, .5, 2.3, 1.75, .55, 1.0, (lin('#cbb798') if v == 0 else wd, 'wood'), (wd, 'wood') if v == 0 else (lin('#3a3a3c'), 'gloss')); slats(s, .5, 2.3, 1.46, .15, .95, wd, .07, .03); s.pos(1.7, 1.75, 1.0); s.plant(.8, 1.75, .45, 2, WHITE, .07, z=1.0); s.sofa(4.7, 1.35, math.pi, 1.7, (lin('#a9a08c'), lin('#4a241a'))[v], v == 1, 'cloth' if v == 0 else 'gloss'); s.rtable(4.7, 2.2, .32, .42, wd); [s.stack(4.6 + i * .12, 2.15 + i * .05, .48 + i * .01, 1, 'mag', .008, .19, .26) for i in range(3)]
    with s.wall('L'):
        rs, bs = s.shelves(3.0, 4.6, 0, .9, 2.1, 4, .24, wd, led=.14, bay=.8); [s.bottles(a, b, -.14, z, .17, [WHITE, BLACK, lin('#6a4a34'), lin('#c9b48a')], .062) for z, g in rs for a, b in bs]; s.box(3.8, -.2, .06, 1.6, .38, .78, wd, 'wood'); s.card(1.7, -.03, 1.35, .55, .76, 'poster:7', wd); s.card(2.4, -.03, 1.35, .45, .6, 'poster:1', wd)
        if v: s.box(.65, -.03, 1.5, .10, .05, .35, STEEL, 'metal'); s.turn(.65, -.18, 1.35, [(.085, 0), (.085, .06)], STEEL, 'metal', 14); [s.turn(.65, -.18, 1.41 + k * .06, [(.07, 0), (.07, .06)], c, 'paint', 14, False, 1.1) for k, c in enumerate((lin('#c8161d'), WHITE, lin('#0a4d9c')) * 3)]; s.turn(.65, -.18, 1.95, [(.085, 0), (.085, .05), (.03, .09)], STEEL, 'metal', 14)      # 回る看板
    with s.wall('R'):                                                         # 洗髪台
        for x in (1.3, 2.4): s.box(x, -.30, .06, .62, .55, .62, WHITE, 'gloss', e=.03); s.turn(x, -.34, .60, [(.12, 0), (.24, .10), (.27, .20), (.25, .21)], WHITE, 'gloss', 18, False); s.tube([(x, -.12, .82), (x, -.12, 1.02), (x, -.26, 1.0)], .012, STEEL); s.sofa(x, -1.15, 0, .60, seat, False, 'gloss', .95, .62)
        s.shelves(1.0, 2.8, 0, 1.35, 1.95, 2, .24, wd, led=.12); [s.fold(1.2 + i * .24, -.22, z, .20, .2, 5, WHITE if i % 2 else lin('#b9a88c')) for i in range(7) for z in (1.376, 1.676)]; s.card(4.3, -.03, 1.2, .62, .86, 'poster:10', wd)
    if v == 0:
        for k in 'LR':
            with s.wall(k): slats(s, .1 if k == 'L' else D - 1.9, 1.35 if k == 'L' else D - .1, -.02, .06, 2.3, OAK, .10, .05)
    with s.wall('L'): s.box(.7, -.13, 1.3, .8, .24, .03, wd, 'wood'); s.plant(.5, -.13, .34, 2, WHITE, .06, z=1.33); s.bottles(.65, 1.05, -.13, 1.33, .17, [WHITE, BLACK, lin('#c9b48a')], .07) if not v else None
    [s.pend(x, 1.5, 1.95, ('globe', 'cone')[v], (WHITE, BRASS)[v], .6, (.13, .17)[v]) for x in (3.3, 4.7, 6.1)]; s.lite(1.4, 1.6, s.hc - .1, .9, (0, 0, -1), 60, SOFT); s.plant(3.1, .55, 1.7, 0, (lin('#b9b4a8'), CHAR)[v], .2); s.plant(6.6, .55, 1.3, 1, (WHITE, BRASS)[v]); s.plant(.45, .45, 1.3, 0, (WHITE, CHAR)[v]); s.box(2.3, .6, .06, .5, .35, .7, wd, 'wood'); s.bottles(2.08, 2.52, .52, .76, .17, [WHITE, BLACK, lin('#c9b48a')], .07); s.board(1.35, .55, 'menu:1', wd); s.bits(v == 0)


def hotel(s, v):
    W = s.W; c1, c2, c3 = ((lin('#5a4a3c'), lin('#8a7a62'), lin('#6b5138')), (lin('#3a4554'), lin('#33475c'), lin('#4a5a6a')), (lin('#7a6f60'), lin('#6f7a68'), lin('#a3753c')))[v]; wl = (lin('#d6ccb8'), 'paint'); s.shell((c1, 'cloth'), wl, wl, (lin('#d9d4c8'), 'paint'), base=WALNUT); s.key = .115; s.amb = .35
    with s.wall('L'):                                                         # 頭側の壁: 張り地のパネルと間接照明、寝台
        s.q((.9, -.012, .06), (4.7, -.012, .06), (4.7, -.012, s.hc), (.9, -.012, s.hc), c2, 'cloth', cell=.36); s.box(2.8, -.05, .06, 2.9, .08, 1.02, WALNUT, 'wood'); [s.box(1.66 + i * .57, -.10, .52, .55, .05, .50, tuple(1.25 * k for k in c2), 'cloth', e=.02) for i in range(5)]; s.strip(1.4, 4.2, -.03, 1.10, .35, WARM, (0, -.3, 1)); s.box(2.8, -.05, 1.08, 2.9, .04, .015, (1, .82, .55), glow=1.3); s.card(2.8, -.03, 1.55, .95, .62, f'art:{1 + 2 * v}', WALNUT)
        s.box(2.8, -1.10, .06, 1.42, 1.96, .24, CHAR, 'cloth'); s.box(2.8, -1.10, .30, 1.46, 2.0, .24, WHITE, 'cloth', e=.05); s.box(2.8, -1.28, .46, 1.56, 1.66, .13, lin('#efece6'), 'cloth', e=.05); s.box(2.8, -.50, .585, 1.56, .12, .018, WHITE, 'cloth', e=.006); s.box(2.8, -1.78, .585, 1.58, .50, .02, c3, 'cloth', e=.006); [s.box(2.8 + q * .36, -.36, .54, .62, .38, .15, lin('#f3f1ec'), 'cloth', e=.06) for q in (-1, 1)]; [s.box(2.8 + q * .30, -.58, .56, .40, .14, .30, c3, 'cloth', e=.05) for q in (-1, 1)]; s.fold(2.8, -1.98, .605, .34, .26, 3, WHITE)
        for q in (-1, 1): x = 2.8 + q * 1.02; s.box(x, -.24, .06, .42, .40, .46, WALNUT, 'wood', e=.01); s.box(x, -.445, .32, .36, .01, .16, tuple(.8 * k for k in WALNUT), 'wood', e=0); s.blob(x, -.455, .39, .015, .01, .02, BRASS, 'metal', 6); s.lamp(x, -.24, .52, .22, .15); s.box(x + .12, -.36, .52, .10, .12, .03, BLACK if q < 0 else WHITE, 'gloss', e=.006)
    with s.wall('R'):                                                         # 机・テレビ・鏡
        s.box(2.9, -.24, .72, 2.5, .46, .04, WALNUT, 'wood', e=.008); [s.box(x, -.24, .06, .04, .44, .66, WALNUT, 'wood') for x in (1.68, 4.12)]; s.box(3.7, -.24, .20, .8, .42, .50, tuple(.85 * k for k in WALNUT), 'wood'); s.box(3.2, -.05, 1.02, 1.05, .05, .60, BLACK, 'gloss'); v and s.card(3.2, -.082, 1.04, 1.0, .56, 'tv:%d' % (v % 3), None, .7); s.q((1.75, -.03, .95), (2.35, -.03, .95), (2.35, -.03, 1.75), (1.75, -.03, 1.75), (.9, .92, .92), 'mirror', cell=9); [s.box(2.05 + q * .31, -.03, .93, .03, .04, .84, WALNUT, 'wood', e=0) for q in (-1, 1)]; s.lamp(2.45, -.18, .76, .22, .11); s.cup(2.75, -.28, .76); s.turn(3.5, -.2, .76, [(.07, 0), (.075, .02), (.06, .14), (.05, .17), (.015, .19)], BLACK, 'gloss', 12); s.stack(2.95, -.3, .76, 1, 'mag', .008, .2, .27); s.box(4.85, -.02, .06, .85, .05, 2.05, WALNUT, 'wood'); s.box(4.5, -.06, 1.0, .03, .06, .14, STEEL, 'metal', e=0)
    s.office_chair(2.62, 3.3, math.pi / 2 + .3, c3) if v == 1 else s.chair(2.55, 3.3, -math.pi / 2, WALNUT, c3); s.sofa(.62, .95, math.pi / 2, .74, c3, False, 'cloth', .70, .74); s.rtable(1.35, .85, .24, .50, WALNUT); s.cup(1.35, .85, .56); s.bottle(1.45, .95, .56, .2, (.7, .8, .82)); s.down(1.7, 4.7, .5, .05, WARM); s.down(1.7, 1.2, .25, .05, WARM)
    for x0, n in ((.13, 9), (W - .13 - .56, 9)): s.add([(x0 + k * .07, .24 + .045 * (k % 2), z) for z in (.08, s.hc - .02) for k in range(n)], [(k, k + 1, k + n + 1, k + n) for k in range(n - 1)], c3, 'cloth', [[(k * .07, 0), (k * .07 + .07, 0), (k * .07 + .07, 2.4), (k * .07, 2.4)] for k in range(n - 1)], [((.6 if k % 2 else -.6), -.8, 0) for _ in (0, 1) for k in range(n)]); s.box(x0 + .28, .26, 1.0, .58, .08, .04, tuple(.7 * k for k in c3), 'cloth')      # 束ねたカーテン
    s.tube([(.06, .28, s.hc - .02), (W - .06, .28, s.hc - .02)], .012, WHITE, 'paint'); s.bits(False)


def gap_wall(s, v):
    """角で、次の店の仕切り壁の裏が見える所に立てる壁。x=奥から窓へ、y=1.1 が壁の面。v=1 はベンチつき(すき間が広い所だけ)"""
    s.hc = hc = min(s.H - .42, 3.35); s.part = False; s.floor = s.ceil = (GREY, 'paint'); s.key = .24; W = s.W
    with s.at(0, 1.1):
        s.q((0, 0, .06), (W, 0, .06), (W, 0, hc), (0, 0, hc), lin('#cfc6b4'), 'paint', cell=.36); slats(s, .03, W - .03, -.02, .06, 1.02, OAK, .10, .055); s.box(W / 2, -.035, 1.08, W, .07, .04, OAK, 'wood'); s.box(W / 2, -.03, hc - .12, W, .06, .12, OAK, 'wood')
        for i in range(5): x = .62 + i * 1.06; s.card(x, -.03, 1.32, .80, 1.10, 'poster:%d' % (i * 5 % 24), EBONY); s.tube([(x, -.02, 2.62), (x, -.22, 2.66)], .008, BLACK); s.tube([(x - .16, -.22, 2.66), (x + .16, -.22, 2.66)], .022, BLACK, 'gloss', 8); s.lite(x, -.30, 2.62, .8, (0, .35, -1), 62, SOFT)
    if v: s.box(4.0, .82, .40, 2.1, .46, .06, WALNUT, 'wood'); [s.box(x, .82, .06, .05, .40, .34, BLACK, 'metal') for x in (3.1, 4.0, 4.9)]; [s.box(x, .84, .46, .62, .40, .07, TEAL, 'cloth', e=.03) for x in (3.35, 4.0, 4.65)]; s.plant(5.12, .45, 1.45, 1, CHAR, .17); s.stack(4.35, .80, .53, 3, 'mag', .015)
    s.lite(3., -.2, hc - .1, .8, (0, .3, -1), 85, SOFT)


MAKE = dict(office=office, cafe=cafe, book=book, apparel=apparel, conveni=conveni, izakaya=izakaya, ramen=ramen, drug=drug, game=game, bakery=bakery, salon=salon, hotel=hotel)
LIGHT = dict(office=(4300, 5400, .95), cafe=(3300, 3900, 1.), book=(3700, 4500, 1.), apparel=(3700, 4500, 1.), conveni=(4900, 5600, 1.1), izakaya=(3100, 3500, 1.), ramen=(3400, 4200, 1.), drug=(4700, 5500, 1.1), game=(4600, 5600, 1.), bakery=(3300, 3900, 1.), salon=(3900, 4700, 1.), hotel=(3000, 3500, .9))
MIX = ['office'] * 6 + ['cafe'] * 2 + ['salon'] * 4 + ['apparel'] * 2 + ['izakaya'] * 2 + ['ramen', 'game']      # 雑居ビルの上の階
STREET = ['cafe', 'cafe', 'apparel', 'apparel', 'apparel', 'conveni', 'conveni', 'book', 'izakaya', 'ramen', 'ramen', 'drug', 'drug', 'game', 'bakery', 'salon']
FOOD = ['izakaya', 'izakaya', 'izakaya', 'cafe', 'cafe', 'ramen', 'salon', 'office']


# ================================================================ 材質・ひな形・配置
def materials(night):
    """12の材質。発光 = 下地の色 x 焼き込んだ明るさ(Lit) x 部屋の照明(物の色)。昼は外が明るいので弱める"""
    if 'in_paint' in bpy.data.materials: return [bpy.data.materials['in_' + k] for k in MATS]
    atlas(); img = bpy.data.images.load(os.path.join(TEX, 'rooms_atlas.png')); out = []
    for k in MATS:
        m, nt, o = bk.new_material('in_' + k); nb = bk.NB(nt); M = nb.m; L = nt.links.new; col, lit = nb.node('ShaderNodeAttribute', attribute_name='Col').outputs['Color'], nb.node('ShaderNodeAttribute', attribute_name='Lit').outputs['Color']; oi = nb.node('ShaderNodeObjectInfo').outputs['Color']; u, v = nb.uv(); base = col
        if k == 'glass':                                                       # 店の中のガラス: ほぼ透明で、弱く映る
            t, g, x = nb.node('ShaderNodeBsdfTransparent'), nb.node('ShaderNodeBsdfGlossy'), nb.node('ShaderNodeMixShader'); L(col, t.inputs[0]); g.inputs['Roughness'].default_value = .03; x.inputs[0].default_value = .07; L(t.outputs[0], x.inputs[1]); L(g.outputs[0], x.inputs[2]); L(x.outputs[0], o.inputs[0]); out.append(m); continue
        if k == 'mirror': g = nb.node('ShaderNodeBsdfGlossy'); g.inputs['Roughness'].default_value = .02; L(col, g.inputs[0]); L(g.outputs[0], o.inputs[0]); out.append(m); continue
        if k == 'print': t = nb.node('ShaderNodeTexImage', image=img); L(nb.node('ShaderNodeTexCoord').outputs['UV'], t.inputs[0]); base = nb.vop('MULTIPLY', t.outputs['Color'], col)
        if k == 'paint': base = nb.vscale(col, M('ADD', .84, M('MULTIPLY', nb.noise(nb.vec(u, M('MULTIPLY', v, .45), 0.), 1.7, 2., .68), .28)))          # うすい汚れとむら
        if k == 'wood': base = nb.vscale(col, M('ADD', .62, M('MULTIPLY', nb.noise(nb.vec(M('MULTIPLY', u, 1.6), M('MULTIPLY', v, 34.), 0.), 1., 3.), .76)))
        if k == 'conc': base = nb.vscale(col, M('ADD', .66, M('MULTIPLY', nb.noise(nb.vec(u, v, 0.), 2.6, 3., .65), .68)))
        if k == 'cloth': base = nb.vscale(col, M('ADD', .74, M('MULTIPLY', nb.noise(nb.vec(M('MULTIPLY', u, 90.), M('MULTIPLY', v, 60.), 0.), 1., 2.), .52)))
        if k in ('plank', 'tile', 'brick'):                                    # 1枚ごとの色むらと、目地
            cv = M('FLOOR', v); u2 = u if k == 'tile' else M('ADD', u, M('MULTIPLY', M('FRACT', M('MULTIPLY', cv, .5 if k == 'brick' else .37)), 1.)); cu = M('FLOOR', u2); fu, fv = M('FRACT', u2), M('FRACT', v); w = nb.white(cu, cv, 3.1); gu, gv, dk = dict(plank=(.0022, .018, .30), tile=(.022, .022, .62), brick=(.030, .085, 1.35))[k]
            j = M('MAXIMUM', M('LESS_THAN', M('MINIMUM', fu, M('SUBTRACT', 1., fu)), gu), M('LESS_THAN', M('MINIMUM', fv, M('SUBTRACT', 1., fv)), gv)); q = M('ADD', .72 if k != 'tile' else .90, M('MULTIPLY', w, .52 if k != 'tile' else .18))
            if k == 'plank': q = M('MULTIPLY', q, M('ADD', .72, M('MULTIPLY', nb.noise(nb.vec(M('ADD', M('MULTIPLY', u2, 2.), M('MULTIPLY', w, 40.)), M('MULTIPLY', v, 5.), 0.), 1., 3.), .56)))
            wear = M('SUBTRACT', 1., M('MULTIPLY', nb.sstep(nb.noise(nb.vec(u, v, 0.), .9 if k == 'tile' else 1.4, 2., .7), .52, .74), .20)); base = nb.vscale(col, M('MULTIPLY', wear, M('ADD', M('MULTIPLY', q, M('SUBTRACT', 1., j)), M('MULTIPLY', j, dk))))          # 踏まれて黒ずんだ所
        # 部屋の明るさは焼き込んであるので、面は光るだけにして反射の計算をそこで終える(描画時間のため)。つやのある物だけ弱く映り込ませる
        e = nb.node('ShaderNodeEmission'); L(nb.vscale(nb.vop('MULTIPLY', nb.vop('MULTIPLY', base, lit), oi), 4. * (.55 if k == 'metal' else 1.)), e.inputs['Color']); e.inputs['Strength'].default_value = .48 if night else .66; m.cycles.emission_sampling = 'NONE'; out_ = e.outputs[0]; sh = dict(metal=(.30, .28), gloss=(.05, .14), tile=(.05, .20), plank=(.04, .30), print=(.03, .25), wood=(.025, .35)).get(k)
        if sh: g, x = nb.node('ShaderNodeBsdfGlossy'), nb.node('ShaderNodeAddShader'); g.inputs['Roughness'].default_value = sh[1]; k_ = nb.vscale(col, sh[0]) if k == 'metal' else None; g.inputs['Color'].default_value = (sh[0],) * 3 + (1,); k_ and L(k_, g.inputs['Color']); L(out_, x.inputs[0]); L(g.outputs[0], x.inputs[1]); out_ = x.outputs[0]
        L(out_, o.inputs[0]); out.append(m)
    return out


LF = {}; FREE = {}                                                                     # ひな形ごとの、人が立てる空いた床(幅・奥行きに対する割合)


def build(kind, v, H, corner=False):
    """ひな形を1つ組み立て、部屋の外へはみ出していないこと・面数の上限を確かめる"""
    s = Room(me_w(kind), H, v * 7 + len(kind) * 3 + ord(kind[0]), corner); MAKE.get(kind, gap_wall)(s, v); V = np.array(s.V, float); lo, hi = V.min(0), V.max(0); e = .13                      # 隣と続く事務所の椅子や紙が数cm 出るぶんは、端へ寄せる
    assert lo[0] > -e and hi[0] < s.W + e and lo[1] > -.002 and hi[1] < D + .002 and lo[2] > -.002 and hi[2] < H + .002, f'部屋からはみ出し {kind}{v} {H} {lo} {hi}'
    assert len(s.F) <= 60000, f'面が多すぎる {kind}{v} {len(s.F)}'
    s.V = [(min(max(float(a), 0.), s.W), float(b), float(c)) for a, b, c in s.V]; return s


def template(kind, v, H, mats, corner=False):
    H = FLOORS[H > 4.05]; key = (kind, v, H, corner)
    if key not in TEMPL:
        s = build(*key); Lit, ln = s.bake()
        cy_ = np.array([s.V[f[0]][1] for f in s.F]); fill = s.key * (.95 + .75 * np.exp(-cy_ / 1.1)) * (np.array(s.G) == 0); Lit = np.where(np.repeat(np.array(s.G) == 0, ln)[:, None], Lit * .80, Lit) + np.repeat(fill, ln)[:, None]          # 壁や床からの照り返しと、窓から入る外の光
        me = bpy.data.meshes.new('room_%s%d_%.1f%s' % (kind, v, H, '_corner' * corner)); me.from_pydata(s.V, [], s.F); one = np.ones((len(Lit), 1), np.float32); C = np.array(s.C, np.float32); w = np.isin(np.array(s.M), [MATS.index('wood'), MATS.index('brick')])[:, None] * .22; C = C * (1 - w) + (C @ np.array([.21, .72, .07], np.float32))[:, None] * w;          # 木とれんがは彩度を少し下げる
        assert len(me.polygons) == len(s.F)
        for nm, c in (('Col', np.repeat(C, ln, 0)), ('Lit', Lit.astype(np.float32) / 4)): me.color_attributes.new(nm, 'BYTE_COLOR', 'CORNER').data.foreach_set('color', np.hstack([np.clip(c, 0, 1), one]).ravel())
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.array(s.U, np.float32).ravel()); me.polygons.foreach_set('material_index', np.array(s.M, np.int32)); me.polygons.foreach_set('use_smooth', np.array(s.SM, bool)); [me.materials.append(m) for m in mats]; me.update(); TEMPL[key] = me; fa = np.repeat(np.arange(len(s.F)), ln); lv = np.array([[s.V[j][2] for j in f[:3]] for f in s.F]); LF[key] = s.floor, s.ceil, s.hc, *(Lit[np.isin(fa, np.flatnonzero((abs(lv - z) < 1e-4).all(1)))].mean(0) for z in (.06, s.hc))          # 床と天井の色・平均の明るさ(角のすき間をふさぐのに使う)
        V = np.array(s.V); V = V[(V[:, 2] > .25) & (V[:, 2] < 1.75)]; FREE[key] = [(x / s.W, y / D) for x in np.arange(.5, s.W - .4, .3) for y in np.arange(.6, 3.4, .3) if not ((abs(V[:, 0] - x) < .30) & (abs(V[:, 1] - y) < .30)).any()]
    return TEMPL[key], H


def wedge(kind, v, H, mats, P, z0, sz):
    """角の部屋と次の面の部屋のすき間に、床と天井を足す"""
    (fc, fm, *fu), (cc, cm, *_), hc, fl, cl = LF[kind, v, H, True]; m = len(P); me = bpy.data.meshes.new('room_corner_gap'); V = [(*p, z0 + z * sz) for z in (.06, hc) for p in P]; me.from_pydata(V, [], [tuple(range(m)), tuple(range(2 * m - 1, m - 1, -1))]); u = fu[0] if fu else (1, 1)
    for nm, a, b in (('Col', fc, cc), ('Lit', fl / 4, cl / 4)): me.color_attributes.new(nm, 'BYTE_COLOR', 'CORNER').data.foreach_set('color', np.array([[*np.clip(a, 0, 1), 1]] * m + [[*np.clip(b, 0, 1), 1]] * m, np.float32).ravel())
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.array([(x / u[0], y / u[1]) for x, y in P] + [tuple(p) for p in P[::-1]], np.float32).ravel()); [me.materials.append(mats[MATS.index(k)]) for k in (fm, cm)]; me.polygons[1].material_index = 1; return me


def kelvin(k):
    """おおよその光の色(線形)"""
    t = max(0., (k - 2400) / 3400); return .45 + .55 * np.array([1., .50 + .47 * t ** .8, .20 + .78 * t])          # 目もカメラも、店の灯りの色に半分ほど慣れて見える


def floor_plan(bid, use, j, night):
    """建物の階ごとに、業種・型・明かりを1つに決める"""
    r = random.Random(bid * 1009 + j * 31); q = random.Random(bid * 77)
    kind = {'mix': r.choice(MIX), 'depart': 'apparel', 'food': r.choice(FOOD), 'qfront': ['cafe', 'book', 'book', 'cafe'][min(j // 3, 3)]}.get(use, use)
    lo, hi, k = LIGHT[kind]; p = dict(office=.58 if night else .86, hotel=.45).get(kind, .92 if night else .96); return kind, r.randrange(3), r.random() < p, kelvin(r.uniform(lo, hi)) * k * r.uniform(.8, 1.15)


def place(root, night, folks=(), people_near=70.):
    """rl.relief がためた壁(WALLS)の奥に部屋を並べる"""
    mats = materials(night); n = np_ = nl = nc = 0; col = bpy.data.collections.new('Interiors'); bpy.context.scene.collection.children.link(col)
    ends = {}; turn = lambda q, w: math.atan2(q['d'][0] * w['d'][1] - q['d'][1] * w['d'][0], float(q['d'] @ w['d'])); deep = lambda w: max(.28 * D, min(D, w['depth'] * .47)); r_ = lambda w: w['rec'] + .04
    for w in WALLS: ends.setdefault((w['bid'], round(w['z0'], 1)), []).append(w)
    for w in WALLS:
        a, d, no, L = w['a'], w['d'], w['n'], w['L']; dep = deep(w); near = [q for q in ends[(w['bid'], round(w['z0'], 1))] if q is not w]; before = [t for q in near if math.dist(q['a'] + q['d'] * q['L'], a) < .5 and (t := turn(q, w)) > .14]; after = [(q, t) for q in near if math.dist(q['a'], a + d * L) < .5 and (t := turn(w, q)) > .14]          # 外へ折れる角(8度以上)
        skip = lambda q, t: min(deep(q) * (math.sin(t) if t < math.pi / 2 else 1.), q['L'] * .45); s0 = skip(w, before[0]) if before else 0.; L -= r_(w) * math.tan(min(after[0][1], 2.) / 2) if after else 0.
        for j in range(w['nf']):
            street = w['use'] == 'shop'; kind, v, lit, c = floor_plan(w['bid'], 'mix' if street else w['use'], j, night); W = 7.2 if street else WIDTH.get(kind, 7.2); m = max(1, round((L - s0) / W)); sx = (L - s0) / m
            for i in range(m):
                r = random.Random(w['bid'] * 13 + i * 101 + j * 7 + int(abs(a[0]) * 3))
                if street: kind = r.choice(STREET); v = r.randrange(3); lit = True; lo, hi, k = LIGHT[kind]; c = kelvin(r.uniform(lo, hi)) * k * 1.15; W = 7.2
                elif kind == 'hotel': lit = r.random() < .45; c = kelvin(r.uniform(2600, 3000)) * .5
                corner = bool(after) and i == m - 1 and kind != 'hotel'; me, H = template(kind, v, w['fh'], mats, corner); p = a + d * (s0 + i * sx) - no * (w['rec'] + .04); dp = dep
                while dp > 1. and not all(inside(w['poly'], p + d * k - no * dp) for k in (.1, sx - .1)): dp *= .8          # とがった角で外へ突き出さない
                up = .16 if w['z0'] < 1 else 0.; o = bpy.data.objects.new('Room', me); o.location = (*p, w['z0'] + j * w['fh'] + up); o.rotation_euler = (0, 0, math.atan2(d[1], d[0])); o.scale = (sx / me_w(kind), dp / D, (w['fh'] - up) / H); e = c if lit else c * 0 + (.012 if night else .03); o.color = (*map(float, e), 1.); o.parent = root; col.objects.link(o); n += 1
                if corner:                                                    # 2面ガラスの角: 次の面の部屋が始まるまでの三角のすき間
                    q, t = after[0]; c0 = a + d * L - no * r_(w); P = [c0, q['a'] + q['d'] * skip(q, t) - q['n'] * r_(q), c0 - no * dp]; ar = .5 * ((P[1] - P[0])[0] * (P[2] - P[0])[1] - (P[1] - P[0])[1] * (P[2] - P[0])[0]); nc += 1
                    if skip(q, t) > .5 and t < 1.3: k2 = int(ar > 3. and skip(q, t) > 1.6); gw = bpy.data.objects.new('RoomGapWall', template('gap', k2, w['fh'], mats)[0]); e0 = q['a'] + q['d'] * (skip(q, t) - 1.1 - .02) - q['n'] * (r_(q) + deep(q)); gw.location = (*e0, w['z0'] + j * w['fh'] + up); gw.rotation_euler = (0, 0, math.atan2(q['n'][1], q['n'][0])); gw.scale = (deep(q) / me_w('gap'), 1., (w['fh'] - up) / H); gw.color = o.color; gw.parent = root; col.objects.link(gw)
                    if ar > .15: g = bpy.data.objects.new('RoomGap', wedge(kind, v, H, mats, P, w['z0'] + j * w['fh'] + up, (w['fh'] - up) / H)); g.color = o.color; g.parent = root; col.objects.link(g)
                mid = p + d * sx / 2
                if lit and folks and kind != 'hotel' and math.hypot(*mid) < people_near + 60 and (street or r.random() < .5):      # 中の人
                    for u_, v_ in r.sample(FREE[kind, v, H, corner], min(len(FREE[kind, v, H, corner]), r.randint(1, 3))): q = p + d * u_ * sx - no * dp * v_; f = bpy.data.objects.new('Guest', r.choice(folks)); f.location = (*q, w['z0'] + j * w['fh'] + up + .06); f.rotation_euler = (0, 0, r.uniform(0, 6.3)); f.parent = root; col.objects.link(f); np_ += 1
                if night and street and math.hypot(*mid) < 130:              # 店の明かりが歩道にこぼれる
                    l = bpy.data.lights.new('shop', 'AREA'); l.shape = 'RECTANGLE'; l.size = sx * .8; l.size_y = 1.6; l.energy = 95 * float(c.mean()); l.color = tuple(c / c.max()); f = bpy.data.objects.new('ShopLight', l); f.location = (*(mid + no * (w['rec'] + .12)), w['z0'] + 2.2); f.rotation_euler = (-math.radians(60), 0, math.atan2(d[1], d[0])); f.parent = root; col.objects.link(f); f.visible_camera = False; f.visible_glossy = False; nl += 1
    print('SHIBUYA 内装', n, '部屋(うち角', nc, ') / ひな形', len(TEMPL), '面', sum(len(m.polygons) for m in TEMPL.values()), '中の人', np_, '店の灯り', nl, flush=True)


def inside(P, q):
    c = False
    for (x0, y0), (x1, y1) in zip(P, np.roll(P, -1, 0)):
        if (y0 > q[1]) != (y1 > q[1]) and q[0] < (x1 - x0) * (q[1] - y0) / (y1 - y0) + x0: c = not c
    return c


def swatch(night):
    """確認用: 12業種 x 3種類を空中に並べる(6列 x 2段、業種ごとに縦3つ)-> 画の中心。街の 'rooms' の画角のまま収まる"""
    ms = materials(night)
    for i, k in enumerate(MAKE):
        for v in range(3):
            me, H = template(k, v, 3.4, ms); o = bpy.data.objects.new('Swatch', me); o.location = (15.6 + (i % 6 - 3) * 7.8 + (7.8 - me_w(k)) / 2, 0, 2000 + v * 4 + (12.6 if i < 6 else 0)); lo, hi, e = LIGHT[k]; o.color = (*map(float, kelvin((lo + hi) / 2) * e), 1); bpy.context.scene.collection.objects.link(o)
    return (15.6, 0, 2012)


def me_w(kind): return WIDTH.get(kind, 7.2)


if __name__ == '__main__' and bpy is None:
    if len(sys.argv) > 1: draw_atlas(sys.argv[1])                              # python3 rooms.py <tex フォルダ>
    else:                                                                      # python3 rooms.py: 全ひな形のはみ出しと面数の検査
        n = {(k, v, H, c): len(build(k, v, H, c).F) for k in MAKE for v in range(3) for H in FLOORS for c in (False, True)} | {('gap', v, H, False): len(build('gap', v, H).F) for v in (0, 1) for H in FLOORS}; assert sum(n.values()) <= 3_000_000; print('ひな形', len(n), '面の合計', sum(n.values()), '最大', max(n.items(), key=lambda q: q[1]))
