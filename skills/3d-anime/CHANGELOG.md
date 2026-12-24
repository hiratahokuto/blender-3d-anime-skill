# 変更の履歴（3d-anime スキル）

版の番号は「大きな変更.使う人にとって大きな追加.小さな追加や直し」。新しい版を作ったら、いちばん上に足す。
番号は `SKILL.md` の先頭・`.claude-plugin/*.json`・研究室の配布キットの `README.txt` にもそろえて書く。

## 1.2.0（2026-12-24）
- Setup（Mac・Windows）が **LocalSend 1.19.1** も入れるようにした（スマホで撮った写真や動画を PC に送るアプリ。チェックサムで確認）。段階は 9 → 10 に。入らなくても Setup は止まらない
- `references/modeling.md` の 4 に、スマホの写真・動画の受け取り方を足した

## 1.1.2（2026-12-23）
- 使い終わった作業コマを自動で消すようにした（道具 `cleanup.py`、`SKILL.md` の鉄則 9）
- `draft_pack.py` に `--work /tmp/<作品>` が必須になった

## 1.1.1（2026-12-23）
- **数式を LaTeX の色付き画像にする決まりを足した**（`SKILL.md` の鉄則 8・`references/direction.md` の 5）
- 道具 `scripts/tools/latex_math.py` を足した（`render_cached` で 1 回だけ作り、`paste` で各コマに貼る。既定で太字）。`_env.find_tectonic()` も
- Setup（Mac・Windows・Linux）が、数式を組む **tectonic 0.17.0**（チェックサムで確認）と **pymupdf** を入れるようにした。段階は 8 → 9 に。初回だけ TeX の部品を取ってくる（1 分ほど）

## 1.1.0（2026-12-18）
- 環境をまとめて入れる Setup（`setup/`。Blender・Python・FFmpeg・スキル・3D 部品・試しの 1 枚）
- 3D 部品の棚 `scripts/parts.py`（メーカーの図面から作った部品を足す・`.part.zip` で人に渡す）
- 文字をメイリオの太字にそろえる `plot_style.py`
- 研究室の配布キット（Mac 用・Windows 用、SharePoint）

## 1.0.0（2026-12-15）
- 最初の公開。4 部門のパイプライン・プリビズと本番の進め方・汎用の光学部品 16 種・道具 11 本・雛形
