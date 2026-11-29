"""
マグカップ(写実)。本体=回転体、取っ手=角丸断面のスイープ(端は本体の壁に埋める)。四角形のみ。
寸法: 外径約81mm・高さ95mm・壁3.5〜4mm・高台(素焼き)つき。約330ml。
実行: blender --background --python scripts/mdl_mug.py -- out 64 1280
"""
import bpy, bmesh, sys, os
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector

PROFILE = [  # (r, z) m。外の底(高台の内側)→高台→外壁→口縁→内壁→内底
    (0.0270, 0.0022), (0.0290, 0.0020), (0.0305, 0.0004), (0.0320, 0.0000), (0.0345, 0.0000),
    (0.0365, 0.0006), (0.0378, 0.0022), (0.0385, 0.0040),  # ここまで素焼き
    (0.0388, 0.0060), (0.0400, 0.0500), (0.0405, 0.0880), (0.0406, 0.0925),
    (0.0404, 0.0942), (0.0396, 0.0950), (0.0376, 0.0950),  # 口縁(丸く)
    (0.0368, 0.0942), (0.0366, 0.0925), (0.0365, 0.0880), (0.0360, 0.0500), (0.0350, 0.0140),
    (0.0340, 0.0105), (0.0320, 0.0090), (0.0290, 0.0088), (0.0260, 0.0088),
]
MAT = [2] * 7 + [0] * 7 + [1] * 9  # 帯ごと: 0=外の釉薬 1=内の釉薬 2=素焼き

HANDLE = [(0.0378, 0.0790), (0.0470, 0.0815), (0.0600, 0.0790), (0.0675, 0.0660), (0.0685, 0.0520),
          (0.0650, 0.0370), (0.0560, 0.0275), (0.0460, 0.0245), (0.0378, 0.0255)]


def glaze(name, c1, c2, rough):
    """釉薬: 色ムラ(2色)+鉄粉の点+クリアコート"""
    m, b = L.principled(name, c1, rough=rough, coat=1.0, coat_rough=0.02)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 18; nz.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1); ramp.color_ramp.elements[1].color = (*c2, 1)
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[1].position = 0.65
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    sp = nt.nodes.new("ShaderNodeTexNoise"); sp.inputs["Scale"].default_value = 420; sp.inputs["Detail"].default_value = 2
    nt.links.new(tc.outputs["Object"], sp.inputs["Vector"])
    spr = nt.nodes.new("ShaderNodeValToRGB")
    spr.color_ramp.elements[0].position = 0.70; spr.color_ramp.elements[1].position = 0.73
    spr.color_ramp.elements[0].color = (1, 1, 1, 1); spr.color_ramp.elements[1].color = (0.25, 0.2, 0.17, 1)
    nt.links.new(sp.outputs["Fac"], spr.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], mix.inputs[6]); nt.links.new(spr.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    L.add_bump(m, b, 60, 0.04)
    return m


def build():
    outer = glaze("glaze_out", (0.035, 0.12, 0.15), (0.07, 0.2, 0.22), 0.25)
    inner = glaze("glaze_in", (0.80, 0.77, 0.69), (0.86, 0.84, 0.77), 0.2)
    clay, b = L.principled("bisque", (0.56, 0.46, 0.37), rough=0.9)
    L.add_bump(clay, b, 300, 0.25)

    bm = bmesh.new()
    rings = L.lathe(bm, PROFILE, segs=32, mat_of_seg=MAT)
    L.cap(bm, rings[0], mat=2, z=PROFILE[0][1])
    L.cap(bm, rings[-1], mat=1, z=PROFILE[-1][1])
    body = L.obj_from_bm("mug_body", bm, [outer, inner, clay])

    bm = bmesh.new()
    path = L.catmull([(x, 0, z) for x, z in HANDLE], 28)
    sec = L.rounded_rect(0.0090, 0.0130, 0.0032)
    flare = lambda t: 1.0 + 0.28 * max(0.0, 1 - t / 0.12) ** 2 + 0.28 * max(0.0, 1 - (1 - t) / 0.12) ** 2  # 付け根を太らせる
    L.sweep(bm, path, sec, up=(0, 1, 0), scale=flare)
    handle = L.obj_from_bm("mug_handle", bm, [outer])
    handle.parent = body
    return [body, handle]


if __name__ == "__main__":
    L.run(build, views=[("hero", (0.55, -0.80, 0.42)), ("side", (0.80, -0.58, 0.12))])
