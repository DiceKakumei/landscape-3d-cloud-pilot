"""アセット庫の自作部品のうち、街の屋上設備と小物で使うもの。関数はそのまま写し、色は props.py の PMAT で付け替える。
元: pipekit(背景/空中都市/コード/pipekit.py)、sky_maint(maint_v1.py)、sky_shop(shop_v1.py)。直すときは元を直して mkparts で作り直す"""
import math, random, json
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

RULES = dict(
    levels={'main': (.20, .34), 'branch': (.06, .12), 'terminal': (.03, .07)},   # 半径の範囲[m]
    branch_ratio=.6,          # 分岐の半径は親の0.6倍以下
    bend_R=2.0,               # エルボの曲げ半径 = 管の半径 × 2(主管は1.5)
    bend_R_main=1.5,
    clamp_every=1.5, flange_every=6.0,
    support_below=1.3,        # これより低い主管には床からの支持脚を付ける(1.5mごと)
    band_every=1.5,           # 主管の色帯(黄色)
    grid=.1,                  # 分岐の取り出し位置の刻み
    ends=('tee', 'wall', 'floor', 'ceiling'),
)
# 生成の範囲(設備層の通路): 右側の配管スペース y=-2.55〜-1.0、通路は y=-1.0〜+1.0 を空ける(天井近くの横断だけ可)
REGION_MAINT = dict(x0=-3.0, x1=3.0, wall_y=-2.55, aisle_y=-1.0, far_wall_y=2.1, floor=0.0, ceil=3.6)

COLORS = {   # 材質が無いときの色(設備層と同じ系統)
    'pipe_a': (.17, .21, .28), 'pipe_b': (.13, .16, .22), 'pipe_c': (.30, .34, .41), 'steel_dark': (.06, .065, .075),
    'steel': (.35, .36, .38), 'brass_ox': (.45, .32, .14), 'yellow': (.82, .58, .04), 'teal': (.10, .52, .48),
    'red': (.55, .05, .04), 'rubber': (.03, .03, .035),
}


