"""作品スクリプトを書き換えずに差分キャッシュ・メモリ監視再起動・ハイブリッド判定を差し込む共通ランナー（skill 3d-anime）。

使い方:
  RUN_SCRIPT=<作品>.py [RUN_CACHE=<キャッシュフォルダ>] [RUN_MODE=judge|hybrid] [RUN_HYBRID=<hybrid.json>] \\
    blender -b -P runner.py -- <コマのフォルダ> [作品の引数 ...]
"""
import sys, os, re, time, json, shutil, hashlib, types

if '--judge-summary' in sys.argv:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--judge-summary', required=True)
    ap.add_argument('--thresh', type=float, default=1.0, help='diff20_pct の上限（%%）。これ以下を EEVEE 候補とする')
    ap.add_argument('--out', default=None, help='書き出す hybrid.json のパス')
    A = ap.parse_args()
    rows = [json.loads(line) for line in open(A.judge_summary, encoding='utf-8') if line.strip()]
    eevee_fr = sorted({r['frame'] for r in rows if r['frame'] is not None and r['diff20_pct'] <= A.thresh})
    tc = sum(r['t_cycles'] for r in rows); te = sum(r['t_eevee'] for r in rows)
    th = sum(r['t_eevee'] if r['diff20_pct'] <= A.thresh else r['t_cycles'] for r in rows)
    print(f'コマ {len(rows)}  EEVEE候補（差≤{A.thresh}%）{len(eevee_fr)} コマ  Cycles {tc:.1f}s → ハイブリッド {th:.1f}s（{(1 - th / tc) * 100 if tc else 0:.0f}% 短縮）')
    if A.out:
        json.dump({'thresh_pct': A.thresh, 'eevee': eevee_fr}, open(A.out, 'w', encoding='utf-8'), indent=1)
        print('保存:', A.out)
    sys.exit(0)

import bpy
import numpy as np

SCRIPT = os.path.abspath(os.environ['RUN_SCRIPT'])
CACHE = os.environ.get('RUN_CACHE')
MODE = os.environ.get('RUN_MODE', '')
HYB = set(json.load(open(os.environ['RUN_HYBRID'], encoding='utf-8'))['eevee']) if os.environ.get('RUN_HYBRID') else set()
DBG = []
STAT = {'hit': 0, 'miss': 0, 't_hash': 0.0}
HERE = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(HERE)
_ORIG = bpy.ops.render.render
RECYCLE = 75


def _footprint():
    """現在のプロセスの物理メモリ使用量 [bytes]（macOS は phys_footprint、Linux は VmRSS、他は 0）。"""
    if sys.platform == 'darwin':
        try:
            import ctypes
            class _RU(ctypes.Structure):
                _fields_ = [('uuid', ctypes.c_uint8 * 16), ('u', ctypes.c_uint64 * 64)]
            ru = _RU()
            if ctypes.CDLL('/usr/lib/libSystem.B.dylib').proc_pid_rusage(os.getpid(), 4, ctypes.byref(ru)) == 0:
                return int(ru.u[7])
        except Exception:
            return 0
    elif sys.platform.startswith('linux'):
        try:
            for line in open('/proc/self/status'):
                if line.startswith('VmRSS:'):
                    return int(line.split()[1]) * 1024
        except Exception:
            return 0
    return 0


def _ram():
    if sys.platform == 'darwin':
        import subprocess
        try:
            return int(subprocess.check_output(['/usr/sbin/sysctl', '-n', 'hw.memsize']))
        except Exception:
            return 0
    elif sys.platform.startswith('linux'):
        try:
            for line in open('/proc/meminfo'):
                if line.startswith('MemTotal:'):
                    return int(line.split()[1]) * 1024
        except Exception:
            return 0
    return 0


_RG = os.environ.get('RUN_RECYCLE_GB')
RECYCLE_AT = float(_RG) * 1e9 if _RG is not None else 0.40 * _ram()
WANT_RECYCLE = [False]


