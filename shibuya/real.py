"""写実化の部品: 窓を1つずつ凹ませた外壁(relief)、奥行きの見える窓、汚れた壁・舗装、服を着た人、葉のある木、屋上の設備、かすみ。
外観の割り付けは Google マップのストリートビュー(2017〜2026年撮影)を見て決めた。写真そのものは使っていない。"""
import bpy, bmesh, math, os, random
import numpy as np
from mathutils import Vector
import building_kit as bk
import rooms

HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, 'tex')
NIGHT = False
MEAN = dict(concrete=.242, asphalt=.0096)                                 # 素材写真の平均の明るさ(線形)。色は使わず、むらだけを使う
ACC = {}; MATS = {}


def quads(m, V, UV=None):
    """V=(N,4,3)、UV=(N,4,2) をためる"""
    V = np.asarray(V, float).reshape(-1, 4, 3); UV = np.zeros((len(V), 4, 2)) if UV is None else np.asarray(UV, float).reshape(-1, 4, 2)
    a = ACC.setdefault(m.name, (m, [], [])); a[1].append(V); a[2].append(UV)


def flush(parent):
    for nm, (m, V, UV) in ACC.items():
        V, UV = np.concatenate(V), np.concatenate(UV); n = len(V); me = bpy.data.meshes.new(nm)
        me.vertices.add(n * 4); me.vertices.foreach_set('co', V.astype(np.float32).ravel()); me.loops.add(n * 4); me.loops.foreach_set('vertex_index', np.arange(n * 4, dtype=np.int32))
        me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(0, n * 4, 4, dtype=np.int32)); me.uv_layers.new(name='UVMap').data.foreach_set('uv', UV.astype(np.float32).ravel())
        me.materials.append(m); me.update(calc_edges=True); o = bpy.data.objects.new(nm, me); bpy.context.scene.collection.objects.link(o); o.parent = parent
    ACC.clear()


# ---------------------------------------------------------------- 材質
def img(nt, file, vec, data=False):
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(TEX, file), check_existing=True)
    if data: t.image.colorspace_settings.name = 'Non-Color'
    nt.links.new(vec, t.inputs['Vector']); return t.outputs['Color']


def lum(nb, f, vec):
    """素材写真のむら(平均1)"""
    b = nb.node('ShaderNodeRGBToBW'); nb.nt.links.new(img(nb.nt, f + '_diff.jpg', vec), b.inputs[0]); return nb.m('DIVIDE', b.outputs[0], MEAN[f])


def bump(nt, b, h, dist=.02, strength=.6):
    n = nt.nodes.new('ShaderNodeBump'); n.inputs['Distance'].default_value = dist; n.inputs['Strength'].default_value = strength; nt.links.new(h, n.inputs['Height']); nt.links.new(n.outputs[0], b.inputs['Normal'])


def brick(nb, vec, w, h, gap, off=.5):
    """目地=1、面=0"""
    n = nb.node('ShaderNodeTexBrick'); n.offset = off; n.inputs['Scale'].default_value = 1.; n.inputs['Brick Width'].default_value = w; n.inputs['Row Height'].default_value = h; n.inputs['Mortar Size'].default_value = gap; n.inputs['Mortar Smooth'].default_value = .1
    n.inputs['Color1'].default_value = (.82, .82, .82, 1); n.inputs['Color2'].default_value = (1.08, 1.08, 1.08, 1); n.inputs['Mortar'].default_value = (.55, .55, .55, 1); nb.nt.links.new(vec, n.inputs['Vector']); return n.outputs['Fac'], n.outputs['Color']