# ============================================================ 形の部品
class Kit:
    def __init__(self):
        self.B = {}

    def bm(self, m):
        if m not in self.B:
            self.B[m] = bmesh.new()
        return self.B[m]

    @staticmethod
    def basis(d):
        d = Vector(d).normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        return u, d.cross(u)

    def ring(self, bm, c, d, r, seg):
        u, v = self.basis(d)
        return [bm.verts.new(Vector(c) + (u * math.cos(2 * math.pi * j / seg) + v * math.sin(2 * math.pi * j / seg)) * r) for j in range(seg)]

    def cyl(self, m, p0, p1, r, seg=16, r2=None):
        """円柱(r2で円錐台=レデューサ)。両端は蓋"""
        p0, p1 = Vector(p0), Vector(p1)
        if (p1 - p0).length < 1e-5:
            return
        bm = self.bm(m)
        a, b = self.ring(bm, p0, p1 - p0, r, seg), self.ring(bm, p1, p1 - p0, r if r2 is None else r2, seg)
        fs = [bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j])) for j in range(seg)]
        fs += [bm.faces.new(a[::-1]), bm.faces.new(b)]
        bmesh.ops.recalc_face_normals(bm, faces=fs)

    def sweep(self, m, pts, r, seg=16):
        bm = self.bm(m)
        pts = [Vector(p) for p in pts]
        n = len(pts)
        tg = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
        u, _ = self.basis(tg[0])
        rings = []
        for i in range(n):
            u = (u - tg[i] * u.dot(tg[i])).normalized()
            v = tg[i].cross(u)
            rings.append([bm.verts.new(pts[i] + (u * math.cos(2 * math.pi * j / seg) + v * math.sin(2 * math.pi * j / seg)) * r) for j in range(seg)])
        fs = [bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j])) for a, b in zip(rings, rings[1:]) for j in range(seg)]
        fs += [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])]
        bmesh.ops.recalc_face_normals(bm, faces=fs)

    def elbow(self, m, p, d1, d2, r, R, seg=16, N=10):
        """角pを、曲げ半径Rの90度エルボにする。d1=入る向き、d2=出る向き"""
        d1, d2, p = Vector(d1).normalized(), Vector(d2).normalized(), Vector(p)
        s0 = p - d1 * R
        c = s0 + d2 * R
        ax = d1.cross(d2).normalized()
        self.sweep(m, [c + Matrix.Rotation(math.radians(90 * i / N), 3, ax) @ (s0 - c) for i in range(N + 1)], r, seg)

    def sphere(self, m, c, r, seg=16):
        bmesh.ops.create_uvsphere(self.bm(m), u_segments=seg, v_segments=max(6, seg // 2), radius=r, matrix=Matrix.Translation(c))

    def box(self, m, c, s, d=(1, 0, 0)):
        """箱。d=箱のローカルX軸を向ける方向"""
        u, v = self.basis(d)
        M = Matrix((list(Vector(d).normalized()) + [0], list(u) + [0], list(v) + [0], [0, 0, 0, 1])).transposed()
        bmesh.ops.create_cube(self.bm(m), size=1.0, matrix=Matrix.Translation(c) @ M @ Matrix.Diagonal((s[0], s[1], s[2], 1)))

    def flange(self, p, d, r, mat='pipe_c', bolts=8):
        d = Vector(d).normalized()
        self.cyl(mat, Vector(p) - d * .02, Vector(p) + d * .02, r * 1.5, 24)
        u, v = self.basis(d)
        for i in range(bolts):
            a = 2 * math.pi * i / bolts
            q = Vector(p) + (u * math.cos(a) + v * math.sin(a)) * r * 1.25
            self.cyl('brass_ox', q - d * .03, q + d * .03, .009, 8)

    def clamp(self, p, d, r, mount, mat='steel_dark'):
        """固定バンド+取付け金具(mount=壁・天井へ向かう向き)"""
        d, mount, p = Vector(d).normalized(), Vector(mount).normalized(), Vector(p)
        self.cyl(mat, p - d * .045, p + d * .045, r * 1.1, 24)
        self.box(mat, p + mount * (r * 1.1 + .02), (.09, .09, .04), d if abs(d.dot(mount)) < .5 else (1, 0, 0))
        self.box(mat, p - mount * (r * 1.1 + .012), (.1, .08, .03), d if abs(d.dot(mount)) < .5 else (1, 0, 0))

    def band(self, p, d, r, mat, w=.07):
        d = Vector(d).normalized()
        self.cyl(mat, Vector(p) - d * w / 2, Vector(p) + d * w / 2, r * 1.07, 24)

    def plate(self, p, d, r, mat='steel_dark'):
        """壁・床・天井に付く角の取付け板(dは面の法線)"""
        d = Vector(d).normalized()
        self.box(mat, Vector(p), (.03, r * 3.4 + .06, r * 3.4 + .06), d)

    def support(self, p, r, floor=0.0, mat='steel_dark'):
        """床からの支持脚+受け皿+ベースプレート"""
        p = Vector(p)
        top = p.z - r
        self.box(mat, (p.x, p.y, (floor + top) / 2), (.12, .12, top - floor))
        self.box(mat, (p.x, p.y, top + .02), (.14, r * 2.1, .04))
        self.box(mat, (p.x, p.y, floor + .015), (.3, .3, .03))

    def to_objects(self, collection, name='pipes'):
        mats = {}
        obs = []
        for m, bm in self.B.items():
            for f in bm.faces:
                f.smooth = True
            me = bpy.data.meshes.new('%s_%s' % (name, m))
            bm.to_mesh(me)
            bm.free()
            mat = bpy.data.materials.get(m)
            if mat is None:                                    # 材質が無いときは単色で作る
                mat = bpy.data.materials.new(m)
                mat.use_nodes = True
                bs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
                bs.inputs['Base Color'].default_value = (*COLORS.get(m, (.3, .3, .3)), 1)
                bs.inputs['Roughness'].default_value = .4
                mat.diffuse_color = (*COLORS.get(m, (.3, .3, .3)), 1)
            me.materials.append(mat)
            ob = bpy.data.objects.new(me.name, me)
            collection.objects.link(ob)
            obs.append(ob)
        self.B = {}
        return obs


# ============================================================ spec から組み立てる
def _len_pts(pts):
    return sum((Vector(b) - Vector(a)).length for a, b in zip(pts, pts[1:]))


def _at(pts, s):
    """折れ線の始点から距離sの点と向き"""
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        L = (b - a).length
        if s <= L + 1e-6:
            return a + (b - a) * (s / L), (b - a).normalized()
        s -= L
    return Vector(pts[-1]), (Vector(pts[-1]) - Vector(pts[-2])).normalized()


def _end(kit, e, p, d, r, mat):
    """管の端の納まり。d=管が端へ向かう向き"""
    t = e.get('type', 'cap')
    if t == 'tee':                       # 親の管への接続: 親の表面に溶接ボス+親の中心に継手球
        pr = e['parent_r']
        kit.sphere(mat, p, min(r * 1.18, pr * .95), 16)
        kit.cyl(mat, p - d * (pr + .09), p - d * (pr - .01), r * 1.4, 16)
    elif t in ('wall', 'floor', 'ceiling'):
        kit.flange(p - d * .045, d, r)
        kit.plate(p, d, r)
    elif t == 'flange':
        kit.flange(p, d, r)
    else:                                 # cap: 端の蓋(閉止フランジ)
        kit.cyl(mat, p - d * .01, p + d * .03, r * 1.15, 16)


def build(spec, collection=None, name='pipes'):
    """spec = {'runs': [...], 'fittings': [...]}。runs の1本:
    {id, level(main/branch/terminal), r, mat, pts:[[x,y,z],...], start:{type,...}, end:{type,...},
     clamp_every, clamp_offset, mount:[x,y,z], flanges:[s,...], bands:[{s, mat}], supports:[s,...]}"""
    kit = Kit()
    for run in spec['runs']:
        r, mat, pts = run['r'], run.get('mat', 'pipe_c'), [Vector(p) for p in run['pts']]
        R = r * (RULES['bend_R_main'] if run.get('level') == 'main' else RULES['bend_R'])
        if len(pts) > 2:                                   # 短い区間ではエルボを小さくする(区間の45%まで)
            R = min(R, .45 * min((b - a).length for a, b in zip(pts, pts[1:])))
        # 直管(角は曲げ半径ぶん短くする)+エルボ
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            d = (b - a).normalized()
            ta = R if i > 0 else 0.0
            tb = R if i < len(pts) - 2 else 0.0
            kit.cyl(mat, a + d * ta, b - d * tb, r, 20 if r > .1 else 14)
            if i > 0 and abs((a - pts[i - 1]).normalized().dot(d)) < .99:
                kit.elbow(mat, a, (a - pts[i - 1]).normalized(), d, r, R, 20 if r > .1 else 14)
        L = _len_pts(pts)
        _end(kit, run.get('start', {}), pts[0], (pts[0] - pts[1]).normalized(), r, mat)
        _end(kit, run.get('end', {}), pts[-1], (pts[-1] - pts[-2]).normalized(), r, mat)
        ce = run.get('clamp_every')
        if ce:
            s = run.get('clamp_offset', ce / 2)
            while s < L - .1:
                p, d = _at(pts, s)
                kit.clamp(p, d, r, run.get('mount', (0, 0, 1)))
                s += ce
        for s in run.get('flanges', []):
            p, d = _at(pts, s)
            kit.flange(p, d, r)
        for b in run.get('bands', []):
            p, d = _at(pts, b['s'])
            kit.band(p, d, r, b['mat'], b.get('w', .07))
        for s in run.get('supports', []):
            p, d = _at(pts, s)
            kit.support(p, r)
    for f in spec.get('fittings', []):
        t = f['type']
        if t == 'reducer':
            kit.cyl(f.get('mat', 'pipe_a'), f['p0'], f['p1'], f['r0'], 32, f['r1'])
        elif t == 'valve':                # 手回しバルブ: 弁箱+ボンネット+ハンドル
            p, d = Vector(f['p']), Vector(f.get('stem', (0, 1, 0))).normalized()
            kit.sphere('steel_dark', p, f['r'] * 1.6, 16)
            kit.cyl('steel_dark', p, p + d * f['r'] * 3.2, f['r'] * .5, 14)
            c = p + d * f['r'] * 3.4
            u, v = Kit.basis(d)
            kit.sweep('red', [c + (u * math.cos(2 * math.pi * i / 24) + v * math.sin(2 * math.pi * i / 24)) * f['r'] * 2.2 for i in range(25)], .015, 8)
            for i in range(4):
                a = i * math.pi / 2 + .3
                kit.cyl('red', c, c + (u * math.cos(a) + v * math.sin(a)) * f['r'] * 2.2, .011, 8)
        elif t == 'gauge':                # 圧力計(取出し管の先)
            p, d = Vector(f['p']), Vector(f.get('dir', (0, 1, 0))).normalized()
            kit.cyl('steel', p, p + d * .25, .03, 10)
            kit.cyl('steel_dark', p + d * .25, p + d * .31, .13, 28)
            kit.cyl('white' if bpy.data.materials.get('gauge_w') is None else 'gauge_w', p + d * .31, p + d * .315, .12, 28)
    if collection is None:
        return kit
    return kit.to_objects(collection, name)


def check(spec):
    """ルールの検査: 宙に浮いた端が無いか・分岐の径が親より細いか・直交か。問題の一覧を返す"""
    ids = {r['id']: r for r in spec['runs']}
    bad = []
    for r in spec['runs']:
        for e in (r.get('start', {}), r.get('end', {})):
            if e.get('type', 'cap') == 'tee':
                p = ids.get(e.get('parent'))
                if p is None:
                    bad.append('%s: 親 %s が無い' % (r['id'], e.get('parent')))
                elif e is r.get('start') and r['r'] > p['r'] * .95:     # 枝分かれ(始点)は親より細く。合流(終点)は問わない
                    bad.append('%s: 親 %s より太い' % (r['id'], p['id']))
        for a, b in zip(r['pts'], r['pts'][1:]):
            if sum(abs(a[i] - b[i]) > 1e-6 for i in range(3)) != 1:
                bad.append('%s: 直交でない区間 %s→%s' % (r['id'], a, b))
    return bad


# ============================================================ sky_maint / sky_shop の部品(形は B に材質名ごとに溜まる)
WL, CZ = 2.1, 3.6          # 元の場面の左壁と天井の位置
B = {}


def bm_of(m):
    if m not in B:
        B[m] = bmesh.new()
    return B[m]


def box(m, c, s, bev=.006, rot=(0, 0, 0), seg=2):
    bm = bm_of(m)
    M = Matrix.Translation(c) @ Euler(tuple(math.radians(a) for a in rot)).to_matrix().to_4x4() @ Matrix.Diagonal((s[0], s[1], s[2], 1))
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    b = min(max(bev * 1.7, .007) if bev > 0 else 0, .45 * min(s))   # 工業部品の角R: 指定の1.7倍、最低7mm
    if b > .0007:
        edges = list({e for v in r['verts'] for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=b, segments=3 if b > .01 else seg, profile=.7, affect='EDGES')


def cyl(m, p0, p1, r, seg=14, r2=None, cap=True):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    h = d.length
    if h < 1e-6:
        return
    q = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    M = Matrix.Translation((p0 + p1) / 2) @ q
    bmesh.ops.create_cone(bm_of(m), cap_ends=cap, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=M)


def vcyl(m, x, y, z, r, h, seg=14, r2=None):
    cyl(m, (x, y, z - h / 2), (x, y, z + h / 2), r, seg, r2)


def xcyl(m, x0, x1, y, z, r, seg=16):
    cyl(m, (x0, y, z), (x1, y, z), r, seg)


def ycyl(m, x, y0, y1, z, r, seg=10):
    cyl(m, (x, y0, z), (x, y1, z), r, seg)


def sphere(m, c, r, sx=1.0, sy=1.0, sz=1.0, seg=14):
    M = Matrix.Translation(c) @ Matrix.Diagonal((sx, sy, sz, 1))
    bmesh.ops.create_uvsphere(bm_of(m), u_segments=seg, v_segments=max(6, seg // 2), radius=r, matrix=M)


def tube(m, pts, r, seg=12, closed=False):
    """折れ線に沿って円断面を掃引する(曲管・リング用)"""
    bm = bm_of(m)
    pts = [Vector(p) for p in pts]
    n = len(pts)
    tg = [((pts[(i + 1) % n] - pts[(i - 1) % n]) if closed else (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])).normalized() for i in range(n)]
    ref = Vector((0, 0, 1)) if abs(tg[0].z) < .9 else Vector((1, 0, 0))
    u = tg[0].cross(ref).normalized()
    rings = []
    for i in range(n):
        u = (u - tg[i] * u.dot(tg[i])).normalized()
        v = tg[i].cross(u)
        rings.append([bm.verts.new(pts[i] + (u * math.cos(2 * math.pi * j / seg) + v * math.sin(2 * math.pi * j / seg)) * r) for j in range(seg)])
    fs = []
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(seg):
            fs.append(bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j])))
    if not closed:
        fs.append(bm.faces.new(rings[0]))
        fs.append(bm.faces.new(rings[-1][::-1]))
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def leaf(base, d, L, W, roll=0.0, droop=.3, fold=.25, N=7, m='leaf1'):
    bm = bm_of(m)
    uvl = bm.loops.layers.uv.verify()
    d = Vector(d).normalized()
    s = d.cross(Vector((0, 0, 1)))
    if s.length < 1e-3:
        s = Vector((1, 0, 0))
    s.normalize()
    u = s.cross(d).normalized()
    R = Matrix.Rotation(roll, 3, d)
    s, u = R @ s, R @ u
    rows = []
    for i in range(N + 1):
        t = i / N
        c = Vector(base) + d * (L * t) + Vector((0, 0, -1)) * (droop * L * t * t)
        w = W * (math.sin(math.pi * t ** .72)) ** .85 if 0 < t < 1 else 0.0
        rows.append([(bm.verts.new(c + s * (j * w) + u * (fold * w * abs(j))), ((j + 1) / 2, t)) for j in (-1, 0, 1)])
    for i in range(N):
        for j in (0, 1):
            vs = [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]
            try:
                f = bm.faces.new([v for v, _ in vs])
            except ValueError:
                continue
            for lp, (_, uv) in zip(f.loops, vs):
                lp[uvl].uv = uv


def stem(pts, r0, r1, m='stem'):
    n = len(pts) - 1
    for i in range(n):
        ra = r0 + (r1 - r0) * i / n
        rb = r0 + (r1 - r0) * (i + 1) / n
        cyl(m, pts[i], pts[i + 1], ra, 7, rb)


def plant_broad(c, rng, scale=1.0, n=7):
    x, y, z = c
    for i in range(n):
        a = rng.uniform(0, 2 * math.pi) + i * 2.4
        dh = Vector((math.cos(a), math.sin(a), 0))
        Ls = scale * rng.uniform(.5, .85)
        lean = rng.uniform(.18, .5)
        p0 = Vector((x, y, z)) + dh * .015
        p1 = p0 + dh * (lean * .5 * Ls) + Vector((0, 0, Ls * .55))
        p2 = p0 + dh * (lean * Ls) + Vector((0, 0, Ls * .95))
        stem([p0, p1, p2], .0065, .0035)
        mat = 'leaf1' if i % 3 else 'leaf2'
        leaf(p2, dh * .85 + Vector((0, 0, .5)), scale * rng.uniform(.28, .38), scale * rng.uniform(.15, .21), rng.uniform(-.4, .4), .28, .35, 7, mat)
        if i % 2 == 0:
            leaf(p1, dh * .9 + Vector((0, 0, .15)), scale * .24, scale * .13, rng.uniform(-.5, .5), .35, .35, 6, mat)


def plant_narrow(c, rng, scale=1.0, n=16):
    x, y, z = c
    for i in range(n):
        a = i * 2.39996 + rng.uniform(-.2, .2)
        el = rng.uniform(.95, 1.4)
        d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))
        leaf((x + math.cos(a) * .015, y + math.sin(a) * .015, z), d, scale * rng.uniform(.5, .85), .032 * scale, rng.uniform(-.3, .3), .55, .45, 9, 'leaf3' if i % 2 else 'leaf1')


