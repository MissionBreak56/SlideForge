"""Testes do catálogo declarativo, importação segura e integração com o roteiro."""
import json
import tempfile
from pathlib import Path

import generation
import main
import presentation_templates as catalog
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

templates = catalog.list_templates()
assert len(templates) >= 6
assert len({item["id"] for item in templates}) == len(templates)
assert all(item["layout_sequence"] for item in templates)
assert all(
    set(item["layout_sequence"]).issubset(set(item["allowed_layouts"]))
    for item in templates
)

# Resolução por rótulo antigo preserva projetos 2.8.0 e anteriores.
legacy = catalog.resolve_template(presentation_type="Linha do tempo")
assert legacy["id"] == "linha-do-tempo"
assert catalog.resolve_template(template_id="inexistente")["id"] == catalog.DEFAULT_TEMPLATE_ID
timeline = catalog.resolve_template(template_id="linha-do-tempo")

# A cópia salva no projeto prevalece sobre uma versão posterior do catálogo.
saved_snapshot = {
    **timeline,
    "name": "Nome preservado no projeto",
}
assert (
    catalog.resolve_template(snapshot=saved_snapshot)["name"]
    == "Nome preservado no projeto"
)

# O JSON Schema de roteiro contém somente layouts permitidos pelo modelo.
timeline_schema = generation.outline_chunk_json_schema(4, timeline["allowed_layouts"])
enum = timeline_schema["properties"]["slides"]["items"]["properties"]["layout"]["enum"]
assert enum == timeline["allowed_layouts"]
assert generation.outline_chunk_json_schema(3)["properties"]["slides"]["minItems"] == 3

# Sequência visual é determinística e cíclica para qualquer quantidade de slides.
model = catalog.resolve_template(template_id="executiva")
assert [catalog.layout_for_position(model, i) for i in range(7)] == [
    "text_focus", "four_cards", "split_text", "three_columns",
    "four_cards", "text_focus", "four_cards",
]
assert catalog.template_for_position(model, 1, 12) == model["sequence"][0]
assert catalog.template_for_position(model, 12, 12) == model["sequence"][-1]

# Importação de modelos personalizados aceita apenas estrutura declarativa validada.
with tempfile.TemporaryDirectory() as temp:
    temp_path = Path(temp)
    previous_dir = catalog.USER_TEMPLATE_DIR
    catalog.USER_TEMPLATE_DIR = temp_path / "templates"
    try:
        source = temp_path / "meu-modelo.json"
        custom = {
            "id": "meu-modelo",
            "name": "Modelo personalizado",
            "description": "Modelo de teste com sequência e layouts próprios.",
            "presentation_type": "Modelo personalizado",
            "outline_guidance": "Contextualize, compare e conclua.",
            "slide_guidance": "Explique cada etapa com uma evidência.",
            "sequence": ["Contexto", "Comparação", "Síntese"],
            "allowed_layouts": ["text_focus", "split_text"],
            "layout_sequence": ["text_focus", "split_text"],
        }
        source.write_text(json.dumps(custom, ensure_ascii=False), encoding="utf-8")
        installed = catalog.import_template_file(source)
        assert installed["id"] == "custom-meu-modelo"
        assert (
            catalog.resolve_template(template_id="custom-meu-modelo")["name"]
            == "Modelo personalizado"
        )

        invalid = temp_path / "invalid.json"
        invalid.write_text(json.dumps({
            **custom, "id": "../escape", "layout_sequence": ["python"]
        }), encoding="utf-8")
        try:
            catalog.import_template_file(invalid)
            raise AssertionError("Modelo com identificador inseguro deveria ser rejeitado.")
        except catalog.TemplateValidationError:
            pass

        oversized = temp_path / "oversized.json"
        oversized.write_text(" " * (catalog.MAX_TEMPLATE_FILE_BYTES + 1), encoding="utf-8")
        try:
            catalog.import_template_file(oversized)
            raise AssertionError("Arquivo acima do limite deveria ser rejeitado.")
        except catalog.TemplateValidationError:
            pass
    finally:
        catalog.USER_TEMPLATE_DIR = previous_dir

# A validação do conteúdo mantém o layout exato definido no roteiro.
layout_data = {"slides": [{
    "title": "Título de teste",
    "layout": "four_cards",
    "blocks": [
        {"heading": f"Bloco {i}", "text": "Texto de conteúdo para validar a composição editorial."}
        for i in range(3)
    ],
    "lead": "Contexto editorial para validar a estrutura do slide.",
    "takeaway": "A estrutura do modelo prevalece sobre a sugestão do gerador.",
}]}
generation.validate_slide_batch(
    layout_data,
    [{"title": "Título de teste", "layout": "text_focus"}],
    "Equilibrado",
    final_attempt=True,
)
assert layout_data["slides"][0]["layout"] == "text_focus"

# A tela oferece o catálogo e grava o identificador selecionado no payload.
page = main.CreatePage({})
assert page.presentation_type.count() >= 6
page.presentation_type.setCurrentIndex(page.presentation_type.findData("linha-do-tempo"))
assert page.presentation_type.currentData() == "linha-do-tempo"
assert "cronológica" in page.template_description.text().casefold()
captured = []
page.generate_requested.connect(captured.append)
page.topic.setText("Mudanças econômicas no Brasil")
page.request_generate()
assert captured and captured[0]["template_id"] == "linha-do-tempo"
assert captured[0]["presentation_type"] == "Linha do tempo"

print("DECLARATIVE_TEMPLATES_OK")
