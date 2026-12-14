import json
import re
import tempfile
from pathlib import Path

import main
import generation
import storage

calls = {"outline": 0, "content": 0}
original = {
    "make_client": generation.make_client,
    "search_web": generation.search_web,
    "request_json": generation.request_json,
    "projects_dir": storage.PROJECTS_DIR,
}

def fake_request(client, model, messages, max_tokens=1800, temperature=0.35):
    prompt = messages[1]["content"]
    if "editor-chefe" in messages[0]["content"]:
        calls["outline"] += 1
        match = re.search(r"posições (\d+) a (\d+)", prompt)
        assert match, prompt
        start, end = map(int, match.groups())
        return {
            "title": "Teste de recuperação",
            "subtitle": "Checkpoint",
            "slides": [
                {
                    "title": f"Slide {i}",
                    "section": f"Parte {i}",
                    "focus": f"Foco específico {i}",
                    "layout": "standard",
                }
                for i in range(start, end + 1)
            ],
        }

    calls["content"] += 1
    if calls["content"] > 1:
        raise RuntimeError("falha simulada do modelo após o primeiro slide")

    title_match = re.search(r"Título obrigatório: ([^\r\n]+)", prompt)
    section_match = re.search(r"Seção: ([^\r\n]+)", prompt)
    assert title_match and section_match, prompt
    expected = {
        "title": title_match.group(1).strip().rstrip("."),
        "section": section_match.group(1).strip().rstrip("."),
    }
    base = (
        "Este tópico explica o contexto histórico, apresenta o mecanismo principal, "
        "relaciona evidências disponíveis e descreve consequências relevantes para compreender o assunto."
    )
    notes = (
        "A primeira frase contextualiza o tema e explica sua importância para o público desta apresentação. "
        "A segunda frase desenvolve o mecanismo central, relaciona os fatos e apresenta uma explicação clara. "
        "A terceira frase apresenta uma consequência relevante e orienta a transição para o próximo assunto."
    )
    return {"slides": [{
        "title": expected["title"],
        "section": expected["section"],
        "bullets": [f"Aspecto {i}: {base}" for i in range(1, 5)],
        "layout": "standard",
        "notes": notes,
    }]}

try:
    with tempfile.TemporaryDirectory() as temp_dir:
        storage.PROJECTS_DIR = Path(temp_dir)
        generation.make_client = lambda settings, progress=None: (object(), "mock")
        generation.search_web = lambda query, max_results=8, progress=None: []
        generation.request_json = fake_request

        try:
            main.generate_plan(
                {}, "Tema de recuperação", "Público geral", 14, "Midnight", "",
                use_web=True, depth="Detalhado",
                presentation_type="Aula / conteúdo didático",
            )
        except ValueError as exc:
            message = str(exc)
            assert "RECUPERACAO-" in message, message
            checkpoint_path = Path(message.split("Os slides concluídos foram preservados em:\n", 1)[1])
        else:
            raise AssertionError("A falha simulada deveria interromper a geração.")

        assert checkpoint_path.exists(), checkpoint_path
        recovered = main.load_project(checkpoint_path)
        assert recovered["generation_status"] == "interrupted"
        assert len(recovered["slides"]) == 1, len(recovered["slides"])
        assert calls["content"] == 4, calls
        print("PARTIAL_GENERATION_RECOVERY_OK", checkpoint_path.name, "slides", len(recovered["slides"]))
finally:
    generation.make_client = original["make_client"]
    generation.search_web = original["search_web"]
    generation.request_json = original["request_json"]
    storage.PROJECTS_DIR = original["projects_dir"]