def plant_shrub(c, rng, scale=1.0):
    x, y, z = c
    for i in range(7):
        a = i * 2.4 + rng.uniform(-.3, .3)
        dh = Vector((math.cos(a), math.sin(a), 0))
        H = scale * rng.uniform(.22, .34)
        p0 = Vector((x, y, z))
        p1 = p0 + dh * .35 * H + Vector((0, 0, .6 * H))
        p2 = p0 + dh * .6 * H + Vector((0, 0, H))
        stem([p0, p1, p2], .004, .002)
        for k, p in enumerate((p1, p2)):
            for q in range(3):
                aa = a + q * 2.1 + k
                dd = Vector((math.cos(aa), math.sin(aa), .5 + .3 * k))
                leaf(p, dd, scale * .1, scale * .06, rng.uniform(-1, 1), .3, .3, 5, 'leaf2' if (i + q) % 2 else 'leaf3')
        for b in range(2):
            ab = a + (1 if b else -1) * .8
            pb = p1 + Vector((math.cos(ab), math.sin(ab), .6)) * .09 * scale
            stem([p1, pb], .002, .0012)
            for q in range(3):
                dd = Vector((math.cos(ab + q * 2.1), math.sin(ab + q * 2.1), .6))
                leaf(pb, dd, scale * .09, scale * .05, rng.uniform(-1, 1), .3, .3, 5, 'leaf2')


