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
- Recuperação de títulos e focos repetidos entre blocos do roteiro.
- Normalização de respostas em que o modelo retorna um único slide como objeto JSON.

## Inicialização otimizada
A distribuição é compilada em modo onedir. O executável abre diretamente, sem extrair todo o pacote a cada inicialização, como acontece no modo onefile.

O inventário de dispositivos Vulkan é feito em segundo plano somente quando Configurações é aberta. As bibliotecas OpenAI e PowerPoint são carregadas apenas quando a geração ou exportação é solicitada.

Abra com ABRIR_SLIDEFORGE.bat ou execute dist_offloadfix\SlideForge\SlideForge.exe. Mantenha toda a pasta dist_offloadfix\SlideForge; o EXE depende dos arquivos ao lado dele.

## Requisitos de desenvolvimento
- Windows 10/11 x64.
- Python 3.11.
- Runtime llama.cpp para Windows, com suporte Vulkan para aceleração GPU.
- Modelo Qwen2.5-7B-Instruct GGUF Q4_K_M. O aplicativo baixa o modelo para %LOCALAPPDATA%\SlideForge\models.

## Desenvolvimento
1. Crie um ambiente virtual: py -3.11 -m venv .venv.
2. Ative: .venv\Scripts\activate.
3. Instale: pip install -r requirements.txt.
4. Coloque o runtime em runtime\llama\, incluindo llama-server.exe e suas DLLs.
5. Execute: python main.py.

Para gerar a distribuição otimizada, execute BUILD_EXE.bat.

## Testes
- python test_startup.py: confirma inicialização sem varredura Vulkan e imports pesados adiados.
- python test_long_generation.py: valida a geração simulada de 24 slides, respostas vazias e recuperação de tentativas.
- python test_outline_fallback.py: verifica a reconstrução slide por slide quando um bloco do roteiro retorna vazio.
- python test_outline_cross_chunk_duplicates.py: verifica a recuperação de títulos/focos repetidos entre blocos do roteiro.
- python test_single_slide_object_normalization.py: valida respostas do modelo que retornam um objeto em vez de uma lista de um elemento.
- python test_local_ai_offload.py: valida a correspondência entre o offload solicitado e os argumentos reais do servidor.
- python test_generation_recovery.py: verifica preservação de slides quando a geração é interrompida.
- python test_search_fallback.py: confirma que a indisponibilidade da pesquisa web não bloqueia a IA.
- python test_project_io.py: valida leitura, gravação atômica e limpeza de rascunhos.
- python test_pptx_layouts.py: verifica exportação e distribuição visual dos layouts.
- python test_search_provider.py e python test_websearch.py: verificam pesquisa web real.
- python test_tray_status.py: verifica indicador, temas e bandeja.
- Os testes simulados não substituem uma geração completa com o modelo real.

## Runtime e dados
O runtime llama.cpp e os binários compilados não são versionados. O modelo GGUF e os projetos dos usuários ficam em %LOCALAPPDATA%\SlideForge e não devem ser removidos durante a limpeza desta pasta.
