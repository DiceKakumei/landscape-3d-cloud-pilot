"""服の部品(襟・前立て・ポケット・フード)と小物"""
from head import *


def fl(b, hem=0., q0=.50, q1=.36, neck=.45): return lambda q: b * (1 - neck * ss(.795, .85, q)) + hem * ss(q0, q1, q)


def neckline(M, ez, zq, a0, n, dz=0., drop=0.):
    """首まわりの曲線。a0=前の開き角(度)。右前→後ろ→左前"""
    th = np.radians(90 - np.linspace(a0, 360 - a0, n)); z = np.full(n, zq * M.H) + dz * (np.sin(th) * .5 - .5) * -1 - drop * ss(-.2, 1, np.sin(th)); a, f, k, c = M.sec(z); e = ez(z / M.H); P = np.stack((np.cos(th) * (a + e), c + np.sin(th) * (np.where(np.sin(th) > 0, f, k) + e), z), 1); return P, np.stack((np.cos(th), np.sin(th), 0 * th), 1), np.abs(np.linspace(-1, 1, n))


def band(M, base, out, prof, col, tile='plain', rough=.85, w=None, uv_swap=False):
    """曲線に沿って断面 prof[n,m,(外,上)] を流す(閉じた断面=厚みのある布)"""
    prof = np.broadcast_to(np.asarray(prof, float), (len(base),) + np.asarray(prof).shape[-2:]); P = base[:, None] + out[:, None] * prof[..., :1] + np.array((0, 0, 1.)) * prof[..., 1:]; V, F, UV = grid(P, True); m = P.shape[1]; V, F, UV = cap(V, F, UV, range(m), False); V, F, UV = cap(V, F, UV, range(len(V) - 1 - m, len(V) - 1), True)
    if uv_swap: UV = UV[..., ::-1]
    M.b.add(V, F, CLOTH, col, M.torso_w(V) if w is None else np.repeat(w, len(V), 0), UV, tile, rough, M.coll(V[:, 2]), flip=vol(V, F) < 0)


def mixp(A, C, t): return np.asarray(A)[None] * (1 - t)[:, None, None] + np.asarray(C)[None] * t[:, None, None]


def collar(M, ez, col, a0=8, zq=.846, h=.030, d=.045, tip=.030, tile='plain', rough=.85, n=21, drop=.0):
    """折り返し襟(台襟+羽根)。tip=前の羽根の長さの追加"""
    B_, O, t = neckline(M, ez, zq, a0, n, drop=drop); k = d + tip * ss(.45, 1., t); th = np.arctan2(O[:, 1], O[:, 0]); r = lambda z: np.linalg.norm((M.garment(z, th, ez) - B_)[:, :2] * O[:, :2], axis=1)      # 羽根は肩の傾きに沿わせる
    prof = [np.stack((x + 0 * t, z + 0 * t), 1) for x, z in ((-.002, -.006), (0, h), (.004, h + .003), (.009, h - .001))] + [np.stack((np.clip(r(B_[:, 2] - k * q), .006, .034 + .022 * q) + .010, -k * q), 1) for q in (.35, .7, 1.)] + [np.stack((np.clip(r(B_[:, 2] - k), .006, .056) + .001, -k - .002), 1), np.stack((.004 + 0 * t, h - .012 + 0 * t), 1)]; band(M, B_, O, np.stack(prof, 1), col, tile, rough)


def stand(M, ez, col, h=.055, a0=4, zq=.842, tile='plain', rough=.6, out=.018, n=21, drop=0.): B_, O, t = neckline(M, ez, zq, a0, n, drop=drop); band(M, B_, O, ((-.004, -.012), (0, h * .5), (.002, h), (out * .5, h + .006), (out, h), (out + .004, h * .5), (out, -.012)), col, tile, rough)


def turtle(M, col, roll=True, tile='rib'):
    n = 20; th = np.arange(n + 1) / n * math.tau + math.pi / 2; r = .0605 if M.m else .0515; b = np.stack((np.cos(th) * r, -.004 + np.sin(th) * r * 1.05, np.full(n + 1, .842 * M.H)), 1); o = np.stack((np.cos(th), np.sin(th), 0 * th), 1); h = .050 if roll else .018; band(M, b, o, ((-.002, -.02), (.0, h), (.006, h + .004), (.012, h - .004), (.013, h * .25), (.010, -.02)), col, tile, .9, bone(1, neck=.6, chest=.4))


def hood(M, ez, col, col2=None, size=1., tile='knit', rough=.85, n=21):
    """背中に垂れたフード"""
    B_, O, t = neckline(M, ez, .838, 14, n, drop=.018); k = (1 - ss(.35, 1., t)) * size; a = np.arange(10) / 10 * math.tau; r1, r2 = .016 + .036 * k, .022 + .052 * k; prof = np.stack((.016 + .034 * k[:, None] + r1[:, None] * np.cos(a) + .012 * k[:, None] * -np.sin(a), .006 - .034 * k[:, None] + r2[:, None] * np.sin(a)), -1); band(M, B_, O, prof, col, tile, rough)
    band(M, B_, O, np.stack((np.stack((-.004 + 0 * t, .0 * t), 1), np.stack((.004 + .010 * k, .030 + .020 * k), 1), np.stack((.014 + .030 * k, .034 + .018 * k), 1), np.stack((.020 + .030 * k, .024 + .010 * k), 1), np.stack((.006 + .010 * k, .012 + .0 * k), 1)), 1), col if col2 is None else col2, tile, rough)


