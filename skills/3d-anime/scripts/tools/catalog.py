"""bl_common.py の共通光学部品 16 種類を一覧カタログ画像にする（skill 3d-anime）。

実行:
  python catalog.py [出力PNGパス] [--eevee]
"""
import sys, os, math, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(HERE)
SKILL_ROOT = os.path.dirname(COMMON)

PART_SPECS = [
    ('lens()', '両凸レンズ（ガラス）'),
    ('coated_disc()', '丸い鏡（基板＋銀膜）'),
    ('coated_half()', 'D型ピックアップミラー'),
    ('concave_coated()', '凹面鏡（基板＋金膜）'),
    ('corner_cube()', '中空コーナーキューブ'),
    ('ring()', '筒・リング'),
    ('spad_module()', 'SPAD 検出器モジュール'),
    ('id900()', 'タイムコントローラー（同時計数器）'),
    ('temp_controller()', '温度コントローラー'),
    ('fpbs()', 'ファイバー PBS'),
    ('fc_collimator()', 'FC コリメーター'),
    ('fc_adapter()', 'FC/FC アダプター'),
    ('fiber()', '光ファイバー'),
    ('breadboard()', 'M6 光学定盤（25mm間隔）'),
    ('beam / fs_pulse / arrow', '光路・短パルス・矢印'),
    ('photon_packet / entangle', '光子波束・もつれ線'),
]


def run_in_blender(out_dir, eevee):
    import bpy
    from mathutils import Vector
    sys.path.insert(0, COMMON)
    import bl_common as C

    builders = [
        (lambda: C.lens((0, 0, 0), (1, 0, 0), radius=12.7, thick=5.5, edge=1.5), (1.3, -1.6, 0.9), 2.3),
        (lambda: C.coated_disc((0, 0, 0), (1, 0, 0), 12.7, 5.0), (1.4, -1.4, 0.9), 2.3),
        (lambda: C.coated_half((0, 0, 0), (0.7, -0.7, 0), (0.7, 0.7, 0), 12.7, 5.0), (0.8, -1.8, 0.9), 2.4),
        (lambda: C.concave_coated((0, 0, 0), (1, 0, 0), 12.7, 6.0, R=28.0, depth=2.5), (1.4, -1.4, 0.9), 2.3),
        (lambda: C.corner_cube((0, 0, 0), (1, -1, 0.6), 16.0, C.SILVER()), (1.4, -1.5, 0.9), 2.3),
        (lambda: C.ring((0, 0, 0), (1, 0, 0), 8.0, 12.0, 8.0, C.STEEL()), (1.3, -1.5, 0.9), 2.3),
        (lambda: C.spad_module((-15, 0, 0), (1, 0, 0)), (-1.3, -1.5, 1.0), 2.2),
        (lambda: C.id900((0, -20, 0)), (-0.7, -1.7, 1.0), 2.0),
        (lambda: C.temp_controller((0, -17, 0)), (-0.8, -1.7, 0.9), 2.1),
        (lambda: C.fpbs((0, 0, 0), (1, 0, 0)), (0.6, -1.7, 0.9), 2.1),
        (lambda: C.fc_collimator((14, 0, 0), (1, 0, 0)), (0.7, -1.7, 0.9), 2.2),
        (lambda: C.fc_adapter((0, 0, 0), (1, 0, 0)), (0.7, -1.7, 0.9), 2.1),
        (lambda: C.fiber([(-22, -6, 0), (-8, 6, 4), (8, -6, 4), (22, 6, 0)]), (0.3, -1.8, 1.1), 2.1),
        (lambda: C.breadboard(-65, 65, -45, 45, 0), (0.8, -1.6, 1.2), 1.9),
        (lambda: (C.beam((-22, 0, 0), (22, 0, 0), 0.7, color=C.RED, s=1.4, alpha=0.45),
                  C.fs_pulse((-4, 0, 0), (1, 0, 0), 3.0, color=C.RED, length=2.2),
                  C.arrow((-20, 0, 7), (16, 0, 7), color=C.GREEN, r=0.5, head=2.8)), (0.4, -1.9, 0.9), 2.2),
        (lambda: (C.photon_packet((0, -6, 0), (1, 0, 0), length=28, rmax=3.2, bins=5, color=(0.2, 0.7, 1.0)),
                  C.photon_packet((0, 6, 0), (1, 0, 0), length=28, rmax=3.2, bins=5, color=(0.95, 0.55, 0.15)),
                  C.entangle_link((0, -6, 0), (0, 6, 0), turns=2.5, amp=1.6)), (0.5, -1.7, 1.1), 2.1),
    ]
    for idx, (fn, view_dir, dist_mul) in enumerate(builders):
        sc = C.reset()
        C.stage(sc, samples=24)
        if eevee:
            C.preview_eevee(sc, dark=False, samples=16)
        else:
            C.production_cycles(sc)
        fn()
        x0, x1, y0, y1, z0 = C.scene_bounds()
        zs = [(o.matrix_world @ Vector(c)).z for o in bpy.data.objects if o.type in ('MESH', 'CURVE') for c in o.bound_box]
        z1 = max(zs) if zs else z0 + 10.0
        cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
        span = max(x1 - x0, y1 - y0, z1 - z0, 10.0)
        if not eevee:
            C.floor('shadow')
        v = Vector(view_dir).normalized()
        loc = Vector((cx, cy, cz)) + v * (span * dist_mul)
        C.camera(sc, tuple(loc), (cx, cy, cz), lens_mm=55, res=(420, 300))
        sc.render.filepath = os.path.join(out_dir, f'p_{idx:02d}.png')
        bpy.ops.render.render(write_still=True)


