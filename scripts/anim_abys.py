"""
マネキンで、公式3DCG映像のアビスベルの動きをカット順に再現する(24fps)。コマ送りで見て手で書き写したキー。
  邪 = 邪神vs邪神 https://www.youtube.com/watch?v=54u6t22xcCM (胸から剣を抜く)
  L&A = LOVE&ABYSS https://www.youtube.com/watch?v=rVncc4V_ZXI (王導竜王ボルシャック戦)
実行: gh workflow run anim_abys.yml -f tag=abys-anim-v4
引数: -- out <分割番号0-7> <コマ指定(空=分割ぶん全部)> <samples>
向き: 前=+Y、右=+X。姿勢は足首と手首の位置で指定し、2関節IKでひじ・ひざを解く。
"""
import bpy, bmesh, sys, os, math
sys.path.append(os.path.dirname(__file__))
import mdl_mannequin as M
from mathutils import Vector, Matrix, Quaternion

FPS = 24
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
ANK = 0.068

# p=体の位置(zは立ちからの上下) yaw=向き lean=腰の前傾 bend=胸の前傾 tw=胸のひねり(正=左) side=横倒し
# head=(上向き, 左向き) fl/fr=足首(世界座標) pl/pr=つま先下げ hl/hr=手首(肩からの相対: 右, 前, 上)
# cl/cr=指の曲げ sd=剣の向き sw=背骨の剣の長さ hold=右手が剣を握る度合い glow=胸の光
BASE = dict(p=(0, 0, -0.02), yaw=0, lean=0, bend=0, tw=0, side=0, head=(0, 0), fl=(-0.16, 0, ANK), fr=(0.16, 0.04, ANK), pl=0, pr=0,
            hl=(-0.18, 0.04, -0.54), hr=(0.18, 0.04, -0.54), cl=25, cr=25, sd=(0, 0.2, 1), sw=0, hold=0, draw=0, glow=0.5)
WIDE = dict(p=(0, 0, -0.13), fl=(-0.34, 0.10, ANK), fr=(0.34, -0.10, ANK))
OPEN = dict(hl=(-0.38, 0.12, -0.38), hr=(0.38, 0.12, -0.38), cl=35, cr=35)
BLADE = dict(sd=(0.12, 0.82, 0.56), hr=(0.30, 0.14, -0.44))
LOW = (0.5, 0.65, -0.35)   # 剣を前下がりに下げた持ち方
GRIP_D, GRIP_N, GRIP_R, SWORD_LEN = 0.080, 0.035, 0.020, 1.48   # 握りの軸(手首から指先方向・手のひら側)と柄の半径


def shot(src, dur, cam, *keys, **start):
    """cam=(位置始, 位置終, 注視始, 注視終, レンズ, 体を追うか)。start=このカットの開始姿勢、keys=(秒, {変化})"""
    return dict(src=src, dur=dur, cam=cam, keys=[(0, {**BASE, **start})] + list(keys))


