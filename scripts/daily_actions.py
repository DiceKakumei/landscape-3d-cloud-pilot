# 日常動作の定義。daily.py から exec する(daily_lib.py の名前を使う)。座標は m、前=-Y、キャラの左=+X。
ACTS = {}
def action(title, dur):
    def deco(fn):
        def make():
            a = Act(fn.__name__, title, dur); fn(a); return a
        ACTS[fn.__name__] = make; return fn
    return deco
DOWN = (0, 0, -1); FWD = (0, -1, 0); UP = (0, 0, 1)
def mir(v): return (-v[0], v[1], v[2])
def c(x, y, z): return ("c", (x, y, z))            # 胸の座標
def h(x, y, z): return ("h", (x, y, z))            # 頭の座標(口は (0,-.095,1.497))
def w(x, y, z): return ("w", (x, y, z))            # 世界
def p(x, y, z): return ("p", (x, y, z))            # 腰の座標
def o(fr, f, n): return (fr, f, n)                 # 手の向き
def box(sz, loc, col, rot=(0, 0, 0)): return ("box", sz, loc, col, rot)
def cyl(sz, loc, col, rot=(0, 0, 0)): return ("cyl", sz, loc, col, rot)
def tube(sz, loc, col, rot=(0, 0, 0)): return ("tube", sz, loc, col, rot)
def ball(sz, loc, col): return ("ball", sz, loc, col)
def table(a, name, x, y, top, wdt=.9, dep=.5, col="wood"):
    legs = [box((.045, .045, top - .03), (sx * (wdt / 2 - .05), sy * (dep / 2 - .05), (top - .03) / 2), col) for sx in (-1, 1) for sy in (-1, 1)]
    return a.prop(Prop(name, [box((wdt, dep, .03), (0, 0, top - .015), col)] + legs, (x, y, 0)))
def chair(a, x=0, y=.27, seat=.46, name="chair"):
    parts = [box((.40, .36, .035), (0, 0, seat - .018), "wood"), box((.40, .035, .36), (0, .19, seat + .30), "wood")]
    parts += [box((.035, .035, seat), (sx * .17, sy * .15, seat / 2), "dark") for sx in (-1, 1) for sy in (-1, 1)]
    parts += [box((.035, .035, .50), (sx * .17, .19, seat + .20), "dark") for sx in (-1, 1)]
    return a.prop(Prop(name, parts, (x, y, 0)))
SIT = dict(pos=(0, .22, -.335), fL=(.075, -.13, .14), fR=(-.075, -.13, .14), hrot=(-3, 0, 0))
LAP = dict(hL=w(.10, .09, .70), hR=w(-.10, .09, .70), eL=(.8, .45, -.4), eR=(-.8, .45, -.4),
           oL=o("w", (-.35, -1, -.1), (0, 0, -1)), oR=o("w", (.35, -1, -.1), (0, 0, -1)))
def seated(a, **kw): d = dict(SIT); d.update(kw); a.k(0, **d)
def walk(a, t0, start, end, n, T=.55, z=0.0):
    """start から end まで n 歩(腰も運ぶ)。向きは変えない。戻り値は終わる時刻"""
    s = Vector((start[0], start[1], 0)); e = Vector((end[0], end[1], 0)); d = (e - s) / n; side = "L"
    a.hold(t0, "pos")
    for i in range(n + 1):
        prog = min(i + .5, n); tgt = s + d * prog; sx = .06 if side == "L" else -.06
        a.step(side, t0 + i * T + .05, t0 + (i + 1) * T, (tgt.x + sx, tgt.y + .03, .14 + z))
        a.k(t0 + (i + .75) * T, pos=(s.x + d.x * min(i + .5, n), s.y + d.y * min(i + .5, n), -.035 + z))
        side = "R" if side == "L" else "L"
    end_t = t0 + (n + 1) * T; a.k(end_t + .2, pos=(e.x, e.y, z)); return end_t + .2

# ===== あいさつ・反応 =====
# ===== 持ち方 (u=指先, t=親指側, p=手のひら側) =====
GR = {k: Grip(k, **d) for k, d in json.load(open(os.path.join(HERE, "daily_grips.json"))).items()}     # 位置と指の目標は数値探索の結果
def aim(x=None, z=None, up=(0, 0, 1)):
    """物の x 軸(または z 軸)を向ける回転。もう一方の軸は up に近い向き"""
    a = Vector(x or z).normalized(); b = Vector(up); b = (b - a * b.dot(a)).normalized()
    cols = (a, b.cross(a), b) if x else (b, a.cross(b), a)
    return Matrix(cols).transposed()
def rolled(G, x, f_want):
    """物の x 軸を x に向け、軸まわりの回りは指先が f_want に一番近くなる向きにする(手首が無理をしない)"""
    base = aim(x=x); x = Vector(x).normalized(); rf = Vector((1 if G.side == "L" else -1, 0, 0))
    return max((Matrix.Rotation(math.radians(d), 3, x) @ base for d in range(0, 360, 5)), key=lambda M: (M @ G.R.inverted() @ rf).dot(Vector(f_want).normalized()))
def deg(M): return tuple(math.degrees(v) for v in M.to_euler("XYZ"))
# コップ: 親指と人差し指・中指・薬指の4本で持ち、小指は立てない。指先はやや斜め下
CUP = Grip("cup", "R", (.094, .058, .062), {"x": (.978, .21, 0), "z": (-.21, .978, 0)}, {},          # 案A: 実写(Pixabay 9830、36-49秒)の MediaPipe 角度。位置は scratchpad/A/fitpos の最小二乗
           video={"index": (0, 0, 31, 30), "middle": (41, 0, 46, 22), "ring": (62, 0, 51, 16), "pinky": (49, 0, 27, 26), "thumb": (17, 17, 0, 32, 10)})
CUP_PARTS = [("tube", (.062, .062, .095), (0, 0, 0), "white")]
def cup_at_mouth(tilt, up=0.0):                           # 縁が口に当たる位置。tilt=顔の方へ傾ける角度
    R = RX(-tilt) @ RZ(-45); rim = Vector((-.004, -.114, 1.488 + up))
    return CUP.key("h", rim - RX(-tilt) @ Vector((0, .031, .0475)), R)
# スマホ: 手のひらと指全体で支え、4本を反対の側面へ回し、親指で画面を操作する
_PH = dict(pos=(.057, -.006, .030), axes={"y": (-.335, -.153, .930), "z": (.529, .849, 0)})
_PH4 = {"index": (.097, .024, .032), "middle": (.099, .004, .032), "ring": (.095, -.016, .032), "pinky": (.083, -.036, .032)}
_PHW = dict(thumb=.5, index=.2, middle=.2, ring=.2, pinky=.15)
PHONE_VIEW = Grip("phone_view", "R", tips=dict(_PH4, thumb=(.045, .006, .046)), w=_PHW, **_PH)
PHONE_EAR = Grip("phone_ear", "R", tips=dict(_PH4, thumb=(.037, .043, .038)), w=_PHW, **_PH)    # 通話中は親指を側面へ
# 錠剤: 親指と人差し指でつまむ
PILL = GR["pill"]

@action("待機(呼吸・まばたき)", 6.0)
def idle(a):
    for t in (0, 3.0, 6.0): a.k(t, bend=0.0, pos=(0, 0, 0), look=(0, 0, 0))
    a.k(1.5, bend=-2.0, pos=(.008, 0, .002), look=(-1, 4, 2)); a.k(4.5, bend=-2.0, pos=(-.008, 0, .002), look=(1, -4, -2))
    a.f(0, 微笑み=.3); a.f(6, 微笑み=.3)
@action("手を振る", 4.0)
def wave(a):
    up = dict(hR=c(-.30, -.12, 1.47), oR=o("c", (-.15, -.1, 1), (0, -1, 0)), gR=0.0, eR=(-.6, .1, -.8))
    a.hold(.2, "hR", "oR", "gR", "eR", "look"); a.k(.9, look=(-3, -8, -6), **up)
    for i, t in enumerate((1.2, 1.55, 1.9, 2.25, 2.6, 2.95)):
        x = -.36 if i % 2 else -.24; a.k(t, hR=c(x, -.13, 1.47), oR=o("c", (-.55 if i % 2 else .25, -.1, 1), (0, -1, 0)))
    a.k(3.1, **up); a.k(3.9, hR=HANG_R, oR=None, gR=.3, eR=DEFAULT["eR"], look=(0, 0, 0))
    a.f(0, 笑顔=0); a.f(.8, 笑顔=1); a.f(3.2, 笑顔=1); a.f(3.9, 笑顔=0)
@action("おじぎ", 3.6)
def bow(a):
    front = dict(hL=p(.035, -.15, 1.055), hR=p(-.02, -.16, 1.045), oL=o("p", (-.55, -.1, -.8), (0, 1, 0)), oR=o("p", (.55, -.1, -.8), (0, 1, 0)), gL=.1, gR=.1)
    a.k(0, **front); a.k(.5, hrot=(0, 0, 0), bend=0.0, look=(0, 0, 0), pos=(0, 0, 0))
    a.k(1.4, hrot=(26, 0, 0), bend=14.0, look=(6, 0, 0), pos=(0, .06, -.012)); a.k(2.1, hrot=(26, 0, 0), bend=14.0, look=(6, 0, 0), pos=(0, .06, -.012))
    a.k(3.1, hrot=(0, 0, 0), bend=0.0, look=(0, 0, 0), pos=(0, 0, 0)); a.k(3.6, **front)
    a.f(0, まばたき=0); a.f(1.1, まばたき=0); a.f(1.45, まばたき=1); a.f(2.2, まばたき=1); a.f(2.6, まばたき=0); a.blink = False; a.f(0, 微笑み=.5); a.f(3.6, 微笑み=.5)
