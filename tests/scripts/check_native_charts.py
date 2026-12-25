"""Validação de dados numéricos e exportação de gráficos editáveis."""
import tempfile
from pathlib import Path

from pptx.enum.shapes import MSO_SHAPE_TYPE

import pptx_export
from charts import normalize_chart_data
from generation import slide_content_json_schema


BAR = {
    "type": "bar",
    "title": "Receita por trimestre",
    "categories": ["T1", "T2", "T3"],
    "series": [{"name": "Receita", "values": [10, 15, 12]}],
    "source_refs": [1],
}

assert normalize_chart_data(None) is None
assert normalize_chart_data(BAR, source_count=1)["series"][0]["values"] == [10, 15, 12]
schema = slide_content_json_schema(3)
chart_schema = schema["properties"]["slides"]["items"]["properties"]["chart"]
assert len(chart_schema["anyOf"]) == 2
assert chart_schema["anyOf"][1] == {"type": "null"}

for invalid in (
    {**BAR, "source_refs": []},
    {**BAR, "source_refs": [2]},
    {**BAR, "series": [{"name": "Receita", "values": [1, 2]}]},
    {**BAR, "series": [{"name": "Receita", "values": [1, float("nan"), 3]}]},
    {**BAR, "type": "scatter"},
    {
        "type": "pie", "title": "Partes", "categories": ["A", "B"],
        "series": [{"name": "Total", "values": [0, 0]}], "source_refs": [1],
    },
):
    try:
        normalize_chart_data(invalid, source_count=1)
    except ValueError:
        pass
    else:
        raise AssertionError(f"Gráfico inválido aceito: {invalid!r}")

for chart_type, series in (
    ("bar", BAR["series"]),
    ("line", [{"name": "Série A", "values": [2, 4, 3]}, {"name": "Série B", "values": [1, 3, 5]}]),
    ("pie", [{"name": "Participação", "values": [60, 25, 15]}]),
):
    chart_data = {**BAR, "type": chart_type, "series": series}
    with tempfile.TemporaryDirectory() as temp_dir:
        target = Path(temp_dir) / f"{chart_type}.pptx"
        plan = {
            "title": "Teste de gráficos",
            "subtitle": "Gráficos nativos",
            "slides": [{
                "title": "Evidências quantitativas",
                "section": "Resultados",
                "layout": "text_focus",
                "lead": "Comparação quantitativa baseada em números citados nas fontes.",
                "blocks": [{
                    "heading": "Leitura",
                    "text": "Os valores apresentam diferenças observáveis entre as categorias.",
                }],
                "takeaway": "Os dados devem ser interpretados com o contexto e as limitações da fonte.",
                "chart": chart_data,
            }],
        }
        pptx_export.make_pptx(plan, target, "Midnight")
        prs = pptx_export.Presentation(target)
        chart_shapes = [
            shape for shape in prs.slides[1].shapes
            if shape.shape_type == MSO_SHAPE_TYPE.CHART
        ]
        assert len(chart_shapes) == 1
        chart = chart_shapes[0].chart
        assert chart.chart_title.text_frame.text == chart_data["title"]
        assert len(chart.series) == len(series)
        text = "\n".join(
            shape.text for shape in prs.slides[1].shapes
            if getattr(shape, "has_text_frame", False)
        )
        assert "Dados: fontes [1]" in text

print("CHART_VALIDATION_AND_NATIVE_PPTX_OK")
