# 共通ツール群（`scripts/tools/`）

作品スクリプトを書き換えずに外側から実行・検品・合成・納品・片付けを回す 13 本のツールです。macOS / Windows / Linux すべてに対応し、Blender・Python・ffmpeg・フォントを自動検出します（環境変数 `BLENDER`・`PYTHON`・`ANIME_FONT` で明示指定も可能）。

| ツール | 使う場面 | コマンド例 |
|---|---|---|
| `produce.py` | **本番一括撮影・通常のリテイク** | `python produce.py <作品フォルダ> [--from render\|check\|compose\|encode] [--only <組>] [--frames a:b] [--dry-run]` |
| `runner.py` | 下書き・本番の Blender 実行ラッパー | `RUN_SCRIPT=<作品>.py RUN_CACHE=/tmp/<作品>/cache blender -b -P runner.py -- <コマ出力先> [作品引数]` |
| `check_frames.py` | 描画後・見せる前の**静止画自動検品** | `python check_frames.py <コマフォルダ> [--bg white\|black]` → `_check/check_overview.png`・`check_flagged.png` |
| `check_motion.py` | 合成後・見せる前の**動き自動検品** | `python check_motion.py <合成コマフォルダ> [--glob 'c*.png'] [--boxes boxes.jsonl]` → `_check/motion.png` |
| `soften.py` | 文字・枠の急な出現／消滅のクロスフェード | `python soften.py <合成コマ> <出力先> --frames 48,120 [--k 4]`（`本番.json` の `"soften"` で自動適用可） |
| `draft_pack.py` | プリビズ提出用の注意帯＋Cycles 比較ボード | `python draft_pack.py 出力/<題>_v1_下書き.mp4 --work /tmp/<作品> [--proof <Cycles合成コマ> --frames a,b,c]` |
| `encode.py` | 連番 PNG → ProRes マスター＋H.264 mp4 | `python encode.py <コマフォルダ> 出力/<題>_v1 [--glob 'c_*.png'] [--draft] [--fps 24]` |
| `latex_math.py` | 動画に貼る**数式**を色付き・背景透明の PNG に | `render_cached(r'数式', '/tmp/<作品>/tex', 64, colors={'名前': 'RRGGBB'})` → `paste(img, png, (x, y), anchor='mm')`。試すときは `python latex_math.py '<数式>' out.png 64` |
| `memo.py` | `compose.py` 内の重い matplotlib 図キャッシュ | `@disk_memo('図の名前', deps=[npzパス], also=[補助関数])` を図生成関数に付与 |
| `step_to_glb.py` | メーカー 3D CAD（STEP）→ `.glb` 変換 | `python step_to_glb.py <入力.step> [出力.glb] --preview /tmp/cad_check.png [--rx -90]` |
| `catalog.py` | `bl_common.py` 汎用部品 16 種の一覧画像生成 | `python catalog.py [出力PNG] [--eevee]` |
| `cleanup.py` | ユーザーの OK のあとすぐ（下書き・本番のあとは道具が自動で呼ぶ） | `python cleanup.py /tmp/<作品> --all`（`--dry-run` で試し）。動画・スクリプト・json・`_check` は残る |
| `deliver.py` | 完成作品の納品物 4 点＋個人パス検査 | `python deliver.py <作品フォルダ> [--blend <script.py>:<frame>:<場面名>] [--dry-run]` |

## `本番.json`（または `production.json`）の書き方

作品フォルダ直下に置きます。`{py}` は実行中の Python、`{work}` は一時作業フォルダ、`{shot:<名前>}` は各ショットのレンダリング出力先、`{out}` は各合成ステップの出力先に自動展開されます。

```json
{
  "title": "Demo_Optics",
  "script": "demo_optics.py",
  "work": "/tmp/demo_optics",
  "cache": "cache_prod",
  "before": [],
  "shots": [
    {"name": "main", "frames": [0, 72], "args": [], "check_bg": "white"}
  ],
  "compose": [
    {"cmd": ["{py}", "compose.py", "{shot:main}", "{out}"], "out": "comp_main", "glob": "c*.png"}
  ],
  "hold_end": 12,
  "soften": []
}
```

## `runner.py` の主要機能
1. **メモリ監視による自動入れ替え（統合メモリ枯渇の恒久対策）**:
   長時間 1 プロセスの Blender で Cycles を回し続けると GPU ドライバ側のメモリが蓄積するため、物理メモリが搭載 RAM の 40%（または環境変数 `RUN_RECYCLE_GB`）を超えたら現在のコマと JSON を書き終えた直後に `_resume.json` を残して終了コード `75` で安全終了し、`produce.py` が続きの番号から新プロセスで再開します。
2. **シーン指紋による差分キャッシュ（`RUN_CACHE`）**:
   描画直前の全オブジェクト形状・座標・マテリアルノード・ライト・カメラからハッシュ指紋を計算し、未変更のコマは再レンダリングせずキャッシュから即コピーします（オブジェクト名やランダムな `persistent_uid` に左右されない正規化済み）。
3. **EEVEE / Cycles ハイブリッド判定（`RUN_MODE=judge` / `RUN_MODE=hybrid`）**:
   ガラスや映り込みのない暗い導入ショットなどを EEVEE に回せるか、`diff20_pct <= 1.0%` を基準に実測判定して本番時間を短縮できます。

## リテイク（部分修正）の最短手順
- **テロップ・グラフ・枠だけの修正**: Blender は一切回し直さず、`python produce.py <作品フォルダ> --from compose` を実行するだけ（元のコマ `prod_*` は OK まで残ります。数秒〜数分で新バージョンの mp4 が完成）。
- **3D の動きの部分修正**:
  - 本番のキャッシュは動画ができた時点で消えます。修正範囲だけを `produce.py --frames a:b` で撮り、前回の `<題>_vN_master.mov` を `ffmpeg` で展開した連番 PNG に該当コマを差し替えて `encode.py` で書き出します。
