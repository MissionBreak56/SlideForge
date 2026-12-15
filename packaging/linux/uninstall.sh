#!/usr/bin/env bash
# Remove o SlideForge instalado por install.sh. Seus projetos e o modelo baixado NÃO são apagados.
set -euo pipefail
PREFIX="${SLIDEFORGE_PREFIX:-$HOME/.local/opt/SlideForge}"
PREFIX="$(realpath -m "$PREFIX")"
HOME_REAL="$(realpath -m "$HOME")"
[ "$PREFIX" != "/" ] && [ "$PREFIX" != "$HOME_REAL" ] || { echo "Unsafe removal destination: $PREFIX" >&2; exit 1; }
if [ -e "$PREFIX" ] && [ ! -x "$PREFIX/SlideForge" ]; then
  echo "Refusing to remove a directory that does not look like a SlideForge installation: $PREFIX" >&2
  exit 1
fi
rm -rf "$PREFIX"
rm -f "$HOME/.local/bin/slideforge" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/slideforge.desktop"
echo "SlideForge removido."
echo "Dados mantidos: ~/.slideforge (projetos/configurações) e ~/.local/share/slideforge (modelo)."
echo "Para apagar tudo: rm -rf ~/.slideforge ~/.local/share/slideforge"
