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

Veja as mudanças anteriores em CHANGELOG.md.
