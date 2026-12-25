## SlideForge 2.13.0

### CLI e API local
- Gere apresentações pelo terminal com `python cli.py generate`.
- Exporte projetos existentes para PowerPoint, PDF ou ambos com `python cli.py export`.
- Inicie uma API HTTP local autenticada com `python cli.py serve`.
- Endpoints: health, geração de projeto e exportação de projeto.
- Autenticação Bearer obrigatória para operações POST, limite de 4 MB e restrições de caminhos de imagens/documentos para não expor arquivos locais.
- A API retorna PDF/PPTX diretamente ou ZIP quando ambos são solicitados.

## SlideForge 2.12.0

### Exportação PDF
- Escolha PDF ou PowerPoint após a revisão automática.
- PDF panorâmico 16:9, com capa, slides, imagens, gráficos vetoriais e referências clicáveis.
- O conteúdo textual permanece selecionável e pesquisável; não é exportado como uma captura de tela.
- Exportação protegida por arquivo temporário e substituição atômica.

## SlideForge 2.11.0

### Gráficos e imagens
- Gráficos nativos editáveis de barras, linhas e pizza, gerados somente com dados numéricos sustentados por fontes.
- Referências numéricas exibidas junto aos gráficos; valores sem fonte são rejeitados.
- Adicione, substitua ou remova imagens locais no editor.
- Imagens locais são validadas por formato, tamanho e resolução antes de serem copiadas para a biblioteca privada do SlideForge.
- Imagens buscadas na web continuam recebendo atribuição, licença e link de origem.

## SlideForge 2.10.0

### Edição estrutural de slides
- Edite título, abertura, subtítulo e texto de cada bloco separadamente.
- Adicione, remova e reordene até cinco blocos explicativos por slide.
- Duplique um slide mantendo seu conteúdo, composição e referências de imagem.
- Reorganize slides e continue editando projetos anteriores sem migração manual.
- Metadados adicionais dos blocos são mantidos ao salvar.

## SlideForge 2.9.0

### Modelos declarativos de apresentação
- Seis modelos estruturais prontos para aula, relatório, apresentação executiva, resumo de estudo, linha do tempo e seminário acadêmico.
- Cada modelo define progressão narrativa, etapas esperadas, layouts permitidos e sequência visual.
- Importe modelos JSON próprios sem plugins, scripts ou execução de código externo.
- O SlideForge valida o arquivo antes de instalá-lo em `~/.slideforge/templates`.
- Projetos guardam uma cópia do modelo usado para preservar o comportamento ao reabrir e regenerar slides.
- Projetos antigos continuam compatíveis e recebem o modelo equivalente ao seu tipo de apresentação.
