# 日常動作を walk.blend に作る。env ACT=名前(1つ描画) / all(全部入りの daily.blend を保存)。STILLS=n なら n 時点の静止画だけ。
import bpy, os, json, math
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
for f in ("daily_lib.py", "daily_actions.py"): exec(open(os.path.join(HERE, f), encoding="utf-8").read())
os.makedirs("out", exist_ok=True)
NAME = os.environ["ACT"]; STILLS = int(os.environ.get("STILLS") or 0); CLOSE = os.environ.get("CLOSE", "")   # L / R で手元に寄る
assert "N_head" in bpy.data.objects and bpy.data.objects["N_eyes"].hide_render
if NAME == "all":
    report = {}; first = None
    for n, make in ACTS.items():
        a = make(); act, face, res = bake(a); report[n] = res; print("BAKED", n, res, flush=True); first = first or act
        col = bpy.data.collections.get("PROP_" + n)
        if col: col.hide_viewport = col.hide_render = True
    json.dump(report, open("out/report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rest(); sc.frame_start = 1; sc.frame_end = 180; sc.render.fps = FPS
    rig.animation_data.action = bpy.data.actions["walk_move"]; rig.animation_data.action_slot = rig.animation_data.action.slots[0]
    bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("out/daily.blend"), copy=True, compress=True)
else:
    a = ACTS[NAME](); act, face, res = bake(a); print("BAKED", NAME, res, flush=True)
    json.dump(res, open("out/%s.json" % NAME, "w", encoding="utf-8"), ensure_ascii=False)
    rig.animation_data.action = act; rig.animation_data.action_slot = act.slots[0]
    hd = bpy.data.objects["N_head"].data.shape_keys; hd.animation_data.action = face; hd.animation_data.action_slot = face.slots[0]
    sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 8; sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.resolution_x = sc.render.resolution_y = 540
    ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = False
    sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
    cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    views = a.cam.get("views") or {"front": (0, -1, .08), "q": (-.7, -.7, .22), "side": (-1, 0, .06)}
    n = res["frames"]
    ks = [round((n - 1) * (i + .5) / STILLS) for i in range(STILLS)] if STILLS else range(0, n, 2)
    for i, k in enumerate(ks):
        sc.frame_set(k + 1)
        for vn, d in views.items():
            dv = Vector(d).normalized(); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up2 = dv.cross(side)
            sun.rotation_euler = (-(dv * .75 + side * .3 + up2 * .65).normalized()).to_track_quat("-Z", "Y").to_euler()
            cd.ortho_scale = a.cam["scale"]; cam.location = Vector(a.cam["center"]) + dv * 5
            if CLOSE: cd.ortho_scale = .34; cam.location = rig.matrix_world @ rig.pose.bones["middle1." + CLOSE].head + dv * 5
            cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.abspath("out/frames/%s_%04d.png" % (vn, i)); bpy.ops.render.render(write_still=True)
        print("rendered", i, flush=True)
    json.dump({"views": list(views), "times": [k / FPS for k in ks], "title": a.title}, open("out/frames/meta.json", "w", encoding="utf-8"), ensure_ascii=False)
