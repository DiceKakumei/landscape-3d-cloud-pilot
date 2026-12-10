"""立体戦闘アニメ(A=素手、B・C=拳銃)。マネキン3体にMixamoの動き(回転)を移して描く。
実行: blender -b --python fight3.py -- <pack2のFBXフォルダ> <出力フォルダ> <mode> <分割番号> <コマ指定> <samples>
mode: probe=動きの長さ・移動量を表示 / test=Aの動きの確認コマ / render=本番(timelineはfight3_plan.py)
前=+Y(マネキンと同じ)。Mixamoは前=-Yなのでclipを180度回して読む。"""
import bpy, sys, os, math, glob, json
sys.path.append(os.path.dirname(__file__))
import mdl_mannequin as MQ
import cg_retarget as R
from mathutils import Vector, Quaternion, Matrix

FPS = 24
Z180 = Quaternion((0, 0, 1), math.pi)
BONES = dict(pelvis="Hips", spine="Spine1", neck="Neck", head="Head")
for s, side in (("L", "Left"), ("R", "Right")):
    for a, b in dict(upper_arm="Arm", forearm="ForeArm", hand="Hand", thigh="UpLeg", shin="Leg", foot="Foot").items():
        BONES[f"{a}.{s}"] = side + b
COLORS = dict(A=(0.80, 0.80, 0.82), B=(0.62, 0.14, 0.12), C=(0.14, 0.24, 0.62))


def load_all(folder):
    clips = {}
    for p in sorted(glob.glob(os.path.join(folder, "*.fbx"))):
        name = os.path.basename(p)[:-4].lower()
        clips[name] = R.load_clip(p, flip=True)
    return clips


def yaw_frame(f, yaw, anchor):
    """世界の向き(yaw、+Yが0)と位置(anchor)を、姿勢fに焼き込む。hipsは開始時の水平位置を原点にしてある前提"""
    Rz = Quaternion((0, 0, 1), yaw)
    return dict(q={k: Rz @ q for k, q in f["q"].items()}, hips=Rz @ f["hips"] + anchor, ankle=f["ankle"])


