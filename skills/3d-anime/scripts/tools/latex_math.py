"""数式を LaTeX（tectonic）で組み、色付き・背景透明の PNG にする。動画のテロップ・隅の図に数式を貼るときに使う（v1.2.0〜）。

    from latex_math import render_cached, paste
    png = render_cached(r'|\\psi\\rangle = \\sum_k {\\color{sig} c_k} |k\\rangle', '/tmp/<作品>/tex', 64, colors={'sig': '1F6FD6'})
    paste(img, png, (x, y), anchor='lt')          # img は Pillow の RGBA 画像（compose.py の 1 コマ）

  コマンドで試す: python latex_math.py '<数式>' out.png [文字の高さ px]

- 数式は display の数式モード（\\displaystyle）で組み、既定で太字（\\boldmath。メイリオの太字のテロップと太さをそろえる）
- 色は xcolor: colors={'名前': 'RRGGBB'} を渡し、数式の中で {\\color{名前} ...} か \\textcolor{名前}{...}。文字の色の既定は text_color
- 大きさ size_px は「1 em の高さ」をピクセルで。1920×1080 の本番なら 48〜72 px くらい。下書き（960×540）は半分にする
- 同じ数式・大きさ・色なら作り直さない（render_cached）。compose.py の起動時に 1 回作り、全コマで使い回す
- tectonic は Setup が ~/.3d-anime/bin に入れる（初回だけ TeX の部品をネットから取るので数十秒かかる）。PDF → PNG は pymupdf
- 日本語は入れない（数式だけ。日本語はテロップの文字で書く）
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402

BASE_PT = 10        # LaTeX で組む文字の大きさ。size_px に合わせて拡大して PNG にする


def render(tex, out, size_px=64, colors=None, text_color='000000', bold=True, preamble=''):
    """数式 tex を out（PNG）に描く。返り値 (幅 px, 高さ px)"""
    import pymupdf
    cols = {'text': text_color, **(colors or {})}
    defs = '\n'.join(fr'\definecolor{{{k}}}{{HTML}}{{{v}}}' for k, v in cols.items())
    src = (r'\documentclass[border=1pt,10pt]{standalone}' '\n'
           r'\usepackage{amsmath,amssymb,bm,xcolor}' '\n' + defs + '\n' + preamble + '\n'
           + (r'\AtBeginDocument{\boldmath}' '\n' if bold else '')
           + r'\begin{document}\color{text}$\displaystyle ' + tex + r'$\end{document}' '\n')
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, 'eq.tex'), 'w', encoding='utf-8') as f:
            f.write(src)
        r = subprocess.run([_env.find_tectonic(), '--chatter', 'minimal', 'eq.tex'], cwd=td,
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode != 0:
            raise RuntimeError('LaTeX のエラー:\n' + r.stdout + r.stderr)
        page = pymupdf.open(os.path.join(td, 'eq.pdf'))[0]
        zoom = size_px / BASE_PT          # 10 pt の 1 em を size_px にする
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True)
        pix.save(out)
        return pix.width, pix.height


def render_cached(tex, cache_dir, size_px=64, colors=None, text_color='000000', bold=True):
    """同じ数式・大きさ・色なら作り直さない。返り値 png のパス"""
    key = json.dumps([tex, size_px, colors or {}, text_color, bold], sort_keys=True, ensure_ascii=False)
    png = os.path.join(cache_dir, f'eq_{hashlib.sha1(key.encode()).hexdigest()[:12]}.png')
    if not os.path.exists(png):
        render(tex, png, size_px, colors, text_color, bold)
    return png


_IMG = {}


def paste(img, png, xy, anchor='lt', alpha=1.0):
    """Pillow の RGBA 画像 img に数式の PNG を貼る。anchor は 'lt'（左上）・'mm'（中央）・'lm'・'rt' など。
    alpha（0〜1）でフェードイン・アウト。返り値 (左, 上, 右, 下)"""
    from PIL import Image
    if png not in _IMG:
        _IMG[png] = Image.open(png).convert('RGBA')
    eq = _IMG[png]
    if alpha < 1:
        eq = eq.copy(); eq.putalpha(eq.getchannel('A').point(lambda a: int(a * max(0.0, alpha))))
    w, h = eq.size
    x = xy[0] - {'l': 0, 'm': w // 2, 'r': w}[anchor[0]]
    y = xy[1] - {'t': 0, 'm': h // 2, 'b': h}[anchor[1]]
    img.alpha_composite(eq, (int(x), int(y)))
    return int(x), int(y), int(x) + w, int(y) + h


if __name__ == '__main__':
    size = float(sys.argv[3]) if len(sys.argv) > 3 else 64
    w, h = render(sys.argv[1], sys.argv[2], size)
    print(f'保存: {sys.argv[2]}（{w}×{h} px）')
