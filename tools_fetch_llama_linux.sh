#!/usr/bin/env bash
# Baixa o runtime llama.cpp (Vulkan, Linux x64) para runtime/llama.
# Uso: ./tools_fetch_llama_linux.sh [tag]    ex.: ./tools_fetch_llama_linux.sh b13304
set -euo pipefail
cd "$(dirname "$0")"

TAG="${1:-}"
if [ -z "$TAG" ]; then
  # Pega a build mais recente que já tenha arquivos publicados.
  for t in $(curl -fsSL https://github.com/ggml-org/llama.cpp/releases.atom | grep -o '<title>b[0-9]*' | sed 's/<title>//' | head -15); do
    if curl -fsSL "https://github.com/ggml-org/llama.cpp/releases/expanded_assets/$t" | grep -q "bin-ubuntu-vulkan-x64.tar.gz"; then
      TAG="$t"; break
    fi
  done
fi
[ -n "$TAG" ] || { echo "Nao foi possivel descobrir a tag do llama.cpp. Informe uma: $0 b13304" >&2; exit 1; }

URL="https://github.com/ggml-org/llama.cpp/releases/download/$TAG/llama-$TAG-bin-ubuntu-vulkan-x64.tar.gz"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
echo "Baixando $URL"
curl -fL --progress-bar -o "$TMP/llama.tar.gz" "$URL"
tar -xzf "$TMP/llama.tar.gz" -C "$TMP"
SRC="$(find "$TMP" -name llama-server -type f -print -quit | xargs -r dirname)"
[ -n "$SRC" ] || { echo "llama-server nao encontrado no pacote." >&2; exit 1; }

rm -rf runtime/llama.new && mkdir -p runtime/llama.new
cp -a "$SRC/llama-server" runtime/llama.new/
cp -a "$SRC"/lib*.so* runtime/llama.new/
chmod +x runtime/llama.new/llama-server
[ -f runtime/llama/README.md ] && cp runtime/llama/README.md runtime/llama.new/
rm -rf runtime/llama && mv runtime/llama.new runtime/llama
echo "$TAG" > runtime/llama/VERSION
echo "Runtime pronto em runtime/llama ($TAG)."
