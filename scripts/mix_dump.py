"""MixamoのFBX群 → 関節位置のJSON。引数: -- <FBXのフォルダ> <出力JSON>"""
import bpy, sys, os, json, glob
src_dir, out = sys.argv[sys.argv.index("--") + 1:]
NAMES = dict(hips="Hips", head="Head", top="HeadTop_End")
for s, side in (("L", "Left"), ("R", "Right")):
    for k, n in dict(hip="UpLeg", kn="Leg", an="Foot", toe="ToeBase", sh="Arm", el="ForeArm", wr="Hand",
                     mid="HandMiddle1", idx="HandIndex1", pky="HandPinky1").items():
        NAMES[k + s] = side + n
clips = {}
for path in sorted(glob.glob(os.path.join(src_dir, "*.fbx"))):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    pb = {b.name.split(":")[-1]: b for b in arm.pose.bones}
    f0, f1 = (int(v) for v in arm.animation_data.action.frame_range)
    frames = []
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        frames.append({k: [round(v, 4) for v in arm.matrix_world @ pb[n].head] for k, n in NAMES.items()})
    name = os.path.basename(path)[:-4].replace("sword and shield ", "")
    clips[name] = dict(fps=bpy.context.scene.render.fps, frames=frames)
    print("CLIP", name, len(frames))
assert len(clips) >= 49
json.dump(clips, open(out, "w"), separators=(",", ":"))
