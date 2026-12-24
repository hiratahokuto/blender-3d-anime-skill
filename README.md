# Blender 3D Scientific & Optical Animation Skill (`3d-anime`)

**版 1.2.0（2026-12-24）** — 変更の履歴は [`skills/3d-anime/CHANGELOG.md`](skills/3d-anime/CHANGELOG.md)

AI コーディングエージェント（**Claude Code / Google Antigravity / Cursor / Codex** など）に、**Blender ヘッドレス Python（`blender -b -P`）＋ 2D 合成（`matplotlib` / `Pillow`）による科学・光学・装置チュートリアル 3D アニメ制作パイプライン**を丸ごと導入するスキルパッケージです。

---

## 1 行でインストール（コピペするだけ）

### 方法 A：全エージェント横断（Node.js がある場合・おすすめ）
Claude Code / Antigravity / Cursor / Codex などに対応します。
```bash
npx skills add hiratahokuto/blender-3d-anime-skill
```

### 方法 B：Node.js 不要の 1 行インストーラー（Claude Code & Antigravity 自動配置）
**macOS / Linux:**
```bash
curl -fsSL https://raw.githubusercontent.com/hiratahokuto/blender-3d-anime-skill/main/install.sh | bash
```

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/hiratahokuto/blender-3d-anime-skill/main/install.ps1 | iex
```

### 方法 C：Blender・Python・FFmpeg・LocalSend もまとめて入れる（Mac）
```bash
curl -fsSL https://raw.githubusercontent.com/hiratahokuto/blender-3d-anime-skill/main/setup/setup.sh | bash
```

### 方法 D：Claude Code の公式プラグインとして入れる（チャット欄で 2 行）
```text
/plugin marketplace add hiratahokuto/blender-3d-anime-skill
/plugin install 3d-anime@blender-3d-anime-skill
```

---

## このパッケージで手に入るもの（全部入り）

1. **スタジオ式 4 部門パイプラインのノウハウ（`SKILL.md` ＋ リファレンス 6 本）**
   - **高速プリビズ往復**: EEVEE（960×540）＋シーン指紋キャッシュ（`RUN_CACHE`）で変更コマだけ数十秒で再描画し、「EEVEE 下書き vs Cycles 本番見本」の比較ボードで合意形成。
   - **ピクチャーロック（`go`）後の Cycles 一括撮影**: `produce.py` 1 コマンドで Cycles GPU 本番（1920×1080・24 fps・OIDN デノイズ）〜自動検品〜ProRes マスター＆H.264 2パス mp4 書き出しまで完走。GPU メモリ肥大時は上限手前で自動再起動・再開。
   - **物理シミュレーションとの完全同期**: 物理計算やラスタースキャン波形を `.npz` にベイクし、Blender の 3D 空間と隅の matplotlib グラフが同じ数値を参照。
2. **自作の汎用光学素子アセット 16 種（`scripts/bl_common.py`）**
   - レンズ、丸鏡、D 型ミラー、金凹面鏡、中空コーナーキューブ、SPAD 検出器、タイムコントローラー、温調器、ファイバー PBS、FC コリメーター、FC アダプター、光ファイバー、25 mm ピッチ M6 光学定盤、光路・短パルス・光子波束・量子もつれリンク（一覧: `skills/3d-anime/assets/parts_catalog.png`）。
3. **メーカー公式 3D CAD（STEP）変換 ＋ ロケハン上乗せワークフロー（`step_to_glb.py`）**
   - Thorlabs・Newport・OptoSigma 等の製品ページから落とした STEP 図面を数秒で色・階層付き `.glb` に変換し、実験室の写真に合わせて材質・液晶画面・実際の組み方を仕上げる手順。
   - 作った部品は「部品の棚」（`scripts/parts.py`）に足して使い回し、1 ファイル（`.part.zip`）で人に渡せます。メーカーの図面から作った部品は、権利のためこのリポジトリには入れていません。
4. **自動検品・ポストプロダクション・納品ツール群（`scripts/tools/` 全 13 本）**
   - `check_frames.py`（Cycles の材質黒抜け・欠番・Z-fighting ちらつき自動検知）
   - `check_motion.py` & `soften.py`（コマ間の跳び検知＆動体にゴーストを出さない部分クロスフェード）
   - `memo.py`（重い matplotlib 図のディスクキャッシュ `@disk_memo`）
   - `deliver.py`（完成動画・再現用 `master.zip`・代表 `.blend`・`説明書.md` の 4 点納品＋個人パス混入検査）
5. **すぐ試せる最小作品の雛形（`skills/3d-anime/template/`）**

---

## 事前に PC に入れておく物

1. **Blender 5.x**（[公式サイト](https://www.blender.org/download/) または `brew install --cask blender` / `winget install BlenderFoundation.Blender`）
2. **ffmpeg**（`brew install ffmpeg` / `winget install Gyan.FFmpeg`）
3. 図と字幕の標準の文字は**メイリオの太字**です。Microsoft のフォントなので同梱していません。Windows の標準フォント、または Mac の Word・PowerPoint の中にある物を自動で使います（無ければヒラギノなどの太字）。
4. **Python 3.10+** と基本パッケージ：
   ```bash
   pip install numpy pillow matplotlib cascadio
   ```
   ※ `cascadio` はメーカーの 3D CAD（`.step` / `.stp`）を取り込むときに使います。

---

## 導入後の使い方

AI エージェント（Claude Code や Antigravity）を開いて、普段の言葉で頼むだけです。

- 「`3d-anime` スキルの `template` を使って、試しに下書き動画を 1 本作ってみて」
- 「定盤の上でパルスがマイケルソン干渉計を往復して干渉縞ができる 3D アニメを作って。まずプリビズを見せて」
- 「Thorlabs の `MBT613D/M` の STEP ファイルとこの写真を使って、ファイバーカプラーのアライメント手順のチュートリアル動画を作って」

---

## ライセンス

MIT License（同梱コード・汎用光学素子・ドキュメント一式）。
※ 各光学メーカーから個別にダウンロードした 3D CAD データ（STEP 等）の権利は各メーカーに帰属します。再配布せず各社の利用規約に従ってください。
