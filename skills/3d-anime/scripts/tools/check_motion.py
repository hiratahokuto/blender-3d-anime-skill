"""動きの自動検品（skill 3d-anime）。静止画一覧では見えない「コマ間の急な跳び」と「動く枠の伸縮の逆行」を検出する。

実行:
  python check_motion.py <重ねたコマのフォルダ> [--glob 'c*.png'] [--from a --to b] [--k 2.5] [--boxes boxes.jsonl]
"""
import os, sys, glob, json, argparse
import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument('dir'); ap.add_argument('--glob', default='*.png')
ap.add_argument('--from', dest='a', type=int, default=0); ap.add_argument('--to', dest='b', type=int, default=None)
ap.add_argument('--k', type=float, default=2.5, help='前後の差の中央値の何倍で跳びとするか')
ap.add_argument('--min', type=float, default=1.5, help='これ未満の差はノイズとして除外')
ap.add_argument('--boxes', default=None)
A = ap.parse_args()

files = sorted(f for f in glob.glob(os.path.join(A.dir, A.glob))
               if '_check' not in os.path.normpath(f).split(os.sep))[A.a:A.b]
if len(files) < 3:
    sys.exit('コマ数が少なすぎます（3 枚以上必要）')

prev = None; d = []
for f in files:
    im = Image.open(f).convert('L'); im = im.resize((max(1, im.width // 4), max(1, im.height // 4)))
    a = np.asarray(im, np.float32)
    if prev is not None:
        d.append(float(np.abs(a - prev).mean()))
    prev = a
d = np.array(d)
flag = []
for i in range(len(d)):
    L, R = d[max(0, i - 4):i], d[i + 1:i + 5]
    if not len(L) or not len(R):
        continue
    ref = max(np.median(L), np.median(R), 0.3)
    if d[i] > A.min and d[i] > A.k * ref:
        flag.append((i + 1, d[i], ref))
print(f'コマ {len(files)} 枚、跳び {len(flag)} か所')
for i, v, r in flag:
    kind = 'カット切り替え候補' if v > 15 else '要確認（文字・枠の急な出現／消滅・跳び）'
    print(f'  {os.path.basename(files[i - 1])} → {os.path.basename(files[i])}: 差 {v:.2f}（前後 {r:.2f}）{kind}')

if A.boxes and os.path.exists(A.boxes):
    rows = [json.loads(l) for l in open(A.boxes, encoding='utf-8') if l.strip()]
    for name in sorted({r['name'] for r in rows}):
        R = sorted((r for r in rows if r['name'] == name), key=lambda r: r['frame'])
        w = np.array([r['w'] for r in R], float); fr = [r['frame'] for r in R]
        legs = []
        for k in range(1, len(w)):
            dv = w[k] - w[k - 1]
            if abs(dv) <= 2:
                continue
            sg = 1 if dv > 0 else -1
            if legs and legs[-1][0] == sg:
                legs[-1][2] = k; legs[-1][3] += dv
            else:
                legs.append([sg, k - 1, k, dv])
        big = [g for g in legs if abs(g[3]) >= max(6, 0.02 * np.median(w))]
        for g0, g1 in zip(big, big[1:]):
            if g0[0] != g1[0] and fr[g1[1]] - fr[g0[2]] <= 12:
                print(f'  枠 {name}: {fr[g0[1]]}〜{fr[g1[2]]} で大きさが{"縮小→拡大" if g0[0] < 0 else "拡大→縮小"}（{g0[3]:+.0f} px → {g1[3]:+.0f} px）')

os.makedirs(os.path.join(A.dir, '_check'), exist_ok=True)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(12, 3), dpi=100)
ax.plot(range(A.a + 1, A.a + 1 + len(d)), d, lw=1)
for i, v, _ in flag:
    ax.plot(A.a + i, v, 'ro')
ax.set_xlabel('frame'); ax.set_ylabel('mean |diff|'); fig.tight_layout()
fig.savefig(os.path.join(A.dir, '_check', 'motion.png'))