SHOTS = [
    # ---- 胸から剣を抜く ----
    shot("邪 2:08.6 構え", 1.4, ((0.7, 2.7, 1.15), (0.4, 2.4, 1.15), (0, 0, 1.15), (0, 0, 1.18), 45, 0),
         (1.4, dict(lean=10, bend=8, head=(-4, 0), hr=(0.26, 0.24, -0.28), glow=0.8)), **{**WIDE, **OPEN, "lean": 6}),
    shot("邪 2:10.0 胸をつかんで引き抜く", 3.3, ((0.9, 2.1, 1.30), (0.6, 1.8, 1.30), (0, 0.05, 1.28), (0, 0.08, 1.28), 50, 0),
         (0.5, dict(hr=(-0.18, 0.20, -0.04), hold=1, draw=1, sw=0, head=(-16, 0), lean=12, bend=14, glow=1.2)),
         (0.55, dict(sw=1)),
         (1.6, dict(hr=(-0.15, 0.28, -0.03), lean=16, bend=20, tw=14, head=(-22, 0), glow=2.0)),
         (2.5, dict(hr=(-0.08, 0.38, 0.00), tw=18, draw=1, glow=2.4)),
         (2.9, dict(hr=(0.00, 0.44, 0.02), tw=8, bend=6, draw=1, head=(-6, 0))),
         (3.3, dict(hr=(0.42, 0.20, -0.06), tw=-30, lean=4, bend=-6, head=(4, 0), draw=0, sd=(0.75, -0.55, 0.35), glow=1.0)),
         **{**WIDE, **OPEN, "lean": 10, "bend": 8, "hr": (0.10, 0.30, -0.20), "hl": (-0.30, 0.22, -0.38), "glow": 0.9}),
    shot("邪 2:13.3 抜いた剣を横に下げて立つ", 1.8, ((0.6, 3.5, 0.35), (0.5, 3.2, 0.40), (0.35, 0, 1.0), (0.35, 0, 1.02), 34, 0),
         (0.5, dict(tw=-8, bend=-6, hr=(0.40, 0.05, -0.38), sd=(1, -0.2, -0.05))),
         (1.8, dict(head=(8, 0), bend=-8)),
         **{**WIDE, "p": (0, 0, -0.05), "tw": -25, "hr": (0.44, 0.12, -0.12), "sd": (0.85, -0.45, 0.25), "sw": 1, "hold": 1,
            "hl": (-0.30, 0.06, -0.46), "head": (4, 0), "glow": 0.8}),
    # ---- 王導竜王ボルシャック戦 ----
    shot("L&A 3:00.0 前屈みから起き上がる", 3.4, ((0.9, 2.2, 1.30), (0.2, 2.0, 1.35), (0, 0.1, 1.32), (0, 0, 1.44), 40, 0),
         (0.9, dict(p=(0, 0, -0.04), lean=4, bend=0, head=(-6, 0), hr=(0.36, 0.14, 0.20), hl=(-0.30, 0.10, -0.44), sd=(0.55, -0.15, 0.82))),
         (2.2, dict(head=(2, 8), bend=-5, hr=(0.36, 0.12, 0.22))),
         (3.4, dict(head=(0, -4), hr=(0.34, 0.14, -0.08))),
         **{**WIDE, "p": (0, 0, -0.22), "lean": 34, "bend": 26, "head": (-10, 0), "hr": (0.34, 0.20, -0.30), "hl": (-0.34, 0.30, -0.24)}),
    shot("L&A 3:03.5 左手を突き出して握る", 3.0, ((0.3, 2.5, 2.15), (0.1, 2.3, 2.05), (0, 0.1, 1.15), (0, 0.1, 1.15), 48, 0),
         (0.6, dict(hl=(-0.12, 0.46, -0.10), cl=8)),
         (1.2, dict(cl=85, hl=(-0.10, 0.44, -0.12))),
         (2.2, dict(cl=85, hl=(-0.10, 0.44, -0.12))),
         (3.0, dict(cl=10, hl=(-0.42, 0.20, -0.30))),
         **{**WIDE, **OPEN, "hl": (-0.36, 0.24, -0.28), "lean": 6}),
    shot("L&A 3:06.5 曲刀を立てて対峙", 7.0, ((6.2, 1.9, 1.2), (5.6, 2.4, 1.2), (0, 1.5, 1.15), (0, 1.5, 1.15), 40, 0),
         (2.5, dict(bend=-4, head=(2, 0))), (5.0, dict(bend=1, head=(-3, 0), hr=(0.30, 0.18, -0.42))), (7.0, dict(bend=-2, head=(0, 0))),
         **{**BLADE, "fl": (-0.20, 0.18, ANK), "fr": (0.22, -0.16, ANK), "hl": (-0.24, 0.02, -0.50)}),
    shot("L&A 3:18.0 両腕を開いて見据える", 1.8, ((0.3, 2.4, 1.25), (0.15, 2.0, 1.30), (0, 0, 1.30), (0, 0, 1.36), 50, 0),
         (1.8, dict(head=(6, 0), bend=-8, hl=(-0.46, 0.04, -0.28), hr=(0.46, 0.04, -0.28), glow=1.4)),
         **{**WIDE, **OPEN, "head": (-8, 0)}),
    shot("L&A 3:23.6 迎え撃つ", 1.2, ((5.8, 1.2, 1.2), (5.5, 1.4, 1.2), (0, 1.4, 1.2), (0, 1.3, 1.2), 40, 0),
         (0.5, dict(p=(0, 0.05, -0.24), lean=22, bend=10, hr=(0.24, 0.20, -0.36), sd=(0.05, 0.7, 0.72), hl=(-0.20, 0.40, -0.20), tw=-12, head=(10, 0))),
         (1.2, dict(p=(0, 0.12, -0.26), lean=24)),
         **{**BLADE, **WIDE}),
    shot("L&A 3:27.0 ゆっくり歩み寄る", 3.0, ((6.8, 1.4, 0.9), (6.4, 2.0, 0.9), (0, 1.7, 1.1), (0, 2.0, 1.1), 40, 0),
         (0.75, dict(p=(0, 0.28, -0.04), fr=(0.16, 0.55, ANK))), (1.0, dict(fl=(-0.16, 0.10, ANK))),
         (1.5, dict(p=(0, 0.56, -0.02), fl=(-0.16, 0.50, ANK + 0.12))), (2.2, dict(p=(0, 0.85, -0.04), fl=(-0.16, 1.05, ANK), fr=(0.16, 0.55, ANK))),
         (3.0, dict(p=(0, 0.90, -0.03), fl=(-0.16, 1.05, ANK), fr=(0.16, 0.55, ANK))),
         **{**BLADE, "fl": (-0.16, 0.10, ANK), "fr": (0.16, 0.0, ANK)}),
    shot("L&A 3:30.0 背中越し・曲刀を構える", 2.5, ((-1.0, -2.6, 2.0), (-1.2, -2.4, 1.95), (0.2, 1.2, 1.35), (0.2, 1.2, 1.35), 40, 0),
         (1.2, dict(hr=(0.06, 0.34, -0.22), sd=(-0.1, 0.35, 0.93), tw=14, head=(0, 6))),
         (2.5, dict(hr=(0.10, 0.36, -0.20), tw=10)),
         **{**BLADE, **WIDE, "hl": (-0.30, 0.14, -0.40)}),
    shot("L&A 3:35.0 剣を後ろに引いて駆け出す", 1.4, ((1.6, 4.6, 3.4), (1.4, 4.4, 3.2), (0, 0.4, 0.8), (0, 0.4, 0.8), 40, 1),
         (0.23, dict(p=(0, 0.75, -0.08), fr=(0.12, 0.85, ANK + 0.30), fl=(-0.12, 0.10, ANK), pr=25)),
         (0.46, dict(p=(0, 1.55, -0.20), fr=(0.12, 1.75, ANK), pr=0)),
         (0.70, dict(p=(0, 2.35, -0.08), fl=(-0.12, 2.45, ANK + 0.30), pl=25)),
         (0.93, dict(p=(0, 3.15, -0.20), fl=(-0.12, 3.35, ANK), pl=0, fr=(0.12, 2.4, ANK + 0.35))),
         (1.16, dict(p=(0, 3.95, -0.08), fr=(0.12, 4.15, ANK + 0.30), fl=(-0.12, 3.35, ANK))),
         (1.4, dict(p=(0, 4.75, -0.20), fr=(0.12, 4.95, ANK), fl=(-0.12, 4.2, ANK + 0.35))),
         **{**BLADE, "p": (0, 0, -0.18), "lean": 28, "bend": 10, "head": (24, 0), "hr": (0.32, -0.42, -0.30), "sd": (0.2, -0.85, 0.45),
            "hl": (-0.24, 0.34, -0.30), "fl": (-0.12, 0.10, ANK), "fr": (0.12, -0.40, ANK + 0.2)}),
    shot("L&A 3:37.0 跳び上がる", 2.2, ((4.8, 1.2, 0.35), (5.2, 2.6, 0.45), (0, 0.8, 1.7), (0, 2.4, 2.7), 32, 0),
         (0.35, dict(p=(0, 0.5, 0.25), fl=(-0.14, 0.7, 0.55), fr=(0.14, 0.0, ANK + 0.15), pr=45)),
         (1.1, dict(p=(0, 1.7, 1.55), fl=(-0.16, 2.0, 2.05), fr=(0.16, 1.1, 1.60), pl=30, pr=60, lean=8, bend=-12,
                    hr=(0.38, -0.42, 0.08), sd=(0.1, -0.9, 0.4), hl=(-0.36, 0.34, 0.10), cl=5)),
         (2.2, dict(p=(0, 3.1, 1.80), fl=(-0.16, 3.2, 2.25), fr=(0.16, 2.5, 1.85), lean=14, hr=(0.34, -0.14, 0.44), sd=(0, -0.5, 0.87))),
         **{**BLADE, "p": (0, 0, -0.30), "lean": 30, "hr": (0.34, -0.36, -0.32), "sd": (0.2, -0.85, 0.45), "head": (20, 0),
            "fl": (-0.14, 0.45, ANK), "fr": (0.14, -0.25, ANK)}),
    shot("L&A 3:40.0 組み合って押し込む", 4.7, ((4.0, 0.5, 1.35), (3.7, 1.2, 1.45), (0, 0.65, 1.3), (0, 0.65, 1.3), 46, 0),
         (1.2, dict(p=(0, 0.10, -0.20), lean=24, tw=10, head=(0, -8))), (2.4, dict(p=(0, 0.04, -0.18), lean=18, tw=-4, head=(6, 8))),
         (3.6, dict(p=(0, 0.13, -0.22), lean=27, tw=12, head=(-4, 0))), (4.7, dict(p=(0, 0.10, -0.20), lean=22, tw=4)),
         **{**BLADE, **WIDE, "p": (0, 0, -0.18), "lean": 18, "bend": 8, "hr": (-0.04, 0.46, -0.08), "sd": (-0.85, 0.25, 0.46),
            "hl": (0.02, 0.44, -0.16), "cl": 70}),
    shot("L&A 3:55.8 土煙を上げて着地、両腕を広げる", 1.6, ((0.9, 3.4, 0.55), (0.6, 3.2, 0.65), (0, 0.2, 1.15), (0, 0.2, 1.10), 36, 0),
         (0.45, dict(p=(0, 0.1, -0.34), fl=(-0.40, 0.25, ANK), fr=(0.40, -0.12, ANK), pl=0, pr=0, lean=22, hl=(-0.52, 0.16, 0.04), hr=(0.52, 0.16, 0.04))),
         (1.6, dict(p=(0, 0.2, -0.20), lean=14, hl=(-0.50, 0.24, -0.06), hr=(0.50, 0.10, -0.06), tw=25)),
         p=(0, -0.2, 0.75), fl=(-0.36, 0.0, 0.85), fr=(0.36, -0.4, 0.95), pl=35, pr=35, hl=(-0.46, 0.10, 0.26), hr=(0.46, 0.10, 0.26), cl=5, cr=5),
    shot("L&A 3:57.4 高い蹴り上げから着地", 2.6, ((5.4, 1.2, 0.9), (5.2, 1.6, 1.0), (0, 0.8, 1.15), (0, 0.9, 1.1), 42, 0),
         (0.4, dict(p=(0, 0.15, 0.02), lean=-26, bend=-8, fl=(-0.10, 0.70, 1.68), pl=45, hl=(-0.46, -0.20, 0.06), hr=(0.50, -0.28, -0.08))),
         (0.85, dict(p=(0, 0.15, 0.02), lean=-26, fl=(-0.10, 0.70, 1.68))),
         (1.5, dict(p=(0, 0.20, -0.30), lean=22, bend=8, fl=(-0.24, 0.55, ANK), pl=0, hl=(-0.36, 0.20, -0.36), hr=(0.36, -0.10, -0.40))),
         (2.6, dict(p=(0, 0.20, -0.08), lean=6, bend=0, head=(4, 0))),
         **{"sd": (0.6, -0.72, -0.25), "p": (0, 0, -0.18), "lean": 12, "fr": (0.14, -0.05, ANK), "fl": (-0.16, 0.20, ANK), "tw": -10, **OPEN}),
    shot("L&A 4:00.5 静かに立つ", 3.5, ((0.5, 3.0, 1.15), (0.2, 2.5, 1.20), (0, 0, 1.12), (0, 0, 1.20), 45, 0),
         (1.8, dict(head=(-6, 0), hl=(-0.26, 0.10, -0.50), hr=(0.26, 0.10, -0.50), glow=1.2)),
         (3.5, dict(head=(6, 0), hl=(-0.30, 0.14, -0.46), hr=(0.30, 0.14, -0.46), cl=10, cr=10, glow=2.0)),
         **{"fl": (-0.22, 0.04, ANK), "fr": (0.22, -0.04, ANK), "head": (-2, 0)}),
    shot("L&A 4:04.0 胸の光が噴き、身を反らして屈む", 5.0, ((0.4, 2.6, 1.05), (0.9, 2.3, 0.70), (0, 0, 1.22), (0, 0.1, 1.15), 40, 0),
         (1.0, dict(lean=-8, bend=-18, head=(18, 0), hl=(-0.52, 0.10, -0.12), hr=(0.52, 0.10, -0.12), cl=45, cr=45, glow=3.2)),
         (2.2, dict(p=(0, 0, -0.26), lean=24, bend=24, head=(8, 0), hl=(-0.44, 0.32, -0.12), hr=(0.44, 0.32, -0.12))),
         (3.4, dict(p=(0, 0, -0.14), lean=2, bend=-14, head=(14, 0), hl=(-0.50, 0.16, -0.18), hr=(0.50, 0.16, -0.18))),
         (5.0, dict(p=(0, 0, -0.24), lean=20, bend=16, head=(0, 0), hl=(-0.40, 0.30, -0.20), hr=(0.40, 0.30, -0.20), glow=3.6)),
         **{**WIDE, **OPEN, "sd": (0.72, 0.68, 0.12), "glow": 2.0, "cl": 10, "cr": 10}),
]
# 抜いた剣は、以後のカットでずっと右手に持つ(同じ1本)
for sh_ in SHOTS[3:]:
    k0 = sh_["keys"][0][1]
    k0.update(sw=1, hold=1)
    if k0["sd"] == BASE["sd"]: k0["sd"] = LOW

