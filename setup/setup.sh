#!/usr/bin/env bash
# 3D アニメ制作の環境を、まとめて用意する（macOS / Linux）。
# 入っている物は飛ばし、無い物だけ入れる。管理者のパスワードは要らない。もう一度流しても壊れない。
#   curl -fsSL https://raw.githubusercontent.com/hiratahokuto/blender-3d-anime-skill/main/setup/setup.sh | bash
# 研究室の配布キットでは Mac 用キットの Setup.command がこれを呼び、3D 部品も一緒に入れる
# 入れる物: Blender（公式サイト、チェックサムで確認）・uv・Python・FFmpeg・tectonic（数式）・Python の部品・3d-anime スキル・LocalSend（スマホの写真や動画を PC に送る。Mac だけ）
# 置き場所: ~/.3d-anime（Blender と LocalSend だけ アプリケーション フォルダ）。消すときは ~/.3d-anime と ~/.claude/skills/3d-anime を消す
set -uo pipefail
main() {
REPO="${ANIME_SKILL_REPO:-hiratahokuto/blender-3d-anime-skill}"; BRANCH="${ANIME_SKILL_BRANCH:-main}"
BL_SERIES=5.3; BL_VER=5.3.1                      # 動作を確かめた Blender
ROOT="$HOME/.3d-anime"; LOG="$ROOT/setup.log"; N=10
TT_VER=0.17.0                                     # 動作を確かめた tectonic（数式を組む LaTeX）
LS_VER=1.19.1; LS_SHA=92e70bef9a521623de8e2575fe2f2092e72e72fa7c5482b8b4db3ce6a6649b8c   # LocalSend（スマホの写真・動画を PC に送る）の Mac 版
KIT="${ANIME_KIT:-}"                              # 研究室の配布キットから動かしたときの、キットの場所（スキルと 3D 部品が入っている）
[ -n "$KIT" ] && [ -z "${ANIME_SKILL_SRC:-}" ] && ANIME_SKILL_SRC="$KIT/skills/3d-anime"
mkdir -p "$ROOT/bin"; : > "$LOG"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
say()  { printf '%s\n' "$*"; }
step() { printf '\n[%s/%s] %s\n' "$1" "$N" "$2"; }
ok()   { printf '   ✓ %s\n' "$*"; }
die()  { printf '\n   ✗ %s\n     くわしい記録: %s\n     この画面を写真に撮って、作った人に見せてください。\n' "$*" "$LOG"; exit 1; }

OS="$(uname -s)"; ARCH="$(uname -m)"
say "=============================================="
say "  3D アニメ制作の環境を用意します（5〜15 分）"
say "=============================================="
[ "$OS" = Darwin ] || [ "$OS" = Linux ] || die "この OS には対応していません（${OS}）"
if [ "$OS" = Darwin ] && [ "$ARCH" != arm64 ]; then die "Intel の Mac では、いまの Blender が動きません（M1 以降の Mac か Windows を使ってください）"; fi
FREE_GB=$(( $(df -Pk "$HOME" | awk 'NR==2{print $4}') / 1024 / 1024 ))
[ "$FREE_GB" -ge 5 ] || die "空き容量が足りません（あと ${FREE_GB} GB。5 GB 以上あけてください）"

step 1 "Blender（3D ソフト）"
BL=""
for c in "${BLENDER:-}" "$(command -v blender 2>/dev/null)" /Applications/Blender.app/Contents/MacOS/Blender "$HOME/Applications/Blender.app/Contents/MacOS/Blender" "$ROOT/blender/blender"; do
  [ -n "$c" ] && [ -x "$c" ] && { BL="$c"; break; }
done
[ -n "${ANIME_TEST_FORCE:-}" ] && BL=""
if [ -n "$BL" ]; then
  V="$("$BL" --version 2>>"$LOG" | awk '/^Blender/{print $2; exit}')"; ok "入っています（${V}）"
  case "$V" in [0-4].*) say "   ! 古い版です。うまく動かないときは https://www.blender.org/download/ から新しくしてください";; esac
