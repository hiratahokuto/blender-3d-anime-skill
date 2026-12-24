---
name: 3d-anime
description: 実験系・物理過程・光学系・装置の使い方を Blender（ヘッドレス Python: blender -b -P）＋ 2D 合成（compose.py / matplotlib）で高品質な 3D アニメーション動画にする制作パイプライン。開発 → アセット制作（汎用光学部品・メーカー 3D CAD〔STEP〕＋実物写真合わせ・物理シミュレーションのベイク）→ ショット制作（EEVEE プリビズ高速往復 → ユーザーの明確な go の後に Cycles 本番一括撮影）→ ポストプロダクション（合成・自動検品・リテイク・納品）。「3D アニメを作って」「Blender で動画に」「説明動画」「装置チュートリアル動画」「プリビズ」「下書きを見せて」「本番を撮って」「リテイク」「納品」と言われたときに使う。
---

# 3D 科学・工学アニメーション制作パイプライン（3d-anime）

**版 1.2.0（2026-12-24）**。何が変わったかは [`CHANGELOG.md`](CHANGELOG.md)（新しい版を入れたら、まずここを読む）。

言葉の定義:
- **パイプライン** = 企画から納品までの制作フロー全体
- **プロダクション** = 作品 1 本（1 作品 1 フォルダで管理）
- **ショット** = 場面 1 つ
- **プリビズ（下書き）** = EEVEE で高速に描いた確認用動画（960×540、数十秒で全体を通し確認）
- **go（ピクチャーロック）** = 構成と動きを確定し、Cycles 本番撮影に進むユーザーからの明確な合図
- **別テイク** = 見せ方が複数ある箇所を短い EEVEE 動画 2〜3 案で並べて比較する手法

同梱アセット・ツールの場所（この `SKILL.md` からの相対パス）:
- 汎用光学素子・材質・カメラ標準設定: [`scripts/bl_common.py`](scripts/bl_common.py)（全 16 種の見た目一覧は [`assets/parts_catalog.png`](assets/parts_catalog.png)）
- **3D 部品の棚（実物の装置・マウント・測定器）**: [`scripts/parts.py`](scripts/parts.py)。部品は `~/.3d-anime/parts/` にあり、`python scripts/parts.py list` で一覧が出る。**装置を作り始める前に必ず一覧を見て、あればそれを使う**（作品のスクリプトで `import parts as P; P.place('power_meter', loc=(0, 0, 0))`）。足し方は [`references/modeling.md`](references/modeling.md) の 5
- 撮影・検品・CAD 変換・数式・書き出し・片付けツール群（13 本）: [`scripts/tools/`](scripts/tools/)
- すぐ動かせる最小作品の雛形: [`template/`](template/)
- Python・Blender・ffmpeg の場所: `~/.3d-anime/env.json`（`setup/` のインストーラーで入れたとき）。あれば、道具の実行にはその `python` を使う（numpy・pillow・matplotlib・scipy・cascadio 入り）。無ければ PC の Python を使う

