# 赤い晩餐: 元MV 2:12.67〜2:14.6 の C3(漢字タイル)+C4(晩餐+歌詞)を VSE で組む
# 使い方: blender -b --factory-startup --python scripts/vse_rs.py -- <作業dir>
#   作業dir に 赤い晩餐_燭台廃止_元動画速度.mp4 と fonts/*.otf を置く。
#   作業dir/赤い晩餐_2-13再現_編集.blend を保存し、作業dir/frames/ にPNGを描く。
# 動きは元動画を1コマずつ測った値(24fps、854x480で測定 → 1920x1080へ×2.248)。
import bpy, sys, os

WD = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
MOVIE = os.path.join(WD, "赤い晩餐_燭台廃止_元動画速度.mp4")
F_BLACK = os.path.join(WD, "fonts", "NotoSerifJP-Black.otf")
F_LIGHT = os.path.join(WD, "fonts", "NotoSerifJP-Light.otf")

# 仮の文字(パロディ歌詞が届いたら差し替え。blend上でもテキストストリップを直接書き換えられる)
KANJI = ["歌", "詞"]
LYRIC = "ここに歌詞が入ります"

K = 2.248                    # 854→1920
TILE = round(256 * K)        # 正方形の一辺 576px(元: 画面幅の30%)
# C3 各コマのタイル中心x(854基準)。None=非表示。元動画 3184〜3207 コマ
T1 = [None, 394, 394, 286, 286, 271, 263, 263, 259, 256, 256, 254, 254,
      253, 253, 253, 254, 256, 256, 262, 262, 273, 295, 300]
T2 = [None] * 11 + [608, 608, 605, 605, 605, 602, 599, 599, 593, 593, 582, 559, 554]
TILE1_MUL = {2: 1.9}         # 出た瞬間だけ白っぽく光る
TILE2_MUL = {12: 0.45, 13: 0.45}   # 2枚目は最初の2コマ暗くちらつき、漢字なし
KANJI2_FROM = 14
C3 = len(T1)                 # 24コマ
C4 = 120                     # 晩餐カット(5秒、長さは変えない)
INSERT = (8, 112)            # C4の8コマ目だけ、先(動画の112コマ目)の絵を1コマ差し込む

sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, C3 + C4
bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
sed = sc.sequence_editor_create()
S = sed.strips

def rng(s, a, b):  # 表示区間 [a, b)。5.0では名前が変わったので複数を試し、効いたか確かめる
    for st, en in (("left_handle", "right_handle"), ("frame_final_start", "frame_final_end")):
        if hasattr(s, st):
            try:
                setattr(s, st, a); setattr(s, en, b)
            except Exception as e:
                print("rng fail", st, e)
            if getattr(s, st) == a and getattr(s, en) == b:
                return
    if hasattr(s, "frame_offset_start"):  # 素材の頭と尻を切る
        s.frame_offset_start = a - s.frame_start
        s.frame_offset_end = (s.frame_start + s.frame_duration) - b
    st = getattr(s, "left_handle", getattr(s, "frame_final_start", None))
    if st != a:
        raise RuntimeError("range not set %s %s attrs=%s" % (s.name, st, [p for p in dir(s) if "frame" in p or "handle" in p or "offset" in p]))

def effect(name, typ, ch, a, b):
    try:
        s = S.new_effect(name=name, type=typ, channel=ch, frame_start=a, length=b - a)
    except TypeError:
        s = S.new_effect(name=name, type=typ, channel=ch, frame_start=a, frame_end=b)
    rng(s, a, b)
    return s

def movie(name, ch, a, b, src_frame, strobe=2):
    s = S.new_movie(name=name, filepath=MOVIE, channel=ch, frame_start=a - src_frame)
    rng(s, a, b)
    s.strobe = strobe            # 元動画と同じ2コマ打ち
    s.blend_type = "ALPHA_OVER"
    return s

def text(name, ch, a, b, txt, font, size, loc, col, outline=None):
    s = effect(name, "TEXT", ch, a, b)
    s.text, s.font, s.font_size = txt, bpy.data.fonts.load(font, check_existing=True), size
    s.color, s.location = col, loc
    for k in ("anchor_x", "anchor_y"):
        setattr(s, k, "CENTER")
    if hasattr(s, "alignment_x"):
        s.alignment_x = "CENTER"
    if outline:
        s.use_outline, s.outline_color, s.outline_width = True, outline[0], outline[1]
    s.blend_type = "ALPHA_OVER"
    return s

def px(x854):  # 854基準のx → 1920基準
    return 960 + (x854 - 427) * K

def tile(name, ch, kch, xs, src_frame, crop_cx, mul, kanji, kanji_from):
    a = 1 + next(i for i, x in enumerate(xs) if x is not None)
    s = movie(name, ch, a, C3 + 1, src_frame)
    h = TILE // 2
    s.crop.min_x, s.crop.max_x = crop_cx - h, 1920 - (crop_cx + h)
    s.crop.min_y = s.crop.max_y = 540 - h
    k = text(name + "_漢字", kch, kanji_from, C3 + 1, kanji, F_BLACK, 600, (0.5, 0.5), (0, 0, 0, 1))
    for f in range(a, C3 + 1):
        x = px(xs[f - 1])
        s.transform.offset_x = x - crop_cx
        s.transform.keyframe_insert("offset_x", frame=f)
        s.color_multiply = mul.get(f, 0.85)
        s.keyframe_insert("color_multiply", frame=f)
        if f >= kanji_from:
            k.location = (x / 1920, 0.5)
            k.keyframe_insert("location", frame=f)

# ---- C3 ----
bg = effect("C3_黒", "COLOR", 1, 1, C3 + 1)
bg.color = (0, 0, 0)
tile("C3_絵1", 2, 4, T1, 30, 760, TILE1_MUL, KANJI[0], 2)
tile("C3_絵2", 3, 5, T2, 70, 1160, TILE2_MUL, KANJI[1], KANJI2_FROM)  # 後から出る絵2が上に重なる

# ---- C4 ----
a4 = C3 + 1
movie("C4_晩餐", 1, a4, a4 + C4, 0)
ins = movie("C4_差し込み", 2, a4 + INSERT[0] - 1, a4 + INSERT[0], INSERT[1] - (INSERT[0] - 1), strobe=1)
lyr = text("C4_歌詞", 6, a4, a4 + C4, " ".join(LYRIC), F_LIGHT, 64, (0.5, 0.5),
           (1, 1, 1, 1), ((0.22, 0, 0, 1), 0.06))
# 字間がゆっくり広がる(元: 約0.3%/コマ)。5秒に伸ばすので全体で+9%に抑える
lyr.keyframe_insert("font_size", frame=a4)
lyr.font_size = 70
lyr.keyframe_insert("font_size", frame=a4 + C4 - 1)
ad = sc.animation_data
try:
    fcs = ad.action.fcurves
except AttributeError:
    fcs = [fc for l in ad.action.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
for fc in fcs:
    if fc.data_path.endswith("font_size"):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

for s in S:
    print("STRIP", s.name, s.type, s.channel, getattr(s, "left_handle", getattr(s, "frame_final_start", None)), getattr(s, "right_handle", getattr(s, "frame_final_end", None)))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WD, "赤い晩餐_2-13再現_編集.blend"), relative_remap=True)

sc.render.image_settings.file_format = "PNG"
sc.render.filepath = os.path.join(WD, "frames", "f_")
sc.render.use_sequencer = True
bpy.ops.render.render(animation=True)