def lapel(M, G, col, zv, zn, wmax, off=.007, notch=.66, rough=.85):
    """返り襟"""
    for sx in (1, -1):
        t = np.linspace(0, 1, 10); z = zv + (zn - zv) * t; W = wmax * np.where(t < notch, (t / notch) ** .72, 1 - .55 * ss(notch, notch + .06, t) - .12 * (t - notch) / (1 - notch)); w = np.linspace(0, 1, 5); x = np.array([G['op'](q) for q in z])[:, None] - .003 + W[:, None] * w; Z = z[:, None] + (.012 * ss(0, 1, t) * 1.)[:, None] * w - .020 * (gs(t, notch, .1))[:, None] * 0; M.plate(G, x * sx, Z, off + .006 * np.sin(math.pi * w) * np.sin(math.pi * np.minimum(t * 1.2, 1))[:, None], col, 'plain', rough)


def flap(M, G, x, z, w, h, col, off=.007, tilt=.0, rough=.85, tile='plain'):
    for sx in (1, -1): u = np.linspace(-w / 2, w / 2, 4); v = np.linspace(0, -h, 3); M.plate(G, np.repeat((sx * (x + u))[None], 3, 0), z + v[:, None] + u * tilt, off, col, tile, rough)


def welt(M, G, x, z, l, col, rough=.85, w=.020):
    """斜めの玉縁ポケット"""
    for sx in (1, -1): t = np.linspace(-.5, .5, 4)[:, None]; u = np.linspace(-.5, .5, 3); M.plate(G, sx * (x - t * l * .38 + u * w), z + t * l + u * w * .3, .006, col, 'plain', rough, flat=3)


def strip(M, G, x0, z0, z1, w, col, off=.004, rough=.85, n=17, tile='plain', flat=0): z = np.linspace(z0, z1, n)[:, None]; M.plate(G, np.repeat((x0 + np.linspace(-w / 2, w / 2, 3))[None], n, 0), np.repeat(z, 3, 1), off + .002, col, tile, rough, flat=flat)


def tie(M, G, zb, col):
    zt = .836 * M.H; t = np.linspace(0, 1, 9)[:, None]; w = np.interp(t, (0, .06, .12, .16, 1), (.034, .030, .022, .026, .062)); M.plate(G, w * np.linspace(-.5, .5, 5), zt + (zb - zt) * t + 0 * w * np.linspace(-.5, .5, 5), .008 + .006 * gs(t, .05, .06), col, 'plain', .55)


def inner(M, kind, col, zb=.55, tcol=None):
    H = M.H; e = fl(.009, neck=.6); G = M.shell(zb * H, (.846 if kind == 'shirt' else .842) * H, e, col, 'plain' if kind == 'shirt' else 'rib', nr=6, nc=15, front=1.35)
    if kind == 'shirt': collar(M, e, col, a0=6, zq=.846, h=.020, d=.016, tip=.024, n=17, drop=.012); tie(M, G, zb * H, tcol) if tcol is not None else [M.button(G, 0, q * H, .005, (.9, .9, .88)) for q in np.arange(zb + .03, .82, .045)]
    elif kind == 'turtle': turtle(M, col)
    else: turtle(M, col, False)
    return G


