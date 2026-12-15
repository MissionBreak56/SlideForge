## SlideForge 2.3.0

Primeira versão para **Linux** (x86_64), mantendo o Windows.

### Linux
- Pacote portátil `SlideForge-v2.3.0-linux-x64.tar.gz` (modo onedir, glibc 2.35+ quando compilado pelo workflow no Ubuntu 22.04) com `install.sh`/`uninstall.sh`, atalho no menu e ícone.
- IA local com o runtime llama.cpp Linux (Vulkan para GPU, CPU como padrão); bibliotecas `.so` resolvidas automaticamente.
- Dados em `~/.slideforge` (projetos/configurações) e `~/.local/share/slideforge` (modelo e log).
- Detecção/encerramento de servidores `llama-server` órfãos via `/proc` e sinais POSIX.
- Chave de API no chaveiro do sistema (Secret Service/KWallet) quando disponível.
- Fonte da interface escolhida entre as instaladas (Segoe UI, Ubuntu, Noto Sans, Cantarell, DejaVu Sans).
- Scripts: `BUILD_LINUX.sh`, `run_slideforge.sh` (a partir do código) e `tools_fetch_llama_linux.sh`.
- CI e release no GitHub Actions agora também testam e empacotam no Ubuntu.

Veja as mudanças da 2.2.0 em CHANGELOG.md.