# at=足元の世界の位置(x, y)。姿勢は相手自身から見た向き(前=アビスベル側)。公式3:07〜3:57の動きに合わせた相手役
OPP_SCALE = 1.25
OPP = dict(BASE, **WIDE, hl=(-0.34, 0.16, -0.40), hr=(0.34, 0.16, -0.40), cl=40, cr=40, lean=8, head=(2, 0), at=(0, 7.5))


def opp(*keys, **start):
    return [(0, {**OPP, **start})] + list(keys)


GUARD = dict(hl=(-0.30, 0.40, -0.14), hr=(0.28, 0.42, -0.10), cl=20, cr=20)
OPPS = {
    5: opp((2.5, dict(bend=6, hl=(-0.30, 0.34, -0.24))), (5.0, dict(bend=-4, hl=(-0.36, 0.16, -0.40))), (7.0, dict(bend=2)), at=(0, 3.0)),
    7: opp((0.55, dict(at=(0, 3.0), p=(0, 0, 0.55), fl=(-0.20, 0.30, 0.55), fr=(0.20, -0.30, 0.45), pl=30, pr=30)),
           (1.2, dict(at=(0, 2.3), p=(0, 0, -0.16), fl=(-0.34, 0.20, ANK), fr=(0.34, -0.20, ANK), pl=0, pr=0, hr=(0.22, 0.50, 0.00), lean=20)),
           at=(0, 4.0), p=(0, 0, -0.20), lean=22, hr=(0.36, 0.06, 0.32), cr=90),
    8: opp((1.5, dict(at=(0, 3.5))), (3.0, dict(at=(0, 3.2), lean=14, hr=(0.40, 0.20, -0.30))), at=(0, 3.9)),
    9: opp((1.4, dict(hl=(-0.48, 0.16, -0.14), hr=(0.48, 0.16, -0.14), bend=-6)), at=(0.35, 3.8)),
    10: opp((1.4, dict(**GUARD, lean=18)), at=(-0.5, 7.0)),
    11: opp((0.6, dict(at=(0, 5.8), p=(0, 0, 0.30), fl=(-0.20, 0.30, 0.50), fr=(0.20, -0.25, 0.30), pl=35, pr=35)),
            (2.2, dict(at=(0, 4.3), p=(0, 0, 1.35), fl=(-0.20, 0.10, 1.60), fr=(0.20, -0.35, 1.30), lean=16, hr=(0.22, 0.52, 0.06))),
            at=(0, 6.2), p=(0, 0, -0.25), lean=24, hr=(0.40, -0.30, 0.10), cr=90),
    12: opp((1.2, dict(at=(0, 1.38), lean=14, tw=-10, head=(0, 8))), (2.4, dict(at=(0, 1.28), lean=26, tw=6, head=(4, -8))),
            (3.6, dict(at=(0, 1.40), lean=12, tw=-12, head=(-2, 0))), (4.7, dict(at=(0, 1.33), lean=20, tw=-4)),
            at=(0, 1.32), lean=20, p=(0, 0, -0.24), hl=(-0.24, 0.40, -0.32), hr=(0.18, 0.42, -0.30), cl=60, cr=60),
    14: opp((0.40, dict(at=(0, 0.78), lean=-14, bend=-14, head=(26, 0), hl=(-0.46, -0.10, -0.10), hr=(0.46, -0.10, -0.10))),
            (1.1, dict(at=(0, 2.1), p=(0, 0, -0.22), fl=(-0.30, -0.10, ANK), fr=(0.30, -0.40, ANK), lean=-6)),
            (2.6, dict(at=(0, 2.3), p=(0, 0, -0.26), lean=28, bend=14, head=(0, 0), hr=(0.30, 0.30, -0.34))),
            **GUARD, at=(0, 1.0)),
}
K = {}


