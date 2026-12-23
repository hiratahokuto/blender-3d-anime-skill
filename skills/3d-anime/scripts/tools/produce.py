"""本番（Cycles）を 1 コマンドで一括実行するパイプライン（skill 3d-anime）。
作品フォルダの `本番.json`（または `production.json`）を読み、
  事前素材生成 → 撮影（runner.py 経由・メモリ上限手前で自動再起動）→ check_frames → 重ね合わせ → 結合・soften → encode.py
を順に行う。ユーザーの明確な go（ピクチャーロック）の後に実行する。
動画が 2 本（mp4・_master.mov）できたら、使い終わったコマとキャッシュを消す（cleanup.py --done。元のコマ prod_* は OK まで残す）。

実行:
  python produce.py <作品フォルダ> [--from render|check|compose|encode] [--only <ショット名>] [--frames a:b] [--dry-run]
"""
import os, sys, json, glob, time, subprocess, argparse, re, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _env import find_python, find_blender, nice_prefix, link_or_copy, temp_path
from cleanup import cleanup

PY = find_python()
BLENDER = find_blender()
NICE = nice_prefix()

ap = argparse.ArgumentParser()
ap.add_argument('workdir')
ap.add_argument('--from', dest='start', default='render', choices=['render', 'check', 'compose', 'encode'])
ap.add_argument('--only', default=None)
ap.add_argument('--frames', default=None)
ap.add_argument('--dry-run', action='store_true')
A = ap.parse_args()

WD = os.path.abspath(A.workdir)
cfg_path = next((os.path.join(WD, n) for n in ('本番.json', 'production.json') if os.path.exists(os.path.join(WD, n))), None)
if not cfg_path:
    sys.exit('設定ファイル（本番.json または production.json）が見つかりません: ' + WD)

P = json.load(open(cfg_path, encoding='utf-8'))
raw_work = P.get('work', '')
if not raw_work or raw_work.startswith('/tmp/'):
    sub = raw_work[5:] if raw_work.startswith('/tmp/') else os.path.basename(WD)
    WORK = temp_path(sub)
else:
    WORK = os.path.abspath(raw_work)

STAGES = ['render', 'check', 'compose', 'encode']
DO = set(STAGES[STAGES.index(A.start):])
if A.frames:
    DO.discard('encode')
LOG = os.path.join(WORK, 'produce_log.jsonl')


def note(**kw):
    kw['time'] = time.strftime('%H:%M:%S')
    print('[produce]', json.dumps(kw, ensure_ascii=False), flush=True)
    if not A.dry_run:
        os.makedirs(WORK, exist_ok=True)
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(json.dumps(kw, ensure_ascii=False) + '\n')


def shot_dir(name):
    return os.path.join(WORK, 'prod_' + name)


def fill(x, out=None):
    x = x.replace('{py}', PY).replace('{work}', WORK)
    if out is not None:
        x = x.replace('{out}', out)
    return re.sub(r'\{shot:([^}]+)\}', lambda m: shot_dir(m.group(1)), x)


def run(cmd, logf=None, env=None):
    print('$', ' '.join(cmd), flush=True)
    if A.dry_run:
        return 0
    if logf:
        with open(logf, 'a', encoding='utf-8') as lf:
            return subprocess.run(cmd, cwd=WD, env=env, stdout=lf, stderr=subprocess.STDOUT).returncode
    return subprocess.run(cmd, cwd=WD, env=env).returncode


