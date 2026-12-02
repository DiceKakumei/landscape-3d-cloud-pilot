# 足首(z=0.125)から下を切り離し、足と足指を「ひと続きの四角形ケージ」で作り直す(手と同じ方式)。
# 足: 参照の側面輪郭(foot_contour.json)の弦で輪を置く。つけ根の輪は上12列+下12列にし、指ごとに 3列(親指は4列)を使って、そのまま指の筒につなぐ。
# 指の骨(big1.L 等)は foot_toes.py が作る。ここでは頂点グループ名だけ付ける。右足は x を反転。
import bpy, bmesh, math, json, os
from mathutils import Vector
os.makedirs("out", exist_ok=True)
sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]; body = bpy.data.objects["BD_body"]
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def gs(a, b): return math.exp(-(a * a + b * b))
ZCUT = 0.125; NR = 24; YB = -0.077; ZS = 0.0035
WF = json.load(open("scripts/foot_widthfix.json"))
def wfix(y):
    if y <= WF[0][0] or y >= WF[-1][0]: return 0.0, 0.0
    for (y0, o0, i0), (y1, o1, i1) in zip(WF[:-1], WF[1:]):
        if y0 <= y <= y1: f = (y - y0) / max(y1 - y0, 1e-9); return o0 + (o1 - o0) * f, i0 + (i1 - i0) * f
    return 0.0, 0.0
CT = json.load(open("scripts/foot_contour.json")); TW = json.load(open("scripts/foot_topw.json"))
# 指: 名前, 中心x, y のずれ, 開き角(度), 半幅, 半高, 長さ, 節の境(比), 列数
TOES = [("big", 0.0277, 0.005, -1, 0.01288, 0.01305, 0.040, (0.0, 0.52, 1.0), 4),
        ("t2", 0.0493, 0.005, 0, 0.00743, 0.01089, 0.039, (0.0, 0.38, 0.68, 1.0), 3),
        ("t3", 0.0632, 0.008, 0, 0.00564, 0.00981, 0.034, (0.0, 0.38, 0.68, 1.0), 3),
        ("t4", 0.0755, 0.011, 1, 0.00583, 0.00882, 0.029, (0.0, 0.38, 0.68, 1.0), 3),
        ("t5", 0.0880, 0.015, 2, 0.00583, 0.00810, 0.023, (0.0, 0.38, 0.68, 1.0), 3)]
TOES_NEW = TOES
TMPL = {3: ([-1, 0, 1], [0.78, 1.0, 0.78]), 4: ([-1, -0.38, 0.38, 1], [0.74, 1.0, 1.0, 0.74])}
TTS = [0.10, 0.27, 0.38, 0.46, 0.60, 0.68, 0.76, 0.84, 0.90, 0.95, 0.98, 1.0]
def bump(t, c, w): return math.exp(-((t - c) / w) ** 2)
def tprof(t, big):                                             # 指の太さの倍率: 第2関節で太く、関節の先でくびれ、指腹でふくらむ
    return 1.0 + (0.025 if big else 0.02) * bump(t, 0.45, 0.16) - 0.012 * bump(t, 0.62, 0.10) + 0.035 * bump(t, 0.80, 0.18)
