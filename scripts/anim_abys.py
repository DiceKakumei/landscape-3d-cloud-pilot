"""
マネキンで、公式3DCG映像のアビスベルの動きをカット順に再現する(24fps)。コマ送りで見て手で書き写したキー。
  邪 = 邪神vs邪神 https://www.youtube.com/watch?v=54u6t22xcCM (胸から剣を抜く)
  L&A = LOVE&ABYSS https://www.youtube.com/watch?v=rVncc4V_ZXI (王導竜王ボルシャック戦)
実行: gh workflow run anim_abys.yml -f tag=abys-anim-v2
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
# cl/cr=指の曲げ sd=剣の向き sw=背骨の剣の長さ sw2=白い曲刀の長さ glow=胸の光
BASE = dict(p=(0, 0, -0.02), yaw=0, lean=0, bend=0, tw=0, side=0, head=(0, 0), fl=(-0.16, 0, ANK), fr=(0.16, 0.04, ANK), pl=0, pr=0,
            hl=(-0.18, 0.04, -0.54), hr=(0.18, 0.04, -0.54), cl=25, cr=25, sd=(0, 0.2, 1), sw=0, sw2=0, glow=0.5)
WIDE = dict(p=(0, 0, -0.13), fl=(-0.34, 0.10, ANK), fr=(0.34, -0.10, ANK))
OPEN = dict(hl=(-0.38, 0.12, -0.38), hr=(0.38, 0.12, -0.38), cl=35, cr=35)
BLADE = dict(sw2=1, sd=(0.12, 0.22, 1), hr=(0.20, 0.16, -0.46), cr=80)


def shot(src, dur, cam, *keys, **start):
    """cam=(位置始, 位置終, 注視始, 注視終, レンズ, 体を追うか)。start=このカットの開始姿勢、keys=(秒, {変化})"""
    return dict(src=src, dur=dur, cam=cam, keys=[(0, {**BASE, **start})] + list(keys))


SHOTS = [
    # ---- 胸から剣を抜く ----
    shot("邪 2:08.6 構え", 1.4, ((0.7, 2.7, 1.15), (0.4, 2.4, 1.15), (0, 0, 1.15), (0, 0, 1.18), 45, 0),
         (1.4, dict(lean=10, bend=8, head=(-4, 0), hr=(0.26, 0.24, -0.28), glow=0.8)), **{**WIDE, **OPEN, "lean": 6}),
    shot("邪 2:10.0 胸をつかんで引き抜く", 3.3, ((0.75, 1.75, 1.20), (0.45, 1.45, 1.22), (0, 0.05, 1.22), (0, 0.08, 1.20), 50, 0),
         (0.5, dict(hr=(-0.18, 0.21, -0.15), cr=80, head=(-16, 0), lean=12, bend=14, glow=1.2)),
         (0.9, dict(sw=0.03, sd=(-0.4, -0.9, 0))),
         (1.6, dict(hr=(-0.15, 0.28, -0.15), lean=16, bend=20, tw=14, head=(-22, 0), sw=0.10, glow=2.0)),
         (2.5, dict(hr=(-0.08, 0.38, -0.14), tw=18, sw=0.20, sd=(-0.4, -0.9, 0), glow=2.4)),
         (2.9, dict(hr=(0.00, 0.44, -0.10), tw=8, bend=6, sw=0.24, head=(-6, 0))),
         (3.3, dict(hr=(0.42, 0.20, -0.06), tw=-30, lean=4, bend=-6, head=(4, 0), sw=0.9, sd=(0.75, -0.55, 0.35), glow=1.0)),
         **{**WIDE, **OPEN, "lean": 10, "bend": 8, "hr": (0.10, 0.30, -0.20), "hl": (-0.30, 0.22, -0.38), "glow": 0.9}),
    shot("邪 2:13.3 抜いた剣を横に下げて立つ", 1.8, ((0.6, 3.5, 0.35), (0.5, 3.2, 0.40), (0.35, 0, 1.0), (0.35, 0, 1.02), 34, 0),
         (0.5, dict(tw=-8, bend=-6, hr=(0.40, 0.05, -0.38), sd=(1, -0.2, -0.05))),
         (1.8, dict(head=(8, 0), bend=-8)),
         **{**WIDE, "p": (0, 0, -0.05), "tw": -25, "hr": (0.44, 0.12, -0.12), "sd": (0.85, -0.45, 0.25), "sw": 1, "cr": 80,
            "hl": (-0.30, 0.06, -0.46), "head": (4, 0), "glow": 0.8}),
    # ---- 王導竜王ボルシャック戦 ----
    shot("L&A 3:00.0 前屈みから起き上がる", 3.4, ((0.9, 2.2, 1.30), (0.2, 2.0, 1.35), (0, 0.1, 1.28), (0, 0, 1.38), 50, 0),
         (0.9, dict(p=(0, 0, -0.04), lean=4, bend=0, head=(-6, 0), hr=(0.28, -0.04, 0.10), hl=(-0.30, 0.10, -0.44), cr=45)),
         (2.2, dict(head=(2, 8), bend=-5, hr=(0.30, -0.06, 0.12))),
         (3.4, dict(head=(0, -4), hr=(0.30, 0.06, -0.10))),
         **{**WIDE, "p": (0, 0, -0.22), "lean": 34, "bend": 26, "head": (-10, 0), "hr": (0.34, 0.20, -0.30), "hl": (-0.34, 0.30, -0.24)}),
    shot("L&A 3:03.5 左手を突き出して握る", 3.0, ((0.3, 2.5, 2.15), (0.1, 2.3, 2.05), (0, 0.1, 1.15), (0, 0.1, 1.15), 48, 0),
         (0.6, dict(hl=(-0.12, 0.46, -0.10), cl=8)),
         (1.2, dict(cl=85, hl=(-0.10, 0.44, -0.12))),
         (2.2, dict(cl=85, hl=(-0.10, 0.44, -0.12))),
         (3.0, dict(cl=10, hl=(-0.42, 0.20, -0.30))),
         **{**WIDE, **OPEN, "hl": (-0.36, 0.24, -0.28), "lean": 6}),
    shot("L&A 3:06.5 曲刀を立てて対峙", 7.0, ((4.2, 2.6, 1.15), (3.6, 3.0, 1.15), (0, 0.9, 1.15), (0, 0.8, 1.15), 45, 0),
         (2.5, dict(bend=-4, head=(2, 0))), (5.0, dict(bend=1, head=(-3, 0), hr=(0.20, 0.20, -0.44))), (7.0, dict(bend=-2, head=(0, 0))),
         **{**BLADE, "fl": (-0.20, 0.18, ANK), "fr": (0.22, -0.16, ANK), "hl": (-0.24, 0.02, -0.50)}),
    shot("L&A 3:18.0 両腕を開いて見据える", 1.8, ((0.3, 2.4, 1.25), (0.15, 2.0, 1.30), (0, 0, 1.30), (0, 0, 1.36), 50, 0),
         (1.8, dict(head=(6, 0), bend=-8, hl=(-0.46, 0.04, -0.28), hr=(0.46, 0.04, -0.28), glow=1.4)),
         **{**WIDE, **OPEN, "head": (-8, 0)}),
    shot("L&A 3:23.6 迎え撃つ", 1.2, ((4.0, 1.6, 1.2), (3.8, 1.8, 1.2), (0, 0.9, 1.1), (0, 0.9, 1.1), 42, 0),
         (0.5, dict(p=(0, 0.05, -0.24), lean=22, bend=10, hr=(0.30, -0.20, -0.30), hl=(-0.20, 0.40, -0.20), tw=-20, head=(10, 0))),
         (1.2, dict(p=(0, 0.12, -0.26), lean=24)),
         **{**BLADE, **WIDE, "sd": (0.2, -0.4, 0.9)}),
    shot("L&A 3:27.0 ゆっくり歩み寄る", 3.0, ((5.6, 1.4, 0.9), (5.4, 2.0, 0.9), (0, 1.0, 1.05), (0, 1.3, 1.05), 40, 0),
         (0.75, dict(p=(0, 0.28, -0.04), fr=(0.16, 0.55, ANK))), (1.0, dict(fl=(-0.16, 0.10, ANK))),
         (1.5, dict(p=(0, 0.56, -0.02), fl=(-0.16, 0.50, ANK + 0.12))), (2.2, dict(p=(0, 0.85, -0.04), fl=(-0.16, 1.05, ANK), fr=(0.16, 0.55, ANK))),
         (3.0, dict(p=(0, 0.90, -0.03), fl=(-0.16, 1.05, ANK), fr=(0.16, 0.55, ANK))),
         **{**BLADE, "fl": (-0.16, 0.10, ANK), "fr": (0.16, 0.0, ANK)}),
    shot("L&A 3:30.0 背中越し・曲刀を構える", 2.5, ((-0.7, -1.9, 1.85), (-0.9, -1.7, 1.80), (0.1, 1.2, 1.15), (0.1, 1.2, 1.15), 42, 0),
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
         **{**BLADE, "p": (0, 0, -0.18), "lean": 28, "bend": 10, "head": (24, 0), "hr": (0.30, -0.34, -0.26), "sd": (0.2, -0.85, 0.45),
            "hl": (-0.24, 0.34, -0.30), "fl": (-0.12, 0.10, ANK), "fr": (0.12, -0.40, ANK + 0.2)}),
    shot("L&A 3:37.0 跳び上がる", 2.2, ((4.4, 1.2, 0.35), (4.6, 2.6, 0.45), (0, 0.8, 1.6), (0, 2.0, 2.2), 36, 0),
         (0.35, dict(p=(0, 0.5, 0.25), fl=(-0.14, 0.7, 0.55), fr=(0.14, 0.0, ANK + 0.15), pr=45)),
         (1.1, dict(p=(0, 1.7, 1.55), fl=(-0.16, 2.0, 2.05), fr=(0.16, 1.1, 1.60), pl=30, pr=60, lean=8, bend=-12,
                    hr=(0.30, -0.30, 0.10), sd=(0.1, -0.9, 0.4), hl=(-0.36, 0.34, 0.10), cl=5)),
         (2.2, dict(p=(0, 3.1, 1.80), fl=(-0.16, 3.2, 2.25), fr=(0.16, 2.5, 1.85), lean=14, hr=(0.26, -0.16, 0.34), sd=(0, -0.5, 0.87))),
         **{**BLADE, "p": (0, 0, -0.30), "lean": 30, "hr": (0.30, -0.30, -0.30), "sd": (0.2, -0.85, 0.45), "head": (20, 0),
            "fl": (-0.14, 0.45, ANK), "fr": (0.14, -0.25, ANK)}),
    shot("L&A 3:40.0 組み合って押し込む", 4.7, ((1.5, 1.7, 1.30), (1.1, 1.8, 1.35), (0, 0.25, 1.28), (0, 0.25, 1.30), 52, 0),
         (1.2, dict(p=(0, 0.10, -0.20), lean=24, tw=10, head=(0, -8))), (2.4, dict(p=(0, 0.04, -0.18), lean=18, tw=-4, head=(6, 8))),
         (3.6, dict(p=(0, 0.13, -0.22), lean=27, tw=12, head=(-4, 0))), (4.7, dict(p=(0, 0.10, -0.20), lean=22, tw=4)),
         **{**BLADE, **WIDE, "p": (0, 0, -0.18), "lean": 18, "bend": 8, "hr": (-0.04, 0.46, -0.08), "sd": (-0.85, 0.25, 0.46),
            "hl": (0.02, 0.44, -0.16), "cl": 70}),
    shot("L&A 3:55.8 土煙を上げて着地、両腕を広げる", 1.6, ((0.9, 3.4, 0.55), (0.6, 3.2, 0.65), (0, 0.2, 1.15), (0, 0.2, 1.10), 36, 0),
         (0.45, dict(p=(0, 0.1, -0.34), fl=(-0.40, 0.25, ANK), fr=(0.40, -0.12, ANK), pl=0, pr=0, lean=22, hl=(-0.52, 0.16, 0.04), hr=(0.52, 0.16, 0.04))),
         (1.6, dict(p=(0, 0.2, -0.20), lean=14, hl=(-0.50, 0.24, -0.06), hr=(0.50, 0.10, -0.06), tw=25)),
         p=(0, -0.2, 0.75), fl=(-0.36, 0.0, 0.85), fr=(0.36, -0.4, 0.95), pl=35, pr=35, hl=(-0.46, 0.10, 0.26), hr=(0.46, 0.10, 0.26), cl=5, cr=5),
    shot("L&A 3:57.4 高い蹴り上げから着地", 2.6, ((4.3, 1.5, 0.9), (4.1, 1.9, 1.0), (0, 0.3, 1.15), (0, 0.3, 1.05), 42, 0),
         (0.4, dict(p=(0, 0.15, 0.02), lean=-26, bend=-8, fl=(-0.10, 0.70, 1.68), pl=45, hl=(-0.46, -0.20, 0.06), hr=(0.46, -0.24, -0.06))),
         (0.85, dict(p=(0, 0.15, 0.02), lean=-26, fl=(-0.10, 0.70, 1.68))),
         (1.5, dict(p=(0, 0.20, -0.30), lean=22, bend=8, fl=(-0.24, 0.55, ANK), pl=0, hl=(-0.36, 0.20, -0.36), hr=(0.36, -0.10, -0.40))),
         (2.6, dict(p=(0, 0.20, -0.08), lean=6, bend=0, head=(4, 0))),
         **{"p": (0, 0, -0.18), "lean": 12, "fr": (0.14, -0.05, ANK), "fl": (-0.16, 0.20, ANK), "tw": -10, **OPEN}),
    shot("L&A 4:00.5 静かに立つ", 3.5, ((0.5, 3.0, 1.15), (0.2, 2.5, 1.20), (0, 0, 1.12), (0, 0, 1.20), 45, 0),
         (1.8, dict(head=(-6, 0), hl=(-0.26, 0.10, -0.50), hr=(0.26, 0.10, -0.50), glow=1.2)),
         (3.5, dict(head=(6, 0), hl=(-0.30, 0.14, -0.46), hr=(0.30, 0.14, -0.46), cl=10, cr=10, glow=2.0)),
         **{"fl": (-0.22, 0.04, ANK), "fr": (0.22, -0.04, ANK), "head": (-2, 0)}),
    shot("L&A 4:04.0 胸の光が噴き、身を反らして屈む", 5.0, ((0.4, 2.6, 1.05), (0.9, 2.3, 0.70), (0, 0, 1.22), (0, 0.1, 1.15), 40, 0),
         (1.0, dict(lean=-8, bend=-18, head=(18, 0), hl=(-0.52, 0.10, -0.12), hr=(0.52, 0.10, -0.12), cl=45, cr=45, glow=3.2)),
         (2.2, dict(p=(0, 0, -0.26), lean=24, bend=24, head=(8, 0), hl=(-0.44, 0.32, -0.12), hr=(0.44, 0.32, -0.12))),
         (3.4, dict(p=(0, 0, -0.14), lean=2, bend=-14, head=(14, 0), hl=(-0.50, 0.16, -0.18), hr=(0.50, 0.16, -0.18))),
         (5.0, dict(p=(0, 0, -0.24), lean=20, bend=16, head=(0, 0), hl=(-0.40, 0.30, -0.20), hr=(0.40, 0.30, -0.20), glow=3.6)),
         **{**WIDE, **OPEN, "glow": 2.0, "cl": 10, "cr": 10}),
]
K = {}


def use(sh):
    K.clear()
    for t, kw in sh["keys"]:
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
    return a + n * x + p * h, a + n * reach, dist - (l1 + l2)


class Rig:
    def __init__(self, arm):
        self.arm = arm
        self.J = M.joints()
        self.Q = {}
        self.over = {}  # 足が届かなかった最大量

    def put(self, name, parent_q, total_q):
        R = self.arm.data.bones[name].matrix_local.to_quaternion()
        pb = self.arm.pose.bones[name]; pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = R.inverted() @ (parent_q.inverted() @ total_q) @ R
        return total_q

    def aim(self, name, parent_q, a, b, vec):
        rest = parent_q @ (self.J[b] - self.J[a]).normalized()
        return self.put(name, parent_q, rest.rotation_difference(vec.normalized()) @ parent_q)

    def pose(self, t, sword, blade, core):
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
        for s, k, sx in (("L", "l", -1), ("R", "r", 1)):
            # 脚
            hip = fk(J[f"hip.{s}"])
            ankle = inv @ (v["f" + k] - root)
            knee, ankle2, over = ik(hip, ankle, (J[f"kn.{s}"] - J[f"hip.{s}"]).length, (J[f"an.{s}"] - J[f"kn.{s}"]).length,
                                    Vector((0.12 * sx, 1, 0.1)))
            if over > self.over.get(s, (0, 0))[0]: self.over[s] = (round(over, 3), round(t, 2))
            Qt = self.aim(f"thigh.{s}", Qp, f"hip.{s}", f"kn.{s}", knee - hip)
            Qsh = self.aim(f"shin.{s}", Qt, f"kn.{s}", f"an.{s}", ankle2 - knee)
            self.put(f"foot.{s}", Qsh, q(X, -v["p" + k]))
            # 腕
            sh = chest(J[f"sh.{s}"])
            wr = sh + Qs @ v["h" + k]
            el, wr2, _ = ik(sh, wr, M.UA, M.FA, Qs @ Vector((0.7 * sx, -1, -0.3)))
            Qu = self.aim(f"upper_arm.{s}", Qs, f"sh.{s}", f"el.{s}", el - sh)
            Qf = self.aim(f"forearm.{s}", Qu, f"el.{s}", f"wr.{s}", wr2 - el)
            fore = (wr2 - el).normalized()
            rest_d = (J[f"tip.{s}"] - J[f"wr.{s}"]).normalized()
            if s == "R" and (v["sw"] > 0.001 or v["sw2"] > 0.001):
                # 剣を握る: 親指の向き(静止=前)を剣の向きに、手の長さの向きは前腕になるべく沿わせる
                sd = v["sd"].normalized()
                hd = fore - sd * fore.dot(sd)
                if hd.length < 0.2: hd = -Z - sd * (-Z).dot(sd)
                hd.normalize()
                def frame(d, th):
                    th = (th - d * th.dot(d)).normalized()
                    return Matrix((d, th, d.cross(th))).transposed()
                Qh = (frame(hd, sd) @ frame(rest_d, Y).transposed()).to_quaternion()
                self.put(f"hand.{s}", Qf, Qh)
                palm = wr2 + hd * 0.06 + Qh @ Vector((-0.025, 0, 0))
                for o in (sword, blade):
                    o.location = root + yaw @ palm
                    o.rotation_quaternion = Z.rotation_difference(yaw @ sd)
            else:
                self.put(f"hand.{s}", Qf, Qf)
            M.curl(arm, s, v["c" + k], thumb=v["c" + k] * 0.45)
        for o, n in ((sword, v["sw"]), (blade, v["sw2"])):
            o.scale = (1, 1, n) if n > 0.001 else (0, 0, 0)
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


def make_sword():
    """原点=握りの中心、+Z=切っ先。長さ約1.05m"""
    white = mat("blade", (0.9, 0.94, 1.0), rough=0.2, glow=1.6)
    bm = bmesh.new()
    outline = [(-0.032, 0.08), (0.032, 0.08), (0.024, 0.88), (0.0, 0.98), (-0.024, 0.88)]
    front = [bm.verts.new((x, 0.006, z)) for x, z in outline]
    back = [bm.verts.new((x, -0.006, z)) for x, z in outline]
    bm.faces.new(front); bm.faces.new(back[::-1])
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((front[j], front[i], back[i], back[j]))
    me = bpy.data.meshes.new("sword"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("sword", me); me.materials.append(white)
    bpy.context.scene.collection.objects.link(o)
    for nm, size, z in (("guard", (0.17, 0.026, 0.022), 0.07), ("grip", (0.026, 0.026, 0.15), -0.01)):
        p = box(nm, size, (0, 0, z), white); p.parent = o
    o.rotation_mode = "QUATERNION"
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


def make_swords():
    """原点=握りの中心、+Z=切っ先。背骨の剣(胸から抜く)と、白い曲刀(ボルシャック戦)"""
    bone = mat("bone", (0.82, 0.78, 0.70), rough=0.45, glow=0.35)
    white = mat("blade", (0.9, 0.94, 1.0), rough=0.2, glow=1.2)

    def obj(name, bm, m):
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); me.materials.append(m)
        bpy.context.scene.collection.objects.link(o)
        return o

    def cone(bm, r1, r2, depth, at, direction):
        rot = Z.rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r1, radius2=r2, depth=depth,
                              matrix=Matrix.Translation(at) @ rot)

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

    bm = bmesh.new()
    n = 14
    edge = []
    for i in range(n + 1):
        u = i / n
        z, bow = 0.07 + u * 1.22, 0.22 * u * u
        w = 0.055 * (1 - u ** 2.5) + 0.004
        edge.append(((bow - w, z), (bow + w * (1.35 if i % 2 else 0.8), z)))
    rows = [[bm.verts.new((x, y, z)) for (x, z), y in ((a, 0.007), (b, 0.007), (b, -0.007), (a, -0.007))] for a, b in edge]
    for r0, r1 in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((r0[j], r0[(j + 1) % 4], r1[(j + 1) % 4], r1[j]))
    bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
    cone(bm, 0.018, 0.018, 0.18, (0, 0, -0.02), (0, 0, 1))
    blade = obj("white_blade", bm, white)
    for o in (sword, blade): o.rotation_mode = "QUATERNION"
    return sword, blade


def make_core():
    """胸の紫の光(アビスベルの亀裂の代わり)"""
    m = mat("core", (0.45, 0.12, 1.0), glow=5.0)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.022)
    me = bpy.data.meshes.new("core"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("core", me); me.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    l = bpy.data.lights.new("core_light", "POINT"); l.energy = 6; l.color = (0.55, 0.2, 1.0)
    lo = bpy.data.objects.new("core_light", l); bpy.context.scene.collection.objects.link(lo)
    lo.parent = o; lo.location = (0, 0.06, 0)
    return o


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
    sword, blade = make_swords()
    core = make_core()
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    rig = Rig(arm)
    f = 0
    for sh in SHOTS:
        use(sh)
        print("SHOT", f + 1, sh["src"])
        sc.timeline_markers.new(sh["src"], frame=f + 1)
        for i in range(round(sh["dur"] * FPS)):
            t = i / FPS
            f += 1
            rig.pose(t, sword, blade, core)
            camera_at(sh, t, cam, arm.location.copy())
            for pb in arm.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=f)
            for o, paths in ((arm, ("location", "rotation_euler")), (sword, ("location", "rotation_quaternion", "scale")),
                             (blade, ("location", "rotation_quaternion", "scale")), (core, ("location", "scale")),
                             (cam, ("location", "rotation_euler"))):
                for p in paths: o.keyframe_insert(p, frame=f)
            cam.data.keyframe_insert("lens", frame=f)
        if rig.over: print("LEG_OVERREACH_M(最大, 秒)", rig.over); rig.over = {}
    sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = f
    print("TOTAL", f)
    if part == 0: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/abys_anim.blend"))
    r = sc.render
    r.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; r.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    r.resolution_x, r.resolution_y = 960, 540
    todo = [int(x) for x in frames.split(",")] if frames else range(f * part // 8 + 1, f * (part + 1) // 8 + 1)
    for n in todo:
        sc.frame_set(n)
        r.filepath = os.path.abspath(f"{outdir}/f{n:04d}.png")
        bpy.ops.render.render(write_still=True)


main()
