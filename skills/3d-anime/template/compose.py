"""最小サンプル作品の 2D テロップ合成スクリプト（skill 3d-anime 雛形）。

実行:
  python compose.py <3Dコマフォルダ> <合成出力フォルダ> [--pick 0,24,46]
"""
import os, sys, glob, json, argparse
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.abspath(os.path.join(HERE, '..', 'scripts', 'tools'))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _env import find_jp_font

FONT_PATH = find_jp_font()


def load_font(px):
    try:
        return ImageFont.truetype(FONT_PATH, px) if FONT_PATH else ImageFont.load_default()
    except Exception:
        return ImageFont.load_default()


def compose_one(png_path, out_path):
    js_path = os.path.splitext(png_path)[0] + '.json'
    meta = json.load(open(js_path, encoding='utf-8')) if os.path.exists(js_path) else {'phase': '', 'pts': {}}

    fg = Image.open(png_path).convert('RGBA')
    W, H = fg.size
    bg = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    bg.alpha_composite(fg)
    im = bg.convert('RGB')
    dr = ImageDraw.Draw(im)

    s = H / 1080.0
    f_head = load_font(max(14, int(34 * s)))
    f_tag = load_font(max(12, int(24 * s)))

    if meta.get('phase'):
        dr.text((int(36 * s), int(28 * s)), meta['phase'], font=f_head, fill=(20, 24, 32))

    tags = [('lens', 'Convex Lens'), ('mirror', '45° Mirror'), ('spad', 'SPAD')]
    for key, text in tags:
        if key not in meta.get('pts', {}):
            continue
        u, v = meta['pts'][key]
        x, y = int(u * W), int(v * H)
        l, t, r, b = dr.textbbox((0, 0), text, font=f_tag)
        tw, th = r - l, b - t
        pad = max(4, int(8 * s))
        bx0, by0 = x - tw // 2 - pad, y - th - pad * 2
        bx1, by1 = x + tw // 2 + pad, y
        dr.rounded_rectangle([bx0, by0, bx1, by1], radius=max(4, int(6 * s)),
                             fill=(255, 255, 255), outline=(180, 186, 196), width=max(1, int(2 * s)))
        dr.text((x - tw // 2 - l, by0 + pad - t), text, font=f_tag, fill=(30, 35, 45))

    im.save(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--pick', default=None)
    A = ap.parse_args()

    if A.pick:
        picks = [int(x) for x in A.pick.split(',') if x]
        out_dir = A.dst if os.path.isdir(A.dst) or not A.dst.endswith('.png') else os.path.dirname(A.dst)
        os.makedirs(out_dir, exist_ok=True)
        for i, fr in enumerate(picks):
            p = os.path.join(A.src, f'f{fr:04d}.png')
            if os.path.exists(p):
                compose_one(p, os.path.join(out_dir, f'c{i:04d}.png'))
        return

    os.makedirs(A.dst, exist_ok=True)
    files = sorted(f for f in glob.glob(os.path.join(A.src, 'f*.png'))
                   if not f.endswith(('_white.png', '__eevee.png')))
    for i, p in enumerate(files):
        compose_one(p, os.path.join(A.dst, f'c_{i:04d}.png'))
    print(f'合成完了: {len(files)} コマ → {A.dst}')


if __name__ == '__main__':
    main()