def render_shot(s):
    out = shot_dir(s['name']); os.makedirs(out, exist_ok=True)
    env = dict(os.environ, RUN_SCRIPT=P['script'], RUN_CACHE=os.path.join(WORK, P.get('cache', 'cache_prod')))
    fr = s.get('frames')
    if A.frames and fr is not None:
        fr = [int(v) for v in A.frames.split(':')]
    a, b = (fr if fr is not None else (None, None))
    logf = os.path.join(WORK, f"prod_{s['name']}.log")
    t0 = time.time(); restarts = 0
    while True:
        rp = os.path.join(out, '_resume.json')
        if os.path.exists(rp):
            os.remove(rp)
        rng = [f'frames={a}:{b}'] if a is not None else []
        rc = run(NICE + [BLENDER, '-b', '-P', os.path.join(HERE, 'runner.py'), '--', out] + rng + s.get('args', []), logf, env)
        if rc == 75 and os.path.exists(rp) and a is not None:
            a = json.load(open(rp, encoding='utf-8'))['next']; restarts += 1
            note(stage='render', shot=s['name'], restart_from=a)
            continue
        if rc != 0:
            note(stage='render', shot=s['name'], error=rc, log=logf)
            sys.exit(f'撮影が停止しました（終了コード {rc}）: {logf}')
        break
    n = len(glob.glob(os.path.join(out, '*.png')))
    note(stage='render', shot=s['name'], frames=fr, pngs=n, restarts=restarts, sec=round(time.time() - t0))


def main():
    shots = [s for s in P['shots'] if A.only in (None, s['name'])]
    if 'render' in DO:
        for b in P.get('before', []):
            if b.get('unless') and os.path.exists(fill(b['unless'])):
                continue
            if run([fill(c) for c in b['cmd']]) != 0:
                sys.exit('事前素材の生成で失敗: ' + ' '.join(b['cmd']))
        for s in shots:
            render_shot(s)
    if 'check' in DO:
        for s in shots:
            if s.get('check', True):
                cmd = [PY, os.path.join(HERE, 'check_frames.py'), shot_dir(s['name'])]
                if s.get('check_bg', 'white') == 'black':
                    cmd += ['--bg', 'black']
                run(cmd)
        print('[produce] check_frames の一覧画像（<コマのフォルダ>/_check/）を開いて目視確認してください', flush=True)
    seq = []
    if 'compose' in DO or 'encode' in DO:
        for c in P['compose']:
            out = os.path.join(WORK, c['out'])
            if 'compose' in DO:
                t0 = time.time()
                if run(NICE + [fill(x, out) for x in c['cmd']]) != 0:
                    sys.exit('重ね合わせで失敗: ' + ' '.join(c['cmd']))
                note(stage='compose', out=out, sec=round(time.time() - t0))
            seq += sorted(glob.glob(os.path.join(out, c['glob'])))
    if 'encode' in DO:
        allp = os.path.join(WORK, 'prod_all')
        if not A.dry_run:
            shutil.rmtree(allp, ignore_errors=True); os.makedirs(allp)
            seq += [seq[-1]] * int(P.get('hold_end', 0))
            soft = {}
            if P.get('soften'):
                from soften import soften_files
                soft = soften_files(seq, P['soften'])
            for i, f in enumerate(seq):
                dst = os.path.join(allp, f'c_{i:04d}.png')
                if i in soft:
                    soft[i].save(dst)
                else:
                    link_or_copy(f, dst)
        outd = os.path.join(WD, P.get('out_dir', '出力'))
        ns = [int(m.group(1)) for f in glob.glob(os.path.join(outd, P['title'] + '_v*.mp4'))
              if (m := re.fullmatch(re.escape(P['title']) + r'_v(\d+)\.mp4', os.path.basename(f)))]
        name = os.path.join(outd, f"{P['title']}_v{max(ns, default=0) + 1}")
        t0 = time.time()
        if run(NICE + [PY, os.path.join(HERE, 'encode.py'), allp, name, '--glob', 'c_*.png']) != 0:
            sys.exit('動画書き出しで失敗')
        note(stage='encode', out=name + '.mp4', frames=len(seq), sec=round(time.time() - t0))
        made = [name + '.mp4', name + '_master.mov']
        if not A.dry_run and all(os.path.exists(m) and os.path.getsize(m) for m in made):   # 2 本そろったときだけ片付ける
            run([PY, os.path.join(HERE, 'check_motion.py'), allp, '--glob', 'c_*.png'])        # 消す前に動きの検査（→ prod_all/_check/motion.png）
            note(stage='cleanup', freed_gb=round(cleanup(WORK, 'done') / 1e9, 2))
            print(f'[produce] 元のコマ（prod_*）は文字の直しのために残しました。ユーザーの OK が出たらすぐ: cleanup.py "{WORK}" --all', flush=True)


if __name__ == '__main__':
    main()
