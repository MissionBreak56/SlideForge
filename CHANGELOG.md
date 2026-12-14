## SlideForge 2.2.0

Release de robustez, segurança e organização do código.

### Correções
- O encerramento de servidores `llama-server` órfãos não depende mais da pasta `Downloads\SlideForge`; vale para qualquer local de instalação.
- `list_gpu_devices` juntava linhas com `\n` literal e podia esconder uma GPU Vulkan.
- O aviso ao ativar a GPU mostrava `\n\n` literal no texto.
- O indicador de backend (CPU/GPU/camadas) agora usa o estado estruturado do servidor, e não texto de progresso.
- Constante única `GPU_MAX_LAYERS` no lugar do `28` repetido.

### Segurança
- Verificação de SHA-256 dos arquivos do modelo (hash publicado pelo Hugging Face); arquivo corrompido é removido.
- A chave de API fica no Cofre de Credenciais do Windows (keyring), com migração automática da chave antiga em texto puro.
- Texto vindo da web é tratado como dado não confiável no prompt (mitiga injeção de prompt).
- Leitura de páginas só para endereços http(s) públicos, inclusive após redirecionamentos (bloqueia localhost/rede privada).

### Novidades
- Botão **Cancelar** durante a geração (slides já concluídos são preservados em arquivo de recuperação).
- Contexto do llama.cpp configurável, modelo `.gguf` próprio opcional e pesquisa via SearXNG opcional (Configurações).
- Rotação do log do `llama-server` (5 MB).

### Organização
- `main.py` dividido em `themes`, `storage`, `generation`, `pptx_export` e `textutils` (a interface continua em `main.py`).
- Testes migrados para `pytest` (`tests/`), mais testes novos; CI no GitHub Actions; `ruff`.
- Build único via `SlideForge.spec` (saída em `dist\SlideForge`); `requirements.lock`; licença MIT.
