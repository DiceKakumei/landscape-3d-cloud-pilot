"""立体戦闘v4(高低差)。字コンテ_立体戦闘_v4.md。座標はm、yawは度(0=+Y向き、正=左回り)。
高台(建物の屋上 高さ2.4m)にB、東の低い壁の陰にC。Aは柱に隠れ→死角(建物の足元)→壁を駆け上がってBを倒す→屋上から飛び膝でC。"""
import bpy, math
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

DUR = 23.0
H = 2.4                                   # 屋上の高さ(壁登りの動きが終わる足の高さ)
BLD = (-5.5, 3.5, 5.0, 9.5)               # 建物 x0,x1,y0,y1
PIL = [(-1.6, -4.0), (-6.0, -1.0)]         # 柱(0.9角)
WALL = (5.8, 6.2, -6.4, -3.62)            # WALL2と重ねない(天面のちらつき)             # Cの隠れる低い壁 x0,x1,y0,y1(高さ1.2)
WALL2 = (6.0, 8.8, -3.6, -3.2)            # 北側の壁(屋上のBからもCを隠す)
B_POS = (1.9, 6.1)
C_POS = (8.3, -4.6)                       # 立ち上がりで西へ0.8m動く。腕が壁にかからない距離
CX = (1.6, 1.9)                           # 壁から1.9m離す(飛び膝が壁沿いに落ちない)                           # Cが建物の下で構える位置
SEGS = dict(
    A=[dict(t0=0.0, clip="fast run", loop=True, at=(0.5, -17), yaw=0, goto=(-1.9, -10.7), dur=1.5),
       dict(t0=1.5, clip="quick roll to run", yaw=0, blend=0.1),
       dict(t0=2.8, clip="crouch looking around corner", yaw=0, blend=0.35),
       dict(t0=3.4, clip="duck and look around apprehensively", yaw=0, blend=0.25),      # 着弾に身をすくめる
       dict(t0=5.0, clip="crouched for cover against object", loop=True, yaw=0, blend=0.3),
       dict(t0=6.35, clip="crouched cover sneaking left", loop=True, goto=(-2.5, -4.25), dur=0.85, blend=0.3),
       dict(t0=7.2, clip="crouched for cover against object", yaw=0, blend=0.25),
       dict(t0=7.6, clip="fast run", loop=True, goto=(-3.0, -2.6), dur=0.6, blend=0.12),
       dict(t0=8.2, clip="fast run", loop=True, goto=(0.4, 4.3), dur=1.4, blend=0.15),
       dict(t0=9.6, clip="crouched for cover against object", loop=True, yaw=180, blend=0.35),
       dict(t0=10.1, clip="crouch looking around corner", loop=True, yaw=180, blend=0.4),      # 壁際で上と左右をうかがう(止め絵にしない)
       dict(t0=11.5, clip="fast run", loop=True, goto=(-1.2, 1.7), dur=0.65, blend=0.3),      # 足元に着弾(11.35)してから走り出す
       dict(t0=12.15, clip="fast run", loop=True, goto=(-3.4, 1.9), dur=0.45, blend=0.15),
       dict(t0=12.6, clip="sprint to wall climb to crouch idle", yaw=0, speed=0.8, blend=0.25),      # 壁へ直進
       dict(t0=14.4, clip="fast run", loop=True, goto=("near", "B", 0.7, 0.0), dur=1.0, z=H, blend=0.25),
       dict(t0=15.4, clip="punch combo", aim="B", z=H, blend=0.15),
       dict(t0=16.15, clip="mma idle", aim="B", z=H, blend=0.25),      # パンチの後は下がらず構えたまま詰める
       dict(t0=16.65, clip="mma kick", aim="B", z=H, blend=0.12),      # パンチ後の間を詰める
       dict(t0=17.95, clip="fast run", loop=True, goto=(CX[0] - 0.4, 3.45), dur=1.05, z=H, blend=0.2),      # Bが落ちたらすぐ縁へ走る      # Cへ0.3m寄せて膝を胸に当てる
       dict(t0=19.0, clip="flying knee punch combo", off=0.5, yaw=180, z=H, zto=0.0, zat=0.0, zdur=0.5, stop=1.2, blend=0.15),      # 跳ぶ部分から始めて、落下中に膝
       dict(t0=20.6, clip="mma idle", yaw=180, blend=0.4),
       dict(t0=21.4, clip="nervously looking around left to right -  loop", loop=True, yaw=200, blend=0.4)],
    B=[dict(t0=0.0, clip="shooting pistol", speed=0.08, off=1.0, at=B_POS, aim="A", z=H),
       dict(t0=9.4, clip="pistol walk", loop=True, goto=(0.4, 6.3), dur=0.7, z=H, blend=0.3),      # 縁から1m下がった所(庇で真下は見えない)
       dict(t0=10.1, clip="nervously looking around left to right -  loop", loop=True, yaw=180, z=H, blend=0.3),      # カット前から探す姿勢にしておく(カットで姿勢が合う)      # 遠くを探す(真下は見ない)
       dict(t0=11.6, clip="pistol walk", loop=True, goto=(2.4, 6.6), dur=1.5, z=H, blend=0.3),      # 反対側(東)を探しに行く
       dict(t0=13.1, clip="nervously looking around left to right -  loop", loop=True, yaw=-90, z=H, blend=0.3),      # 東を向く=登ってくるAに背中
       dict(t0=14.6, clip="shooting pistol", speed=0.08, off=1.0, aim="A", z=H, blend=0.25),      # 音で振り向いて構えかけたところへAが届く
       dict(t0=15.8, clip="standing react large from front", yaw=90, z=H, stop=0.3, blend=0.2),      # パンチの反動は小さく(後ろへ下がりすぎると次が届かない)
       dict(t0=17.0, clip="mma idle", yaw=90, z=H, blend=0.2),
       dict(t0=17.15, clip="standing react large from front", yaw=90, z=H, blend=0.12),      # 蹴られて2歩よろける
       dict(t0=17.75, clip="flying back death", yaw=90, z=H, zto=0.0, zat=0.25, zdur=0.7, blend=0.15)],      # 縁を越えてから2.4mを約0.7秒で落ちる      # かかとが縁を外れて落ちる
    C=[dict(t0=0.0, clip="crouched for cover against object", at=C_POS, yaw=90, z=-0.6),      # 伏兵: 頭を壁より下にして待つ
       dict(t0=4.5, clip="pistol kneeling idle", loop=True, aim="A", z=0.0, blend=0.35),      # Aが柱に背を預けたら銃を上げる
       dict(t0=5.8, clip="pistol kneel to stand", aim="A", blend=0.15),      # 狙いを付けてから立って撃つ      # 構えたまま膝つきから立つ
       dict(t0=6.4, clip="pistol idle", loop=True, aim="A", blend=0.2),      # Aが柱に背を預けたのを見て、まっすぐ立って構える
       dict(t0=7.9, clip="vault over box and hide", at=(7.6, -4.6), yaw=90, z=0.15, zto=0.0, zat=1.0, zdur=0.4, blend=0.3),      # 1mの壁は動きの箱より高いので体を15cm上げて越える      # 北側の壁(角)に脚が掛からないよう南へ      # 壁を越えて前へ出る
       dict(t0=9.5, clip="gun reload while walking", loop=True, goto=(5.0, -1.5), dur=1.9, blend=0.3),
       dict(t0=11.4, clip="pistol idle", loop=True, aim="A", blend=0.3),
       dict(t0=13.95, clip="pistol run", loop=True, goto=CX, dur=1.45, blend=0.3),
       dict(t0=15.4, clip="pistol idle", loop=True, aim="A", blend=0.3),
       dict(t0=17.35, clip="pistol idle", loop=True, aim="B", blend=0.25),
       dict(t0=18.05, clip="pistol idle", loop=True, aim="A", blend=0.2),
       dict(t0=19.55, clip="flying back death", yaw=0, stop=0.45, blend=0.03)],      # 飛び膝がとどめ
)
SHOTS_B = [0.6 + 0.6 * i for i in range(0, 8)] + [8.0, 8.6] + [14.95]      # 9.2秒はAが壁際=屋上の縁で射線が切れる(死角)ので撃たない      # 構えたら撃つ(突っ込むAの頭上へ外れる) 
SHOTS_C = [6.45 + 0.45 * i for i in range(0, 4)] + [11.35, 11.75, 12.7, 13.2, 13.55, 13.85] + [18.3, 18.5, 18.8, 19.15]      # 19.4は1m先を外すので撃たない      # 6.45: Aが柱の裏へ動き出した所を撃つ(外れる理由)
RELEASE = dict(B=16.02, C=19.58)                          # 銃が手から離れる時刻
HIPS = {}                                   # 描画ループが毎コマ入れる各人の腰の実位置
SHOOT_SEGS = ("shooting pistol", "pistol idle", "pistol kneeling idle", "pistol kneel to stand")


