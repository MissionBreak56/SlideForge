## SlideForge 2.13.0

### Fase 7: CLI e API local
- Adicionada CLI com comandos `generate`, `export`, `serve` e `--version`.
- A CLI gera apresentações com as configurações locais, pesquisa opcional, documentos locais e modelos declarativos; também exporta projetos existentes para PPTX, PDF ou ambos.
- Adicionada API HTTP local com `GET /v1/health`, `POST /v1/generate` e `POST /v1/export`.
- Operações POST exigem token Bearer; o servidor usa loopback por padrão e aceita token configurado por variável de ambiente ou pela linha de comando.
- Corpos de requisição são limitados a 4 MB; a API não aceita caminhos de documentos arbitrários e restringe imagens exportadas aos assets privados do aplicativo.
- Exportação dupla pela API retorna um ZIP; geração é serializada para proteger o mecanismo de IA local.

## SlideForge 2.12.0

### Fase 6: exportação PDF
- O editor e a biblioteca agora oferecem exportação PDF 16:9 além do PowerPoint.
- O PDF mantém texto e gráficos em vetor, imagens com proporção preservada, temas, capa e mensagem final.
- Referências aparecem em páginas próprias com links clicáveis para as fontes originais.
- A gravação usa arquivo temporário e substituição atômica; um erro não deixa um PDF parcial no destino.
- A distribuição PyInstaller coleta os módulos e recursos do ReportLab.

## SlideForge 2.11.0

### Fase 5: gráficos e imagens
- A IA pode propor gráficos nativos de barras, linhas e pizza somente quando as fontes oferecem dados numéricos explícitos.
- Valores, categorias, séries e referências numéricas passam por validação; dados ausentes ou sem fonte não são estimados.
- Os gráficos são objetos editáveis no PowerPoint e exibem as referências que sustentam os números.
- O editor permite adicionar, substituir e remover imagens locais; os arquivos são validados, normalizados e copiados para os assets do aplicativo.
- Imagens locais são identificadas como fornecidas pelo usuário e com licença não informada até que os créditos sejam verificados.
- A busca de imagens licenciadas continua usando o fluxo anterior de atribuição do Openverse.

## SlideForge 2.10.0

### Fase 4: edição estrutural de slides
- Os blocos explicativos agora são editados individualmente, com campos separados para subtítulo e explicação.
- É possível adicionar, excluir e reordenar blocos sem reconstruir o texto manualmente em linhas; o editor respeita o limite de cinco blocos do exportador.
- Slides podem ser duplicados, preservando conteúdo, layout, imagens, créditos e demais metadados.
- O salvamento preserva campos extras dos blocos e mantém `bullets` e `notes` sincronizados para projetos antigos.
- O editor continua aceitando projetos legados que armazenam o conteúdo somente em `bullets`.

## SlideForge 2.9.0

### Fase 3: modelos declarativos de apresentação
- As seis estruturas narrativas foram movidas para um catálogo JSON versionado, separado do código de geração.
- Cada modelo define orientação narrativa, sequência de etapas, layouts permitidos e ritmo visual dos slides.
- A seleção do modelo controla o roteiro e restringe as opções de layout do JSON Schema.
- O layout de cada slide é aplicado deterministicamente a partir da sequência declarada; geração e regeneração preservam a composição definida.
- Modelos JSON personalizados podem ser importados e ficam em `~/.slideforge/templates`; o conteúdo é validado e nunca executado.
- Cada projeto guarda uma cópia do modelo utilizado, para manter o comportamento ao reabrir ou regenerar slides.
- Projetos antigos sem identificador de modelo continuam usando a estrutura equivalente ao campo `presentation_type`.

## SlideForge 2.8.0

### Fase 2: documentos locais como fontes
- A tela Criar permite adicionar até 10 arquivos PDF, DOCX, PPTX, TXT e Markdown.
- A extração acontece no computador, sem OCR, embeddings ou serviços externos.
- PDF é citado por página; PPTX por slide; TXT/Markdown por intervalo de linhas; DOCX por intervalo de parágrafos.
- Trechos são divididos, classificados por relevância lexical e limitados por arquivo, tamanho total e volume de texto.
- Fontes locais entram no mesmo contexto e sistema de citações das fontes web, com proteção contra instruções embutidas.
- A página de referências do PowerPoint agora é dividida em páginas quando necessário, sem perder a numeração das citações.
- Falhas isoladas de leitura geram avisos e não interrompem a geração; cancelamento continua disponível.
- Adicionada a dependência leve pypdf para extração de PDF; DOCX usa a biblioteca padrão e PPTX reutiliza python-pptx.

