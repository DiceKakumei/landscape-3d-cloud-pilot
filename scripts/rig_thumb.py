# 親指の付け根(母指CM関節)の骨 thumb0 を足す。daily_lib.py が rig を取った直後に exec する。
# 中手骨: 手首の近く(指先方向14mm・親指側14mm・手のひら側8mm)から thumb1 の根元まで。重みは母指球の hand の重みから分ける。
def _add_thumb_cmc():
    if "thumb0.L" in rig.data.bones: return
    smooth = lambda x: (lambda c: c * c * (3 - 2 * c))(max(0.0, min(1.0, x)))
    rig.hide_viewport = False; rig.hide_set(False); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT"); eb = rig.data.edit_bones; seg = {}
    for s, sx in (("L", 1), ("R", -1)):
        hand, t1 = eb["hand." + s], eb["thumb1." + s]
        b = eb.new("thumb0." + s); b.head = hand.head + Vector((sx * .014, -.014, -.008)); b.tail = t1.head.copy()
        b.align_roll(Vector((0, 0, 1))); b.parent = hand; t1.use_connect = False; t1.parent = b; seg[s] = (b.head.copy(), b.tail.copy())
    bpy.ops.object.mode_set(mode="OBJECT")
    for s in "LR":
        a, c = seg[s]; d = c - a; moved = {}
        for o in bpy.data.objects:                        # 手の面も輪郭線も、hand の重みを持つ物は全部同じ分け方にする
            if o.type != "MESH" or "hand." + s not in o.vertex_groups: continue
            g = o.vertex_groups["hand." + s]; new = o.vertex_groups.new(name="thumb0." + s); M = rig.matrix_world.inverted() @ o.matrix_world
            for v in o.data.vertices:
                w = next((x.weight for x in v.groups if x.group == g.index), 0.0)
                if w <= 0: continue
                p = M @ v.co; t = max(0.0, min(1.15, (p - a).dot(d) / d.length_squared))
                k = smooth((.024 - (p - (a + d * t)).length) / .012) * smooth((t - .05) / .6)
                if k > 0: new.add([v.index], w * k, "REPLACE"); g.add([v.index], w * (1 - k), "REPLACE"); moved[o.name] = moved.get(o.name, 0) + 1
        print("THUMB0", s, moved, flush=True)
        assert moved, "thumb0 に重みが付く頂点が無い " + s
_add_thumb_cmc()