def build_set(box):
    global BVH
    x0, x1, y0, y1 = BLD
    gray, dark, warm = (0.31, 0.31, 0.34), (0.24, 0.24, 0.26), (0.50, 0.32, 0.16)
    obs = [box("set_bld", (x1 - x0, y1 - y0, H), ((x0 + x1) / 2, (y0 + y1) / 2, H / 2), gray)]
    obs.append(box("set_lip", (x1 - x0 + 0.1, 0.12, 0.12), ((x0 + x1) / 2, y0 - 0.0, H + 0.02), dark))   # 屋上の縁
    obs.append(box("set_eave", (2.4, 0.5, 0.1), (0.2, y0 - 0.25, H - 0.05), dark))      # Aの隠れ場所の上だけ(Bの撃つ位置の下に出すと自分の弾が当たる)   # Aの隠れ場所の上の庇(屋上から真下を隠す)
    for i, (x, y) in enumerate(PIL):
        obs.append(box(f"set_pil{i}", (0.9, 0.9, 3.4), (x, y, 1.7), dark))
    a0, a1, b0, b1 = WALL
    obs.append(box("set_wall", (a1 - a0, b1 - b0, 1.0), ((a0 + a1) / 2, (b0 + b1) / 2, 0.5), warm))
    a0, a1, b0, b1 = WALL2
    obs.append(box("set_wall2", (a1 - a0, b1 - b0, 1.0), ((a0 + a1) / 2, (b0 + b1) / 2, 0.5), warm))
    for i, (x, y) in enumerate(((-9.0, -8.0), (10.5, 6.0), (-10.0, 12.0))):
        box(f"bg{i}", (2.2, 1.6, 1.4), (x, y, 0.7), warm)
    # 弾の当たり判定(セットと床)
    verts, polys = [], []
    for o in obs:
        M = Matrix.Translation(o.location)      # matrix_worldはまだ更新前
        base = len(verts)
        verts += [M @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    verts += [Vector((-40, -40, 0)), Vector((40, -40, 0)), Vector((40, 40, 0)), Vector((-40, 40, 0))]
    polys.append([len(verts) - 4, len(verts) - 3, len(verts) - 2, len(verts) - 1])
    BVH = BVHTree.FromPolygons(verts, polys)


def lift(nm, t):
    """吹っ飛びの山を抑える(B=屋上から落ちる前に浮きすぎない、C=地面)"""
    for who, t0, amp, d in (("B", 17.75, -0.6, 0.9), ("C", 19.55, -0.25, 1.2)):
        if nm == who and t0 <= t <= t0 + d:
            return amp * math.sin(math.pi * (t - t0) / d)
    return 0.0


def setup(sc, world):
    import bmesh
    def emit(name, col, strength, shape):
        bm = bmesh.new()
        if shape == "ball": bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.5)
        else: bmesh.ops.create_cube(bm, size=1.0)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = strength
        b.inputs["Base Color"].default_value = (*col, 1)
        me.materials.append(m)
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.hide_render = True; return o
    global FX
    FX = {}
    for s in "BC":
        FX["flash" + s] = emit("flash" + s, (1.0, 0.75, 0.3), 40, "ball")
        FX["tr" + s] = emit("tr" + s, (1.0, 0.9, 0.6), 30, "box")
        FX["hit" + s] = emit("hit" + s, (1.0, 0.85, 0.55), 25, "ball")


