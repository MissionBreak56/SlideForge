"""Testes do editor estrutural de slides e compatibilidade com projetos antigos."""
from PySide6.QtWidgets import QApplication

import main


app = QApplication.instance() or QApplication([])

plan = {
    "title": "Projeto de edição",
    "slides": [
        {
            "title": "Slide original",
            "section": "Contexto",
            "layout": "text_focus",
            "lead": "Abertura do slide original.",
            "blocks": [
                {
                    "heading": "Primeiro bloco",
                    "text": "Texto original do primeiro bloco.",
                    "custom_metadata": {"source_id": "source-01"},
                },
                {"heading": "Segundo bloco", "text": "Texto original do segundo bloco."},
            ],
            "bullets": [
                "Texto original do primeiro bloco.",
                "Texto original do segundo bloco.",
            ],
            "takeaway": "Mensagem final.",
        },
        {
            "title": "Projeto legado",
            "bullets": ["Contexto: Texto legado um.", "Consequência: Texto legado dois."],
            "notes": "Notas legadas.",
        },
    ],
}

editor = main.ProjectEditor(plan, {})
assert editor.block_list.count() == 2

editor.block_heading.setText("Primeiro bloco revisado")
editor.block_text.setPlainText("Texto editado individualmente.")
editor.block_list.setCurrentRow(1)
editor.move_block(-1)
editor.save_current()

original = plan["slides"][0]
assert original["blocks"][0]["heading"] == "Segundo bloco"
assert original["blocks"][1]["heading"] == "Primeiro bloco revisado"
assert original["blocks"][1]["custom_metadata"] == {"source_id": "source-01"}
assert original["bullets"] == [
    "Texto original do segundo bloco.",
    "Texto editado individualmente.",
]

editor.add_block()
assert editor.block_list.count() == 3
editor.block_heading.setText("Bloco temporário")
editor.block_text.setPlainText("Texto temporário.")
editor.remove_block()
assert editor.block_list.count() == 2

editor.duplicate_slide()
assert len(plan["slides"]) == 3
assert editor.current_index == 1
assert plan["slides"][1]["title"] == "Slide original (cópia)"
editor.block_text.setPlainText("Alteração exclusiva da cópia.")
editor.save_current()
assert plan["slides"][0]["blocks"][0]["text"] == "Texto original do segundo bloco."
assert plan["slides"][1]["blocks"][0]["text"] == "Alteração exclusiva da cópia."

editor.slide_list.setCurrentRow(2)
assert editor.block_list.count() == 2
editor.save_current()
legacy = plan["slides"][2]
assert [block["heading"] for block in legacy["blocks"]] == ["Contexto", "Consequência"]
assert legacy["bullets"] == ["Texto legado um.", "Texto legado dois."]
assert legacy["notes"] == "Notas legadas."

print("STRUCTURED_SLIDE_EDITOR_AND_LEGACY_COMPATIBILITY_OK")

limited_plan = {
    "slides": [{
        "title": "Limite de blocos",
        "blocks": [
            {"heading": f"Bloco {index}", "text": f"Texto {index}."}
            for index in range(1, 6)
        ],
    }]
}
limited_editor = main.ProjectEditor(limited_plan, {})
assert limited_editor.block_list.count() == 5
assert not limited_editor.block_add_button.isEnabled()
limited_editor.add_block()
assert len(limited_editor._editing_blocks) == 5

print("EDITOR_FIVE_BLOCK_LIMIT_OK")
