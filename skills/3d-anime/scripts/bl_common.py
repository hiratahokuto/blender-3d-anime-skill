"""Blender 3D 科学・工学アニメーション用の共通部品ライブラリ（単位: 1 単位 = 1 mm）。
作品スクリプトから `import bl_common as C` として読み込んで使う。
macOS（Metal）・Windows / Linux（NVIDIA OptiX / CUDA・AMD HIP・Intel oneAPI）両対応。
"""
import os as _os
import math
import bpy
from mathutils import Vector, Matrix

RED = (0.95, 0.04, 0.03)        # 短波長・ポンプ・ゲート光（例: 792 nm）
GRAY = (0.42, 0.42, 0.45)       # 赤外・単一光子（例: 1584 nm）
GREEN = (0.05, 0.85, 0.10)      # 和周波・変換光（例: 528 nm）
INKC = (0.0, 0.0, 0.0)          # 文字（黒）
GRAY_TXT = (0.30, 0.30, 0.33)

_mats = {}
LABELS = []
LBL = {}


def _pick_font(cands):
    return next((f for f in cands if f and _os.path.exists(f)), None)


MEIRYO_B = _pick_font([
    _os.environ.get('ANIME_FONT', ''),
    _os.path.expanduser('~/Library/Fonts/meiryob.ttc'),
    '/Library/Fonts/meiryob.ttc',
    r'C:\Windows\Fonts\meiryob.ttc',
    r'C:\Windows\Fonts\YuGothB.ttc',
    '/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc',
    '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
    r'C:\Windows\Fonts\arialbd.ttf',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
])

SANS_BOLD = _pick_font([
    '/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf',
    '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
    r'C:\Windows\Fonts\bahnschrift.ttf',
    r'C:\Windows\Fonts\arialbd.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
])


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear(); LABELS.clear(); LBL.clear()
    return bpy.context.scene


# ------------------------------------------------------------------ 材質
def emis(rgb, s=1.0, alpha=1.0):
    key = ('e', rgb, s, alpha)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new('beam'); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (*rgb, 1); e.inputs[1].default_value = s
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    if alpha < 1:
        t = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
        mx.inputs[0].default_value = alpha
        nt.links.new(t.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], o.inputs[0])
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    else:
        nt.links.new(e.outputs[0], o.inputs[0])
    _mats[key] = m
    return m


def mat(rgb, metal=0.0, rough=0.4, trans=0.0, ior=1.5, alpha=1.0, spec=0.5, coat=0.0):
    key = ('p', rgb, metal, rough, trans, ior, alpha, spec, coat)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new('mat'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough; b.inputs['Transmission Weight'].default_value = trans
    b.inputs['IOR'].default_value = ior; b.inputs['Alpha'].default_value = alpha
    b.inputs['Specular IOR Level'].default_value = spec
    b.inputs['Coat Weight'].default_value = coat
    if trans > 0 or alpha < 1:
        try:
            m.use_raytrace_refraction = True
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    _mats[key] = m
    return m


GLASS = lambda: mat((0.78, 0.91, 1.0), rough=0.0, trans=1.0, ior=1.5)
DM_GLASS = lambda: mat((1.0, 0.82, 0.82), rough=0.0, trans=1.0, ior=1.5)
WAVEPLATE = lambda: mat((0.30, 0.32, 0.36), rough=0.10, trans=0.80, ior=1.5, spec=0.15)
BLACK = lambda: mat((0.004, 0.004, 0.005), rough=0.35, spec=0.35)
STEEL = lambda: mat((0.86, 0.87, 0.89), metal=1.0, rough=0.12)
GOLD = lambda: mat((1.0, 0.74, 0.30), metal=1.0, rough=0.05)
SILVER = lambda: mat((0.97, 0.97, 0.98), metal=1.0, rough=0.03)
SUBSTRATE = lambda: mat((0.30, 0.31, 0.33), metal=0.2, rough=0.35, spec=0.3)


# ------------------------------------------------------------------ 形の道具
def _orient(o, d):
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(d))


def smooth(o, deg=30):
    """曲面だけなめらかに、平らな面と角は角のまま保つ。"""
    for x in bpy.context.selected_objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(deg))


def _apply_bool(o, cutter, op):
    m = o.modifiers.new('b', 'BOOLEAN'); m.object = cutter; m.operation = op; m.solver = 'EXACT'
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier='b')
    bpy.data.objects.remove(cutter)


def _one_material(o, material):
    o.data.materials.clear(); o.data.materials.append(material)
    for pg in o.data.polygons:
        pg.material_index = 0


def _cyl(radius, depth, loc=(0, 0, 0), verts=128):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc)
    return bpy.context.object


def beam(p, q, r1, r2=None, color=RED, s=1.0, alpha=None):
    """p → q の光路（円錐台。パルスが進む道として細く半透明に残す）。"""
    r2 = r1 if r2 is None else r2
    if alpha is None:
        alpha = 0.30 if color == GRAY else 0.12
    p, q = Vector(p), Vector(q); d = q - p
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=r1, radius2=r2, depth=d.length, location=(p + q) / 2)
    o = bpy.context.object; _orient(o, d)
    o.data.materials.append(emis(color, s, alpha)); smooth(o, 60)
    o.visible_shadow = False
    return o


