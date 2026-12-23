"""使い終わった作業コマを消す（skill 3d-anime）。produce.py と draft_pack.py が最後に自動で呼ぶ。手で流すのは OK のあとの --all だけ。
なぜ: コマは数日で数十 GB たまり、ディスクが満杯になる（実際に 2 日で 68 GB たまり、クラウドの同期が止まった）。
実行: python cleanup.py /tmp/<作品> --draft | --done | --all [--dry-run]
  --draft: 下書きの動画ができたあと。キャッシュ（cache*。次の往復で使う）と、あれば本番の元のコマを残す
  --done : 本番の動画ができたあと。本番の元のコマ（prod_<撮る組>。文字だけの直しに要る）だけ残す
  --all  : ユーザーの OK のあと。全部消す（あとの直しは 出力/ の _master.mov から）
消すのは連番の画像とキャッシュの画像だけ。動画・スクリプト・json・ログ・点検の一覧（_check）・素材は残す
"""
import os, re, argparse, tempfile

EXT = ('.png', '.jpg', '.jpeg', '.exr', '.tif', '.tiff')
NUM = re.compile(r'\d{3,}(_\w+)?\.\w+$')          # f0123.png・c_0123.png・f0123_white.png
MIN = 20                                          # 連番がこれより少ないフォルダ（試し撮り・見本・素材）はさわらない


def in_temp(work):
    """一時フォルダ（OS の標準か /tmp）の中の、作品のフォルダか。一時フォルダそのものや、ほかの場所は消さない。"""
    for root in {os.path.realpath(tempfile.gettempdir()), os.path.realpath('/tmp')}:
        try:
            rel = os.path.relpath(work, root)
        except ValueError:                        # Windows で別のドライブ
            continue
        top = rel.split(os.sep)[0]
        if top not in ('.', '..') and not top.startswith('claude'):
            return True
    return False


def cleanup(work, mode, dry=False):
    work = os.path.realpath(work)
    if not in_temp(work):
        print('[cleanup] 一時フォルダの中の作品のフォルダではないので何もしない:', work); return 0
    n = size = 0
    for d, dirs, files in os.walk(work, topdown=False):
        parts = os.path.relpath(d, work).split(os.sep); top = parts[0]
        if '_check' in parts:
            continue
        is_cache = top.startswith('cache')
        raw = top.startswith('prod_') and top != 'prod_all'             # 本番の元のコマ。OK（--all）まで残す
        if (mode != 'all' and raw) or (mode == 'draft' and is_cache):
            continue
        imgs = [f for f in files if f.lower().endswith(EXT) and (is_cache or NUM.search(f))]
        if not is_cache and len(imgs) < MIN:
            continue
        for f in imgs:
            p = os.path.join(d, f); size += os.lstat(p).st_size; n += 1
            if not dry:
                os.unlink(p)
        if not dry and not os.listdir(d):
            os.rmdir(d)
    print(f"[cleanup] {work}（{mode}）: 画像 {n} 枚・{size / 1e9:.2f} GB を{'消す（試し）' if dry else '消した'}", flush=True)
    return size


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('work')
    g = ap.add_mutually_exclusive_group(required=True)
    for m in ('draft', 'done', 'all'):
        g.add_argument('--' + m, dest='mode', action='store_const', const=m)
    ap.add_argument('--dry-run', action='store_true')
    A = ap.parse_args(); cleanup(A.work, A.mode, A.dry_run)
