"""Validação de dados para gráficos editáveis no PowerPoint."""
import math

CHART_TYPES = {"bar", "line", "pie"}
MAX_CATEGORIES = 8
MAX_SERIES = 3
MAX_ABS_VALUE = 1_000_000_000


def normalize_chart_data(raw, source_count=None):
    """Valida um gráfico sem estimar, completar ou inventar valores."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("O gráfico precisa ser um objeto ou null.")
    chart_type = str(raw.get("type", "")).strip().lower()
    if chart_type not in CHART_TYPES:
        raise ValueError("Tipo de gráfico não suportado.")
    title = str(raw.get("title", "") or "").strip()[:100]
    categories = raw.get("categories")
    series = raw.get("series")
    source_refs = raw.get("source_refs")
    if not title:
        raise ValueError("O gráfico precisa de um título.")
    if not isinstance(categories, list) or not 2 <= len(categories) <= MAX_CATEGORIES:
        raise ValueError("O gráfico deve conter de 2 a 8 categorias.")
    categories = [str(value or "").strip()[:70] for value in categories]
    if any(not value for value in categories):
        raise ValueError("As categorias do gráfico não podem ficar vazias.")
    if not isinstance(series, list) or not 1 <= len(series) <= MAX_SERIES:
        raise ValueError("O gráfico deve conter de 1 a 3 séries.")
    normalized_series = []
    for index, item in enumerate(series, 1):
        if not isinstance(item, dict):
            raise ValueError(f"A série {index} precisa ser um objeto.")
        name, values = str(item.get("name", "") or "").strip()[:60], item.get("values")
        if not name:
            raise ValueError(f"A série {index} precisa de um nome.")
        if not isinstance(values, list) or len(values) != len(categories):
            raise ValueError(f"A série {index} precisa ter um valor para cada categoria.")
        normalized_values = []
        for value in values:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"A série {index} contém um valor que não é numérico.")
            number = float(value)
            if not math.isfinite(number) or abs(number) > MAX_ABS_VALUE:
                raise ValueError(f"A série {index} contém um valor fora do limite permitido.")
            normalized_values.append(int(number) if number.is_integer() else round(number, 3))
        normalized_series.append({"name": name, "values": normalized_values})
    if chart_type == "pie":
        if len(normalized_series) != 1:
            raise ValueError("Gráficos de pizza aceitam somente uma série.")
        values = normalized_series[0]["values"]
        if any(value < 0 for value in values) or sum(values) <= 0:
            raise ValueError("Gráficos de pizza exigem valores não negativos e soma maior que zero.")
    if not isinstance(source_refs, list) or not 1 <= len(source_refs) <= 8:
        raise ValueError("O gráfico precisa indicar ao menos uma fonte numérica.")
    refs = []
    for value in source_refs:
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("As referências do gráfico precisam ser números inteiros positivos.")
        if source_count is not None and value > source_count:
            raise ValueError(f"A fonte [{value}] do gráfico não existe no projeto.")
        if value not in refs:
            refs.append(value)
    return {
        "type": chart_type, "title": title, "categories": categories,
        "series": normalized_series, "source_refs": refs,
    }