def outer(M, kind, col, col2=None, **o):
    """上着一式。胴の情報 G と、髪を外へ逃がす厚みを返す"""
    H = M.H; g = M.g; M.b.lay = .016; col = np.asarray(col); dk = col * .8; col2 = dk if col2 is None else np.asarray(col2); hem = o.get('hem'); btn = o.get('btn', (.10, .085, .07)); by = .0; ex = .03
    if kind in ('chester', 'suit', 'blazer', 'double'):
        ez = fl(.020 if kind in ('chester', 'double') else .015, .020 if kind in ('chester', 'double') else .006); hem = hem or (.325 if kind in ('chester', 'double') else .455); zv = o.get('zv', .665 if kind != 'suit' else .655) * H; zn = .846 * H; ow = o.get('open', 0.)
        op = lambda z: max(np.interp(z, (zv, zn), (0, .058 if M.m else .050)), ow * ss(hem * H - .1, zv, z) + ow * .8 if ow else 0.)
        G = M.shell(hem * H, .850 * H, ez, col, 'coat', nr=13, op=op, drape=.010 if hem < .42 else .003); lapel(M, G, col * .96, zv, .812 * H, (.080 if M.m else .072) * (1.15 if kind == 'double' else 1), notch=.72); collar(M, ez, col * .93, a0=38, zq=.843, h=.020, d=.034, tip=.010); y = .0 if kind == 'double' else 0
        for q in ((0,) if kind in ('suit', 'blazer') else (0, .075, .15)):
            for x in ((.010,) if kind != 'double' else (.055, -.055)): M.button(G, x, zv - .012 - q * H * .9, .011 if kind != 'suit' else .008, btn)
        if kind == 'suit' or kind == 'blazer': M.button(G, .010, zv - .012 - .055 * H, .008, btn)
        flap(M, G, .098 if M.m else .088, (.535 if kind != 'suit' else .545) * H, .125, .048, col * .97, tilt=-.10); s_e, tl, bl, cuff = .013 if kind != 'suit' else .008, 'sleeve', None, None
        if o.get('patch') is not None: u, v = np.meshgrid(np.linspace(-.026, .026, 4), np.linspace(-.034, .034, 4)); M.plate(G, -(.085 + u), .745 * H + v, .004, o['patch'], 'plain', .7)
    elif kind in ('soutien', 'trench', 'duffle'):
        ez = fl(.024, .026); hem = hem or .33; G = M.shell(hem * H, .850 * H, ez, col, 'coat', nr=13, drape=.010); strip(M, G, .006, hem * H + .02, .835 * H, .060, col * .97, .005)
        if kind == 'duffle':
            hood(M, ez, col * .97, size=1.05, tile='plain'); flap(M, G, .098, .55 * H, .135, .16, col * .97, .006); flap(M, G, .098, .555 * H, .145, .05, col * .95, .010)
            for q in (.79, .72, .65, .58): t = np.linspace(-.045, .045, 5); c = M.on(G, t, np.full(5, q * H), .014); V, F, UV = grid(tube(c[1:4], np.array((.004, .0065, .004))[:, None].repeat(2, 1), 6, (0, 0, 1)), True); M.b.add(V, F, CLOTH, (.55, .40, .25), M.torso_w(V), UV, 'plain', .45, flip=vol(V, F) < 0); V, F, UV = grid(tube(M.on(G, np.linspace(-.075, .075, 7), np.full(7, q * H), .008), (.0028, .0028), 4, (0, 0, 1)), True); M.b.add(V, F, CLOTH, (.12, .09, .07), M.torso_w(V), UV, 'plain', .7, flip=vol(V, F) < 0)
        else:
            collar(M, ez, col * .96, a0=5, h=.034, d=.052, tip=.034); [M.button(G, .006, q * H, .0105, btn) for q in np.arange(hem + .12, .82, .082)]; welt(M, G, .100, .575 * H, .15, col * .95)
            if kind == 'trench': z = .625 * H; n = 24; th = np.linspace(0, math.tau, n + 1) + math.pi / 2; P = M.garment(np.full(n + 1, z), th, lambda q: ez(q) + .004); band(M, P, np.stack((np.cos(th), np.sin(th), 0 * th), 1), ((0, -.018), (0, .018), (.006, .017), (.006, -.017)), col * .93); M.plate(G, np.array((-.03, 0, .03)) + np.zeros((3, 1)), z + np.array((-.023, 0, .023))[:, None], .014, (.16, .11, .08), 'plain', .4)
        s_e, tl, bl, cuff = .015, 'sleeve', None, (.90, col * .92) if kind != 'trench' else (.88, col * .9)
    elif kind in ('down', 'longdown', 'vest'):
        nb = o.get('nb', 10); hem = hem or (.47 if kind != 'longdown' else .30); nb = nb if kind != 'longdown' else 15; z0, z1 = hem * H, .848 * H; ph = lambda z: np.clip((z - z0) / (z1 - z0), 0, 1) * nb; zs = np.unique(np.concatenate([z0 + (z1 - z0) * (np.arange(nb) + q) / nb for q in (.03, .30, .70)] + [(z0, z1)])); ez = fl(.022, 0, neck=.35); eb = lambda z, th: .017 * np.abs(np.sin(math.pi * ph(z))) ** .6 * (1 - .5 * ss(nb - 2, nb, ph(z)))
        G = M.shell(z0, z1, ez, col, 'down', eb=eb, zs=zs, rough=.45, nc=32, tilev=lambda q: np.clip((q * H - z0) / (z1 - z0), 0, 1) * .999); strip(M, G, 0, z0 + .005, z1 - .01, .030, col * .9, .003, .45, n=40, flat=6); strip(M, G, 0, z0 + .005, z1 - .01, .008, (.55, .55, .56), .006, .3, n=40, flat=6)
        if o.get('hood', 1): hood(M, ez, col, size=.95, tile='down', rough=.45); stand(M, ez, col, .045, rough=.45, out=.020)
        else: stand(M, ez, col, .062, rough=.45, out=.022)
        welt(M, G, .115, (.55 if kind != 'longdown' else .56) * H, .15, dk, .45); s_e, tl, bl, cuff = .020, 'sleeve_down', lambda t: .012 * np.abs(np.sin(math.pi * t * 9)) ** .6 * (1 - ss(.9, 1, t)), None; ex = .045
        if kind == 'vest': s_e, tl, bl, cuff = .012, 'sleeve', None, None
    elif kind in ('blouson', 'ma1', 'boa', 'denim', 'coach', 'leather'):
        hem = hem or .485; z0 = hem * H; ez = fl(.020 if kind != 'denim' else .015); rib = kind in ('blouson', 'ma1'); r = .55 if kind in ('ma1', 'coach') else .35 if kind == 'leather' else .9; eb = lambda z, th: .020 * gs(z, z0 + .085, .045) - (.008 if rib else 0) * (1 - ss(z0 + .045, z0 + .065, z)); zs = np.unique(np.concatenate(((z0, z0 + .05, z0 + .062, z0 + .085), M.rows(z0 + .13, .846 * H, 7)))); G = M.shell(z0, .846 * H, ez, col, 'knit', eb=eb if rib else None, zs=zs, rough=r, trim=(z0 + .055, 9, col2) if rib else None)
        if kind == 'denim': strip(M, G, 0, z0, .835 * H, .040, col * .92, .005, tile='plain'); [M.button(G, 0, q * H, .008, (.62, .50, .34)) for q in np.arange(hem + .03, .83, .055)]; flap(M, G, .085, .765 * H, .105, .045, col * .92, .006); collar(M, ez, col * .95, a0=8, h=.024, d=.042, tip=.03)
        else:
            strip(M, G, 0, z0 + .005, .838 * H, .012, (.60, .58, .52) if kind != 'coach' else btn, .006, .3)
            if kind == 'boa': stand(M, ez, col, .060, rough=.95, out=.022, tile='rib'); flap(M, G, .085, .74 * H, .10, .10, col2, .006)
            elif kind == 'leather': collar(M, ez, col, a0=16, h=.024, d=.045, tip=.04, rough=.35)
            elif kind == 'coach': collar(M, ez, col, a0=8, h=.022, d=.042, tip=.032, rough=.5)
            else: stand(M, ez, col2, .038, rough=.9, out=.012, tile='rib')
            welt(M, G, .110, .565 * H, .13, dk, r)
        s_e, tl, bl, cuff = .016, 'sleeve', (lambda t: .010 * gs(t, .86, .06)) if rib else None, (.93, col2) if rib else None
    elif kind in ('hoodie', 'sweat', 'knit', 'cardigan'):
        hem = hem or .475; z0 = hem * H; ez = fl(.020); eb = lambda z, th: .014 * gs(z, z0 + .085, .04) - .006 * (1 - ss(z0 + .045, z0 + .062, z)); zs = np.unique(np.concatenate(((z0, z0 + .05, z0 + .062, z0 + .085), M.rows(z0 + .13, .845 * H, 7)))); G = M.shell(z0, .845 * H, ez, col, 'knit', eb=eb, zs=zs, rough=.92, trim=(z0 + .055, 9, col * .93))
        if kind == 'hoodie':
            hood(M, ez, col); x = np.array((.045, .105, .105, .11, .045)); u = np.linspace(-1, 1, 7); z = np.linspace(.505, .59, 4) * H; M.plate(G, np.interp(z, (z[0], z[2], z[3]), (.13, .10, .075))[:, None] * u, np.repeat(z[:, None], 7, 1), .010, col * .96, 'plain', .92)
            for sx in (1, -1): V, F, UV = grid(tube(M.on(G, np.array((.030, .034, .033, .036)) * sx, np.array((.835, .80, .775, .745)) * H, .010), (.003, .003), 5, (1, 0, 0)), True); M.b.add(V, F, CLOTH, o.get('cord', (.85, .84, .80)), M.torso_w(V), UV, 'plain', .8, flip=vol(V, F) < 0)
        elif o.get('neck') == 'turtle': turtle(M, col)
        else: turtle(M, col * .95, False)
        s_e, tl, bl, cuff = .012, 'sleeve', lambda t: .009 * gs(t, .86, .06), (.93, col * .93)
    for q in 'RL': M.sleeve(q, s_e, col if kind != 'vest' else np.asarray(o['scol']), tl, bulge=bl, cuff=cuff, nr=np.unique(np.concatenate([(np.arange(9) + q) / 9 for q in (.03, .30, .70)] + [(0, 1.)])) if tl == 'sleeve_down' else 15, nc=12 if tl == 'sleeve_down' else 14, rough=.45 if tl == 'sleeve_down' else (r if kind in ('ma1', 'leather', 'coach') else .88))
    if kind in ('chester', 'soutien', 'suit', 'blazer', 'double', 'trench', 'duffle'):                      # 袖口のボタン・袖タブ
        for q, sx in (('R', 1), ('L', -1)): W = M.J[B['hand' + q]]; c = W + np.array((sx * .030, -.030, .035)); V, F, UV = grid(tube(np.stack((c, c + (sx * .007, -.007, 0))), (.007, .007), 7, (0, 0, 1)), True); V, F, UV = cap(V, F, UV, range(7, 14), True); M.b.add(V, F, CLOTH, btn, bone(len(V), **{'farm' + q: 1.}), None, 'plain', .35, flip=vol(V, F) < 0)
    M.b.lay = 0.; pk = M.on(G, .140 if M.m else .124, .575 * H, -.006).reshape(3); g['pk'] = [float(x) for x in pk]; M.G = G; M.hem = hem; return G


