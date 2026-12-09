"""立体戦闘v4(高低差)。字コンテ_立体戦闘_v4.md。座標はm、yawは度(0=+Y向き、正=左回り)。
高台(建物の屋上 高さ2.4m)にB、東の低い壁の陰にC。Aは柱に隠れ→死角(建物の足元)→壁を駆け上がってBを倒す→屋上から飛び膝でC。"""
import bpy, math
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

DUR = 27.0
H = 2.4                                   # 屋上の高さ(壁登りの動きが終わる足の高さ)
BLD = (-5.5, 3.5, 5.0, 9.5)               # 建物 x0,x1,y0,y1
PIL = [(-1.6, -4.0), (3.0, -1.2)]         # 柱(0.9角)
WALL = (5.8, 6.2, -6.4, -3.4)             # Cの隠れる低い壁 x0,x1,y0,y1(高さ1.2)
B_POS = (0.9, 5.5)
C_POS = (7.4, -4.6)

SEGS = dict(
    A=[dict(t0=0.0, clip="fast run", loop=True, at=(0.5, -17), yaw=0, goto=(-1.9, -11.6), dur=1.5),
       dict(t0=1.5, clip="quick roll to run", yaw=0, blend=0.1),
       dict(t0=2.8, clip="crouch looking around corner", yaw=0, blend=0.35),
       dict(t0=5.8, clip="crouched for cover against object", yaw=0, blend=0.3),
       dict(t0=7.4, clip="fast run", loop=True, goto=(-3.0, -2.6), dur=0.6, blend=0.25),
       dict(t0=8.0, clip="fast run", loop=True, goto=(0.4, 4.3), dur=1.4, blend=0.15),
       dict(t0=9.4, clip="crouched for cover against object", yaw=180, blend=0.35),
       dict(t0=11.5, clip="fast run", loop=True, goto=(-4.2, 2.4), dur=1.1, blend=0.2),
       dict(t0=12.6, clip="sprint to wall climb to crouch idle", yaw=0, blend=0.1),
       dict(t0=14.4, clip="crouch cover to standing ready", yaw=-90, z=H, blend=0.25),
       dict(t0=15.5, clip="fast run", loop=True, goto=("near", "B", 0.95, 0.0), dur=0.7, z=H, blend=0.2),
       dict(t0=16.2, clip="punch combo", aim="B", z=H, blend=0.15),
       dict(t0=18.2, clip="mma kick", aim="B", z=H, blend=0.15),
       dict(t0=19.4, clip="fast run", loop=True, goto=(1.6, 6.9), dur=0.6, z=H, blend=0.2),
       dict(t0=20.0, clip="flying knee punch combo", yaw=180, z=H, zto=0.0, zat=0.5, zdur=0.65, blend=0.15),
       dict(t0=21.65, clip="punch combo", aim="C", blend=0.2),
       dict(t0=23.6, clip="mma idle", blend=0.3)],
    B=[dict(t0=0.0, clip="mma idle", at=B_POS, yaw=180, z=H),
       dict(t0=0.3, clip="shooting pistol", speed=0.08, off=0.9, aim="A", z=H, blend=0.3),
       dict(t0=9.4, clip="nervously looking around left to right -  loop", yaw=170, z=H, blend=0.4),
       dict(t0=15.2, clip="shooting pistol", speed=0.08, off=0.9, aim="A", z=H, blend=0.3),
       dict(t0=16.5, clip="standing react large from front", aim="A", z=H, blend=0.1),
       dict(t0=17.9, clip="mma idle", aim="A", z=H, blend=0.3),
       dict(t0=18.65, clip="flying back death", yaw=90, z=H, zto=0.0, zat=0.35, zdur=0.6, blend=0.1)],
    C=[dict(t0=0.0, clip="crouched for cover against object", at=C_POS, yaw=90),
       dict(t0=4.2, clip="crouch cover to standing ready", yaw=90, blend=0.3),
       dict(t0=5.4, clip="shooting pistol", speed=0.05, off=0.9, aim="A", blend=0.3),
       dict(t0=7.9, clip="gun reload while walking", loop=True, goto=(3.6, -0.6), dur=3.5, blend=0.3),
       dict(t0=11.4, clip="shooting pistol", speed=0.05, off=0.9, aim="A", blend=0.3),
       dict(t0=14.0, clip="pistol run", loop=True, goto=(1.6, 3.6), dur=2.0, blend=0.3),
       dict(t0=16.0, clip="shooting pistol", speed=0.05, off=0.9, aim="A", blend=0.3),
       dict(t0=19.0, clip="shooting pistol", speed=0.05, off=0.9, aim="B", blend=0.25),
       dict(t0=20.2, clip="shooting pistol", speed=0.05, off=0.9, aim="A", blend=0.15),
       dict(t0=21.2, clip="standing react large from front", aim="A", blend=0.05),
       dict(t0=22.4, clip="flying back death", yaw=0, blend=0.1)],
)
SHOTS_B = [0.6 + 0.6 * i for i in range(0, 15)] + [15.75]
SHOTS_C = [5.6 + 0.5 * i for i in range(0, 5)] + [11.6 + 0.55 * i for i in range(0, 4)]
RELEASE = dict(B=16.6, C=21.4)                          # 銃が手から離れる時刻
SHOOT_SEGS = ("shooting pistol",)