## SlideForge 2.7.0

### Fase 1: saída estruturada por JSON Schema
- O roteiro é gerado em blocos com schema JSON que define os campos obrigatórios, os layouts permitidos e a quantidade exata de slides.
- O conteúdo de cada slide usa schema próprio, com quantidade exata de blocos conforme a profundidade selecionada.
- Provedores compatíveis recebem response_format json_schema; quando o endpoint rejeita o formato, o SlideForge detecta a incompatibilidade e retorna ao modo JSON Object.
- Se um servidor aceitar o parâmetro, mas um modelo ou template GGUF personalizado ainda devolver conteúdo inválido, o cliente também recua para JSON Object e guarda a capacidade detectada.
- As validações de roteiro, idioma, citações, conteúdo e recuperação continuam ativas como segunda camada de segurança.
- Falhas reais de conexão continuam sendo propagadas com mensagem clara; não são mascaradas pelo fallback.

## SlideForge 2.5.6

### Padr?o acad?mico de legibilidade em todos os layouts
- T?tulos, textos explicativos, chamadas e refer?ncias receberam tamanhos maiores e limites m?nimos para evitar conte?do min?sculo.
- O corpo dos slides usa piso de 18 pt; subt?tulos e t?tulos mant?m hierarquia tipogr?fica ampliada.
- A capa e a p?gina de refer?ncias seguem o mesmo padr?o de leitura.
- A exporta??o prioriza legibilidade em vez de comprimir texto em caixas pequenas.
- Conven??es acad?micas brasileiras de apresenta??o, cita??es e refer?ncias foram consideradas; a ABNT n?o define uma tabela universal obrigat?ria de tamanhos de fonte para slides.

## SlideForge 2.5.5

### Revisão automática antes da exportação
- O botão de exportação executa uma revisão antes de criar o PowerPoint. A apresentação só é exportada depois que o usuário confere o resultado.
- Verificações determinísticas identificam trechos possivelmente em inglês, títulos e conteúdos repetidos, explicações curtas, ausência de mensagem final, texto que o exportador precisaria truncar e problemas de arquivo, resolução ou créditos de imagem.
- Uma análise semântica da IA procura contradições internas, repetições de ideias, explicações pouco claras, conclusões fracas e incompatibilidades evidentes entre descrição da imagem e assunto.
- Cada achado informa o slide, a categoria, a gravidade e uma sugestão. O usuário pode voltar ao editor ou exportar mesmo assim.
- A revisão não reescreve nem remove conteúdo. Se o provedor de IA estiver indisponível, as verificações locais continuam funcionando e a limitação é informada.

## SlideForge 2.5.4

### Modelo GGUF e camadas de GPU identificados dinamicamente
- O campo "Modelo" passa a exibir o nome do GGUF selecionado no modo local, sem substituir o identificador salvo para provedores online.
- A leitura dos metadados GGUF identifica nome, arquitetura e quantidade real de camadas Transformer.
- O limite do controle de offload e os indicadores de execução passam a usar o total do modelo selecionado; quando o GGUF não informa esse dado, a interface deixa o total como desconhecido em vez de assumir 28.
- A inicialização do servidor local também respeita o limite detectado para o GGUF personalizado.

## SlideForge 2.5.3

### Correção: quantidade exata de slides no roteiro
- Corrigida a normalização de respostas com slides excedentes: a lista efetivamente validada agora é a mesma lista usada no planejamento.
- Adicionada uma proteção global para impedir que respostas da IA ultrapassem a quantidade solicitada.
- Incluído teste de regressão para o caso de 9 slides solicitados com um item extra no último bloco.

## SlideForge 2.5.2

### Correção: idioma obrigatório em português do Brasil
- A regra pt-BR agora é aplicada no planejamento, na recuperação de slides, na geração do conteúdo e na regeneração individual.
- A IA recebe a orientação explícita para traduzir informações de fontes estrangeiras e manter em outro idioma somente nomes próprios, marcas, títulos oficiais e termos técnicos sem tradução consagrada.
- Uma validação de idioma identifica trechos claramente em inglês em títulos, seções, aberturas, subtítulos, parágrafos e conclusões. A resposta é enviada novamente para correção em vez de ser exportada em inglês.

## SlideForge 2.5.1