class Actor:
    """segs=[dict(t0, clip, speed, yaw, at, aim, loop, blend, zramp, gun)]。atの('rel', 相手, 時刻, dx, dy)で相手の位置から決める"""
    def __init__(self, name, segs, clips, world):
        self.name, self.segs, self.clips, self.world = name, segs, clips, world
        self.anchor = []   # 各segの(anchor, yaw)
        self.rest = None

    def resolve_seg(self, i):
        g = self.segs[i]
        c = self.clips[g["clip"]]
        h0 = c.at(g.get("off", 0.0))["hips"]      # 途中から始めるクリップは、その時点の腰を基準にする
        g["h0"] = Vector((h0.x, h0.y, 0))
        at = g.get("at")
        if at is None:
            a, y = self.root(g["t0"], upto=i)      # 前のsegの終端から続ける
        elif at[0] == "rel":
            _, who, tr, dx, dy = at
            o, yo = self.world[who].root(tr)
            a = o + Quaternion((0, 0, 1), yo) @ Vector((dx, dy, 0)); y = yo + math.pi
        else:
            a = Vector((at[0], at[1], 0)); y = 0.0
        if g.get("yaw") is not None: y = math.radians(g["yaw"])
        gt = g.get("goto")
        if gt is not None:      # 目標へ向かう。durで割った速さに、動きの速さを合わせる
            if gt[0] == "near":
                who, dist = gt[1], gt[2]
                o, _ = self.world[who].root(g["t0"] + g["dur"])
                d = (o - a); d.z = 0
                d.normalize()
                p = o - d * dist + Vector((-d.y, d.x, 0)) * (gt[3] if len(gt) > 3 else 0.0)
            else:
                p = Vector((gt[0], gt[1], 0))
            d = p - a; d.z = 0
            vel = c.at(c.dur)["hips"] - c.at(0)["hips"]; vel.z = 0   # ループ動作の1周ぶんの移動
            y = math.atan2(-d.x, d.y) - math.atan2(-vel.x, vel.y)      # 横歩きの動きでも、進む向きを目標へ合わせる
            g["speed"] = d.length / (vel.length / c.dur * g["dur"])
        a = Vector((a.x, a.y, 0))     # 高さはsegzで別に足す
        g["a"], g["y"] = a, y

    def seg_at(self, t, upto=None):
        k = 0
        for i, g in enumerate(self.segs if upto is None else self.segs[:upto]):
            if g["t0"] <= t and "a" in g: k = i
        return k

    def local(self, g, t):
        c = self.clips[g["clip"]]
        lt = max(0.0, (t - g["t0"]) * g.get("speed", 1.0)) + g.get("off", 0.0)
        f = c.at(lt, loop=g.get("loop", False))
        if g.get("stop") is not None and lt > g["stop"]:     # 当たった後は前へ進ませない(相手にめり込まない)
            h = c.at(g["stop"])["hips"]
            f = dict(f); f["hips"] = Vector((h.x, h.y, f["hips"].z))
        return f, c

    def frame(self, g, t):
        f, c = self.local(g, t)
        f = dict(f); f["hips"] = f["hips"] - g["h0"]
        y = g["y"]
        if g.get("aim"):
            tgt, _ = self.world[g["aim"]].root(t)
            d = tgt - g["a"]
            y = math.atan2(-d.x, d.y)
        return yaw_frame(f, y, g["a"]), c

    def root(self, t, upto=None, noaim=False):
        """t秒の腰の位置(水平)と向き。upto=その番号の手前までのsegで評価"""
        k = self.seg_at(t, upto)
        g = self.segs[k]
        f, c = self.local(g, t)
        hips = f["hips"] - g["h0"]
        y = g["y"]
        if g.get("aim") and not noaim:       # frame()と同じ向きで位置を出す(相手側は向き固定で、互いの参照を止める)
            tgt, _ = self.world[g["aim"]].root(t, noaim=True)
            d = tgt - g["a"]
            y = math.atan2(-d.x, d.y)
        Rz = Quaternion((0, 0, 1), y)
        p = Rz @ hips + g["a"]
        return Vector((p.x, p.y, self.segz(g, t))), y

    @staticmethod
    def segz(g, t):
        """足場の高さ。z=始め、zto=終わり、zat=開始の遅れ、zdur=かける時間、zease=fall(重力)/rise/lin"""
        z0 = g.get("z", 0.0)
        if "zto" not in g: return z0
        u = min(1.0, max(0.0, (t - g["t0"] - g.get("zat", 0.0)) / g["zdur"]))
        e = g.get("zease", "fall")
        p = u * u if e == "fall" else (1 - (1 - u) ** 2 if e == "rise" else u)
        return z0 + (g["zto"] - z0) * p

    def pose(self, t):
        k = self.seg_at(t)
        g = self.segs[k]
        fr, c = self.frame(g, t)
        z = self.segz(g, t)
        if k > 0:
            b = g.get("blend", 0.15)
            if t - g["t0"] < b:
                w = (t - g["t0"]) / b; w = w * w * (3 - 2 * w)
                fp, _ = self.frame(self.segs[k - 1], t)
                fr = R.mix(fp, fr, w)
                z = self.segz(self.segs[k - 1], t) * (1 - w) + z * w
        fr = dict(fr); fr["z"] = z
        return fr, g


def build_actor(name, objs_cache):
    objs, arm = MQ.build()
    arm.name = f"rig_{name}"
    for o in objs:
        o.name = f"{name}_{o.name}"
        for m in o.data.materials:
            pass
    # 色: 体の材質をコピーして色を変える
    for o in objs:
        for i, m in enumerate(o.data.materials):
            if m:
                m2 = m.copy(); m2.name = f"{name}_skin"
                nt = m2.node_tree
                bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
                mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
                mx.inputs[7].default_value = (*COLORS[name], 1)
                src = bs.inputs["Base Color"]
                if src.links: nt.links.new(src.links[0].from_socket, mx.inputs[6])
                else: mx.inputs[6].default_value = src.default_value
                nt.links.new(mx.outputs[2], src)
                o.data.materials[i] = m2
    return objs, arm


