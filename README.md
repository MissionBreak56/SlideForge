# SlideForge

Aplicativo Windows para criar apresentações PowerPoint editáveis com IA local integrada, pesquisa na web e edição dos slides.

## Recursos
- Geração estruturada de 3 a 24 slides de conteúdo, com notas do apresentador.
- Três níveis de profundidade: Equilibrado, Detalhado e Aprofundado.
- Pesquisa na internet com links de referência.
- Editor de apresentações, biblioteca local e exportação PPTX.
- Interface clara/escura, com interruptor em Configurações.
- Inferência local por CPU ou GPU Vulkan via llama.cpp.

## Requisitos
- Windows 10/11 x64.
- Python 3.11.
- Runtime llama.cpp para Windows, com suporte Vulkan para aceleração GPU.
- Modelo Qwen2.5-7B-Instruct GGUF Q4_K_M. O aplicativo baixa o modelo automaticamente para `%LOCALAPPDATA%\SlideForge\models`.

## Desenvolvimento
1. Crie um ambiente virtual: `py -3.11 -m venv .venv`.
2. Ative: `.venv\Scripts\activate`.
3. Instale: `pip install -r requirements.txt`.
4. Disponibilize o runtime em `runtime\llama\`, incluindo `llama-server.exe` e suas DLLs.
5. Execute: `python main.py`.

Para compilar o executável, execute `BUILD_EXE.bat`.

## Runtime e binários
O runtime llama.cpp e os artefatos compilados não são versionados neste repositório. Coloque a distribuição Windows do llama.cpp em `runtime\llama\`. Para usar GPU, a distribuição precisa incluir o backend Vulkan. O modelo GGUF é baixado na primeira inicialização e não deve ser incluído no Git.

## Testes
- `python test_long_generation.py`: valida o fluxo de geração de 24 slides com respostas simuladas.
- `python test_search_provider.py` e `python test_websearch.py`: testes dos provedores de pesquisa.
- Os testes simulados não substituem uma geração completa com o modelo real.

## Segurança e limitações
A detecção Vulkan não garante estabilidade nem memória suficiente. A aceleração GPU é experimental; em caso de travamento, selecione CPU. A validação automática verifica estrutura e extensão do conteúdo, mas não comprova a veracidade das afirmações. Confira dados importantes nas fontes originais.