@action("うなずく", 2.6)
def nod(a):
    for t, v in ((.3, 0), (.6, 17), (.9, -2), (1.2, 15), (1.55, 0)): a.k(t, look=(v, 0, 0), bend=v * .12)
    a.f(0, 微笑み=.6); a.f(2.6, 微笑み=.6); a.cam = dict(center=(0, 0, 1.3), scale=.9)
@action("首を振る(いいえ)", 2.8)
def shake(a):
    for t, v in ((.3, 0), (.65, 22), (1.1, -22), (1.55, 20), (1.95, -12), (2.4, 0)): a.k(t, look=(4, v, 0))
    a.f(0, 悲しみ=.6); a.f(2.8, 悲しみ=.6); a.cam = dict(center=(0, 0, 1.3), scale=.9)
@action("拍手", 3.4)
def clap(a):
    def pose(t, gap):
        a.k(t, hL=c(.034 + gap, -.25, 1.24), hR=c(-.034 - gap, -.25, 1.24), oL=o("c", (-.04, -.5, .86), (-1, 0, 0)), oR=o("c", (.04, -.5, .86), (1, 0, 0)), gL=0.0, gR=0.0, sL=.9, sR=.9, eL=(.8, .2, -.55), eR=(-.8, .2, -.55))
    a.hold(.2, "hL", "hR", "oL", "oR", "gL", "gR", "sL", "sR"); pose(.65, .07)
    for i in range(6): pose(.8 + i * .32, -.006); pose(.96 + i * .32, .065)
    a.k(3.3, hL=HANG_L, hR=HANG_R, oL=None, oR=None, gL=.3, gR=.3, sL=0.0, sR=0.0)
    a.f(0, 笑顔=0); a.f(.7, 笑顔=1); a.f(2.9, 笑顔=1); a.f(3.4, 笑顔=0)
@action("指さす", 3.2)
def point(a):
    a.hold(.3, "hR", "oR", "gR", "iR", "look", "twist")
    d = dict(hR=c(-.20, -.31, 1.30), oR=o("c", (.05, -1, .03), (1, 0, -.5)), gR=.95, iR=0.0, look=(0, -9, 0), twist=7.0, eR=(-.6, .2, -.75))
    a.k(1.0, **d); a.k(2.2, **d); a.k(3.0, hR=HANG_R, oR=None, gR=.3, iR=.3, look=(0, 0, 0), twist=0.0)
@action("伸びとあくび", 5.0)
def stretch(a):
    a.hold(.3, "hL", "hR", "gL", "gR", "bend", "look", "eL", "eR")
    mid = dict(hL=c(.24, -.20, 1.40), hR=c(-.24, -.20, 1.40))
    a.k(.9, **mid); top = dict(hL=c(.17, -.02, 1.70), hR=c(-.17, -.02, 1.70), gL=.9, gR=.9, eL=(1, .1, .1), eR=(-1, .1, .1), bend=-13.0, look=(-14, 0, 5), pos=(0, 0, .004))
    a.k(1.8, **top); a.k(3.2, **top); a.k(3.9, hL=c(.34, -.08, 1.34), hR=c(-.34, -.08, 1.34), bend=0.0, look=(6, 0, 0), pos=(0, 0, 0))
    a.k(4.8, hL=HANG_L, hR=HANG_R, gL=.3, gR=.3, look=(0, 0, 0), eL=DEFAULT["eL"], eR=DEFAULT["eR"])
    a.blink = False
    for t, e, m in ((0, 0, 0), (1.0, .2, 0), (1.8, 1, 1), (3.0, 1, 1), (3.7, .8, 0), (4.3, 0, 0), (5, 0, 0)): a.f(t, まばたき=e, 口開き=m)

# ===== 食事 =====
@action("コップで飲む", 5.4)
def drink(a):
    table(a, "table", 0, -.37, .985, .7, .36)
    cup = a.prop(Prop("cup", [tube((.062, .062, .095), (0, 0, 0), "blue"), cyl((.058, .058, .006), (0, 0, -.045), "blue"), cyl((.054, .054, .004), (0, 0, .02), "glass")], (-.14, -.225, 1.033)))
    at = (-.14, -.225, 1.033); g = CUP.key("w", at, RZ(-81)); up = dict(eR=(-.7, -.2, -.7))
    over = CUP.key("w", (at[0] - .05, at[1] + .05, at[2] + .06), RZ(-81)); a.fk = "R"     # 天板を越えてから横から持つ
    a.hold(.3, "hR", "oR", "gR", "look"); a.k(.75, **over); a.k(1.1, gR=.15, look=(14, -8, 0), **g); a.k(1.4, gR=.55, **g)
    m = dict(cup_at_mouth(10, -.012), look=(-2, 0, 0), **up)
    a.k(2.3, **m)
    tip = dict(cup_at_mouth(38), look=(-17, 0, 0), **up); a.k(3.0, **tip); a.k(3.4, **tip)
    a.k(3.9, **m); a.k(4.7, gR=.55, look=(14, -8, 0), **g); a.k(4.85, gR=.12, **g); a.k(5.1, **over); a.k(5.4, hR=HANG_R, oR=None, gR=.3, look=(0, 0, 0))
    cup.grab(1.35, 4.8, "R", g=CUP)
    a.f(0, 口開き=0); a.f(2.2, 口開き=0); a.f(2.5, 口開き=.2); a.f(3.5, 口開き=.2); a.f(3.8, 口開き=0); a.f(4.4, 微笑み=0); a.f(5.2, 微笑み=.8)
def meal(a, name="table"):
    chair(a); table(a, name, 0, -.22, .74, .8, .46)
@action("いただきます(合掌)", 3.8)
def itadaki(a):
    meal(a); a.prop(Prop("bowl", [tube((.11, .11, .055), (0, 0, 0), "white"), cyl((.095, .095, .02), (0, 0, -.008), "cream")], (0, -.18, .768)))
    seated(a, **LAP)
    g = dict(hL=c(.028, -.21, 1.20), hR=c(-.028, -.21, 1.20), oL=o("c", (-.03, -.45, .89), (-1, 0, 0)), oR=o("c", (.03, -.45, .89), (1, 0, 0)), gL=0.0, gR=0.0, sL=1.0, sR=1.0, eL=(.8, .1, -.6), eR=(-.8, .1, -.6))
    a.hold(.3, "hL", "hR", "oL", "oR", "gL", "gR", "sL", "sR", "eL", "eR", "bend", "look"); a.k(1.1, bend=0.0, look=(0, 0, 0), **g)
    a.k(1.8, bend=13.0, look=(15, 0, 0), **g); a.k(2.4, bend=13.0, look=(15, 0, 0), **g); a.k(2.9, bend=2.0, look=(0, 0, 0), **g); a.k(3.7, sL=0.0, sR=0.0, **LAP)
    a.blink = False
    for t, e in ((0, 0), (1.5, 0), (1.8, 1), (2.5, 1), (2.8, 0), (3.8, 0)): a.f(t, まばたき=e)
    a.f(0, 微笑み=.4); a.f(3.8, 微笑み=.7); a.cam = dict(center=(0, 0, .75), scale=1.6)
@action("箸で食べる", 6.4)
def eat(a):
    meal(a)
    bowl = a.prop(Prop("bowl", [tube((.105, .105, .036), (0, 0, .008), "white"), cyl((.05, .05, .02), (0, 0, -.018), "cream"), cyl((.095, .095, .012), (0, 0, .008), "cream")], (.03, -.21, 1.13)))
    seated(a, **LAP)
    bowl_c = Vector((.03, -.215, 1.13)); hb = dict(GR["bowl"].key("c", bowl_c, RZ(-139)), eL=(.75, .2, -.65))      # 左手で高台を指に載せ、親指は縁
    a.k(0, **hb); a.k(6.4, **hb); bowl.grab(0, 6.4, "L", g=GR["bowl"])
    sticks = a.prop(Prop("hashi", [box((.20, .005, .005), (-.02, 0, .009), "dark", (0, 2.5, 0)), box((.20, .005, .005), (-.02, 0, -.009), "dark", (0, -2.5, 0))], (0, -.2, 1.2)))
    def tip(fr, at, x): M = aim(x=x); return dict(GR["hashi"].key(fr, Vector(at) - M @ Vector((.08, 0, 0)), M), eR=(-.85, -.1, -.5))
    down = tip("c", (.025, -.215, 1.155), (.65, -.3, -.7)); mouth = tip("h", (-.006, -.099, 1.487), (.75, .45, .1))
    a.k(0, **down); a.k(1.8, **down); a.k(2.3, **down); a.k(3.0, **mouth); a.k(3.35, **mouth); a.k(3.9, **down); a.k(4.4, **down); a.k(5.1, **mouth); a.k(5.4, **mouth); a.k(6.2, **down)
    sticks.grab(0, 6.4, "R", g=GR["hashi"])
    a.k(.3, look=(0, 0, 0), bend=3.0); a.k(1.9, look=(16, 0, 0), bend=7.0); a.k(2.9, look=(6, 0, 0)); a.k(3.8, look=(15, 0, 0)); a.k(5.0, look=(6, 0, 0)); a.k(.8, bend=8.0); a.k(6.0, bend=8.0); a.k(6.4, look=(0, 0, 0), bend=0.0)
    for t, v in ((0, 0), (2.7, 0), (3.05, .55), (3.3, 0), (3.55, .2), (3.75, 0), (3.95, .15), (4.2, 0), (4.8, 0), (5.15, .55), (5.4, 0), (5.65, .2), (5.85, 0), (6.4, 0)): a.f(t, 口開き=v)
    a.f(5.6, 笑顔=0); a.f(6.3, 笑顔=.8); a.cam = dict(center=(0, 0, .75), scale=1.6)
