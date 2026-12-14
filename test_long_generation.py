import json
import re
import tempfile
from pathlib import Path
from types import SimpleNamespace

import main
import generation
import storage

# Empty provider content must never be treated as an empty successful object.
empty_response = SimpleNamespace(choices=[
    SimpleNamespace(
        message=SimpleNamespace(content=None, refusal=None),
        finish_reason="stop",
    )
])
empty_client = SimpleNamespace(
    chat=SimpleNamespace(
        completions=SimpleNamespace(create=lambda **kwargs: empty_response)
    )
)
try:
    generation.request_json(empty_client, "mock", [])
except ValueError as exc:
    assert "conteúdo vazio" in str(exc), str(exc)
else:
    raise AssertionError("request_json aceitou uma resposta vazia.")

with tempfile.TemporaryDirectory() as temp_dir:
    storage.PROJECTS_DIR = Path(temp_dir)
    generation.make_client = lambda settings, progress=None: (object(), "mock")

    def failing_search(query, max_results=8, progress=None):
        raise RuntimeError("provedor de pesquisa temporariamente indisponível")

    generation.search_web = failing_search
    calls = {"outline": 0, "outline_retries": 0, "content": 0}
    outline_catalog = []
    invalid_outline_used = False

    base_bullet = (
        "Este tópico explica o contexto histórico, apresenta o mecanismo principal, "
        "relaciona evidências disponíveis e descreve consequências relevantes para compreender o assunto."
    )
    notes = (
        "A primeira frase contextualiza o tema e explica sua importância para o público desta apresentação. "
        "A segunda frase desenvolve o mecanismo central, relaciona os fatos e apresenta uma explicação clara. "
        "A terceira frase apresenta uma consequência relevante e orienta a transição para o próximo assunto."
    )

    def fake_request(client, model, messages, max_tokens=1800, temperature=0.35):
        global invalid_outline_used
        system = messages[0]["content"]
        prompt = messages[1]["content"]

        if "editor-chefe" in system:
            calls["outline"] += 1
            assert len(messages) == 2, "Cada tentativa do roteiro deve usar contexto limpo."
            match = re.search(r"posições (\d+) a (\d+)", prompt)
            assert match, prompt
            start, end = map(int, match.groups())
            retry = "A resposta anterior não foi válida" in prompt
            if retry:
                calls["outline_retries"] += 1
            if start == 5 and not retry and not invalid_outline_used:
                invalid_outline_used = True
                return {"slides": []}
            items = [
                {
                    "title": f"Slide {i}",
                    "section": f"Parte {i}",
                    "focus": f"Foco específico {i}",
                    "layout": "standard",
                }
                for i in range(start, end + 1)
            ]
            outline_catalog.extend(items)
            return {
                "title": "Teste de 24 slides",
                "subtitle": "Teste estrutural",
                "slides": items,
            }

        calls["content"] += 1
        title_match = re.search(r"Título obrigatório: ([^\r\n]+)", prompt)
        assert title_match, prompt
        requested_title = title_match.group(1).strip().rstrip(".")
        expected = next(
            item for item in outline_catalog
            if item["title"] == requested_title
        )
        result = {
            "slides": [{
                "title": expected["title"],
                "section": expected["section"],
                "bullets": [f"Aspecto {j}: {base_bullet}" for j in range(1, 5)],
                "layout": "standard",
                "notes": notes,
            }]
        }
        return result

    generation.request_json = fake_request
    plan = main.generate_plan(
        {}, "Tema de teste", "Público geral", 24, "Midnight", "",
        use_web=True, depth="Detalhado",
        presentation_type="Aula / conteúdo didático"
    )

    assert len(plan["slides"]) == 24, len(plan["slides"])
    assert len({slide["title"] for slide in plan["slides"]}) == 24
    assert plan["research_status"] == "unavailable", plan["research_status"]
    assert plan["sources"] == []
    assert calls["outline"] == 7, calls
    assert calls["outline_retries"] == 1, calls
    assert calls["content"] == 24, calls
    assert not list(Path(temp_dir).glob("RECUPERACAO-*.json"))

print(
    "LONG_PRESENTATION_24_SLIDES_OK",
    "research_fallback",
    "outline_retries", calls["outline_retries"],
    "content_calls", calls["content"],
    "slides", len(plan["slides"]),
)
