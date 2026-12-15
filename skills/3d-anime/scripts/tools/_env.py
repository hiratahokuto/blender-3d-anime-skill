"""OS（macOS / Windows / Linux）をまたいで Blender・Python・ffmpeg・フォント・一時フォルダを解決する共通ヘルパー。"""
import os, sys, glob, shutil, tempfile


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
    w = shutil.which('blender')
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
    w = shutil.which(name)
    if w:
        return w
    for d in ('/opt/homebrew/bin', '/usr/local/bin'):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return name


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


def find_jp_font():
    """日本語ゴシック太字フォントを macOS / Windows / Linux から探す（無ければ None）。"""
    cands = [
        os.environ.get('ANIME_FONT', ''),
        os.path.expanduser('~/Library/Fonts/meiryob.ttc'),
        '/Library/Fonts/meiryob.ttc',
        r'C:\Windows\Fonts\meiryob.ttc',
        r'C:\Windows\Fonts\YuGothB.ttc',
        r'C:\Windows\Fonts\msgothic.ttc',
        '/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
        '/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc',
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