def wave_packet(center, d, length, rmax, color, n, env, s=3.0):
    """進行方向に垂直な薄い発光円盤を包絡 env(u)（u = -1〜1）で並べた波束。"""
    d = Vector(d).normalized(); c = Vector(center); objs = []
    th = length / n * 0.5
    for i in range(n):
        u = -1 + 2 * i / (n - 1)
        e = env(u)
        if e < 0.04:
            continue
        objs.append(disc(c + d * (u * length / 2), d, rmax * e ** 0.5, th, emis(color, s)))
        objs[-1].visible_shadow = False
    return objs


def fs_pulse(center, d, rmax=2.6, color=RED, length=4.0):
    """フェムト秒短パルス。"""
    return wave_packet(center, d, length, rmax, color, 11, lambda u: math.exp(-u * u * 3.0))


def photon_packet(center, d, length=22.0, rmax=2.0, bins=9, floor=0.3, color=(0.20, 0.20, 0.22), notch=None):
    """時間ビン構造を持つ光子波束（bins=0 なら矩形波束、notch=(u0, w) で一部切り出し）。"""
    if bins:
        def env(u):
            c = math.cos(math.pi * bins * u / 2)
            return math.exp(-(abs(u) / 0.97) ** 14) * (floor + (1 - floor) * c * c)
    else:
        def env(u):
            return math.exp(-(abs(u) / 0.97) ** 14)
    if notch:
        env0, (u0, w) = env, notch
        env = lambda u: 0.0 if abs(u - u0) < w else env0(u)
    return wave_packet(center, d, length, rmax, color, 15 * max(bins, 5) + 1, env, s=1.0)


def entangle_link(p1, p2, turns=3.0, amp=0.9, color=(0.12, 0.16, 0.42)):
    """2 つの光子を結ぶ量子もつれの二重らせんリンク。"""
    p1, p2 = Vector(p1), Vector(p2); ax = p2 - p1; L = ax.length; a = ax.normalized()
    u = a.cross(Vector((0, 0, 1)))
    if u.length < 1e-3:
        u = a.cross(Vector((1, 0, 0)))
    u.normalize(); v = a.cross(u)
    m = mat(color, rough=0.35, spec=0.4)
    for ph in (0.0, math.pi):
        pts = []
        for t in range(121):
            f = t / 120
            r = amp * math.sin(math.pi * f) ** 0.6
            th = 2 * math.pi * turns * f + ph
            pts.append(tuple(p1 + a * (L * f) + u * (r * math.cos(th)) + v * (r * math.sin(th))))
        o = tube(pts, 0.22, m); o.visible_shadow = False
    return o


def short_pulse(p, d, r, color=RED, length=1.2, s=2.5):
    """薄い円盤状の短パルス。"""
    return pulse(p, d, length, r, color, s)


