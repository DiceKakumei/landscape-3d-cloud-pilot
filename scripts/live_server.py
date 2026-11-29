"""
Actions上のBlenderを1手ずつ操作する(live.yml)。Blenderは起動したまま、状態は手をまたいで残る。
手順: Claudeが Release(tag) に cmd_0001.py, cmd_0002.py ... を上げる → ここで順に実行 →
      res_0001.json(戻り値 result・print・例外) と view_0001.png(Workbenchの画像)を上げる。
cmd の中で使えるもの: bpy, bmesh, Vector, L(mdl_lib), view(方向, 名前)= 追加の画像。
ファイル STOP を上げるか、IDLE_MIN 分コマンドが来なければ、model.blend/glb/topo.json を上げて終わる。
"""
import bpy, bmesh, sys, os, json, time, subprocess, traceback, io, contextlib, glob
sys.path.append(os.path.dirname(__file__))
import mdl_lib as L
from mathutils import Vector

TAG = os.environ["LIVE_TAG"]; REPO = os.environ["GITHUB_REPOSITORY"]
IDLE_MIN = float(os.environ.get("IDLE_MIN", "20"))
os.makedirs("live", exist_ok=True)


def gh(*a):
    return subprocess.run(["gh", *a, "--repo", REPO], capture_output=True, text=True)


def assets():
    r = gh("release", "view", TAG, "--json", "assets", "--jq", ".assets[].name")
    return set(r.stdout.split())


def view(d=(-0.62, -0.78, 0.38), name="view", res=900, wire=True):
    """モデル(backdrop以外のメッシュ)全体が入る向きで、Workbench(輪郭+線)で撮る"""
    s = L.sc(); objs = [o for o in s.objects if o.type == "MESH" and not o.name.startswith("_")]
    if not objs: return None
    lo, hi = L.bounds(objs); c = (lo + hi) / 2; size = max(max(hi - lo), 1e-3)
    s.render.engine = "BLENDER_WORKBENCH"; sh = s.display.shading
    sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True
    s.display.shading.show_object_outline = True
    tmp = []
    if wire:  # ケージを線で重ねる(撮ったら消す)
        ink = bpy.data.materials.get("_ink") or bpy.data.materials.new("_ink"); ink.diffuse_color = (0.05, 0.08, 0.2, 1)
        for o in objs:
            w = o.copy(); w.data = o.data.copy(); w.name = "_w"; s.collection.objects.link(w); w.modifiers.clear()
            m = w.modifiers.new("wire", "WIREFRAME"); m.thickness = size * 0.002; m.use_replace = True
            w.data.materials.clear(); w.data.materials.append(ink); tmp.append(w)
    cam = L.camera("_cam", c + Vector(d).normalized() * size * 3.2, c, lens=70); tmp.append(cam)
    if tuple(d) == (0, 0, 1): cam.rotation_euler = (0, 0, 0)
    path = os.path.abspath(f"live/{name}.png"); L.shoot(cam, path, (res, res))
    for t in tmp:
        data = t.data; bpy.data.objects.remove(t)
        if isinstance(data, bpy.types.Mesh): bpy.data.meshes.remove(data)
    return path


G = {"bpy": bpy, "bmesh": bmesh, "Vector": Vector, "L": L, "view": view}
n = 1; last = time.time(); extra = []
gh("release", "create", TAG, "--title", TAG, "--notes", "live session")
bpy.ops.wm.read_factory_settings(use_empty=True)
print("LIVE READY", flush=True)
while time.time() - last < IDLE_MIN * 60:
    have = assets()
    if "STOP" in have: break
    name = f"cmd_{n:04d}.py"
    if name not in have:
        time.sleep(4); continue
    gh("release", "download", TAG, "-p", name, "-D", "live", "--clobber")
    code = open(f"live/{name}", encoding="utf-8").read()
    out = io.StringIO(); res = {"n": n}
    t0 = time.time()
    try:
        with contextlib.redirect_stdout(out):
            G.pop("result", None); exec(compile(code, name, "exec"), G)
        res["result"] = G.get("result")
    except Exception:
        res["error"] = traceback.format_exc()[-3000:]
    res["stdout"] = out.getvalue()[-4000:]; res["sec"] = round(time.time() - t0, 1)
    files = []
    try:
        p = view(name=f"view_{n:04d}")
        if p: files.append(p)
    except Exception:
        res["view_error"] = traceback.format_exc()[-1500:]
    files += [os.path.abspath(f) for f in glob.glob("live/extra_*.png")]
    with open(f"live/res_{n:04d}.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    gh("release", "upload", TAG, f"live/res_{n:04d}.json", *files, "--clobber")
    for f in glob.glob("live/extra_*.png"): os.remove(f)
    print("DONE", n, res.get("error", "")[:200], flush=True)
    n += 1; last = time.time()

# 終わり: モデルを書き出す
objs = [o for o in L.sc().objects if o.type == "MESH" and not o.name.startswith("_")]
if objs:
    reports = [L.topo_report(o, o.get("allow_boundary", False)) for o in objs]
    L.save(objs, "live", reports)
    gh("release", "upload", TAG, "live/model.glb", "live/model.blend", "live/topo.json", "--clobber")
print("LIVE END", flush=True)