@action("薬を飲む", 5.6)
def medicine(a):
    table(a, "table", 0, -.37, .985, .7, .36)
    at = (-.14, -.225, 1.033); g = CUP.key("w", at, RZ(-81))
    cup = a.prop(Prop("cup", [tube((.062, .062, .095), (0, 0, 0), "white"), cyl((.058, .058, .006), (0, 0, -.045), "white")], at))
    pill = a.prop(Prop("pill", [cyl((.014, .014, .008), (0, 0, 0), "pink")], (.08, -.1, 1.0))).grab(0, 1.9, "L", g=PILL).show(0, 1.8)
    a.k(0, gL=.15, **PILL.hand("c", (.07, -.25, 1.10), (-.3, -.95, 0), (0, 0, 1)))
    pm = dict(PILL.hand("h", (-.002, -.116, 1.487), (-.55, -.1, .83), (0, .9, .1)), gL=.25)
    a.k(.6, look=(14, 6, 0)); a.k(1.5, look=(-4, 0, 0), **pm); a.k(1.9, **pm); a.k(2.6, hL=HANG_L, oL=None, gL=.3)
    a.hold(1.7, "hR", "oR", "gR"); a.k(2.4, gR=.15, look=(14, -8, 0), **g); a.k(2.6, gR=.55, **g)
    m = dict(cup_at_mouth(35), eR=(-.7, -.2, -.7), look=(-17, 0, 0))
    a.k(3.4, **m); a.k(4.1, **m); a.k(4.9, gR=.55, look=(14, -8, 0), **g); a.k(5.05, gR=.12, **g); a.k(5.6, hR=HANG_R, oR=None, gR=.3, look=(0, 0, 0))
    cup.grab(2.55, 5.0, "R", g=CUP)
    for t, v in ((0, 0), (1.2, 0), (1.5, .6), (1.9, .6), (2.2, 0), (3.2, 0), (3.5, .2), (4.0, .2), (4.3, 0), (5.6, 0)): a.f(t, 口開き=v)

# ===== 道具・余暇 =====
@action("スマホを見る", 5.0)
def phone(a):
    ph = a.prop(Prop("phone", [box((.064, .009, .132), (0, 0, 0), "black"), box((.056, .002, .118), (0, .0055, 0), "glass")], (-.15, 0, .9), (0, 0, 0)))
    at = Vector((-.035, -.262, 1.258))
    def view(dz=0.0): return dict(PHONE_VIEW.key("c", at + Vector((0, 0, dz)), RX(-28)), eR=(-.65, .2, -.75))
    a.k(0, **view()); a.k(.8, look=(16, -3, 0), bend=3.0, **view())
    ph.at(0, tuple(at), (-28, 0, 0)).grab(0, 5.0, "R", g=PHONE_VIEW)                 # 片手持ち(両手だと指どうしが重なる)
    for t, dz in ((1.6, .006), (2.6, -.005), (3.6, .008), (4.2, 0)): a.k(t, **view(dz))
    a.k(5.0, look=(16, -3, 0))
    for t, v in ((0, 0), (3.5, 0), (4.0, .9), (5, .9)): a.f(t, 微笑み=v)
@action("電話する", 5.2)
def call(a):
    ph = a.prop(Prop("phone", [box((.064, .009, .132), (0, 0, 0), "black")], (-.11, -.02, 1.52), (0, 0, 90)))
    at = (-.112, -.045, 1.49)
    ear = dict(PHONE_EAR.key("h", at, RX(-35) @ RZ(-90)), eR=(-.45, -.35, -.82))
    a.k(0, **ear); a.k(5.2, **ear); ph.at(0, at, (0, 0, -90)).grab(0, 5.2, "R", g=PHONE_EAR)
    for t, l in ((0, (0, 0, -6)), (1.2, (10, 4, -7)), (1.6, (-2, 3, -6)), (2.4, (9, -6, -5)), (3.4, (-4, -10, -6)), (5.2, (0, 0, -6))): a.k(t, look=l)
    a.k(1.8, hL=HANG_L, gL=.3); a.k(2.5, hL=c(.19, -.21, 1.17), oL=o("c", (.4, -.9, .1), (0, 0, 1)), gL=.1); a.k(3.2, hL=c(.19, -.21, 1.17), oL=o("c", (.4, -.9, .1), (0, 0, 1)), gL=.1); a.k(4.0, hL=HANG_L, oL=None, gL=.3)
    t = .4; i = 0
    while t < 4.9:
        a.f(t, 口開き=0 if i % 2 == 0 else (.45, .25, .35)[i % 3]); t += .17; i += 1
    a.f(0, 口開き=0); a.f(5.2, 口開き=0); a.f(0, 微笑み=.5); a.f(5.2, 微笑み=.5)
@action("本を読む", 6.0)
def read(a):
    chair(a); seated(a)
    at = (0, -.13, .905)
    book = a.prop(Prop("book", [box((.125, .185, .008), (-.064, 0, .007), "cream", (0, 9, 0)), box((.125, .185, .008), (.064, 0, .007), "cream", (0, -9, 0)),
                                box((.135, .195, .006), (-.065, 0, -.002), "red", (0, 9, 0)), box((.135, .195, .006), (.065, 0, -.002), "red", (0, -9, 0))], at, (-50, 0, 0)))
    book.solid = False                               # 手で支える物は押し出さない
    Lh = dict(GR["bookL"].key("w", at, RX(-50)), eL=(.8, .35, -.5))
    Rh = dict(GR["bookR"].key("w", at, RX(-50)), eR=(-.8, .35, -.5))
    a.grip(GR["bookL"], 0, 6.0, book.parts); a.grip(GR["bookR"], 0, 2.55, book.parts); a.grip(GR["bookR"], 4.35, 6.0, book.parts)
    a.k(0, bend=5.0, look=(20, 0, 0), **Lh, **Rh)
    a.k(2.6, **Rh); a.k(3.0, hR=w(-.11, -.07, .95), oR=o("w", (.8, -.55, .2), (0, 0, -1)), gR=.6, iR=.2); a.k(3.55, hR=w(.0, -.09, .97), oR=o("w", (.9, -.4, .1), (0, 0, -1))); a.k(4.3, iR=.2, **Rh)
    a.k(1.4, look=(21, -6, 0)); a.k(2.4, look=(23, 6, 0)); a.k(4.2, look=(19, 3, 0)); a.k(5.2, look=(21, -6, 0)); a.k(6, look=(20, 0, 0))
    a.f(0, 微笑み=.25); a.f(6, 微笑み=.25); a.cam = dict(center=(0, 0, .75), scale=1.6)
@action("字を書く", 6.0)
def write(a):
    meal(a); a.prop(Prop("note", [box((.17, .22, .006), (0, 0, 0), "white"), box((.002, .2, .001), (.005, 0, .0035), "metal")], (-.01, -.09, .745), (0, 0, -8)))
    pen = a.prop(Prop("pen", [cyl((.009, .009, .15), (0, 0, 0), "blue"), cyl((.003, .003, .016), (0, 0, -.082), "dark")], (-.062, -.08, .81), (-25, -28, 0)))
    seated(a); a.k(0, hL=w(.13, -.07, .775), oL=o("w", (-.6, -.8, 0), (0, 0, -1)), gL=.05, eL=(.85, .3, -.4), bend=13.0, look=(20, 0, 0))
    base = Vector((-.05, -.10, .752)); PM = aim(z=(-.4, .4, .83), up=(1, 0, 0))                              # ペン先 base、軸は約60度
    def put(t, dx, dy, dz=0): a.k(t, **GR["pen"].key("w", base + Vector((dx, dy, dz)) + PM @ Vector((0, 0, .09)), PM))
    a.k(0, eR=(-.85, .2, -.45)); put(0, 0, 0); pen.grab(0, 6, "R", g=GR["pen"])
    t = .25
    for line in range(3):
        for i in range(9): put(t, i * .011, -.01 * (i % 2) + line * .028, 0); t += .13
        put(t + .1, .05, line * .028, .028); put(t + .38, 0, (line + 1) * .028, .008); t += .55
    a.k(1.8, look=(21, -5, 0)); a.k(3.9, look=(22, 3, 0)); a.k(5.6, look=(10, 0, 0), bend=8.0); a.f(5.0, 微笑み=0); a.f(5.8, 微笑み=.8); a.cam = dict(center=(0, 0, .75), scale=1.6)
@action("パソコンで打つ", 5.0)
def typing(a):
    meal(a); a.prop(Prop("laptop", [box((.30, .20, .016), (0, 0, 0), "metal"), box((.27, .11, .003), (0, -.01, .009), "dark"), box((.30, .012, .20), (0, -.125, .09), "metal", (14, 0, 0)), box((.275, .002, .175), (0, -.118, .092), "glass", (14, 0, 0))], (0, -.13, .75)))
    seated(a); a.k(0, bend=9.0, look=(12, 0, 0), eL=(.75, .35, -.55), eR=(-.75, .35, -.55), gL=.25, gR=.25)
    rnd = random.Random(3); t = 0
    while t <= 5.0:
        for s, sx in (("L", 1), ("R", -1)):
            a.k(t, **{"h" + s: w(sx * (.075 + rnd.uniform(-.025, .025)), .0 + rnd.uniform(-.012, .012), .805 + rnd.choice((0, .016))), "o" + s: o("w", (-sx * .25, -.96, -.1), (0, 0, -1)), "g" + s: rnd.uniform(.15, .38), "i" + s: rnd.uniform(0, .4)})
        t = round(t + .15, 2)
    a.k(1.8, look=(13, 5, 0)); a.k(3.4, look=(10, -5, 0)); a.cam = dict(center=(0, 0, .75), scale=1.6)
