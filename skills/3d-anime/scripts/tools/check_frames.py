"""見せる前の自動検品（skill 3d-anime）。連番 PNG フォルダから
番号抜け・空コマ・Cycles の黒抜け・Z-fighting 等のちらつきを検出し、コンタクトシート画像を出力する。

実行:
  python check_frames.py <コマのフォルダ> [--glob 'f*.png'] [--out <出力フォルダ>] [--bg white|black]
"""
import sys, os, re, glob, json, argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _env import find_jp_font

ap = argparse.ArgumentParser()
ap.add_argument('dir'); ap.add_argument('--glob', default=None); ap.add_argument('--out', default=None)
ap.add_argument('--bg', default='white'); ap.add_argument('--small', type=int, default=480)
A = ap.parse_args()
OUT = A.out or os.path.join(A.dir, '_check'); os.makedirs(OUT, exist_ok=True)
pat = A.glob
if pat is None:
    names = [os.path.basename(p) for p in glob.glob(os.path.join(A.dir, '*.png'))]
    names = [n for n in names if not re.search(r'(_white|_b|_z|_sig|__eevee)\.png$', n)]
    if not names:
        sys.exit('PNG コマが見つかりません: ' + A.dir)
    pref = max({re.sub(r'\d+\.png$', '', n) for n in names}, key=lambda p: sum(n.startswith(p) for n in names))
    pat = pref + '*.png'
files = sorted(f for f in glob.glob(os.path.join(A.dir, pat)) if re.search(r'(\d+)\.png$', f)
               and not re.search(r'(_white|_b|_z|__eevee)\.png$', f))
if not files:
    sys.exit('対象の PNG コマが見つかりません: ' + os.path.join(A.dir, pat))
num = lambda f: int(re.findall(r'(\d+)\.png$', f)[0])
nums = [num(f) for f in files]
bgc = (255, 255, 255) if A.bg == 'white' else (0, 0, 0)


def load(f, w=None):
    im = Image.open(f).convert('RGBA')
    if w:
        im = im.resize((w, int(im.height * w / im.width)), Image.BILINEAR)
    a = np.asarray(im, np.float32) / 255
    rgb = a[..., :3] * a[..., 3:4] + np.array(bgc, np.float32) / 255 * (1 - a[..., 3:4])
    return a, rgb


rows = []; smalls = []
for f in files:
    a, rgb = load(f, A.small)
    alpha = a[..., 3]
    black = ((alpha > 0.5) & (a[..., :3].max(-1) < 5 / 255)).mean()
    rows.append({'file': os.path.basename(f), 'frame': num(f), 'black': float(black),
                 'std': float(rgb.std()), 'opaque': float((alpha > 0.5).mean())})
    smalls.append(rgb)

flags = {}
def flag(i, why):
    flags.setdefault(i, []).append(why)

if len(nums) > 2:
    gaps = np.diff(nums); step = int(np.bincount(gaps).argmax())
    for i, g in enumerate(gaps):
        if g > step:
            flag(i + 1, f'番号の抜け: {nums[i]} → {nums[i + 1]}（通常 {step} おき）')
for i, r in enumerate(rows):
    if r['std'] < 0.002:
        flag(i, '中身が空（単色）')
bl = np.array([r['black'] for r in rows])
for i in range(len(rows)):
    nb = np.r_[bl[max(0, i - 3):i], bl[i + 1:i + 4]]
    if len(nb) and bl[i] - np.median(nb) > 0.002:
        flag(i, f'黒画素の急増（{100 * bl[i]:.2f}%、前後 {100 * np.median(nb):.2f}%）')
for i in range(1, len(smalls) - 1):
    d_pn = np.abs(smalls[i - 1] - smalls[i + 1]).mean()
    d_p = np.abs(smalls[i - 1] - smalls[i]).mean(); d_n = np.abs(smalls[i + 1] - smalls[i]).mean()
    if min(d_p, d_n) > 0.01 and min(d_p, d_n) > 3 * d_pn + 0.003:
        flag(i, f'ちらつき（前後差 {d_p:.3f}・{d_n:.3f}、前後間 {d_pn:.3f}）')
for i, r in enumerate(rows):
    r['flags'] = flags.get(i, [])
json.dump({'dir': A.dir, 'n': len(rows), 'flagged': sum(1 for r in rows if r['flags']), 'frames': rows},
          open(os.path.join(OUT, 'check.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

fp = find_jp_font()
try:
    FONT = ImageFont.truetype(fp, 18) if fp else ImageFont.load_default()
except Exception:
    FONT = ImageFont.load_default()


def sheet(idx, path, cols=4):
    if not idx:
        return
    tw = A.small; th = int(smalls[0].shape[0] * tw / smalls[0].shape[1])
    rws = (len(idx) + cols - 1) // cols
    o = Image.new('RGB', (cols * (tw + 6), rws * (th + 28)), (235, 235, 238)); d = ImageDraw.Draw(o)
    for k, i in enumerate(idx):
        x = (k % cols) * (tw + 6); y = (k // cols) * (th + 28)
        o.paste(Image.fromarray((smalls[i] * 255).astype(np.uint8)).resize((tw, th)), (x, y + 24))
        d.text((x + 4, y + 2), f"{rows[i]['file']}" + ('  ! ' + rows[i]['flags'][0][:22] if rows[i]['flags'] else ''),
               font=FONT, fill=(180, 0, 0) if rows[i]['flags'] else (0, 0, 0))
    o.save(path)


fl = [i for i, r in enumerate(rows) if r['flags']]
sheet(fl[:24], os.path.join(OUT, 'check_flagged.png'))
ov = sorted(set(np.linspace(0, len(rows) - 1, min(24, len(rows))).astype(int)))
sheet(ov, os.path.join(OUT, 'check_overview.png'))
print(f'コマ {len(rows)} 枚、疑わしいコマ {len(fl)} 枚 → {OUT}')
for i in fl[:30]:
    print(' ', rows[i]['file'], ' / '.join(rows[i]['flags']))
