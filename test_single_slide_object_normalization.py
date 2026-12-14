import re
import tempfile
from pathlib import Path

import main
import generation
import storage


def single_slide_object(title, section="Seção"):
    return {
        "title": title,
        "section": section,
        "bullets": [
            "Este conceito apresenta uma definição importante para o tema.",
            "A aplicação demonstra como o método funciona na prática.",
            "O exemplo relaciona a teoria com situações concretas.",
            "A análise destaca consequências e limites do procedimento.",
        ],
        "layout": "standard",
        "notes": (
            "Esta explicação contextualiza o conceito e apresenta sua importância. "
            "Em seguida, relaciona a ideia com aplicações práticas e exemplos úteis."
        ),
    }


outline_data = {
    "title": "Teste de normalização",
    "subtitle": "Resposta de um único objeto",
    "slides": {
        "title": "Conceito 1",
        "section": "Fundamentos",
        "focus": "Explicar o primeiro conceito e sua finalidade.",
        "layout": "standard",
    },
}
assert generation.validate_outline(outline_data, 1) == []
assert isinstance(outline_data["slides"], list)
assert len(outline_data["slides"]) == 1

content_data = {"slides": single_slide_object("Conceito 1")}
assert generation.validate_slide_batch(content_data, [{"title": "Conceito 1"}], "Detalhado") == []
assert isinstance(content_data["slides"], list)
assert len(content_data["slides"]) == 1


calls = {"outline": 0, "content": 0}


def fake_request(client, model, messages, max_tokens=1800, temperature=0.35):
    system = messages[0]["content"]
    prompt = messages[1]["content"]
    if "editor-chefe" in system:
        calls["outline"] += 1
        return {
            "title": "Teste integrado",
            "subtitle": "Normalização de resposta",
            "slides": [
                {"title": f"Conceito {i}", "section": "Fundamentos",
                 "focus": f"Explicar o conceito específico número {i} e sua aplicação.",
                 "layout": "standard"}
                for i in range(1, 4)
            ],
        }

    calls["content"] += 1
    title = re.search(r"Título obrigatório: ([^\r\n]+)", prompt).group(1).strip()
    return {"slides": single_slide_object(title)}


with tempfile.TemporaryDirectory() as temp_dir:
    original = (
        storage.PROJECTS_DIR,
        generation.make_client,
        generation.search_web,
        generation.request_json,
    )
    try:
        storage.PROJECTS_DIR = Path(temp_dir)
        generation.make_client = lambda settings, progress=None: (object(), "mock")
        generation.search_web = lambda query, max_results=8, progress=None: []
        generation.request_json = fake_request

        plan = main.generate_plan(
            {}, "Tema de teste", "Público geral", 3, "Midnight", "",
            use_web=False, depth="Detalhado",
            presentation_type="Aula / conteúdo didático",
        )
        assert len(plan["slides"]) == 3
        assert [slide["title"] for slide in plan["slides"]] == [
            "Conceito 1", "Conceito 2", "Conceito 3"
        ]
        assert calls == {"outline": 1, "content": 3}, calls
        assert not list(Path(temp_dir).glob("RECUPERACAO-*.json"))
    finally:
        (
            storage.PROJECTS_DIR,
            generation.make_client,
            generation.search_web,
            generation.request_json,
        ) = original

print("SINGLE_SLIDE_OBJECT_NORMALIZATION_OK", calls)
