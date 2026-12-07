"""
マネキンに、字コンテv3のアビスベル側の動き(30秒・8カット・24fps)を付けて描く。
実行: gh workflow run anim_abys.yml -f tag=abys-anim-v1
引数: -- out <カット番号0-7> <コマ指定(空=そのカット全部)> <samples>
向き: 前=+Y、右=+X。姿勢は足首と手首の位置で指定し、2関節IKでひじ・ひざを解く。
"""
import bpy, bmesh, sys, os, math
sys.path.append(os.path.dirname(__file__))
import mdl_mannequin as M
from mathutils import Vector, Matrix, Quaternion

FPS = 24
CUTS = [0, 4, 8, 11, 15, 18, 22, 26, 30]
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
ANK = 0.068

# ---------------- 姿勢のキー ----------------
# p=体の位置(zは立ちからの上下) yaw=向き lean=腰の前傾 bend=胸の前傾 tw=胸のひねり side=横倒し
# head=(上向き, 左向き) fl/fr=足首(世界座標) pl/pr=つま先下げ hl/hr=手首(肩からの相対・胸の座標)
# cl/cr=指の曲げ sd=剣の向き(体の座標) sw=剣の長さ(0=出ていない)
K = {}


def key(t, **kw):
    for k, v in kw.items():
        K.setdefault(k, {})[t] = tuple(v) if isinstance(v, (tuple, list)) else (v,)