else
  if [ "$OS" = Darwin ]; then F="blender-$BL_VER-macos-arm64.dmg"; else F="blender-$BL_VER-linux-x64.tar.xz"; fi
  U="https://download.blender.org/release/Blender$BL_SERIES"
  say "   公式サイトから取ってきます（数百 MB）"
  curl -fL --retry 3 --progress-bar -o "$TMP/$F" "$U/$F" || die "Blender を取ってこられませんでした（ネットの接続を確かめてください）"
  WANT="$(curl -fsSL --retry 3 "$U/blender-$BL_VER.sha256" | awk -v f="$F" '$2==f{print $1}')"
  if command -v shasum >/dev/null; then GOT="$(shasum -a 256 "$TMP/$F" | awk '{print $1}')"; else GOT="$(sha256sum "$TMP/$F" | awk '{print $1}')"; fi
  [ -n "$WANT" ] && [ "$WANT" = "$GOT" ] || die "Blender のファイルが壊れています。もう一度実行してください"
  if [ "$OS" = Darwin ]; then
    DST=/Applications; { [ -w "$DST" ] && [ -z "${ANIME_TEST_FORCE:-}" ]; } || { DST="$HOME/Applications"; mkdir -p "$DST"; }
    MNT="$TMP/mnt"; mkdir -p "$MNT"
    hdiutil attach "$TMP/$F" -nobrowse -readonly -mountpoint "$MNT" >>"$LOG" 2>&1 || die "Blender のファイルを開けませんでした"
    ditto "$MNT/Blender.app" "$DST/Blender.app" >>"$LOG" 2>&1; R=$?
    hdiutil detach "$MNT" >>"$LOG" 2>&1
    [ $R -eq 0 ] || die "Blender を $DST に入れられませんでした"
    BL="$DST/Blender.app/Contents/MacOS/Blender"
  else
    mkdir -p "$ROOT/blender" && tar -xJf "$TMP/$F" -C "$ROOT/blender" --strip-components=1 || die "Blender を開けませんでした"
    BL="$ROOT/blender/blender"
  fi
  ok "入れました（${BL_VER}）"
fi

step 2 "Python（専用の場所に。今ある Python には触りません）"
UV="$(command -v uv 2>/dev/null || true)"; [ -x "$ROOT/bin/uv" ] && UV="$ROOT/bin/uv"
if [ -z "$UV" ]; then
  curl -fsSL --retry 3 https://astral.sh/uv/install.sh -o "$TMP/uv.sh" && env UV_INSTALL_DIR="$ROOT/bin" UV_NO_MODIFY_PATH=1 sh "$TMP/uv.sh" >>"$LOG" 2>&1 || die "uv（Python を入れる道具）を入れられませんでした"
  UV="$ROOT/bin/uv"
fi
PY="$ROOT/venv/bin/python"
if [ -x "$PY" ] && "$PY" -c '' 2>/dev/null; then ok "入っています（$("$PY" -V 2>&1)）"
else "$UV" venv --python 3.13 "$ROOT/venv" >>"$LOG" 2>&1 || die "Python を入れられませんでした"; ok "入れました（$("$PY" -V 2>&1)）"; fi

step 3 "Python の部品（計算・図・画像）"
"$UV" pip install --python "$PY" numpy pillow matplotlib scipy pymupdf >>"$LOG" 2>&1 || die "Python の部品を入れられませんでした"
ok "numpy・pillow・matplotlib・scipy・pymupdf"
if "$UV" pip install --python "$PY" cascadio >>"$LOG" 2>&1; then ok "cascadio（メーカーの 3D 図面を読む）"
else say "   ! cascadio はこの PC では入りませんでした（メーカーの 3D 図面を使わなければ要りません）"; fi

step 4 "FFmpeg（動画にする道具）"
FF="$(command -v ffmpeg 2>/dev/null || true)"; FP="$(command -v ffprobe 2>/dev/null || true)"
for d in /opt/homebrew/bin /usr/local/bin "$ROOT/bin"; do [ -z "$FF" ] && [ -x "$d/ffmpeg" ] && FF="$d/ffmpeg"; [ -z "$FP" ] && [ -x "$d/ffprobe" ] && FP="$d/ffprobe"; done
if [ -n "$FF" ] && [ -n "$FP" ] && [ -z "${ANIME_TEST_FORCE:-}" ]; then ok "入っています"
else
  "$UV" pip install --python "$PY" static-ffmpeg >>"$LOG" 2>&1 || die "FFmpeg を入れられませんでした"
  OUT="$("$PY" -c 'from static_ffmpeg import run; print("\n".join(run.get_or_fetch_platform_executables_else_raise()))' 2>>"$LOG" | tail -2)" || die "FFmpeg を取ってこられませんでした"
  ln -sf "$(printf '%s\n' "$OUT" | sed -n 1p)" "$ROOT/bin/ffmpeg"; ln -sf "$(printf '%s\n' "$OUT" | sed -n 2p)" "$ROOT/bin/ffprobe"
  FF="$ROOT/bin/ffmpeg"; FP="$ROOT/bin/ffprobe"
  "$FF" -version >>"$LOG" 2>&1 || die "FFmpeg が動きませんでした"; ok "入れました"
