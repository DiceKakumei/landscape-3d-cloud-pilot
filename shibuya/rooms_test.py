"""内装のひな形を1つずつ、歩道に立つ人の目の高さから撮る。
  blender --background --factory-startup --python rooms_test.py -- OUT day|night [samples] [業種,業種] [幅]"""
import bpy, math, os, sys, time
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_kit as bk, rooms

ARG = sys.argv[sys.argv.index('--') + 1:]; OUT, NIGHT = os.path.abspath(ARG[0]), ARG[1] == 'night'; SMP = int(ARG[2]); KINDS = [k for k in ARG[3].split(',') if k] or list(rooms.MAKE); WIDTH = int(ARG[4]); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; cy.samples = SMP; cy.use_denoising = True; cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.sample_clamp_indirect = 6.
sc.render.resolution_x, sc.render.resolution_y = WIDTH, WIDTH * 9 // 16; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 1.25 if NIGHT else .62; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 90
for k in ('AgX - High Contrast', 'High Contrast', 'AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = k; break
    except TypeError: pass
w = sc.world = bpy.data.worlds.new('w'); w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.72, .85, 1., 1); bg.inputs[1].default_value = .02 if NIGHT else 1.1
wall, nt, o = bk.new_material('wall'); b = bk.principled(nt, Roughness=.7); b.inputs['Base Color'].default_value = (.30, .29, .28, 1); nt.links.new(b.outputs[0], o.inputs[0])


def block(x0, x1, y0, y1, z0, z1):
    me = bpy.data.meshes.new('b'); P = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; me.from_pydata(P, [], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.materials.append(wall); q = bpy.data.objects.new('b', me); sc.collection.objects.link(q); return q


mats = rooms.materials(NIGHT); cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; block(-60, 60, -30, 0, -.3, -.12)
for k in KINDS:
    W = rooms.me_w(k); fr = [block(-9, -.02, -.25, 0, -.2, 6), block(W + .02, W + 9, -.25, 0, -.2, 6), block(0, W, -.25, 0, 3.45, 6), block(0, W, -.2, 0, -.2, .03)]
    for v in range(3):
        t = time.time(); me, H = rooms.template(k, v, 3.4 if k in ('office', 'hotel') else 4.7, mats); t1 = time.time() - t; o = bpy.data.objects.new('r', me); lo, hi, e = rooms.LIGHT[k]; o.color = (*map(float, rooms.kelvin((lo + hi) / 2) * e * (1. if k in ('office', 'hotel') else 1.15)), 1); sc.collection.objects.link(o)
        for tag, p, a, f in (('a', (W / 2, -3.9 * W / 7.2, 1.62), (W / 2, 3, 1.5), 84), ('b', (W * .16, -1.25, 1.55), (W * .60, 3., 1.15), 78)):
            cam.location = p; cam.rotation_euler = (Vector(a) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(f); sc.render.filepath = f'{OUT}/{ARG[1]}_{k}{v}{tag}.jpg'; t = time.time(); bpy.ops.render.render(write_still=True); print('SHIBUYA 内装', k, v, tag, '面', len(me.polygons), '焼き込み %.1f秒' % t1, '描画 %.1f秒' % (time.time() - t), flush=True)
        bpy.data.objects.remove(o)
    [bpy.data.objects.remove(q) for q in fr]