@action("眼鏡を直す", 3.2)
def glasses(a):
    a.hold(.2, "hR", "oR", "gR", "iR", "look", "eR")
    on = dict(hR=h(-.135, -.15, 1.465), oR=o("h", (.55, .25, .80), (.75, .35, -.55)), gR=.75, iR=.15, eR=(-.8, -.15, -.6))
    a.k(1.0, look=(7, 0, 0), **on); a.k(1.4, **on); a.k(1.8, hR=h(-.132, -.143, 1.482), oR=on["oR"], look=(-3, 0, 0)); a.k(2.1, hR=h(-.132, -.143, 1.482), oR=on["oR"])
    a.k(3.0, hR=HANG_R, oR=None, gR=.3, iR=.3, look=(0, 0, 0), eR=DEFAULT["eR"]); a.cam = dict(center=(0, 0, 1.3), scale=.9)

# ===== 整容・衛生 =====
def sink(a, y=-.40, top=.93):
    a.prop(Prop("sink", [box((.62, .40, .06), (0, 0, top - .06), "white"), box((.62, .03, .06), (0, -.185, top - .005), "white"), box((.62, .03, .06), (0, .185, top - .005), "white"),
                         box((.03, .40, .06), (-.295, 0, top - .005), "white"), box((.03, .40, .06), (.295, 0, top - .005), "white"), box((.50, .30, top - .09), (0, -.02, (top - .09) / 2), "cream"),
                         cyl((.025, .025, .13), (0, -.17, top + .08), "metal"), cyl((.022, .022, .09), (0, -.13, top + .14), "metal", (90, 0, 0))], (0, y, 0)))
    return a.prop(Prop("water", [cyl((.008, .008, .135), (0, 0, 0), "glass")], (0, y + .09, top + .075)))
@action("手を洗う", 6.0)
def washhands(a):
    sink(a, -.38, .98).show(.8, 5.0)
    a.k(0, look=(0, 0, 0)); a.k(.9, bend=15.0, look=(16, 0, 0), hrot=(7, 0, 0), pos=(0, .03, -.015))
    i = 0; t = 1.0
    while t <= 4.6:
        s = 1 if i % 2 else -1
        a.k(t, hL=w(.032, -.235 - .022 * s, 1.055 + .008 * s), hR=w(-.032, -.235 + .022 * s, 1.055 - .008 * s), oL=o("w", (-.45, -.89, -.1), (-.9, .4, -.2 * s)), oR=o("w", (.45, -.89, -.1), (.9, -.4, .2 * s)), gL=.15, gR=.15, eL=(.9, .2, -.4), eR=(-.9, .2, -.4))
        t = round(t + .3, 2); i += 1
    for t in (5.0, 5.25, 5.5): a.k(t, hL=w(.07, -.23, 1.09 - (.03 if t == 5.25 else 0)), hR=w(-.07, -.23, 1.09 - (.03 if t == 5.25 else 0)), gL=.05, gR=.05)
    a.k(6.0, hL=HANG_L, hR=HANG_R, oL=None, oR=None, gL=.3, gR=.3, bend=0.0, look=(0, 0, 0), hrot=(0, 0, 0), pos=(0, 0, 0))
@action("顔を洗う", 6.2)
def washface(a):
    sink(a, -.42, .93).show(.6, 5.4)
    lean = dict(hrot=(26, 0, 0), bend=36.0, look=(-8, 0, 0), pos=(0, .13, -.06))
    a.k(.2, hrot=(0, 0, 0), bend=0.0, look=(0, 0, 0), pos=(0, 0, 0)); a.k(1.2, **lean); a.k(4.9, **lean); a.k(5.9, hrot=(0, 0, 0), bend=0.0, look=(0, 0, 0), pos=(0, 0, 0))
    scoop = dict(hL=c(.045, -.24, 1.16), hR=c(-.045, -.24, 1.16), oL=o("c", (-.3, -.95, 0), (0, .15, 1)), oR=o("c", (.3, -.95, 0), (0, .15, 1)))
    face = dict(hL=h(.05, -.145, 1.46), hR=h(-.05, -.145, 1.46), oL=o("h", (-.12, .1, 1), (0, 1, -.1)), oR=o("h", (.12, .1, 1), (0, 1, -.1)))
    a.hold(.3, "hL", "hR", "oL", "oR", "gL", "gR"); a.k(1.3, gL=.12, gR=.12, eL=(.9, 0, -.45), eR=(-.9, 0, -.45), **scoop)
    t = 1.8
    for i in range(3):
        a.k(t, **face); a.k(t + .25, hL=h(.05, -.14, 1.525), hR=h(-.05, -.14, 1.525), oL=face["oL"], oR=face["oR"]); a.k(t + .5, **face); a.k(t + .9, **scoop); t += 1.05
    a.k(6.1, hL=HANG_L, hR=HANG_R, oL=None, oR=None, gL=.3, gR=.3)
    a.blink = False
    for t, e in ((0, 0), (1.5, 0), (1.75, 1), (4.7, 1), (5.2, .6), (5.5, 0), (6.2, 0)): a.f(t, まばたき=e)
    a.f(5.3, 笑顔=0); a.f(6.0, 笑顔=.7)
@action("歯を磨く", 5.6)
def brush(a):
    br = a.prop(Prop("brush", [box((.15, .009, .008), (.0, 0, 0), "blue"), box((.022, .012, .014), (.085, 0, 0), "white")], (-.07, -.115, 1.495), (0, 0, 0)))
    BM = rolled(GR["brush"], (1, .18, 0), (.65, .15, .75))
    def put(t, dx, dz=0): a.k(t, **GR["brush"].key("h", Vector((-.004 + dx, -.095, 1.486 + dz)) - BM @ Vector((.085, 0, 0)), BM))
    a.k(0, eR=(-.9, -.15, -.45)); put(0, 0); br.grab(0, 5.6, "R", g=GR["brush"])
    t = .3; i = 0
    while t <= 5.3:
        put(t, .022 if i % 2 else -.004, .006 if t > 2.8 else -.004); t = round(t + .17, 2); i += 1
    a.k(0, hL=p(.17, -.02, 1.015), eL=(1, .25, -.2), look=(2, 0, -3)); a.k(2.6, look=(5, 8, 2)); a.k(4.2, look=(0, -8, -4)); a.k(5.6, look=(2, 0, -3))
    a.f(0, い=.55); a.f(5.6, い=.55); a.cam = dict(center=(0, 0, 1.25), scale=1.1)
@action("髪をとかす", 5.6)
def comb(a):
    br = a.prop(Prop("hairbrush", [box((.10, .016, .016), (-.02, 0, 0), "wood"), box((.075, .035, .028), (.055, 0, 0), "pink")], (-.15, -.05, 1.6)))
    def put(t, k):
        pts = [((-.095, -.07, 1.61), (.5, .6, .6)), ((-.12, .03, 1.55), (.6, .75, .25)), ((-.115, .035, 1.44), (.55, .8, -.2))]
        pos, x = pts[k]; M = aim(x=x, up=(1, -.2, -.2)); a.k(t, **GR["hairbrush"].key("h", Vector(pos) - M @ Vector((.055, 0, 0)), M))
    a.k(0, eR=(-.8, -.4, -.35), look=(0, 0, 5)); put(0, 0); br.grab(0, 5.6, "R", g=GR["hairbrush"])
    t = .5
    for i in range(3): put(t, 0); put(t + .45, 1); put(t + .9, 2); put(t + 1.5, 0); t += 1.65
    a.k(1.4, look=(3, -8, 9)); a.k(3.8, look=(0, 6, 6)); a.f(0, 微笑み=.5); a.f(5.6, 微笑み=.5); a.cam = dict(center=(0, 0, 1.3), scale=1.0)

# ===== 起居・移動 =====
@action("椅子に座る", 3.6)
def sit(a):
    chair(a)
    a.k(0, pos=(0, 0, 0), bend=0.0, hrot=(0, 0, 0)); a.step("L", .25, .6, (.075, -.13, .14), lift=.03); a.step("R", .6, .95, (.075 * -1, -.13, .14), lift=.03)
    a.k(1.0, pos=(0, -.06, -.03), bend=4.0, hrot=(3, 0, 0), look=(10, 20, 0)); a.k(1.7, pos=(0, .13, -.22), bend=18.0, hrot=(22, 0, 0), look=(-6, 0, 0))
    a.k(2.2, pos=(0, .22, -.335), bend=12.0, hrot=(8, 0, 0)); a.k(3.0, pos=(0, .22, -.335), bend=0.0, hrot=(-3, 0, 0), look=(0, 0, 0))
    a.hold(1.0, "hL", "hR", "oL", "oR", "eL", "eR"); a.k(1.8, hL=p(.15, -.12, 1.04), hR=p(-.15, -.12, 1.04)); a.k(2.9, **LAP)
    a.f(2.6, 微笑み=0); a.f(3.3, 微笑み=.7); a.cam = dict(center=(0, .05, .86), scale=1.9)