def use(keys):
    K.clear()
    for t, kw in keys:
        for k, v in kw.items():
            K.setdefault(k, {})[t] = tuple(v) if isinstance(v, (tuple, list)) else (v,)


def sample(name, t):
    """単調3次補間。同じ値のキーが続く間は動かない(足が滑らない)"""
    ks = sorted(K[name].items())
    if t <= ks[0][0]: return Vector(ks[0][1]) if len(ks[0][1]) > 1 else ks[0][1][0]
    if t >= ks[-1][0]: return Vector(ks[-1][1]) if len(ks[-1][1]) > 1 else ks[-1][1][0]
    i = next(i for i in range(len(ks) - 1) if ks[i][0] <= t < ks[i + 1][0])
    (t0, a), (t1, b) = ks[i], ks[i + 1]
    h = t1 - t0; u = (t - t0) / h
    out = []
    for c in range(len(a)):
        def slope(j):
            if j <= 0 or j >= len(ks) - 1: return 0.0
            d0 = (ks[j][1][c] - ks[j - 1][1][c]) / (ks[j][0] - ks[j - 1][0])
            d1 = (ks[j + 1][1][c] - ks[j][1][c]) / (ks[j + 1][0] - ks[j][0])
            return 0.0 if d0 * d1 <= 0 else 2 * d0 * d1 / (d0 + d1)
        m0, m1 = slope(i) * h, slope(i + 1) * h
        u2, u3 = u * u, u * u * u
        out.append((2 * u3 - 3 * u2 + 1) * a[c] + (u3 - 2 * u2 + u) * m0 + (-2 * u3 + 3 * u2) * b[c] + (u3 - u2) * m1)
    return Vector(out) if len(out) > 1 else out[0]