def keys():
    K.clear()
    rl, rr = (-0.15, 0.04, -0.54), (0.15, 0.04, -0.54)  # 自然に下ろした手
    # 1-2: 中央に静かに立つ(王の立ち方: 足は肩幅、手はやや開く)
    key(0, p=(0, 0, -0.01), yaw=0, lean=0, bend=-2, tw=0, side=0, head=(-4, 0), fl=(-0.14, 0, ANK), fr=(0.14, 0.06, ANK), pl=0, pr=0,
        hl=rl, hr=rr, cl=20, cr=20, sd=(0, -1, 0), sw=0)
    key(2, bend=-4)
    key(4, bend=-2, head=(-4, 0), hl=rl, hr=rr)
    key(6, bend=-5, head=(14, 0))                      # 現れるBを見上げる
    key(8, bend=-5, head=(14, 0), cl=20, cr=20)
    # 3: 顔の寄り。あごを引いて目を上げ、片手を開く
    key(8.8, head=(-12, 0), p=(0, 0, -0.01))
    key(9.8, head=(2, 0), cr=55, cl=5, hl=(-0.30, 0.12, -0.44), hr=(0.20, 0.10, -0.50), bend=-6)
    key(10.5, head=(2, 0))
    key(11, p=(0, 0, -0.14), lean=14, bend=8, head=(4, 0), hl=(-0.20, -0.18, -0.46), hr=(0.20, -0.18, -0.46), cr=45, cl=45, yaw=0, side=0, tw=0,
        fl=(-0.14, 0, ANK), fr=(0.14, 0.06, ANK), pl=0, pr=0)

    # 4: 走る(11-15)。1歩0.28秒。途中で2回かわす
    step, stride, t, y = 0.28, 1.05, 11.0, 0.0
    side = 0
    while t < 14.4:
        s, o = ("r", "l") if side % 2 == 0 else ("l", "r")
        x = 0.10 if s == "r" else -0.10
        land = t + step
        yl = y + stride
        key(t + step * 0.5, **{"f" + s: (x, y + stride * 0.45, ANK + 0.28), "p" + s: 25})
        key(land, **{"f" + s: (x, yl + 0.12, ANK), "p" + s: 0})
        key(land + step * 0.45, **{"f" + s: (x, yl + 0.12, ANK)})
        key(t + step * 0.5, p=(0, y + stride * 0.55, -0.07), **{"h" + s: (x * 1.8, -0.30, -0.36), "h" + o: (-x * 1.6, 0.30, -0.28)})
        key(land, p=(0, yl, -0.17))
        t, y, side = land, yl, side + 1
    key(11.6, lean=20, bend=10, head=(18, 0))
    # かわし1: 深く沈んで頭を下げる
    key(12.2, lean=24, side=0, bend=10)
    key(12.55, lean=48, bend=26, head=(34, 0), side=-14, tw=18)
    key(13.0, lean=22, bend=10, head=(18, 0), side=0, tw=0)
    # かわし2: 右へ体を倒して回り込む
    key(13.6, side=0, yaw=0)
    key(13.95, side=28, yaw=-22, tw=-25, lean=14)
    key(14.4, side=0, yaw=0, tw=0, lean=20)
    ya = y  # ここで踏みとどまる

    # 5: 爪で2回斬る(15-18)
    key(15.0, p=(0, ya + 0.35, -0.22), fl=(-0.20, ya + 0.75, ANK), fr=(0.20, ya - 0.05, ANK), pl=0, pr=20,
        lean=10, bend=4, head=(4, 0), side=0, yaw=0)
    key(15.45, tw=-45, hr=(0.40, -0.12, 0.28), hl=(-0.10, 0.38, -0.20), cr=30, cl=40)          # 振りかぶり
    key(15.7, tw=42, hr=(-0.34, 0.34, -0.34), hl=(-0.30, -0.20, -0.30), bend=18, p=(0, ya + 0.45, -0.30))  # 袈裟斬り
    key(16.1, tw=46, hr=(-0.36, 0.20, -0.36))
    key(16.45, tw=55, hr=(-0.42, 0.14, -0.14), p=(0, ya + 0.5, -0.24))
    key(16.7, tw=-40, hr=(0.52, 0.22, 0.04), hl=(-0.22, 0.10, -0.46), bend=4)                  # 返しの横払い
    key(17.2, tw=-44, hr=(0.50, 0.02, -0.06))
    key(17.6, tw=0, p=(0, ya + 0.6, -0.36), lean=24, bend=12, hr=(0.20, -0.24, -0.42), hl=(-0.20, -0.24, -0.42),
        fl=(-0.20, ya + 0.75, ANK), fr=(0.20, ya - 0.05, ANK), pr=20, head=(16, 0))
    y0 = ya + 0.6

    # 6: 触手を蹴って跳び、胸から剣を抜く(18-22・スロー)
    key(18.0, p=(0, y0 + 0.5, -0.30), fl=(-0.12, y0 + 0.9, ANK + 0.35), fr=(0.14, y0 + 0.1, ANK), lean=26)
    key(18.35, p=(0, y0 + 1.0, 0.05), fl=(-0.12, y0 + 1.35, 0.55), pl=0)                          # 触手の上に左足
    key(18.6, p=(0, y0 + 1.2, 0.45), fl=(-0.12, y0 + 1.35, 0.55), fr=(0.14, y0 + 0.9, 0.62), pr=45,
        hl=(-0.34, 0.10, 0.30), hr=(0.34, 0.10, 0.30), lean=8)
    key(19.5, p=(0, y0 + 1.9, 1.75), fl=(-0.12, y0 + 1.75, 1.95), fr=(0.14, y0 + 1.55, 1.95), pl=40, pr=55,
        lean=-8, bend=-12, head=(-6, 0), hr=(-0.17, 0.22, -0.14), hl=(-0.34, 0.20, -0.24), cr=75, cl=15, sd=(0, -1, -0.1), sw=0)  # 胸に手
    key(20.1, sw=0.05, hr=(-0.16, 0.22, -0.14), cr=80)
    key(21.2, p=(0, y0 + 2.4, 2.20), fl=(-0.12, y0 + 2.1, 2.35), fr=(0.14, y0 + 2.0, 2.40),
        hr=(0.22, 0.46, 0.04), sw=1.0, sd=(-0.55, -0.83, 0.0), bend=-14, tw=-15)                  # 引き抜く
    key(21.7, sd=(0.2, -0.2, 0.96), hr=(0.30, 0.20, 0.22), sw=1.0, tw=-30)
    key(22.0, p=(0, y0 + 2.7, 2.20), fl=(-0.14, y0 + 2.75, 2.45), fr=(0.16, y0 + 2.3, 2.50), hr=(0.30, -0.06, 0.20), sd=(0, -0.55, 0.83),
        hl=(-0.20, 0.45, -0.10), cl=30, lean=-4, bend=-10, tw=-35, head=(-18, 0))

    # 7: 落ちながら貫く(22-26)
    key(22.6, p=(0, y0 + 3.0, 2.25), fl=(-0.14, y0 + 3.05, 2.55), fr=(0.16, y0 + 2.6, 2.50), hr=(0.30, -0.10, 0.16), sd=(0, 0.1, 1.0), tw=-40)
    key(23.1, p=(0, y0 + 5.2, 0.85), fl=(-0.14, y0 + 4.6, 1.05), fr=(0.16, y0 + 4.45, 1.35), lean=34, bend=14, tw=18, head=(26, 0),
        hr=(-0.06, 0.55, -0.12), sd=(0, 0.96, -0.28), hl=(-0.36, -0.36, -0.22), cr=85, pl=35, pr=60)  # 突き
    key(24.4, p=(0, y0 + 5.4, 0.78), fl=(-0.14, y0 + 4.8, 0.98), fr=(0.16, y0 + 4.65, 1.28), hr=(-0.06, 0.55, -0.12), sd=(0, 0.96, -0.28), tw=18)
    key(25.3, p=(0, y0 + 6.3, 0.45), fl=(-0.18, y0 + 6.5, 0.45), fr=(0.18, y0 + 5.7, 0.55), lean=18, tw=0)
    key(26.0, p=(0, y0 + 7.0, -0.46), fl=(-0.18, y0 + 7.35, ANK), fr=(0.20, y0 + 6.55, ANK), pl=0, pr=35, lean=30, bend=20, head=(-8, 0),
        hr=(0.30, 0.20, -0.44), sd=(0.5, 0.75, -0.43), hl=(-0.26, 0.28, -0.40), cl=10, sw=1.0)     # 着地

    # 8: 立ち上がって背を向ける(26-30)
    end = y0 + 7.0
    key(27.0, p=(0, end, -0.42), lean=28)
    key(28.4, p=(0, end, -0.02), fl=(-0.14, end + 0.10, ANK), fr=(0.14, end - 0.02, ANK), pr=0, lean=0, bend=-3, tw=0,
        hr=(0.22, 0.10, -0.52), sd=(0.30, 0.62, -0.72), hl=rl, head=(-8, 0), cl=20)
    key(29.2, head=(-4, 72), tw=18)                                                                       # 肩越しに振り返る
    key(30.0, p=(0, end, -0.02), head=(-4, 72), tw=18, bend=-3, hr=(0.22, 0.10, -0.52), sd=(0.30, 0.62, -0.72))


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

    def pose(self, t, sword):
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
            if s == "R" and v["sw"] > 0.001:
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
                sword.location = root + yaw @ palm
                sword.rotation_quaternion = Z.rotation_difference(yaw @ sd)
            else:
                self.put(f"hand.{s}", Qf, Qf)
            M.curl(arm, s, v["c" + k], thumb=v["c" + k] * 0.45)
        sword.scale = (1, 1, v["sw"]) if v["sw"] > 0.001 else (0, 0, 0)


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


