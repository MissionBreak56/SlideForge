## SlideForge 2.5.5

### Revisão automática antes da exportação
- O botão de exportação executa uma revisão antes de criar o PowerPoint. A apresentação só é exportada depois que o usuário confere o resultado.
- Verificações determinísticas identificam trechos possivelmente em inglês, títulos e conteúdos repetidos, explicações curtas, ausência de mensagem final, texto que o exportador precisaria truncar e problemas de arquivo, resolução ou créditos de imagem.
- Uma análise semântica da IA procura contradições internas, repetições de ideias, explicações pouco claras, conclusões fracas e incompatibilidades evidentes entre descrição da imagem e assunto.
- Cada achado informa o slide, a categoria, a gravidade e uma sugestão. O usuário pode voltar ao editor ou exportar mesmo assim.
- A revisão não reescreve nem remove conteúdo. Se o provedor de IA estiver indisponível, as verificações locais continuam funcionando e a limitação é informada.

Veja as mudanças anteriores em CHANGELOG.md.