def back(M, ez, extra=.012, collar_r=.078):
    """髪が服にめり込まないように外へ出す"""
    def f(P, front=False):
        P = P.copy(); q = P.reshape(-1, 3); w = ss(.865, .825, q[:, 2] / M.H); lim = .068 if front else .084; q[:, 0] += w * (lim * np.tanh(q[:, 0] / lim) - q[:, 0]); q[:, 1] += w * (.022 if front else -.015); z = np.minimum(q[:, 2], .87 * M.H); a, fr, bk, c = M.sec(z); e = ez(z / M.H) + extra; a, b = np.maximum(a + e, collar_r), np.maximum(np.where(q[:, 1] > c, fr, bk) + e, collar_r); r = np.hypot(q[:, 0] / a, (q[:, 1] - c) / b); h = ss(.875, .855, q[:, 2] / M.H); q[:, 0] *= 1 + .42 * h * (np.maximum(r, 1) / np.maximum(r, .4) - 1); sg = 1 if front else -1; yt = c + sg * b * np.sqrt(np.maximum(1 - (q[:, 0] / a) ** 2, 0)) * (1 + .10 * np.minimum(r, 1)); q[:, 1] += h * (sg * np.maximum(sg * q[:, 1], sg * yt) - q[:, 1])
        return P                                                              # 横へは広げず、背中(胸)の面まで出すだけ
    return f