def _math(nt, op, a, b=None):
    n = nt.nodes.new('ShaderNodeMath'); n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def packet(center, direction, length, radius, color=(0.30, 0.30, 0.34), bins=5, twist=False, density=16.0, turns=1.5):
    """ボリュームシェーダによる雲状の光子波束。"""
    bpy.ops.mesh.primitive_cube_add(size=2, location=center)
    o = bpy.context.object; o.scale = (radius, radius, length / 2); _orient(o, direction)
    m = bpy.data.materials.new('packet'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (*color, 1)
    vol.inputs['Emission Color'].default_value = (*color, 1); vol.inputs['Emission Strength'].default_value = 0.15
    nt.links.new(vol.outputs[0], out.inputs['Volume'])
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    x, y, z = sep.outputs['X'], sep.outputs['Y'], sep.outputs['Z']
    env = _math(nt, 'EXPONENT', _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', z, z), -3.5))
    if bins:
        c = _math(nt, 'COSINE', _math(nt, 'MULTIPLY', z, math.pi * bins / 2))
        mod = _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', c, c), 0.85), 0.15)
        env = _math(nt, 'MULTIPLY', env, mod)
    if twist:
        w = math.pi * turns; a = 0.42
        cz = _math(nt, 'MULTIPLY', _math(nt, 'COSINE', _math(nt, 'MULTIPLY', z, w)), a)
        sz = _math(nt, 'MULTIPLY', _math(nt, 'SINE', _math(nt, 'MULTIPLY', z, w)), a)
        def strand(sg):
            dx = _math(nt, 'SUBTRACT', x, _math(nt, 'MULTIPLY', cz, sg))
            dy = _math(nt, 'SUBTRACT', y, _math(nt, 'MULTIPLY', sz, sg))
            r2 = _math(nt, 'ADD', _math(nt, 'MULTIPLY', dx, dx), _math(nt, 'MULTIPLY', dy, dy))
            return _math(nt, 'EXPONENT', _math(nt, 'MULTIPLY', r2, -9.0))
        rad = _math(nt, 'ADD', strand(1.0), strand(-1.0))
    else:
        r2 = _math(nt, 'ADD', _math(nt, 'MULTIPLY', x, x), _math(nt, 'MULTIPLY', y, y))
        rad = _math(nt, 'EXPONENT', _math(nt, 'MULTIPLY', r2, -3.5))
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 3.5; noise.inputs['Detail'].default_value = 6
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    fz = _math(nt, 'ADD', _math(nt, 'MULTIPLY', noise.outputs['Fac'], 1.6), -0.25)
    dens = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', env, rad), fz), density)
    nt.links.new(dens, vol.inputs['Density'])
    o.data.materials.append(m); o.visible_shadow = False
    return o


def flat_text(textv, loc, normal, size, color, font=None, emit=0.0):
    """面に貼り付けた 3D 文字（normal = 文字表面の法線）。"""
    bpy.ops.object.text_add(location=loc)
    o = bpy.context.object; o.data.body = textv; o.data.size = size
    o.data.align_x = 'CENTER'; o.data.align_y = 'CENTER'
    fp = font or SANS_BOLD or MEIRYO_B
    if fp and _os.path.exists(fp):
        try:
            o.data.font = bpy.data.fonts.load(fp, check_existing=True)
        except Exception:
            pass
    o.rotation_mode = 'QUATERNION'
    n = Vector(normal).normalized()
    o.rotation_quaternion = n.to_track_quat('Z', 'Y')
    o.data.materials.append(emis(color, emit) if emit else mat(color, rough=0.6, spec=0.1))
    return o


def pulse(p, d, length, r, color=RED, s=1.6):
    """ビーム上の光パルス（細長い発光楕円体）。"""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=p)
    o = bpy.context.object; o.scale = (r, r, length / 2); _orient(o, d)
    o.data.materials.append(emis(color, s)); bpy.ops.object.shade_smooth()
    o.visible_shadow = False
    return o


def disc(center, normal, radius, thick, material):
    o = _cyl(radius, thick, center); _orient(o, normal)
    o.data.materials.append(material); smooth(o)
    return o


def ring(center, normal, r_in, r_out, thick, material):
    """中空の筒・リング。"""
    o = _cyl(r_out, thick)
    h = _cyl(r_in, thick * 3)
    _apply_bool(o, h, 'DIFFERENCE')
    o.location = center; _orient(o, normal)
    _one_material(o, material); smooth(o)
    return o


def lens(center, normal, radius=6.35, thick=3.2, edge=0.8):
    """両凸レンズ（2 つの球と円柱の交差）。"""
    sag = (thick - edge) / 2
    R = (radius ** 2 + sag ** 2) / (2 * sag)
    o = _cyl(radius, thick + 2)
    for sgn in (1, -1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=160, ring_count=80, radius=R, location=(0, 0, -sgn * (R - thick / 2)))
        _apply_bool(o, bpy.context.object, 'INTERSECT')
    o.location = center; _orient(o, normal)
    _one_material(o, GLASS()); smooth(o, 40)
    return o


def cut_halfspace(o, point, normal):
    L = 200.0
    n = Vector(normal).normalized()
    bpy.ops.mesh.primitive_cube_add(size=2 * L, location=Vector(point) + n * L)
    c = bpy.context.object; _orient(c, n)
    _apply_bool(o, c, 'DIFFERENCE')


def half_mirror(edge_center, front, side, radius, thick, material, beam_dir=(1, 0, 0)):
    """D 型ピックアップミラー（45° 配置でも端面が隣接ビームに干渉しない斜めカット付き）。"""
    e = Vector(edge_center); n = Vector(front).normalized(); s_ = Vector(side).normalized()
    o = _cyl(radius, thick, e - n * thick / 2); _orient(o, n)
    cut_halfspace(o, e, -s_)
    X = n.cross(s_).normalized()
    m = X.cross(Vector(beam_dir)).normalized()
    if m.dot(s_) > 0:
        m = -m
    cut_halfspace(o, e, m)
    _one_material(o, material); smooth(o)
    return o


def coated_disc(front_center, front, radius, thick, coat=None):
    """丸い鏡（暗い基板＋前面反射膜）。"""
    n = Vector(front).normalized(); f = Vector(front_center)
    disc(tuple(f - n * (0.4 + (thick - 0.4) / 2)), tuple(n), radius, thick - 0.4, SUBSTRATE())
    return disc(tuple(f - n * 0.2), tuple(n), radius * 0.995, 0.4, coat or SILVER())


def coated_half(edge_center, front, side, radius, thick, beam_dir=(1, 0, 0), coat=None):
    """D 型ミラー（暗い基板＋前面反射膜）。"""
    n = Vector(front).normalized(); e = Vector(edge_center)
    half_mirror(tuple(e - n * 0.4), tuple(n), side, radius, thick - 0.4, SUBSTRATE(), beam_dir)
    return half_mirror(tuple(e), tuple(n), side, radius * 0.995, 0.4, coat or SILVER(), beam_dir)


def spad_module(front_center, facing, L=30.0, W=16.0, H=14.0):
    """単一光子検出器（SPAD）モジュール。"""
    d = Vector(facing).normalized(); f = Vector(front_center)
    body = box(tuple(f + d * (L / 2)), (L, W, H) if abs(d.x) > 0.5 else (W, L, H), BLACK())
    bev = body.modifiers.get('bev')
    if bev:
        bev.width = 0.6
    u = Vector((0, 0, 1)); v = d.cross(u).normalized()
    for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        disc(tuple(f + v * (a * (W / 2 - 2.2)) + u * (b * (H / 2 - 2.2)) - d * 0.05), tuple(d), 0.8, 0.2, mat((0.05, 0.05, 0.06), metal=0.5, rough=0.4))
    disc(tuple(f - d * 1.5), tuple(d), 3.0, 3.0, STEEL())
    for k in (3.4, 4.2, 5.0):
        disc(tuple(f - d * k), tuple(d), 2.3, 0.45, STEEL())
    disc(tuple(f - d * 4.2), tuple(d), 2.05, 2.4, mat((0.6, 0.61, 0.63), metal=1.0, rough=0.25))
    disc(tuple(f - d * 5.45), tuple(d), 1.0, 0.1, mat((0.01, 0.01, 0.01), rough=0.9))
    box(tuple(f + d * (L * 0.55) + u * (H / 2 + 0.05)), (L * 0.6, W * 0.7, 0.1) if abs(d.x) > 0.5 else (W * 0.7, L * 0.6, 0.1),
        mat((0.12, 0.12, 0.13), rough=0.5), bevel=False)
    box(tuple(f + d * (L * 0.62) + u * (H / 2 + 0.12)), (L * 0.3, W * 0.45, 0.06) if abs(d.x) > 0.5 else (W * 0.45, L * 0.3, 0.06),
        mat((0.55, 0.56, 0.58), rough=0.5), bevel=False)
    return body


def fpbs(center, axis, L=24.0, R=2.8):
    """インライン・ファイバー PBS。返り値: (入力端, 出力端)。"""
    a = Vector(axis).normalized(); c = Vector(center)
    body = disc(tuple(c), tuple(a), R, L, mat((0.72, 0.73, 0.75), metal=1.0, rough=0.28))
    bev = body.modifiers.new('bev', 'BEVEL'); bev.width = 0.5; bev.segments = 4
    for sg in (-1, 1):
        disc(tuple(c + a * sg * (L / 2 + 0.6)), tuple(a), R * 0.88, 1.2, mat((0.66, 0.67, 0.69), metal=1.0, rough=0.25))
        disc(tuple(c + a * sg * (L / 2 + 1.2 + 3.5)), tuple(a), 1.35, 7.0, BLACK())
    return c - a * (L / 2 + 8.2), c + a * (L / 2 + 8.2)


def arrow(p, q, color=RED, r=0.55, head=2.6, s=1.6):
    """進行方向を示す発光矢印。"""
    p, q = Vector(p), Vector(q); d = (q - p).normalized()
    beam(tuple(p), tuple(q - d * head), r, color=color, s=s, alpha=1.0)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r * 2.6, radius2=0, depth=head, location=q - d * (head / 2))
    o = bpy.context.object; _orient(o, d); o.data.materials.append(emis(color, s)); o.visible_shadow = False
    return o