fi

step 5 "tectonic（動画に貼る数式を LaTeX で組む）"
TT="$(command -v tectonic 2>/dev/null || true)"; [ -x "$ROOT/bin/tectonic" ] && TT="$ROOT/bin/tectonic"
[ -n "${ANIME_TEST_FORCE:-}" ] && TT=""
if [ -n "$TT" ]; then ok "入っています（$("$TT" --version 2>>"$LOG" | head -1)）"
else
  if [ "$OS" = Darwin ]; then F="tectonic-$TT_VER-aarch64-apple-darwin.tar.gz"; WANT=a3f1cac7c5678f01661a92212f58480ae3b0634115d880dbc59e2953ded45667
  else F="tectonic-$TT_VER-x86_64-unknown-linux-musl.tar.gz"; WANT=8533d07f9ccbd7a65824b9e0459041bca34af1eb33daba48f59215593753a3b7; fi
  curl -fL --retry 3 -s -o "$TMP/$F" "https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40$TT_VER/$F" || die "tectonic を取ってこられませんでした（ネットの接続を確かめてください）"
  if command -v shasum >/dev/null; then GOT="$(shasum -a 256 "$TMP/$F" | awk '{print $1}')"; else GOT="$(sha256sum "$TMP/$F" | awk '{print $1}')"; fi
  [ "$WANT" = "$GOT" ] || die "tectonic のファイルが壊れています。もう一度実行してください"
  tar -xzf "$TMP/$F" -C "$ROOT/bin" tectonic >>"$LOG" 2>&1 || die "tectonic を開けませんでした"
  chmod +x "$ROOT/bin/tectonic"; xattr -d com.apple.quarantine "$ROOT/bin/tectonic" 2>/dev/null; TT="$ROOT/bin/tectonic"
  ok "入れました（$TT_VER）"
fi
say "   TeX の部品を用意しています（初回だけ 1 分ほど）"
mkdir -p "$TMP/tt"; printf '%s\n' '\documentclass{standalone}\usepackage{amsmath,amssymb,bm,xcolor}' '\begin{document}$\displaystyle \sum_k c_k|k\rangle$\end{document}' > "$TMP/tt/eq.tex"
( cd "$TMP/tt" && "$TT" --chatter minimal eq.tex ) >>"$LOG" 2>&1 && [ -f "$TMP/tt/eq.pdf" ] || die "tectonic で数式を組めませんでした（ネットの接続を確かめてください）"
ok "数式を組めました"

step 6 "3D アニメのノウハウ（AI エージェント用のスキル）"
if [ -n "${ANIME_SKILL_SRC:-}" ]; then SRC="$ANIME_SKILL_SRC"
else
  curl -fsSL --retry 3 "https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz" | tar -xz -C "$TMP" || die "スキルを取ってこられませんでした"
  SRC="$(ls -d "$TMP"/*/skills/3d-anime | head -1)"