@action("椅子から立つ", 3.4)
def standup(a):
    chair(a); seated(a, **LAP)
    a.k(.4, pos=SIT["pos"], hrot=(-3, 0, 0), bend=0.0, look=(0, 0, 0)); a.k(1.2, pos=(0, .15, -.32), hrot=(28, 0, 0), bend=20.0, look=(-12, 0, 0))
    a.k(1.8, pos=(0, -.07, -.13), hrot=(18, 0, 0), bend=10.0); a.k(2.7, pos=(0, -.12, 0), hrot=(0, 0, 0), bend=0.0, look=(0, 0, 0))
    a.hold(.7, "hL", "hR", "oL", "oR", "gL", "gR", "eL", "eR"); a.k(1.4, hL=p(.14, -.14, 1.05), hR=p(-.14, -.14, 1.05)); a.k(2.7, hL=HANG_L, hR=HANG_R, oL=None, oR=None, eL=DEFAULT["eL"], eR=DEFAULT["eR"])
def crouch(a, t0, t1):
    d = dict(pos=(0, .13, -.52), hrot=(40, 0, 0), bend=50.0, look=(-4, 0, 0), fL=(.095, -.075, .14), fR=(-.095, .10, .20), fpR=48.0, toeR=-45.0, fyL=10.0, fyR=-10.0)
    a.hold(t0, *d.keys()); a.k(t1, **d); return d
@action("床の物を拾う", 4.8)
def pickup(a):
    at = (-.16, -.26, .035)
    ball_ = a.prop(Prop("can", [cyl((.056, .056, .10), (0, 0, 0), "red"), cyl((.05, .05, .006), (0, 0, .052), "metal")], at, (0, 90, 20)))
    g = GR["can"].key("w", at, RZ(20) @ RY(90))
    d = crouch(a, .3, 1.5); a.hold(.5, "hR", "oR", "gR", "eR"); a.k(1.1, hR=c(-.15, -.15, 1.05)); a.k(1.75, gR=.1, eR=(-.8, .3, -.3), **g); a.k(2.05, gR=.6, **g); a.k(2.15, **d)
    for t in (1.5, 2.15): a.k(t, pos=(0, .11, -.575), bend=60.0)
    a.k(3.5, pos=(0, 0, 0), hrot=(0, 0, 0), bend=0.0, look=(14, -6, 0), fL=DEFAULT["fL"], fR=DEFAULT["fR"], fpR=0.0, toeR=0.0, fyL=3.0, fyR=-3.0)
    a.k(2.7, hR=c(-.16, -.20, 1.11)); a.k(3.7, eR=DEFAULT["eR"], **GR["can"].key("c", (-.06, -.245, 1.18), RZ(-45))); a.k(4.8, look=(14, -6, 0))
    a.k(4.8, **GR["can"].key("c", (-.06, -.245, 1.18), RZ(-45))); ball_.grab(2.0, 4.8, "R", g=GR["can"]); a.f(3.8, 微笑み=0); a.f(4.4, 微笑み=.7)
@action("靴ひもを結ぶ", 6.4)
def shoelace(a):
    d = crouch(a, .3, 1.5)
    def tie(t, k):
        sp = (.0, .05, .015, .075, .03)[k]; a.k(t, hL=w(.095 + sp, -.215 - .02 * (k % 2), .24 + .03 * (k % 3)), hR=w(.075 - sp, -.20 + .02 * (k % 2), .24 + .03 * ((k + 1) % 3)), oL=o("w", (-.2, -.2, -.95), (-.8, -.5, .3)), oR=o("w", (.55, -.45, -.7), (.7, -.2, .7)), gL=.55, gR=.55, iL=.35, iR=.35, eL=(.9, 0, .1), eR=(-.5, -.3, .8))
    a.hold(.6, "hL", "hR", "oL", "oR", "gL", "gR"); t = 1.9; i = 0
    while t <= 4.5: tie(t, i % 5); t = round(t + .3, 2); i += 1
    a.k(4.7, **d); a.k(5.9, pos=(0, 0, 0), hrot=(0, 0, 0), bend=0.0, look=(0, 0, 0), fL=DEFAULT["fL"], fR=DEFAULT["fR"], fpR=0.0, toeR=0.0, fyL=3.0, fyR=-3.0)
    a.k(5.4, hL=c(.19, -.14, 1.09), hR=c(-.19, -.14, 1.09)); a.k(6.2, hL=HANG_L, hR=HANG_R, oL=None, oR=None, gL=.3, gR=.3, iL=.3, iR=.3, eL=DEFAULT["eL"], eR=DEFAULT["eR"])
@action("呼ばれて振り向く", 3.0)
def turn(a):
    a.k(.5, look=(0, 0, 0), twist=0.0); a.k(.95, look=(0, -55, -4), twist=-12.0); a.k(1.25, look=(0, -62, -5), twist=-28.0)
    a.step("R", .95, 1.35, (-.03, .09, .14), yaw=-105, lift=.04); a.k(.9, yaw=0.0, pos=(0, 0, 0)); a.k(1.55, yaw=-95.0, pos=(-.01, .05, -.012))
    a.step("L", 1.4, 1.85, (.06, -.02, .14), yaw=-150, lift=.05); a.step("R", 1.9, 2.3, (-.045, .02, .14), yaw=-165, lift=.03)
    a.k(2.2, yaw=-158.0, twist=-4.0, look=(0, -16, 0)); a.k(2.65, yaw=-160.0, twist=0.0, look=(-3, 0, 7), pos=(0, 0, 0)); a.k(3.0, yaw=-160.0)
    a.step("L", 2.35, 2.65, (.075, .045, .14), yaw=-155, lift=.025)
    a.f(1.4, 微笑み=0, 驚き=0); a.f(1.7, 驚き=.45); a.f(2.3, 驚き=0); a.f(2.7, 微笑み=1); a.f(3.0, 微笑み=1)
@action("ドアを開けて通る", 6.4)
def door(a):
    HX, DY = -.40, -.66
    fr = [box((.07, .10, 2.06), (HX - .045, DY, 1.03), "dark"), box((.07, .10, 2.06), (HX + .905, DY, 1.03), "dark"), box((1.02, .10, .07), (HX + .43, DY, 2.095), "dark")]
    a.prop(Prop("frame", fr))
    d = a.prop(Prop("door", [box((.85, .035, 2.02), (.43, 0, 1.02), "wood"), box((.55, .004, .7), (.43, .021, 1.5), "cream"), box((.55, .004, .6), (.43, .021, .48), "cream"),
                              cyl((.016, .016, .06), (.76, .045, 1.06), "metal", (90, 0, 0)), box((.11, .018, .018), (.72, .072, 1.06), "metal"), box((.11, .018, .018), (.72, -.072, 1.06), "metal"), cyl((.016, .016, .06), (.76, -.045, 1.06), "metal", (90, 0, 0))], (HX, DY, 0)))
    def knob(ang): q = Vector((HX, DY, 0)) + RZ(-ang) @ Vector((.72, .072, 1.06)); return tuple(q)
    def at(t, ang): a.k(t, **GR["lever"].hand("w", knob(ang), tuple(RZ(-ang) @ Vector((0, -1, 0))), (0, 0, -1)))
    a.grip(GR["lever"], 1.5, 2.4, [box((.11, .018, .018), (0, 0, 0), "metal")])
    t1 = walk(a, 0, (0, 0), (.08, -.38), 1, .55)
    a.hold(.5, "hL", "oL", "gL"); at(1.5, 0); a.k(1.2, gL=.1, look=(12, 8, 0)); d.at(0, (HX, DY, 0)).at(1.8, (HX, DY, 0))
    for t, ang in ((1.8, 0), (2.1, 8), (2.4, 18)): at(t, ang); d.at(t, (HX, DY, 0), (0, 0, -ang))
    a.k(1.8, pos=(.08, -.35, 0)); a.k(2.1, pos=(.08, -.40, -.008)); a.k(2.4, pos=(.08, -.45, -.012))
    d.at(3.0, (HX, DY, 0), (0, 0, -58)).at(3.7, (HX, DY, 0), (0, 0, -92))
    a.k(3.0, hL=c(.25, -.29, 1.19), oL=o("c", (.1, -.8, .6), (-.1, -.6, -.8)), gL=.1, look=(0, 0, 0)); a.k(3.9, hL=HANG_L, oL=None, gL=.3)
    walk(a, 2.45, (.08, -.45), (.12, -1.55), 5, .6)
    a.cam = dict(center=(.05, -.6, 1.05), scale=2.6, views={"back": (0, 1, .15), "side": (1, 0, .1), "q": (.6, .75, .3)})
def stairs(a, up):
    R, D, N = .17, .27, 4; sgn = 1 if up else -1
    parts = []
    for i in range(N + 1):
        z = (i if up else -i) * R; y = -.20 - i * D + .02 if i else .10
        if up and i: parts.append(box((.8, D, z), (0, -.15 - (i - .5) * D, z / 2), "cream"))
        if not up: parts.append(box((.8, D if i else .55, (N - i) * R + .05), (0, (-.15 - (i - .5) * D) if i else .125, z - ((N - i) * R + .05) / 2), "cream"))
    if up: parts.append(box((.8, .5, .02), (0, .1, -.01), "cream"))
    a.prop(Prop("stairs", parts, (0, 0, 0)))
    base = 0.0; T = .62; side = "L"
    a.k(.3, pos=(0, 0, 0), bend=4.0 if up else 0.0, look=(14, 0, 0))
    for i in range(1, N + 1):
        y = -.15 - (i - .5) * D + .02; z = sgn * i * R; t = .3 + (i - 1) * T * 2
        for j, s in enumerate(("L", "R")):
            sx = .062 if s == "L" else -.062; t0 = t + j * T; a.step(s, t0 + .05, t0 + T - .03, (sx, y, .14 + z), lift=.09 if up else .06)
            if j == 0: a.k(t0 + T * .9, pos=(0, y + .13 if up else y + .08, (z - R if up else z + R * .55) - .045), hrot=(10 if up else 2, 0, 0))
            else: a.k(t0 + T * .95, pos=(0, y - .02, z - .02), hrot=(6 if up else 2, 0, 0))
        for s, sx, ph in (("L", 1, -1), ("R", -1, 1)):
            for j in range(2):
                sw = ph * (1 if j == 0 else -1); a.k(t + (j + .7) * T, **{"h" + s: p(sx * .17, -.12 * sw + .0, 1.015 + .02 * max(sw, 0))})
    end = .3 + N * 2 * T + .4; a.dur = end + .2
    a.k(end, hrot=(0, 0, 0), bend=0.0, look=(0, 0, 0), hL=HANG_L, hR=HANG_R)
    a.cam = dict(center=(0, -.65, 1.0 + sgn * .34), scale=2.8)