def wall(name, col, kind='conc', rough=.7, metal=0., dirt=1.):
    """外壁。kind: conc=打ち放し/塗装, tile=小口タイル, brick=れんが, panel=金属・ALCパネル。UV は m 単位"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('rw_' + name); nb = bk.NB(nt); M = nb.m; u, v = nb.uv(); uv = nb.vec(u, v, 0.); b = bk.principled(nt, Roughness=rough, Metallic=metal)
    g = nb.node('ShaderNodeNewGeometry'); P = g.outputs['Position']
    big = nb.noise(P, .16, 5.); fine = nb.noise(P, 9., 6.); streak = nb.noise(nb.vec(M('MULTIPLY', u, 2.6), M('MULTIPLY', v, .13), 3.), 1., 5., .62)
    d = M('MULTIPLY', nb.sstep(streak, .50, .78), .42 * dirt); k = M('MULTIPLY', M('SUBTRACT', 1., d), M('ADD', .80, M('MULTIPLY', M('ADD', M('MULTIPLY', big, .7), M('MULTIPLY', fine, .3)), .40)))
    _, _, z = nb.sep(P); k = M('MULTIPLY', k, M('ADD', .80, M('MULTIPLY', nb.sstep(z, 0., 7.), .20)))                   # 足元ほど煤ける
    c = nb.vscale(nb.rgb(col), k); h = fine
    if kind != 'conc':
        w_, h_, gp = {'tile': (.24, .068, .006), 'brick': (.225, .075, .009), 'panel': (1.8, .9, .012)}[kind]
        f, bc = brick(nb, uv, w_, h_, gp, 0. if kind == 'panel' else .5); c = nb.vop('MULTIPLY', c, bc); h = M('ADD', M('MULTIPLY', M('SUBTRACT', 1., f), 1.), M('MULTIPLY', fine, .10))
    else:
        c = nb.vscale(c, lum(nb, 'concrete', nb.vscale(uv, .33)))
    # 汚れは少し茶色に寄せる
    c = nb.vmix(c, nb.vop('MULTIPLY', c, nb.rgb((.74, .66, .56))), d); nt.links.new(c, b.inputs['Base Color']); bump(nt, b, h, .008 if kind != 'panel' else .012, .55)
    # 角: 丸みの幅をむらにし、こすれて明るい所と煤けた所を作る
    bv = bevel(nb, M('ADD', .25, M('MULTIPLY', nb.noise(P, 5., 4., .65), 1.5))); dt = nb.node('ShaderNodeVectorMath', operation='DOT_PRODUCT'); nt.links.new(bv, dt.inputs[0]); nt.links.new(g.outputs['Normal'], dt.inputs[1]); ed = M('MULTIPLY', nb.sstep(M('SUBTRACT', 1., dt.outputs['Value']), .015, .16), nb.sstep(nb.noise(P, 3.1, 5., .7), .40, .62))
    c = nb.vscale(c, M('ADD', 1., M('MULTIPLY', ed, .32 if metal < .4 else .16))); nt.links.new(c, b.inputs['Base Color'])
    nt.links.new(M('ADD', rough - .1, M('MULTIPLY', fine, .22)), b.inputs['Roughness']); nt.links.new(b.outputs[0], out.inputs[0]); MATS[name] = m; return m


OPEN = {}


def glass(name, W=3., H=3.6, tint=(.75, .82, .82), refl=.10, lit=.45, temp=(3300, 5200), E=1.1, depth=5., shop=False, blind=.4, day=.05, see=False):
    """窓。UV の整数部=窓の番号、小数部=窓の中の位置。奥の部屋(天井灯・壁・家具)を視線に合わせて描き、手前にガラスの映り込みを重ねる"""
    if see: name = 'open_' + name                                             # 奥に本物の部屋がある、向こうが透けるガラス
    if 'glass_' + name in MATS: return MATS['glass_' + name]
    if not see: OPEN['rg_' + name] = lambda: glass(name, W, H, tint, refl, 1., temp, E, depth, False, 0. if shop else blind * .5, day, True)
    m, nt, out = bk.new_material('rg_' + name); nb = bk.NB(nt); M = nb.m; u, v = nb.uv(); cu, cv = M('FLOOR', u), M('FLOOR', v); fu, fv = M('FRACT', u), M('FRACT', v)
    r1, r2, r3, r4 = (nb.white(cu, cv, s) for s in (3.7, 9.1, 17.3, 29.9)); g = nb.node('ShaderNodeNewGeometry'); ix, iy, iz = nb.sep(g.outputs['Incoming']); nx, ny, _ = nb.sep(g.outputs['True Normal'])
    dx = M('ADD', M('SUBTRACT', M('MULTIPLY', ny, ix), M('MULTIPLY', nx, iy)), 1e-4); dy = M('SUBTRACT', 1e-4, iz); dz = M('MAXIMUM', M('ADD', M('MULTIPLY', nx, ix), M('MULTIPLY', ny, iy)), .02)
    tx = M('DIVIDE', M('MULTIPLY', M('SUBTRACT', M('GREATER_THAN', dx, 0.), fu), W), dx); ty = M('DIVIDE', M('MULTIPLY', M('SUBTRACT', M('GREATER_THAN', dy, 0.), fv), H), dy); tz = M('DIVIDE', depth, dz)
    t = M('MINIMUM', M('MINIMUM', tx, ty), tz); hx = M('ADD', M('MULTIPLY', fu, W), M('MULTIPLY', dx, t)); hy = M('ADD', M('MULTIPLY', fv, H), M('MULTIPLY', dy, t)); hz = M('MULTIPLY', dz, t)
    isy = M('LESS_THAN', ty, M('MINIMUM', tx, tz)); up = M('GREATER_THAN', dy, 0.); ceil = M('MULTIPLY', isy, up); floor = M('MULTIPLY', isy, M('SUBTRACT', 1., up)); wl = M('SUBTRACT', 1., isy)
    lamp = M('MULTIPLY', ceil, M('MULTIPLY', M('LESS_THAN', M('FRACT', M('DIVIDE', M('ADD', hz, r3), 1.7)), .17), M('LESS_THAN', M('FRACT', M('DIVIDE', hx, 1.5)), .75)))
    so = nb.vec(M('ADD', hx, M('MULTIPLY', cu, 7.3)), M('ADD', hy, M('MULTIPLY', cv, 5.1)), M('ADD', hz, M('MULTIPLY', r2, 40.)))
    if shop:                                                                  # 棚と商品
        a, b_, c_ = nb.sep(nb.vop('MULTIPLY', so, nb.rgb((6.5, 2.4, 6.5)))); pn = nb.node('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); nt.links.new(nb.vec(M('FLOOR', a), M('FLOOR', b_), M('FLOOR', c_)), pn.inputs['Vector']); sh_ = nb.white(M('FLOOR', M('DIVIDE', cu, 3.)), cv, 51.); goods = nb.vscale(nb.vmix(pn.outputs['Color'], nb.vmix(nb.rgb((.42, .38, .33)), nb.rgb((.12, .12, .13)), sh_), .92), M('MULTIPLY', M('GREATER_THAN', M('FRACT', b_), .16), M('ADD', .25, M('MULTIPLY', nb.noise(so, 5., 4.), 1.3)))); wallc = nb.vmix(goods, nb.vmix(nb.rgb((.70, .68, .64)), nb.rgb((.34, .24, .16)), nb.white(M('FLOOR', M('DIVIDE', cu, 3.)), cv, 77.)), M('GREATER_THAN', hy, M('ADD', 1.2, M('MULTIPLY', sh_, 1.4))))
    else:
        dark = M('MULTIPLY', M('LESS_THAN', hy, M('ADD', .7, M('MULTIPLY', nb.noise(so, 1.6, 2.), 1.4))), .72); wallc = nb.vscale(nb.vmix(nb.rgb((.72, .70, .66)), nb.rgb((.58, .47, .36)), r4), M('SUBTRACT', 1., dark))
    room = nb.vop('ADD', nb.vop('ADD', nb.vscale(wallc, M('MULTIPLY', wl, .75)), nb.vscale(nb.rgb((.80, .80, .78)), M('MULTIPLY', ceil, .75))), nb.vscale(nb.rgb((.24, .20, .17)), floor)); room = nb.vscale(room, M('DIVIDE', 1., M('ADD', 1., M('MULTIPLY', hz, .16))))
    on = M('LESS_THAN', r1, lit); lamp_k = nb.vscale(nb.blackbody(M('ADD', float(temp[0]), M('MULTIPLY', r2, float(temp[1] - temp[0])))), 1.)
    e = E * (1. if NIGHT else .45); s = M('ADD', M('MULTIPLY', on, M('MULTIPLY', M('ADD', .45, M('MULTIPLY', r3, .9)), e)), .010 if NIGHT else day)
    inner = nb.vop('MULTIPLY', nb.vscale(nb.vop('ADD', room, nb.vscale(nb.rgb((1., 1., 1.)), M('MULTIPLY', lamp, M('MULTIPLY', on, 3.5)))), s), nb.vmix(nb.rgb((1., 1., 1.)), lamp_k, on))
    em = nb.node('ShaderNodeEmission'); nt.links.new(nb.vop('MULTIPLY', inner, nb.rgb(tint)), em.inputs[0])
    bl = bk.principled(nt, Roughness=.8); bc = nb.vscale(nb.vmix(nb.rgb((.70, .69, .65)), nb.rgb((.46, .48, .50)), r4), M('ADD', .82, M('MULTIPLY', M('GREATER_THAN', M('FRACT', M('MULTIPLY', fv, 26.)), .25), .18))); nt.links.new(nb.vscale(bc, .55), bl.inputs['Base Color']); nt.links.new(nb.vop('MULTIPLY', bc, lamp_k), bl.inputs['Emission Color']); nt.links.new(M('MULTIPLY', on, .32 * e), bl.inputs['Emission Strength'])
    mb = nb.node('ShaderNodeMixShader'); nt.links.new(M('MULTIPLY', M('LESS_THAN', r4, blind), M('GREATER_THAN', fv, M('SUBTRACT', 1., M('MULTIPLY', M('ADD', .15, r2), .8)))), mb.inputs[0]); nt.links.new(em.outputs[0], mb.inputs[1]); nt.links.new(bl.outputs[0], mb.inputs[2])
    if see: tr = nb.node('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value = (*[c ** .5 for c in tint], 1); nt.links.new(tr.outputs[0], mb.inputs[1]); nt.links.remove(bl.inputs['Emission Strength'].links[0]); bl.inputs['Emission Strength'].default_value = .05 if NIGHT else 0.
    # 1枚ずつわずかに傾いたガラスの映り込み
    gl = nb.node('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = .025; gl.inputs['Color'].default_value = (*[.55 + .45 * c for c in tint], 1)
    tilt = nb.vop('SUBTRACT', nb.vec(r1, r2, r3), nb.rgb((.5, .5, .5))); wav = nb.node('ShaderNodeTexNoise'); wav.inputs['Scale'].default_value = .55; nt.links.new(g.outputs['Position'], wav.inputs['Vector']); w2 = nb.vop('SUBTRACT', wav.outputs['Color'], nb.rgb((.5, .5, .5)))
    nrm = nb.node('ShaderNodeVectorMath', operation='NORMALIZE'); nt.links.new(nb.vop('ADD', g.outputs['Normal'], nb.vop('ADD', nb.vscale(tilt, .0045), nb.vscale(w2, .014))), nrm.inputs[0]); nt.links.new(nrm.outputs[0], gl.inputs['Normal'])
    fr = nb.node('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.52; mx = nb.node('ShaderNodeMixShader'); nt.links.new(M('MINIMUM', M('ADD', refl, M('MULTIPLY', fr.outputs[0], 1.25)), 1.), mx.inputs[0]); nt.links.new(mb.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])
    if not shop: m.cycles.emission_sampling = 'NONE'
    MATS['glass_' + name] = m; return m


def bevel(nb, k=None):
    """角を丸めた法線。遠いほど丸みを広げ、画素より細い角がぎざつかないようにする"""
    M = nb.m; cd = nb.node('ShaderNodeCameraData'); r = M('MINIMUM', M('MAXIMUM', M('MULTIPLY', cd.outputs['View Distance'], .0007), .022), .13); n = nb.node('ShaderNodeBevel'); n.samples = 4; nb.nt.links.new(r if k is None else M('MULTIPLY', r, k), n.inputs['Radius']); return n.outputs[0]


def soften():
    """残りの全材質(街ビルダーの建物・柱・箱・車止めなど)の角も丸める。ガラス・布・葉・路面・看板は除く"""
    n = 0
    for m in bpy.data.materials:
        nt = m.node_tree
        if nt is None or m.name.startswith(('rg_', 'in_', 'cl_', 'gr_', 'pt_', 'real_leaf', 'far', 'sb_sign', 'sb_screen', 'sb_txt', 'sb_farground')): continue
        t = [q for q in nt.nodes if q.type in ('BSDF_PRINCIPLED', 'BUMP') and not q.inputs['Normal'].links]
        if any(q.type == 'TEX_IMAGE' for q in nt.nodes) and not m.name.startswith('rw_') or not t: continue
        o = bevel(bk.NB(nt)); [nt.links.new(o, q.inputs['Normal']) for q in t]; n += 1
    print('SHIBUYA 角を丸めた材質', n, flush=True)


def ground(name, file, col, scale=.28, rough=.85, tiles=None, patch=0.):
    """舗装。file=実写の路面、tiles=(幅,奥行,目地) でブロック敷き。座標は m"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('gr_' + name); nb = bk.NB(nt); M = nb.m; g = nb.node('ShaderNodeNewGeometry'); P = g.outputs['Position']; x, y, _ = nb.sep(P); b = bk.principled(nt)
    L_ = lum(nb, file, nb.vscale(P, scale)); big, mid = nb.noise(P, .07, 5.), nb.noise(P, .9, 5.); spot = nb.sstep(nb.noise(P, 2.3, 2.), .70, .74)
    k = M('MULTIPLY', M('ADD', .45, M('MULTIPLY', L_, .55)), M('ADD', .62, M('MULTIPLY', M('ADD', big, mid), .38))); c = nb.vscale(nb.rgb(col), M('SUBTRACT', k, M('MULTIPLY', spot, .16))); h = L_
    if patch:                                                                 # 掘り返して埋めた跡(四角い色違い)とひび
        a, c_ = M('FLOOR', M('DIVIDE', M('ADD', x, M('MULTIPLY', y, .3)), 3.7)), M('FLOOR', M('DIVIDE', M('SUBTRACT', y, M('MULTIPLY', x, .3)), 9.)); c = nb.vscale(c, M('SUBTRACT', 1., M('MULTIPLY', M('GREATER_THAN', nb.white(a, c_, 1.), .80), patch)))
        vo = nb.node('ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE'); vo.inputs['Scale'].default_value = .22; nt.links.new(nb.vop('ADD', P, nb.vscale(nb.vec(mid, big, 0.), 1.6)), vo.inputs['Vector']); c = nb.vscale(c, M('SUBTRACT', 1., M('MULTIPLY', M('LESS_THAN', vo.outputs['Distance'], .0045), .5)))
    if tiles:
        f, bc = brick(nb, P, *tiles); c = nb.vop('MULTIPLY', c, bc); h = M('ADD', M('MULTIPLY', M('SUBTRACT', 1., f), 1.), M('MULTIPLY', h, .4))
    nt.links.new(c, b.inputs['Base Color']); nt.links.new(M('SUBTRACT', rough, M('MULTIPLY', nb.sstep(big, .45, .68), .30 if NIGHT else .12)), b.inputs['Roughness']); bump(nt, b, h, .008, .7); nt.links.new(b.outputs[0], out.inputs[0]); MATS[name] = m; return m


