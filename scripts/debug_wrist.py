"""調査用: wrist_real.py を描画なしで組み立て、文字盤の前(時計ローカルz 0.45〜0.9)にある物を一覧する。
使い方(ワークフロー): -f script=debug_wrist -f chunks='[[1,0]]'
"""
import bpy, os, sys, runpy
from mathutils import Vector
here = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index("--python") + 1]))
sys.argv[sys.argv.index("--python") + 1] = os.path.join(here, "wrist_real.py")
runpy.run_path(os.path.join(here, "wrist_real.py"), run_name="__main__")
S = bpy.context.scene; S.frame_set(30)
W = bpy.data.objects["watch"]; inv = W.matrix_world.inverted()
for o in S.objects:
    if o.type not in ("MESH", "FONT", "CURVE", "LIGHT"): continue
    pts = [inv @ (o.matrix_world @ Vector(c)) for c in o.bound_box]
    xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
    if max(zs) > 0.45 and min(zs) < 0.9 and min(xs) < 1.0 and max(xs) > -1.0 and min(ys) < 0.0 and max(ys) > -1.6:
        print("FRONT", o.name, o.type, [round(min(xs), 2), round(max(xs), 2)], [round(min(ys), 2), round(max(ys), 2)], [round(min(zs), 2), round(max(zs), 2)],
              [m.name for m in getattr(o.data, "materials", [])][:2] if o.type != "LIGHT" else "")
