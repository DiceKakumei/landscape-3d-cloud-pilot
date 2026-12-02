# 握りこぶしのポーズ関数(標準手順 ☆3j)。fist(side, amount): amount 0=開く〜1=握る。体操などから import/exec して使う。
# 指: 曲げ軸は指ごとに ẑ×d(開いた時の広がりに垂直)。付け根で広がりの60%を戻す。付け根85-92°/第2関節105-108°/指先65-68°(総説値: PIP約105°, DIP約65-70°, MCP約85-90°)。
# 親指: 先端が曲げた人差し指・中指の背側に載る角度(fist_thumb.py の数値探索の結果)。右手は x=0 の鏡写し。
import math
from mathutils import Vector, Matrix
# 第2関節・指先は文献値(105/65°)だと、この手では指先が手の甲側へ突き抜ける(fist_pen.py: 甲の面より2〜7mm内側+指先の太さ)。指先が手のひらの面に当たる角度へ減らした
FING = dict(mcp=(88, 92, 94, 94), pip=(105, 106, 106, 104), dip=(65, 63, 65, 65))   # 動画(IMG_1201)どおり指先が手のひらに入る。文献値に近い
THUMB = [51.2, -11.8, 70.2, 13.7, -19.2, -8.8, 12.4, -17.4, -8.5]       # thumb1/2/3 の X,Y,Z 度(左手、骨ローカル軸基準でなく骨格空間)
MX = Matrix.Diagonal((-1, 1, 1))
SHIFT = {"middle": 0.001, "ring": 0.003, "pinky": 0.005}     # 握ると付け根(拳骨の列)が人差し指側へ寄る量(m)
def fist(rig, side="L", amount=1.0):
    # ①付け根を寄せる: 指の向きを人差し指と平行にそろえ(付け根の鉛直軸まわり)、付け根の位置も人差し指側へ少し寄せる
    # ②曲げる: そろった向きに垂直な軸で、全指まっすぐ曲げる(曲がる面は傾けない)
    B = rig.data.bones; sx = 1 if side == "L" else -1
    def put(nm, R):                                                       # R は左手系の骨格空間の回転。右手は x=0 の鏡写し
        if sx < 0: R = MX @ R @ MX
        L = B[nm].matrix_local.to_3x3(); rig.pose.bones[nm].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
    def dirn(nm):
        d = B[f"{nm}3.{side}"].tail_local - B[f"{nm}1.{side}"].head_local; d.x *= sx; d.z = 0; return d.normalized()
    phi_i = math.atan2(dirn("index").y, dirn("index").x)
    axn = Vector((0, 0, 1)).cross(Vector((math.cos(phi_i), math.sin(phi_i), 0))).normalized()
    for k, nm in enumerate(("index", "middle", "ring", "pinky")):
        d = dirn(nm); phi = math.atan2(d.y, d.x); ax = Vector((0, 0, 1)).cross(d).normalized()
        yaw = (phi_i - phi) * amount; f = lambda deg: math.radians(deg * amount)
        put(f"{nm}1.{side}", Matrix.Rotation(f(FING["mcp"][k]), 3, axn) @ Matrix.Rotation(yaw, 3, "Z"))
        put(f"{nm}2.{side}", Matrix.Rotation(f(FING["pip"][k]), 3, ax)); put(f"{nm}3.{side}", Matrix.Rotation(f(FING["dip"][k]), 3, ax))
        if nm in SHIFT:
            L = B[f"{nm}1.{side}"].matrix_local.to_3x3(); rig.pose.bones[f"{nm}1.{side}"].location = L.inverted() @ Vector((0, -SHIFT[nm] * amount, 0))
    for i in range(3):
        x, y, z = [math.radians(v * amount) for v in THUMB[3 * i:3 * i + 3]]
        put(f"thumb{i+1}.{side}", Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(x, 3, "X"))

# ---- 指を寄せる/広げる(付け根を中指の向きへ寄せる): spread(rig, side, amount) ----
# amount 0=基本の広がり、+1=4本が中指と平行にぴったり揃う、-1=基本の1.5倍に広げる。親指は +1 で人差し指側へ20°寄る。
# 握り(fist)を設定した後に呼べる(付け根の今の回転へ、鉛直軸の回転を左から掛ける)。
def spread(rig, side="L", amount=0.0):
    B = rig.data.bones; sx = 1 if side == "L" else -1
    def ang(nm):
        d = B[f"{nm}3.{side}"].tail_local - B[f"{nm}1.{side}"].head_local; d.x *= sx; return math.atan2(d.y, d.x)
    phi_m = ang("middle")
    def add(nm, yaw):                                                    # yaw は左手系の鉛直軸まわり(rad)
        L = B[nm].matrix_local.to_3x3(); pb = rig.pose.bones[nm]
        Rcur = L @ pb.rotation_quaternion.to_matrix() @ L.inverted()
        Rn = Matrix.Rotation(yaw, 3, "Z"); Rn = MX @ Rn @ MX if sx < 0 else Rn
        pb.rotation_quaternion = (L.inverted() @ (Rn @ Rcur) @ L).to_quaternion()
    for nm in ("index", "ring", "pinky"):
        d_ = ang(nm) - phi_m
        add(f"{nm}1.{side}", -d_ * amount * (1.0 if amount >= 0 else 0.5))
    add(f"thumb1.{side}", math.radians(20) * amount)