## 一番大事な決まり（鉄則）
1. **本番（Cycles、1920×1080）は、ユーザーのはっきりした go（「本番行って」「本番撮って」など）のあとに初めて撮る。** 「確かめてから本番」「良ければ本番」は go ではない。エージェントの独断で Cycles 本番を開始しない。
2. **撮影の回数を最小にする**: 見せ方や物理の議論は撮る前に終わらせ、修正のたびに高速な **プリビズ**（＋代表 2〜3 コマの Cycles 本番見本）を出して合意を取る。
3. **物理・シミュレーションとの一致**: 物理現象やスキャン測定を描くときは、目分量で動かさず物理モデルを計算して `.npz` に **ベイク**（事前計算保存）し、3D（Blender）と 2D グラフ（matplotlib）が**同じ数値データ**を読むようにする。元のシミュレーションコードがある場合は `importlib` 等で直接読み込み、数式の二重管理を避ける。
4. **実物装置は「メーカー 3D CAD ＋ ロケハン写真」で組む**: 品番が分かる市販装置は一から想像で組まず、まずメーカー公式の 3D 図面（STEP）を探して [`scripts/tools/step_to_glb.py`](scripts/tools/step_to_glb.py) で `.glb` に変換し、実物の写真・動画に合わせて色・材質・液晶画面・実際の組み方を上乗せする（詳細は [`references/modeling.md`](references/modeling.md)）。
5. **自分の目で自動検品してから渡す**: ユーザーに見せる前に必ず [`check_frames.py`](scripts/tools/check_frames.py)（黒抜け・欠番・ちらつき検査）と [`check_motion.py`](scripts/tools/check_motion.py)（コマ間の跳び・枠の逆行検査）を回し、出力された一覧画像をエージェント自身が読んで弱い箇所を先に報告する。
6. **文字は全部メイリオの太字（日本語・英語・数字とも）**: グラフは `scripts/tools/plot_style.py` の `apply()`、テロップは `_env.find_jp_font()`、3D の中は `bl_common.MEIRYO_B` を使う（詳細は [`references/direction.md`](references/direction.md)）。
7. 見せ方に迷う小さな箇所は、全体を描き直さず該当ショットだけ **別テイク**（2〜3 案）を出して選んでもらう。
8. **動画に載せる数式は、必ず LaTeX で組んだ色付き・背景透明の画像にする**: 状態ベクトル（$|k\rangle$, $|m,n\rangle$）・$\sum$・指数関数・変換式などは [`latex_math.py`](scripts/tools/latex_math.py)（tectonic ＋ xcolor、既定で太字）で PNG にして `compose.py` で貼る。`compose.py` の起動時に `render_cached` で 1 回だけ作り、全コマで使い回す。文の中の記号 1 つ（例 `δ = 1.5 rad`）や数値のラベルはメイリオの太字の文字のままでよい（詳細は [`references/direction.md`](references/direction.md) の 5）。
9. **作業コマは、使い終わったらすぐ消す**: 放っておくと数日で数十 GB たまり、ディスクが満杯になる。下書きのあとは `draft_pack.py`、本番のあとは `produce.py` が自動で消す。**ユーザーが完成に OK と言ったら、その返事の中で [`cleanup.py`](scripts/tools/cleanup.py) `/tmp/<作品> --all` を流す**（あとの直しは `_master.mov` から）。この 2 つの道具を通さなかったときも、動画ができたら `cleanup.py` を流す。

## パイプライン（アニメーションスタジオの 4 部門フロー）

| 部門 | 工程 | やること | 成果物 |
|---|---|---|---|
| 1 開発 | ストーリー | ユーザーの要望から場面・尺・カメラ割りを設計。物理の描き方に迷う点は先に表で議論 | 構成案・絵コンテメモ |
| | ビジュアル開発 | 実験系図・実物のロケハン写真・メーカー製品ページの 3D CAD（STEP）を収集 | 写真・STEP・`.glb` |
| 2 アセット制作 | モデリング・ルック | `bl_common.py` の汎用部品＋変換した CAD 部品に実物どおりの材質・画面・ラベルを付与 | `*_parts.py` |
| | シミュレーション | 物理計算・スキャン波形などを 1 回計算して保存（3D とグラフで共有） | `bake_*.py` → `*.npz` |
| 3 ショット制作 | レイアウト・アニメ | タイムラインと動きを組み、**EEVEE プリビズ**を見て直す往復（デイリーズ）を回す | `<作品>.py`・`compose.py` → `出力/<題>_vN_下書き.mp4` |
| | ライティング・本番描画 | **go のあと**、チェックリストに従い `produce.py` で Cycles 本番を 1 回で撮り切る | `出力/<題>_vN.mp4`・`_master.mov` |
| 4 ポストプロダクション | 合成・リテイク | テロップ・凡例・連動グラフを重ねる。文字修正は `produce.py --from compose` で数秒〜数分 | `出力/<題>_vN+1.mp4` |
| | アーカイブ・納品 | 完成したら `deliver.py` で納品物 4 点をパッケージ化 | `納品/` |

## 作品フォルダの標準構成（[`template/`](template/) をコピーして始める）

- **Blender は GUI や MCP を使わず、ヘッドレス Python（`blender -b -P`）を [`runner.py`](scripts/tools/runner.py) 経由で動かす。**
- 中間の連番 PNG（数百 MB〜数 GB）はクラウド同期フォルダ（Google Drive / OneDrive / Dropbox 等）に置かず、OS の一時フォルダ（`/tmp/<作品>` 等）の `<作品>` フォルダ 1 か所に出力する（版ごとにフォルダを増やさない）。使い終わったら消す（鉄則 9）。