Correções de robustez na geração do roteiro e do conteúdo, e ajustes de qualidade do PowerPoint.

### Correções
- **Roteiro: "bloco N/M: foram retornados 0 de 4 slides ... título repetido".** A IA devolvendo lista vazia, slides a menos ou títulos repetidos não aborta mais a geração: os slides aproveitáveis são mantidos, os que faltam são recuperados um a um e uma repetição é resolvida diferenciando o slide (pelo foco, pela seção ou por "parte N"). Só falhas de conexão com a IA ainda interrompem.
- **Conteúdo: "abertura curta" / "bloco curto".** Na última tentativa a abertura é estendida com o foco do slide e o início dos blocos, e blocos curtos porém úteis são aceitos.
- **Texto estourando os cartões no PowerPoint.** O tamanho da fonte agora é calculado para o texto caber em cada caixa (o autoajuste do PowerPoint só roda quando alguém edita a caixa); em último caso o texto é encurtado em limite de frase. Os limites de palavras por bloco foram reduzidos (26 / 34 / 42).
- **Fontes.** Troca de Hepta Slab/Chivo (não instaladas na maioria dos computadores) por Georgia, Calibri e Consolas.
- **Imagens:** limite de 75 s para a busca total, parada imediata se o serviço recusar novas consultas (limite de uso) e limpeza automática das imagens de projetos que não existem mais.
- **Tema:** o tema escolhido nas configurações volta a ser respeitado (padrão Editorial).
- `BUILD_EXE.bat` e `ABRIR_SLIDEFORGE.bat` leem a versão de `version.py`; `pillow` entrou em `requirements.txt`.

## SlideForge 2.5.0

### Novo padrão editorial para apresentações
- A geração passou a produzir abertura contextual, blocos explicativos com subtítulos e mensagem final, em vez de uma lista de tópicos soltos acompanhada de notas.
- Sete composições editoriais variam a distribuição: imagem à direita, imagem à esquerda, banner panorâmico, três colunas, quatro cartões, foco textual e duas perspectivas.
- Os layouts são escolhidos no roteiro e variam conforme o assunto. O exportador preserva os blocos e ajusta a composição quando uma imagem ou espaço não está disponível.
- A busca de imagens usa o Openverse e aceita somente licenças CC0, Public Domain Mark, CC BY e CC BY-SA, com atribuição de autoria, licença e links clicáveis no slide.
- O editor agora permite revisar a abertura, os blocos explicativos e o fechamento de cada slide.
- Projetos antigos com tópicos e notas continuam compatíveis com a nova exportação.

## SlideForge 2.4.0

### Novidade: explicações diretamente nos slides
- O texto complementar antes armazenado nas notas do apresentador agora aparece no próprio slide, em um painel visual chamado **Entenda melhor**.
- Os quatro layouts de conteúdo foram reorganizados para reservar espaço à explicação sem sobrepor os tópicos nem o rodapé.
- O editor agora identifica esse campo como **Explicação exibida no slide**, deixando claro que o texto será visível na apresentação.
- A geração foi ajustada para produzir explicações didáticas, com contexto e exemplos, em vez de instruções destinadas apenas à fala do apresentador.
- O texto não é mais exportado para a área oculta de notas do PowerPoint.

## SlideForge 2.3.1

Correção do erro "A IA não conseguiu concluir o bloco N/M após 3 tentativas: ... notas precisam conter pelo menos 3 frases completas".

### Correções
- **Notas curtas (Aprofundado/Detalhado):** nas tentativas normais o modelo continua sendo pedido para reescrever; na última tentativa o app completa as notas com frases derivadas dos próprios tópicos do slide, em vez de abortar a geração.
- **Contagem de frases mais confiável:** decimais (3.5), abreviações (Dr., ex.), quebras de linha e reticências não distorcem mais o resultado.
- **Outros motivos de falha que agora são corrigidos automaticamente:**
  - título diferente do roteiro (o título do roteiro prevalece);
  - layout inválido (vira `standard`);
  - tópicos em excesso, ou entregues como texto único com marcadores;
  - slides a mais na resposta (mantém o que corresponde ao roteiro);
  - referências `[n]` que não existem na lista de fontes (são removidas);
  - tópico acima do limite de palavras (cortado na última tentativa);
  - tópico até 2 palavras abaixo do mínimo (tolerado);
  - roteiro com slides excedentes ou foco ausente.
- **Resposta cortada pelo limite de tokens:** cada nova tentativa agora recebe mais espaço.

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