def events(world):
    ev = []
    for s, ts in (("B", SHOTS_B), ("C", SHOTS_C)):
        for i, t in enumerate(ts): ev.append((t, s, i))
    return ev


def _muzzle(gun):
    return gun.matrix_world @ Vector((0, 0.17, 0.03))


def _roof_or_floor(p):
    x0, x1, y0, y1 = BLD
    return H + 0.05 if (x0 < p.x < x1 and y0 < p.y < y1) else 0.05


def effects(sc, t, world, rigs, guns, ev):
    pov = False                    # Bの目線カットは削除(走るカットを10.6秒まで延ばす)
    for o in sc.objects:
        if o.name.startswith("B_") or o.name == "rig_B": o.hide_render = pov
    a_pos = world["A"].root(t)[0]
    if "A" in HIPS:      # 跳んでいる最中は、足場の高さでなく実際の腰の高さで狙う
        h = HIPS["A"]; a_pos = Vector((h.x, h.y, max(a_pos.z, h.z - 1.0)))
    for s in "BC":
        gun = guns[s]
        if t >= RELEASE[s]:      # 手から離れた銃(屋上か床に落ちる)
            dt = t - RELEASE[s]
            o, yo = world[s].root(RELEASE[s])
            back = Quaternion((0, 0, 1), yo) @ Vector((0, -1.0, 0))
            fw = world["A"].root(RELEASE[s])[0] - o; fw.z = 0; fw.normalize(); rt = fw.cross(Vector((0, 0, 1)))      # AとBを結ぶ線の真横へ落とす(よろける足と重ならない)
            p = o + Vector((0, 0, 1.2)) + (back * 0.3 + rt * 2.4) * min(dt, 0.5) + Vector((0, 0, 0.8 * dt - 4.9 * dt * dt))      # 足元から離れた所へ落とす
            p.z = max(p.z, _roof_or_floor(p) + 0.03)
            k = min(dt, 0.5) / 0.5
            held = Matrix((rt, fw, Vector((0, 0, 1)))).transposed().to_4x4()      # 手で持つ向き(列=右・銃身・上)
            gun.matrix_world = Matrix.Translation(p) @ Matrix.Rotation(k * 2 * math.pi, 4, rt) @ Matrix.Rotation(k * math.pi / 2, 4, fw) @ held      # 回って落ち、銃身を軸に90度倒れて寝る
        fl, tr, hit = FX["flash" + s], FX["tr" + s], FX["hit" + s]
        fl.hide_render = tr.hide_render = hit.hide_render = True
        if t >= RELEASE[s]: continue
        for ts, who, i in ev:
            if who == s and 0 <= t - ts < 0.16:      # 0.16秒=弾が飛んで着弾が光るまで
                m = _muzzle(gun)
                tgt = a_pos + Vector((((i % 3) - 1) * 0.35, 0, 1.0 + (i % 2) * 0.4))
                d = tgt - m; d.z = 0; d.normalize()
                cov = BVH.ray_cast(m, (tgt - m).normalized(), (tgt - m).length - 0.4)      # Aが物陰なら、狙った弾は遮蔽物に当たる
                side = Vector((d.y, -d.x, 0)) * 0.8
                if side.dot(sc.camera.location - a_pos) > 0: side = -side      # 外れ弾はカメラと反対側を通す(画面でAを横切らない)
                miss = tgt + side + d * 0.6                      # 外れ弾はAの横から後ろへ抜ける(Aの手前を横切らない)
                if s == "B": miss.z = a_pos.z      # 撃ち下ろしも屋上でも、Aの足元の床に当てて火花を見せる      # 撃ち下ろしは足場、屋上の同じ高さでは頭上を抜ける
                else: miss.z = a_pos.z + (0.3 if a_pos.z < 0.5 else 1.0)      # 地上のAなら足元の地面へ。空中のAには体のすぐ横を抜ける
                if cov[0] is not None: miss = tgt
                d2 = (miss - m).normalized()
                loc, nrm, _, dist = BVH.ray_cast(m + d2 * 0.8, d2, 40.0)      # 銃口のすぐ前(屋上の縁)には当てない
                end = loc if loc is not None else m + d2 * 30
                fl.hide_render = t - ts >= 0.06; fl.location = m;      # 銃口の光は1〜2コマだけ
                fl.scale = (min(0.12, 0.025 * (m - sc.camera.location).length),) * 3   # カメラに近い銃口の光は小さく
                ln = (end - m).length; u = min(1.0, (t - ts) / 0.09)        # 弾は1.2mの光の筋で、2コマで着弾点まで飛ぶ
                head = m + d2 * (0.3 + (ln - 0.3) * u); tail = head - d2 * min(0.5, (head - m).length)      # 短い筋(長いと奥の物やAを横切って見える)
                tr.hide_render = ((head + tail) / 2 - sc.camera.location).length < 6.0 or not (7.9 <= t < 14.2 or 18.05 <= t < 19.75)      # 筋は撃ち下ろし・Cの追い撃ち・最後の撃ち上げだけ(他は画面上でAや柱に重なる)      # カメラ前の筋と、画面上でAや奥の柱に重なるカットでは筋を出さない(光と着弾だけ)
                tr.location = (head + tail) / 2
                tr.rotation_euler = d2.to_track_quat("Y", "Z").to_euler(); tr.scale = (0.02, (head - tail).length, 0.02)
                if loc is None and u >= 1.0: tr.hide_render = True      # 空へ抜けた弾は残さない(白い点になる)
                if loc is not None and u >= 1.0:
                    hit.hide_render = False; hit.location = loc; hit.scale = (min(0.12, 0.025 * (loc - sc.camera.location).length),) * 3


