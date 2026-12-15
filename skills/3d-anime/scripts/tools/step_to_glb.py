"""メーカーの 3D CAD 図面（STEP: .step / .stp）を Blender 用の色・階層付き .glb に変換し、寸法・向きの確認画像を出力する（skill 3d-anime）。

必要パッケージ: pip install cascadio
実行:
  python step_to_glb.py <入力.step> [出力.glb] [--tol 0.1] [--preview 確認画像.png] [--rx -90]
"""
import sys, os, time, argparse, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from _env import find_blender, nice_prefix

try:
    import cascadio
except ImportError:
    sys.exit('cascadio が見つかりません。`pip install cascadio` で導入してください。')

BLENDER = find_blender()
NICE = nice_prefix()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('step', help='入力 STEP ファイル (.step / .stp)')
    ap.add_argument('glb', nargs='?', default=None, help='出力 .glb パス（省略時は入力と同名 .glb）')
    ap.add_argument('--tol', type=float, default=0.1, help='線形トレランス（小さいほど精細。既定 0.1）')
    ap.add_argument('--ang', type=float, default=0.5, help='角度トレランス（ラジアン。既定 0.5）')
    ap.add_argument('--rx', type=float, default=-90.0, help='確認描画時の X 回転角（度。既定 -90、Y-up CAD は 0）')
    ap.add_argument('--preview', default=None, help='変換後に Blender で寸法・向きの確認 PNG を出力するパス')
    A = ap.parse_args()

    inp = os.path.abspath(A.step)
    out = os.path.abspath(A.glb) if A.glb else os.path.splitext(inp)[0] + '.glb'
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t0 = time.time()
    rc = cascadio.step_to_glb(inp, out, tol_linear=A.tol, tol_angular=A.ang, include_materials=True)
    if rc != 0 or not os.path.exists(out):
        sys.exit(f'変換に失敗しました (rc={rc}): {inp}')
    print(f'変換完了 ({time.time() - t0:.2f}s): {out} ({os.path.getsize(out) / 1e6:.2f} MB)')

    if A.preview:
        prev = os.path.abspath(A.preview)
        os.makedirs(os.path.dirname(prev), exist_ok=True)
        code = f"""
import bpy, sys
sys.path.insert(0, {COMMON!r})
import bl_common as C
from mathutils import Vector
sc = C.reset(); C.stage(sc, samples=24); C.preview_eevee(sc, dark=False, samples=16)
root, dims = C.import_cad_glb({out!r}, rot_deg=({A.rx}, 0, 0))
meshes = [o for o in sc.objects if o.type == 'MESH']
verts = sum(len(o.data.vertices) for o in meshes)
print(f"CAD_CHECK meshes={{len(meshes)}} verts={{verts}} dims_mm=({{dims[0]:.2f}}, {{dims[1]:.2f}}, {{dims[2]:.2f}})")
x0, x1, y0, y1, z0 = C.scene_bounds()
zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
z1 = max(zs) if zs else z0 + 10
cx, cy, cz = (x0+x1)/2, (y0+y1)/2, (z0+z1)/2
span = max(x1-x0, y1-y0, z1-z0, 10.0)
C.breadboard(cx - span*0.8, cx + span*0.8, cy - span*0.8, cy + span*0.8, z0 - 0.1)
C.camera(sc, (cx - span*1.4, cy - span*1.6, cz + span*1.0), (cx, cy, cz), lens_mm=55, res=(960, 640))
sc.render.filepath = {prev!r}
bpy.ops.render.render(write_still=True)
"""
        r = subprocess.run(NICE + [BLENDER, '-b', '--python-expr', code], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if 'CAD_CHECK' in line:
                print(' ', line)
        print('確認画像:', prev)


if __name__ == '__main__':
    main()