def make_gun(name):
    import bmesh
    mat = bpy.data.materials.new(f"{name}_gun"); mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.04, 0.04, 0.045, 1)
    mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95      # 日の照り返しが白い点に見えるのを防ぐ
    parts = []
    for nm, size, loc in (("slide", (0.045, 0.26, 0.05), (0, 0.08, 0.04)), ("grip", (0.045, 0.07, 0.12), (0, -0.02, -0.03))):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        bmesh.ops.translate(bm, vec=loc, verts=bm.verts)
        me = bpy.data.meshes.new(f"{name}_{nm}"); bm.to_mesh(me); bm.free(); me.materials.append(mat)
        o = bpy.data.objects.new(f"{name}_{nm}", me); bpy.context.scene.collection.objects.link(o); parts.append(o)
    for p in parts[1:]: p.parent = parts[0]
    return parts[0]


def place_gun(gun, arm, side="R"):
    """銃身は前腕の向き、グリップは手のひらの中に。手の甲側(上)は世界の上"""
    pb = arm.pose.bones
    h, fa = pb[f"hand.{side}"], pb[f"forearm.{side}"]
    W = arm.matrix_world
    wr, tip = W @ h.head, W @ h.tail
    el = W @ fa.head
    f = (wr - el).normalized()
    up = Vector((0, 0, 1)) - f * f.z
    if up.length < 1e-3: up = Vector((0, 1, 0))
    up.normalize(); x = f.cross(up).normalized()
    palm = wr + (tip - wr).normalized() * 0.045
    gun.matrix_world = Matrix.Translation(palm + up * 0.03) @ Matrix((x, f, up)).transposed().to_4x4()


def aim_fix(rig, W, P, hips, tgt, k=1.0):
    """撃つ動きは体と銃の向きがずれているので、右の前腕の向きを測って相手へ合わせる(腰を軸に回し、背骨から上を上下に傾ける)"""
    f = P["hand.R"] - P["forearm.R"]
    d = tgt - P["hand.R"]
    hd = Vector((d.x, d.y)).length
    kp = k * min(1.0, max(0.0, (hd - 0.6) / 1.2))      # 相手が手の届く距離にいる時は上下の補正を弱める(真下へ体を折らない)。左右はそのまま
    dy = math.atan2(d.y, d.x) - math.atan2(f.y, f.x)
    dy = ((dy + math.pi) % (2 * math.pi) - math.pi) * k * min(1.0, max(0.0, (hd - 0.2) / 0.6))      # 相手が真上近くだと左右の向きが不安定になるので弱める
    Rz = Quaternion((0, 0, 1), dy)
    piv = P[rig.hip].copy()
    W = {n: Rz @ q for n, q in W.items()}
    P = {n: piv + Rz @ (p - piv) for n, p in P.items()}
    f = P["hand.R"] - P["forearm.R"]
    d = tgt - P["hand.R"]
    cur = math.atan2(f.z, Vector((f.x, f.y)).length)
    want = math.atan2(d.z, Vector((d.x, d.y)).length)
    ang = max(-1.2, min(1.2, want - cur)) * kp      # 頭上のAも狙えるように
    k = Vector((f.y, -f.x, 0)).normalized()
    W, P = rig.adjust(W, P, {}, {"spine": Quaternion(k, ang)})
    return W, P


def curl(arm, closed):
    for s in "LR":
        MQ.curl(arm, s, closed.get(s, 20), thumb=30)


def stage():
    import bmesh
    sc = bpy.context.scene

    def box(name, size, loc, color):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        m = bpy.data.materials.new(name); m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
        me.materials.append(m)
        o = bpy.data.objects.new(name, me); o.location = loc; sc.collection.objects.link(o); return o
    box("floor", (60, 60, 0.2), (0, 0, -0.1), (0.30, 0.31, 0.33))
    import fight4_plan as PLAN
    PLAN.build_set(box)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.35, 0.40, 0.50, 1); bg.inputs["Strength"].default_value = 0.4
    for nm, e, col, rx, rz in (("key", 3.2, (1.0, 0.95, 0.88), 48, 150), ("fill", 0.3, (0.8, 0.85, 1.0), 65, 30)):
        l = bpy.data.lights.new(nm, "SUN"); l.energy = e; l.color = col; l.angle = math.radians(6)
        o = bpy.data.objects.new(nm, l); o.rotation_euler = (math.radians(rx), 0, math.radians(rz)); sc.collection.objects.link(o)