def stitch(tile_dir, out_png, eevee):
    sys.path.insert(0, HERE)
    from _env import find_jp_font, find_mono_font
    from PIL import Image, ImageDraw, ImageFont
    cols = 4
    rows = math.ceil(len(PART_SPECS) / cols)
    tw, th = 420, 300
    pad, cap_h, hdr_h = 12, 54, 48
    canvas = Image.new('RGB', (cols * (tw + pad) + pad, hdr_h + rows * (th + cap_h + pad) + pad), (242, 244, 248))
    draw = ImageDraw.Draw(canvas)
    jp = find_jp_font(); mn = find_mono_font() or jp
    try:
        f_title = ImageFont.truetype(jp, 24) if jp else ImageFont.load_default()
        f_name = ImageFont.truetype(mn, 16) if mn else ImageFont.load_default()
        f_desc = ImageFont.truetype(jp, 14) if jp else ImageFont.load_default()
    except Exception:
        f_title = f_name = f_desc = ImageFont.load_default()
    draw.text((pad, 10), f'bl_common.py 共通光学部品カタログ（{len(PART_SPECS)} 種 / {"EEVEE" if eevee else "Cycles"}）',
              font=f_title, fill=(25, 30, 40))

    for idx, (name, desc) in enumerate(PART_SPECS):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = hdr_h + r * (th + cap_h + pad)
        draw.rounded_rectangle([x - 1, y - 1, x + tw, y + th + cap_h], radius=8, fill=(255, 255, 255), outline=(215, 220, 228))
        p = os.path.join(tile_dir, f'p_{idx:02d}.png')
        if os.path.exists(p):
            im = Image.open(p).convert('RGBA')
            bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
            bg.alpha_composite(im)
            canvas.paste(bg.convert('RGB'), (x, y))
        draw.text((x + 10, y + th + 6), name, font=f_name, fill=(20, 60, 140))
        draw.text((x + 10, y + th + 28), desc, font=f_desc, fill=(60, 65, 75))
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    canvas.save(out_png)
    print('カタログ保存:', out_png)


if __name__ == '__main__':
    if '--in-blender' in sys.argv:
        idx = sys.argv.index('--in-blender')
        run_in_blender(sys.argv[idx + 1], '--eevee' in sys.argv)
        sys.exit(0)
    sys.path.insert(0, HERE)
    from _env import find_blender, nice_prefix
    eevee = '--eevee' in sys.argv
    args = [a for a in sys.argv[1:] if a != '--eevee']
    out_png = args[0] if args else os.path.join(SKILL_ROOT, 'assets', 'parts_catalog.png')
    with tempfile.TemporaryDirectory(prefix='catalog_') as td:
        cmd = nice_prefix() + [find_blender(), '-b', '-P', os.path.abspath(__file__), '--', '--in-blender', td] + (['--eevee'] if eevee else [])
        subprocess.run(cmd, check=True)
        stitch(td, out_png, eevee)
