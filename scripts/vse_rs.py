# 赤い晩餐: 元MV 2:10〜2:15 の C3(漢字タイル)+C4(晩餐+歌詞)を VSE で組む
# ケツ合わせ: 晩餐動画(120コマ)の最後のコマ = 元動画2:15.0(コマ3239)。コマn ↔ 元コマ 3119+n
#   C3 = 元3184〜3207 → 65〜88、C4 = 元3208〜 → 89〜120
# 使い方: blender -b --factory-startup --python scripts/vse_rs.py -- <作業dir> <晩餐mp4名> <出力blend名> <frames名>
# 動きは元動画を1コマずつ測った値(24fps、854x480で測定 → 1920x1080へ×2.248)。
import bpy, sys, os

WD = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
ARGS = sys.argv[sys.argv.index("--") + 1:]
MOVIE = os.path.join(WD, ARGS[1])
OUT_BLEND, OUT_FR = ARGS[2], ARGS[3]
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
N = 120                      # 晩餐動画の長さ(5秒、変えない)
O = N - 32 - C3              # C3の直前のコマ(=64)。C4は最後の32コマ

sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
sc.render.fps = 24
sc.view_settings.view_transform = "Standard"   # 既定のAgXだと深紅がオレンジに転ぶ
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0
sc.view_settings.gamma = 1.0
sc.frame_start, sc.frame_end = O + 1, N   # 演出のない頭(1〜64)は使わない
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

# 色: 元動画の「深紅の光・黒い影」に合わせる。元/今の平均(sRGB 0-255)を測って各チャンネルのカーブにした
#   空 元(235,32,40) 今(210,103,93) / 床 元(175,39,44) 今(162,34,31) / 影 元(30,18,19) 今(50,7,5)
GRADE = [  # R, G, B: (今, 元) の点
    [(0, 0), (50, 30), (162, 175), (210, 235), (255, 255)],
    [(0, 14), (7, 18), (34, 39), (103, 32), (255, 30)],
    [(0, 15), (5, 19), (31, 44), (93, 40), (255, 40)],
]
def grade(s):
    m = s.modifiers.new(name="深紅に補正", type="CURVES")
    cm = m.curve_mapping
    for ci, pts in enumerate(GRADE):
        cv = cm.curves[ci]
        while len(cv.points) > 2:
            cv.points.remove(cv.points[-1])
        cv.points[0].location = (pts[0][0] / 255, pts[0][1] / 255)
        cv.points[1].location = (pts[-1][0] / 255, pts[-1][1] / 255)
        for x, y in pts[1:-1]:
            cv.points.new(x / 255, y / 255)
    cm.update()

def movie(name, ch, a, b, src_frame):
    s = S.new_movie(name=name, filepath=MOVIE, channel=ch, frame_start=a - src_frame)
    rng(s, a, b)                 # 2コマ打ちはカメラが速くてガタつくので使わない
    # 色(深紅)は晩餐の動画にffmpegで先にかけてある(VSEのカーブ補正は5.0.1で落ちた)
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
    s = movie(name, ch, O + a, O + C3 + 1, src_frame)
    h = TILE // 2
    s.crop.min_x, s.crop.max_x = crop_cx - h, 1920 - (crop_cx + h)
    s.crop.min_y = s.crop.max_y = 540 - h
    k = text(name + "_漢字", kch, O + kanji_from, O + C3 + 1, kanji, F_BLACK, 600, (0.5, 0.5), (0, 0, 0, 1))
    for f in range(a, C3 + 1):
        x = px(xs[f - 1])
        s.transform.offset_x = x - crop_cx
        s.transform.keyframe_insert("offset_x", frame=O + f)
        s.color_multiply = mul.get(f, 0.85)
        s.keyframe_insert("color_multiply", frame=O + f)
        if f >= kanji_from:
            k.location = (x / 1920, 0.5)
            k.keyframe_insert("location", frame=O + f)

# ---- 晩餐(65〜120コマだけ。C3の間は黒で隠れる) ----
movie("晩餐", 1, O + 1, N + 1, O)
# ---- C3 ----
bg = effect("C3_黒", "COLOR", 2, O + 1, O + C3 + 1)
bg.color = (0, 0, 0)
tile("C3_絵1", 3, 5, T1, 30, 760, TILE1_MUL, KANJI[0], 2)
tile("C3_絵2", 4, 6, T2, 70, 1160, TILE2_MUL, KANJI[1], KANJI2_FROM)  # 後から出る絵2が上に重なる

# ---- C4 ----
a4 = O + C3 + 1
lyr = text("C4_歌詞", 7, a4, N + 1, LYRIC, F_LIGHT, 64, (0.5, 0.5),
           (1, 1, 1, 1), ((0.22, 0, 0, 1), 0.06))
# 字間がゆっくり広がる(元: 約0.3%/コマ × 32コマ ≒ +9%)
lyr.keyframe_insert("font_size", frame=a4)
lyr.font_size = 70
lyr.keyframe_insert("font_size", frame=N)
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

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WD, OUT_BLEND), relative_remap=True)

sc.render.image_settings.file_format = "PNG"
sc.render.filepath = os.path.join(WD, OUT_FR, "f_")
sc.render.use_sequencer = True
bpy.ops.render.render(animation=True)
