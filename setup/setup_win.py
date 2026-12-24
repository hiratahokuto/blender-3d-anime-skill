"""3D アニメ制作の環境を、まとめて用意する（Windows）。Windows 用キットの Setup.bat から呼ばれる。
入っている物は飛ばし、無い物だけ入れる。管理者の権限は要らない。もう一度流しても壊れない。
置き場所は全部 %USERPROFILE%\\.3d-anime の中。消すときは .3d-anime と .claude\\skills\\3d-anime と、スタートメニューの LocalSend を消す。"""
import sys, os, json, shutil, subprocess, hashlib, platform, tempfile, time, urllib.request, zipfile, re

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser('~'); ROOT = os.path.join(HOME, '.3d-anime'); LOG = os.path.join(ROOT, 'setup.log')
BL_SERIES, BL_VER, N = '5.3', '5.3.1', 10
TT_VER, TT_SHA = '0.17.0', 'f61ce51f0b0ade1015b7de7ef368541c5424e9756ecbd0d7af97d6d48030845f'   # 動作を確かめた tectonic（数式を組む LaTeX）
LS_VER, LS_SHA = '1.19.1', {'x86-64': 'd1053adabb90d8bf957506edb6579be72470fd9fded855b12fa5d06b59994250', 'arm-64': 'f9b7e17bb06e2e07a44fb7353ca71c4aa0cb3d466948c17a144e90f5bae45443'}   # LocalSend（スマホの写真・動画を PC に送る）
SRC = os.path.join(KIT, 'skills', '3d-anime'); SKILL = os.path.join(HOME, '.claude', 'skills', '3d-anime')
PY = os.path.join(ROOT, 'venv', *(('Scripts', 'python.exe') if os.name == 'nt' else ('bin', 'python')))
UV = next((p for p in (os.path.join(ROOT, 'bin', 'uv.exe'), shutil.which('uv')) if p and os.path.exists(p)), None)


def step(i, t): print(f'\n[{i}/{N}] {t}', flush=True)
def ok(t): print('   OK ', t, flush=True)


def die(t):
    print(f'\n   ×  {t}\n      くわしい記録: {LOG}\n      この画面を写真に撮って、作った人に見せてください。', flush=True); sys.exit(1)


def run(cmd, err=None, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL, **kw)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(f'\n$ {cmd}\n{r.stdout}{r.stderr}')
    if r.returncode and err:
        die(err)
    return r


