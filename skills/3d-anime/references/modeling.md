# モデリング（汎用光学素子・メーカー 3D CAD・ロケハン写真の上乗せ）

## 1. 3 層の部品戦略
1. **汎用光学素子（16 種）**: まず同梱の [`scripts/bl_common.py`](../scripts/bl_common.py)（カタログ画像: [`assets/parts_catalog.png`](../assets/parts_catalog.png)）にあるレンズ・丸鏡・D 型ミラー・凹面鏡・コーナーキューブ・ファイバー・コリメーター・SPAD・定盤・パルス・光子波束を使う。
2. **市販の実物装置（メイン手法）**: 品番が分かる光学マウント・ステージ・測定器・レーザーコントローラーは、想像で一から組まず、**必ずメーカー公式の 3D CAD 図面（STEP 形式: `.step` / `.stp`）を探して取り込む**。ねじ穴やノブ位置まで実物どおりになる。
3. **CAD が公開されていない装置**: データシート PDF の外形寸法図と実物の写真から `bl_common.py` のプリミティブで組む。

## 2. 主な光学・測定器メーカーの 3D CAD 入手先
- **Thorlabs**: 各製品ページの「Support Documents」からログイン不要で STEP を取得可能（販売終了品でも製品ページに残っていることが多い）。
- **Newport (MKS)**: 製品ページの「Resources & Downloads → 3D Product Models → Download CAD Files」から STEP を選択。
- **Edmund Optics / OptoSigma（シグマ光機）/ 中央精機 / Standa / ID Quantique（一部機種）**: 製品ページの CAD ダウンロード欄から STEP を取得可能。
- **ミスミ（MISUMI）/ 駿河精機**: ログイン後に 3D CAD を取得可能。

### ライセンスと再配布の注意（必ず守る）
- **メーカーの CAD ファイル（`.step` / `.stp` / 変換後の `.glb`）そのものを外部リポジトリや配布 zip に入れて再配布・公開しない**。
- 動画の説明文や `説明書.md` に出典クレジット（例: `CAD data courtesy of Thorlabs, Inc.`）を記載し、学会・YouTube 等で外部公開する際は各メーカーの利用規約を確認する。

## 3. STEP を Blender に取り込む標準手順（`cascadio`）

Blender 標準では STEP を直接読めないため、`pip install cascadio` を入れた環境で同梱の [`step_to_glb.py`](../scripts/tools/step_to_glb.py) を使います。色や部品階層を保ったまま数秒で `.glb` に変換できます。

1. **変換と寸法・向きプレビュー**:
   ```bash
   python <skill>/scripts/tools/step_to_glb.py input.step output.glb --preview /tmp/cad_check.png
   ```
   - `CAD_CHECK dims_mm=(...)` の出力値をメーカー仕様の外形寸法と突き合わせ、1000 倍の単位ずれ（m と mm）がないか確認する。
   - Z-up の CAD は既定の `rot_deg=(-90, 0, 0)`、Y-up で作られた STEP（一部の Thorlabs 製品など）は `--rx 0`（`rot_deg=(0, 0, 0)`）で正立する。
2. **作品スクリプトからの読み込み**:
   ```python
   root, dims_mm = C.import_cad_glb('path/to/output.glb', loc=(x, y, z), rot_deg=(-90, 0, 0), scale=1000.0)
   ```

## 4. ロケハン（実物写真・動画）の上乗せでリアルに仕上げる手順

メーカー CAD を読み込んだだけでは「単色の灰色」「液晶画面が空」「実際の実験室の組み方と向きが違う」状態になります。ユーザーに実験台の写真やスマホで一周撮った短い動画をもらい、次の 4 点を上乗せします。

**スマホの写真・動画の受け取り方**: LocalSend（Setup が PC に入れる無料のアプリ）を案内する。スマホにもストアから LocalSend を入れ、PC と同じ Wi-Fi につなぎ、両方で開いて、スマホの「送信」でファイルと PC の名前を選ぶ。PC の側で受け取ると、ふつうは「ダウンロード」に入る。相手が出ないときは、同じ Wi-Fi か・Windows のファイアウォールで許可したか・iPhone の「ローカルネットワーク」の許可を見る。

1. **材質の当て直し**: CAD の `mat_N` を番号ごとに色分けテスト描画して部位を特定し、黒アルマイト・ステンレス・真鍮・光学ガラスなどを `bl_common.py` の材質に差し替える。単一メッシュで色分けがない CAD は Object 座標に基づくシェーダーで塗り分ける。
2. **前面パネル・液晶画面・銘板の再現**: CAD に省略されているボタン・目盛り・リアルタイムに数値が動く液晶画面（連番 PNG テクスチャ）を、表面から 0.5 mm 浮かせて貼る（Z-fighting 防止）。
3. **可動パーツの分離**: ステージのキャリッジや調整ネジなど動かす部位は、バウンディングボックス座標と材質番号でメッシュを分離して個別オブジェクト化する。
4. **実際の組み方への補正**: L 字ブラケットの向きや取り外して使っている保護筒など、実験室の実物写真と並べて比較し、違いを表にして確認してからアニメ本編に進む。

## 5. 部品の棚に足す・人に渡す（`parts.py`）

新しく作った部品は、次の人が使えるように棚へ足す。ユーザーに「部品に足して」「人に渡せる形にして」と言われたときも同じ。

1. **足す**: `python <skill>/scripts/parts.py add <図面.step | 形.glb | 部品だけの.blend> --name "Rotation mount" --ja 回転マウント --model "Thorlabs RSP1/M" --category "Mounts and posts" --by <作った人>`
   - 分類は `Optics`・`Crystals and fiber`・`Mounts and posts`・`Instruments`・`Others`。色や画面を仕上げた物は `.blend` で保存してから足す（STEP・glb は図面の色のまま入る）。
2. **確かめる**: 出てきた `thumb.png` を自分で開き、大きさ（mm）がメーカーの寸法と合うか、上下の向きが正しいかを見る。寝ていたら `--rx 0` などで足し直す。
3. **渡す**: `python <skill>/scripts/parts.py pack <id> <出力フォルダ>` で `<id>.part.zip` ができる。研究室の共有フォルダ（SharePoint の「みんなの部品」）へ置くのはユーザーに頼む。
4. **もらう**: `python <skill>/scripts/parts.py install <〇〇.part.zip>`。受け取るのは、知っている人が作った物だけにする。
- メーカーの図面から作った部品は、研究室の外（GitHub など）に置かない。