def vine(anchor, length, rng, step=.065):
    """吊り下がる蔓: 細い茎に沿って葉を互い違いに付ける"""
    p = Vector(anchor)
    pts = [p.copy()]
    n = int(length / step)
    ph = rng.uniform(0, 6)
    for k in range(1, n + 1):
        p = p + Vector((math.sin(ph + k * .5) * .012, math.cos(ph + k * .4) * .012, -step))
        pts.append(p.copy())
    stem(pts, .0035, .0018)
    for k in range(2, n + 1):
        sg = 1 if k % 2 else -1
        side = Vector((math.cos(ph) * sg, math.sin(ph) * sg, 0))
        leaf(pts[k], side * .8 + Vector((0, 0, -.35)), .075, .05, rng.uniform(-.4, .4), .45, .35, 5, 'leaf2' if k % 3 else 'leaf1')


def wheel(x, y, z, R, n=24):
    tube('red', [(x + R * math.cos(2 * math.pi * i / n), y, z + R * math.sin(2 * math.pi * i / n)) for i in range(n)], .016, 8, closed=True)
    for i in range(4):
        a = i * math.pi / 2 + .3
        cyl('red', (x, y, z), (x + R * math.cos(a), y, z + R * math.sin(a)), .011, 8)
    sphere('red', (x, y, z), .04)
    ycyl('red', x, y - .03, y + .03, z, .03, 12)


