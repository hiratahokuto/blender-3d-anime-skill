"""3D 部品の棚。1 部品 = 1 フォルダ（part.blend ＋ part.json ＋ thumb.png）。誰でも足せる。

置き場所: ~/.3d-anime/parts/<id>/

■ 作品のスクリプト（Blender の中）で使う
    import parts as P
    P.place('power_meter', loc=(0, 0, 0), rot_z=30)     # 原点 = 底の真ん中、単位 mm。戻り値の root を動かせば全体が動く
    P.place('lens', loc=(100, 0, 73.8), anchor='center')  # 光軸に合わせたいとき = 部品の真ん中を loc に

■ ターミナルから（env.json の python で動かす）
    python parts.py list                                        … いまある部品の一覧
    python parts.py add <図面.step|形.glb|作品.blend> --name "Rotation mount" --ja 回転マウント --model "Thorlabs RSP1/M" --by 名前
    python parts.py pack <id> [出力フォルダ]                     … 人に渡す 1 ファイル（<id>.part.zip）にする
    python parts.py install <〇〇.part.zip | フォルダ> …         … もらった部品を棚に入れる（同じ id があれば前の物を backup へよける）
    python parts.py sheet <出力.png>                            … 絵つきの一覧を作る
"""
import sys, os, json, re, filecmp, shutil, subprocess, tempfile, time, zipfile, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('ANIME_PARTS') or os.path.join(os.path.expanduser('~'), '.3d-anime', 'parts')
FILES = ('part.blend', 'part.json', 'thumb.png')


def slug(name):
    s = re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_').lower()
    if not s:
        raise SystemExit('--name は英字で書いてください（例: Rotation mount）')
    return s


def info(pid):
    with open(os.path.join(ROOT, pid, 'part.json'), encoding='utf-8') as f:
        return json.load(f)


def ids():
    return sorted(d for d in os.listdir(ROOT) if os.path.exists(os.path.join(ROOT, d, 'part.json'))) if os.path.isdir(ROOT) else []


# ---------------------------------------------------------------- Blender の中で使う
def place(pid, loc=(0, 0, 0), rot_z=0.0, scale=1.0, anchor='bottom', name=None):
    """部品を 1 つ置いて、いちばん上の親（Empty）を返す。同じ部品を何個でも置ける。"""
    import bpy, math
    f = os.path.join(ROOT, pid, 'part.blend')
    if not os.path.exists(f):
        raise FileNotFoundError(f'部品 {pid} がありません。ある物: {", ".join(ids())}')
    with bpy.data.libraries.load(f, link=False) as (src, dst):
        dst.collections = [src.collections[0]]
    col = dst.collections[0]
    bpy.context.scene.collection.children.link(col)
    root = next(o for o in col.objects if o.parent is None)
    col.name = root.name = name or pid
    z = info(pid)['size_mm'][2] / 2 * scale if anchor == 'center' else 0.0
    root.location = (loc[0], loc[1], loc[2] - z); root.rotation_euler = (0, 0, math.radians(rot_z)); root.scale = (scale,) * 3
    return root


