"""立体戦闘(A=素手 / B・C=拳銃)の時刻表。v3字コンテ。座標はm、yawは度(0=+Y向き、正=左回り)。
A: 走って近づく→ロール→B・Cの射線をくぐる→Bを殴り倒す→走ってCに飛び膝→Cを倒す"""
import bpy, math
from mathutils import Vector, Matrix, Quaternion

DUR = 30.0
B_POS, C_POS = (-2.58, 2.9), (3.5, 5.0)
SEGS = dict(
    A=[dict(t0=0.0, clip="fast run", loop=True, at=(0, -16), yaw=0, goto=(0, -10), dur=2.4),
       dict(t0=2.4, clip="pistol strafe (2)", blend=0.1),
       dict(t0=3.0, clip="pistol strafe", blend=0.1),
       dict(t0=3.6, clip="pistol jump (2)", blend=0.1),
       dict(t0=4.4, clip="fast run", loop=True, goto=(-1, -8), dur=1.5, blend=0.1),
       dict(t0=5.9, clip="pistol strafe", blend=0.1),
       dict(t0=6.5, clip="pistol strafe (2)", blend=0.1),
       dict(t0=7.1, clip="pistol jump (2)", blend=0.1),
       dict(t0=7.9, clip="fast run", loop=True, goto=(0, -3), dur=1.1, blend=0.1),
       dict(t0=9.0, clip="quick roll to run", yaw=22.6, blend=0.1),
       dict(t0=10.5, clip="punch combo", yaw=30, blend=0.2),
       dict(t0=12.7, clip="uppercut", blend=0.1),
       dict(t0=14.0, clip="pistol strafe", blend=0.1),
       dict(t0=14.6, clip="pistol strafe (2)", blend=0.1),
       dict(t0=15.2, clip="pistol jump (2)", blend=0.1),
       dict(t0=16.0, clip="fast run", loop=True, goto=("near", "C", 3.4, 0.45), dur=0.9, blend=0.1),
       dict(t0=16.9, clip="flying knee punch combo", blend=0.1),
       dict(t0=18.55, clip="punch combo", blend=0.2),
       dict(t0=20.8, clip="uppercut", blend=0.1),
       dict(t0=22.2, clip="mma idle", blend=0.3),
       dict(t0=23.4, clip="pistol run", loop=True, goto=(0.5, -2.5), dur=4.0, blend=0.3),
       dict(t0=27.4, clip="mma idle", blend=0.3)],
    B=[dict(t0=0.0, clip="mma idle", at=B_POS, yaw=-152.6),
       dict(t0=0.4, clip="shooting pistol", speed=0.08, off=0.9, blend=0.3),
       dict(t0=11.3, clip="standing react large from front", yaw=-151, blend=0.15),
       dict(t0=13.0, clip="flying back death", blend=0.1)],
    C=[dict(t0=0.0, clip="mma idle", at=C_POS, yaw=145),
       dict(t0=0.8, clip="shooting pistol", speed=0.05, off=0.9, blend=0.3),
       dict(t0=18.3, clip="disarmed", blend=0.05),
       dict(t0=19.6, clip="standing react large from front", yaw=-150, blend=0.15),
       dict(t0=21.2, clip="flying back death", blend=0.1)],
)
SHOTS_B = [0.9 + 0.7 * i for i in range(0, 15)]
SHOTS_C = [1.2 + 0.7 * i for i in range(0, 25)]
RELEASE = dict(B=11.6, C=18.6)                          # 銃が手から離れる時刻


def lift(nm, t):
    # 吹っ飛びの高さを抑える(空中の区間だけ下げる。なだらかに出入り)
    for who, t0 in (("B", 13.0), ("C", 21.2)):
        if nm == who and t0 <= t <= t0 + 1.4:
            u = (t - t0) / 1.4
            return -0.3 * math.sin(math.pi * u)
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


def events(world):
    ev = []
    for s, ts in (("B", SHOTS_B), ("C", SHOTS_C)):
        for t in ts: ev.append((t, s))
    return ev


def _muzzle(gun):
    return gun.matrix_world @ Vector((0, 0.17, 0.03))