def gauge(x, yf, z, r=.1, sg=1, val=.55):
    """圧力計: 首(接続管)+ナット+ケース+金属ベゼル(円環)+奥まった目盛盤+針+中心キャップ"""
    ycyl('pipe_c', x, yf - sg * .13, yf - sg * .07, z, r * .2, 12)                      # 接続ネック
    ycyl('brass_ox', x, yf - sg * .105, yf - sg * .085, z, r * .34, 6)                    # 六角ナット
    ycyl('steel_dark', x, yf - sg * .075, yf - sg * .012, z, r * 1.1, 28)                 # ケース
    tube('brass_pol', [(x + r * 1.06 * math.cos(2 * math.pi * i / 28), yf, z + r * 1.06 * math.sin(2 * math.pi * i / 28)) for i in range(28)], r * .14, 8, closed=True)
    ycyl('gauge_w', x, yf - sg * .014, yf - sg * .010, z, r, 28)                          # 目盛盤(ベゼルの奥)
    for i in range(9):
        a = math.pi * (1.25 - i * 1.5 / 8)
        box('ink', (x + .84 * r * math.cos(a), yf - sg * .0085, z + .84 * r * math.sin(a)), (.007, .003, .018), bev=0, rot=(0, math.degrees(math.pi / 2 - a), 0))
    a = math.pi * (1.25 - val * 1.5)
    box('red', (x + .45 * r * math.cos(a), yf - sg * .006, z + .45 * r * math.sin(a)), (.006, .004, .85 * r), bev=0, rot=(0, math.degrees(math.pi / 2 - a), 0))
    ycyl('brass_pol', x, yf - sg * .012, yf, z, r * .13, 12)                              # 中心キャップ