def camera(cam, t, world, look):
    A = world["A"].root(t)[0]; B = world["B"].root(t)[0]; C = world["C"].root(t)[0]
    def lerp(a0, a1, t0, t1): return a0 + (a1 - a0) * min(1, max(0, (t - t0) / (t1 - t0)))
    V = Vector
    if t < 1.5:      # Bの肩越し(後ろ上)から、走ってくるAを見下ろす
        d = A - B; d.z = 0; d.normalize(); r = V((d.y, -d.x, 0))
        if t < 0.75:      # Bの背中越しの引き: 屋上の縁と下の地面、走ってくるAで高さを見せる
            look(cam, B - d * 2.2 + r * 0.8 + V((0, 0, 1.6)), (A + V((0, 0, 0.6))) * 0.65 + V((B.x, 5.0, H)) * 0.35, 34)
        else:             # Bの右肩越しの寄り: 走ってくるAを大きく
            look(cam, B - d * 0.7 + r * 0.6 + V((0, 0, 1.75)), (A + V((0, 0, 0.8))) * 0.85 + V((B.x, 3.5, H)) * 0.15, 55)      # Bの右肩越し: 肩・屋上の縁・下のAを1枚に      # 屋上の縁を画面下に入れる
    elif t < 3.0:    # 地面すれすれから見上げ: 転がるAと、屋上のB
        look(cam, A + V((-4.5, -1.2, 0.25)), A + V((0, 4.0, 1.6)), 20)      # 西から(次の柱のカットと同じ側)
    elif t < 4.4:    # 柱の陰のA。弾が柱を削る
        look(cam, V((-4.8, -8.2, 1.1)), V((-0.6, -4.6, 1.0)), 30)      # 南西から。奥にCの壁を入れる
    elif t < 5.4:    # 伏兵: 壁の陰でしゃがむCの肩越しに、Bだけを警戒して背中を見せるA
        Cg = V((C_POS[0], C_POS[1], 0)); look(cam, Cg + V((2.0, 1.3, 1.3)), A + V((0, 0, 0.7)), 50)      # AをCの頭の右の空きに、大きく      # Cの立ち位置に固定(Cの高さ変化でカメラが跳ねない)
    elif t < 7.9:    # Cの肩越し(東から)に、柱のAを撃つ
        k = min(1, (t - 5.4) / 1.0); C = V((C_POS[0], C_POS[1], 0))
        look(cam, C + V((2.0 - 0.4 * k, 1.3 - 0.4 * k, 1.3 + 0.6 * k)), A + V((0, 0, 0.7 + 0.2 * k)), 50 - 20 * k)
    elif 8.3 <= t < 8.9:   # Cが壁を越えて前へ出る(次にCが映る位置への移動を見せる)
        look(cam, V((10.8, -5.8, 2.3)), V((2.5, -1.0, 1.0)), 24)      # Cの背中越し(東): 壁の向こうへ出る足は壁で隠れ、奥に走るAと屋上のB
    elif t < 10.6:   # 走るAを東から追う。屋上のBが撃ち下ろす
        look(cam, A + V((7.5, -1.5, 1.6)), A * 0.75 + B * 0.25 + V((0, 0, 1.2)), 26)
    elif False:      # (削除) Bの目
        look(cam, V((B.x, B.y + 0.3, H + 1.65)), V((B.x - 2.5, -1.5, 0.0)), 20)      # Bの頭の位置(B本体は隠す)
    elif t < 11.6:   # 足元から見上げ: 壁に張り付くAの真上でBが探す
        look(cam, V((2.6, 1.4, 0.25)), V((0.4, 4.7, 1.7)), 16)      # Aの横からあおる: 庇がBの視線を切る
    elif t < 12.2:   # Cの肩越し: 足元のAを撃つ
        look(cam, C + V((3.4, -1.2, 1.7)), (C * 0.3 + A * 0.7) + V((0, 0, 1.0)), 30)
    elif t < 14.2:   # 壁を駆け上がる(南東から追う)
        look(cam, V((3.2, -0.2, 1.6)), V((-3.4, 3.2, lerp(1.0, 2.6, 12.9, 14.2))), 30)      # 東から(前のCの肩越しと同じ側): Aは奥へ走って壁を登る      # 建物の外(y<3.5)、Cと同じ南東側
    elif t < 15.15:   # 屋上: Bが振り向いて撃つ、Aが突っ込む
        m = (A + B) / 2; m.z = H
        look(cam, m + V((1.2, -6.0, 1.4)), m + V((0, 0, 1.0)), 24)      # 左端に遠くの箱が入らない向き
    elif False:   # (削除) 下ではCが建物へ走る
        look(cam, C + V((3.2, -2.6, 0.9)), C + V((0, 2.0, 1.4)), 26)
    elif t < 17.95:   # 屋上の格闘(南東、屋上の高さ)。蹴りが当たるまで切らない
        m = (A + B) / 2
        e = V((3.5, m.y, m.z)); k = min(1, max(0, (t - 17.15) / 0.5))
        m2 = m * (1 - 0.4 * k) + e * 0.4 * k      # よろけ出したら東の縁へ寄せて、かかとと縁を入れる
        look(cam, m + V((0.5 + 0.8 * k, -4.6, 1.1)), m2 + V((0, 0, 0.9 - 0.4 * k)), 30)      # 南から: AとBを左右に並べる
    elif t < 19.0:   # Bが屋上から落ちる。下でCが見る
        look(cam, V((7.5, -1.5, 1.8)), V((2.9, 3.6, 1.8)), 22)      # 落ちるBと下のCを同じ画に
    elif t < 21.3:   # 屋上から飛び膝(東から真横、高さが分かる引き)
        look(cam, V((8.5, 2.0, 1.3)), V((1.3, 2.0, lerp(2.8, 1.0, 19.0, 19.5))), 24)      # 真横・低め: 膝と胸の接点を見せる
    elif t < 21.3:   # 決着(東から真横: AとCを左右に並べる)
        m = (A + C) / 2
        look(cam, m + V((4.6, 0.0, 1.3)), m + V((0, 0, 0.9)), 30)
    else:            # 引き上げ: 屋上と倒れた2人
        look(cam, V((lerp(7.5, 9.0, 21.3, 23.0), lerp(-3.5, -5.0, 21.3, 23.0), lerp(2.5, 6.0, 21.3, 23.0))), V((1.5, 3.5, 1.0)), 26)