def temp_controller(front_center, W=30.0, H=11.0, Dp=34.0, temp='100.0 °C', s=1.0):
    """卓上温度コントローラー（前面 -Y 向き）。"""
    f = Vector(front_center); W, H, Dp = W * s, H * s, Dp * s
    V = lambda x, y, z: Vector((x * s, y * s, z * s))
    box(tuple(f + Vector((0, Dp / 2, 0))), (W, Dp, H), mat((0.80, 0.80, 0.78), rough=0.55))
    box(tuple(f + V(0, -0.15, 0)), (W - 1.0 * s, 0.5 * s, H - 1.0 * s), mat((0.90, 0.91, 0.91), rough=0.5), bevel=False)
    box(tuple(f + Vector((0, -0.45 * s, H / 2 - 1.6 * s))), (W - 2.0 * s, 0.1 * s, 0.8 * s), mat((0.62, 0.63, 0.63), rough=0.5), bevel=False)
    dc = f + V(0.5, -0.45, 1.6)
    box(tuple(dc), (14.0 * s, 0.2 * s, 3.6 * s), emis((0.25, 0.85, 0.30), 1.0), bevel=False)
    flat_text(temp, tuple(dc + V(0, -0.25, -0.2)), (0, -1, 0), 3.2 * s, (0.0, 0.0, 0.0))
    for dx in (-4.0, 0.5, 5.0):
        for dz in (-1.8, -3.9):
            box(tuple(f + V(dx, -0.75, dz)), (2.8 * s, 0.8 * s, 1.5 * s), mat((0.42, 0.43, 0.45), rough=0.45))
    box(tuple(f + V(-11.0, -0.8, -2.8)), (2.4 * s, 1.0 * s, 3.4 * s), BLACK())
    return f


def cut_box(o, center, size):
    bpy.ops.mesh.primitive_cube_add(location=center); c = bpy.context.object
    c.scale = tuple(v / 2 for v in size)
    _apply_bool(o, c, 'DIFFERENCE')
    return o


def corner_cube(apex, opening, size, material):
    """中空コーナーキューブ（リトロリフレクター）。"""
    parts = []
    for ax in range(3):
        sz = [size, size, size]; sz[ax] = 0.8
        cen = [size / 2, size / 2, size / 2]; cen[ax] = 0.4
        bpy.ops.mesh.primitive_cube_add(location=cen); b = bpy.context.object
        b.scale = tuple(v / 2 for v in sz)
        parts.append(b)
    for b in parts:
        b.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    bpy.ops.object.join()
    o = bpy.context.object
    q = Vector((1, 1, 1)).normalized().rotation_difference(Vector(opening).normalized())
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = q; o.location = apex
    _one_material(o, material)
    return o