def skirt(M, col, hem=.27, flare=.06, pleat=0, tile='skirt', z1=.615, rough=.88, nr=8):
    H = M.H; z = np.linspace(hem * H, min(z1, getattr(M, 'hem', 9) + .05) * H, nr); t = 1 - (z - z[0]) / (z[-1] - z[0]); nc = pleat * 3 if pleat else 40; th = np.arange(nc) / nc * math.tau + math.pi / 2; a, f, k, c = M.sec(np.maximum(z, .49 * H)); e = .008 + flare * t ** 1.1; w = np.tile((0., 1., .15), pleat) * .018 if pleat else .012 * np.sin(9 * th) + .008 * np.sin(5 * th + 1); r = e[:, None] + w * (t[:, None] if pleat else t[:, None] ** 1.3); P = np.stack((np.cos(th) * (a[:, None] + r), c[:, None] + np.sin(th) * (np.where(np.sin(th) > 0, f[:, None], k[:, None]) + r), np.repeat(z[:, None], nc, 1)), -1); P = np.concatenate((P[:1] * (.93, .93, 1) + (0, 0, .02), P)); V, F, UV = grid(P, True, None, np.concatenate(((0,), np.linspace(0, 1, nr)))); C = np.asarray(col) * (1 - .22 * np.tile((1., 0., .6), pleat * (nr + 1)) if pleat else np.ones(nc * (nr + 1)))[:, None]; M.b.add(V, F, CLOTH, C, M.torso_w(V), UV, 'plain' if pleat else tile, rough, M.coll(V[:, 2]), flip=vol(V, F) < 0)


# ---------------------------------------------------------------- 小物
def muffler(M, G, col, ends=1, col2=None):
    n = 22; th = np.linspace(0, math.tau, n + 1) + math.pi / 2; col = np.asarray(col); w = bone(1, chest=.55, neck=.45)
    for i, (r, z, ra, rz, tw) in enumerate(((.082, .848, .026, .036, .010), (.090, .868, .024, .030, -.008))):
        k = 1. if M.m else .90; b = np.stack((np.cos(th) * r * k, .002 + np.sin(th) * r * 1.05 * k, z * M.H + tw * np.cos(th) - .012 * np.sin(th) + .004 * np.sin(3 * th + i)), 1); a = np.arange(9) / 9 * math.tau; prof = np.stack(((ra * (1 + .10 * np.sin(4 * th + i)))[:, None] * np.cos(a), rz * np.sin(a)[None] + 0 * th[:, None]), -1); band(M, b, np.stack((np.cos(th), np.sin(th), 0 * th), 1), prof, col * (1 - .06 * i), 'rib', .95, w)
    if ends:
        for x, zb, o in ((-.030, .665, .030), (.035, .70, .020))[:ends + 1]: z = np.linspace(.85 * M.H, zb * M.H, 8)[:, None]; u = np.linspace(-.5, .5, 5); M.plate(G, x + u * .085 * np.interp(z, (zb * M.H, .85 * M.H), (1.1, .7)), z + 0 * u, o + .008 * np.cos(u * 9), col, 'rib', .95)


def strapc(M, G, x, z0, z1, off=.010, n=9):
    """肩を越えるひもの通り道(前 z0 → 肩 → 後ろ z1)"""
    P = G['P']; H = M.H; z = np.linspace(z0, .80 * H, n); ez = G['ez']; F_ = M.on(G, np.full(n, x), z, off); sx = np.sign(x); zz = np.array((.812, .820, .828)) * H; a = M.sec(zz)[0] + ez(zz / H); top = np.interp(abs(x), a[::-1], zz[::-1]) if abs(x) < a[0] else .81 * H; c = M.sec(.815 * H)[3]; T = np.array(((x, c + .045, top + off), (x, c - .01, top + off + .006), (x, c - .06, top + off - .004))); zb = np.linspace(.79 * H, z1, n); A, f, k, cy = M.sec(zb); e = ez(zb / H); yb = cy - (k + e) * np.sqrt(np.maximum(1 - (x / (A + e)) ** 2, .1)) - off; return spline(np.concatenate((F_, T, np.stack((np.full(n, x), yb, zb), 1))), 18)


