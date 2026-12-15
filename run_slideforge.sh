#!/usr/bin/env bash
# Executa o SlideForge a partir do código-fonte (cria .venv-linux na primeira vez).
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv-linux/bin/python ]; then
  python3 -m venv .venv-linux
  .venv-linux/bin/pip install -r requirements.txt
fi
[ -x runtime/llama/llama-server ] || ./tools_fetch_llama_linux.sh
exec .venv-linux/bin/python main.py "$@"