def paint(name, col=(.78, .78, .75), wear=.52):
    """すり減った路面標示"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('pt_' + name); nb = bk.NB(nt); M = nb.m; g = nb.node('ShaderNodeNewGeometry'); P = g.outputs['Position']; b = bk.principled(nt, Roughness=.68); tr = nb.node('ShaderNodeBsdfTransparent'); mx = nb.node('ShaderNodeMixShader')
    n = M('ADD', M('MULTIPLY', nb.noise(P, 14., 6., .7), .6), M('MULTIPLY', nb.noise(P, .8, 3.), .4)); nt.links.new(nb.sstep(n, wear + .04, wear + .10), mx.inputs[0]); nt.links.new(nb.vscale(nb.rgb(col), M('ADD', .62, M('MULTIPLY', nb.noise(P, 1.7, 5.), .6))), b.inputs['Base Color']); nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0]); MATS[name] = m; return m


def roofmat(name, col):
    """屋上: 防水層の色むら・水たまりの跡・継ぎ目"""
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('rf_' + name); nb = bk.NB(nt); M = nb.m; g = nb.node('ShaderNodeNewGeometry'); P = g.outputs['Position']; b = bk.principled(nt, Roughness=.9); a, s = nb.noise(P, .22, 6., .65), nb.noise(P, 1.6, 6., .7); f, _ = brick(nb, P, 6., 1.05, .02, 0.)
    k = M('MULTIPLY', M('ADD', .45, M('ADD', M('MULTIPLY', a, .75), M('MULTIPLY', s, .35))), M('SUBTRACT', 1., M('MULTIPLY', f, .28))); c = nb.vscale(nb.rgb(col), k); c = nb.vmix(c, nb.rgb((.12, .10, .07)), M('MULTIPLY', nb.sstep(a, .56, .70), .45)); nt.links.new(c, b.inputs['Base Color']); bump(nt, b, s, .01, .4); nt.links.new(b.outputs[0], out.inputs[0]); MATS[name] = m; return m


def haze(night):
    """全材質の出口に、カメラからの距離で強まるかすみを足す"""
    D = 4500. if night else 5200.; col = (.050, .040, .050) if night else (.60, .67, .76)
    for m in bpy.data.materials:
        nt = m.node_tree
        if nt is None or m.name.startswith('rg_open_'): continue             # 透けるガラスは奥の部屋の側でかすむ
        o = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
        if o is None or not o.inputs[0].links: continue
        nb = bk.NB(nt); M = nb.m; src = o.inputs[0].links[0].from_socket; cd = nb.node('ShaderNodeCameraData'); lp = nb.node('ShaderNodeLightPath'); em = nb.node('ShaderNodeEmission'); em.inputs[0].default_value = (*col, 1); mx = nb.node('ShaderNodeMixShader')
        f = M('SUBTRACT', 1., M('EXPONENT', M('DIVIDE', cd.outputs['View Distance'], -D))); nt.links.new(M('MULTIPLY', f, lp.outputs['Is Camera Ray']), mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0])


def farmat(i):
    """遠くの建物の壁(窓は模様)"""
    k = 'far%d' % i
    if k in MATS: return MATS[k]
    m, nt, out = bk.new_material(k); nb = bk.NB(nt); M = nb.m; u, v = nb.uv(); cu, cv = M('FLOOR', M('DIVIDE', u, 2.7)), M('FLOOR', M('DIVIDE', v, 3.3)); fu, fv = M('FRACT', M('DIVIDE', u, 2.7)), M('FRACT', M('DIVIDE', v, 3.3)); b = bk.principled(nt, Roughness=.7)
    w = M('MULTIPLY', M('MULTIPLY', M('GREATER_THAN', fu, .2), M('LESS_THAN', fu, .8)), M('MULTIPLY', M('GREATER_THAN', fv, .3), M('LESS_THAN', fv, .78))); r = nb.white(cu, cv, 2.); nt.links.new(nb.vmix(nb.rgb([(.55, .54, .50), (.40, .39, .37), (.46, .38, .29), (.62, .62, .60), (.26, .17, .13)][i]), nb.rgb((.05, .06, .07)), w), b.inputs['Base Color'])
    if NIGHT: nt.links.new(nb.blackbody(M('ADD', 2900., M('MULTIPLY', nb.white(cu, cv, 5.), 2600.))), b.inputs['Emission Color']); nt.links.new(M('MULTIPLY', w, M('MULTIPLY', M('LESS_THAN', r, .30), .8)), b.inputs['Emission Strength'])
    m.cycles.emission_sampling = 'NONE'; nt.links.new(b.outputs[0], out.inputs[0]); MATS[k] = m; return m


# ---------------------------------------------------------------- 窓を1つずつ凹ませた外壁
def cell(bw, fh, win, d, cham=0., sill=.0, bars=(1, 0), extra=None):
    """1スパン・1階の形 -> [(種類, 4点の(横, 縦, 外向き))]。種類 w=壁, f=枠, g=ガラス"""
    a, b, c, e = win[0] * bw, win[1] * bw, win[2] * fh, win[3] * fh; Q = []; F = lambda k, *p: Q.append((k, p)); r = lambda k, x0, x1, y0, y1, z: F(k, (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))
    E = .025 if d > .04 else 0.; A, B_, C_, D_ = a - (E if a > E else 0), b + (E if b < bw - E else 0), c - (E if c > E else 0), e + (E if e < fh - E else 0)      # 開口の縁を落とす幅
    if A > .001: r('w', 0, A, 0, fh, 0)
    if B_ < bw - .001: r('w', B_, bw, 0, fh, 0)
    if C_ > .001: r('w', A, B_, 0, C_, 0)
    if D_ < fh - .001: r('w', A, B_, D_, fh, 0)

    def loop(a, b, c, e): return [(a + cham, c), (b - cham, c), (b, c + cham), (b, e - cham), (b - cham, e), (a + cham, e), (a, e - cham), (a, c + cham)] if cham else [(a, c), (b, c), (b, e), (a, e)]
    if cham:                                                                  # 角を落とした窓(西武のプレキャスト)
        for (x, y), sx, sy in zip([(A, C_), (B_, C_), (B_, D_), (A, D_)], (1, -1, -1, 1), (1, 1, -1, -1)):
            tri = [(x, y, 0), (x + sx * cham, y, 0), (x, y + sy * cham, 0)]; tri = tri if sx * sy > 0 else tri[::-1]; F('w', *tri, tri[-1])
    k = 'w' if d > .22 else 'f'; P, O = loop(a, b, c, e), loop(A, B_, C_, D_)
    for p, p2, q, q2 in zip(P, P[1:] + P[:1], O, O[1:] + O[:1]):
        if E: F('w', (*q, 0), (*q2, 0), (*p2, -E), (*p, -E))
        F(k, (*p, -E), (*p2, -E), (*p2, -d), (*p, -d))
    r('g', a, b, c, e, -d); fw = .045
    for i in range(1, bars[0] + 1):
        x = a + (b - a) * i / (bars[0] + 1); r('f', x - fw / 2, x + fw / 2, c, e, -d + .05); F('f', (x + fw / 2, c, -d + .05), (x + fw / 2, c, -d), (x + fw / 2, e, -d), (x + fw / 2, e, -d + .05)); F('f', (x - fw / 2, c, -d), (x - fw / 2, c, -d + .05), (x - fw / 2, e, -d + .05), (x - fw / 2, e, -d))
    for i in range(1, bars[1] + 1): y = c + (e - c) * i / (bars[1] + 1); r('f', a, b, y - fw / 2, y + fw / 2, -d + .052)
    if sill: r('f', a - .05, b + .05, c - .09, c, sill); F('f', (a - .05, c, sill), (b + .05, c, sill), (b + .05, c, -d), (a - .05, c, -d)); F('f', (a - .05, c - .09, 0), (b + .05, c - .09, 0), (b + .05, c - .09, sill), (a - .05, c - .09, sill))
    for k, x0, x1, y0, y1, z in extra or []: r(k, x0 * bw, x1 * bw, y0 * fh, y1 * fh, z); F(k, (x1 * bw, y0 * fh, z), (x1 * bw, y0 * fh, 0), (x1 * bw, y1 * fh, 0), (x1 * bw, y1 * fh, z)); F(k, (x0 * bw, y0 * fh, 0), (x0 * bw, y0 * fh, z), (x0 * bw, y1 * fh, z), (x0 * bw, y1 * fh, 0)); F(k, (x0 * bw, y1 * fh, z), (x1 * bw, y1 * fh, z), (x1 * bw, y1 * fh, 0), (x0 * bw, y1 * fh, 0)); F(k, (x0 * bw, y0 * fh, 0), (x1 * bw, y0 * fh, 0), (x1 * bw, y0 * fh, z), (x0 * bw, y0 * fh, z))
    return Q


def relief(a, b, z0, z1, st, seed=0):
    """壁 a→b(反時計回り)を、様式 st で作る"""
    a, b = np.array(a, float), np.array(b, float); L = math.dist(a, b)
    if L < 1e-4 or z1 - z0 < .5: return
    d = (b - a) / L; n = np.array([d[1], -d[0]]); M = dict(w=st['wall'], f=st['frame'], g=st['glass'], x=st.get('x') or st['frame']); rr = np.random.RandomState((seed * 7919 + int(abs(a[0] * 13 + a[1] * 7))) % 2 ** 31)

    def put(kind, Q, S0, T0, uvcell=None):
        q = np.array(Q, float); S = S0[:, None] + q[None, :, 0]; T = T0[:, None] + q[None, :, 1]; O = np.broadcast_to(q[None, :, 2], S.shape); V = np.stack([a[0] + d[0] * S + n[0] * O, a[1] + d[1] * S + n[1] * O, z0 + T], -1)
        quads(M[kind], V, np.stack([S, z0 + T], -1) if uvcell is None else uvcell(q))
    if L < 1.3 or st.get('blank'):
        put('w', [(0, 0, 0), (L, 0, 0), (L, z1 - z0, 0), (0, z1 - z0, 0)], np.zeros(1), np.zeros(1)); return
    nb_, nf = max(1, round(L / st['bay'])), max(1, round((z1 - z0) / st['floor'])); bw, fh = L / nb_, (z1 - z0) / nf; I, J = [x.ravel() for x in np.meshgrid(np.arange(nb_), np.arange(nf))]; has = rr.rand(len(I)) < st.get('p', 1.); off = rr.randint(0, 400, 2)
    if st.get('room') and has.any(): M['g'] = OPEN[st['glass'].name](); rooms.WALLS.append(dict(st['room'], a=a, d=d, n=n, L=L, z0=z0, nf=nf, fh=fh, rec=st['d']))
    c = cell(bw, fh, st['win'], st['d'], st.get('cham', 0.), st.get('sill', 0.), st.get('bars', (1, 0)), st.get('extra')); S0, T0 = I * bw, J * fh; w0, w1, h0, h1 = st['win'][0] * bw, st['win'][1] * bw, st['win'][2] * fh, st['win'][3] * fh
    for k, q in c:
        if k == 'g':
            Ii, Jj = I[has] + off[0], J[has] + off[1]; e = 1e-3
            put(k, q, S0[has], T0[has], lambda q: np.stack([Ii[:, None] + np.clip((q[None, :, 0] - w0) / (w1 - w0), e, 1 - e), Jj[:, None] + np.clip((q[None, :, 1] - h0) / (h1 - h0), e, 1 - e)], -1))
        elif has.any(): put(k, q, S0[has], T0[has])
    if (~has).any(): put('w', [(0, 0, 0), (bw, 0, 0), (bw, fh, 0), (0, fh, 0)], S0[~has], T0[~has])
    if st.get('fin'):                                                         # 不規則に並ぶ縦のひれ(スクランブルスクエアなど)
        s = rr.rand(len(I)) < st['fin']; w = .16; o = .22
        for q in ([(0, 0, o), (w, 0, o), (w, fh, o), (0, fh, o)], [(w, 0, o), (w, 0, 0), (w, fh, 0), (w, fh, o)], [(0, 0, 0), (0, 0, o), (0, fh, o), (0, fh, 0)]): put('x', q, S0[s], T0[s])


# ---------------------------------------------------------------- 人
def loft(bm, mi, rings, n=10, cap=True):
    """rings=[(中心, 半径x, 半径y)] を筒でつなぐ"""
    L = [[bm.verts.new((c[0] + rx * math.cos(i / n * math.tau), c[1] + ry * math.sin(i / n * math.tau), c[2])) for i in range(n)] for c, rx, ry in rings]
    up = rings[-1][0][2] > rings[0][0][2]
    for A, B_ in zip(L, L[1:]):
        for i in range(n):
            q = (A[i], A[(i + 1) % n], B_[(i + 1) % n], B_[i]); f = bm.faces.new(q if up else q[::-1]); f.material_index = mi; f.smooth = True
    if cap:
        for r, fl in ((L[0], up), (L[-1], not up)):
            f = bm.faces.new(r[::-1] if fl else r); f.material_index = mi; f.smooth = True


def cloth(name, col, rough=.88, pat=0):
    if name in MATS: return MATS[name]
    m, nt, out = bk.new_material('cl_' + name); nb = bk.NB(nt); tc = nb.node('ShaderNodeTexCoord'); o = tc.outputs['Object']; oi = nb.node('ShaderNodeObjectInfo'); fold = nb.noise(nb.vop('MULTIPLY', o, nb.rgb((9., 9., 3.5))), 1., 4.); b = bk.principled(nt, Roughness=rough)
    k = nb.m('MULTIPLY', nb.m('ADD', .60, nb.m('MULTIPLY', fold, .8)), nb.m('ADD', .65, nb.m('MULTIPLY', oi.outputs['Random'], .7))); nt.links.new(nb.vscale(nb.rgb(col), k), b.inputs['Base Color']); bump(nt, b, fold, .035, .8); nt.links.new(b.outputs[0], out.inputs[0]); MATS[name] = m; return m


COATS = [(.02, .02, .022), (.03, .03, .034), (.045, .042, .04), (.02, .025, .04), (.025, .025, .028), (.018, .022, .040), (.30, .22, .14), (.52, .47, .39), (.10, .10, .105), (.04, .06, .045), (.12, .035, .035), (.42, .40, .37), (.05, .08, .16), (.14, .09, .06)]


def people(n=28, seed=4):
    """服を着た人 n 通り(歩く・立つ・スマホを見る / コート・短い上着・スカート / リュック・手提げ)。足元 z=0、前=+Y"""
    out = []; sk = cloth('skin', (.50, .33, .24), .55); sh = cloth('shoe', (.02, .018, .017), .45)
    for i in range(n):
        r = random.Random(seed * 100 + i); bm = bmesh.new(); fem = i % 2; pose = ('walk', 'walk', 'stand', 'phone')[i % 4]; ci = r.randrange(len(COATS)); long = r.random() < .45; skirt = fem and r.random() < .4
        ms = [cloth('coat%d' % ci, COATS[ci]), cloth('leg%d' % (i % 5), [(.02, .02, .024), (.05, .07, .12), (.13, .11, .09), (.03, .03, .035), (.28, .25, .20)][i % 5]), sk, cloth('hair%d' % (i % 3), [(.012, .009, .008), (.035, .02, .012), (.028, .017, .011)][i % 3], .42), sh, cloth('bag%d' % (i % 4), [(.03, .03, .03), (.16, .08, .04), (.45, .42, .37), (.04, .07, .06)][i % 4], .6), cloth('scarf%d' % (i % 3), [(.30, .28, .26), (.25, .04, .04), (.05, .06, .09)][i % 3])]
        w = .93 if fem else 1.; st = r.uniform(.17, .30) if pose == 'walk' else .03; lean = .03 if pose == 'walk' else 0.
        for sx in (-1, 1):                                                    # 脚・靴
            f = sx * st; x = sx * .088 * w; knee = (x, f * .55 + (.05 if f < 0 or pose == 'walk' else .01), .47); ank = (x, f, .10 if f >= 0 or pose != 'walk' else .15); lr = .8 if skirt else 1.
            loft(bm, 2 if skirt else 1, [(ank, .043 * lr, .048 * lr), ((x, (f + knee[1]) / 2 - .015, .29), .058 * lr, .064 * lr), (knee, .060 * lr, .066 * lr), ((x, knee[1] * .5, .66), .080, .088), ((x * .95, 0, .90), .096 * w, .115)], 9)
            loft(bm, 4, [((x, f + .05, .0 if f >= 0 or pose != 'walk' else .05), .046, .135), ((x, f + .045, ank[2] - .035), .045, .125), ((x, f - .005, ank[2] + .03), .042, .055)], 9)
        hem = .42 if skirt else (.50 if long else .80); hr = .22 if skirt else (.215 if long else .185)
        T = [((0, 0, hem), hr * w, hr * .72)] + ([((0, 0, .78), .185 * w, .140)] if hem < .7 else []) + [((0, lean * .2, .95), .172 * w, .128), ((0, lean * .5, 1.10), .158 * w, .118), ((0, lean, 1.27), .188 * w, .124), ((0, lean, 1.37), .186 * w, .108), ((0, lean, 1.415), .135 * w, .085), ((0, lean, 1.45), .070, .068)]
        loft(bm, 0, T, 14); loft(bm, 2, [((0, lean, 1.40), .048, .052), ((0, lean + .01, 1.52), .047, .055)], 8)
        if r.random() < .4: loft(bm, 6, [((0, lean, 1.40), .085, .085), ((0, lean + .005, 1.44), .10, .10), ((0, lean + .005, 1.485), .083, .085)], 10)
        hy = lean + .02; hz = 1.615; E = lambda mi, c, a, b_, h, k=7, n_=12: loft(bm, mi, [((c[0], c[1], c[2] - h * math.cos(j / k * math.pi)), max(a * math.sin(j / k * math.pi), .003), max(b_ * math.sin(j / k * math.pi), .003)) for j in range(k + 1)], n_, False)
        E(2, (0, hy, hz), .076, .094, .118); E(2, (0, hy + .092, hz - .015), .012, .018, .025, 4, 6)
        for sx in (-1, 1): E(4, (sx * .030, hy + .088, hz + .012), .010, .008, .007, 4, 6)
        E(3, (0, hy - .026, hz + .018), .088, .098, .117)                     # 髪(地)
        for sx in (-1, 1): E(2, (sx * .079, hy - .002, hz - .012), .010, .018, .030, 4, 6)                  # 耳
        for _ in range(330):                                                  # 毛束: つむじから頭の丸みに沿って流す
            t = r.uniform(-math.pi, math.pi); front = max(0., math.sin(t)); p0 = r.uniform(.05, 1.0); p1 = min(p0 + r.uniform(.5, 1.0), 1.12 if front > .45 else 1.9 if not fem else 2.0); tw = r.uniform(-.25, .25); wd = r.uniform(.006, .013); lift = r.uniform(1.0, 1.07); row = []
            for j in range(4):
                p = p0 + (p1 - p0) * j / 3; q = t + tw * j / 3; h = lift + .035 * math.sin(j / 3 * math.pi); c = np.array((.090 * math.sin(p) * math.cos(q) * h, hy - .026 + .100 * math.sin(p) * math.sin(q) * h, hz + .018 + .119 * math.cos(p) * h)); e = np.array((-math.sin(q), math.cos(q), 0.)) * wd * (1, 1, .8, .15)[j]; row.append((bm.verts.new(c - e), bm.verts.new(c + e)))
            for (a, b_), (c, d_) in zip(row, row[1:]): f_ = bm.faces.new((a, c, d_, b_)); f_.material_index = 3; f_.smooth = True
        if fem: loft(bm, 3, [((0, hy - .055, r.choice((1.30, 1.42, 1.48))), .070, .038), ((0, hy - .050, 1.56), .088, .062), ((0, hy - .035, 1.64), .087, .075)], 10)
        for sx in (-1, 1):                                                    # 腕・手
            S = np.array((sx * .180 * w, lean, 1.355)); a = -sx * st * .75
            if pose == 'phone' and sx > 0: El, H = np.array((.215 * w, .06, 1.10)), np.array((.07, .27, 1.20))
            else: El, H = np.array((sx * .235 * w, a * .45 - .02, 1.09)), np.array((sx * .235 * w, a + .05, .845))
            q = [S, (S + El) / 2, El, (El + H) / 2, H]; rad = (.066, .058, .050, .045, .038)
            if H[2] > El[2]:                                                  # 曲げた前腕は水平方向に太らせて別の筒に
                loft(bm, 0, [(tuple(p), x_, x_) for p, x_ in zip((S, (S + El) / 2, El), rad)][::-1], 8); loft(bm, 0, [(tuple(El - (0, 0, .03)), .05, .05), (tuple((El + H) / 2), .055, .075), (tuple(H), .035, .05)], 8)
            else: loft(bm, 0, [(tuple(p), x_, x_ * 1.05) for p, x_ in zip(q, rad)][::-1], 8)
            E(2, H - (0, -.01, .045), .030, .040, .062, 5, 7)
        if pose == 'phone': loft(bm, 4, [((.07, .30, 1.20), .037, .006), ((.07, .335, 1.34), .037, .006)], 4)
        if i % 5 == 0: loft(bm, 5, [((0, -.19, .98), .13, .075), ((0, -.20, 1.12), .15, .095), ((0, -.18, 1.32), .13, .07), ((0, -.16, 1.40), .07, .035)], 10)
        if i % 5 in (1, 3): x = .265 * w; loft(bm, 5, [((x, .06, .50), .045, .15), ((x, .06, .74), .03, .14)], 8); loft(bm, 5, [((x, .06, .74), .007, .06), ((x, .06, .84), .007, .03)], 5)
        me = bpy.data.meshes.new('person%d' % i); bm.normal_update(); bm.to_mesh(me); bm.free(); [me.materials.append(m) for m in ms]; out.append(me)
    return out


# ---------------------------------------------------------------- 木
def leaf_material(cx):
    m, nt, out = bk.new_material('real_leaf'); nb = bk.NB(nt); oi = nb.node('ShaderNodeObjectInfo'); g = nb.node('ShaderNodeNewGeometry'); r = oi.outputs['Random']; k = nb.m('ADD', .5, nb.m('MULTIPLY', g.outputs['Random Per Island'], 1.)); col = nb.vscale(nb.vmix(nb.vmix(nb.rgb((.085, .15, .035)), nb.rgb((.20, .19, .045)), r), nb.rgb((.34, .12, .03)), nb.sstep(r, .72, .95)), k)
    b = bk.principled(nt, Roughness=.55); t = nb.node('ShaderNodeBsdfTranslucent'); mx = nb.node('ShaderNodeMixShader'); mx.inputs[0].default_value = .35; nt.links.new(col, b.inputs['Base Color']); nt.links.new(col, t.inputs[0]); nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(t.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0]); return cx.reg(m)


def tree_protos(mat_leaf, mat_trunk):
    """高さ1の木(幹・枝・葉の1枚ずつ)"""
    bark = wall('bark', (.13, .10, .075), 'conc', .9); out = []
    for k in range(4):
        r = random.Random(k * 17 + 3); bm = bmesh.new(); tips = []

        def branch(p, d, L, rad, lv):
            q = p; ring = [(tuple(p), rad, rad)]
            for s in range(4): d = (d + Vector((r.gauss(0, .13), r.gauss(0, .13), .10))).normalized(); q = q + d * L / 4; ring.append((tuple(q), rad * (1 - .15 * (s + 1)), rad * (1 - .15 * (s + 1)))); (tips.append(q.copy()) if lv >= 2 else None)
            loft(bm, 1, ring, 6 if lv else 9, False)
            if lv < 3:
                for j in range(4 if lv else 5): a = r.random() * math.tau; e = r.uniform(.5, 1.1); branch(q, Vector((math.cos(a) * math.sin(e), math.sin(a) * math.sin(e), math.cos(e))), L * r.uniform(.55, .75), rad * .5, lv + 1)
        branch(Vector((0, 0, 0)), Vector((0, 0, 1)), .34, .020, 0); T = [t for t in tips]
        for _ in range(11000):
            c = r.choice(T) + Vector((r.gauss(0, .028), r.gauss(0, .028), r.gauss(0, .024))); u = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, .6))).normalized(); w = u.orthogonal().normalized(); s = r.uniform(.009, .015); f = bm.faces.new([bm.verts.new(c + x) for x in (-u * s, w * s * .6, u * s, -w * s * .6)]); f.material_index = 0
        me = bpy.data.meshes.new('real_tree%d' % k); bm.to_mesh(me); bm.free(); me.materials.append(mat_leaf); me.materials.append(bark); out.append((me, max(v.co.z for v in me.vertices)))
    return out
