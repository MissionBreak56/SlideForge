#!/usr/bin/env bash
# Instala o SlideForge para o usuário atual (sem sudo):
#   ~/.local/opt/SlideForge, atalho no menu de aplicativos e comando "slideforge".
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PREFIX="${SLIDEFORGE_PREFIX:-$HOME/.local/opt/SlideForge}"
PREFIX="$(realpath -m "$PREFIX")"
HOME_REAL="$(realpath -m "$HOME")"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

[ -x "$HERE/SlideForge" ] || { echo "Execute este script de dentro da pasta SlideForge extraída." >&2; exit 1; }

[ "$PREFIX" != "/" ] && [ "$PREFIX" != "$HOME_REAL" ] || { echo "Unsafe install destination: $PREFIX" >&2; exit 1; }
if [ -e "$PREFIX" ] && [ ! -x "$PREFIX/SlideForge" ]; then
  echo "Refusing to replace a directory that does not look like a SlideForge installation: $PREFIX" >&2
  exit 1
fi
mkdir -p "$BIN_DIR" "$APPS_DIR"
if [ "$HERE" != "$PREFIX" ]; then
  rm -rf "$PREFIX"
  mkdir -p "$PREFIX"
  cp -a "$HERE/." "$PREFIX/"
fi
chmod +x "$PREFIX/SlideForge" "$PREFIX/_internal/runtime/llama/llama-server" 2>/dev/null || true

ln -sf "$PREFIX/SlideForge" "$BIN_DIR/slideforge"

cat > "$APPS_DIR/slideforge.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=SlideForge
Comment=Gerador de apresentações com IA local
Exec=$PREFIX/SlideForge
Icon=$PREFIX/slideforge.png
Terminal=false
Categories=Office;Presentation;
StartupWMClass=SlideForge
DESK
chmod +x "$APPS_DIR/slideforge.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true

echo "SlideForge instalado em $PREFIX"
echo "Abra pelo menu de aplicativos ou execute: slideforge  (garanta que $BIN_DIR esteja no PATH)"