def _h(hs, *vals):
    for v in vals:
        if isinstance(v, np.ndarray):
            hs.update(np.ascontiguousarray(v).tobytes())
        else:
            hs.update(repr(v).encode())


def _mat_sig(hs, m, seen):
    if m is None:
        return
    _h(hs, getattr(m, 'surface_render_method', ''), m.use_nodes)
    if m.use_nodes and m.node_tree:
        _tree_sig(hs, m.node_tree, seen)


def _tree_sig(hs, nt, seen):
    for n in nt.nodes:
        _h(hs, n.bl_idname)
        img = getattr(n, 'image', None)
        if img is not None:
            fp = bpy.path.abspath(img.filepath) if img.filepath else img.name
            st = os.stat(fp) if os.path.exists(fp) else None
            _h(hs, fp, st.st_mtime if st else 0, st.st_size if st else 0, tuple(img.size))
        for attr in ('blend_type', 'operation', 'data_type', 'interpolation', 'glare_type'):
            if hasattr(n, attr):
                _h(hs, getattr(n, attr))
        for s in n.inputs:
            if hasattr(s, 'default_value') and not s.is_linked:
                dv = s.default_value
                try:
                    _h(hs, tuple(dv))
                except TypeError:
                    _h(hs, dv)
        if n.bl_idname == 'ShaderNodeValToRGB':
            _h(hs, [(e.position, tuple(e.color)) for e in n.color_ramp.elements])
        sub = getattr(n, 'node_tree', None)
        if sub is not None:
            _tree_sig(hs, sub, seen)
    idx = {n.as_pointer(): i for i, n in enumerate(nt.nodes)}
    _h(hs, [(idx[l.from_node.as_pointer()], l.from_socket.identifier, idx[l.to_node.as_pointer()], l.to_socket.identifier) for l in nt.links])


def scene_sig(sc):
    t0_ = time.time()
    hs = hashlib.blake2b(digest_size=16)
    r = sc.render
    _h(hs, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.film_transparent,
       r.image_settings.file_format, r.image_settings.color_mode, r.use_compositing,
       sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure, sc.view_settings.gamma)
    e = sc.eevee
    _h(hs, e.taa_render_samples, getattr(e, 'use_shadows', None), getattr(e, 'use_raytracing', None))
    c = sc.cycles
    _h(hs, c.samples, c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces,
       c.caustics_reflective, c.caustics_refractive, c.use_denoising, c.denoising_prefilter, c.denoising_quality)
    cam = sc.camera
    if cam:
        _h(hs, np.array(cam.matrix_world), cam.data.type, cam.data.lens, cam.data.ortho_scale,
           cam.data.clip_start, cam.data.clip_end, cam.data.sensor_width, cam.data.shift_x, cam.data.shift_y)
    seen = set()
    if sc.world and sc.world.node_tree:
        _tree_sig(hs, sc.world.node_tree, seen)
    if getattr(sc, 'compositing_node_group', None):
        _tree_sig(hs, sc.compositing_node_group, seen)
    digs = []
    for o in sc.objects:
        if o.hide_render:
            continue
        outer = hs; hs = hashlib.blake2b(digest_size=16)
        _h(hs, o.type, np.array(o.matrix_world), o.visible_camera, o.visible_shadow, o.visible_glossy,
           o.visible_transmission, getattr(o, 'is_shadow_catcher', False))
        for md in o.modifiers:
            _h(hs, md.type, md.show_render, [getattr(md, p.identifier) for p in md.bl_rna.properties
                                            if p.type in ('INT', 'FLOAT', 'BOOLEAN', 'ENUM') and not getattr(p, 'is_array', False)
                                            and 'uid' not in p.identifier])
        d = o.data
        if o.type == 'MESH':
            co = np.empty(len(d.vertices) * 3, np.float32); d.vertices.foreach_get('co', co)
            co = co.reshape(-1, 3)
            if len(co):
                co = co[np.lexsort(co.T[::-1])]
            lt = np.empty(len(d.polygons), np.int32); d.polygons.foreach_get('loop_total', lt)
            _h(hs, co, np.bincount(lt) if len(lt) else 0, len(d.loops))
        elif o.type == 'CURVE':
            _h(hs, d.bevel_depth, d.bevel_resolution, d.resolution_u, d.extrude, d.fill_mode)
            for sp in d.splines:
                pts = sp.bezier_points if sp.type == 'BEZIER' else sp.points
                _h(hs, sp.type, [tuple(p.co) for p in pts])
        elif o.type == 'FONT':
            _h(hs, d.body, d.size, d.font.name if d.font else '', d.align_x, d.align_y, d.extrude, d.space_line)
        elif o.type == 'LIGHT':
            _h(hs, d.type, d.energy, tuple(d.color), getattr(d, 'size', 0), getattr(d, 'size_y', 0),
               getattr(d, 'shape', ''), getattr(d, 'spot_size', 0))
        if hasattr(d, 'materials'):
            for m in d.materials:
                _mat_sig(hs, m, seen)
        for slot in o.material_slots:
            _mat_sig(hs, slot.material, seen)
        digs.append(hs.digest()); hs = outer
        if os.environ.get('RUN_DEBUG'):
            DBG.append((o.name, o.type, digs[-1].hex()))
    for dg in sorted(digs):
        hs.update(dg)
    STAT['t_hash'] += time.time() - t0_
    return hs.hexdigest()


