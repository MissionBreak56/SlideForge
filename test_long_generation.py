import main

main.make_client = lambda settings, progress=None: (object(), "mock")
main.search_web = lambda query, max_results=8, progress=None: []

calls = {"outline": 0, "batches": 0}
def fake_request(client, model, messages, max_tokens=1800, temperature=0.35):
    system = messages[0]["content"]
    if "editor-chefe" in system:
        calls["outline"] += 1
        return {
            "title": "Teste de 24 slides",
            "subtitle": "Teste estrutural",
            "slides": [
                {"title": f"Slide {i}", "section": f"Parte {i}", "focus": f"Foco específico {i}", "layout": "standard"}
                for i in range(1, 25)
            ],
        }
    calls["batches"] += 1
    i = calls["batches"]
    bullet = "Este tópico explica o contexto histórico, apresenta o mecanismo principal, relaciona evidências disponíveis e descreve consequências relevantes para compreender o assunto."
    notes = (
        "Primeira frase contextualiza o tema e explica sua importância para o público desta apresentação. "
        "Segunda frase desenvolve o mecanismo central, relaciona os fatos e apresenta uma explicação clara. "
        "Terceira frase apresenta uma consequência relevante e orienta a transição para o próximo assunto."
    )
    return {"slides": [{
        "title": f"Slide {i}", "section": f"Parte {i}",
        "bullets": [bullet, bullet, bullet, bullet],
        "layout": "standard", "notes": notes
    }]}
main.request_json = fake_request

plan = main.generate_plan(
    {}, "Tema de teste", "Público geral", 24, "Midnight", "",
    use_web=False, depth="Detalhado", presentation_type="Aula / conteúdo didático"
)
assert len(plan["slides"]) == 24, len(plan["slides"])
assert calls["batches"] == 24, calls
print("LONG_PRESENTATION_24_SLIDES_OK", len(plan["slides"]), "batches", calls["batches"])