def ribbon(M, C, w, t, col, W, rough=.6, ref=(1, 0, 0)): T = tube(C, np.array(((t, w),)), 6, ref); V, F, UV = grid(T, True); M.b.add(V, F, CLOTH, col, W(V) if callable(W) else np.repeat(W, len(V), 0), UV, 'plain', rough, flip=vol(V, F) < 0)


def box(M, c, prof, col, W, rough=.55, n=20, tile='leather', p=4.5, xf=None):
    """角の丸い箱。prof=[(z, 半幅x, 半幅y, yずれ)]"""
    a = np.arange(n) / n * math.tau + math.pi / n; P = np.stack([np.stack((se(np.cos(a), p) * x, se(np.sin(a), p) * y + dy, np.full(n, z)), 1) for z, x, y, dy in prof]); P = (P if xf is None else P @ np.asarray(xf).T) + np.asarray(c); V, F, UV = grid(P, True); V, F, UV = cap(V, F, UV, range(n), False); V, F, UV = cap(V, F, UV, range(len(V) - 1 - n, len(V) - 1), True); M.b.add(V, F, CLOTH, col, np.repeat(W, len(V), 0), UV, tile, rough, flip=vol(V, F) < 0)


def backpack(M, G, col, col2=None, k=1.):
    H = M.H; col = np.asarray(col); col2 = col * .8 if col2 is None else col2; W = bone(1, chest=1.); z = .70 * H; y = -(M.sec(z)[2] + G['ez'](.70) + .018 - M.sec(z)[3]); y = float(y) - .055 * k; h = .20 * k; pr = [(-h, .10, .045, .01), (-h + .012, .130, .062, .0), (-h * .5, .142, .075, -.006), (0, .142, .072, -.004), (h * .55, .134, .062, .002), (h * .85, .112, .048, .008), (h, .070, .026, .012)]; box(M, (0, y, z), [(a, b * k, c * k, d) for a, b, c, d in pr], col, W, .6, tile='plain')
    box(M, (0, y - .068 * k, z - h * .42), [(-.085 * k, .085, .012, 0), (-.075 * k, .100 * k, .026, 0), (.05 * k, .100 * k, .026, 0), (.075 * k, .080 * k, .010, .004)], col2, W, .6, tile='plain'); th = np.linspace(0, math.pi, 7); ribbon(M, np.stack((np.cos(th) * .03, 0 * th + y + .03, z + h + np.sin(th) * .035), 1), .006, .004, col2, W)
    for sx in (1, -1): ribbon(M, strapc(M, G, sx * (.090 if M.m else .078), .66 * H, .74 * H, .012), .021, .005, col2, M.torso_w, .7)


def tote(M, G, col, q='R', canvas=True):
    """肩掛けトート"""
    sx = 1 if q == 'R' else -1; H = M.H; M.g['bag'] = 'chest'; x = sx * (M.shx - .012); z = .54 * H; c = np.array((sx * (M.sec(.56 * H)[0] + G['ez'](.56) + .050), -.055, z)); M.J[B['bag']] = (x, -.01, .81 * H); W = bone(1, bag=1.); R = Rz3(sx * .12); box(M, c, [(-.155, .035, .150, 0), (-.145, .045, .165, 0), (0, .048, .180, 0), (.145, .032, .190, 0), (.15, .026, .188, 0)], col, W, .85 if canvas else .4, tile='plain' if canvas else 'leather', p=5)
    for d in (.016, -.016): p = np.array((c + (sx * d, .085, .145), c + (sx * d * .6, .055, .26), (x + sx * .012, .025, .825 * H + .018), (x, -.012, .829 * H + .022), (x + sx * .012, -.050, .822 * H + .016), c + (sx * d * .6, -.075, .26), c + (sx * d, -.085, .145))); ribbon(M, spline(p, 16), .011, .003, np.asarray(col) * .82, W)


def Rz3(a): return pp.Rz(a)


def handbag(M, col, q='L', kind='hand'):
    sx = 1 if q == 'R' else -1; k = M.H / 1.6; W = M.J[B['hand' + q]]; g = W + np.array((-sx * .012, .006, -.088 * k)); M.J[B['bag']] = g; M.g['bag'] = 'hand' + q; w = bone(1, bag=1.); col = np.asarray(col)
    if kind == 'brief': pr = [(-.29, .030, .165, 0), (-.285, .042, .180, 0), (-.10, .044, .182, 0), (-.035, .026, .180, 0), (-.03, .015, .17, 0)]; top, wy = -.04, .06
    elif kind == 'paper': pr = [(-.36, .045, .115, 0), (-.355, .050, .120, 0), (-.10, .046, .120, 0), (-.095, .044, .118, 0)]; top, wy = -.10, .045
    else: pr = [(-.29, .045, .115, 0), (-.28, .058, .135, 0), (-.18, .056, .130, 0), (-.105, .030, .110, 0), (-.10, .020, .10, 0)]; top, wy = -.11, .055
    box(M, g, pr, col, w, .4 if kind != 'paper' else .7, tile='leather' if kind != 'paper' else 'plain'); 
    for d in (.014, -.014): t = np.linspace(-1, 1, 9); ribbon(M, g + np.stack((0 * t + d * (np.abs(t)), wy * se(t, 3), top * np.abs(t) ** 2.6 + .003), 1), .005, .004, col * .8, w)


