"""完成作品の納品物 4 点（本番 mp4・再現用 master.zip・代表 .blend・説明書.md）を自動パッケージングする（skill 3d-anime）。
個人パス混入チェック付き。

実行:
  python deliver.py <作品フォルダ> [--video <mp4>] [--blend <script.py>:<frame>:<場面名>] [--out <出力先>] [--dry-run]
"""
import os, sys, re, glob, shutil, zipfile, argparse, subprocess, ast, tempfile
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(HERE)
BL_COMMON = os.path.join(COMMON, 'bl_common.py')
sys.path.insert(0, HERE)
from _env import find_blender, nice_prefix

BLENDER = find_blender()
NICE = nice_prefix()

SKIP_DIRS = {'出力', '控え', '納品', 'イメージボード', '__pycache__', '.git', '_check'}
PERSONAL_PAT = re.compile(r'(/Users/[^\s"\']+|[A-Za-z]:\\Users\\[^\s"\']+|GoogleDrive[^\s"\']*|OneDrive[^\s"\']*|マイドライブ)')


def find_video(work_dir):
    out_dir = os.path.join(work_dir, '出力')
    if not os.path.isdir(out_dir):
        return None
    cands = [f for f in glob.glob(os.path.join(out_dir, '*.mp4'))
             if '下書き' not in os.path.basename(f) and 'preview' not in os.path.basename(f).lower()
             and 'draft' not in os.path.basename(f).lower()]
    return max(cands, key=os.path.getmtime) if cands else None


def read_docstring(py_path):
    try:
        tree = ast.parse(open(py_path, encoding='utf-8').read())
        return ast.get_docstring(tree) or ''
    except Exception:
        return ''


def collect_master_files(work_dir):
    files = []
    for root, dirs, fnames in os.walk(work_dir):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith('.'))
        for fn in sorted(fnames):
            if fn.startswith('.') or fn.endswith(('.pyc', '.mp4', '.mov', '.blend', '.blend1', '.zip', '.step', '.stp')):
                continue
            files.append(os.path.join(root, fn))
    return files


def scan_personal_paths(paths):
    hits = []
    for p in paths:
        if not p.endswith(('.py', '.md', '.txt', '.sh', '.json')):
            continue
        try:
            for lineno, line in enumerate(open(p, encoding='utf-8', errors='ignore'), 1):
                m = PERSONAL_PAT.search(line)
                if m:
                    hits.append((os.path.basename(p), lineno, m.group(0)))
        except Exception:
            pass
    return hits