@action("階段を上る", 6.0)
def stairs_up(a): stairs(a, True)
@action("階段を下りる", 6.0)
def stairs_down(a): stairs(a, False)
@action("走る(その場ループ)", 2.0)
def run(a):
    CYC = 20; n = int(round(a.dur * FPS))
    def foot(u):
        u %= 1.0
        if u < .36: return -.24 + .52 * (u / .36), .14 + .0, 0.0 if u < .22 else 40 * (u - .22) / .14
        s = (u - .36) / .64; y = .28 - .52 * (s * s * (3 - 2 * s)) + .05 * math.sin(math.pi * s); z = .14 + .33 * math.sin(math.pi * min(s * 1.15, 1)) ** 1.3 if s < .87 else .14 + .02 * (1 - s) / .13
        return y, max(z, .14), 40 + 30 * math.sin(math.pi * s) - 52 * s
    for k in range(n + 1):
        u = k / CYC; t = k / FPS; c2 = math.cos(2 * math.pi * u)
        kw = dict(pos=(0, 0, -.075 - .032 * math.cos(4 * math.pi * (u - .18))), hrot=(11, 0, 7 * c2), twist=-14 * c2, bend=6.0, look=(-10, 7 * c2, 0))
        for s, sx, off in (("L", 1, 0), ("R", -1, .5)):
            y, z, ang = foot(u + off); sw = math.cos(2 * math.pi * (u + off + .5))
            kw.update({"f" + s: (sx * .055, y, z), "fp" + s: ang, "toe" + s: -max(ang, 0) if z < .15 else 0.0,
                       "h" + s: c(sx * (.17 - .04 * max(sw, 0)), -.07 - .17 * sw, 1.09 + .10 * max(sw, 0) - .02 * min(sw, 0)), "g" + s: .6, "e" + s: (sx * .45, .9, -.2)})
        a.k(t, **kw)

# ===== 睡眠 =====
BZ = .46
def bed(a):
    a.prop(Prop("bed", [box((.92, 1.95, .16), (0, 0, BZ - .08), "white"), box((.96, 2.0, .20), (0, 0, BZ - .26), "wood"), box((.96, .06, .75), (0, 1.02, .38), "wood"),
                        box((.06, .06, .12), (.4, -.92, .05), "wood"), box((.06, .06, .12), (-.4, -.92, .05), "wood"), box((.42, .30, .09), (0, .70, BZ + .04), "blue")], (0, 0, 0)))
LIE = dict(pos=(0, 0, -.31), hrot=(-90, 0, 0), bend=7.0, look=(10, 0, 0), fL=(.09, -.735, .535), fR=(-.09, -.735, .535), fpL=-72.0, fpR=-72.0, kL=(0, 0, 1), kR=(0, 0, 1),
           hL=p(.22, -.02, 1.02), hR=p(-.22, -.02, 1.02), oL=o("p", (.15, 0, -1), (0, 1, 0)), oR=o("p", (-.15, 0, -1), (0, 1, 0)), gL=.15, gR=.15, eL=(.9, .5, 0), eR=(-.9, .5, 0))
SITUP = dict(pos=(0, .02, -.31), hrot=(-12, 0, 0), bend=15.0, look=(8, 0, 0), fL=(.09, -.70, .55), fR=(-.09, -.70, .55), fpL=-60.0, fpR=-60.0, kL=(0, 0, 1), kR=(0, 0, 1))
EDGE = dict(pos=(.36, 0, -.33), yaw=90.0, hrot=(0, 0, 0), bend=8.0, look=(6, 0, 0), fL=(.74, .085, .14), fR=(.74, -.085, .14), fpL=0.0, fpR=0.0, fyL=90.0, fyR=90.0, kL=(0, -1, 0), kR=(0, -1, 0))
@action("ベッドから起きる", 9.6)
def wakeup(a):
    bed(a); a.k(0, **LIE); a.k(1.4, **LIE); a.blink = False
    a.k(2.2, look=(8, 14, 0)); a.k(2.6, bend=12.0, pos=(0, 0, -.31), hrot=(-78, 0, 0), look=(22, 0, 0))
    a.k(2.2, hL=p(.22, -.01, 1.02), hR=p(-.22, -.01, 1.02))
    a.k(3.5, hrot=(-38, 0, 0), bend=22.0, hL=p(.18, -.09, 1.04), hR=p(-.18, -.09, 1.04), oL=o("p", (-.05, -.35, -.93), (-1, 0, 0)), oR=o("p", (.05, -.35, -.93), (1, 0, 0)), gL=.05, gR=.05, eL=(.7, .7, -.1), eR=(-.7, .7, -.1))
    a.k(4.3, hL=p(.15, -.13, 1.05), hR=p(-.15, -.13, 1.05), **SITUP)
    up = dict(hL=c(.19, -.03, 1.68), hR=c(-.19, -.03, 1.68), oL=None, oR=None, gL=.85, gR=.85, eL=(1, .1, 0), eR=(-1, .1, 0), bend=-8.0, look=(-14, 0, 6))
    a.k(5.3, **up); a.k(6.0, **up)
    a.k(5.9, pos=(0, .02, -.31), yaw=0.0, hrot=(-12, 0, 0), fL=SITUP["fL"], fR=SITUP["fR"], fpL=-60.0, fpR=-60.0, fyL=3.0, fyR=-3.0)
    a.k(6.6, pos=(.16, .0, -.30), yaw=45.0, hrot=(-6, 0, 0), fL=(.52, -.35, .66), fR=(.38, -.52, .64), fpL=-20.0, fpR=-20.0, fyL=55.0, fyR=45.0, kL=(0, -.4, 1), kR=(0, -.4, 1))
    a.k(6.8, hL=p(.17, -.1, 1.04), hR=p(-.17, -.1, 1.04), gL=.2, gR=.2, bend=8.0, look=(6, 0, 0), eL=(.8, .5, -.2), eR=(-.8, .5, -.2))
    a.k(7.4, **EDGE); a.k(7.7, **EDGE)
    a.k(8.3, pos=(.55, 0, -.27), hrot=(30, 0, 0), bend=18.0, look=(-10, 0, 0), hL=p(.16, -.14, 1.05), hR=p(-.16, -.14, 1.05))
    a.k(9.3, pos=(.73, 0, 0), hrot=(0, 0, 0), bend=0.0, look=(0, 0, 0), hL=HANG_L, hR=HANG_R, eL=DEFAULT["eL"], eR=DEFAULT["eR"], gL=.3, gR=.3)
    for t, e, m in ((0, 1, 0), (1.2, 1, 0), (1.5, .4, 0), (1.7, 1, 0), (2.2, .5, 0), (3.0, .35, 0), (4.6, .3, 0), (5.3, 1, 1), (6.0, 1, .9), (6.6, .3, 0), (7.0, 0, 0), (7.15, 1, 0), (7.3, 0, 0), (8.8, 0, 0), (9.6, 0, 0)): a.f(t, まばたき=e, 口開き=m)
    a.f(8.5, 微笑み=0); a.f(9.3, 微笑み=.8); a.cam = dict(center=(.2, 0, .85), scale=2.6)
@action("ベッドに入って眠る", 8.4)
def gotobed(a):
    bed(a); E = dict(EDGE)
    a.k(0, pos=(.73, 0, 0), yaw=90.0, fL=E["fL"], fR=E["fR"], fyL=90.0, fyR=90.0, hrot=(0, 0, 0), bend=0.0)
    a.k(.9, pos=(.55, 0, -.25), hrot=(32, 0, 0), bend=18.0, look=(-8, 0, 0), hL=p(.16, -.14, 1.05), hR=p(-.16, -.14, 1.05)); a.k(1.8, **E)
    a.k(2.0, hL=p(.19, -.05, 1.03), hR=p(-.19, -.05, 1.03))
    a.k(2.7, pos=(.16, 0, -.30), yaw=45.0, hrot=(-8, 0, 0), fL=(.52, -.35, .66), fR=(.38, -.52, .64), fpL=-20.0, fpR=-20.0, fyL=55.0, fyR=45.0, kL=(0, -.4, 1), kR=(0, -.4, 1))
    a.k(3.4, yaw=0.0, fyL=3.0, fyR=-3.0, hL=p(.15, -.13, 1.05), hR=p(-.15, -.13, 1.05), **SITUP)
    a.k(4.4, hrot=(-45, 0, 0), bend=20.0, hL=p(.18, -.09, 1.04), hR=p(-.18, -.09, 1.04), oL=o("p", (-.05, -.35, -.93), (-1, 0, 0)), oR=o("p", (.05, -.35, -.93), (1, 0, 0)), eL=(.7, .7, -.1), eR=(-.7, .7, -.1))
    a.k(5.6, **LIE); a.k(8.4, **LIE); a.k(6.6, look=(9, 12, 6)); a.k(8.4, look=(9, 12, 6))
    a.blink = False
    for t, e in ((0, 0), (1.9, 0), (2.05, 1), (2.2, 0), (4.8, .2), (5.8, .6), (6.3, .3), (7.2, 1), (8.4, 1)): a.f(t, まばたき=e)
    a.f(6.5, 微笑み=0); a.f(8.0, 微笑み=.5); a.cam = dict(center=(.2, 0, .85), scale=2.6)