def plate_label(x, y, z, rng, sg=-1):
    """管理番号の札(文字は細い黒帯で表現)"""
    box('white', (x, y, z), (.17, .006, .075), bev=.002)
    for i in range(2):
        box('ink', (x - .02, y + sg * .004, z + .015 - i * .03), (.1 - i * .03, .003, .012), bev=0)
    box('teal' if rng.random() < .5 else 'yellow', (x + .065, y + sg * .004, z), (.025, .003, .06), bev=0)


def cabinet(x, w, h, rng, v=0):
    y = WL - .04 - .2
    f = y - .2
    box('steel_dark', (x, y, .05), (w + .03, .43, .1), bev=.006)
    box('cabinet', (x, y, .1 + h / 2), (w, .4, h), bev=.012)
    for zh in (.1 + h * .22, .1 + h * .78):
        vcyl('steel', x - w / 2 + .012, f - .006, zh, .011, .09, 10)                           # 蝶番
    box('steel_dark', (x, y, .1 + h + .012), (w + .02, .42, .024), bev=.006)
    if v == 0:                                                                      # 観音開き+換気ルーバー+画面+圧力計
        box('void', (x, f - .001, .1 + h / 2), (.008, .004, h - .1), bev=0)
        for s in (-1, 1):
            box('brass_pol', (x + s * .06, f - .014, 1.05), (.018, .02, .22), bev=.004)
        for i in range(7):
            box('steel_dark', (x - w * .22, f - .004, h - .08 - i * .036), (w * .36, .012, .014), bev=.002)
        for sx in (-1, 1):
            box('steel_dark', (x + sx * w * .22, f - .005, h * .62), (.2, .012, .16), bev=.003)
        box('screen', (x + w * .22, f - .012, h * .62), (.17, .004, .12), bev=0)
        gauge(x - w * .22, f - .006, h * .62, .06, sg=-1, val=rng.uniform(.3, .75))
        for i in range(4):
            box('led_r' if (i == 3 and rng.random() < .5) else ('led_t' if i == 0 else 'led_g'), (x + w * .22 - .066 + i * .044, f - .01, h * .62 - .13), (.02, .01, .02), bev=0)
        for i in range(3):
            ycyl('red' if i == 0 else 'steel', x - w * .3 + i * .06, f, f - .02, h * .38, .018, 10)
    elif v == 1:                                                                    # 片開き: 大きな表示灯の列+非常停止
        box('void', (x + w * .3, f - .001, .1 + h / 2), (.006, .004, h - .12), bev=0)
        box('brass_pol', (x + w * .22, f - .014, 1.05), (.018, .02, .24), bev=.004)
        for i in range(3):
            ycyl(('led_g', 'led_t', 'led_r')[i], x - w * .25 + i * .075, f, f - .012, h - .35, .026, 12)
            ycyl('steel_dark', x - w * .25 + i * .075, f + .005, f - .006, h - .35, .034, 12)
        box('yellow', (x - w * .1, f - .012, h * .55), (.14, .024, .14), bev=.006)
        ycyl('red', x - w * .1, f - .02, f - .055, h * .55, .03, 14)
        for i in range(5):
            box('steel_dark', (x - w * .05, f - .004, .35 + i * .035), (w * .6, .012, .014), bev=.002)
    else:                                                                           # 制御ラック: 段ごとの機器
        n = 4
        for i in range(n):
            zc = .45 + i * (h - .6) / (n - 1)
            box('steel_dark', (x, f - .005, zc), (w * .88, .012, .2), bev=.004)
            box('screen' if i % 2 == 0 else 'void', (x - w * .12, f - .012, zc), (w * .42, .004, .12), bev=0)
            for q in range(3):
                box(('led_g', 'led_t', 'led_r')[(q + i) % 3] if (q + i) % 4 else 'led_g', (x + w * .28, f - .012, zc + .05 - q * .045), (.02, .01, .02), bev=0)
    plate_label(x, f - .004, h + .03 - .16 if h > 1.7 else h - .1, rng)
    box('yellow', (x, f - .004, .3), (.12, .006, .08), bev=0)
    xc = x + w / 2 - .06
    vcyl('steel_dark', xc, WL - .06, (.1 + h + CZ) / 2, .03, CZ - .1 - h, 12)
    for zc in (h + .3, h + .9, h + 1.4):
        if zc < CZ - .1:
            vcyl('brass_ox', xc, WL - .06, zc, .038, .05, 12)
    box('steel_dark', (xc, WL - .06, .1 + h + .05), (.09, .09, .05), bev=.004)                # 引き込み口
    box('steel_dark', (xc, WL - .06, 2.55), (.07, .07, .07), bev=.004)                         # 横走り管との分岐
    box('steel_dark', (xc, WL - .06, 3.28), (.11, .11, .17), bev=.004)                         # ダクトへの接続箱


