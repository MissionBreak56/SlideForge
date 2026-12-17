import tempfile
from pathlib import Path
import main
import pptx_export

bullet_texts = [
    "Primeiro conteúdo detalhado para esta apresentação.",
    "Segundo conteúdo detalhado para esta apresentação.",
    "Terceiro conteúdo detalhado para esta apresentação.",
    "Quarto conteúdo detalhado para esta apresentação.",
    "Quinto conteúdo detalhado para esta apresentação.",
]
for layout in ("four_cards", "split_text", "three_columns", "image_right", "image_left", "banner", "text_focus"):
    with tempfile.TemporaryDirectory() as temp_dir:
        target = Path(temp_dir) / f"{layout}.pptx"
        plan = {
            "title": "Teste visual",
            "subtitle": "Verificação de layouts com cinco tópicos",
            "theme": "Midnight",
            "depth": "Detalhado",
            "slides": [{
                "title": "Teste de distribuição",
                "section": "Validação",
                "bullets": bullet_texts,
                "layout": layout,
                "notes": "Notas do apresentador.",
            }],
        }
        main.make_pptx(plan, target, "Midnight")
        assert target.exists() and target.stat().st_size > 10000
        assert not target.with_name(target.name + ".tmp").exists()
        pptx_export._load_pptx()
        prs = pptx_export.Presentation(target)
        assert len(prs.slides) == 2  # cover + one content slide
print("PPTX_LAYOUTS_FIVE_ITEMS_OK")