# ---------------- IK・FK ----------------
def q(axis, deg):
    return Quaternion(axis, math.radians(deg))


def ik(a, target, l1, l2, pole):
    """付け根a→target。中間関節の位置と、届く範囲に丸めた先端を返す"""
    d = target - a; dist = d.length
    reach = max(abs(l1 - l2) + 0.02, min(dist, (l1 + l2) * 0.999))
    n = d.normalized()
    x = (l1 * l1 - l2 * l2 + reach * reach) / (2 * reach)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    p = pole - n * pole.dot(n); p.normalize()
    return a + n * x + p * h, a + n * reach, dist - (l1 + l2), p


def frame(d, th):
    """列=(長さ方向, それに直角にした目印の向き, 残り)"""
    d = d.normalized()
    th = (th - d * th.dot(d)).normalized()
    return Matrix((d, th, d.cross(th))).transposed()


def hand_axes(J, s):
    """静止姿勢の手: (指先方向, 手のひらの向き, 親指側)。mdl_mannequin.hand() と同じ取り方"""
    d = (J[f"tip.{s}"] - J[f"wr.{s}"]).normalized()
    n = Vector((-1 if s == "R" else 1, 0, 0)); n = (n - d * n.dot(d)).normalized()
    f = d.cross(n)
    return d, n, f if f.y > 0 else -f


def solve_grip(arm, J, s="R"):
    """柄(半径GRIP_R)に指が触れる角度を、付け根の節から順に探す。戻り値={骨名: 回転}"""
    d, n, f = hand_axes(J, s)
    A = J[f"wr.{s}"] + d * GRIP_D + n * GRIP_N
    radius = {nm: r for nm, *_, r in M.FINGERS}; radius["thumb"] = 0.0108
    out = {}
    for nm in ("index", "middle", "ring", "pinky"):
        for i in (1, 2, 3):
            pb = arm.pose.bones[f"f_{nm}_{i}.{s}"]; pb.rotation_mode = "QUATERNION"
            best = None
            for a in range(0, 101, 2):
                pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(a))
                bpy.context.view_layer.update()
                gap = min((lambda r: (r - f * r.dot(f)).length)(pb.head.lerp(pb.tail, k / 6) - A) for k in range(7)) - GRIP_R - radius[nm] * 0.9
                score = (max(-gap, 0) * 10 + abs(gap), a)
                if best is None or score[0] < best[0]: best = (score[0], a, gap)
                if gap <= 0: break
            pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(best[1]))
            bpy.context.view_layer.update()
            out[pb.name] = pb.rotation_quaternion.copy()
            print("GRIP", pb.name, "deg", best[1], "gap_mm", round(best[2] * 1000, 1))
    # 親指: 柄の外側を回って、人差し指の上にかぶせる(向き=指先方向・親指側・手のひら側の成分)
    for i, (a, b, c) in enumerate(((0.022, 0.014, 0.028), (0.016, 0.004, 0.028), (0.026, -0.004, 0.004))):
        name = f"f_thumb_{i + 1}.{s}"
        M.aim(arm, name, d * a + f * b + n * c)
        out[name] = arm.pose.bones[name].rotation_quaternion.copy()
        pb = arm.pose.bones[name]
        gap = min((lambda r: (r - f * r.dot(f)).length)(pb.head.lerp(pb.tail, k / 6) - A) for k in range(7)) - GRIP_R - 0.0095
        print("GRIP", name, "gap_mm", round(gap * 1000, 1))
    for name in out: arm.pose.bones[name].rotation_quaternion = (1, 0, 0, 0)
    return out


def seg_gap(p, a, b):
    ab = b - a
    return (p - a - ab * max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))).length


