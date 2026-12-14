import re
import tempfile
from pathlib import Path

import main
import generation
import storage


catalog = []
recovery_calls = []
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
    system, prompt = messages[0]["content"], messages[1]["content"]
    if "editor-chefe" in system:
        if "RECUPERAÇÃO INDIVIDUAL DO ROTEIRO" in prompt:
            recovery_calls.append(prompt)
            position = int(re.search(r"Posição obrigatória: slide (\d+)", prompt).group(1))
            item = {
                "title": f"Slide {position} corrigido",
                "section": f"Parte {position}",
                "focus": f"Foco exclusivo corrigido {position}",
                "layout": "standard",
            }
            catalog.append(item)
            return {"slides": [item]}

        start, end = map(
            int, re.search(r"posições (\d+) a (\d+)", prompt).groups()
        )
        items = []
        for position in range(start, end + 1):
            number = 4 if position == 7 else position
            item = {
                "title": f"Slide {number}",
                "section": f"Parte {position}",
                "focus": f"Foco específico {number}",
                "layout": "standard",
            }
            items.append(item)
        catalog.extend(items)
        return {"title": "Teste", "subtitle": "Duplicata entre blocos", "slides": items}

    title = re.search(r"Título obrigatório: ([^\r\n]+)", prompt).group(1).strip().rstrip(".")
    expected = next(item for item in catalog if item["title"] == title)
    return {
        "slides": [{
            "title": title,
            "section": expected["section"],
            "bullets": [f"Aspecto {i}: {base_bullet}" for i in range(1, 5)],
            "layout": "standard",
            "notes": notes,
        }]
    }


with tempfile.TemporaryDirectory() as temp_dir:
    original = (
        storage.PROJECTS_DIR, generation.make_client, generation.search_web, generation.request_json
    )
    try:
        storage.PROJECTS_DIR = Path(temp_dir)
        generation.make_client = lambda settings, progress=None: (object(), "mock")
        generation.search_web = lambda query, max_results=8, progress=None: []
        generation.request_json = fake_request
        plan = main.generate_plan(
            {}, "Tema teste", "Público geral", 8, "Midnight", "",
            use_web=False, depth="Detalhado",
            presentation_type="Aula / conteúdo didático",
        )
        titles = [slide["title"] for slide in plan["slides"]]
        normalized = [generation._normalize_text(title) for title in titles]
        assert len(titles) == 8, titles
        assert len(set(normalized)) == 8, titles
        assert "Slide 7 corrigido" in titles, titles
        assert len(recovery_calls) == 1, len(recovery_calls)
    finally:
        (
            storage.PROJECTS_DIR, generation.make_client,
            generation.search_web, generation.request_json
        ) = original


print("CROSS_CHUNK_DUPLICATE_RECOVERY_OK")