# ===== 料理・家事 =====
def counter(a, top=.95, y=-.40):
    return a.prop(Prop("counter", [box((.90, .42, .04), (0, 0, top - .02), "cream"), box((.86, .38, top - .06), (0, -.01, (top - .06) / 2), "wood")], (0, y, 0)))
STAND_WORK = dict(bend=10.0, look=(20, 0, 0), pos=(0, .015, -.008))
@action("包丁で切る", 5.0)
def chop(a):
    counter(a); a.prop(Prop("board", [box((.30, .20, .018), (0, 0, 0), "wood")], (0, -.285, .959)))
    a.prop(Prop("cucumber", [cyl((.034, .034, .17), (0, 0, 0), "green", (0, 90, 0))], (.065, -.285, .985)))
    kn = a.prop(Prop("knife", [box((.10, .022, .018), (-.02, 0, 0), "black"), box((.14, .003, .036), (.095, 0, -.012), "metal")], (-.08, -.2, 1.06)))
    a.k(0, **STAND_WORK); a.k(0, hL=w(.15, -.225, 1.025), oL=o("w", (-.55, -.7, -.45), (-.2, -.2, -.96)), gL=.5, eL=(.9, .25, -.35), gR=.8, eR=(-.8, .45, -.35))
    def put(t, x, z): a.k(t, **GR["knife"].key("w", (x, -.25, z - .025), RZ(-90)))       # 刃の付け根を親指と人差し指でつまむ
    put(0, -.055, 1.07); kn.grab(0, 5.0, "R", g=GR["knife"])
    t = .3; x = -.055
    for i in range(10):
        put(t, x, 1.075); put(t + .19, x, 1.025); put(t + .27, x, 1.025); t += .44
        if i % 2: x += .006; a.k(t, hL=w(.15 + (i // 2) * .002, -.225, 1.025))
    put(4.9, x, 1.07); a.f(0, 微笑み=.2); a.f(5, 微笑み=.2); a.cam = dict(center=(0, -.15, .9), scale=1.8)
@action("フライパンで炒める", 5.4)
def fry(a):
    counter(a, .92, -.43); a.prop(Prop("stove", [box((.30, .28, .03), (0, 0, 0), "black"), cyl((.17, .17, .008), (0, 0, .018), "dark")], (.06, -.40, .935)))
    ctr = Vector((.06, -.40, .995))
    pan = a.prop(Prop("pan", [tube((.20, .20, .045), (0, 0, 0), "black"), cyl((.19, .19, .008), (0, 0, -.02), "dark"), box((.17, .028, .018), (-.17, .0, .008), "black"),
                              ball((.04, .035, .02), (.02, .02, -.006), "yellow"), ball((.035, .035, .02), (-.03, -.02, -.006), "green"), ball((.03, .03, .018), (.035, -.035, -.006), "red")], tuple(ctr), (0, 0, -55)))
    a.grip(GR["panhandle"], 0, 5.4, [box((.17, .028, .018), (-.17, .0, .008), "black")])
    a.k(0, **STAND_WORK); a.k(0, eR=(-.9, .3, -.3), eL=(.85, .3, -.45))
    sp = a.prop(Prop("spatula", [box((.15, .014, .012), (-.04, 0, 0), "wood"), box((.07, .05, .006), (.07, 0, 0), "wood")], (.1, -.33, 1.03)))
    SM = aim(x=(-.45, -.65, -.6))
    t = 0.0; i = 0
    while t <= 5.4:
        ph = i % 4; dx, dz = ((0, 0), (0, 0), (.0, .022), (0, -.004))[ph]; dy = (0, -.02, .035, .0)[ph]
        a.k(t, **GR["panhandle"].key("w", (ctr.x, ctr.y + dy, ctr.z + dz), RZ(-55)))
        a.k(t, **GR["spatula"].key("w", Vector((.075 + .03 * math.cos(i * 1.9), -.37 + .035 * math.sin(i * 1.9), .998 + (.012 if ph == 2 else 0))) - SM @ Vector((.07, 0, 0)), SM))
        pan.at(t, (ctr.x, ctr.y + dy, ctr.z + dz), (0, 0, -55)); t = round(t + .27, 2); i += 1
    sp.grab(0, 5.4, "L", g=GR["spatula"])
    a.k(1.8, look=(22, 6, 0)); a.k(3.6, look=(19, -4, 0)); a.f(0, 微笑み=.5); a.f(5.4, 微笑み=.5); a.cam = dict(center=(0, -.15, .9), scale=1.8)
@action("皿を洗う", 5.6)
def dishes(a):
    sink(a, -.38, .98)
    at = (.075, -.265, 1.09)
    plate = a.prop(Prop("plate", [cyl((.15, .15, .01), (0, 0, 0), "white"), tube((.152, .152, .016), (0, 0, .006), "blue")], at, (68, 0, 10)))
    sponge = a.prop(Prop("sponge", [box((.07, .05, .03), (0, 0, 0), "yellow")], (-.05, -.22, 1.09)))
    a.k(0, bend=14.0, look=(18, 0, 0), hrot=(6, 0, 0), pos=(0, .025, -.012))
    a.k(0, eL=(.9, .2, -.4), eR=(-.9, .2, -.4), **GR["plate"].key("w", at, RZ(190) @ RX(68)))
    plate.at(0, at, (68, 0, 190)).grab(0, 5.6, "L", g=GR["plate"])
    pn = RZ(190) @ RX(68) @ Vector((0, 0, 1)); e1 = RZ(190) @ Vector((1, 0, 0)); e2 = pn.cross(e1); mid = Vector(at) + pn * .021 + e1 * .02
    t = 0.0; i = 0
    while t <= 5.6:
        ang = i * math.pi / 3; q = mid + e1 * .025 * math.cos(ang) + e2 * .025 * math.sin(ang)
        a.k(t, **GR["sponge"].hand("w", q, tuple(-e1), tuple(-pn))); t = round(t + .14, 2); i += 1
    sponge.grab(0, 5.6, "R", g=GR["sponge"]); a.f(0, 微笑み=.3); a.f(5.6, 微笑み=.3); a.cam = dict(center=(0, -.15, .95), scale=1.7)
@action("テーブルを拭く", 5.6)
def wipe(a):
    table(a, "table", 0, -.46, .88, .9, .5)
    cl = a.prop(Prop("cloth", [box((.12, .10, .018), (0, 0, 0), "blue")], (-.08, -.30, .891)))
    lean = dict(hrot=(22, 0, 0), bend=22.0, look=(0, 0, 0), pos=(0, .08, -.045))
    a.k(0, hrot=(0, 0, 0), bend=0.0, pos=(0, 0, 0)); a.k(.9, **lean); a.k(4.8, **lean); a.k(5.6, hrot=(0, 0, 0), bend=0.0, pos=(0, 0, 0), look=(0, 0, 0))
    def put(t, x, y): a.k(t, **GR["cloth"].hand("w", (x, y, .89), (.2, -.98, 0), (0, 0, -1)))
    a.hold(.2, "hR", "oR", "gR"); put(1.1, -.08, -.30); t = 1.1; i = 0
    while t < 4.5: t = round(t + .42, 2); i += 1; put(t, (.08, -.22)[(i + 1) % 2], -.30 - .028 * (i % 3))
    a.k(t, gR=.1); a.k(1.1, eR=(-.9, .2, -.4)); a.k(5.5, hR=HANG_R, oR=None, gR=.3)
    last = (-.08, -.30)
    k_ = 1.1; i_ = 0
    while k_ < 4.5: k_ = round(k_ + .42, 2); i_ += 1; last = ((.08, -.22)[(i_ + 1) % 2], -.30 - .028 * (i_ % 3))
    cl.at(0, (-.08, -.30, .891), (0, 0, -78)).at(1.1, (-.08, -.30, .891), (0, 0, -78)).at(4.7, (*last, .891), (0, 0, -78)).grab(1.1, 4.7, "R", g=GR["cloth"])
    a.k(1.2, hL=w(.2, -.28, .915), oL=o("w", (-.2, -.98, 0), (0, 0, -1)), gL=.05, eL=(.9, .3, -.3)); a.hold(.3, "hL", "oL"); a.k(4.7, hL=w(.2, -.28, .915), oL=o("w", (-.2, -.98, 0), (0, 0, -1))); a.k(5.5, hL=HANG_L, oL=None, gL=.3)
    a.cam = dict(center=(0, -.2, .9), scale=1.8)
def long_tool(a, name, head_parts, length, traj, uR=.12, uL=.34):
    pr = a.prop(Prop(name, [cyl((.022, .022, length), (0, 0, length / 2), "wood")] + head_parts))
    for t, tip, top in traj:
        d = (Vector(top) - Vector(tip)).normalized(); e = Vector((0, 0, 1)).rotation_difference(d).to_euler("XYZ")
        pr.at(t, tip, (math.degrees(e.x), math.degrees(e.y), math.degrees(e.z)))
        for s, u in (("R", uR), ("L", uL)):
            at = Vector(tip) + d * (length - u)
            f = Vector((.7, -.7, 0)) if s == "R" else Vector((-.7, -.7, 0)); f = (f - d * f.dot(d)).normalized(); n = d.cross(f) * (1 if s == "R" else -1)
            if n.x * (1 if s == "R" else -1) < 0: n = -n
            a.k(t, **GR["broom" + s].hand("w", at, tuple(f), tuple(n)))
    for s in "RL": a.grip(GR["broom" + s], 0, a.dur, [cyl((.022, .022, .5), (0, 0, 0), "wood")])
    return pr
@action("ほうきで掃く", 5.6)
def sweep(a):
    L = 1.36; traj = []; t = 0.0; i = 0
    while t <= 5.6:
        k = i % 2; tip = ((.17, -.74, .02) if k == 0 else (-.15, -.60, .03)); top = ((.01, -.21, 1.25) if k == 0 else (-.07, -.19, 1.27)); traj.append((t, tip, top)); t = round(t + (.55 if k == 0 else .45), 2); i += 1
    long_tool(a, "broom", [box((.24, .05, .09), (0, 0, .02), "yellow"), box((.24, .06, .025), (0, 0, .075), "red")], L, traj, .07, .26)
    a.k(0, bend=14.0, hrot=(8, 0, 0), look=(14, 0, 0), pos=(0, .03, -.035), eL=(.6, .55, -.6), eR=(-.9, .35, -.3), fL=(.085, -.07, .14), fR=(-.085, .09, .14))
    t = 0.0; i = 0
    while t <= 5.6:
        k = i % 2; a.k(t, twist=(7.0 if k == 0 else -9.0), look=(14, 7 if k == 0 else -8, 0)); t = round(t + (.55 if k == 0 else .45), 2); i += 1
    a.cam = dict(center=(0, -.3, .86), scale=2.0)
@action("掃除機をかける", 5.6)
def vacuum(a):
    L = 1.15; traj = []; t = 0.0; i = 0
    while t <= 5.6:
        k = i % 2; tip = ((-.13, -.93, .05) if k == 0 else (-.17, -.61, .05)); top = ((-.17, -.18, 1.12) if k == 0 else (-.23, -.03, 1.08)); traj.append((t, tip, top)); t = round(t + .7, 2); i += 1
    pr = a.prop(Prop("vac", [cyl((.028, .028, L), (0, 0, L / 2), "metal"), box((.26, .09, .05), (0, 0, -.005), "red"), cyl((.085, .085, .20), (0, 0, L - .33), "red"), cyl((.04, .04, .1), (0, 0, L - .02), "black")]))
    for t, tip, top in traj:
        d = (Vector(top) - Vector(tip)).normalized(); e = Vector((0, 0, 1)).rotation_difference(d).to_euler("XYZ"); pr.at(t, tip, tuple(math.degrees(x) for x in e))
        at = Vector(tip) + d * (L - .02); f = Vector((.6, -.8, 0)); f = (f - d * f.dot(d)).normalized(); n = d.cross(f)
        if n.x < 0: n = -n
        back = top[1] > -.1
        a.k(t, **GR["vac"].hand("w", at, tuple(f), tuple(n))); a.k(t, bend=(7.0 if back else 17.0), pos=(0, .06 if back else -.03, -.04 if back else -.055), look=(15, -4, 0))
    a.grip(GR["vac"], 0, 5.6, [cyl((.028, .028, .5), (0, 0, 0), "metal")])
    a.k(0, eR=(-.8, .55, -.25), fL=(.085, -.14, .14), fR=(-.085, .13, .14), hL=p(.17, -.06, .99), eL=(.9, .4, -.2), hrot=(6, 0, 0))
    a.cam = dict(center=(0, -.35, .86), scale=2.0)
@action("洗濯物を干す", 6.4)
def hang(a):
    LY, LZ = -.30, 1.52
    a.prop(Prop("rack", [cyl((.025, .025, 1.3), (0, 0, LZ), "metal", (0, 90, 0)), cyl((.03, .03, LZ), (-.65, 0, LZ / 2), "metal"), cyl((.03, .03, LZ), (.65, 0, LZ / 2), "metal")], (0, LY, 0)))
    towel = a.prop(Prop("towel", [box((.30, .012, .24), (0, 0, -.12), "pink")], (0, -.27, 1.19)))
    towel.solid = False
    def pinch(z, y=-.27): return dict(GR["towelL"].key("w", (0, y, z)), **GR["towelR"].key("w", (0, y, z)))
    a.grip(GR["towelL"], 0, 3.1, towel.parts); a.grip(GR["towelR"], 0, 3.1, towel.parts)             # 上端を親指と指で挟む
    low = pinch(1.19); hi = pinch(1.56)
    a.k(0, eL=(1, .25, -.3), eR=(-1, .25, -.3), look=(14, 0, 0), **low); a.k(.8, look=(14, 0, 0), **low)
    a.k(2.0, look=(-14, 0, 0), bend=-4.0, **hi); a.k(2.7, **hi, bend=-4.0); a.k(3.1, **pinch(1.535))
    ol = o("w", (-.05, -.35, .94), (0, -.94, -.35)); orr = o("w", (.05, -.35, .94), (0, -.94, -.35))
    a.k(3.3, hL=w(.15, -.17, 1.45), hR=w(-.15, -.17, 1.45))                  # 布の手前へ抜いてから、なでる
    a.k(3.5, oL=ol, oR=orr)
    for t, s in ((3.6, 1), (4.1, 0), (4.6, 1), (5.0, 0)):
        a.k(t, hL=w(.12 + .03 * s, -.215, 1.41 - .05 * s), hR=w(-.12 - .03 * s, -.215, 1.41 - .05 * s), gL=.2 + .4 * (1 - s), gR=.2 + .4 * (1 - s))
    a.k(6.2, hL=HANG_L, hR=HANG_R, oL=None, oR=None, gL=.3, gR=.3, look=(-3, 0, 0), bend=0.0, eL=DEFAULT["eL"], eR=DEFAULT["eR"])
    towel.at(.8, (0, -.27, 1.19)).at(2.0, (0, -.27, 1.56)).at(2.7, (0, -.27, 1.56)).at(3.1, (0, -.27, 1.535))
    a.f(5.2, 微笑み=0); a.f(6.0, 微笑み=.9)

# ===== 外出・金銭 =====
@action("支払う(レジ)", 5.4)
def pay(a):
    table(a, "register", 0, -.47, .98, .8, .36, "cream"); a.prop(Prop("tray", [box((.14, .10, .012), (0, 0, 0), "blue")], (-.10, -.33, .987)))
    wl = a.prop(Prop("wallet", [box((.11, .035, .085), (0, 0, 0), "red")], (.10, -.23, 1.16)))
    card = a.prop(Prop("card", [box((.085, .054, .003), (0, 0, 0), "yellow")], (.08, -.23, 1.17))).show(1.4, 5.4)
    wallet = dict(GR["wallet"].hand("c", (.085, -.235, 1.165), (-.75, -.6, .25), (-.15, .5, .85)), eL=(.8, .3, -.55))
    a.k(0, look=(14, 6, 0), **wallet); wl.grab(0, 5.4, "L", g=GR["wallet"])
    a.hold(.4, "hR", "oR", "gR"); inw = GR["card"].hand("c", (.035, -.255, 1.185), (.9, -.35, -.2), (0, .2, -1))
    a.k(1.2, **inw); a.k(1.7, **inw)
    tray = GR["card"].hand("w", (-.10, -.32, 1.012), (.2, -.95, -.25), (.95, .2, 0))
    a.k(2.6, look=(16, -8, 0), bend=14.0, **tray); a.k(3.0, **tray); a.k(3.8, hR=c(-.12, -.18, 1.08), oR=None, gR=.3, iR=.3, bend=0.0, look=(-2, 0, 0))
    a.k(4.4, bend=0.0, look=(-2, 0, 0)); a.k(4.8, bend=9.0, look=(14, 0, 0)); a.k(5.4, bend=0.0, look=(-2, 0, 0))
    card.grab(1.45, 2.95, "R", g=GR["card"]); card.at(2.9, (-.10, -.33, .997), (0, 0, 100))
    a.f(3.4, 微笑み=0); a.f(4.0, 微笑み=.9)
@action("傘を差して待つ", 5.6)
def umbrella(a):
    base = (-.07, -.20, 1.17)
    parts = [cyl((.014, .014, .74), (0, 0, .31), "metal"), cyl((.026, .026, .09), (0, 0, -.02), "wood")]
    parts += [("cone", (.90, .90, .17), (0, 0, .665), "blue"), cyl((.012, .012, .06), (0, 0, .77), "metal")]
    um = a.prop(Prop("umbrella", parts, base, (0, 0, 0)))
    for t, dx, dz in ((0, 0, 0), (1.4, .006, .008), (2.8, 0, 0), (4.2, -.006, .008), (5.6, 0, 0)):
        a.k(t, eR=(-.65, .25, -.72), **GR["umbrella"].key("w", (base[0] + dx, base[1], base[2] + dz), RZ(-49)))
    um.grab(0, 5.6, "R", g=GR["umbrella"])
    a.k(0, look=(0, 0, 0)); a.k(1.5, look=(-17, 14, 4)); a.k(2.7, look=(-17, 14, 4)); a.k(3.6, look=(2, -22, 0)); a.k(4.7, look=(2, -22, 0)); a.k(5.6, look=(0, 0, 0))
    a.k(1.6, hL=HANG_L); a.k(2.2, hL=c(.28, -.23, 1.17), oL=o("c", (.4, -.9, 0), (0, 0, 1)), gL=0.0); a.k(2.9, hL=c(.28, -.23, 1.17), oL=o("c", (.4, -.9, 0), (0, 0, 1)), gL=0.0); a.k(3.7, hL=HANG_L, oL=None, gL=.3)
    a.cam = dict(center=(0, 0, 1.0), scale=2.2)
