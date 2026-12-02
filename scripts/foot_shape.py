# 足本体の形を参照(足の六面図)に近づける。頂点移動のみ(位相不変)。左足の式で、右足は x を反転して同じ式。
import bpy, math
from mathutils import Vector
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def g(a, b): return math.exp(-(a * a + b * b))
_body = bpy.data.objects["BD_body"]; _n = 0
for _v in _body.data.vertices:
    sg = 1 if _v.co.x >= 0 else -1; x, y, z = abs(_v.co.x), _v.co.y, _v.co.z
    if z > 0.16 or x < 0.005 or x > 0.2: continue
    x0, y0, z0 = x, y, z
    # A) 土踏まず: 内側の底を持ち上げ、内側の縁を少し外へ(へこませる)
    a = sm((y + 0.045) / 0.03) * (1 - sm((y - 0.035) / 0.03)); m = 1 - sm((x0 - 0.02) / 0.045)
    z += 0.012 * a * m * (1 - sm((z0 - 0.01) / 0.04)); x += 0.007 * a * m * (1 - sm((z0 - 0.005) / 0.05))
    # C) かかとを後ろへ丸く張り出す
    y += 0.012 * sm((y0 - 0.055) / 0.03) * (1 - sm((z0 - 0.05) / 0.05))
    # D) くるぶし: 内側は高く前、外側は低く後ろ
    if x0 < 0.059: x -= 0.0045 * g((y0 - 0.025) / 0.018, (z0 - 0.085) / 0.016)
    else: x += 0.0045 * g((y0 - 0.035) / 0.018, (z0 - 0.062) / 0.015)
    if (x, y, z) != (x0, y0, z0): _v.co = Vector((sg * x, y, z)); _n += 1
print("foot_shape moved", _n)
