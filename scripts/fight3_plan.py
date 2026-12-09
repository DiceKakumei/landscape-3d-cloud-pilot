"""立体戦闘(A=素手 / B・C=拳銃)の時刻表。v3字コンテ。座標はm、yawは度(0=+Y向き、正=左回り)。
A: 走って近づく→ロール→B・Cの射線をくぐる→Bを殴り倒す→走ってCに飛び膝→Cを倒す"""
import bpy, math
from mathutils import Vector, Matrix, Quaternion

DUR = 26.0
B_POS, C_POS = (-2.64, 2.98), (3.5, 5.0)
SEGS = dict(
    A=[dict(t0=0.0, clip="fast run", loop=True, at=(0, -16), yaw=0, goto=(-3, -12), dur=1.8),
       dict(t0=1.8, clip="fast run", loop=True, goto=(2.5, -9), dur=1.6, blend=0.15),
       dict(t0=3.4, clip="fast run", loop=True, goto=(-2.5, -6.5), dur=1.6, blend=0.15),
       dict(t0=5.0, clip="fast run", loop=True, goto=(2, -5), dur=1.5, blend=0.15),
       dict(t0=6.5, clip="fast run", loop=True, goto=(-1.5, -4), dur=1.4, blend=0.15),
       dict(t0=7.9, clip="fast run", loop=True, goto=(0, -3), dur=1.1, blend=0.15),
       dict(t0=9.0, clip="quick roll to run", yaw=22.6, blend=0.1),
       dict(t0=10.5, clip="punch combo", yaw=31, blend=0.2),
       dict(t0=11.9, clip="uppercut", blend=0.1),
       dict(t0=13.2, clip="fast run", loop=True, goto=(0.5, 0.3), dur=1.4, blend=0.2),
       dict(t0=14.6, clip="fast run", loop=True, goto=(-1.5, 1.0), dur=1.4, blend=0.15),
       dict(t0=16.0, clip="fast run", loop=True, goto=("near", "C", 3.4, 0.5), dur=0.9, blend=0.1),
       dict(t0=16.9, clip="flying knee punch combo", blend=0.1),
       dict(t0=18.55, clip="punch combo", blend=0.2),
       dict(t0=20.4, clip="mma idle", blend=0.3),
       dict(t0=21.8, clip="fast run", loop=True, goto=(-9, -1), dur=2.4, blend=0.3),
       dict(t0=24.2, clip="mma idle", blend=0.3)],
    B=[dict(t0=0.0, clip="mma idle", at=B_POS, yaw=-152.6),
       dict(t0=0.4, clip="shooting pistol", speed=0.08, off=0.9, aim="A", blend=0.3),
       dict(t0=11.2, clip="standing react large from front", yaw=-151, blend=0.15),
       dict(t0=12.5, clip="flying back death", blend=0.1)],
    C=[dict(t0=0.0, clip="mma idle", at=C_POS, yaw=145),
       dict(t0=0.8, clip="shooting pistol", speed=0.05, off=0.9, aim="A", blend=0.3),
       dict(t0=18.25, clip="standing react large from front", yaw=-150, blend=0.05),
       dict(t0=19.3, clip="flying back death", blend=0.1)],
)
SHOTS_B = [0.9 + 0.7 * i for i in range(0, 15)]
SHOTS_C = [1.2 + 0.7 * i for i in range(0, 25)]
RELEASE = dict(B=11.4, C=18.4)                          # 銃が手から離れる時刻


def lift(nm, t):
    # 吹っ飛びの高さを抑える(空中の区間だけ下げる。なだらかに出入り)
    for who, t0 in (("B", 12.5), ("C", 19.3)):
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
                g = (gun.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
                aim = a_pos + Vector((0.0, 0.0, 1.0))
                dist = max((aim - m).length, 1.0)
                side = 1.0 if (g.cross(aim - m)).z > 0 else -1.0
                ang = math.atan(0.9 / dist) * -side * 1.0      # Aの0.9m脇を通る向きへ銃口方向を回す
                R = Matrix.Rotation(ang, 3, "Z"); g2 = R @ g
                end = m + g2 * 14
                fl.hide_render = False; fl.location = m; fl.scale = (0.2,) * 3
                mid = (m + end) / 2; ln = (end - m).length
                tr.hide_render = False; tr.location = mid
                tr.rotation_euler = (end - m).to_track_quat("Y", "Z").to_euler(); tr.scale = (0.02, ln, 0.02)


def camera(cam, t, world, look):
    A = world["A"].root(t)[0]; B = world["B"].root(t)[0]; C = world["C"].root(t)[0]
    def side(c, r, h, ang, lens, z=1.0):      # 東(+X)側から。ang=0が真東。全編この側から撮る(進行方向が左→右で揃う)
        a = math.radians(ang)
        look(cam, c + Vector((math.cos(a) * r, math.sin(a) * r, h)), c + Vector((0, 0, z)), lens)
    def lerp(a0, a1, t0, t1): return a0 + (a1 - a0) * (t - t0) / (t1 - t0)
    if t < 1.2:
        u = t / 1.2; look(cam, Vector((1.0 - 2 * u, -22 + 2 * u, 6.0 - 1.5 * u)), Vector((0, -2, 1.0)) * 0.5 + A * 0.6, 28)
    elif t < 4.4:
        side(A + Vector((0, 1.0, 0)), 7, 1.6, lerp(-15, 10, 1.2, 4.4), 35)
    elif t < 6.0:
        side(A + Vector((0, 1.5, 0)), 6, 0.5, -15, 28, 0.9)
    elif t < 9.0:
        S = B if t < 7.5 else C
        m = (A + S) / 2
        look(cam, m + Vector((8.0, -1.0, 1.8)), m + Vector((0, 0, 1.0)), 22)
    elif t < 10.5:
        side((A + B) / 2, 6, 0.6, -15, 28, 0.9)
    elif t < 14.0:
        side((A + B) / 2, 5, 1.8, lerp(-15, 20, 10.5, 14.0), 32)
    elif t < 16.0:
        side(A + Vector((0, 0.8, 0)), 6, 2.4, -15, 30, 0.9)
    elif t < 21.6:
        side((A + C) / 2, lerp(6.5, 4.8, 16.0, 21.6), 1.6, lerp(-38, -20, 16.0, 21.6), 30)
    else:
        look(cam, Vector((8.0, -2.0, 1.8)), Vector((-3.0, 2.0, 0.8)), 26)