def _convert(src, out):                                       # 形のファイル → part.blend・thumb.png（Blender の中で動く）
    import bpy
    from mathutils import Vector
    sys.path.insert(0, HERE); import bl_common as C
    meta = json.load(open(os.path.join(out, 'part.json'), encoding='utf-8'))
    sc = C.reset(); C.stage(sc, samples=32); C.production_cycles(sc); sc.cycles.samples = 32
    n0 = set(bpy.data.objects)
    if src.lower().endswith('.blend'):
        with bpy.data.libraries.load(src, link=False) as (a, b):
            b.objects = a.objects
        for o in b.objects:
            if o and o.type in ('MESH', 'CURVE', 'EMPTY', 'SURFACE', 'FONT'):
                sc.collection.objects.link(o)
    else:
        C.import_cad_glb(src, rot_deg=(meta.pop('rx'), 0, 0), scale=meta.pop('scale'))
    meta.pop('rx', None); meta.pop('scale', None)
    bpy.context.view_layer.update(); obs = [o for o in sc.collection.all_objects if o not in n0]
    dg = bpy.context.evaluated_depsgraph_get(); P = []
    for o in obs:
        if o.type in ('MESH', 'CURVE') and not o.hide_render:
            e = o.evaluated_get(dg); me = e.to_mesh(); s = max(1, len(me.vertices) // 4000)
            P += [e.matrix_world @ me.vertices[j].co for j in range(0, len(me.vertices), s)]; e.to_mesh_clear()
    if not P:
        raise SystemExit('形が見つかりませんでした')
    lo, hi = [Vector([f(p[k] for p in P) for k in range(3)]) for f in (min, max)]
    root = bpy.data.objects.new(meta['id'], None); root.location = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)
    col = bpy.data.collections.new(meta['id']); sc.collection.children.link(col); col.objects.link(root); bpy.context.view_layer.update()
    for o in obs:
        col.objects.link(o)
        if o.parent is None:
            w = o.matrix_world.copy(); o.parent = root; o.matrix_parent_inverse = root.matrix_world.inverted(); o.matrix_world = w
    root.location = (0, 0, 0); bpy.context.view_layer.update()
    for im in bpy.data.images:                                # 絵を中に詰め、元のパス（個人の名前が入る）を残さない
        if im.source == 'FILE' and os.path.exists(bpy.path.abspath(im.filepath)) and not im.packed_file:
            im.pack()
        b = os.path.basename(im.filepath)
        for x in (im, *im.packed_files):
            x.filepath = 'x' * 1000; x.filepath = '//' + b
    bpy.data.libraries.write(os.path.join(out, 'part.blend'), {col}, fake_user=True, compress=True, path_remap='NONE')
    size = hi - lo; meta['size_mm'] = [round(v, 1) for v in size]; s = max(size.length, 1)
    json.dump(meta, open(os.path.join(out, 'part.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    c = Vector((0, 0, size.z / 2)); C.floor('shadow')
    cam = C.camera(sc, tuple(c + Vector((-.7, -1, .6)).normalized() * s * 2.6), tuple(c), lens_mm=72, res=(900, 700)); sc.camera = cam; cam.data.clip_end = s * 50
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'; sc.render.resolution_percentage = 100
    sc.render.filepath = os.path.join(out, 'thumb.png'); bpy.ops.render.render(write_still=True)


# ---------------------------------------------------------------- ターミナルから
def _put(src_dir, pid):
    dst = os.path.join(ROOT, pid); os.makedirs(ROOT, exist_ok=True)
    if os.path.exists(dst):
        if all(os.path.exists(os.path.join(dst, f)) and filecmp.cmp(os.path.join(src_dir, f), os.path.join(dst, f), False) for f in FILES):
            return                                            # 中身が同じなら、そのまま
        b = os.path.join(os.path.dirname(ROOT), 'backup'); os.makedirs(b, exist_ok=True)
        shutil.move(dst, os.path.join(b, f'part-{pid}-{time.strftime("%Y%m%d-%H%M%S")}'))
    shutil.copytree(src_dir, dst)


def add(a):
    sys.path.insert(0, os.path.join(HERE, 'tools')); import _env
    src, pid = os.path.abspath(a.file), slug(a.name)
    if not os.path.exists(src):
        raise SystemExit(f'ファイルがありません: {src}')
    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, pid); os.makedirs(out); ext = os.path.splitext(src)[1].lower()
        if ext in ('.step', '.stp'):
            glb = os.path.join(t, 'x.glb'); subprocess.run([sys.executable, os.path.join(HERE, 'tools', 'step_to_glb.py'), src, glb], check=True); src = glb
        elif ext not in ('.glb', '.gltf', '.blend'):
            raise SystemExit('使えるのは .step / .stp / .glb / .gltf / .blend です')
        json.dump(dict(id=pid, name=a.name, name_ja=a.ja, category=a.category, model=a.model, by=a.by, origin='底の真ん中', rx=a.rx, scale=a.scale), open(os.path.join(out, 'part.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        r = subprocess.run([_env.find_blender(), '-b', '-P', os.path.abspath(__file__), '--', '_convert', src, out], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if not all(os.path.exists(os.path.join(out, f)) for f in FILES):
            raise SystemExit('部品にできませんでした\n' + (r.stdout + r.stderr)[-1500:])
        _put(out, pid)
    m = info(pid); print(f'足しました: {pid}  大きさ {m["size_mm"]} mm\n  絵: {os.path.join(ROOT, pid, "thumb.png")}\n  大きさがメーカーの寸法と合うか、向きが正しいかを絵で確かめてください（向きは --rx、大きさは --scale）')


def install(paths):
    """part.zip・部品のフォルダ・それらが入ったフォルダを受け取り、入れた id を返す。"""
    done = []
    for p in paths:
        with tempfile.TemporaryDirectory() as t:
            if zipfile.is_zipfile(p):
                with zipfile.ZipFile(p) as z:
                    for n in z.namelist():                    # 部品の 3 ファイルだけを取り出す（ほかの物・外へ出るパスは無視）
                        q = n.replace('\\', '/').split('/')
                        if len(q) >= 2 and q[-1] in FILES and re.fullmatch(r'[a-z0-9_]+', q[-2]):
                            os.makedirs(os.path.join(t, q[-2]), exist_ok=True)
                            with z.open(n) as s, open(os.path.join(t, q[-2], q[-1]), 'wb') as f:
                                shutil.copyfileobj(s, f)
                base = t
            else:
                base = os.path.dirname(os.path.abspath(p)) if os.path.exists(os.path.join(p, 'part.json')) else p
            names = [os.path.basename(os.path.abspath(p))] if base != p and base != t else sorted(os.listdir(base))
            for d in names:
                f = os.path.join(base, d)
                if all(os.path.exists(os.path.join(f, x)) for x in FILES) and re.fullmatch(r'[a-z0-9_]+', d):
                    _put(f, d); done.append(d)
                elif d.endswith('.part.zip'):
                    done += install([f])
    return done


def pack(pid, out='.'):
    if pid not in ids():
        raise SystemExit(f'部品 {pid} がありません')
    dst = os.path.join(out, pid + '.part.zip')
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            z.write(os.path.join(ROOT, pid, f), f'{pid}/{f}')
    print('できました:', os.path.abspath(dst)); return dst


def sheet(dst, n=8):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    sys.path.insert(0, os.path.join(HERE, 'tools')); from _env import find_jp_font
    F = lambda s: ImageFont.truetype(find_jp_font(), s); A = [info(i) for i in ids()]; W, H, cap, g = 360, 270, 84, 10
    cats = []
    for m in A:
        if m.get('category', 'Others') not in cats:
            cats.append(m.get('category', 'Others'))
    cats.sort(key=lambda c: (['Optics', 'Crystals and fiber', 'Mounts and posts', 'Instruments'] + [c]).index(c)); rows = {c: [m for m in A if m.get('category', 'Others') == c] for c in cats}
    o = Image.new('RGB', (n * (W + g) + g, sum(60 + -(-len(r) // n) * (H + cap + g) for r in rows.values()) + g), (228, 231, 236)); d = ImageDraw.Draw(o); y = 0
    for c in cats:
        d.text((g + 4, y + 32), c, font=F(32), fill=(12, 22, 44), anchor='lm'); y += 60
        for i, m in enumerate(rows[c]):
            x, yy = g + i % n * (W + g), y + i // n * (H + cap + g); d.rectangle((x, yy, x + W, yy + H + cap), fill='white')
            o.paste(centered(os.path.join(ROOT, m['id'], 'thumb.png'), W, H), (x, yy))
            d.text((x + W / 2, yy + H + 22), m['name'], font=F(26), fill=(20, 20, 20), anchor='mm'); d.text((x + W / 2, yy + H + 58), (m.get('model') or '')[:24], font=F(19), fill=(96, 108, 130), anchor='mm')
        y += -(-len(rows[c]) // n) * (H + cap + g)
    o.save(dst); print(dst, len(A), '点')


def centered(png, W, H, fill=.82):
    """絵の中の部品（影は数えない）を、枠の真ん中に収める。"""
    import numpy as np
    from PIL import Image
    im = Image.open(png).convert('RGBA'); a = np.asarray(im)[..., 3] > 200; ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]
    cx, cy = (xs[0] + xs[-1]) / 2, (ys[0] + ys[-1]) / 2; k = max((xs[-1] - xs[0]) / (W * fill), (ys[-1] - ys[0]) / (H * fill))
    b = Image.new('RGBA', (max(1, round(W * k)), max(1, round(H * k))), 'white'); s = Image.new('RGBA', b.size, (0, 0, 0, 0)); s.paste(im, (round(b.width / 2 - cx), round(b.height / 2 - cy))); b.alpha_composite(s)
    return b.convert('RGB').resize((W, H), Image.LANCZOS)


if __name__ == '__main__':
    if '--' in sys.argv and '_convert' in sys.argv:
        i = sys.argv.index('_convert'); _convert(sys.argv[i + 1], sys.argv[i + 2]); sys.exit()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description='3D 部品の棚'); sp = ap.add_subparsers(dest='cmd', required=True); sp.add_parser('list')
    q = sp.add_parser('add'); q.add_argument('file'); q.add_argument('--name', required=True); q.add_argument('--ja', default=''); q.add_argument('--model', default=''); q.add_argument('--by', default=''); q.add_argument('--category', default='Others')
    q.add_argument('--rx', type=float, default=-90.0, help='立てる向き（度）。STEP・glb の既定は -90'); q.add_argument('--scale', type=float, default=1000.0)
    q = sp.add_parser('pack'); q.add_argument('id'); q.add_argument('out', nargs='?', default='.')
    q = sp.add_parser('install'); q.add_argument('paths', nargs='+'); q = sp.add_parser('sheet'); q.add_argument('out')
    a = ap.parse_args()
    if a.cmd == 'list':
        for i in ids():
            m = info(i); print(f'{i:22} {m.get("name_ja", "")}  {m.get("model", "")}  {m["size_mm"]} mm  by {m.get("by", "")}')
        print(len(ids()), '点')
    elif a.cmd == 'add': add(a)
    elif a.cmd == 'pack': pack(a.id, a.out)
    elif a.cmd == 'sheet': sheet(a.out)
    else:
        d = install(a.paths); print(f'{len(d)} 点を入れました:', ', '.join(d))