def crossbody(M, G, col, q='L'):
    sx = -1 if q == 'L' else 1; H = M.H; t = np.linspace(0, 1, 12); xs = -sx * .085 + sx * .20 * t; z = .815 * H + (.60 - .815) * H * t; F_ = M.on(G, np.clip(xs, -.135, .135), z, .010); ribbon(M, F_, .010, .003, np.asarray(col) * .8, M.torso_w, .5); a, f, k, c = M.sec(z); e = G['ez'](z / H); y = c - (k + e) * np.sqrt(np.maximum(1 - (xs / (a + e)) ** 2, .05)) - .008; ribbon(M, np.stack((np.clip(xs, -.135, .135), y, z), 1), .010, .003, np.asarray(col) * .8, M.torso_w, .5)
    zc = .555 * H; x = sx * (M.sec(zc)[0] + G['ez'](.555) + .010); box(M, (x, .045, zc), [(-.07, .025, .085, 0), (-.06, .034, .10, 0), (.05, .034, .10, 0), (.07, .022, .085, 0)], col, bone(1, spine=.5, pelvis=.5), .4)


def phone(M, q):
    sx = 1 if q == 'R' else -1; k = M.H / 1.70; W = M.J[B['hand' + q]]; M.J[B['phone']] = W; c = W + np.array((-sx * .034, .006, -.100)) * k; w = bone(1, phone=1.); box(M, c, [(-.074, .0025, .033, 0), (-.072, .0042, .0355, 0), (.072, .0042, .0355, 0), (.074, .0025, .033, 0)], M.g.get('case', (.08, .08, .09)), w, .35, 12, 'plain', 8); y, z = np.meshgrid((-.032, .032), (-.069, .069)); V, F, UV = grid(np.stack((0 * y - sx * .0046, y, z), -1) + c); n = np.cross(V[1] - V[0], V[2] - V[0])[0]; M.b.add(V, F, SCREEN, (.72, .80, .92), np.repeat(w, 4, 0), UV, 'plain', .15, flip=n * -sx < 0)


def on_face(M, V, F, mat, col, tile='plain', rough=.5, UV=None): M.b.add(M.org + np.asarray(V).reshape(-1, 3) * M.k, F, mat, col, bone(np.asarray(V).reshape(-1, 3).shape[0], head=1.), UV, tile, rough, flip=vol(np.asarray(V).reshape(-1, 3), F) < 0)


def glasses(M, col, kind='wel', r=.0014):
    s = M.face
    if kind == 'half':                                                          # アセット庫の girl_glasses(自作)。顔幅に合わせて縮め、色だけ替える
        V, F = PARTS['girl_glasses_v'].astype(float), PARTS['girl_glasses_f']; q = .150 * (.4 + .6 * s.f['w']) / .172; V = np.stack((-V[:, 0] * q, .1025 - (V[:, 1] + .077) * .72, (V[:, 2] - .029) * q), 1); return M.b.add(M.org + V * M.k, np.concatenate((F, np.full((len(F), 1), -1)), 1), CLOTH, col, bone(len(V), head=1.), None, 'plain', .3)
    a = np.arange(18) / 18 * math.tau; w, h, p = dict(wel=(.0250, .0190, 3.), round=(.0238, .0215, 2.), half=(.0250, .0165, 3.4))[kind]; ys = s.front(np.array((0., s.ex + .018)), np.array((.004, -.004)))[:, 1]
    for sx in (1, -1):
        x = s.ex + .0015 + se(np.cos(a), p) * w; z = -.002 + se(np.sin(a), p) * h; y = .1005 - .25 * np.maximum(x - .012, 0) ** 1.0 * .55; C = np.stack((x * sx, y, z), 1); P = tube(C, (r * (1.25 if kind == 'wel' else .8), r), 5, (0, 1, 0), True); V, F, _ = grid(np.concatenate((P, P[:1])), True); on_face(M, V, F, CLOTH, col, rough=.3); e = C[np.argmax(x)]; V, F, _ = grid(tube(np.array((e + (0, 0, .004), (sx * .0735 * s.f['w'], .070, .003), (sx * .0775 * s.f['w'], .010, .002), (sx * .0765 * s.f['w'], -.012, -.010))), (r * .8, r * 1.3), 5, (0, 0, 1)), True); on_face(M, V, F, CLOTH, col, rough=.3)
    V, F, _ = grid(tube(np.array(((-.0105, .0985, .001), (0, .1015, .003), (.0105, .0985, .001))), (r, r), 5, (0, 0, 1)), True); on_face(M, V, F, CLOTH, col, rough=.3)


