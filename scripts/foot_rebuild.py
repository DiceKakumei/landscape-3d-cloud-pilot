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
# 輪(左足): 参照画像の側面輪郭(foot_contour.json: D=前(甲)側, P=後ろ・底側。ankle→ball)の弦で決める
CT = json.load(open("scripts/foot_contour.json")); TW = json.load(open("scripts/foot_topw.json"))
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
    # 上面図の幅(足首=134px → つけ根=194px)を 0.0275 → 0.0395 に写す
    w = None
    for (y0, w0), (y1, w1) in zip(TW[:-1], TW[1:]):
        if y1 <= yc <= y0: w = w0 + (w1 - w0) * (y0 - yc) / (y0 - y1); break
    if w is None: return 0.0275 + 0.004 * sm((yc - 0.04) / 0.05)
    return 0.0275 + 0.012 * max(0.0, min(1.15, (w - 134) / 60.0))
NRG = 16
TS = [(k / (NRG - 1)) ** 1.0 for k in range(NRG)]; TS[0] = 0.04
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
    for ki, t in enumerate(TS):
        D = at(CD, t); P = at(CP, t); cyy = (D[0] + P[0]) / 2; czz = (D[1] + P[1]) / 2
        nv = Vector((0, D[0] - P[0], D[1] - P[1])); b = nv.length / 2; N = nv.normalized()
        cxx = 0.0535 + 0.004 * sm((0.06 - cyy) / 0.12); a = width_a(cyy); p = 2.3 if t < 0.8 else 2.6
        c = Vector((sg * cxx, cyy, czz)); X = Vector((sg, 0, 0)); u = ki * 8.0 / (NRG - 1)
        ring = []
        for th in thetas:
            ct, st_ = math.cos(th), math.sin(th); e = 2.0 / p
            x_ = a * math.copysign(abs(ct) ** e, ct); n_ = b * math.copysign(abs(st_) ** e, st_)
            P3 = c + X * x_ + N * n_
            x, y, z = abs(P3.x), P3.y, P3.z; x0, y0, z0 = x, y, z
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
