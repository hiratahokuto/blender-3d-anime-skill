"""重ね合わせ（compose.py）の重い matplotlib 図を、入力ハッシュごとにディスクキャッシュするデコレータ（skill 3d-anime）。

使い方:
    from memo import disk_memo
    @disk_memo('my_inset', deps=[os.path.join(HERE, 'bake.npz')], also=[helper_fn])
    def draw_inset(state, px): ... return PIL.Image
"""
import os, inspect, hashlib, functools, tempfile
from PIL import Image

ROOT = os.environ.get('MEMO_DIR', os.path.join(tempfile.gettempdir(), 'compose_memo'))
OFF = os.environ.get('MEMO_OFF') == '1'
STAT = {'hit': 0, 'miss': 0}


def _norm(v):
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, dict):
        return tuple(sorted((k, _norm(x)) for k, x in v.items()))
    if isinstance(v, (list, tuple)):
        return tuple(_norm(x) for x in v)
    return v


def disk_memo(name, deps=(), also=()):
    def deco(fn):
        src = inspect.getsource(fn) + ''.join(inspect.getsource(f) for f in also)
        d = os.path.join(ROOT, name)

        @functools.wraps(fn)
        def wrap(*args, **kw):
            if OFF:
                return fn(*args, **kw)
            h = hashlib.sha1(src.encode('utf-8'))
            h.update(repr((_norm(args), _norm(kw))).encode('utf-8'))
            for p in deps:
                st = os.stat(p); h.update(f'{p}:{st.st_size}:{st.st_mtime_ns}'.encode('utf-8'))
            fp = os.path.join(d, h.hexdigest() + '.png')
            if os.path.exists(fp):
                STAT['hit'] += 1
                return Image.open(fp).convert('RGBA')
            im = fn(*args, **kw)
            os.makedirs(d, exist_ok=True)
            tmp = f'{fp}.{os.getpid()}.tmp.png'
            im.save(tmp); os.replace(tmp, fp)
            STAT['miss'] += 1
            return im
        return wrap
    return deco
