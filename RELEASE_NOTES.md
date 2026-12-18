## SlideForge 2.5.4

### Modelo GGUF e camadas de GPU identificados dinamicamente
- O campo "Modelo" passa a exibir o nome do GGUF selecionado no modo local, sem substituir o identificador salvo para provedores online.
- A leitura dos metadados GGUF identifica nome, arquitetura e quantidade real de camadas Transformer.
- O limite do controle de offload e os indicadores de execução passam a usar o total do modelo selecionado; quando o GGUF não informa esse dado, a interface deixa o total como desconhecido em vez de assumir 28.
- A inicialização do servidor local também respeita o limite detectado para o GGUF personalizado.

Veja as mudanças anteriores em CHANGELOG.md.