def mask(M, col=(.93, .93, .92)):
    s = M.face; az = np.linspace(-66, 66, 17); t = np.linspace(0, 1, 9); top = -10.5 - 6 * ss(5, 50, np.abs(az)); bot = -58 + 24 * ss(20, 66, np.abs(az)); D = dirs(np.broadcast_to(az, (9, 17)), top + (bot - top) * t[:, None]); P = s.cast(D.reshape(-1, 3), 0., False); r = np.linalg.norm(P - s.C0, axis=1).reshape(9, 17)
    for _ in range(6): q = np.pad(r, 1, 'edge'); r = np.maximum(r, (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 4)
    tip = s.front(0., -.0335) - s.C0; e = np.degrees(np.arctan2(tip[2], tip[1])); el = top + (bot - top) * t[:, None]; r = np.maximum(r, r + (np.linalg.norm(tip) + .002 - r) * np.exp(-(az / 17) ** 2 - ((el - e) / np.where(el > e, 7.5, 13)) ** 2)); r = r + .0035 - .002 * (np.abs(az) > 62) + .0011 * np.sin(t[:, None] * math.pi * 6) * (np.abs(az) < 60); P = s.C0 + D * r[..., None]; V, F, UV = grid(P); M.b.add(M.org + V * M.k, F, CLOTH, col, bone(len(V), head=1.), UV, 'plain', .9)
    for sx, j in ((1, -1), (-1, 0)):
        for i, z in ((1, .010), (7, -.030)): V, F, _ = grid(tube(np.array((P[i, j], (sx * .0755 * s.f['w'], .020, z * .6 - .004), (sx * .0785 * s.f['w'], -.008, z))), (.0012, .0012), 4, (0, 0, 1)), True); on_face(M, V, F, CLOTH, col)


def beanie(M, col):
    s = M.face; M.hat = True; col = np.asarray(col); nc = 40; az = np.arange(nc) / nc * 360 - 180; low = 30 - 26 * ss(20, 95, np.abs(az)) - 14 * ss(100, 180, np.abs(az)); R = []
    for t, o in ((0, .030), (.18, .026), (.4, .020), (.65, .017), (.85, .016), (.86, .021), (1., .021), (1.02, .012)): D = dirs(az, 89 + (low - 89) * t); R.append(s.cast(D, 0., False) + D * (o + .0012 * (np.arange(nc) % 2))[:, None])
    V, F, UV = grid(np.stack(R), True); V, F, UV = cap(V, F, UV, range(nc), False); on_face(M, V, F, CLOTH, np.concatenate((np.repeat(np.array((1, 1, 1, 1, .9, .92, .92, .7))[:, None], nc, 1).ravel(), (1,)))[:, None] * col, 'plain', .95, UV)


def ballcap(M, col):
    s = M.face; M.hat = True; col = np.asarray(col); nc = 28; az = np.arange(nc) / nc * 360 - 180; low = 27 - 14 * ss(30, 100, np.abs(az)) - 6 * ss(100, 180, np.abs(az)); R = [s.cast(dirs(az, 89 + (low - 89) * t), 0., False) + dirs(az, 89 + (low - 89) * t) * o for t, o in ((0, .020), (.3, .021), (.6, .020), (.9, .017), (1, .015), (1.01, .008))]; V, F, UV = grid(np.stack(R), True); V, F, UV = cap(V, F, UV, range(nc), False); on_face(M, V, F, CLOTH, col, 'plain', .85, UV)
    a = np.linspace(-62, 62, 13); e = s.cast(dirs(a, 27 - 14 * ss(30, 100, np.abs(a)) + 1), 0., False) + dirs(a, 24) * .013; out = np.stack((e[:, 0] * 1.02, e[:, 1] + .062 * np.cos(np.radians(a * 1.35)), e[:, 2] - .016 * np.cos(np.radians(a)) - .006), 1); m = (e + out) / 2 + (0, 0, .004); G = np.stack((e, m, out, out - (0, .001, .003), m - (0, 0, .004), e - (0, 0, .003))); V, F, UV = grid(G); on_face(M, V, F, CLOTH, col * .95, 'plain', .85, UV)


def headphone(M, col):
    s = M.face; a = np.linspace(0, math.pi, 13); P = s.cast(np.stack((np.cos(a), 0 * a - .05, np.sin(a)), 1), 0., False); P = P + unit_rows(P) * .024; V, F, _ = grid(tube(P, (.0045, .011), 6, (0, 1, 0)), True); on_face(M, V, F, CLOTH, col, rough=.4)
    for sx in (1, -1): an = np.arange(14) / 14 * math.tau; R = np.stack([np.stack((np.full(14, sx * x), -.004 + np.cos(an) * r * .85, -.010 + np.sin(an) * r), 1) for x, r in ((.074, .030), (.083, .036), (.094, .036), (.100, .030))]); V, F, UV = grid(R, True); V, F, UV = cap(V, F, UV, range(42, 56), True); on_face(M, V, F, CLOTH, col, rough=.4)


def earbud(M):
    for sx in (1, -1): b = np.array((sx * .0775, .006, -.014)); V, F, _ = grid(tube(b + np.array(((0, 0, .004), (sx * .002, .001, 0), (sx * .002, .004, -.012), (sx * .0015, .006, -.021))), np.array((.003, .0058, .0028, .0022))[:, None].repeat(2, 1), 7, (1, 0, 0)), True); on_face(M, V, F, CLOTH, (.95, .95, .95), rough=.25)