def frame_no(path):
    name = os.path.splitext(os.path.basename(path))[0]
    m = re.search(r'(?:^|[^0-9])(\d{3,})(?:[^0-9]|$)', name)
    if m:
        return int(m.group(1))
    m = re.findall(r'(\d+)', name)
    return int(m[-1]) if m else None


def set_eevee_prod(sc):
    sc.render.engine = 'BLENDER_EEVEE'
    sc.eevee.taa_render_samples = 64
    sc.eevee.use_raytracing = True; sc.eevee.use_shadows = True
    for o in sc.objects:
        if getattr(o, 'is_shadow_catcher', False) and not o.hide_render:
            o['run_orig_hide'] = False; o.hide_render = True
    for m in bpy.data.materials:
        b = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes and m.node_tree else None
        if b and b.inputs['Transmission Weight'].default_value > 0 and m.surface_render_method != 'BLENDED':
            m['run_orig_method'] = m.surface_render_method
            m.surface_render_method = 'BLENDED'; m['run_orig_alpha'] = b.inputs['Alpha'].default_value
            b.inputs['Alpha'].default_value = 0.25


def restore_cycles(sc):
    sc.render.engine = 'CYCLES'
    for o in sc.objects:
        if 'run_orig_hide' in o:
            o.hide_render = o['run_orig_hide']; del o['run_orig_hide']
    for m in bpy.data.materials:
        if 'run_orig_method' in m:
            b = m.node_tree.nodes.get('Principled BSDF')
            m.surface_render_method = m['run_orig_method']; b.inputs['Alpha'].default_value = m['run_orig_alpha']
            del m['run_orig_method']; del m['run_orig_alpha']


def _diff_pct(p1, p2):
    a = bpy.data.images.load(p1); b = bpy.data.images.load(p2)
    x = np.empty(len(a.pixels), np.float32); a.pixels.foreach_get(x)
    y = np.empty(len(b.pixels), np.float32); b.pixels.foreach_get(y)
    bpy.data.images.remove(a); bpy.data.images.remove(b)
    x = x.reshape(-1, 4); y = y.reshape(-1, 4)
    wa = x[:, :3] * x[:, 3:4] + (1 - x[:, 3:4]); wb = y[:, :3] * y[:, 3:4] + (1 - y[:, 3:4])
    d = np.abs(wa - wb).max(1) * 255
    return float((d > 20).mean() * 100), float(d.mean())


