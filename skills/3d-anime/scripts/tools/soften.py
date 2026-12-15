"""急な文字・枠・印の出現／消滅を、動いている物体にゴーストを出さずに部分クロスフェードする（skill 3d-anime）。

実行:
  python soften.py <重ねたコマのフォルダ> <出力フォルダ> --frames 48,878 [--glob 'c_*.png'] [--k 4]
"""
import os, sys, glob, argparse
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _env import link_or_copy

try:
    from scipy.ndimage import binary_dilation as _bd
    def _dilate(mask, iterations):
        return _bd(mask, iterations=iterations)
except ImportError:
    def _dilate(mask, iterations):
        m = mask.copy()
        for _ in range(iterations):
            p = np.pad(m, 1, mode='constant', constant_values=False)
            m = (p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:])
        return m


def soften_files(files, frames, k=4, thresh=24, grow=6):
    """files: 連番画像パスリスト。frames: 切り替わった直後のインデックス。返り値: {idx: PIL.Image}。"""
    load = lambda i: np.asarray(Image.open(files[i]).convert('RGB'), np.float32)
    out = {}
    for f in frames:
        if f - 1 < 0 or f >= len(files):
            continue
        A, B = load(f - 1), load(f)
        m = np.abs(A - B).max(2) > thresh
        if f - 2 >= 0:
            m &= ~_dilate(np.abs(load(f - 2) - A).max(2) > thresh / 2, grow)
        if f + 1 < len(files):
            m &= ~_dilate(np.abs(load(f + 1) - B).max(2) > thresh / 2, grow)
        m = _dilate(m, grow)
        mf = m[..., None].astype(np.float32)
        for t in range(max(0, f - k), min(len(files), f + k)):
            a = (t - (f - k) + 0.5) / (2 * k)
            a = a * a * (3 - 2 * a)
            C = out[t].astype(np.float32) if t in out else load(t)
            old = C if t < f else A
            new = B if t < f else C
            mix = old * (1 - a) + new * a
            out[t] = (C * (1 - mf) + mix * mf).clip(0, 255).astype(np.uint8)
    return {t: Image.fromarray(v) for t, v in out.items()}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--frames', required=True); ap.add_argument('--glob', default='*.png'); ap.add_argument('--k', type=int, default=4)
    A = ap.parse_args()
    files = sorted(f for f in glob.glob(os.path.join(A.src, A.glob))
                   if '_check' not in os.path.normpath(f).split(os.sep))
    fr = [int(x) for x in A.frames.split(',') if x.strip()]
    res = soften_files(files, fr, A.k)
    os.makedirs(A.dst, exist_ok=True)
    for i, f in enumerate(files):
        p = os.path.join(A.dst, f'c_{i:04d}.png')
        if i in res:
            if os.path.lexists(p):
                os.remove(p)
            res[i].save(p)
        else:
            link_or_copy(f, p)
    print(f'コマ {len(files)}、クロスフェード {len(fr)} か所（更新 {len(res)} コマ）→ {A.dst}')
