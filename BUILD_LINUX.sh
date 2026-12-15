#!/usr/bin/env bash
# Gera dist/SlideForge e o pacote SlideForge-vX.Y.Z-linux-x64.tar.gz.
set -euo pipefail
cd "$(dirname "$0")"

VERSION="$(python3 -c 'from version import __version__; print(__version__)')"
[ -x runtime/llama/llama-server ] || ./tools_fetch_llama_linux.sh

if [ ! -x .venv-linux/bin/python ]; then
  python3 -m venv .venv-linux
fi
.venv-linux/bin/pip install -q -r requirements.lock -r requirements-dev.txt

.venv-linux/bin/python -m PyInstaller --noconfirm --clean SlideForge.spec

OUT="dist/SlideForge"
cp packaging/linux/install.sh packaging/linux/uninstall.sh packaging/linux/LEIA-ME.txt packaging/linux/slideforge.png "$OUT/"
# Informa no LEIA-ME a versão mínima de glibc que este pacote realmente exige.
MIN_GLIBC="$(find "$OUT" -type f \( -name 'SlideForge' -o -name '*.so*' \) -exec objdump -T {} + 2>/dev/null \
  | grep -o 'GLIBC_[0-9.]*' | sed 's/GLIBC_//' | sort -V -u | tail -1 || true)"
[ -n "$MIN_GLIBC" ] || MIN_GLIBC="$(ldd --version | head -1 | grep -o '[0-9.]*$')"
sed -i "s/@GLIBC@/$MIN_GLIBC/g" "$OUT/LEIA-ME.txt"

chmod +x "$OUT/SlideForge" "$OUT/install.sh" "$OUT/uninstall.sh" "$OUT/_internal/runtime/llama/llama-server"

ARCHIVE="dist/SlideForge-v${VERSION}-linux-x64.tar.gz"
tar -C dist -czf "$ARCHIVE" SlideForge
echo
echo "BUILD CONCLUIDO: $ARCHIVE"