def hatch(x, z, w, h, rng):
    """点検口"""
    box('steel_dark', (x, WL - .03, z), (w + .08, .04, h + .08), bev=.006)
    box('cabinet', (x, WL - .06, z), (w, .03, h), bev=.006)
    box('brass_pol', (x + w * .3, WL - .085, z), (.02, .02, .2), bev=.004)
    for sz in (-1, 1):
        box('steel', (x - w / 2 + .01, WL - .08, z + sz * h * .38), (.025, .02, .09), bev=.003)
    plate_label(x, WL - .08, z + h / 2 - .1, rng)
    for sx in (-1, 1):
        for sz in (-1, 1):
            ycyl('steel', x + sx * (w / 2 + .02), WL - .055, WL - .075, z + sz * (h / 2 + .02), .011, 8)


def ring_xy(m, x, y, z, R, r, n=20):
    tube(m, [(x + R * math.cos(2 * math.pi * i / n), y + R * math.sin(2 * math.pi * i / n), z) for i in range(n)], r, 6, closed=True)


def cup(x, y, z, r=.035, mat='cream'):
    cyl(mat, (x, y, z), (x, y, z + r * 1.5), r, 12, r2=r * 1.25)
    tube(mat, [(x + r * 1.25 + .012 * math.sin(a), y, z + r * .75 + .02 * math.cos(a)) for a in [i * math.pi / 6 for i in range(7)]], .005, 6)


def bench(x, y, sg):
    """側面フレーム式のベンチ。sg=背もたれの向き(+y/-y)。
    側面: 前脚(床〜肘掛け)・後脚(床〜座)・座の横材・後脚から12度後ろへ傾く背もたれ支柱・肘掛け。
    左右の側面をつなぐ: 座面の受け材2本・足元の貫1本。板は受け材に載せ、背板は支柱の前面に留める"""
    bk = sg
    tilt = math.radians(12)
    for sx in (-1, 1):
        X = x + sx * .8
        box('steel_dark', (X, y - bk * .2, .33), (.045, .045, .66), bev=.006)           # 前脚(肘掛けまで)
        box('steel_dark', (X, y + bk * .2, .215), (.045, .045, .43), bev=.006)          # 後脚
        box('steel_dark', (X, y, .41), (.045, .445, .04), bev=.005)                     # 座の横材(前脚と後脚をつなぐ)
        Lb = .47 / math.cos(tilt)
        box('steel_dark', (X, y + bk * (.2 + .05), .43 + .235), (.045, .045, Lb), bev=.006, rot=(-bk * 12, 0, 0))   # 背もたれ支柱
        box('steel_dark', (X, y + bk * .12, .55), (.03, .03, .24), bev=.004)            # 肘掛けの後ろの束
        box('wood', (X, y - bk * .04, .675), (.07, .4, .03), bev=.008)                  # 肘掛け(前脚と束に載る)
        for yy in (-.2, .2):                                                            # 接地板
            box('steel_dark', (X, y + yy, .008), (.09, .09, .016), bev=.004)
    for yy in (-.15, .15):                                                              # 座面の受け材
        box('steel_dark', (x, y + yy, .405), (1.555, .04, .03), bev=.005)
    box('steel_dark', (x, y, .12), (1.555, .03, .03), bev=.004)                         # 足元の貫
    for q in range(4):                                                                  # 座板(受け材の上)
        box('wood', (x, y + (q - 1.5) * .11, .44), (1.55, .1, .04), bev=.008)
    for t in (.58, .76, .92):                                                           # 背板(支柱の前面に留める)
        yy = y + bk * (.2 + .1 * t) - bk * .035 * math.cos(tilt)
        zz = .43 + .47 * t + .035 * math.sin(tilt)
        box('wood', (x, yy, zz), (1.7, .025, .09), bev=.006, rot=(-bk * 12, 0, 0))


