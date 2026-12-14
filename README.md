# SlideForge

Aplicativo Windows para criar apresentações PowerPoint editáveis com IA local integrada e pesquisa na web.

## Recursos
- Geração estruturada de 3 a 24 slides de conteúdo, com notas do apresentador.
- Dez temas visuais para PowerPoint.
- Três níveis de profundidade: Equilibrado, Detalhado e Aprofundado.
- Pesquisa na internet com links de referência.
- Editor de apresentações, biblioteca local e exportação PPTX.
- Interface clara/escura, com interruptor em Configurações.
- Inferência local por CPU ou GPU Vulkan via llama.cpp.
- Offload GPU configurável de 1 a 28 camadas, com verificação dos argumentos reais do servidor.
- Minimização para a bandeja do Windows.
- Botão Cancelar na geração, contexto configurável, modelo GGUF próprio e pesquisa via SearXNG (opcionais).
- Chave de API guardada no Cofre de Credenciais do Windows.
- Recuperação de títulos e focos repetidos entre blocos do roteiro.
- Normalização de respostas em que o modelo retorna um único slide como objeto JSON.

## Inicialização otimizada
A distribuição é compilada em modo onedir. O executável abre diretamente, sem extrair todo o pacote a cada inicialização, como acontece no modo onefile.

O inventário de dispositivos Vulkan é feito em segundo plano somente quando Configurações é aberta. As bibliotecas OpenAI e PowerPoint são carregadas apenas quando a geração ou exportação é solicitada.

Abra com ABRIR_SLIDEFORGE.bat ou execute dist\SlideForge\SlideForge.exe. Mantenha toda a pasta dist\SlideForge; o EXE depende dos arquivos ao lado dele.

## Requisitos de desenvolvimento
- Windows 10/11 x64.
- Python 3.11.
- Runtime llama.cpp para Windows, com suporte Vulkan para aceleração GPU.
- Modelo Qwen2.5-7B-Instruct GGUF Q4_K_M. O aplicativo baixa o modelo para %LOCALAPPDATA%\SlideForge\models.

## Desenvolvimento
1. Crie um ambiente virtual: py -3.11 -m venv .venv.
2. Ative: .venv\Scripts\activate.
3. Instale: pip install -r requirements-dev.txt (ou requirements.lock para versões fixadas).
4. Coloque o runtime em runtime\llama\, incluindo llama-server.exe e suas DLLs.
5. Execute: python main.py.

Para gerar a distribuição otimizada, execute BUILD_EXE.bat.

## Testes
Execute `python -m pytest` (os testes de interface rodam em modo offscreen) e `ruff check .`.

- Os cenários ficam em `tests/scripts/check_*.py` e são executados pelo `tests/test_scripts.py`.
- Os testes que acessam a internet (`check_websearch.py`, `check_search_provider.py`) só rodam com `python -m pytest --network`.
- Os testes simulados não substituem uma geração completa com o modelo real.

## Release
Envie uma tag `vX.Y.Z` (`git tag v2.2.0 && git push origin v2.2.0`): o workflow `.github/workflows/release.yml` roda os testes, baixa o runtime llama.cpp (Vulkan), compila com PyInstaller e publica o ZIP na página de Releases.

## Licença
MIT (veja `LICENSE`).

## Runtime e dados
O runtime llama.cpp e os binários compilados não são versionados. O modelo GGUF e os projetos dos usuários ficam em %LOCALAPPDATA%\SlideForge e não devem ser removidos durante a limpeza desta pasta.