def setup_render(samples):
    sc = bpy.context.scene; r = sc.render
    r.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 32
    sc.view_settings.view_transform = "Standard"; r.resolution_x, r.resolution_y = 960, 540; r.fps = FPS


def look(cam, pos, tgt, lens=40):
    cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    folder, out, mode, part, frames, samples = argv[0], argv[1], argv[2], int(argv[3]), argv[4], int(argv[5])
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clips = load_all(folder)
    if mode == "probe":
        objs, arm = MQ.build(); rig = R.Rig(arm, BONES)
        for n, c in clips.items():
            k = rig.leg / c.leg
            f0 = c.frames[0]
            print("K", n, "k=%.3f" % k, "dur=%.2f" % c.dur)
            print("TZ", n, [(round(i / 4, 2), round((c.at(i / 4)["hips"].y - f0["hips"].y) * k, 2), round(c.at(i / 4)["hips"].z * k, 2),
                             round(c.at(i / 4)["ankle"]["L"] * k, 2), round(c.at(i / 4)["ankle"]["R"] * k, 2)) for i in range(0, int(c.dur * 4) + 1)])
        return
    if mode == "probe_old":
        for n, c in clips.items():
            f0, f1 = c.frames[0], c.frames[-1]
            tr = f1["hips"] - f0["hips"]
            top = max(fr["ankle"]["L"] for fr in c.frames); topR = max(fr["ankle"]["R"] for fr in c.frames)
            if n in ("flying knee punch combo", "punch combo", "uppercut", "quick roll to run"):
                print("TL", n, [(round(i / 6, 2), round(c.at(i / 6)["hips"].y - f0["hips"].y, 2), round(c.at(i / 6)["ankle"]["L"], 2), round(c.at(i / 6)["ankle"]["R"], 2)) for i in range(0, int(c.dur * 6) + 1)])
            print("CLIP", n, "秒", round(c.dur, 2), "移動(x,y,z)", [round(v, 2) for v in tr], "足の最高m", round(max(top, topR), 2), "腰高さ(始め)", round(f0["hips"].z, 2))
        return
    sys.path.append(os.path.dirname(__file__))
    import fight4_plan as PLAN
    if mode == "trace":
        world = {}
        for nm in "ABC": world[nm] = Actor(nm, PLAN.SEGS[nm], clips, world)
        order = sorted(((g["t0"], nm, i) for nm in "ABC" for i, g in enumerate(world[nm].segs)))
        for _, nm, i in order: world[nm].resolve_seg(i)
        prev = {}
        for n in range(1, int(PLAN.DUR * FPS) + 1):
            t = (n - 1) / FPS
            for nm in "ABC":
                fr, g = world[nm].pose(t)
                p = Vector((fr["hips"].x, fr["hips"].y, fr["hips"].z + fr["z"]))
                if nm in prev and (p - prev[nm]).length > 0.45:
                    print("JUMP", nm, "t=%.2f" % t, "frame", n, "m=%.2f" % (p - prev[nm]).length, g["clip"], [round(v, 2) for v in prev[nm]], "->", [round(v, 2) for v in p])
                prev[nm] = p
            if n % 12 == 1: print("POS t=%.1f" % t, {nm: [round(v, 1) for v in world[nm].root(t)[0]] for nm in "ABC"})
        return
    stage(); setup_render(samples)
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    world = {}
    rigs, guns = {}, {}
    for nm in "ABC":
        objs, arm = build_actor(nm, None)
        rigs[nm] = (R.Rig(arm, BONES), arm)
        if nm != "A": guns[nm] = make_gun(nm)
    for nm in "ABC":
        world[nm] = Actor(nm, PLAN.SEGS[nm], clips, world)
    order = sorted(((g["t0"], nm, i) for nm in "ABC" for i, g in enumerate(world[nm].segs)))
    for _, nm, i in order: world[nm].resolve_seg(i)
    FR = PLAN.DUR * FPS
    todo = [int(x) for x in frames.split(",")] if frames else range(int(FR * part / 16) + 1, int(FR * (part + 1) / 16) + 1)
    PLAN.setup(sc, world)
    ev = PLAN.events(world)
    for n in todo:
        t = (n - 1) / FPS
        sc.frame_set(1)
        HIPS = {}
        PLAN.HIPS = HIPS
        for nm in "ABC":
            rig, arm = rigs[nm]
            fr, g = world[nm].pose(t)
            W, hips, P = rig.pose(clips[g["clip"]], fr)
            # 照準の補正は動きの切り替え(blend)の間に入れ/抜きする(1コマで姿勢が飛ばないように)
            segs = world[nm].segs; ki = segs.index(g); bl = g.get("blend", 0.15)
            w = min(1.0, max(0.0, (t - g["t0"]) / bl)) if ki > 0 else 1.0
            ag, kw = None, 0.0
            if g["clip"] in PLAN.SHOOT_SEGS and g.get("aim"):
                gp = segs[ki - 1] if ki > 0 else None
                ag, kw = g["aim"], (1.0 if gp and gp["clip"] in PLAN.SHOOT_SEGS and gp.get("aim") else w)      # 撃つ→撃つの切り替えでは補正を抜かない
            elif ki > 0 and w < 1.0:
                gp = segs[ki - 1]
                if gp["clip"] in PLAN.SHOOT_SEGS and gp.get("aim"): ag, kw = gp["aim"], 1.0 - w
            if ag and kw > 0:
                dz = PLAN.lift(nm, t) + fr["z"]      # 姿勢は地面基準なので、相手の位置から自分の高さ(屋上など)を引く
                tp = HIPS[ag] + Vector((0, 0, 0.1)) if ag in HIPS else world[ag].root(t)[0] + Vector((0, 0, 1.0))      # 相手の実際の腰(跳んでいる最中も)を狙う
                if nm == "B" and tp.z < 1.5: tp = tp - Vector((0, 0, 0.6))      # Bの撃ち下ろしは着弾点(足元)へ
                W, P = aim_fix(rig, W, P, hips, tp - Vector((0, 0, dz)), kw)
            hips.z += PLAN.lift(nm, t) + fr["z"]
            HIPS[nm] = P[rig.hip] + Vector((0, 0, PLAN.lift(nm, t) + fr["z"]))      # 腰の実位置(Pは地面基準)
            rig.apply(W, hips)
            curl(arm, dict(L=(75 if nm == "A" else 55), R=(85 if nm == "A" else 80)))
        bpy.context.view_layer.update()
        for nm, gun in guns.items(): place_gun(gun, rigs[nm][1])
        PLAN.camera(cam, t, world, look)
        PLAN.effects(sc, t, world, rigs, guns, ev)
        if mode == "aim":
            for who in "BC":
                bp, yw = world[who].root(t)
                d = world["A"].root(t)[0] - bp; d.z = 0; d.normalize()
                rt = Vector((d.y, -d.x, 0))     # Aへの線の右手側から真横に撮る
                look(cam, bp + rt * 3.2 + Vector((0, 0, 1.2)), bp + Vector((0, 0, 1.2)), 40)
                sc.render.filepath = os.path.abspath(f"{out}/a{who}{n:04d}.png"); bpy.ops.render.render(write_still=True)
            continue
        if mode == "hands":
            c0 = guns["B"].matrix_world.translation
            for k, d in enumerate(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))):
                look(cam, c0 + Vector(d) * 0.55 + Vector((0.001, 0.001, 0)), c0, 70)
                sc.render.filepath = os.path.abspath(f"{out}/h{n:04d}_{k}.png"); bpy.ops.render.render(write_still=True)
            continue
        sc.render.filepath = os.path.abspath(f"{out}/f{n:04d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
