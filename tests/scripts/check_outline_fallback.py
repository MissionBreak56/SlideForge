import re
import tempfile
from pathlib import Path

import main
import generation
import storage


calls = {"chunk": 0, "fallback": 0, "content": 0}
catalog = []
progress_events = []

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
    system = messages[0]["content"]
    prompt = messages[1]["content"]

    if "editor-chefe" in system:
        if "RECUPERAÇÃO INDIVIDUAL DO ROTEIRO" in prompt:
            calls["fallback"] += 1
            match = re.search(r"Posição obrigatória: slide (\d+) de (\d+)", prompt)
            assert match, prompt
            position = int(match.group(1))
            item = {
                "title": f"Slide {position}",
                "section": f"Parte {position}",
                "focus": f"Foco específico {position}",
                "layout": "standard",
            }
            catalog.append(item)
            return {"slides": [item]}

        calls["chunk"] += 1
        match = re.search(r"posições (\d+) a (\d+)", prompt)
        assert match, prompt
        start, end = map(int, match.groups())
        if start == 5:
            # Simulate the real failure: the model returns an empty slide array
            # on all three complete-block attempts.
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
        catalog.extend(items)
        return {
            "title": "Teste de recuperação do roteiro",
            "subtitle": "Bloco reconstruído automaticamente",
            "slides": items,
        }

    calls["content"] += 1
    title_match = re.search(r"Título obrigatório: ([^\r\n]+)", prompt)
    assert title_match, prompt
    requested_title = title_match.group(1).strip().rstrip(".")
    expected = next(item for item in catalog if item["title"] == requested_title)
    return {
        "slides": [{
            "title": expected["title"],
            "section": expected["section"],
            "bullets": [f"Aspecto {i}: {base_bullet}" for i in range(1, 5)],
            "layout": "standard",
            "notes": notes,
        }]
    }


with tempfile.TemporaryDirectory() as temp_dir:
    original = {
        "projects_dir": storage.PROJECTS_DIR,
        "make_client": generation.make_client,
        "search_web": generation.search_web,
        "request_json": generation.request_json,
    }
    try:
        storage.PROJECTS_DIR = Path(temp_dir)
        generation.make_client = lambda settings, progress=None: (object(), "mock")
        generation.search_web = lambda query, max_results=8, progress=None: []
        generation.request_json = fake_request

        plan = main.generate_plan(
            {}, "Tema de recuperação", "Público geral", 8, "Midnight", "",
            use_web=False, depth="Detalhado",
            presentation_type="Aula / conteúdo didático",
            progress=progress_events.append,
        )

        assert len(plan["slides"]) == 8, len(plan["slides"])
        assert [item["title"] for item in plan["slides"]] == [
            f"Slide {i}" for i in range(1, 9)
        ]
        assert calls == {"chunk": 4, "fallback": 4, "content": 8}, calls
        assert any("reconstruído slide por slide" in item for item in progress_events)
        assert not list(Path(temp_dir).glob("RECUPERACAO-*.json"))
    finally:
        storage.PROJECTS_DIR = original["projects_dir"]
        generation.make_client = original["make_client"]
        generation.search_web = original["search_web"]
        generation.request_json = original["request_json"]


print("OUTLINE_EMPTY_BLOCK_RECOVERY_OK", calls, "slides", len(plan["slides"]))