def HOOK(*a, **k):
    sc = bpy.context.scene
    path = bpy.path.abspath(sc.render.filepath)
    if not path.lower().endswith('.png'):
        path = path + '.png'
    fno = frame_no(path)
    if WANT_RECYCLE[0] and fno is not None:
        json.dump({'next': fno}, open(os.path.join(os.path.dirname(path), '_resume.json'), 'w', encoding='utf-8'))
        print(f'RUNNER recycle at frame {fno} (phys_footprint {_footprint() / 1e9:.1f} GB > {RECYCLE_AT / 1e9:.1f} GB)', flush=True)
        print(f"RUNNER total={time.time() - t0:.1f}s cache_hit={STAT['hit']} miss={STAT['miss']} hash_time={STAT['t_hash']:.2f}s", flush=True)
        sys.stdout.flush(); os._exit(RECYCLE)
    r = _HOOK(sc, path, fno, *a, **k)
    if RECYCLE_AT > 0 and _footprint() > RECYCLE_AT:
        WANT_RECYCLE[0] = True
    return r


def _HOOK(sc, path, fno, *a, **k):
    if MODE == 'hybrid' and fno is not None and sc.render.engine == 'CYCLES' and fno in HYB:
        set_eevee_prod(sc); r = _ORIG(*a, **k); restore_cycles(sc); return r
    if MODE == 'judge' and sc.render.engine == 'CYCLES':
        t_c = time.time(); r = _ORIG(*a, **k); tc = time.time() - t_c
        pe = path[:-4] + '__eevee.png'
        keep = sc.render.filepath; sc.render.filepath = pe
        set_eevee_prod(sc); t_e = time.time(); _ORIG(*a, **k); te = time.time() - t_e
        restore_cycles(sc); sc.render.filepath = keep
        pct, mean = _diff_pct(path, pe)
        with open(os.path.join(os.path.dirname(path), 'judge.jsonl'), 'a', encoding='utf-8') as fo:
            fo.write(json.dumps({'file': os.path.basename(path), 'frame': fno, 'diff20_pct': round(pct, 3),
                                 'mean': round(mean, 3), 't_cycles': round(tc, 2), 't_eevee': round(te, 2)}) + '\n')
        return r
    if CACHE:
        DBG.clear(); key = scene_sig(sc)
        if os.environ.get('RUN_DEBUG'):
            json.dump({'key': key, 'objs': sorted(DBG)}, open(path[:-4] + '_sig.json', 'w', encoding='utf-8'))
        cp = os.path.join(CACHE, key + '.png')
        if os.path.exists(cp):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            shutil.copy(cp, path); STAT['hit'] += 1
            return {'FINISHED'}
        r = _ORIG(*a, **k); STAT['miss'] += 1
        if os.path.exists(path):
            os.makedirs(CACHE, exist_ok=True); shutil.copy(path, cp)
        return r
    return _ORIG(*a, **k)


def _patched(src):
    return src.replace('bpy.ops.render.render(', '_RUN_HOOK(')


sys.path.insert(0, COMMON)
bc_path = os.path.join(COMMON, 'bl_common.py')
bc = types.ModuleType('bl_common'); bc.__file__ = bc_path; bc._RUN_HOOK = HOOK
sys.modules['bl_common'] = bc
exec(compile(_patched(open(bc_path, encoding='utf-8').read()), bc_path, 'exec'), bc.__dict__)

t0 = time.time()
g = {'__file__': SCRIPT, '__name__': '__main__', '_RUN_HOOK': HOOK}
try:
    exec(compile(_patched(open(os.environ.get('RUN_SRC', SCRIPT), encoding='utf-8').read()), SCRIPT, 'exec'), g)
finally:
    print(f"RUNNER total={time.time() - t0:.1f}s cache_hit={STAT['hit']} miss={STAT['miss']} hash_time={STAT['t_hash']:.2f}s",
          flush=True)