def build_set(box):
    global BVH
    x0, x1, y0, y1 = BLD
    gray, dark, warm = (0.42, 0.42, 0.44), (0.24, 0.24, 0.26), (0.50, 0.32, 0.16)
    obs = [box("set_bld", (x1 - x0, y1 - y0, H), ((x0 + x1) / 2, (y0 + y1) / 2, H / 2), gray)]
    obs.append(box("set_lip", (x1 - x0 + 0.1, 0.12, 0.12), ((x0 + x1) / 2, y0 - 0.0, H + 0.02), dark))   # 屋上の縁
    for i, (x, y) in enumerate(PIL):
        obs.append(box(f"set_pil{i}", (0.9, 0.9, 3.4), (x, y, 1.7), dark))
    a0, a1, b0, b1 = WALL
    obs.append(box("set_wall", (a1 - a0, b1 - b0, 1.2), ((a0 + a1) / 2, (b0 + b1) / 2, 0.6), warm))
    for i, (x, y) in enumerate(((-9.0, -8.0), (10.5, 6.0), (-10.0, 12.0))):
        box(f"bg{i}", (2.2, 1.6, 1.4), (x, y, 0.7), warm)
    # 弾の当たり判定(セットと床)
    verts, polys = [], []
    for o in obs:
        M = o.matrix_world
        base = len(verts)
        verts += [M @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    verts += [Vector((-40, -40, 0)), Vector((40, -40, 0)), Vector((40, 40, 0)), Vector((-40, 40, 0))]
    polys.append([len(verts) - 4, len(verts) - 3, len(verts) - 2, len(verts) - 1])
    BVH = BVHTree.FromPolygons(verts, polys)


def lift(nm, t):
    for who, t0 in (("C", 22.4),):
        if nm == who and t0 <= t <= t0 + 1.4:
            u = (t - t0) / 1.4
            return -0.3 * math.sin(math.pi * u)
    return 0.0


def pitch(nm, t, world, g):
    """撃つ人の上体を、狙う相手の高さへ傾ける(角度, 向きの右手方向のyaw)"""
    if g["clip"] not in SHOOT_SEGS or not g.get("aim"): return None
    me = world[nm].root(t)[0]; tg = world[g["aim"]].root(t)[0]
    d = tg - me
    hz = max(Vector((d.x, d.y)).length, 0.5)
    ang = max(-0.6, min(0.6, math.atan2(d.z, hz)))
    y = math.atan2(-d.x, d.y)
    return ang, y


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
    a_pos = world["A"].root(t)[0]
    for s in "BC":
        gun = guns[s]
        if t >= RELEASE[s]:      # 手から離れた銃(屋上か床に落ちる)
            dt = t - RELEASE[s]
            o, yo = world[s].root(RELEASE[s])
            back = Quaternion((0, 0, 1), yo) @ Vector((0, -1.0, 0))
            p = o + Vector((0, 0, 1.3)) + back * 1.2 * dt + Vector((0, 0, 2.2 * dt - 4.9 * dt * dt))
            p.z = max(p.z, _roof_or_floor(p))
            gun.matrix_world = Matrix.Translation(p) @ Matrix.Rotation(min(dt, 0.6) * 9, 4, "X")
        fl, tr, hit = FX["flash" + s], FX["tr" + s], FX["hit" + s]
        fl.hide_render = tr.hide_render = hit.hide_render = True
        if t >= RELEASE[s]: continue
        for ts, who, i in ev:
            if who == s and 0 <= t - ts < 0.16:
                m = _muzzle(gun)
                tgt = a_pos + Vector((0, 0, 0.9))
                d = tgt - m; d.normalize()
                side = Vector((d.y, -d.x, 0)).normalized() * (0.7 if i % 2 else -0.7)
                d2 = (tgt + side + Vector((0, 0, -0.5 if s == "B" else 0.3)) - m).normalized()   # 外れ弾: 足元(B)か頭上(C)
                loc, nrm, _, dist = BVH.ray_cast(m + d2 * 0.3, d2, 40.0)
                end = loc if loc is not None else m + d2 * 30
                fl.hide_render = False; fl.location = m; fl.scale = (0.2,) * 3
                mid = (m + end) / 2; ln = (end - m).length
                tr.hide_render = False; tr.location = mid
                tr.rotation_euler = (end - m).to_track_quat("Y", "Z").to_euler(); tr.scale = (0.02, ln, 0.02)
                if loc is not None:
                    hit.hide_render = False; hit.location = loc; hit.scale = (0.25,) * 3


def camera(cam, t, world, look):
    A = world["A"].root(t)[0]; B = world["B"].root(t)[0]; C = world["C"].root(t)[0]
    def lerp(a0, a1, t0, t1): return a0 + (a1 - a0) * min(1, max(0, (t - t0) / (t1 - t0)))
    V = Vector
    if t < 1.5:      # Bの肩越しに見下ろす(屋上から)
        look(cam, B + V((1.0, 1.6, 1.5)), A + V((0, 0, 0.8)), 32)
    elif t < 3.0:    # 地面から見上げ: 転がるAと、屋上のB
        look(cam, A + V((5.5, 1.0, 0.4)), A * 0.6 + B * 0.4 + V((0, 0, 1.4)), 24)
    elif t < 5.4:    # 柱の陰のA。弾が柱を削る
        look(cam, V((2.6, -7.8, 1.0)), V((-1.6, -4.6, 1.0)), 30)
    elif t < 7.9:    # Cの肩越し(東から)に、柱のAを撃つ
        look(cam, C + V((1.4, -0.9, 1.6)), A + V((0, 0, 0.8)), 30)
    elif t < 9.6:    # 走るAを東から追う。屋上のBが撃ち下ろす
        look(cam, A + V((7.5, -1.5, 1.6)), A * 0.75 + B * 0.25 + V((0, 0, 1.2)), 26)
    elif t < 11.5:   # 死角: 足元のAと、真上で探すB
        look(cam, V((3.2, -0.4, 0.5)), V((0.6, 4.6, 2.0)), 24)
    elif t < 14.4:   # 壁を駆け上がる(東から真横)
        look(cam, V((3.0, lerp(1.6, 4.2, 11.5, 14.4), 1.6)), V((-4.2, lerp(2.6, 5.4, 11.5, 14.4), lerp(1.0, 2.6, 12.6, 14.2))), 26)
    elif t < 18.65:  # 屋上の格闘(南東、屋上の高さ)
        m = (A + B) / 2
        look(cam, m + V((3.6, -3.8, 1.2)), m + V((0, 0, 0.9)), 30)
    elif t < 20.0:   # Bが屋上から落ちる。下でCが見上げる
        look(cam, V((8.5, -1.0, 1.4)), V((2.6, 4.6, 1.6)), 26)
    elif t < 21.6:   # 屋上から飛び膝(東から真横、高さが分かる引き)
        look(cam, V((8.0, 4.4, 1.6)), V((1.6, 4.6, 1.6)), 24)
    elif t < 24.0:   # 決着
        m = (A + C) / 2
        look(cam, m + V((4.6, -1.2, 1.4)), m + V((0, 0, 0.9)), 30)
    else:            # 引き上げ: 屋上と倒れた2人
        look(cam, V(( lerp(6, 9, 24, 27), -6.5, lerp(2.5, 7.0, 24, 27))), V((0.5, 3.0, 1.0)), 24)
