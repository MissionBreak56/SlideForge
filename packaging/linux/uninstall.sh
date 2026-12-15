#!/usr/bin/env bash
# Remove o SlideForge instalado por install.sh. Seus projetos e o modelo baixado NÃO são apagados.
set -euo pipefail
PREFIX="${SLIDEFORGE_PREFIX:-$HOME/.local/opt/SlideForge}"
rm -rf "$PREFIX"
rm -f "$HOME/.local/bin/slideforge" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/slideforge.desktop"
echo "SlideForge removido."
echo "Dados mantidos: ~/.slideforge (projetos/configurações) e ~/.local/share/slideforge (modelo)."
echo "Para apagar tudo: rm -rf ~/.slideforge ~/.local/share/slideforge"
