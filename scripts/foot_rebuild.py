# 足首(z=0.125)から下を切り離し、足を作り直す。脚の輪(24頂点)から足先まで、輪を重ねて曲がった筒(かかとが曲がり角)にする。
# 参照: 足の六面図。左足の式で作り、右足は x を反転。体の輪郭(OL_BD_body)と、体に貼り付けた部品(SURFACE_DEFORM)は作り直す。
import bpy, bmesh, math, json, os
from mathutils import Vector
os.makedirs("out", exist_ok=True)
sc = bpy.context.scene; rig = bpy.data.objects["BD_rig"]; body = bpy.data.objects["BD_body"]
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
def sm(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def gs(a, b): return math.exp(-(a * a + b * b))
ZCUT = 0.125; NR = 24
# 駅(左足): 中心(x,y,z), 輪の傾き(度。0=水平で下向き、90=前向き), 半幅a, 半厚b, 角の丸さp
ST = [((0.0535, 0.0615, 0.130), 0, 0.0275, 0.031, 2.0),
      ((0.0540, 0.0620, 0.100), 0, 0.0290, 0.033, 2.0),
      ((0.0550, 0.0620, 0.075), 10, 0.0310, 0.036, 2.1),
      ((0.0560, 0.0605, 0.052), 35, 0.0315, 0.0345, 2.3),
      ((0.0570, 0.0500, 0.037), 65, 0.0315, 0.0345, 2.5),
      ((0.0575, 0.0250, 0.0355), 82, 0.0340, 0.0325, 2.6),
      ((0.0580, -0.010, 0.0330), 88, 0.0370, 0.0300, 2.7),
      ((0.0585, -0.045, 0.0265), 90, 0.0405, 0.0235, 2.7),
      ((0.0585, -0.075, 0.0165), 90, 0.0400, 0.0135, 2.7)]
DORSAL = [(0.029, 0.130), (0.029, 0.105), (0.027, 0.092), (0.020, 0.085), (0.008, 0.079), (-0.012, 0.071), (-0.040, 0.056), (-0.075, 0.032)]   # 甲(前側)の線 (y, z)
def dorsal_t(cy, cz, al, default):
    # 輪の中心から前(N)へ伸ばした線が甲の線と交わるまでの長さ
    dy, dz = -math.cos(al), math.sin(al); best = None
    for (y0, z0), (y1, z1) in zip(DORSAL[:-1], DORSAL[1:]):
        ey, ez = y1 - y0, z1 - z0; den = dy * ez - dz * ey
        if abs(den) < 1e-9: continue
        t = ((y0 - cy) * ez - (z0 - cz) * ey) / den; u = ((y0 - cy) * dz - (z0 - cz) * dy) / den
        if t > 0.004 and -1e-6 <= u <= 1 + 1e-6 and (best is None or t < best): best = t
    return best if best is not None else default
def flat(s):
    c, al, a, b, p = s; return [c[0], c[1], c[2], al, a, b, p]
def cr(p0, p1, p2, p3, t): return [0.5 * ((2 * p1[i]) + (-p0[i] + p2[i]) * t + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t * t + (-p0[i] + 3 * p1[i] - 3 * p2[i] + p3[i]) * t ** 3) for i in range(7)]
F = [flat(s) for s in ST]
def station(u):
    i = min(int(u), len(F) - 2); t = u - i
    return cr(F[max(i - 1, 0)], F[i], F[i + 1], F[min(i + 2, len(F) - 1)], t)
US = [0.5 + 0.5 * k for k in range(15)]            # 0.5, 1.0, ... 7.5 → 駅7.5手前まで(最後は駅8)
US = [u for u in US if u < 8] + [8.0]
bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
old_n = len(bm.verts)
# 1) 切り離し
dead = [v for v in bm.verts if 0.005 < abs(v.co.x) < 0.2 and v.co.z < ZCUT]
bmesh.ops.delete(bm, geom=dead, context="VERTS"); bm.verts.ensure_lookup_table()
rings0 = {}
for sg in (1, -1):
    cand = [v for v in bm.verts if v.co.x * sg > 0.005 and abs(v.co.x) < 0.2 and v.co.z < 0.16 and any(len(e.link_faces) == 1 for e in v.link_edges)]
    rings0[sg] = cand
info = {"deleted": len(dead), "ring0": {str(k): len(v) for k, v in rings0.items()}}
assert all(len(v) == NR for v in rings0.values()), info
mat_idx = 0
# 2) 作る
newfaces = []; newverts = {1: [], -1: []}; wts = {}
def grp(v, name, w): wts.setdefault(v.index if v.index >= 0 else id(v), []).append((v, name, w))
for sg in (1, -1):
    r0 = rings0[sg]; cx = sum(v.co.x for v in r0) / NR; cy = sum(v.co.y for v in r0) / NR
    r0.sort(key=lambda v: math.atan2(v.co.y - cy, v.co.x - cx))
    phis = [math.atan2(v.co.y - cy, v.co.x - cx) for v in r0]
    thetas = [math.atan2(-math.sin(p), sg * math.cos(p)) for p in phis]
    prev = r0; rings = []
    for u in US:
        cxx, cyy, czz, al, a, b, p = station(u); al = math.radians(al)
        c = Vector((sg * cxx, cyy, czz)); X = Vector((sg, 0, 0)); N = Vector((0, -math.cos(al), math.sin(al))); bf = dorsal_t(cyy, czz, al, b)
        ring = []
        for th in thetas:
            ct, st_ = math.cos(th), math.sin(th); e = 2.0 / p
            x_ = a * math.copysign(abs(ct) ** e, ct); n_ = (bf if st_ > 0 else b) * math.copysign(abs(st_) ** e, st_)
            P = c + X * x_ + N * n_
            # 土踏まず・くるぶし(位置で決まる補正。左足の式、右足は x を反転して使う)
            x, y, z = abs(P.x), P.y, P.z; x0, y0, z0 = x, y, z
            ar = sm((y0 + 0.045) / 0.03) * (1 - sm((y0 - 0.035) / 0.03)); m = 1 - sm((x0 - 0.02) / 0.045)
            z += 0.012 * ar * m * (1 - sm((z0 - 0.01) / 0.04)); x += 0.007 * ar * m * (1 - sm((z0 - 0.005) / 0.05))
            if x0 < 0.0575: x -= 0.0045 * gs((y0 - 0.025) / 0.018, (z0 - 0.085) / 0.016)
            else: x += 0.0045 * gs((y0 - 0.035) / 0.018, (z0 - 0.062) / 0.015)
            v = bm.verts.new(Vector((sg * x, y, z))); ring.append(v)
            wsh = sm((z0 - 0.075) / 0.06) if u < 4.0 else 0.0
            wto = sm((u - 6.0) / 2.0) if u > 6.0 else 0.0
            grp(v, "shin." + ("L" if sg > 0 else "R"), wsh); grp(v, "foot." + ("L" if sg > 0 else "R"), (1 - wsh) * (1 - wto)); grp(v, "toe." + ("L" if sg > 0 else "R"), (1 - wsh) * wto)
        rings.append(ring)
        for i in range(NR):
            j = (i + 1) % NR
            f = bm.faces.new((prev[i], prev[j], ring[j], ring[i])); f.smooth = True; newfaces.append(f)
        prev = ring
    cap = bm.faces.new(prev); cap.smooth = True; newfaces.append(cap)
bm.verts.index_update(); bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=newfaces)
# 材質は近くの面と同じに
for f in newfaces: f.material_index = mat_idx
bm.verts.index_update()
# 3) 書き戻し + ウェイト
ngrp = {}
for k, lst in wts.items():
    for v, name, w in lst: ngrp.setdefault(name, []).append((v.index, w))
bm.to_mesh(body.data); bm.free(); body.data.update()
for name, lst in ngrp.items():
    g = body.vertex_groups.get(name) or body.vertex_groups.new(name=name)
    for i, w in lst:
        if w > 1e-4: g.add([i], w, "REPLACE")
info["verts_before"] = old_n; info["verts_after"] = len(body.data.vertices)
# 4) 輪郭(OL_BD_body)を作り直す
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
# 5) 体に貼り付けた部品(SURFACE_DEFORM)を結び直す
rb = []
for o in bpy.data.objects:
    for m in o.modifiers:
        if m.type == "SURFACE_DEFORM" and m.target == body:
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                if m.is_bound: bpy.ops.object.surfacedeform_bind(modifier=m.name)
                bpy.ops.object.surfacedeform_bind(modifier=m.name)
            rb.append((o.name, m.name, m.is_bound))
info["rebound"] = rb
json.dump(info, open("out/foot_rebuild.json", "w"), ensure_ascii=False, indent=1)
NEWFOOT = True