# カット: (追従, カメラ始, カメラ終, 注視始, 注視終, レンズ)  追従: 0=固定 / "xy" / "xyz"
CAMS = [
    (0, (2.6, 9.0, 2.1), (1.7, 6.2, 1.7), (0, 0, 1.0), (0, 0, 1.05), 40),
    (0, (0.65, 1.7, 0.14), (0.40, 1.55, 0.20), (0, 0, 0.98), (0, 0, 1.22), 22),
    (0, (0.16, 1.45, 1.50), (0.04, 1.10, 1.52), (0, 0, 1.52), (0, 0, 1.55), 62),
    ("xy", (5.2, 1.8, 1.15), (4.8, -0.6, 1.15), (0, 0.4, 0.9), (0, 0.4, 0.9), 40),
    (0, (1.9, 4.4, 1.25), (1.1, 3.9, 1.35), (0, 0.3, 1.05), (0, 0.4, 1.05), 42),
    ("xyz", (4.0, 2.0, 0.15), (4.2, -0.6, 0.45), (0, 0.1, 1.0), (0, 0.2, 1.15), 36),
    ("xyz", (3.2, 3.2, 1.8), (7.0, 0.6, 1.5), (0, 0.2, 1.3), (0, 0.4, 1.0), 40),
    (0, (0.9, -3.4, 1.25), (1.8, -7.6, 2.3), (0, 0, 0.95), (0, 0.5, 1.05), 40),
]


def camera_at(t, cam, rig_root):
    c = max(i for i in range(8) if CUTS[i] <= t)
    follow, c0, c1, t0, t1, lens = CAMS[c]
    u = min((t - CUTS[c]) / (CUTS[c + 1] - CUTS[c]), 1.0)
    u = u * u * (3 - 2 * u)
    if follow == "xy": anchor = Vector((rig_root.x, rig_root.y, 0))
    elif follow == "xyz": anchor = rig_root.copy()
    else:  # 固定: カットの頭と尻の中間の足元
        anchor = (sample("p", CUTS[c]) + sample("p", CUTS[c + 1])) / 2
        anchor.z = 0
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
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    keys()
    rig = Rig(arm)
    total = CUTS[-1] * FPS
    sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = total
    for f in range(1, total + 1):
        t = (f - 1) / FPS
        rig.pose(t, sword)
        camera_at(t, cam, arm.location.copy())
        for pb in arm.pose.bones: pb.keyframe_insert("rotation_quaternion", frame=f)
        for o, paths in ((arm, ("location", "rotation_euler")), (sword, ("location", "rotation_quaternion", "scale")), (cam, ("location", "rotation_euler"))):
            for p in paths: o.keyframe_insert(p, frame=f)
        cam.data.keyframe_insert("lens", frame=f)
    print("LEG_OVERREACH_M(最大, 秒)", rig.over)
    if part == 0: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/abys_anim.blend"))
    r = sc.render
    r.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; r.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    r.resolution_x, r.resolution_y = 960, 540
    todo = [int(x) for x in frames.split(",")] if frames else range(CUTS[part] * FPS + 1, CUTS[part + 1] * FPS + 1)
    for f in todo:
        sc.frame_set(f)
        r.filepath = os.path.abspath(f"{outdir}/f{f:04d}.png")
        bpy.ops.render.render(write_still=True)


main()
