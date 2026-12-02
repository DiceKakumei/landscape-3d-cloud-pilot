# blender -b taiso.blend --python render_anim.py -- <分担番号> <分担数>  → out/<向き>_<コマ>.png
import bpy, sys, os, math, time
from mathutils import Vector
shard, total = int(sys.argv[-2]), int(sys.argv[-1])
sc = bpy.context.scene; os.makedirs("out", exist_ok=True)
VIEWS = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (1, 0, 0), "right": (-1, 0, 0)}
C, ORTHO = Vector((0, 0, 0.99)), 2.16
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = int(os.environ.get('SMP', '8')); sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 480, 720, 100
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
sc.render.use_persistent_data = True                                          # 同じコマの4方向で形の計算を使い回す
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = math.pi; ld.angle = 0.0; ld.use_shadow = bool(sc.get("cast_shadow", 0)); ld.use_shadow_jitter = False; ld.shadow_maximum_resolution = 0.0001
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = ORTHO
cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
t0 = time.time(); n = 0; MAXF = int(os.environ.get('MAXF', '0')); nf = 0
FR = [int(x) for x in os.environ.get('FRAMES', '').split(',') if x.strip()]    # 指定コマだけ撮る(確認用。その時は分担番号は無視)
for f in (FR if FR else range(sc.frame_start + shard, sc.frame_end + 1, total)):
    te = time.time(); sc.frame_set(f); bpy.context.view_layer.update(); te = time.time() - te; tr = []
    for nm, d in VIEWS.items():
        dv = Vector(d); up = Vector((0, 0, 1)); side = up.cross(dv).normalized(); up = dv.cross(side)
        off = (dv * 0.75 + side * 0.30 + up * 0.65).normalized()                 # session の toon_light と同じ向き
        sun.rotation_euler = (-off).to_track_quat("-Z", "Y").to_euler()
        cam.location = C + dv * 3; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(f"out/{nm}_{f:05d}.png"); tq = time.time(); bpy.ops.render.render(write_still=True); n += 1; tr.append(round(time.time() - tq, 1))
    print(f"frame {f} eval {te:.1f}s renders {tr} total {time.time() - t0:.0f}s", flush=True); nf += 1
    if MAXF and nf >= MAXF: break
