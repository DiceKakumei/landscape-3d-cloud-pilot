# blend の VSE ストリップとキーフレームを out/vse.json に書き出す(他ソフトへの移植用)
# 使い方: blend_job.yml -f script=vse_dump.py -f blend=<blend名>
import bpy, json, os

sc = bpy.context.scene

def val(v):
    try:
        return list(v)
    except TypeError:
        return v

KEYS = ["name", "type", "channel", "left_handle", "right_handle", "frame_start", "frame_final_duration",
        "blend_type", "blend_alpha", "color_multiply", "color_saturation", "mute", "filepath",
        "text", "font_size", "color", "location", "anchor_x", "anchor_y", "alignment_x", "use_outline",
        "outline_color", "outline_width", "use_shadow", "use_box", "use_bold", "use_italic", "wrap_width"]
strips = []
for s in sorted(bpy.context.scene.sequence_editor.strips_all, key=lambda s: s.channel):
    d = {}
    for k in KEYS:
        if hasattr(s, k):
            d[k] = val(getattr(s, k))
    if getattr(s, "font", None):
        d["font"] = s.font.filepath
    if hasattr(s, "elements") and s.type == "MOVIE":
        d["filepath"] = s.filepath
    for g in ("crop", "transform"):
        o = getattr(s, g, None)
        if o:
            d[g] = {p.identifier: val(getattr(o, p.identifier)) for p in o.bl_rna.properties if p.identifier != "rna_type"}
    strips.append(d)

anim = []
ad = sc.animation_data
if ad and ad.action:
    try:
        fcs = list(ad.action.fcurves)
    except AttributeError:
        fcs = [fc for l in ad.action.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in fcs:
        anim.append({"path": fc.data_path, "index": fc.array_index,
                     "keys": [[k.co[0], k.co[1], k.interpolation] for k in fc.keyframe_points]})

out = {"fps": sc.render.fps, "res": [sc.render.resolution_x, sc.render.resolution_y],
       "range": [sc.frame_start, sc.frame_end], "strips": strips, "anim": anim}
os.makedirs("out", exist_ok=True)
json.dump(out, open("out/vse.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("dumped", len(strips), len(anim))