def fc_collimator(tip, direction, fiber_back=None):
    """FC コリメーター＋コネクター。返り値: ファイバー接続点。"""
    d = Vector(direction).normalized(); t = Vector(tip)
    disc(t - d * 6, d, 4.0, 12.0, STEEL())
    for k in (2.5, 5.0, 7.5, 10.0):
        disc(t - d * k, d, 4.06, 0.35, mat((0.25, 0.25, 0.27), metal=1.0, rough=0.3))
    disc(t - d * 12.6, d, 3.3, 1.2, STEEL())
    o = _cyl(3.0, 5.0, t - d * 15.7, verts=6); _orient(o, d)
    o.data.materials.append(mat((0.80, 0.70, 0.40), metal=1.0, rough=0.18)); smooth(o, 20)
    disc(t - d * 19.0, d, 1.9, 2.0, STEEL())
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=1.6, radius2=0.9, depth=8.0, location=t - d * 24.0)
    b = bpy.context.object; _orient(b, -d); b.data.materials.append(BLACK()); smooth(b, 40)
    return t - d * 28.0


def fc_adapter(center, axis, W=14.0):
    """FC/FC 角形フランジアダプター。返り値: (入力端, 出力端)。"""
    a = Vector(axis).normalized(); c = Vector(center)
    NI = mat((0.80, 0.79, 0.76), metal=1.0, rough=0.22)
    q = Vector((0, 0, 1)).rotation_difference(a)
    U, V = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
    pl = box(tuple(c), (W, W, 1.6), NI); _orient(pl, a)
    for su in (-1, 1):
        for sv in (-1, 1):
            disc(tuple(c + U * su * W * 0.32 + V * sv * W * 0.32), tuple(a), 1.1, 1.9, mat((0.12, 0.12, 0.13), rough=0.5))
    for sg in (-1, 1):
        disc(tuple(c + a * sg * 3.3), tuple(a), 3.6, 5.0, NI)
        for k in (1.6, 2.6, 3.6, 4.6):
            disc(tuple(c + a * sg * (0.8 + k)), tuple(a), 3.72, 0.3, mat((0.55, 0.55, 0.53), metal=1.0, rough=0.3))
        o = _cyl(4.0, 3.6, c + a * sg * 7.6, verts=6); _orient(o, a)
        o.data.materials.append(mat((0.80, 0.70, 0.40), metal=1.0, rough=0.18)); smooth(o, 20)
        disc(tuple(c + a * sg * 10.4), tuple(a), 1.9, 2.0, STEEL())
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=1.6, radius2=0.9, depth=8.0, location=c + a * sg * 15.4)
        b = bpy.context.object; _orient(b, a * sg); b.data.materials.append(BLACK()); smooth(b, 40)
    return c - a * 19.4, c + a * 19.4


def concave_mirror(front_center, normal, radius, thick, material, R=50.0, depth=0.6):
    o = _cyl(radius, thick, (0, 0, -thick / 2))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=160, ring_count=80, radius=R, location=(0, 0, R - depth))
    _apply_bool(o, bpy.context.object, 'DIFFERENCE')
    o.data.transform(Matrix.Translation(o.location)); o.location = (0, 0, 0)
    o.location = front_center; _orient(o, normal)
    _one_material(o, material); smooth(o, 40)
    return o


def concave_coated(front_center, normal, radius, thick, R=40.0, depth=1.8, coat=None):
    """凹面鏡（暗い基板＋凹面の反射膜、既定は金膜）。"""
    sub = concave_mirror(front_center, normal, radius, thick, SUBSTRATE(), R=R, depth=depth)
    t = 0.35
    o = _cyl(radius * 0.995, depth + 1.0, (0, 0, -(depth + 1.0) / 2 + 0.5))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=160, ring_count=80, radius=R, location=(0, 0, R - depth))
    _apply_bool(o, bpy.context.object, 'INTERSECT')
    bpy.ops.mesh.primitive_uv_sphere_add(segments=160, ring_count=80, radius=R - t, location=(0, 0, R - depth))
    _apply_bool(o, bpy.context.object, 'DIFFERENCE')
    o.data.transform(Matrix.Translation(o.location)); o.location = (0, 0, 0)
    o.location = front_center; _orient(o, normal)
    _one_material(o, coat or GOLD()); smooth(o, 40)
    return sub, o


def box(center, size, material, rot=None, bevel=True):
    bpy.ops.mesh.primitive_cube_add(location=center)
    o = bpy.context.object; o.scale = tuple(v / 2 for v in size)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if rot:
        o.rotation_euler = rot
    o.data.materials.append(material)
    if bevel:
        bev = o.modifiers.new('bev', 'BEVEL'); bev.width = min(size) * 0.08; bev.segments = 3
    return o


def tube(points, radius, material):
    cu = bpy.data.curves.new('tube', 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('NURBS'); sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1)
    sp.use_endpoint_u = True; sp.order_u = 4
    cu.bevel_depth = radius; cu.bevel_resolution = 8; cu.use_fill_caps = True
    o = bpy.data.objects.new('tube', cu); bpy.context.collection.objects.link(o)
    o.data.materials.append(material)
    return o


def fiber(points):
    """光ファイバー（半透明被覆＋発光コア）。"""
    tube(points, 0.30, emis(GRAY, 1.2))
    jacket = tube(points, 1.0, mat((0.96, 0.97, 1.0), rough=0.15, trans=1.0, ior=1.4))
    jacket.visible_shadow = False
    return jacket


