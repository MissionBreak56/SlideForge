"""Testes de exportação PDF 16:9, imagens, gráficos e referências."""
import tempfile
from pathlib import Path

from PIL import Image
from pypdf import PdfReader

from pdf_export import make_pdf


CHART = {
    "type": "bar",
    "title": "Resultados por trimestre",
    "categories": ["T1", "T2", "T3"],
    "series": [{"name": "Receita", "values": [12, 18, 15]}],
    "source_refs": [1],
}


with tempfile.TemporaryDirectory() as temp_dir:
    root = Path(temp_dir)
    picture = root / "slide-image.png"
    Image.new("RGB", (480, 240), (45, 90, 135)).save(picture, "PNG")

    plan = {
        "title": "SlideForge PDF",
        "subtitle": "Exportação vetorial e referências",
        "presentation_type": "Relatório",
        "depth": "Detalhado",
        "theme": "Midnight",
        "sources": [{
            "title": "Relatório estatístico de exemplo",
            "domain": "example.org",
            "url": "https://example.org/statistics",
            "snippet": "Valores publicados por trimestre usados no gráfico de resultados.",
        }],
        "slides": [
            {
                "title": "Resultados quantitativos",
                "section": "Indicadores",
                "layout": "text_focus",
                "lead": "Os dados mostram diferenças entre os períodos observados.",
                "blocks": [{
                    "heading": "Interpretação",
                    "text": "O terceiro trimestre recuou em relação ao segundo, mas permaneceu acima do primeiro.",
                }],
                "takeaway": "Compare os resultados considerando o período e a fonte original.",
                "chart": CHART,
            },
            {
                "title": "Imagem e explicação",
                "section": "Contexto",
                "layout": "image_right",
                "lead": "Imagem local preservada com proporção e créditos.",
                "image_path": str(picture),
                "image_credit": {
                    "title": "Imagem de teste",
                    "author": "Arquivo local",
                    "license": "Licença não informada",
                },
                "blocks": [
                    {"heading": "Primeiro ponto", "text": "Texto explicativo que permanece selecionável no PDF."},
                    {"heading": "Segundo ponto", "text": "Uma segunda explicação aparece em um bloco independente."},
                    {"heading": "Terceiro ponto", "text": "O conteúdo continua organizado no layout horizontal."},
                    {"heading": "Quarto ponto", "text": "O exportador conserva os demais campos do slide."},
                    {"heading": "Quinto ponto", "text": "O quinto bloco também deve continuar visível na página."},
                ],
                "takeaway": "A apresentação mantém texto e elementos vetoriais.",
            },
        ],
    }
    target = root / "apresentacao.pdf"
    saved = make_pdf(plan, target, "Midnight")
    assert saved == target and target.is_file()
    reader = PdfReader(str(saved))
    assert len(reader.pages) == 4, len(reader.pages)
    for page in reader.pages:
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        assert abs(width / height - 16 / 9) < 0.001
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "SlideForge PDF" in extracted
    assert "Resultados quantitativos" in extracted
    assert "Resultados por trimestre" in extracted
    assert "Dados: fontes [1]" in extracted
    assert "Imagem e explicação" in extracted
    assert "Quinto ponto" in extracted
    assert "Relatório estatístico de exemplo" in extracted
    assert reader.pages[2].get("/Resources").get("/XObject")
    annotations = reader.pages[3].get("/Annots")
    assert annotations and len(annotations) >= 1

    untouched = root / "existing.pdf"
    untouched.write_bytes(b"existing-file")
    try:
        make_pdf({"slides": []}, untouched)
    except ValueError:
        pass
    else:
        raise AssertionError("Projeto sem slides deveria ser rejeitado.")
    assert untouched.read_bytes() == b"existing-file"

print("PDF_EXPORT_16_9_CHART_IMAGE_SOURCES_ATOMIC_OK")