def planter(fx, fy, k):
    box('steel_dark', (fx, fy, .12), (1.45, .55, .06), bev=.008)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box('steel_dark', (fx + sx * .7, fy + sy * .25, .3), (.06, .06, .56), bev=.008)
    for q in range(4):
        box('wood', (fx, fy - .27, .17 + q * .13), (1.4, .03, .12), bev=.006)
        box('wood', (fx, fy + .27, .17 + q * .13), (1.4, .03, .12), bev=.006)
    for sx in (-1, 1):
        box('wood', (fx + sx * .72, fy, .3), (.03, .5, .5), bev=.006)
    box('steel', (fx, fy, .6), (1.5, .6, .035), bev=.008)
    box('brass_ox', (fx, fy, .45), (1.46, .565, .014), bev=.003)
    box('soil', (fx, fy, .58), (1.36, .46, .05), bev=.01)
    plant_broad((fx - .35, fy, .6), random.Random(41 + k), .75, 7)
    plant_shrub((fx + .1, fy, .6), random.Random(43 + k), 1.3)
    plant_narrow((fx + .4, fy, .6), random.Random(47 + k), .85, 12)
    for q, vx in enumerate((fx - .55, fx + .1, fx + .5)):
        vine((vx, fy + (-.3 if fy < 0 else .3), .62), .3 + q * .05, random.Random(50 + q + k), .06)


def a_sign(x, y, accent='aw_cream', h=.9, w=.5):
    """A型の立て看板: 木枠+黒板+チョーク書き+上の蝶番+開き止め"""
    t0 = math.radians(11)
    for sg in (-1, 1):
        t = sg * t0
        yc, zc = y + sg * h / 2 * math.sin(t0), h / 2 * math.cos(t0) + .01

        def P(dx, ly, dz):
            return (x + dx, yc + ly * math.cos(t) - dz * math.sin(t), zc + ly * math.sin(t) + dz * math.cos(t))
        R = (math.degrees(t), 0, 0)
        for dx in (-w / 2, w / 2):
            box('wood_d', P(dx, 0, 0), (.04, .035, h), bev=.006, rot=R)
        for dz in (-h / 2 + .03, h / 2 - .03):
            box('wood_d', P(0, 0, dz), (w, .035, .05), bev=.006, rot=R)
        box('chalk', P(0, 0, .02), (w - .05, .018, h - .16), bev=.004, rot=R)
        box(accent, P(0, sg * .012, h / 2 - .11), (w - .1, .006, .08), bev=.002, rot=R)
        for q in range(4):
            box('white', P(-.03 * (q % 2), sg * .012, .18 - q * .1), (w * (.62 - q * .07), .004, .016), bev=0, rot=R)
    xcyl('brass_ox', x - w / 2 - .01, x + w / 2 + .01, y, h * math.cos(t0) + .01, .014, 8)
    for dx in (-w / 2 + .03, w / 2 - .03):
        cyl('steel_dark', (x + dx, y - .11, .3), (x + dx, y + .11, .3), .005, 5)


def table_set(x, y, rng):
    """屋外の丸テーブルと丸椅子(天板・支柱・脚・カップ)"""
    vcyl('wood_d', x, y, .74, .27, .03, 20)
    vcyl('steel_dark', x, y, .38, .02, .72, 8)
    for a in range(3):
        cyl('steel_dark', (x, y, .03), (x + math.cos(a * 2.09) * .2, y + math.sin(a * 2.09) * .2, .01), .012, 6)
    vcyl('steel_dark', x, y, .015, .22, .02, 18)
    cup(x + .05, y + .03, .755)
    cup(x - .1, y - .06, .755)
    for sx in (-1, 1):
        sxp = x + sx * .42
        vcyl('wood_d', sxp, y, .44, .16, .035, 16)
        for a in range(3):
            cyl('steel_dark', (sxp + math.cos(a * 2.09) * .12, y + math.sin(a * 2.09) * .12, .01), (sxp, y, .43), .01, 6)
        ring_xy('steel_dark', sxp, y, .2, .11, .008, 12)