def breadboard(xmin, xmax, ymin, ymax, ztop, pitch=25.0, thick=12.0, hole_r=3.0):
    """M6 光学定盤（25 mm ピッチ）。"""
    box(((xmin + xmax) / 2, (ymin + ymax) / 2, ztop - thick / 2), (xmax - xmin, ymax - ymin, thick),
        mat((0.42, 0.43, 0.45), metal=0.85, rough=0.45), bevel=False)
    x0 = math.ceil(xmin / pitch + 0.5) * pitch; y0 = math.ceil(ymin / pitch + 0.5) * pitch
    nx = int((xmax - pitch / 2 - x0) // pitch) + 1; ny = int((ymax - pitch / 2 - y0) // pitch) + 1
    if nx > 0 and ny > 0:
        h = _cyl(hole_r, 0.4, (x0, y0, ztop + 0.01), verts=32)
        h.data.materials.append(mat((0.05, 0.05, 0.06), rough=0.8, spec=0.1))
        for axis, n in ((0, nx), (1, ny)):
            a = h.modifiers.new(f'a{axis}', 'ARRAY'); a.count = n
            a.use_relative_offset = False; a.use_constant_offset = True
            off = [0, 0, 0]; off[axis] = pitch; a.constant_offset_displace = off


def scene_bounds():
    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    for o in bpy.data.objects:
        if o.type not in ('MESH', 'CURVE') or o in LABELS:
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c); xs.append(w.x); ys.append(w.y); zs.append(w.z)
    return min(xs), max(xs), min(ys), max(ys), min(zs)


def floor(kind):
    """床: 'shadow'（影のみ・白抜き）または 'board'（M6 光学定盤）。"""
    x0, x1, y0, y1, z0 = scene_bounds()
    zt = z0 - 1.0
    if kind == 'board':
        breadboard(x0 - 25, x1 + 25, y0 - 40, y1 + 40, zt)
    else:
        bpy.ops.mesh.primitive_plane_add(size=2000, location=((x0 + x1) / 2, (y0 + y1) / 2, zt))
        bpy.context.object.is_shadow_catcher = True


def label(textv, loc=(0, 0, 0), size=3.0, color=INKC, bold=True, key=None):
    bpy.ops.object.text_add(location=loc)
    o = bpy.context.object; o.data.body = textv; o.data.size = size
    o.data.align_x = 'CENTER'; o.data.align_y = 'CENTER'; o.data.space_line = 1.05
    if bold and MEIRYO_B:
        try:
            o.data.font = bpy.data.fonts.load(MEIRYO_B, check_existing=True)
        except Exception:
            pass
    o.data.materials.append(emis(color, 1.0))
    o.visible_shadow = False; o.visible_glossy = False; o.visible_transmission = False
    LABELS.append(o)
    LBL[key or textv] = o
    return o


def screen_labels(scene, cam, spec, frac=0.05, depth=80.0):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    cw = cam.matrix_world
    tr, br, bl, tl = [Vector(c) for c in cam.data.view_frame(scene=scene)]
    k = depth / -tr.z
    tr, br, bl, tl = tr * k, br * k, bl * k, tl * k
    H = (tl - bl).length; asp = (br - bl).length / H
    for key, o in LBL.items():
        if key not in spec:
            o.hide_render = True
            continue
        at, du, dv = spec[key][:3]
        size = spec[key][3] if len(spec[key]) > 3 else 1.0
        c = world_to_camera_view(scene, cam, Vector(at))
        u = c.x + du / asp; v = (1 - c.y) + dv
        o.location = cw @ (bl + (br - bl) * u + (tl - bl) * (1 - v))
        o.scale = (1, 1, 1); o.data.size = frac * H * size
        o.hide_render = False
        if o.constraints:
            o.constraints[0].target = cam


def look_at_camera(cam):
    for o in LABELS:
        c = o.constraints.new('COPY_ROTATION'); c.target = cam


