"""OS（macOS / Windows / Linux）をまたいで Blender・Python・ffmpeg・フォント・一時フォルダを解決する共通ヘルパー。"""
import os, sys, glob, json, shutil, tempfile


def _setup(key):
    """setup/setup.sh・setup.ps1 が書いた ~/.3d-anime/env.json の場所（無ければ None）。"""
    try:
        with open(os.path.join(os.path.expanduser('~'), '.3d-anime', 'env.json'), encoding='utf-8-sig') as f:
            p = json.load(f).get(key)
        return p if p and os.path.exists(p) else None
    except (OSError, ValueError):
        return None


def find_python():
    """実行中の Python を優先し、環境変数 PYTHON があればそれを使う。"""
    env_py = os.environ.get('PYTHON')
    if env_py and os.path.exists(env_py):
        return env_py
    return sys.executable or 'python3'


def find_blender():
    """環境変数 BLENDER → PATH の blender → macOS / Windows / Linux の標準インストール先から探す。"""
    env_bl = os.environ.get('BLENDER')
    if env_bl and (os.path.exists(env_bl) or shutil.which(env_bl)):
        return env_bl
    w = shutil.which('blender') or _setup('blender')
    if w:
        return w
    cands = [
        '/Applications/Blender.app/Contents/MacOS/Blender',
        os.path.expanduser('~/Applications/Blender.app/Contents/MacOS/Blender'),
    ]
    if os.name == 'nt':
        for base in (os.environ.get('ProgramFiles', r'C:\Program Files'),
                     os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')):
            cands.extend(sorted(glob.glob(os.path.join(base, 'Blender Foundation', 'Blender *', 'blender.exe')), reverse=True))
    for p in cands:
        if os.path.exists(p):
            return p
    return 'blender'


def find_ffmpeg(name='ffmpeg'):
    """ffmpeg / ffprobe を PATH および一般的な導入先（Homebrew / winget 等）から探す。"""
    w = shutil.which(name) or _setup(name)
    if w:
        return w
    for d in ('/opt/homebrew/bin', '/usr/local/bin'):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return name


def find_tectonic():
    """数式を組む tectonic を、環境変数 TECTONIC → PATH → Setup の入れた ~/.3d-anime/bin → Homebrew から探す。"""
    env_t = os.environ.get('TECTONIC')
    if env_t and (os.path.exists(env_t) or shutil.which(env_t)):
        return env_t
    w = shutil.which('tectonic') or _setup('tectonic')
    if w:
        return w
    exe = 'tectonic.exe' if os.name == 'nt' else 'tectonic'
    for d in (os.path.join(os.path.expanduser('~'), '.3d-anime', 'bin'), '/opt/homebrew/bin', '/usr/local/bin'):
        p = os.path.join(d, exe)
        if os.path.exists(p):
            return p
    return 'tectonic'


def nice_prefix():
    """macOS / Linux で nice が使えるときだけ nice -n 10 を付ける（Windows では空リスト）。"""
    w = shutil.which('nice')
    return [w, '-n', '10'] if (w and os.name != 'nt') else []


def link_or_copy(src, dst):
    """シンボリックリンクを張り、権限がない環境（Windows 標準ユーザー等）ではハードリンク→コピーへフォールバック。"""
    src_real = os.path.realpath(src)
    if os.path.lexists(dst):
        os.remove(dst)
    try:
        os.symlink(src_real, dst)
    except OSError:
        try:
            os.link(src_real, dst)
        except OSError:
            shutil.copy2(src_real, dst)


def temp_path(*parts):
    """OS 標準の一時フォルダ配下のパスを返す。"""
    return os.path.join(tempfile.gettempdir(), *parts)


def find_meiryo():
    """メイリオの太字（標準の文字）を、この PC の中から探す。Microsoft のフォントなので同梱・ダウンロードはしない。
    Windows は標準のフォント、Mac は Word・PowerPoint・Excel の中にある物をその場で使う。無ければ None。"""
    cands = [
        os.path.expanduser('~/Library/Fonts/meiryob.ttc'),
        '/Library/Fonts/meiryob.ttc',
        *[f'/Applications/Microsoft {a}.app/Contents/Resources/DFonts/meiryob.ttc' for a in ('PowerPoint', 'Word', 'Excel', 'Outlook', 'OneNote')],
        os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts', 'meiryob.ttc'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'Windows', 'Fonts', 'meiryob.ttc'),
    ]
    return next((f for f in cands if os.path.exists(f)), None)


def find_jp_font():
    """図・テロップの標準の文字: メイリオの太字。無い PC では、近い日本語ゴシックの太字（どれも無ければ None）。"""
    cands = [
        os.environ.get('ANIME_FONT', ''),
        find_meiryo(),
        r'C:\Windows\Fonts\YuGothB.ttc',
        '/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
        '/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc',
        r'C:\Windows\Fonts\msgothic.ttc',
    ]
    return next((f for f in cands if f and os.path.exists(f)), None)


def find_mono_font():
    """等幅フォントを macOS / Windows / Linux から探す（無ければ None）。"""
    cands = [
        '/System/Library/Fonts/Menlo.ttc',
        r'C:\Windows\Fonts\consola.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
    ]
    return next((f for f in cands if os.path.exists(f)), None)