def bname(t, k, s): return f"{t}{k+1}.{s}"
def arcpts(pts):
    d = [0.0]
    for p, q in zip(pts[:-1], pts[1:]): d.append(d[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    return pts, [x / d[-1] for x in d]
def at(curve, t):
    pts, d = curve
    for i in range(len(d) - 1):
        if d[i] <= t <= d[i + 1]:
            f = (t - d[i]) / max(d[i + 1] - d[i], 1e-9); return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f)
    return tuple(pts[-1])
CD, CP = arcpts(CT["D"]), arcpts(CT["P"])
def width_a(yc):
    w = None
    for (y0, w0), (y1, w1) in zip(TW[:-1], TW[1:]):
        if y1 <= yc <= y0: w = w0 + (w1 - w0) * (y0 - yc) / (y0 - y1); break
    if w is None: return 0.0275 + 0.004 * sm((yc - 0.04) / 0.05)
    return 0.0275 + 0.012 * max(0.0, min(1.15, (w - 134) / 60.0))
NRG = 16
_XT = [0.0277, 0.0493, 0.0632, 0.0755, 0.0880]; _ZT = [ZS + 2 * t_[5] for t_ in TOES]
def ztop(x):                                                   # 足指の甲の高さ(x ごと)。親指側が高く小指側へ低い
    if x <= _XT[0]: return _ZT[0]
    for i in range(4):
        if x <= _XT[i + 1]: f = (x - _XT[i]) / (_XT[i + 1] - _XT[i]); return _ZT[i] + (_ZT[i + 1] - _ZT[i]) * f
    return _ZT[4]
TS = [k / (NRG - 1) for k in range(NRG)]; TS[0] = 0.04; TS[NRG - 2] = 0.90
bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
old_n = len(bm.verts)
dead = [v for v in bm.verts if 0.005 < abs(v.co.x) < 0.2 and v.co.z < ZCUT]
bmesh.ops.delete(bm, geom=dead, context="VERTS"); bm.verts.ensure_lookup_table()
rings0 = {}
for sg in (1, -1):
    rings0[sg] = [v for v in bm.verts if v.co.x * sg > 0.005 and abs(v.co.x) < 0.2 and v.co.z < 0.16 and any(len(e.link_faces) == 1 for e in v.link_edges)]
info = {"deleted": len(dead), "ring0": {str(k): len(v) for k, v in rings0.items()}}
assert all(len(v) == NR for v in rings0.values()), info
# 皮膚をブーツの下で5mm縮める DISPLACE(under_boots)の重み: 脚の輪の値から、足首で0へ寄せる(段差をなくす。素足は参照どおりの大きさ)
gi = body.vertex_groups["under_boots"].index; dl = bm.verts.layers.deform.active
w0 = [v[dl].get(gi, 0.0) for sg_ in (1, -1) for v in rings0[sg_]]; ub = sum(w0) / len(w0); info["under_boots_ring0_avg"] = ub
newfaces = []; wts = {}
def grp(v, name, w): wts.setdefault(id(v), []).append((v, name, w))
def bridge(a, b):
    n = len(a)
    for i in range(n):
        j = (i + 1) % n; f = bm.faces.new((a[i], a[j], b[j], b[i])); f.smooth = True; newfaces.append(f)
for sg in (1, -1):
    S = "L" if sg > 0 else "R"
    r0 = rings0[sg]; cx = sum(v.co.x for v in r0) / NR; cy = sum(v.co.y for v in r0) / NR
    r0.sort(key=lambda v: math.atan2(v.co.y - cy, v.co.x - cx))
    phis = [math.atan2(v.co.y - cy, v.co.x - cx) for v in r0]
    thetas = [math.atan2(-math.sin(p), sg * math.cos(p)) for p in phis]
    best = max(range(NR), key=lambda s0: sum(math.sin(thetas[(s0 + k) % NR]) for k in range(12)))
    dors = [(best + k) % NR for k in range(12)]; plan = [(best + 12 + k) % NR for k in range(12)]
    def cols(run):
        xs_ = [abs(r0[i].co.x) for i in run]; return run if xs_[0] < xs_[-1] else run[::-1]   # 列0=内側(親指側)
    dors, plan = cols(dors), cols(plan)
    prev = r0; ring_last = None
    for ki, t in enumerate(TS):
        ring = [None] * NR; last = ki == NRG - 1
        if not last:
            D = at(CD, t); P = at(CP, t); wr = sm((t - 0.7) / 0.3); D = (D[0], D[1] + (0.0335 - D[1]) * wr); cyy = (D[0] + P[0]) / 2; czz = (D[1] + P[1]) / 2
            nv = Vector((0, D[0] - P[0], D[1] - P[1])); b = nv.length / 2; N = nv.normalized()
            cxx = 0.0535 + 0.004 * sm((0.06 - cyy) / 0.12); cxx += (0.0543 - cxx) * wr; a = width_a(cyy); a *= 1.0 - 0.06 * sm(t / 0.15) * sm((0.65 - t) / 0.3); a += (0.0403 - a) * wr; p = 2.3 if t < 0.8 else 2.6
            c = Vector((sg * cxx, cyy, czz)); X = Vector((sg, 0, 0))
            for i, th in enumerate(thetas):
                ct, st_ = math.cos(th), math.sin(th); e = 2.0 / (2.0 if (st_ < 0 and t < 0.6) else p)   # かかと・足裏は角張らせず楕円に
                P3 = c + X * (a * math.copysign(abs(ct) ** e, ct)) + N * (b * math.copysign(abs(st_) ** e, st_))
                wb = sm(t / 0.3)                                                # 足首側は脚の輪の形から滑らかに移る(つなぎ目の段をなくす)
                P3 = Vector((P3.x * wb + sg * abs(r0[i].co.x) * (1 - wb), P3.y * wb + r0[i].co.y * (1 - wb), P3.z))
                x, y, z = abs(P3.x), P3.y, P3.z; x0, y0, z0 = x, y, z
                z += (ztop(x) - 0.0335) * sm((t - 0.5) / 0.5) * max(0.0, st_)   # 指の付け根へ、甲を小指側ほど先から低くする(段差をなくす)
                if st_ < 0: z += 0.0075 * (-st_) * sm((y + 0.05) / 0.06) * sm((0.085 - y) / 0.06) * (0.12 + 0.88 * sm((0.068 - x) / 0.03)) * wb   # 内側縦アーチ(内側が高く外側は接地)
                if x0 < 0.0575: x -= 0.0050 * gs((y0 - 0.025) / 0.018, (z0 - 0.085) / 0.016)
                else: x += 0.0050 * gs((y0 - 0.035) / 0.018, (z0 - 0.062) / 0.015)
                do_, di_ = wfix(y); sd = (x - cxx) / max(a, 1e-6); x += do_ * max(0.0, sd) + di_ * max(0.0, -sd)
                v = bm.verts.new(Vector((sg * x, y, z))); ring[i] = v
                u = ki * 8.0 / (NRG - 1); wsh = sm((z0 - 0.075) / 0.06) if u < 4.0 else 0.0; wto = sm((u - 5.0) / 3.0) if u > 5.0 else 0.0
                grp(v, "under_boots", ub * (1 - wb)); grp(v, "shin." + S, wsh); grp(v, "foot." + S, (1 - wsh) * (1 - wto)); grp(v, "toe." + S, (1 - wsh) * wto)
        else:
            colx = []; hd = [[] for _ in range(12)]; hp = [[] for _ in range(12)]; owners = []
            j0 = 0
            for ti, (tn, xc, yo, ang, rw, rh, Ln, J, m) in enumerate(TOES):
                xr, hr = TMPL[m]; zc = rh + ZS; start = j0 if ti == 0 else j0 - 1
                for q in range(m):
                    j = start + q
                    if len(colx) <= j: colx.append(xc + xr[q] * rw)
                    hd[j].append(zc + hr[q] * rh); hp[j].append(zc - hr[q] * rh); owners.append((j, ti))
                j0 = start + m
            assert len(colx) == 12, len(colx)
            for run, hh in ((dors, hd), (plan, hp)):
                for j, i in enumerate(run):
                    zz = sum(hh[j]) / len(hh[j])
                    ow = [ti for (jj, ti) in owners if jj == j]
                    v = bm.verts.new(Vector((sg * colx[j], YB + sum(TOES[q][2] for q in ow) / len(ow), zz))); ring[i] = v
                    for ti in ow: grp(v, bname(TOES[ti][0], 0, S), 1.0 / len(ow))
            ring_last = ring
        bridge(prev, ring); prev = ring
    for ti, (tn, xc, yo, ang, rw, rh, Ln, J, m) in enumerate(TOES):
        xr, hr = TMPL[m]; A = math.radians(ang) * sg; ax = Vector((math.sin(A), -math.cos(A), 0)); xs = Vector((sg * math.cos(A), sg * math.sin(A), 0)); zc = rh + ZS
        base = Vector((sg * xc, YB + yo, zc))
        jf = sum(TOES[q][8] - 1 for q in range(ti))
        root = [ring_last[plan[jf + q]] for q in range(m)] + [ring_last[dors[jf + m - 1 - q]] for q in range(m)]
        prevr = root
        for t in TTS:
            f = 1.0
            if t > 0.76: f = math.sqrt(max(0.12, 1.0 - 0.88 * ((t - 0.76) / 0.24) ** 2))   # 指先は楕円で丸める
            cc = base + ax * (Ln * t); ring = []
            tt = Ln * t; ns = len(J) - 1; ws = [1.0] * ns
            for k in range(ns - 1):
                u = sm((tt - Ln * J[k + 1]) / 0.008 + 0.5)
                for kk in range(ns):
                    if kk <= k: ws[kk] *= (1 - u)
                    elif kk == k + 1: ws[kk] *= u
            tot = sum(ws) or 1.0
            pts = [(xr[q], -hr[q]) for q in range(m)] + [(xr[m - 1 - q], hr[m - 1 - q]) for q in range(m)]
            for sx_, uy in pts:
                g_ = 1.0 - 0.5 * t; pf = tprof(t, tn == 'big'); v = bm.verts.new(Vector((cc.x, cc.y, 0)) + xs * (sx_ * rw * 1.04 * f * pf) + Vector((0, 0, ZS + g_ * f * pf * rh * (1 + uy * 1.08)))); ring.append(v)
                for k in range(ns):
                    if ws[k] / tot > 1e-4: grp(v, bname(tn, k, S), ws[k] / tot)
            bridge(prevr, ring); prevr = ring
        for q in range(m - 1):
            f_ = bm.faces.new((prevr[q], prevr[q + 1], prevr[2 * m - 2 - q], prevr[2 * m - 1 - q])); f_.smooth = True; newfaces.append(f_)
bm.verts.index_update(); bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=newfaces)
for f in newfaces: f.material_index = 0
bm.verts.index_update()
ngrp = {}
for k, lst in wts.items():
    for v, name, w in lst: ngrp.setdefault(name, []).append((v.index, w))