def stage(scene, samples=128):
    """白背景＋スタジオ環境反射＋エリア照明＋GPU 自動検出（Metal / OptiX / CUDA / HIP / oneAPI）。"""
    w = bpy.data.worlds.new('w'); scene.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes['Background']; out = nt.nodes['World Output']
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -1.0; mr.inputs['From Max'].default_value = 1.0
    ramp = nt.nodes.new('ShaderNodeValToRGB'); el = ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = (0.30, 0.30, 0.32, 1)
    el[1].position = 1.0; el[1].color = (1.0, 1.0, 1.0, 1)
    for pos, v in ((0.42, 0.55), (0.50, 1.6), (0.56, 0.75), (0.80, 1.0)):
        e_ = el.new(pos); e_.color = (v, v, v * 1.02, 1)
    nt.links.new(tc.outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bg.inputs[0])
    bg.inputs[1].default_value = 1.0
    white = nt.nodes.new('ShaderNodeBackground'); white.inputs[0].default_value = (1, 1, 1, 1)
    lp = nt.nodes.new('ShaderNodeLightPath'); mx = nt.nodes.new('ShaderNodeMixShader')
    mxr = nt.nodes.new('ShaderNodeMath'); mxr.operation = 'MAXIMUM'
    nt.links.new(lp.outputs['Is Camera Ray'], mxr.inputs[0]); nt.links.new(lp.outputs['Is Transmission Ray'], mxr.inputs[1])
    nt.links.new(mxr.outputs[0], mx.inputs[0])
    nt.links.new(bg.outputs[0], mx.inputs[1]); nt.links.new(white.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs[0])
    for loc, e, sz in [((60, -120, 220), 1.2e5, 260), ((-150, 80, 140), 4e4, 200)]:
        bpy.ops.object.light_add(type='AREA', location=loc); lt = bpy.context.object
        lt.data.energy = e; lt.data.size = sz
        lt.rotation_mode = 'QUATERNION'; lt.rotation_quaternion = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y')
    scene.render.engine = 'CYCLES'; scene.cycles.samples = samples; scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 16; scene.cycles.transmission_bounces = 16; scene.cycles.glossy_bounces = 8
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dev_type in ('METAL', 'OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
            try:
                prefs.compute_device_type = dev_type; prefs.get_devices()
                if any(getattr(dv, 'type', 'CPU') != 'CPU' for dv in prefs.devices):
                    for dv in prefs.devices:
                        dv.use = True
                    scene.cycles.device = 'GPU'
                    break
            except Exception:
                continue
    except Exception as e:
        print('GPU auto-detect skipped:', e)
    try:
        scene.eevee.use_raytracing = True
    except Exception:
        pass
    scene.cycles.preview_samples = 32; scene.cycles.use_preview_denoising = True
    scene.render.film_transparent = True
    scene.view_settings.view_transform = 'Standard'


def preview_eevee(scene, dark=False, samples=8):
    """プリビズ（EEVEE 下書き）の高速標準設定。"""
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = samples
    scene.eevee.use_raytracing = not dark
    scene.eevee.use_shadows = not dark
    scene.render.image_settings.compression = 0


def production_cycles(scene):
    """本番（Cycles）の高画質・高速標準設定（stage() の直後に呼ぶ）。"""
    c = scene.cycles
    c.diffuse_bounces = 3; c.glossy_bounces = 4
    c.denoising_prefilter = 'FAST'; c.denoising_quality = 'BALANCED'
    try:
        c.denoising_use_gpu = True
    except Exception:
        pass
    scene.render.use_persistent_data = False


def camera(scene, loc, target, lens_mm=50, res=(2000, 1250), ortho=None, name='cam'):
    bpy.ops.object.camera_add(location=loc); cam = bpy.context.object; cam.name = name
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y')
    if ortho:
        cam.data.type = 'ORTHO'; cam.data.ortho_scale = ortho
    else:
        cam.data.lens = lens_mm
    scene.camera = cam; scene.render.resolution_x, scene.render.resolution_y = res
    return cam


def render(scene, path, crop=None):
    """背景透明 PNG と白背景 _white.png を書き出し、メモリリークを防ぐため直後に一時画像を解放する。"""
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    box_ = None
    img = bpy.data.images.load(path)
    import numpy as np
    W, H = img.size
    px = np.empty(len(img.pixels), dtype=np.float32); img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(H, W, 4)
    outs = [(path, px.copy())]
    wh = px.copy(); a = wh[..., 3:4]
    wh[..., :3] = wh[..., :3] * a + (1 - a); wh[..., 3] = 1.0
    outs.append((path.replace('.png', '_white.png'), wh))
    if crop is not None:
        ys, xs = np.where(px[..., 3] > 0.5)
        m = int(round(crop * W))
        x0, x1 = max(xs.min() - m, 0), min(xs.max() + m + 1, W)
        y0, y1 = max(ys.min() - m, 0), min(ys.max() + m + 1, H)
        outs = [(pth, arr[y0:y1, x0:x1]) for pth, arr in outs]
        box_ = (int(x0), int(y0), int(x1), int(y1), W, H)
    for pth, arr in outs:
        h_, w_ = arr.shape[:2]
        im = bpy.data.images.new(_os.path.basename(pth), w_, h_, alpha=True)
        im.pixels.foreach_set(np.ascontiguousarray(arr).ravel())
        im.filepath_raw = pth; im.file_format = 'PNG'; im.save()
        bpy.data.images.remove(im)
    return box_


def project(scene, cam, pts, box_=None):
    """3D 座標辞書 pts → 画面上の正規化座標 [0..1, 0..1]（左上原点）。"""
    from bpy_extras.object_utils import world_to_camera_view
    W = scene.render.resolution_x; H = scene.render.resolution_y
    out = {}
    for k, p in pts.items():
        q = world_to_camera_view(scene, cam, Vector(p))
        x, y = q.x * W, (1 - q.y) * H
        if box_:
            x0, y0, x1, y1 = box_[:4]
            y0, y1 = H - y1, H - y0
            out[k] = [(x - x0) / (x1 - x0), (y - y0) / (y1 - y0)]
        else:
            out[k] = [x / W, y / H]
    return out


def id900(front_center, W=72.0, H=9.0, D=40.0):
    """タイムコントローラー（同時計数器）筐体。返り値 = INPUTS 1〜4 の SMA 端子先端座標。"""
    import bmesh
    f = Vector(front_center)
    DARK = mat((0.10, 0.10, 0.11), rough=0.55, spec=0.3)
    body = box(tuple(f + Vector((0, D / 2, 0))), (W, D, H), DARK)
    bev = body.modifiers.get('bev')
    if bev:
        bev.width = 0.8
    top = H / 2 + 0.05
    tri = [f + Vector((-W / 2 + 0.6, 0.6, top)), f + Vector((-W / 2 + 0.30 * W, 0.6, top)), f + Vector((-W / 2 + 0.6, 0.55 * D, top))]
    me = bpy.data.meshes.new('id900_red'); bm = bmesh.new()
    vs = [bm.verts.new(v) for v in tri]; bm.faces.new(vs); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('id900_red', me); bpy.context.collection.objects.link(o)
    o.data.materials.append(mat((0.80, 0.05, 0.05), rough=0.45))
    for i in range(7):
        for j in range(7 - i):
            p = f + Vector((-W / 2 + 2.6 + i * 2.6, 2.6 + j * 2.6 * 1.6, top + 0.06))
            disc(tuple(p), (0, 0, 1), 0.55, 0.05, mat((0.25, 0.0, 0.0), rough=0.6))
    GOLDC = mat((0.85, 0.66, 0.30), metal=1.0, rough=0.2)
    zf = -0.6
    def sma(x):
        disc(tuple(f + Vector((x, -0.9, zf))), (0, -1, 0), 1.1, 1.8, GOLDC)
        disc(tuple(f + Vector((x, -2.2, zf))), (0, -1, 0), 0.75, 1.2, GOLDC)
        disc(tuple(f + Vector((x, 0.0, zf + 2.6))), (0, -1, 0), 0.35, 0.3, emis((1.0, 0.65, 0.15), 2.0))
        return f + Vector((x, -2.9, zf))
    disc(tuple(f + Vector((-0.24 * W, -0.5, zf))), (0, -1, 0), 1.3, 1.0, emis((0.15, 0.85, 0.75), 1.5))
    sma(-0.16 * W)
    ins = [sma(x * W) for x in (-0.03, 0.02, 0.08, 0.13)]
    for x in (0.25, 0.30, 0.36, 0.42):
        sma(x * W)
    flat_text('IDQ', tuple(f + Vector((-0.40 * W, -0.12, zf))), (0, -1, 0), 3.2, (0.92, 0.92, 0.93))
    flat_text('TIME CONTROLLER', tuple(f + Vector((0.33 * W, -0.12, H / 2 - 1.6))), (0, -1, 0), 1.3, (0.80, 0.80, 0.82))
    return ins


def viewport(cam):
    """.blend 保存時にカメラ視点・スタジオ照明で見える状態に整える。"""
    bpy.context.scene.camera = cam
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                for sp in area.spaces:
                    if sp.type == 'VIEW_3D':
                        sp.shading.type = 'RENDERED'
                        sp.shading.use_scene_world = False
                        sp.shading.use_scene_lights = True
                        try:
                            sp.shading.studio_light = 'studio.exr'
                            sp.shading.studiolight_intensity = 1.4
                            sp.shading.studiolight_background_alpha = 0.0
                        except Exception:
                            pass
                        sp.region_3d.view_perspective = 'CAMERA'
                        sp.overlay.show_overlays = False


def soft_emis(strength):
    m = bpy.data.materials.new('glint'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission')
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['UV'], sep.inputs[0])
    v = sep.outputs['Y']; u = sep.outputs['X']
    bump = lambda w: _math(nt, 'POWER', _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', w, _math(nt, 'SUBTRACT', 1.0, w)), 4.0), 2.0)
    f = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', bump(v), _math(nt, 'POWER', bump(u), 0.3)), strength)
    nt.links.new(f, e.inputs['Strength']); nt.links.new(e.outputs[0], out.inputs[0])
    return m


def glints(center, cam_loc, strength=6.0, size=(70.0, 5.0), n=1, dist=90.0, spread=7.0, tilt=0.0, normal=(0, 0, 1)):
    """結晶・プリズム・ガラス面にだけ艶のハイライト帯を入れるソフトボックス反射板。"""
    from mathutils import Quaternion
    c = Vector(center); v = (Vector(cam_loc) - c).normalized(); nn = Vector(normal).normalized()
    r = 2 * v.dot(nn) * nn - v
    objs = []
    for i in range(n):
        side = r.cross(Vector((0, 0, 1))); side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
        p = c + r * dist + side * ((i - (n - 1) / 2) * spread)
        bpy.ops.mesh.primitive_plane_add(size=1, location=p)
        o = bpy.context.object; o.scale = (size[0], size[1], 1)
        o.rotation_mode = 'QUATERNION'
        q = (c - p).to_track_quat('Z', 'Y')
        o.rotation_quaternion = q @ Quaternion((0, 0, 1), tilt)
        o.data.materials.append(soft_emis(strength))
        o.visible_camera = False; o.visible_diffuse = False; o.visible_shadow = False
        o.visible_transmission = False; o.visible_volume_scatter = False
        objs.append(o)
    return objs


def import_cad_glb(filepath, loc=(0, 0, 0), rot_deg=(-90.0, 0.0, 0.0), scale=1000.0):
    """cascadio（step_to_glb.py）で STEP から変換した .glb を mm 単位で読み込む。
    返り値: (親 Empty オブジェクト, 外形寸法 (dx, dy, dz) [mm])。"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=filepath, merge_vertices=True)
    added = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in added if o.parent is None]
    parent = bpy.data.objects.new('cad_root', None)
    bpy.context.collection.objects.link(parent)
    for r in roots:
        r.parent = parent
    parent.scale = (scale, scale, scale)
    parent.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    parent.location = loc
    bpy.context.view_layer.update()
    meshes = [o for o in added if o.type == 'MESH']
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    if pts:
        dx = max(p.x for p in pts) - min(p.x for p in pts)
        dy = max(p.y for p in pts) - min(p.y for p in pts)
        dz = max(p.z for p in pts) - min(p.z for p in pts)
    else:
        dx = dy = dz = 0.0
    return parent, (dx, dy, dz)
