# 握りこぶしのポーズ関数(標準手順 ☆3j)。fist(side, amount): amount 0=開く〜1=握る。体操などから import/exec して使う。
# 指: 曲げ軸は指ごとに ẑ×d(開いた時の広がりに垂直)。付け根で広がりの60%を戻す。付け根85-92°/第2関節105-108°/指先65-68°(総説値: PIP約105°, DIP約65-70°, MCP約85-90°)。
# 親指: 先端が曲げた人差し指・中指の背側に載る角度(fist_thumb.py の数値探索の結果)。右手は x=0 の鏡写し。
import math
from mathutils import Vector, Matrix
FING = dict(mcp=(85, 90, 92, 92), pip=(105, 108, 108, 105), dip=(65, 68, 68, 68))
THUMB = [51.2, -11.8, 70.2, 13.7, -19.2, -8.8, 12.4, -17.4, -8.5]       # thumb1/2/3 の X,Y,Z 度(左手、骨ローカル軸基準でなく骨格空間)
MX = Matrix.Diagonal((-1, 1, 1))
def fist(rig, side="L", amount=1.0):
    B = rig.data.bones; sx = 1 if side == "L" else -1
    def put(nm, R):                                                       # R は左手の骨格空間の回転。右手は鏡写しにして与える
        if sx < 0: R = MX @ R @ MX
        L = B[nm].matrix_local.to_3x3(); rig.pose.bones[nm].rotation_quaternion = (L.inverted() @ R @ L).to_quaternion()
    def Lname(nm): return nm
    for k, nm in enumerate(("index", "middle", "ring", "pinky")):
        bL = lambda i: B[f"{nm}{i}.{side}"]
        d = bL(3).tail_local - bL(1).head_local; d.x *= sx; d.z = 0; d.normalize()     # 左手系に直した向き
        ax = Vector((0, 0, 1)).cross(d).normalized(); yaw = -math.atan2(d.y, d.x) * .6 * amount
        f = lambda deg: math.radians(deg * amount)
        put(f"{nm}1.{side}", Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(f(FING["mcp"][k]), 3, ax))
        put(f"{nm}2.{side}", Matrix.Rotation(f(FING["pip"][k]), 3, ax)); put(f"{nm}3.{side}", Matrix.Rotation(f(FING["dip"][k]), 3, ax))
    for i in range(3):
        x, y, z = [math.radians(v * amount) for v in THUMB[3 * i:3 * i + 3]]
        put(f"thumb{i+1}.{side}", Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(x, 3, "X"))
