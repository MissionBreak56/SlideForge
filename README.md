# SlideForge

Aplicativo para Windows e Linux para criar apresentações PowerPoint editáveis com IA local integrada e pesquisa na web.

## Recursos
- Saída estruturada por JSON Schema para roteiro, conteúdo e gráficos, com detecção de suporte e fallback automático para provedores incompatíveis.
- Importação local de PDF, DOCX, PPTX, TXT e Markdown, com recuperação de trechos relevantes e citações por página, slide, parágrafo ou linhas.
- Geração estruturada de 3 a 24 slides em padrão editorial, com modelos declarativos que definem sequência narrativa e ordem visual.
- Sete composições visuais variáveis: imagens laterais, banner, três colunas, quatro cartões, foco textual e duas perspectivas.
- Imagens de licença aberta consultadas no Openverse, com atribuição e links de origem/licença no PowerPoint; o editor também aceita imagens locais validadas.
- Gráficos nativos editáveis de barras, linhas e pizza, com valores e fontes numéricas validados antes da exportação PPTX/PDF.
- Exportação PDF 16:9 com texto vetorial, imagens, gráficos vetoriais e páginas de referências com links.
- Dez temas visuais para PowerPoint.
- Seis modelos prontos: aula, relatório, apresentação executiva, resumo de estudo, linha do tempo e seminário acadêmico.
- Importação de modelos JSON personalizados, validados e sem execução de código externo.
- Três níveis de profundidade: Equilibrado, Detalhado e Aprofundado.
- Pesquisa na internet com links de referência.
- Editor estrutural de slides com edição individual de blocos, inclusão, exclusão, reordenação e duplicação de slides (até cinco blocos por slide).
- Biblioteca local e exportação PPTX/PDF com revisão automática antes da geração do arquivo.
- Revisão automática antes da exportação: idioma, repetições, explicações, conclusões, encaixe de texto, imagens e coerência entre slides.
- Interface clara/escura, com interruptor em Configurações.
- Inferência local por CPU ou GPU Vulkan via llama.cpp.
- Offload GPU configurável de acordo com o total de camadas lido dos metadados do modelo GGUF selecionado.
- Minimização para a bandeja do sistema.
- Botão Cancelar na geração, contexto configurável, modelo GGUF próprio e pesquisa via SearXNG (opcionais).
- Chave de API guardada no Cofre de Credenciais do Windows (ou no chaveiro do sistema, no Linux).
- Recuperação de títulos e focos repetidos entre blocos do roteiro.
- Normalização de respostas em que o modelo retorna um único slide como objeto JSON.

## Inicialização otimizada
A distribuição é compilada em modo onedir. O executável abre diretamente, sem extrair todo o pacote a cada inicialização, como acontece no modo onefile.

Modelos personalizados são guardados em `~/.slideforge/templates` (Windows: `%USERPROFILE%\.slideforge\templates`). Importe um JSON com um único objeto de modelo; o SlideForge valida identificadores, campos, etapas e layouts suportados antes de adicioná-lo. Cada projeto grava uma cópia das regras do modelo para preservar o comportamento ao reabrir ou regenerar slides.

Documentos são processados localmente, sem OCR. A importação aceita até 10 arquivos, com limite de 20 MB por arquivo, 60 MB no total, 250 páginas por PDF e limites de texto extraído. O modo PDF identifica páginas; PPTX identifica slides; TXT/Markdown identificam linhas; DOCX usa intervalos de parágrafos porque a paginação depende do editor. Somente os trechos selecionados entram no contexto da IA. Quando a geração usa um provedor Online, esses trechos são enviados ao provedor configurado.

O inventário de dispositivos Vulkan é feito em segundo plano somente quando Configurações é aberta. As bibliotecas OpenAI e PowerPoint são carregadas apenas quando a geração ou exportação é solicitada.

Abra com ABRIR_SLIDEFORGE.bat ou execute dist\SlideForge-2.13.0\SlideForge\SlideForge.exe. Mantenha toda a pasta dist\SlideForge-2.13.0\SlideForge; o EXE depende dos arquivos internos.

## Requisitos de desenvolvimento
- Windows 10/11 x64 ou Linux x86_64 (glibc 2.35+).
- Python 3.11.
- Runtime llama.cpp (Windows ou Linux), com suporte Vulkan para aceleração GPU.
- Modelo Qwen2.5-7B-Instruct GGUF Q4_K_M. O aplicativo baixa o modelo para %LOCALAPPDATA%\SlideForge\models.