def build_readme(work_name, work_dir, py_files):
    main_py = next((f for f in py_files if os.path.basename(f) != 'compose.py' and 'bake' not in os.path.basename(f)), None)
    doc = read_docstring(main_py) if main_py else ''
    lines = [
        f'# {work_name} — マスター一式',
        '',
        f'- 作成日: {date.today().isoformat()}',
        '- 構成: このフォルダ内の `<作品名>/` と `scripts/bl_common.py` を展開すれば相対パスで再現できます。',
        '- 実行環境: Blender 5.x（`blender -b -P`）、Python（numpy・Pillow・matplotlib）、ffmpeg',
        '',
        '## 収録ファイル',
    ]
    for f in py_files:
        lines.append(f'- `{os.path.relpath(f, work_dir)}`')
    if doc:
        lines += ['', '## スクリプトの説明（docstring より）', '', '```', doc.strip(), '```']
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('work_dir', help='作品フォルダ')
    ap.add_argument('--video', default=None, help='納品する本番 .mp4（省略時は 出力/ の最新本番 mp4）')
    ap.add_argument('--blend', default=None, help='代表 .blend を生成: <script.py>:<frame>:<場面名>')
    ap.add_argument('--out', default=None, help='納品フォルダの出力先（既定: <作品フォルダ>/納品）')
    ap.add_argument('--dry-run', action='store_true', help='ファイルを書かずに確認だけ行う')
    A = ap.parse_args()

    work_dir = os.path.abspath(A.work_dir)
    if not os.path.isdir(work_dir):
        sys.exit('作品フォルダが見つかりません: ' + work_dir)
    work_name = os.path.basename(work_dir)
    out_dir = os.path.abspath(A.out) if A.out else os.path.join(work_dir, '納品')

    video = os.path.abspath(A.video) if A.video else find_video(work_dir)
    manual = os.path.join(work_dir, '説明書.md')
    existing_blends = sorted(glob.glob(os.path.join(work_dir, '納品', '*.blend')))
    master_files = collect_master_files(work_dir)
    hits = scan_personal_paths(master_files + [BL_COMMON])

    print(f'=== 納品チェック: {work_name} → {out_dir} ===')
    print(f'1. 本番動画:  {os.path.basename(video) if video else "! 未検出（--video で指定してください）"}')
    print(f'2. マスター:  {len(master_files)} ファイル + bl_common.py + README.md')
    if A.blend:
        print(f'3. .blend:    新規生成 ({A.blend})')
    elif existing_blends:
        print(f'3. .blend:    既存 ({", ".join(os.path.basename(b) for b in existing_blends)})')
    else:
        print('3. .blend:    ! 未検出（--blend <script.py>:<frame>:<場面名> で生成可能）')
    print(f'4. 説明書:    {"あり (説明書.md)" if os.path.exists(manual) else "! 未作成（作品フォルダに 説明書.md を配置）"}')

    if hits:
        print(f'\n! 個人パス候補を {len(hits)} 件検出（公開・配布前に確認してください）:')
        for fn, ln, val in hits[:15]:
            print(f'   {fn}:{ln}  {val}')
    else:
        print('\n✓ 個人パスの混入なし')

    if A.dry_run:
        return

    os.makedirs(out_dir, exist_ok=True)
    if video and os.path.exists(video):
        dst_v = os.path.join(out_dir, os.path.basename(video))
        if os.path.abspath(video) != os.path.abspath(dst_v):
            shutil.copy2(video, dst_v)

    zip_path = os.path.join(out_dir, f'{work_name}_master.zip')
    py_files = [f for f in master_files if f.endswith('.py')]
    has_readme = any(os.path.basename(f).lower() == 'readme.md' for f in master_files)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in master_files:
            rel = os.path.relpath(f, work_dir)
            zf.write(f, os.path.join(work_name, rel))
        zf.write(BL_COMMON, os.path.join('scripts', 'bl_common.py'))
        if not has_readme:
            zf.writestr('README.md', build_readme(work_name, work_dir, py_files))

    if A.blend:
        sc_name, fr_str, scene_lbl = A.blend.split(':', 2)
        sc_path = sc_name if os.path.isabs(sc_name) else os.path.join(work_dir, sc_name)
        blend_out = os.path.join(out_dir, f'{work_name}_{scene_lbl}.blend')
        with tempfile.TemporaryDirectory(prefix=f'deliver_blend_{work_name}_') as tmp_frames:
            cmd = NICE + [BLENDER, '-b', '-P', sc_path, '--', tmp_frames, 'eevee',
                          f'pick={fr_str}', f'saveblend={fr_str}:{blend_out}']
            subprocess.run(cmd, capture_output=True, text=True)
            if not os.path.exists(blend_out):
                cmd2 = NICE + [BLENDER, '-b', '-P', sc_path, '--', tmp_frames, 'eevee',
                               f'frames={fr_str}', f'saveblend={fr_str}:{blend_out}']
                subprocess.run(cmd2, capture_output=True, text=True)
        print('   .blend 生成:', 'OK' if os.path.exists(blend_out) else '失敗（saveblend 引数を確認）')
    elif existing_blends and os.path.abspath(out_dir) != os.path.abspath(os.path.join(work_dir, '納品')):
        for b in existing_blends:
            shutil.copy2(b, os.path.join(out_dir, os.path.basename(b)))

    if os.path.exists(manual):
        shutil.copy2(manual, os.path.join(out_dir, '説明書.md'))

    print(f'\n作成完了: {out_dir}')
    for fn in sorted(os.listdir(out_dir)):
        sz = os.path.getsize(os.path.join(out_dir, fn)) / 1e6
        print(f'  - {fn} ({sz:.2f} MB)')


if __name__ == '__main__':
    main()
