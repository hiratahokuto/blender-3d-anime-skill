"""プリビズ（EEVEE 下書き）の mp4 に注意帯を付与し、代表コマの EEVEE vs Cycles 比較ボードを作る（skill 3d-anime）。
最後に、使い終わった下書きのコマを消す（cleanup.py --draft。キャッシュは残す）。check_motion.py はこの前に済ませる。

実行:
  python draft_pack.py <下書き.mp4> --work /tmp/<作品> [--proof <Cycles重ね合わせコマのフォルダ> --frames a,b,c] [--fps 24]
"""
import os, sys, glob, argparse, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _env import find_ffmpeg, find_jp_font
from cleanup import cleanup

FFMPEG = find_ffmpeg('ffmpeg')
FFPROBE = find_ffmpeg('ffprobe')
FONT = find_jp_font()
NOTE = '下書き（EEVEE）: 3D の色・透明・光は本番と違う ／ グラフ・文字は本番と同じ'

ap = argparse.ArgumentParser(); ap.add_argument('mp4'); ap.add_argument('--proof'); ap.add_argument('--frames')
ap.add_argument('--work', required=True, help='作品の一時フォルダ（/tmp/<作品>）。最後に使い終わったコマを消す')
ap.add_argument('--fps', type=float, default=24.0)
A = ap.parse_args()


def size_of(mp4):
    out = subprocess.run([FFPROBE, '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height',
                          '-of', 'csv=p=0', mp4], capture_output=True, text=True, check=True).stdout.strip().split(',')
    return int(out[0]), int(out[1])


def note_png(w, bh, path):
    im = Image.new('RGB', (w, bh), (60, 60, 64)); dr = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype(FONT, int(bh * 0.55)) if FONT else ImageFont.load_default()
    except Exception:
        f = ImageFont.load_default()
    l, t, r, b = dr.textbbox((0, 0), NOTE, font=f)
    dr.text(((w - (r - l)) / 2 - l, (bh - (b - t)) / 2 - t), NOTE, font=f, fill=(255, 190, 90))
    im.save(path)


w, h = size_of(A.mp4)
BH = 2 * round(h * 0.045 / 2)
with tempfile.TemporaryDirectory(prefix='draft_pack_') as td:
    png = os.path.join(td, 'note.png'); note_png(w, BH, png)
    tmp = os.path.join(td, 'out.mp4')
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', A.mp4, '-i', png, '-filter_complex',
                    f'[0:v]pad={w}:{h + BH}:0:0:color=white[p];[p][1:v]overlay=0:{h}',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-movflags', '+faststart', '-an', tmp], check=True)
    os.replace(tmp, A.mp4)
print('下書き注意帯を追加:', A.mp4)

if A.proof and A.frames:
    frames = [int(v) for v in A.frames.split(',')]
    comps = sorted(p for p in glob.glob(os.path.join(A.proof, '*.png')) if not p.endswith('_white.png'))
    if len(comps) != len(frames):
        sys.exit(f'見本コマ {len(comps)} 枚と --frames {len(frames)} 個が一致しません')
    cw = 960; ch = int(cw * h / w)
    try:
        f = ImageFont.truetype(FONT, 26) if FONT else ImageFont.load_default()
    except Exception:
        f = ImageFont.load_default()
    board = Image.new('RGB', (cw * len(frames), (ch + 40) * 2), 'white'); dr = ImageDraw.Draw(board)
    with tempfile.TemporaryDirectory(prefix='draft_pack_') as td:
        for i, (fr, cp) in enumerate(zip(frames, comps)):
            dp = os.path.join(td, f'd{fr}.png')
            subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-ss', f'{(fr + 0.5) / A.fps:.4f}', '-i', A.mp4, '-frames:v', '1', dp], check=True)
            board.paste(Image.open(dp).convert('RGB').crop((0, 0, w, h)).resize((cw, ch)), (i * cw, 40))
            board.paste(Image.open(cp).convert('RGB').resize((cw, ch)), (i * cw, ch + 80))
            dr.text((i * cw + 12, 6), f'Frame {fr}  Draft (EEVEE)', font=f, fill=(120, 120, 120))
            dr.text((i * cw + 12, ch + 46), f'Frame {fr}  Production Proof (Cycles)', font=f, fill=(20, 20, 20))
    out = os.path.splitext(A.mp4)[0] + '_本番見本.png'
    board.save(out); print('本番見本ボード:', out)

cleanup(A.work, 'draft')