fi
[ -f "$SRC/SKILL.md" ] || die "スキルの中身が見つかりません"
put() {                                          # 前の物は消さずに ~/.3d-anime/backup/ へよける
  mkdir -p "$(dirname "$1")"
  [ -e "$1" ] && { mkdir -p "$ROOT/backup"; mv "$1" "$ROOT/backup/3d-anime-$(date +%Y%m%d-%H%M%S)-$2"; }
  cp -R "$SRC" "$1" && ok "$3"
}
put "$HOME/.claude/skills/3d-anime" claude "Claude Code 用"
[ -d "$HOME/.gemini" ] && put "$HOME/.gemini/config/skills/3d-anime" gemini "Antigravity 用"
"$PY" - "$ROOT/env.json" "$BL" "$PY" "$FF" "$FP" "$TT" <<'PYEOF' || die "設定を書けませんでした"
import json, sys
json.dump(dict(zip(('blender', 'python', 'ffmpeg', 'ffprobe', 'tectonic'), sys.argv[2:])), open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
PYEOF

step 7 "標準の文字（メイリオの太字）"
MEI="$("$PY" -c 'import sys; sys.path.insert(0, sys.argv[1]); from _env import find_meiryo; print(find_meiryo() or "")' "$HOME/.claude/skills/3d-anime/scripts/tools" 2>>"$LOG")"
if [ -n "$MEI" ]; then ok "見つけました（グラフ・字幕・3D の文字に使います）"
else
  say "   ! この PC にメイリオがありません。代わりの太字で動きます"
  say "     Word か PowerPoint（大学の Microsoft 365 など）を入れると、次から自動でメイリオになります"
fi

step 8 "3D 部品"
if [ -n "$KIT" ] && [ -d "$KIT/parts" ]; then
  "$PY" "$HOME/.claude/skills/3d-anime/scripts/parts.py" install "$KIT/parts" >>"$LOG" 2>&1 || die "3D 部品を入れられませんでした"
  ok "$("$PY" "$HOME/.claude/skills/3d-anime/scripts/parts.py" list 2>>"$LOG" | tail -1 | tr -d ' ')（レンズから測定器まで。自分で足した部品はそのまま）"
else say "   基本の形（レンズ・ミラーなど 16 種）だけ入りました。研究室の部品は、研究室の配布キットに入っています"; fi

step 9 "LocalSend（スマホの写真や動画を PC に送る）"
LSAPP=""                                          # 無くてもアニメは作れるので、入らなくても止めない
for c in /Applications/LocalSend.app "$HOME/Applications/LocalSend.app"; do [ -d "$c" ] && { LSAPP="$c"; break; }; done
[ -n "${ANIME_TEST_FORCE:-}" ] && LSAPP=""
if [ -n "$LSAPP" ]; then ok "入っています"
elif [ "$OS" != Darwin ]; then say "   この OS では自動で入れません。使うときは https://localsend.org/ から入れてください"
else
  F="LocalSend-$LS_VER.dmg"; MNT="$TMP/mnt_ls"; mkdir -p "$MNT"
  DST=/Applications; { [ -w "$DST" ] && [ -z "${ANIME_TEST_FORCE:-}" ]; } || { DST="$HOME/Applications"; mkdir -p "$DST"; }
  if curl -fsL --retry 3 -o "$TMP/$F" "https://github.com/localsend/localsend/releases/download/v$LS_VER/$F" \
    && [ "$(shasum -a 256 "$TMP/$F" | awk '{print $1}')" = "$LS_SHA" ] \
    && hdiutil attach "$TMP/$F" -nobrowse -readonly -mountpoint "$MNT" >>"$LOG" 2>&1; then
    ditto "$MNT/LocalSend.app" "$DST/LocalSend.app" >>"$LOG" 2>&1 && LSAPP="$DST/LocalSend.app"
    hdiutil detach "$MNT" >>"$LOG" 2>&1
  fi
  if [ -n "$LSAPP" ]; then ok "入れました（$LS_VER）"
  else say "   ! LocalSend は入りませんでした。3D アニメづくりには影響しません（あとで https://localsend.org/ から入れられます）"; fi
fi
[ -n "$LSAPP" ] && say "   スマホにも LocalSend を入れて、PC と同じ Wi-Fi につなぐと使えます"

step 10 "試しに 1 枚描く"
T="$HOME/.claude/skills/3d-anime/template"; mkdir -p "$ROOT/test"; rm -f "$ROOT"/test/*.png
"$BL" -b -P "$T/demo_optics.py" -- "$ROOT/test" eevee frames=24:25 </dev/null >>"$LOG" 2>&1
IMG="$(ls "$ROOT"/test/*.png 2>/dev/null | head -1)"
[ -n "$IMG" ] || die "Blender で絵を描けませんでした"
ok "描けました: $IMG"
[ "$OS" = Darwin ] && [ -z "${ANIME_NO_OPEN:-}" ] && open "$IMG"

say ""; say "=============================================="; say "  All Complete"; say "=============================================="
if command -v claude >/dev/null 2>&1 || [ -x "$HOME/.local/bin/claude" ] || command -v agy >/dev/null 2>&1 || [ -x "$HOME/.local/bin/agy" ]; then
  say "  AI エージェント（Claude Code など）を開き直して、こう頼んでください:"
else
  say "  あと 1 つ: AI エージェントがまだ入っていません（アカウントが要るので、自分で入れてください）"
  say "    Claude Code: https://code.claude.com/docs/ja/setup"
  say "  入れたら、こう頼んでください:"
fi
say "    「3d-anime スキルで、干渉計の 3D アニメの下書きを作って」"; say ""
}
main "$@"
