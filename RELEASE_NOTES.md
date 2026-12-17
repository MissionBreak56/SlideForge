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

Veja as mudanças anteriores em CHANGELOG.md.
