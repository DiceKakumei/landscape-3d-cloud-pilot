# 足指の爪: 足指の甲に載る小さな面(格子)を作る。位置は体の表面へレイキャストで合わせ、骨(各指の先の節)に付け、Shrinkwrapで常に表面へ密着させる
import bmesh
from mathutils.bvhtree import BVHTree
for pb in rig.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0)       # 直前の確認用ポーズ(足指を反らせた姿)を戻してから表面を測る
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg); bm0 = bmesh.new(); bm0.from_mesh(ev.to_mesh()); bm0.transform(body.matrix_world)
bvh = BVHTree.FromBMesh(bm0)
NU, NV = 5, 7
nb = bmesh.new(); gw = {}
NAIL = {"big": (0.60, 0.50, 0.95), "t2": (0.62, 0.54, 0.94), "t3": (0.64, 0.55, 0.94), "t4": (0.66, 0.56, 0.94), "t5": (0.68, 0.57, 0.93)}   # 幅比, 開始t, 終端t
for s_, sx in (("L", 1), ("R", -1)):
    for t, x, yo, ang, rw, rh, L, J in TOES:
        wf, t0, t1 = NAIL[t]; a = math.radians(ang) * sx; ax = Vector((math.sin(a), -math.cos(a), 0)); xs = Vector((sx * math.cos(a), sx * math.sin(a), 0))
        base = Vector((x * sx, YB + yo, 0)); wn = rw * 1.12 * wf; rows = []
        for iv in range(NV):
            v = iv / (NV - 1); tt = t0 + (t1 - t0) * v
            w = wn * (0.84 + 0.16 * sm(v / 0.55)) if v < 0.6 else wn * math.sqrt(max(0.05, 1.0 - ((v - 0.6) / 0.4) ** 2 * 0.95))
            row = []
            for iu in range(NU):
                u = -1 + 2 * iu / (NU - 1); p = base + ax * (L * tt) + xs * (u * w)
                hit = bvh.ray_cast(Vector((p.x, p.y, 0.08)), Vector((0, 0, -1)))
                z = hit[0].z + 0.0006 if hit[0] is not None else ZS + 2 * rh
                row.append(nb.verts.new(Vector((p.x, p.y, z))))
            rows.append(row)
        k = len(J) - 2
        for iv in range(NV - 1):
            for iu in range(NU - 1):
                f_ = (rows[iv][iu], rows[iv][iu + 1], rows[iv + 1][iu + 1], rows[iv + 1][iu]); nb.faces.new(f_ if sx > 0 else f_[::-1]).smooth = True
        for row in rows:
            for vv in row: gw.setdefault(bname(t, k, s_), []).append(vv)
nb.verts.index_update(); gw = {n_: [v.index for v in l] for n_, l in gw.items()}
nme = bpy.data.meshes.new("BD_footnail"); nb.to_mesh(nme); nb.free(); bm0.free()
nob = bpy.data.objects.new("BD_footnail", nme); sc.collection.objects.link(nob)
for n_, ids in gw.items():
    g = nob.vertex_groups.new(name=n_); g.add(ids, 1.0, "REPLACE")
mat = bpy.data.materials.get("T_nail")
if mat is None:
    mat = bpy.data.materials.new("T_nail_foot"); mat.diffuse_color = (0.98, 0.82, 0.80, 1)
nme.materials.append(mat)
am = nob.modifiers.new("Armature", "ARMATURE"); am.object = rig
sb = nob.modifiers.new("Subsurf", "SUBSURF"); sb.levels = 2; sb.render_levels = 2
sw = nob.modifiers.new("Shrink", "SHRINKWRAP"); sw.target = body; sw.wrap_method = "NEAREST_SURFACEPOINT"; sw.offset = 0.0004
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/taiso_toes.blend"), copy=True)
