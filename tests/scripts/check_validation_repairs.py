"""Regressões do erro 'notas precisam conter pelo menos 3 frases completas' e validações parecidas."""
import tempfile
from pathlib import Path

import generation
import storage
from textutils import sentence_count, word_count

EXPECTED = [{"title": "Saúde da criança", "focus": "x", "section": "S", "layout": "standard"}]


def slide(**kw):
    base = {
        "title": "Saúde da criança",
        "bullets": [
            "A vacinação em dia protege a criança contra doenças graves e evitáveis.",
            "O acompanhamento do crescimento permite identificar atrasos precocemente.",
            "A alimentação equilibrada sustenta o desenvolvimento físico e cognitivo.",
            "O sono adequado favorece a imunidade e a aprendizagem diária.",
            "A higiene das mãos reduz infecções comuns nos primeiros anos.",
        ],
        "layout": "standard",
        "notes": "Este slide apresenta os pilares da saúde infantil de forma resumida e clara para a turma. "
                 "Explique por que o acompanhamento regular importa para a família inteira.",
    }
    base.update(kw)
    return {"slides": [base]}


# --- contagem de frases
assert sentence_count("O Dr. Silva mediu 3.5 litros. Depois anotou o valor.") == 2
assert sentence_count("Primeira frase aqui.\nSegunda frase aqui") == 2
assert sentence_count("1. Item") == 0
assert sentence_count("Uma frase. Outra frase! Mais uma frase?") == 3

# --- o caso da captura: Aprofundado exige 3 frases e o modelo só escreve 2
data = slide()
errors = generation.validate_slide_batch(data, EXPECTED, "Aprofundado")
assert any("3 frases completas" in e for e in errors), errors

data = slide()
errors = generation.validate_slide_batch(data, EXPECTED, "Aprofundado", final_attempt=True)
assert errors == [], errors
notes = data["slides"][0]["notes"]
assert sentence_count(notes) >= 3 and word_count(notes) >= 30, notes
assert "Este slide apresenta" in notes  # o texto original do modelo é preservado
assert len(data["slides"][0]["bullets"]) == 4  # excedente truncado (Aprofundado = 4)

# --- notas vazias / em lista também são tratadas na última tentativa
data = slide(notes="")
assert generation.validate_slide_batch(data, EXPECTED, "Aprofundado", final_attempt=True) == []
data = slide(notes=["Primeira ideia importante para a turma.", "Segunda ideia importante para a turma."])
assert generation.validate_slide_batch(data, EXPECTED, "Aprofundado", final_attempt=True) == []

# --- reparos estruturais (sempre aplicados)
data = slide(title="Saude da crianca (título diferente)", layout="grid-fantasia")
generation.validate_slide_batch(data, EXPECTED, "Aprofundado")
assert data["slides"][0]["title"] == "Saúde da criança" and data["slides"][0]["layout"] == "standard"

data = slide(bullets="• A vacinação protege contra doenças graves.\n• O sono ajuda na aprendizagem diária.\n"
                     "• A alimentação equilibrada sustenta o crescimento.\n• A higiene reduz infecções comuns.")
errors = generation.validate_slide_batch(data, EXPECTED, "Aprofundado", final_attempt=True)
assert not [e for e in errors if "tópicos" in e], errors

# --- IA devolve slides a mais: mantém o que corresponde ao roteiro
data = {"slides": [slide(title="Outro")["slides"][0], slide()["slides"][0]]}
errors = generation.validate_slide_batch(data, EXPECTED, "Aprofundado", final_attempt=True)
assert errors == [] and len(data["slides"]) == 1

# --- tópico longo só é cortado na última tentativa
long_bullet = " ".join(["palavra"] * 70) + "."
data = slide(bullets=[long_bullet] + slide()["slides"][0]["bullets"][1:4])
assert any("longo" in e for e in generation.validate_slide_batch(data, EXPECTED, "Aprofundado"))
data = slide(bullets=[long_bullet] + slide()["slides"][0]["bullets"][1:4])
assert generation.validate_slide_batch(data, EXPECTED, "Aprofundado", final_attempt=True) == []
assert word_count(data["slides"][0]["bullets"][0]) <= 44

# --- referências [n] inexistentes são removidas
data = slide(notes="Veja a fonte [1] e também a fonte [9] para detalhes sobre o tema em sala. " * 3)
data["slides"][0]["bullets"][0] = "A vacinação protege a criança [7] contra doenças graves."
generation.strip_invalid_citations(data["slides"], 2)
assert "[1]" in data["slides"][0]["notes"] and "[9]" not in data["slides"][0]["notes"]
assert "[7]" not in data["slides"][0]["bullets"][0]
assert generation.validate_citations(data["slides"], 2) == []

# --- integração: regenerate_slide conclui mesmo com o modelo entregando só 2 frases nas notas
calls = []
generation.make_client = lambda settings, progress=None: (object(), "mock")
generation.request_json = lambda *a, **k: calls.append(k.get("max_tokens")) or slide()
with tempfile.TemporaryDirectory() as tmp:
    storage.PROJECTS_DIR = Path(tmp)
    plan = {"depth": "Aprofundado", "topic": "Saúde", "audience": "Alunos",
            "slides": [{"title": "Saúde da criança", "focus": "x", "section": "S"}], "sources": []}
    item = generation.regenerate_slide({}, plan, 0)
    assert sentence_count(item["notes"]) >= 3, item["notes"]
assert len(calls) == 3 and calls == sorted(calls) and calls[0] < calls[-1], calls  # 3 tentativas, mais tokens a cada uma

# --- roteiro: excedentes descartados, foco ausente herda o título
outline = {"slides": [{"title": "A", "focus": "fa"}, {"title": "B"}, {"title": "C", "focus": "fc"}]}
assert generation.validate_outline(outline, 2) == [] and len(outline["slides"]) == 2
assert outline["slides"][1]["focus"] == "B"

print("VALIDATION_REPAIRS_OK")