def download(url, dst, must=True):
    for k in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(dst, 'wb') as f:
                total, got, shown = int(r.headers.get('Content-Length') or 0), 0, -1
                while b := r.read(1 << 20):
                    f.write(b); got += len(b)
                    if total and (p := got * 100 // total) != shown:
                        shown = p; print(f'\r   {p:3d} %（{got >> 20} / {total >> 20} MB）', end='', flush=True)
            print(); return True
        except OSError as e:
            with open(LOG, 'a', encoding='utf-8') as f:
                f.write(f'{url}: {e}\n')
            time.sleep(3)
    if must:
        die('取ってこられませんでした（ネットの接続を確かめてください）')
    return False


def blender():
    sys.path.insert(0, os.path.join(SRC, 'scripts', 'tools')); import _env
    mine = os.path.join(ROOT, 'blender', 'blender.exe'); b = mine if os.path.exists(mine) else _env.find_blender()
    if os.path.exists(b) and not os.environ.get('ANIME_TEST_FORCE'):
        v = (re.search(r'Blender (\S+)', run([b, '--version']).stdout) or [0, '?'])[1]
        if v[0] >= '5':
            ok(f'入っています（{v}）'); return b
        print(f'   古い版（{v}）があります。それは残して、新しい版を専用の場所に入れます')
    arch = 'arm64' if platform.machine().upper() == 'ARM64' else 'x64'
    fn, base = f'blender-{BL_VER}-windows-{arch}.zip', f'https://download.blender.org/release/Blender{BL_SERIES}/'
    print('   公式サイトから取ってきます（数百 MB）'); z = os.path.join(ROOT, fn); download(base + fn, z)
    with urllib.request.urlopen(base + f'blender-{BL_VER}.sha256', timeout=60) as r:
        want = next((l.split()[0] for l in r.read().decode().splitlines() if l.endswith(fn)), None)
    with open(z, 'rb') as f:
        got = hashlib.file_digest(f, 'sha256').hexdigest()
    if want != got:
        os.remove(z); die('Blender のファイルが壊れています。もう一度実行してください')
    print('   開いています（数分かかります）', flush=True); t = os.path.join(ROOT, 'blender_tmp'); shutil.rmtree(t, ignore_errors=True)
    with zipfile.ZipFile(z) as f:
        f.extractall(t)
    shutil.rmtree(os.path.join(ROOT, 'blender'), ignore_errors=True); os.replace(os.path.join(t, os.listdir(t)[0]), os.path.join(ROOT, 'blender')); shutil.rmtree(t, ignore_errors=True); os.remove(z)
    ok(f'入れました（{BL_VER}）'); return mine


def tectonic():
    mine = os.path.join(ROOT, 'bin', 'tectonic.exe'); t = mine if os.path.exists(mine) else shutil.which('tectonic')
    if t and not os.environ.get('ANIME_TEST_FORCE'):
        ok('入っています（' + run([t, '--version']).stdout.strip().splitlines()[0] + '）')
    else:
        fn = f'tectonic-{TT_VER}-x86_64-pc-windows-msvc.zip'; z = os.path.join(ROOT, fn)
        download(f'https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40{TT_VER}/{fn}', z)
        with open(z, 'rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != TT_SHA:
                os.remove(z); die('tectonic のファイルが壊れています。もう一度実行してください')
        os.makedirs(os.path.dirname(mine), exist_ok=True)
        with zipfile.ZipFile(z) as f:
            with f.open('tectonic.exe') as a, open(mine, 'wb') as b:
                shutil.copyfileobj(a, b)
        os.remove(z); t = mine; ok(f'入れました（{TT_VER}）')
    print('   TeX の部品を用意しています（初回だけ 1 分ほど）', flush=True)
    d = tempfile.mkdtemp()
    with open(os.path.join(d, 'eq.tex'), 'w', encoding='utf-8') as f:
        f.write('\\documentclass{standalone}\\usepackage{amsmath,amssymb,bm,xcolor}\n\\begin{document}$\\displaystyle \\sum_k c_k|k\\rangle$\\end{document}\n')
    run([t, '--chatter', 'minimal', 'eq.tex'], cwd=d)
    if not os.path.exists(os.path.join(d, 'eq.pdf')):
        die('tectonic で数式を組めませんでした（ネットの接続を確かめてください）')
    shutil.rmtree(d, ignore_errors=True); ok('数式を組めました'); return t


def localsend():                                              # 無くてもアニメは作れるので、入らなくても止めない
    mine = os.path.join(ROOT, 'localsend'); exe = 'localsend_app.exe'; E = os.environ.get
    there = [os.path.join(mine, exe)] + [os.path.join(b, 'LocalSend', exe) for b in (E('ProgramFiles'), E('LOCALAPPDATA') and os.path.join(E('LOCALAPPDATA'), 'Programs')) if b]
    if not E('ANIME_TEST_FORCE') and (any(map(os.path.exists, there)) or (os.name == 'nt' and 'LocalSend' in run(['powershell', '-NoProfile', '-Command', 'Get-AppxPackage *LocalSend* | Select-Object -Expand Name']).stdout)):
        ok('入っています'); return True
    arch = 'arm-64' if platform.machine().upper() == 'ARM64' else 'x86-64'
    fn = f'LocalSend-{LS_VER}-windows-{arch}.zip'; z = os.path.join(ROOT, fn); tmp = mine + '_tmp'
    try:
        if not download(f'https://github.com/localsend/localsend/releases/download/v{LS_VER}/{fn}', z, must=False):
            raise OSError('download')
        with open(z, 'rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != LS_SHA[arch]:
                raise OSError('sha256')
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(z) as f:
            f.extractall(tmp)
        shutil.rmtree(mine, ignore_errors=True); os.replace(tmp, mine); os.remove(z)
        if os.name == 'nt':                                   # スタートメニューから開けるようにする
            run(['powershell', '-NoProfile', '-Command', "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'LocalSend.lnk')); $s.TargetPath=$env:LS_EXE; $s.WorkingDirectory=Split-Path $env:LS_EXE; $s.Save()"], env={**os.environ, 'LS_EXE': os.path.join(mine, exe)})
        ok(f'入れました（{LS_VER}。スタートメニューの LocalSend から開けます）'); return True
    except (OSError, zipfile.BadZipFile) as e:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(f'LocalSend: {e!r}\n')
        print('   LocalSend は入りませんでした。3D アニメづくりには影響しません（あとで https://localsend.org/ から入れられます）'); return False


def put(dst, label):                                          # 前の物は消さずに .3d-anime\backup へよける
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        b = os.path.join(ROOT, 'backup'); os.makedirs(b, exist_ok=True); shutil.move(dst, os.path.join(b, f'3d-anime-{time.strftime("%Y%m%d-%H%M%S")}-{label.split()[0]}'))
    shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns('__pycache__')); ok(label + ' 用')


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(errors='replace')
    os.makedirs(ROOT, exist_ok=True); open(LOG, 'w').close()
    print('=' * 46 + '\n  3D アニメ制作の環境を用意します（5〜15 分）\n' + '=' * 46)
    if not os.path.exists(os.path.join(SRC, 'SKILL.md')):
        die('キットの中身が足りません。zip を「すべて展開」してから、もう一度開いてください')
    if shutil.disk_usage(HOME).free < 5 << 30:
        die('空き容量が足りません（5 GB 以上あけてください）')
    step(1, 'Blender（3D ソフト）'); bl = blender()
    step(2, 'Python（専用の場所に。今ある Python には触りません）')
    if not UV:
        die('uv（Python を入れる道具）が見つかりません')
    if not os.path.exists(PY):
        run([UV, 'venv', '--python', '3.13', os.path.join(ROOT, 'venv')], 'Python を入れられませんでした')
    ok(run([PY, '-V']).stdout.strip())
    step(3, 'Python の部品（計算・図・画像）'); run([UV, 'pip', 'install', '--python', PY, 'numpy', 'pillow', 'matplotlib', 'scipy', 'pymupdf'], 'Python の部品を入れられませんでした'); ok('numpy・pillow・matplotlib・scipy・pymupdf')
    if run([UV, 'pip', 'install', '--python', PY, 'cascadio']).returncode:
        print('   cascadio はこの PC では入りませんでした（メーカーの 3D 図面を使わなければ要りません）')
    else:
        ok('cascadio（メーカーの 3D 図面を読む）')
    step(4, 'FFmpeg（動画にする道具）'); ff, fp = shutil.which('ffmpeg'), shutil.which('ffprobe')
    if not (ff and fp) or os.environ.get('ANIME_TEST_FORCE'):
        run([UV, 'pip', 'install', '--python', PY, 'static-ffmpeg'], 'FFmpeg を入れられませんでした')
        ff, fp = run([PY, '-c', 'from static_ffmpeg import run; print("\\n".join(run.get_or_fetch_platform_executables_else_raise()))'], 'FFmpeg を取ってこられませんでした').stdout.strip().splitlines()[-2:]
    run([ff, '-version'], 'FFmpeg が動きませんでした'); ok('使えます')
    step(5, 'tectonic（動画に貼る数式を LaTeX で組む）'); tt = tectonic()
    step(6, '3D アニメのノウハウ（AI エージェント用のスキル）'); put(SKILL, 'Claude Code')
    if os.path.isdir(os.path.join(HOME, '.gemini')):
        put(os.path.join(HOME, '.gemini', 'config', 'skills', '3d-anime'), 'Antigravity')
    with open(os.path.join(ROOT, 'env.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(blender=bl, python=PY, ffmpeg=ff, ffprobe=fp, tectonic=tt), f, ensure_ascii=False, indent=1)
    step(7, '標準の文字（メイリオの太字）'); sys.path.insert(0, os.path.join(SKILL, 'scripts', 'tools')); import _env
    ok('見つけました') if _env.find_meiryo() else print('   この PC にメイリオがありません。代わりの太字で動きます')
    step(8, '3D 部品'); tool = os.path.join(SKILL, 'scripts', 'parts.py')
    run([PY, tool, 'install', os.path.join(KIT, 'parts')], '3D 部品を入れられませんでした'); ok(run([PY, tool, 'list']).stdout.strip().splitlines()[-1] + '（自分で足した部品はそのまま）')
    step(9, 'LocalSend（スマホの写真や動画を PC に送る）')
    if localsend():
        print('   スマホにも LocalSend を入れて、PC と同じ Wi-Fi につなぐと使えます。最初に「アクセスを許可」と聞かれたら許可します')
    step(10, '試しに 1 枚描く'); t = os.path.join(ROOT, 'test'); shutil.rmtree(t, ignore_errors=True); os.makedirs(t)
    run([bl, '-b', '-P', os.path.join(SKILL, 'template', 'demo_optics.py'), '--', t, 'eevee', 'frames=24:25'])
    im = [f for f in os.listdir(t) if f.endswith('.png')]
    if not im:
        die('Blender で絵を描けませんでした')
    ok('描けました: ' + os.path.join(t, im[0]))
    if hasattr(os, 'startfile'):
        os.startfile(os.path.join(t, im[0]))
    print('\n' + '=' * 46 + '\n  All Complete\n' + '=' * 46)
    if not any(shutil.which(c) or os.path.exists(os.path.join(HOME, '.local', 'bin', c + '.exe')) for c in ('claude', 'agy')):
        print('  あと 1 つ: AI エージェントがまだ入っていません（アカウントが要るので、自分で入れてください）\n    Claude Code: https://code.claude.com/docs/ja/setup')
    print('  AI エージェントを開き直して、こう頼んでください:\n    「3d-anime スキルで、干渉計の 3D アニメの下書きを作って」')


if __name__ == '__main__':
    main()
