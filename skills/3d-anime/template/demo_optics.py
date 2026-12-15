"""最小サンプル作品（skill 3d-anime 雛形）:
光学定盤の上でフェムト秒短パルスが両凸レンズを通り、45° ミラーで反射して SPAD 検出器に入る 48 コマ（2.0 秒）。

実行例（プリビズ下書き）:
  RUN_SCRIPT=demo_optics.py RUN_CACHE=/tmp/demo_optics/cache blender -b -P ../scripts/tools/runner.py -- /tmp/demo_optics/draft eevee
本番:
  python ../scripts/tools/produce.py .
"""
import os, sys, json
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, '..', 'scripts'))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
import bl_common as C

ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.abspath(ARGV[0]) if ARGV else '/tmp/demo_optics/frames'
EEVEE = 'eevee' in ARGV
FULL = 'full' in ARGV
TOTAL = 48

pick = None
rng = (0, TOTAL, 2 if (EEVEE and not FULL) else 1)
saveblend = None
for a in ARGV[1:]:
    if a.startswith('pick='):
        pick = [int(x) for x in a.split('=', 1)[1].split(',') if x]
    elif a.startswith('frames='):
        ps = [int(x) for x in a.split('=', 1)[1].split(':')]
        rng = (ps[0], ps[1], ps[2] if len(ps) > 2 else 1)
    elif a.startswith('saveblend='):
        fr_s, bp = a.split('=', 1)[1].split(':', 1)
        saveblend = (int(fr_s), os.path.abspath(bp))

FRAMES = sorted(pick) if pick is not None else list(range(*rng))
os.makedirs(OUT, exist_ok=True)

sc = C.reset()
C.stage(sc, samples=32)
if EEVEE:
    C.preview_eevee(sc, samples=64 if FULL else 8)
else:
    C.production_cycles(sc)

RES = (1920, 1080) if (not EEVEE or FULL) else (960, 540)
cam = C.camera(sc, (-85, -135, 95), (5, 20, 14), lens_mm=50, res=RES)
cam.data.clip_start = 10.0; cam.data.clip_end = 2000.0

# 静止部品（1 回だけ配置）
Z0 = 15.0
C.breadboard(-75, 65, -35, 85, 0.0)
C.lens((-20, 0, Z0), (1, 0, 0), radius=12.7, thick=5.0, edge=1.4)
C.coated_disc((25, 0, Z0), (-0.7071, 0.7071, 0), radius=12.7, thick=4.5)
C.spad_module((25, 52, Z0), (0, 1, 0))

DYN = []


def clear_dyn():
    for o in DYN:
        if o and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    DYN.clear()
    for col in (bpy.data.meshes, bpy.data.curves):
        for b in list(col):
            if b.users == 0:
                col.remove(b)


for f in FRAMES:
    clear_dyn()
    u = f / max(1, TOTAL - 1)
    # 光路: (-65, 0) → (25, 0) [90 mm] → (25, 52) [52 mm]、計 142 mm
    s_mm = u * 142.0
    if s_mm <= 90.0:
        px = -65.0 + s_mm
        DYN.append(C.beam((-65, 0, Z0), (px, 0, Z0), 0.9, color=C.RED))
        DYN.extend(C.fs_pulse((px, 0, Z0), (1, 0, 0), rmax=2.8, color=C.RED, length=4.5))
        phase = 'Collimated pulse passes through lens'
    else:
        py = min(52.0, s_mm - 90.0)
        DYN.append(C.beam((-65, 0, Z0), (25, 0, Z0), 0.9, color=C.RED))
        DYN.append(C.beam((25, 0, Z0), (25, py, Z0), 0.9, color=C.RED))
        if py < 50.0:
            DYN.extend(C.fs_pulse((25, py, Z0), (0, 1, 0), rmax=2.4, color=C.RED, length=4.5))
            phase = 'Reflected by 45 deg mirror toward SPAD'
        else:
            DYN.append(C.disc((25, 51.5, Z0), (0, -1, 0), 3.6, 0.6, C.emis(C.GREEN, 4.0)))
            phase = 'Detected at SPAD module'

    bpy.context.view_layer.update()
    pts = C.project(sc, cam, {
        'lens': (-20, 0, Z0 + 16),
        'mirror': (25, 0, Z0 + 16),
        'spad': (25, 62, Z0 + 12),
    })
    png = os.path.join(OUT, f'f{f:04d}.png')
    C.render(sc, png)
    json.dump({'frame': f, 'phase': phase, 'pts': pts},
              open(os.path.join(OUT, f'f{f:04d}.json'), 'w', encoding='utf-8'), indent=1)

    if saveblend and f == saveblend[0]:
        C.viewport(cam)
        os.makedirs(os.path.dirname(saveblend[1]), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=saveblend[1])
