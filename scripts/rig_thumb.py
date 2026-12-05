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

# 指の関節の位置を人の比率へ。元のリグは第2関節が付け根から約33%(末節が一番長い)で、曲げると鉤の形になる。
# 比率は付け根〜指先を (基節, 中節, 末節+指腹)。小指は X線の平均 31.85/17.05/14.88mm(journalmsr.com)に指腹を足した比
PHAL = {"index": (.46, .28), "middle": (.46, .29), "ring": (.46, .29), "pinky": (.47, .26)}
def _fix_phalanges():
    if rig.data.get("phal_fixed"): return
    smooth = lambda x: (lambda c: c * c * (3 - 2 * c))(max(0.0, min(1.0, x)))
    rig.hide_viewport = False; rig.hide_set(False); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT"); eb = rig.data.edit_bones; line = {}
    for s in "LR":
        for f, (r1, r2) in PHAL.items():
            b1, b2, b3 = (eb[f"{f}{i}.{s}"] for i in (1, 2, 3)); a = b1.head.copy(); d = b3.tail - a
            for b in (b2, b3): b.use_connect = False
            b1.tail = a + d * r1; b2.head = b1.tail; b2.tail = a + d * (r1 + r2); b3.head = b2.tail
            line[f, s] = (a, d.copy(), r1, r1 + r2)
    bpy.ops.object.mode_set(mode="OBJECT"); rig.data["phal_fixed"] = True
    for (f, s), (a, d, j1, j2) in line.items():
        names = [f"{f}{i}.{s}" for i in (1, 2, 3)]; h = .004 / d.length; count = 0
        for o in bpy.data.objects:                        # 指の骨の重みの合計は変えず、節への分け方だけ新しい関節に合わせる
            if o.type != "MESH" or not any(n in o.vertex_groups for n in names): continue
            gs = [o.vertex_groups.get(n) or o.vertex_groups.new(name=n) for n in names]; ids = [g.index for g in gs]; M = rig.matrix_world.inverted() @ o.matrix_world
            for v in o.data.vertices:
                total = sum(x.weight for x in v.groups if x.group in ids)
                if total <= 0: continue
                t = (M @ v.co - a).dot(d) / d.length_squared; u = smooth((t - j1 + h) / (2 * h)); w = smooth((t - j2 + h) / (2 * h))
                for g, k in zip(gs, (1 - u, u - w, w)): g.add([v.index], total * max(k, 0.0), "REPLACE")
                count += 1
        assert count, "指の重みが無い " + f + s
_fix_phalanges()