def effects(sc, t, world, rigs, guns, ev):
    a_pos = world["A"].root(t)[0]
    for s in "BC":
        gun = guns[s]
        # 手から離れた銃
        if t >= RELEASE[s]:
            dt = t - RELEASE[s]
            o, _ = world[s].root(RELEASE[s])
            p = o + Vector((0.9, 0.7, 1.2)) + Vector((1.5, 1.0, 2.5)) * dt + Vector((0, 0, -4.9 * dt * dt))
            p.z = max(p.z, 0.05)
            gun.matrix_world = Matrix.Translation(p) @ Matrix.Rotation(min(dt, 0.6) * 9, 4, "X")
        # 発砲: 弾道はAの手前10〜30cmをかすめる向き(Aが動く先を外す)
        fl, tr = FX["flash" + s], FX["tr" + s]
        fl.hide_render = tr.hide_render = True
        if t >= RELEASE[s]: continue
        for ts, who in ev:
            if who == s and 0 <= t - ts < 0.16:
                m = _muzzle(gun)
                aim = a_pos + Vector((0.0, 0.0, 1.0))
                d = (aim - m)
                side = d.cross(Vector((0, 0, 1))).normalized() * 0.6
                end = m + (d + side).normalized() * 7
                fl.hide_render = False; fl.location = m; fl.scale = (0.35,) * 3
                mid = (m + end) / 2; ln = (end - m).length
                tr.hide_render = False; tr.location = mid
                tr.rotation_euler = (end - m).to_track_quat("Y", "Z").to_euler(); tr.scale = (0.03, ln, 0.03)


def camera(cam, t, world, look):
    A = world["A"].root(t)[0]; B = world["B"].root(t)[0]; C = world["C"].root(t)[0]
    up = Vector((0, 0, 1))
    def orbit(c, r, h, a0, a1, t0, t1, lens=32, z=1.0):
        u = (t - t0) / (t1 - t0); a = math.radians(a0 + (a1 - a0) * u)
        look(cam, c + Vector((math.cos(a) * r, math.sin(a) * r, h)), c + Vector((0, 0, z)), lens)
    if t < 2.4:
        u = t / 2.4; look(cam, Vector((1.0 - 2 * u, -22 + 2 * u, 6.0 - 1.5 * u)), Vector((0, -2, 1.0)) * 0.5 + A * 0.6, 28)
    elif t < 4.4:
        look(cam, A + Vector((3.2, -3.0, 1.6)), A + Vector((0, 1.0, 1.0)), 32)
    elif t < 6.0:
        look(cam, A + Vector((-1.2, -3.2, 1.5)), Vector((0, 3.5, 1.0)), 30)
    elif t < 9.0:
        S = B if t < 7.5 else C
        d = (S - A).normalized(); n = Vector((d.y, -d.x, 0))
        look(cam, A - d * 2.4 + n * 1.0 + Vector((0, 0, 1.5)), S + Vector((0, 0, 1.1)), 30)
    elif t < 10.5:
        look(cam, Vector((-3.5, -5.5, 0.5)) + A * 0.3, A + Vector((0, 1.5, 0.9)), 28)
    elif t < 14.0:
        ax = math.degrees(math.atan2(B.y - A.y, B.x - A.x)); orbit((A + B) / 2, 4.5, 1.9, ax + 90, ax + 125, 10.5, 14.0, 32)
    elif t < 16.0:
        look(cam, A + Vector((2.0, -3.5, 5.0)), A + Vector((0, 1.0, 0.5)), 30)
    elif t < 19.6:
        m = (A + C) / 2; d = (C - A).normalized(); n = Vector((d.y, -d.x, 0))
        look(cam, m + n * 6.0 + Vector((0, 0, 1.5)), m + Vector((0, 0, 1.0)), 26)
    elif t < 22.5:
        ax = math.degrees(math.atan2(C.y - A.y, C.x - A.x)); orbit((A + C) / 2, 4.5, 1.8, ax - 90, ax - 130, 19.6, 22.5, 32)
    elif t < 25.0:
        u = (t - 22.5) / 2.5
        look(cam, Vector((-4 + 6 * u, -11 + 2 * u, 5.5 - 1.5 * u)), Vector((0.5, 2.0, 0.6)), 38)
    else:
        look(cam, Vector((1.0, -7.0, 0.7)), A + Vector((0, 1.0, 0.9)), 38)