class Rig:
    def __init__(self, arm):
        self.arm = arm
        self.J = M.joints()
        self.grip = solve_grip(arm, self.J)
        self.over = {}  # 足が届かなかった最大量
        self.tip_z, self.gap, self.wrist = 9.0, 9.0, 0.0  # 点検値: 剣先の高さ・剣と体のすき間・手首の曲げ

    def put(self, name, parent_q, total_q):
        R = self.arm.data.bones[name].matrix_local.to_quaternion()
        pb = self.arm.pose.bones[name]; pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = R.inverted() @ (parent_q.inverted() @ total_q) @ R
        return total_q

    def seg(self, name, parent_q, a, b, vec, mark_rest, mark):
        """骨を vec に向け、ねじれは「静止時の mark_rest が mark を向く」で決める"""
        return self.put(name, parent_q, (frame(vec, mark) @ frame(self.J[b] - self.J[a], mark_rest).transposed()).to_quaternion())

    def pose(self, t, sword, core):
        J, arm = self.J, self.arm
        v = {k: sample(k, t) for k in K}
        root, yaw = v["p"], q(Z, v["yaw"])
        arm.location = root; arm.rotation_euler = (0, 0, math.radians(v["yaw"]))
        inv = yaw.inverted()
        Qp = self.put("pelvis", Quaternion(), q(Y, v["side"] * 0.4) @ q(Z, v["tw"] * 0.3) @ q(X, -v["lean"]))
        P0 = J["pelvis"]
        fk = lambda x: P0 + Qp @ (x - P0)
        Qs = self.put("spine", Qp, q(Y, v["side"]) @ q(Z, v["tw"]) @ q(X, -(v["lean"] + v["bend"])))
        waist = fk(J["waist"])
        chest = lambda x: waist + Qs @ (x - J["waist"])
        # 首と頭は、胸の前傾を打ち消して視線を保つ
        look = q(Z, v["head"][1] + v["tw"] * 0.25) @ q(X, v["head"][0] - (v["lean"] + v["bend"]) * 0.25)
        Qn = self.put("neck", Qs, Qs.slerp(look, 0.5))
        self.put("head", Qn, look)
        body = [(waist, chest(J["neck"]), 0.13), (chest(J["head"]), chest(J["top"]), 0.09)]
        held = None
        for s, k, sx in (("L", "l", -1), ("R", "r", 1)):
            # 脚: ひざの向く先は、脚を振った分だけ一緒に回る(高く蹴っても裏返らない)
            hip = fk(J[f"hip.{s}"])
            ankle = inv @ (v["f" + k] - root)
            swing = (Qp @ -Z).rotation_difference((ankle - hip).normalized())
            knee, ankle2, over, pole = ik(hip, ankle, (J[f"kn.{s}"] - J[f"hip.{s}"]).length, (J[f"an.{s}"] - J[f"kn.{s}"]).length,
                                          swing @ (Qp @ Vector((0.12 * sx, 1, 0))))
            if over > self.over.get(s, (0, 0))[0]: self.over[s] = (round(over, 3), round(t, 2))
            nrm = (ankle2 - hip).cross(pole)
            Qt = self.seg(f"thigh.{s}", Qp, f"hip.{s}", f"kn.{s}", knee - hip, Y, nrm.cross(knee - hip))
            Qsh = self.seg(f"shin.{s}", Qt, f"kn.{s}", f"an.{s}", ankle2 - knee, Y, nrm.cross(ankle2 - knee))
            # 足先: 床の近くは水平、浮いたらすねに付いて動く
            air = max(0.0, min(1.0, (v["f" + k].z - ANK - 0.03) / 0.25))
            self.put(f"foot.{s}", Qsh, q(X, -v["p" + k]).slerp(Qsh @ q(X, -min(v["p" + k], 45)), air))
            body += [(hip, knee, 0.075), (knee, ankle2, 0.05)]
            # 腕: ひじは外・後ろ・下。手を後ろへ回す姿勢は、ひじが跳ね上がらないよう腕を伸ばして指定する
            sh = chest(J[f"sh.{s}"])
            wr = sh + Qs @ v["h" + k]
            el, wr2, _, pole = ik(sh, wr, M.UA, M.FA, Qs @ Vector((0.5 * sx, -0.8, -0.4)))
            nrm = (wr2 - sh).cross(pole)
            upper, fore = el - sh, (wr2 - el).normalized()
            Qu = self.seg(f"upper_arm.{s}", Qs, f"sh.{s}", f"el.{s}", upper, -Y, nrm.cross(upper))
            rest_f, rest_h = J[f"wr.{s}"] - J[f"el.{s}"], hand_axes(J, s)[0]
            Qf = (frame(fore, nrm.cross(fore)) @ frame(rest_f, -Y).transposed()).to_quaternion()
            hold = v["hold"] if s == "R" else 0.0
            if hold > 0.001:
                draw = v["draw"]
                # 剣を握る: 親指側=剣の向き。手首が折れすぎないよう、剣と前腕の角度を50〜130度にする
                sd = v["sd"].normalized()
                to_core = chest(Vector((0, 0.108, 1.32))) - (wr2 + fore * 0.05)
                sd = sd.slerp(to_core.normalized(), draw) if draw > 0.001 else sd
                c = fore.dot(sd)
                if abs(c) > 0.64 and draw < 0.5:
                    sd = fore * math.copysign(0.64, c) + (sd - fore * c).normalized() * math.sqrt(1 - 0.64 ** 2)
                hd = (fore - sd * fore.dot(sd)).normalized()
                Qh = (frame(hd, sd) @ frame(rest_h, Y).transposed()).to_quaternion()
                twist = (frame(fore, sd) @ frame(rest_f, Y).transposed()).to_quaternion()   # 前腕のねじれは手に合わせる
                Qf = Qf.slerp(twist, hold)
                self.put(f"forearm.{s}", Qu, Qf)
                Qh = self.put(f"hand.{s}", Qf, Qf.slerp(Qh, hold))
                _, n, _ = hand_axes(J, s)
                held = (wr2 + Qh @ (rest_h * GRIP_D + n * GRIP_N), Qh @ Y)
                self.wrist = max(self.wrist, math.degrees((Qh @ rest_h).angle(fore)))
            else:
                self.put(f"forearm.{s}", Qu, Qf)
                self.put(f"hand.{s}", Qf, Qf)
            M.curl(arm, s, v["c" + k], thumb=v["c" + k] * 0.45)
            if hold > 0.001:
                for name, gq in self.grip.items():
                    pb = arm.pose.bones[name]; pb.rotation_quaternion = pb.rotation_quaternion.slerp(gq, hold)
        if sword is None: return
        n = v["sw"]
        if held and n > 0.001:
            palm, sd = held
            sword.location = root + yaw @ palm
            sword.rotation_quaternion = Z.rotation_difference(yaw @ sd)
            chest_pt = chest(Vector((0, 0.108, 1.32)))
            shown = SWORD_LEN * (1 - v["draw"]) + (chest_pt - palm).length * v["draw"]
            sword.scale = (1, 1, 1)
            CUT.outputs[0].default_value = shown
            if v["draw"] < 0.001:
                self.tip_z = min(self.tip_z, (root + yaw @ (palm + sd * SWORD_LEN)).z)
                for i in range(12):
                    pt = palm + sd * (0.12 + (SWORD_LEN - 0.12) * i / 11)
                    self.gap = min(self.gap, min(seg_gap(pt, a, b) - r for a, b, r in body))
        else:
            sword.scale = (0, 0, 0)
        core.location = root + yaw @ chest(Vector((0, 0.108, 1.32)))
        core.scale = (v["glow"],) * 3