bm.to_mesh(body.data); bm.free(); body.data.update()
for name, lst in ngrp.items():
    g = body.vertex_groups.get(name) or body.vertex_groups.new(name=name)
    for i, w in lst:
        if w > 1e-4: g.add([i], w, "REPLACE")
info["verts_before"] = old_n; info["verts_after"] = len(body.data.vertices)
olb = bpy.data.objects["OL_BD_body"]; mats = list(olb.data.materials)
me2 = body.data.copy(); me2.name = "OL_BD_body"; me2.flip_normals(); me2.materials.clear()
for m in mats: me2.materials.append(m)
olb.data = me2
for g in list(olb.vertex_groups): olb.vertex_groups.remove(g)
for g in body.vertex_groups:
    gg = olb.vertex_groups.new(name=g.name)
    for v in body.data.vertices:
        for ge in v.groups:
            if ge.group == g.index and ge.weight > 1e-4: gg.add([v.index], ge.weight, "REPLACE")
rb = []
for o in bpy.data.objects:
    for m in o.modifiers:
        if m.type == "SURFACE_DEFORM" and m.target == body:
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                if m.is_bound: bpy.ops.object.surfacedeform_bind(modifier=m.name)
                bpy.ops.object.surfacedeform_bind(modifier=m.name)
            rb.append((o.name, m.name, m.is_bound))
info["rebound"] = rb
bm2 = bmesh.new(); bm2.from_mesh(body.data)
info["open_edge_pos"] = [[round(c, 3) for c in ((e.verts[0].co + e.verts[1].co) / 2)] for e in bm2.edges if e.is_boundary][:40]
info["non_quad"] = sum(len(f.verts) != 4 for f in bm2.faces); info["open_edges"] = sum(e.is_boundary for e in bm2.edges); info["nonmanifold"] = sum(len(e.link_faces) > 2 for e in bm2.edges); bm2.free()
json.dump(info, open("out/foot_rebuild.json", "w"), ensure_ascii=False, indent=1)
NEWFOOT = True
