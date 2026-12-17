import tempfile
from pathlib import Path

from PIL import Image

import main
import pptx_export


BLOCKS = [
    {
        "heading": "Contexto histórico",
        "text": (
            "Este primeiro bloco apresenta as condições sociais e econômicas que deram origem ao tema. "
            "Ele situa os acontecimentos no período correto e explica por que esse contexto importa."
        ),
    },
    {
        "heading": "Conhecimento técnico",
        "text": (
            "O segundo bloco descreve técnicas e conhecimentos aplicados no cotidiano. "
            "Um exemplo concreto ajuda o público a visualizar como esse saber funcionava na prática."
        ),
    },
    {
        "heading": "Transformações sociais",
        "text": (
            "Este bloco relaciona as mudanças provocadas pelo processo às pessoas e às instituições. "
            "A explicação destaca consequências que podem ser observadas ao longo do tempo."
        ),
    },
    {
        "heading": "Memória e legado",
        "text": (
            "O último bloco mostra como essas experiências permanecem na sociedade contemporânea. "
            "Ele conecta o conteúdo histórico a questões atuais sem reduzir sua complexidade."
        ),
    },
]
LEAD = (
    "O tema precisa ser compreendido a partir de seu contexto, dos conhecimentos envolvidos e "
    "das transformações que produziu na vida social."
)
TAKEAWAY = (
    "A ideia central é compreender o processo em sua complexidade, reconhecendo suas causas, "
    "seus protagonistas e os efeitos que continuam presentes."
)

LAYOUTS = (
    "image_right", "image_left", "banner", "three_columns",
    "four_cards", "text_focus", "split_text",
)
IMAGE_LAYOUTS = {"image_right", "image_left", "banner"}

for layout in LAYOUTS:
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        image_path = temp / "reference.jpg"
        Image.new("RGB", (1400, 900), (90, 75, 65)).save(image_path, "JPEG")
        target = temp / f"{layout}.pptx"
        slide_data = {
            "title": f"Composição {layout}",
            "section": "Teste editorial",
            "layout": layout,
            "lead": LEAD,
            "blocks": BLOCKS,
            "bullets": [item["text"] for item in BLOCKS],
            "takeaway": TAKEAWAY,
        }
        if layout in IMAGE_LAYOUTS:
            slide_data["image_path"] = str(image_path)
            slide_data["image_credit"] = {
                "title": "Imagem de teste",
                "author": "Autor de teste",
                "license": "CC BY 4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "source_url": "https://commons.wikimedia.org/",
            }
        plan = {
            "title": "Teste do padrão editorial",
            "subtitle": "Conteúdo em blocos, parágrafo de abertura e síntese",
            "presentation_type": "Aula / conteúdo didático",
            "depth": "Detalhado",
            "slides": [slide_data],
            "sources": [],
        }
        main.make_pptx(plan, target, "Editorial")
        assert target.exists() and target.stat().st_size > 10000
        assert not target.with_name(target.name + ".tmp").exists()
        pptx_export._load_pptx()
        prs = pptx_export.Presentation(target)
        assert len(prs.slides) == 2
        content_slide = prs.slides[1]
        text = "\n".join(
            shape.text for shape in content_slide.shapes
            if getattr(shape, "has_text_frame", False)
        )
        assert f"Composição {layout}" in text
        assert LEAD[:50] in text
        assert TAKEAWAY[:45] in text
        assert "Contexto histórico" in text
        assert "Transformações sociais" in text
        pictures = [shape for shape in content_slide.shapes if shape.shape_type == 13]
        if layout in IMAGE_LAYOUTS:
            assert pictures, layout
            assert "CC BY 4.0" in text
            credit_shape = next(
                shape for shape in content_slide.shapes
                if getattr(shape, "has_text_frame", False)
                and shape.text.startswith("Imagem:")
            )
            credit_runs = credit_shape.text_frame.paragraphs[0].runs
            assert credit_runs[0].hyperlink.address == "https://commons.wikimedia.org/"
            assert credit_runs[1].hyperlink.address == "https://creativecommons.org/licenses/by/4.0/"
        else:
            assert not pictures, layout

# Projects saved before the editorial update still open and export.
with tempfile.TemporaryDirectory() as temp_dir:
    target = Path(temp_dir) / "legacy.pptx"
    legacy = {
        "title": "Projeto antigo",
        "subtitle": "Compatibilidade",
        "slides": [{
            "title": "Conteúdo legado",
            "section": "Antigo",
            "layout": "cards",
            "bullets": [
                "Primeiro ponto explicativo com contexto suficiente para leitura.",
                "Segundo ponto com outro fato e uma consequência relevante.",
                "Terceiro ponto que apresenta um exemplo direto.",
                "Quarto ponto que fecha a sequência de ideias.",
            ],
            "notes": "Esta é a mensagem final de uma versão anterior.",
        }],
    }
    main.make_pptx(legacy, target, "Editorial")
    prs = pptx_export.Presentation(target)
    assert len(prs.slides) == 2
    assert "Conteúdo legado" in "\n".join(
        shape.text for shape in prs.slides[1].shapes
        if getattr(shape, "has_text_frame", False)
    )

print("EDITORIAL_LAYOUTS_AND_LEGACY_COMPATIBILITY_OK")
