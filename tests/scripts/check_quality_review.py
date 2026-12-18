"""Regression tests for the automatic presentation quality review."""
import copy
import tempfile
from pathlib import Path

import generation
import quality_review


long_body = (
    "Este par\u00e1grafo apresenta o contexto hist\u00f3rico e explica os fatores que levaram ao processo. "
    "A an\u00e1lise descreve as condi\u00e7\u00f5es sociais, econ\u00f4micas e pol\u00edticas envolvidas, "
    "apresenta consequ\u00eancias para diferentes grupos e relaciona os acontecimentos ao tema central. "
) * 3

base_slide = {
    "title": "Transi\u00e7\u00e3o energ\u00e9tica e seus impactos",
    "section": "Contexto",
    "layout": "text_focus",
    "lead": "A transi\u00e7\u00e3o energ\u00e9tica modifica a forma como a eletricidade \u00e9 produzida e consumida. "
            "O processo depende de decis\u00f5es t\u00e9cnicas, econ\u00f4micas e sociais.",
    "blocks": [
        {"heading": "Mud\u00e7as na produ\u00e7\u00e3o", "text": long_body},
        {"heading": "Efeitos para a sociedade", "text": long_body},
    ],
    "takeaway": "A transi\u00e7\u00e3o exige planejamento e avalia\u00e7\u00e3o de seus efeitos sociais.",
}

with tempfile.TemporaryDirectory() as temp_dir:
    missing_image_slide = copy.deepcopy(base_slide)
    missing_image_slide.update({
        "title": "The energy transition overview",
        "section": "Key findings",
        "lead": "The energy transition changes how electricity is produced and consumed. "
                "It creates new challenges for public policy and infrastructure.",
        "image_path": str(Path(temp_dir) / "missing-image.jpg"),
        "image_query": "portrait of a person",
        "takeaway": "Key benefits and challenges for society.",
    })
    repeated_slide = copy.deepcopy(base_slide)
    repeated_slide["title"] = base_slide["title"]
    empty_slide = {
        "title": "",
        "section": "",
        "layout": "text_focus",
        "lead": "",
        "blocks": [],
        "takeaway": "",
    }
    long_slide = copy.deepcopy(base_slide)
    long_slide["title"] = "Um t\u00edtulo editorial extremamente comprido que ocupa espa\u00e7o demais e precisa ser resumido para caber no slide com clareza e boa leitura"
    long_slide["blocks"] = [
        {"heading": "Explica\u00e7\u00e3o detalhada", "text": long_body * 2},
        {"heading": "Consequ\u00eancias", "text": long_body * 2},
        {"heading": "Planejamento", "text": long_body * 2},
        {"heading": "Resultados", "text": long_body * 2},
        {"heading": "Bloco adicional", "text": long_body},
    ]
    plan = {
        "title": "Apresenta\u00e7\u00e3o de teste",
        "subtitle": "Revis\u00e3o autom\u00e1tica",
        "slides": [base_slide, repeated_slide, missing_image_slide, empty_slide, long_slide],
    }
    snapshot = copy.deepcopy(plan)
    report = quality_review.inspect_presentation(plan)
    assert plan == snapshot, "A revis\u00e3o determin\u00edstica n\u00e3o pode alterar o projeto."
    findings = report["findings"]
    categories = {item["category"] for item in findings}
    assert "repeti\u00e7\u00e3o" in categories, findings
    assert "idioma" in categories, findings
    assert "imagem" in categories, findings
    assert "estrutura" in categories, findings
    assert "layout" in categories, findings
    assert "explica\u00e7\u00e3o" in categories, findings
    assert "conclus\u00e3o" in categories, findings
    assert report["summary"]["high"] >= 2, report["summary"]

# The AI pass must add only validated findings and must not mutate slide data.
original_make_client = generation.make_client
original_request_json = generation.request_json
ai_calls = []
try:
    generation.make_client = lambda settings, progress=None: (object(), "mock-review")
    def fake_request_json(client, model, messages, max_tokens=1800, temperature=0.35):
        ai_calls.append((model, max_tokens, temperature))
        return {"findings": [
            {"slide": 1, "category": "coerencia", "severity": "warning",
             "message": "A explica\u00e7\u00e3o entra em conflito com a mensagem final.",
             "suggestion": "Confira os dois trechos e ajuste a rela\u00e7\u00e3o entre eles."},
            {"slide": 99, "category": "coerencia", "severity": "warning",
             "message": "Slide inexistente.", "suggestion": "Ignorar."},
        ]}
    generation.request_json = fake_request_json
    clean_plan = {"title": "Tema", "subtitle": "Contexto", "slides": [copy.deepcopy(base_slide)]}
    clean_snapshot = copy.deepcopy(clean_plan)
    reviewed = quality_review.run_presentation_review(
        {"mode": "Online (API compat\u00edvel)"}, clean_plan
    )
    assert reviewed["ai_reviewed"] is True, reviewed
    assert ai_calls and ai_calls[0][2] == 0.1, ai_calls
    assert clean_plan == clean_snapshot, "A revis\u00e3o n\u00e3o pode reescrever slides automaticamente."
    ai_findings = [item for item in reviewed["findings"] if item["source"] == "IA"]
    assert len(ai_findings) == 1, ai_findings
    assert ai_findings[0]["slide"] == 1
finally:
    generation.make_client = original_make_client
    generation.request_json = original_request_json

# If the configured provider is unavailable, deterministic checks still return a report.
generation.make_client = lambda settings, progress=None: (_ for _ in ()).throw(RuntimeError("Servidor local indispon\u00edvel"))
try:
    fallback = quality_review.run_presentation_review(
        {"mode": "Local (IA integrada)"}, {"title": "Teste", "slides": [copy.deepcopy(base_slide)]}
    )
    assert fallback["ai_reviewed"] is False
    assert "Servidor local indispon\u00edvel" in fallback["ai_error"]
    assert isinstance(fallback["findings"], list)
finally:
    generation.make_client = original_make_client
    generation.request_json = original_request_json

print("QUALITY_REVIEW_AUTOMATIC_CHECKS_OK")