# ---------------- 場面 ----------------
def mat(name, color, rough=0.5, glow=0.0):
    m, b = M.L.principled(name, color, rough=rough)
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


def box(name, size, loc, m):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); me.materials.append(m); o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


def stage():
    a, b = mat("floor_a", (0.055, 0.055, 0.062), 0.7), mat("floor_b", (0.085, 0.085, 0.095), 0.7)
    for i in range(-8, 8):
        for j in range(-8, 24):
            box(f"tile{i}_{j}", (2, 2, 0.1), (i * 2 + 1, j * 2, -0.05), a if (i + j) % 2 else b)
    stone = mat("pillar", (0.10, 0.095, 0.11), 0.8)
    flame = mat("flame", (1.0, 0.38, 0.08), glow=6.0)
    for j in range(-3, 10):
        for x in (-8, 8):
            box(f"pillar{x}_{j}", (0.8, 0.8, 9), (x, j * 4.5, 4.5), stone)
            box(f"flame{x}_{j}", (0.12, 0.12, 0.26), (x * 0.93, j * 4.5, 2.4), flame)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.035, 0.03, 0.05, 1); bg.inputs["Strength"].default_value = 1.0
    for nm, energy, color, rx, rz in (("key", 3.2, (1.0, 0.93, 0.85), 50, 150), ("fill", 1.0, (0.75, 0.8, 1.0), 65, 40),
                                      ("rim", 2.0, (0.6, 0.55, 1.0), 55, -60)):
        l = bpy.data.lights.new(nm, "SUN"); l.energy = energy; l.color = color; l.angle = math.radians(8)
        o = bpy.data.objects.new(nm, l); o.rotation_euler = (math.radians(rx), 0, math.radians(rz)); sc.collection.objects.link(o)


CUT = None   # 剣が見えている長さ(柄の中心から)


def make_sword():
    global CUT
    """原点=握りの中心、+Z=切っ先。胸から抜く背骨の剣"""
    bone = mat("bone", (0.82, 0.78, 0.70), rough=0.45, glow=0.35)

    def obj(name, bm, m):
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); me.materials.append(m)
        bpy.context.scene.collection.objects.link(o)
        return o

    def cone(bm, r1, r2, depth, at, direction):
        rot = Z.rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r1, radius2=r2, depth=depth,
                              matrix=Matrix.Translation(at) @ rot)

    nt = bone.node_tree; N = nt.nodes.new; Kl = nt.links.new
    tc = N("ShaderNodeTexCoord"); xyz = N("ShaderNodeSeparateXYZ"); Kl(tc.outputs["Object"], xyz.inputs[0])
    CUT = N("ShaderNodeValue"); CUT.outputs[0].default_value = 9.0
    gt = N("ShaderNodeMath"); gt.operation = "GREATER_THAN"; Kl(xyz.outputs["Z"], gt.inputs[0]); Kl(CUT.outputs[0], gt.inputs[1])
    clear = N("ShaderNodeBsdfTransparent"); mix = N("ShaderNodeMixShader")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    src = out.inputs["Surface"].links[0].from_socket
    Kl(gt.outputs[0], mix.inputs[0]); Kl(src, mix.inputs[1]); Kl(clear.outputs[0], mix.inputs[2]); Kl(mix.outputs[0], out.inputs["Surface"])
    bm = bmesh.new()
    cone(bm, 0.020, 0.020, 1.56, (0, 0, 0.70), (0, 0, 1))
    for i in range(17):
        z, k = 0.14 + i * 0.082, 1 - i / 26
        cone(bm, 0.042 * k, 0.030 * k, 0.05, (0, 0, z), (0, 0, 1))
        for sx in (-1, 1):
            cone(bm, 0.016 * k, 0.0, 0.16 * k, (sx * 0.075 * k, 0, z + 0.025), (sx, 0, 0.55))
    sword = obj("bone_sword", bm, bone)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.062, minor_radius=0.014, location=(0, 0, -0.12), rotation=(math.pi / 2, 0, 0))
    ring = bpy.context.object; ring.data.materials.append(bone); ring.parent = sword

    sword.rotation_mode = "QUATERNION"
    return sword


