"""The outline must never exceed the requested content-slide count."""
import re
import tempfile
from pathlib import Path

import generation
import storage

catalog = []
progress_events = []
content_calls = 0
base_text = (
    "Este topico explica o contexto principal e apresenta informacoes relevantes "
    "para compreender o assunto com clareza e acompanhar o raciocinio."
)
notes = (
    "A primeira frase apresenta o contexto do tema e sua importancia para o publico. "
    "A segunda frase explica o mecanismo central e suas consequencias. "
    "A terceira frase resume o aprendizado principal e conecta o assunto ao proximo ponto."
)

def fake_request(client, model, messages, max_tokens=1800, temperature=0.35):
    global content_calls
    system, prompt = messages[0]["content"], messages[1]["content"]
    if "editor-chefe" in system:
        match = re.search(r"posi\w* (\d+) a (\d+)", prompt)
        assert match, prompt
        start, end = map(int, match.groups())
        items = []
        for position in range(start, end + 1):
            item = {
                "title": f"Slide {position}",
                "section": f"Parte {position}",
                "focus": f"Foco especifico {position}",
                "layout": "text_focus",
            }
            items.append(item)
            if not any(x["title"] == item["title"] for x in catalog):
                catalog.append(item)
        # For a final one-slide block, deliberately return an extra duplicate.
        # The extra must be trimmed before the outline is extended.
        if start == 9 and end == 9:
            items.append(dict(catalog[0]))
        return {"title": "Tema de teste", "subtitle": "Teste", "slides": items}

    content_calls += 1
    match = re.search(r"T.tulo obrigat.rio: ([^\r\n]+)", prompt)
    assert match, prompt
    title = match.group(1).strip().rstrip(".")
    item = next(x for x in catalog if x["title"] == title)
    return {"slides": [{
        "title": title,
        "section": item["section"],
        "layout": "text_focus",
        "bullets": [f"Aspecto {i}: {base_text}" for i in range(1, 5)],
        "notes": notes,
    }]}

with tempfile.TemporaryDirectory() as temp_dir:
    original = (storage.PROJECTS_DIR, generation.make_client, generation.search_web, generation.request_json)
    try:
        storage.PROJECTS_DIR = Path(temp_dir)
        generation.make_client = lambda settings, progress=None: (object(), "mock")
        generation.search_web = lambda query, max_results=8, progress=None: []
        generation.request_json = fake_request
        plan = generation.generate_plan(
            {}, "Tema de teste", "Publico geral", 9, "Midnight", "",
            use_web=False, depth="Detalhado",
            presentation_type="Aula / conteudo didatico", progress=progress_events.append,
        )
    finally:
        storage.PROJECTS_DIR, generation.make_client, generation.search_web, generation.request_json = original

assert len(plan["slides"]) == 9, len(plan["slides"])
assert len({slide["title"] for slide in plan["slides"]}) == 9
assert content_calls == 9, content_calls
assert not any("slide 10/9" in event.lower() for event in progress_events), progress_events
print("OUTLINE_EXTRA_SLIDES_TRIMMED_OK", len(plan["slides"]), "slides")
