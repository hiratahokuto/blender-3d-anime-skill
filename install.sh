#!/usr/bin/env bash
# 1-line installer for 3d-anime skill (Claude Code & Google Antigravity)
set -euo pipefail

REPO="${ANIME_SKILL_REPO:-hiratahokuto/blender-3d-anime-skill}"
BRANCH="${ANIME_SKILL_BRANCH:-main}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

echo ">>> Downloading 3d-anime skill from github.com/${REPO} ..."
if command -v git >/dev/null 2>&1; then
  git clone --depth 1 --branch "$BRANCH" "https://github.com/${REPO}.git" "$TMP_DIR/repo" >/dev/null 2>&1
else
  curl -fsSL "https://github.com/${REPO}/archive/refs/heads/${BRANCH}.tar.gz" | tar -xz -C "$TMP_DIR"
  mv "$TMP_DIR"/*-"$BRANCH" "$TMP_DIR/repo"
fi

SRC="$TMP_DIR/repo/skills/3d-anime"

# 1. Claude Code (~/.claude/skills/3d-anime)
mkdir -p "$HOME/.claude/skills"
rm -rf "$HOME/.claude/skills/3d-anime"
cp -R "$SRC" "$HOME/.claude/skills/3d-anime"
echo "  [OK] Installed to Claude Code: ~/.claude/skills/3d-anime"

# 2. Google Antigravity (~/.gemini/config/skills/3d-anime, if ~/.gemini exists)
if [ -d "$HOME/.gemini" ]; then
  mkdir -p "$HOME/.gemini/config/skills"
  rm -rf "$HOME/.gemini/config/skills/3d-anime"
  cp -R "$SRC" "$HOME/.gemini/config/skills/3d-anime"
  echo "  [OK] Installed to Antigravity: ~/.gemini/config/skills/3d-anime"
fi

echo ""
echo ">>> Checking local tools (optional check):"
for cmd in blender python3 ffmpeg; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "  [OK] $cmd found"
  elif [ "$cmd" = "blender" ] && [ -x "/Applications/Blender.app/Contents/MacOS/Blender" ]; then
    echo "  [OK] Blender.app found (/Applications/Blender.app)"
  else
    echo "  [!] $cmd not found in PATH (install before rendering)"
  fi
done

echo ""
echo "Done! Restart your AI agent and ask: '3d-anime スキルで光学系のテストアニメを1本作って'"