| ファイル | 役割 |
|---|---|
| `<作品>.py` | Blender シーン生成・描画スクリプト。静止物は 1 回だけ置くか毎コマ軽量に再構築し、各コマで透明 PNG と 2D 投影座標 JSON（`C.project`）を出力。引数 `-- <出力先> [eevee] [full] [frames=a:b[:step] \| pick=f1,f2,...] [saveblend=コマ:パス]` を受ける |
| `bake_*.py` / `*_model.py` | 物理モデル・スキャンデータの事前計算（`.npz` 出力） |
| `compose.py` | 3D レンダリング連番 PNG にテロップ・引き出し線・matplotlib 連動グラフ・拡大ワイプを並列合成する（重い図には `@disk_memo` を付与） |
| `本番.json`（または `production.json`） | `produce.py` が読む本番撮影レシピ（事前コマンド、ショット範囲、合成コマンド、末尾停止 `hold_end`、切り替え緩和 `soften`） |
| `出力/`・`控え/`・`納品/` | 完成動画の保存先、修正前スクリプトのバックアップ先、最終納品 4 点の出力先 |

## プリビズの 1 往復（修正のたびに回す高速ループ）
1. スクリプト変更前に元の版を `控え/` にコピーする。
2. `runner.py` ＋ `RUN_CACHE` 付きで `eevee` 描画を実行（変更があったコマだけ再描画される）→ `check_frames.py` で自動検品し、`check_overview.png` を目視確認する。
3. `compose.py --pick` で主要コマの文字重なりを確認後、全コマを合成し、`encode.py --draft` で下書き mp4 を生成 → `check_motion.py` で動きの跳びを検査（急な文字出現などは `soften.py` で滑らかにする）。
4. 代表 2〜3 コマ（ガラス・鏡・グラフの山場）を Cycles（`pick=a,b,c`）で描いて合成し、`draft_pack.py --work /tmp/<作品>` で下書き動画への注意帯付与と「EEVEE 下書き vs Cycles 本番見本」の上下比較画像を生成する（最後に下書きのコマを消すので、3 の検査のあとに流す）。
5. 下書き動画・本番見本画像・自己検品で見つけた改善点をユーザーに提示する（「文字・グラフ・動きのタイミングは下書きと同じ、ガラスや金属の質感は本番見本になる」と案内する）。

## 本番前のチェックリスト（ユーザーから go が出たあと）
1. 代表 2〜3 コマを Cycles で試し撮り（`pick=`）し、鏡の黒落ち・ガラスの透過・照明の白飛びがないか確認済みか。
2. スクリプト内で `C.stage(sc, samples=32)` の直後に `C.production_cycles(sc)`（`use_persistent_data = False` 含む）を呼んでいるか、毎コマ未使用メッシュ・カーブを解放しているか。
3. `python <skill>/scripts/tools/produce.py <作品フォルダ> --dry-run` でコマンド列を確認してから本番を実行する（メモリ蓄積時は `runner.py` が上限手前で自動終了し、`produce.py` が続きのコマから自動再開する）。
4. 完了後、`check_frames` の一覧画像と、`produce.py` がコマを消す前に流した `check_motion` の結果（`prod_all/_check/motion.png`）を確認し、完成動画を通しで検証してから渡す。ユーザーの OK が出たらすぐ `cleanup.py /tmp/<作品> --all`（ProRes の `_master.mov` はリテイク用に `出力/` に残す）。

## 詳細リファレンス（必要な場面で読む）
- [`references/tools.md`](references/tools.md) — 同梱ツール 13 本のコマンド仕様・`本番.json` の書き方・差分キャッシュ／リテイク手順
- [`references/modeling.md`](references/modeling.md) — メーカー公式 3D CAD（STEP）の入手・`.glb` 変換・実物ロケハン写真での質感／組み方上乗せ手順
- [`references/rendering.md`](references/rendering.md) — EEVEE と Cycles の標準設定・高速化の鉄則・ハイブリッド描画・画質チューニング
- [`references/direction.md`](references/direction.md) — 科学・装置アニメの見せ方（テロップ量・テンポ・物理色・偏光表現・連動グラフ・ワイプ・別テイク）
- [`references/troubleshooting.md`](references/troubleshooting.md) — 症状 → 原因 → 解決策の一覧（Cycles 黒抜け、GPU メモリ肥大、Z-fighting、グラフの跳び等）
- [`references/delivery.md`](references/delivery.md) — 完成後の納品物 4 点（本番 mp4・再現用 master.zip・代表 .blend・説明書）の作り方
