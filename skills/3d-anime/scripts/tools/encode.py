"""連番 PNG から動画を書き出す（skill 3d-anime）。
  - 本番: <名前>_master.mov（ProRes 422 HQ、リテイク差し替え用）＋ <名前>.mp4（H.264 18 Mbps 2パス +faststart）
  - 下書き (--draft): <名前>.mp4（H.264 crf 20 高速 1パス）

実行:
  python encode.py <コマのフォルダ> <出力名（拡張子なし）> [--glob 'c_*.png'] [--fps 24] [--no-master] [--draft]
"""
import os, sys, glob, argparse, subprocess, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _env import find_ffmpeg

FFMPEG = find_ffmpeg('ffmpeg')

ap = argparse.ArgumentParser(); ap.add_argument('dir'); ap.add_argument('out')
ap.add_argument('--glob', default='*.png'); ap.add_argument('--fps', type=int, default=24)
ap.add_argument('--rate', default='18M'); ap.add_argument('--no-master', action='store_true')
ap.add_argument('--draft', action='store_true')
A = ap.parse_args()

files = sorted(f for f in glob.glob(os.path.join(A.dir, A.glob))
               if not f.endswith(('_white.png', '_b.png', '_z.png', '__eevee.png')))
if not files:
    sys.exit('コマが見つかりません: ' + os.path.join(A.dir, A.glob))
os.makedirs(os.path.dirname(os.path.abspath(A.out)), exist_ok=True)

with tempfile.TemporaryDirectory(prefix='encode_') as td:
    lst_path = os.path.join(td, 'list.txt')
    with open(lst_path, 'w', encoding='utf-8') as lst:
        for f in files:
            safe_f = os.path.abspath(f).replace('\\', '/').replace("'", "'\\''")
            lst.write(f"file '{safe_f}'\nduration {1 / A.fps:.6f}\n")
        safe_last = os.path.abspath(files[-1]).replace('\\', '/').replace("'", "'\\''")
        lst.write(f"file '{safe_last}'\n")
    inp = ['-f', 'concat', '-safe', '0', '-i', lst_path, '-vf', f'fps={A.fps},format=yuv420p']
    t0 = time.time()
    if A.draft:
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error'] + inp +
                       ['-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-movflags', '+faststart', A.out + '.mp4'], check=True)
        print(f'コマ {len(files)}  下書き H.264 {os.path.getsize(A.out + ".mp4") / 1e6:.1f} MB（{time.time() - t0:.0f} s）')
        sys.exit(0)
    if not A.no_master:
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst_path,
                        '-vf', f'fps={A.fps},format=yuv422p10le', '-c:v', 'prores_ks', '-profile:v', '3', '-vendor', 'apl0',
                        A.out + '_master.mov'], check=True)
    t1 = time.time()
    log = os.path.join(td, 'encode_2pass')
    for p in (1, 2):
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error'] + inp +
                       ['-c:v', 'libx264', '-preset', 'slow', '-b:v', A.rate, '-maxrate', '24M', '-bufsize', '36M',
                        '-pass', str(p), '-passlogfile', log, '-profile:v', 'high', '-movflags', '+faststart'] +
                       (['-f', 'null', os.devnull] if p == 1 else [A.out + '.mp4']), check=True)
    t2 = time.time()

sz = lambda p: f'{os.path.getsize(p) / 1e6:.1f} MB' if os.path.exists(p) else '-'
print(f'コマ {len(files)}  ProRes {sz(A.out + "_master.mov")}（{t1 - t0:.0f} s）  H.264 {sz(A.out + ".mp4")}（{t2 - t1:.0f} s）')
