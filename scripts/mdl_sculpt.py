"""部品(管・玉)を1つにリメッシュ→肌の凹凸→色の焼き付け→6面図→glb。手で組む像・神話生物の共通の後半(mdl_bokrug, mdl_cthulhu_idol, mdl_tindalos)。"""
import bpy, bmesh, sys, os, math
import numpy as np
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
import mdl_great_race as G
from mathutils import Vector as V, noise, kdtree
tube, ball, part, paint_obj, mix = G.tube, G.ball, G.part, G.paint_obj, G.mix
SX, SY, SZ = (1, 0, 0), (0, 1, 0), (0, 0, 1)
prof = lambda *r: (lambda t: float(np.interp(t, np.linspace(0, 1, len(r)), r)))


def tb(bm, pts, rad, **kw):   # 両端を丸めた管
    tube(bm, pts, rad, **kw)
    for i, t in ((0, 0), (-1, 1)): ball(bm, pts[i], rad(t) * .98)


def box(bm, lo, hi, bev=.008):
    q = bmesh.ops.create_cube(bm, size=1)["verts"]; lo, hi = V(lo), V(hi)
    for v in q: v.co = V(((v.co[i] + .5) * (hi[i] - lo[i]) + lo[i] for i in range(3)))
    bmesh.ops.bevel(bm, geom=list({e for v in q for e in v.link_edges}), offset=bev, segments=3, affect="EDGES")


def scales(p, s):   # うろこ: 0=溝、1=山
    d = noise.voronoi(p * s)[0]; return min(1, (d[1] - d[0]) * 3.2)


def fuse(name, parts, voxel, iters, disp):
    """parts=[(部品名, 関数)] → 1つのメッシュ。返り値 = (物, 頂点ごとの部品名)"""
    src = [part(n, f) for n, f in parts]; P = [(o.name.split(".")[0], o.matrix_world @ v.co) for o in src for v in o.data.vertices]; kd = kdtree.KDTree(len(P))
    for i, (_, p) in enumerate(P): kd.insert(p, i)
    kd.balance()
    for x in L.sc().objects: x.select_set(x in src)
    bpy.context.view_layer.objects.active = src[0]; bpy.ops.object.join(); o = src[0]; o.name = name
    o.data.remesh_voxel_size = voxel; bpy.ops.object.voxel_remesh()
    m = o.modifiers.new("s", "SMOOTH"); m.factor = .5; m.iterations = iters; bpy.ops.object.modifier_apply(modifier="s")
    names = [P[kd.find(v.co)[1]][0] for v in o.data.vertices]; N = [v.normal.copy() for v in o.data.vertices]
    for v, n, nm in zip(o.data.vertices, N, names): v.co = v.co + n * disp(v.co.copy(), nm)
    return o, names


def finish(o, extra=(), rough=.6, tex=2048, dist=3.2):
    """o=頂点色 col つきの物。extra=[(物, 色, 発光)] は別の材質のまま出す"""
    outdir, samples, width = L.args(); os.makedirs(outdir, exist_ok=True); o.data.materials.clear()
    for p in o.data.polygons: p.use_smooth = True
    for x in L.sc().objects: x.select_set(x is o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002); bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new(o.name + "_col", tex, tex); m, b = L.principled(o.name + "_skin", (1, 1, 1), rough=rough); nt = m.node_tree; o.data.materials.append(m)
    a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "col"; tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.links.new(a.outputs["Color"], b.inputs["Base Color"]); nt.nodes.active = tn
    s = L.sc(); s.render.engine = "CYCLES"; s.cycles.samples = 1; s.cycles.device = "CPU"; s.render.bake.margin = 6
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}); nt.links.new(tn.outputs["Color"], b.inputs["Base Color"]); img.pack()
    while o.data.color_attributes: o.data.color_attributes.remove(o.data.color_attributes[0])
    assert np.array(img.pixels[:]).reshape(-1, 4)[:, :3].max() > .15, "色の焼き付けに失敗"
    for i, (x, c, glow) in enumerate(extra):
        mm, bb = L.principled(f"glow{i}" if glow else f"extra{i}", G.lin(c), rough=.25); x.data.materials.clear(); x.data.materials.append(mm)
        if glow: bb.inputs["Emission Color"].default_value = (*G.lin(c), 1); bb.inputs["Emission Strength"].default_value = glow
    A = [o] + [e[0] for e in extra]; lo, hi = L.bounds(A); c = (lo + hi) / 2
    for x in A: x.location = V((-c.x, -c.y, -lo.z))
    for x in s.objects: x.select_set(x in A)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False); lo, hi = L.bounds(A)
    print("DIMS", [round(x, 3) for x in hi - lo], "low", round(lo.z, 3), "faces", len(o.data.polygons)); assert abs(lo.z) < .005
    s.view_settings.exposure = -.3; L.render_six(A, outdir, samples, width, flip=True, aspect=1, dist=dist)
    for x in s.objects: x.select_set(x in A)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=f"{outdir}/model.glb", use_selection=True, export_animations=False); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{outdir}/model.blend")); print("DONE")