## Uso via terminal e API local

O projeto também pode ser usado sem abrir a interface gráfica:

```powershell
python cli.py --help
python cli.py generate --topic "Energia solar" --audience "Ensino médio" --slides 8 --format both
python cli.py export --project "caminho/projeto.json" --format pdf
```

O comando `generate` usa as configurações locais do SlideForge, aceita documentos repetidos com `--document`, permite desativar a pesquisa com `--offline` e grava o projeto JSON na biblioteca local. `export` aceita `pptx`, `pdf` ou `both`.

### API HTTP local

Inicie o servidor com um token Bearer. O padrão é escutar somente em `127.0.0.1:8765`:

```powershell
$env:SLIDEFORGE_API_TOKEN = "seu-token-longo"
python cli.py serve
```

No Linux/macOS, defina a mesma variável com `export SLIDEFORGE_API_TOKEN="seu-token-longo"`. Se não houver token configurado, o comando gera um token aleatório e o exibe uma vez no terminal.

- `GET /v1/health`: estado e versão.
- `POST /v1/generate`: gera um projeto JSON; exige `Authorization: Bearer TOKEN`.
- `POST /v1/export`: recebe o objeto `project` e exporta `pptx`, `pdf` ou um ZIP com ambos; exige o mesmo cabeçalho.

A API limita os corpos a 4 MB, serializa gerações para evitar concorrência no modelo local e não aceita caminhos de documentos enviados pelo cliente. Imagens de projetos enviados à API precisam estar na pasta privada de assets do SlideForge. Não há CORS, acesso a arquivos arbitrários nem serviço em nuvem. A API HTTP não oferece TLS: mantenha-a no loopback por padrão e não exponha a porta diretamente à internet. Para acesso em rede, use uma VPN ou um proxy reverso com HTTPS e autenticação adicional.

## Desenvolvimento
1. Crie um ambiente virtual: py -3.11 -m venv .venv.
2. Ative: .venv\Scripts\activate.
3. Instale: pip install -r requirements-dev.txt (ou requirements.lock para versões fixadas).
4. Coloque o runtime em runtime\llama\, incluindo llama-server.exe e suas DLLs.
5. Execute: python main.py.

Para gerar a distribuição otimizada, execute BUILD_EXE.bat.

## Linux
Pacote pronto (release): extraia `SlideForge-vX.Y.Z-linux-x64.tar.gz`, entre na pasta e execute `./SlideForge` (ou `./install.sh` para criar o atalho no menu). Requer Linux x86_64 com glibc 2.35+ (pacotes compilados em outra máquina exigem a glibc dela; o `LEIA-ME.txt` do pacote informa a versão) e, se a janela não abrir, `libxcb-cursor0` (veja `LEIA-ME.txt` no pacote). A GPU usa Vulkan (`mesa-vulkan-drivers` ou o driver da fabricante); sem ela o app usa a CPU.

A partir do código-fonte:

```
./run_slideforge.sh          # cria .venv-linux, baixa o runtime llama.cpp e abre o app
./BUILD_LINUX.sh             # gera dist/SlideForge e o .tar.gz
```

`tools_fetch_llama_linux.sh [tag]` baixa o runtime llama.cpp (Vulkan, x64) para `runtime/llama`.

## Testes
Execute `python -m pytest` (os testes de interface rodam em modo offscreen) e `ruff check .`.

- Os cenários ficam em `tests/scripts/check_*.py` e são executados pelo `tests/test_scripts.py`.
- Os testes que acessam a internet (`check_websearch.py`, `check_search_provider.py`) só rodam com `python -m pytest --network`.
- Os testes simulados não substituem uma geração completa com o modelo real.

## Release
Envie a tag `v2.13.0` (`git tag v2.13.0 && git push origin v2.13.0`) para publicar esta versão. O workflow `.github/workflows/release.yml` roda os testes, baixa o runtime llama.cpp (Vulkan), compila com PyInstaller e publica o ZIP do Windows e o `.tar.gz` do Linux na página de Releases. Para versões futuras, repita o processo com a tag correspondente ao campo `version.py`.

## Licença
MIT (veja `LICENSE`).

## Runtime e dados
O runtime llama.cpp e os binários compilados não são versionados. O modelo GGUF e os projetos dos usuários ficam em %LOCALAPPDATA%\SlideForge e não devem ser removidos durante a limpeza desta pasta.