def make_core():
    """胸の紫の光(アビスベルの亀裂の代わり)"""
    m = mat("core", (0.45, 0.12, 1.0), glow=3.0)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.014)
    me = bpy.data.meshes.new("core"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("core", me); me.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    l = bpy.data.lights.new("core_light", "POINT"); l.energy = 2; l.color = (0.55, 0.2, 1.0)
    lo = bpy.data.objects.new("core_light", l); bpy.context.scene.collection.objects.link(lo)
    lo.parent = o; lo.location = (0, 0.06, 0)
    return o


def make_foe():
    """2体目のマネキンを赤くして、アビスベルの方を向ける"""
    M.FB.clear()
    objs, arm = M.build()
    for m in {m for o in objs for m in o.data.materials}:
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        inp = bsdf.inputs["Base Color"]
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = 1.0
        mix.inputs[7].default_value = (1.0, 0.16, 0.10, 1)
        if inp.is_linked: nt.links.new(inp.links[0].from_socket, mix.inputs[6])
        else: mix.inputs[6].default_value = inp.default_value
        nt.links.new(mix.outputs[2], inp)
    base = bpy.data.objects.new("foe_base", None); bpy.context.scene.collection.objects.link(base)
    base.rotation_euler = (0, 0, math.pi); base.scale = (OPP_SCALE,) * 3
    arm.parent = base
    return base, arm


def camera_at(sh, t, cam, root):
    c0, c1, t0, t1, lens, follow = sh["cam"]
    u = min(t / sh["dur"], 1.0)
    u = u * u * (3 - 2 * u)
    anchor = Vector((root.x, root.y, 0)) if follow else Vector()
    pos = anchor + Vector(c0).lerp(Vector(c1), u)
    pos.z = max(pos.z, 0.12)
    tgt = anchor + Vector(t0).lerp(Vector(t1), u)
    cam.location = pos
    cam.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    outdir, part, frames, samples = argv[0], int(argv[1]), argv[2], int(argv[3])
    os.makedirs(outdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs, arm = M.build()
    stage()
    sword = make_sword()
    core = make_core()
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    rig = Rig(arm)
    foe_base, foe_arm = make_foe()
    foe_rig = Rig(foe_arm)
    f = 0
    for sh in SHOTS:
        foe_keys = OPPS.get(SHOTS.index(sh)) or opp()
        print("SHOT", f + 1, sh["src"])
        sc.timeline_markers.new(sh["src"], frame=f + 1)
        for i in range(round(sh["dur"] * FPS)):
            t = i / FPS
            f += 1
            use(sh["keys"])
            rig.pose(t, sword, core)
            use(foe_keys)
            at = sample("at", t)
            foe_base.location = (at.x, at.y, 0)
            foe_rig.pose(t, None, None)
            foe_base.keyframe_insert("location", frame=f)
            for pb in foe_arm.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=f)
            for pth in ("location", "rotation_euler"): foe_arm.keyframe_insert(pth, frame=f)
            camera_at(sh, t, cam, arm.location.copy())
            for pb in arm.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=f)
            for o, paths in ((arm, ("location", "rotation_euler")), (sword, ("location", "rotation_quaternion", "scale")),
                             (core, ("location", "scale")),
                             (cam, ("location", "rotation_euler"))):
                for p in paths: o.keyframe_insert(p, frame=f)
            cam.data.keyframe_insert("lens", frame=f)
            CUT.outputs[0].keyframe_insert("default_value", frame=f)
        if rig.over: print("LEG_OVERREACH_M(最大, 秒)", rig.over); rig.over = {}
        if rig.tip_z < 9: print("CHECK 剣先の最低高さm", round(rig.tip_z, 2), "剣と体のすき間m", round(rig.gap, 3), "手首の曲げ最大度", round(rig.wrist))
        rig.tip_z, rig.gap, rig.wrist = 9.0, 9.0, 0.0
    sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = f
    print("TOTAL", f)
    if part == 0: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/abys_anim.blend"))
    r = sc.render
    r.engine = "CYCLES"; sc.cycles.transparent_max_bounces = 32; sc.cycles.samples = samples; sc.cycles.use_denoising = True; r.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    r.resolution_x, r.resolution_y = 960, 540
    todo = [int(x) for x in frames.split(",")] if frames else range(f * part // 8 + 1, f * (part + 1) // 8 + 1)
    for n in todo:
        sc.frame_set(n)
        r.filepath = os.path.abspath(f"{outdir}/f{n:04d}.png")
        bpy.ops.render.render(write_still=True)
    if frames:   # 確認用: 握っている手の寄りを2方向から
        sc.frame_set(500); cam.animation_data_clear(); cam.data.animation_data_clear(); cam.data.lens = 85
        for i, d in enumerate(((0.9, 0.5, 0.3), (-0.2, 1.0, -0.2))):
            cam.location = sword.location + Vector(d).normalized() * 0.8
            cam.rotation_euler = (sword.location - cam.location).to_track_quat("-Z", "Y").to_euler()
            r.filepath = os.path.abspath(f"{outdir}/grip{i}.png"); bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
