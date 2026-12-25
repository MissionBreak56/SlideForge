"""Catálogo de modelos declarativos de apresentação, sem execução de código externo."""
import json
import re
from pathlib import Path

from storage import APP_DIR

SUPPORTED_LAYOUTS = (
    "image_right", "image_left", "banner", "three_columns",
    "four_cards", "text_focus", "split_text",
)
BUNDLED_CATALOG = Path(__file__).with_name("presentation_templates.json")
USER_TEMPLATE_DIR = APP_DIR / "templates"
DEFAULT_TEMPLATE_ID = "aula-didatica"
MAX_TEMPLATE_FILE_BYTES = 128 * 1024
_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{1,48}$")


class TemplateValidationError(ValueError):
    """Modelo declarativo inválido ou inseguro."""


def _string(value, field, limit, required=True):
    value = str(value or "").strip()
    if required and not value:
        raise TemplateValidationError(f"O campo '{field}' é obrigatório.")
    if len(value) > limit:
        raise TemplateValidationError(f"O campo '{field}' excede {limit} caracteres.")
    return value


def normalize_template(raw, custom=False):
    if not isinstance(raw, dict):
        raise TemplateValidationError("Cada modelo precisa ser um objeto JSON.")
    template_id = _string(raw.get("id"), "id", 50)
    if custom and not template_id.startswith("custom-"):
        template_id = "custom-" + template_id
    if not _ID_PATTERN.fullmatch(template_id):
        raise TemplateValidationError(
            "O identificador deve usar somente letras minúsculas, números, ponto, hífen ou sublinhado."
        )

    name = _string(raw.get("name"), "name", 80)
    description = _string(raw.get("description"), "description", 240)
    presentation_type = _string(
        raw.get("presentation_type") or name, "presentation_type", 100
    )
    outline_guidance = _string(raw.get("outline_guidance"), "outline_guidance", 1800)
    slide_guidance = _string(raw.get("slide_guidance"), "slide_guidance", 1800)
    sequence = raw.get("sequence")
    if not isinstance(sequence, list) or not 2 <= len(sequence) <= 8:
        raise TemplateValidationError("A sequência deve conter de 2 a 8 etapas.")
    sequence = [_string(item, "sequence", 100) for item in sequence]

    allowed_layouts = raw.get("allowed_layouts")
    if not isinstance(allowed_layouts, list):
        raise TemplateValidationError("allowed_layouts precisa ser uma lista.")
    allowed = []
    for item in allowed_layouts:
        value = str(item or "").strip()
        if value not in SUPPORTED_LAYOUTS:
            raise TemplateValidationError(f"Layout não suportado: {value or '(vazio)'}.")
        if value not in allowed:
            allowed.append(value)
    if not allowed:
        raise TemplateValidationError("O modelo precisa permitir ao menos um layout.")

    layout_sequence = raw.get("layout_sequence") or allowed
    if not isinstance(layout_sequence, list) or not layout_sequence:
        raise TemplateValidationError("layout_sequence precisa conter layouts.")
    ordered = []
    for item in layout_sequence:
        value = str(item or "").strip()
        if value not in allowed:
            raise TemplateValidationError(
                f"O layout '{value}' da sequência não consta em allowed_layouts."
            )
        ordered.append(value)
    if len(ordered) > 24:
        raise TemplateValidationError("A sequência visual não pode exceder 24 posições.")
    try:
        version = int(raw.get("version", 1) or 1)
    except (TypeError, ValueError) as exc:
        raise TemplateValidationError("A versão do modelo precisa ser um número inteiro.") from exc

    return {
        "id": template_id,
        "name": name,
        "presentation_type": presentation_type,
        "description": description,
        "outline_guidance": outline_guidance,
        "slide_guidance": slide_guidance,
        "sequence": sequence,
        "allowed_layouts": allowed,
        "layout_sequence": ordered,
        "version": max(1, min(100, version)),
    }


def _read_catalog(path, custom=False):
    try:
        if path.stat().st_size > MAX_TEMPLATE_FILE_BYTES:
            raise TemplateValidationError("Arquivo de modelos excede o limite de 128 KB.")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except TemplateValidationError:
        raise
    except Exception as exc:
        raise TemplateValidationError(f"Não foi possível ler {path.name}: {exc}") from exc

    if isinstance(data, dict) and isinstance(data.get("templates"), list):
        if data.get("schema_version", 1) != 1:
            raise TemplateValidationError("Versão de catálogo não suportada.")
        raw_templates = data["templates"]
    elif isinstance(data, dict):
        raw_templates = [data]
    else:
        raise TemplateValidationError("O arquivo precisa conter um modelo ou uma lista 'templates'.")

    if not raw_templates or len(raw_templates) > 30:
        raise TemplateValidationError("O catálogo deve conter de 1 a 30 modelos.")
    return [normalize_template(item, custom=custom) for item in raw_templates]


def _fallback_template():
    return {
        "id": DEFAULT_TEMPLATE_ID,
        "name": "Aula / conteúdo didático",
        "presentation_type": "Aula / conteúdo didático",
        "description": "Modelo básico de apresentação didática.",
        "outline_guidance": "Apresente contexto, conceitos, exemplos e síntese em progressão lógica.",
        "slide_guidance": "Explique o foco com clareza e use exemplos pertinentes.",
        "sequence": ["Contexto", "Desenvolvimento", "Síntese"],
        "allowed_layouts": list(SUPPORTED_LAYOUTS),
        "layout_sequence": ["image_right", "three_columns", "four_cards", "text_focus"],
        "version": 1,
    }


def list_templates():
    """Carrega os modelos internos e as extensões JSON do usuário; ignora arquivos inválidos."""
    templates = []
    try:
        templates.extend(_read_catalog(BUNDLED_CATALOG, custom=False))
    except Exception:
        pass
    if not templates:
        templates = [_fallback_template()]

    known = {item["id"] for item in templates}
    try:
        USER_TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
        custom_files = sorted(USER_TEMPLATE_DIR.glob("*.json"), key=lambda item: item.name.casefold())
    except OSError:
        custom_files = []

    for path in custom_files:
        try:
            for template in _read_catalog(path, custom=True):
                if template["id"] not in known:
                    templates.append(template)
                    known.add(template["id"])
        except Exception:
            continue
    return templates


def resolve_template(template_id=None, presentation_type=None, snapshot=None):
    """Resolve pela configuração salva, identificador novo ou rótulo dos projetos antigos."""
    if isinstance(snapshot, dict):
        try:
            return normalize_template(
                snapshot, custom=str(snapshot.get("id", "")).startswith("custom-")
            )
        except Exception:
            pass

    available = list_templates()
    wanted_id = str(template_id or "").strip()
    if wanted_id:
        match = next((item for item in available if item["id"] == wanted_id), None)
        if match:
            return match

    wanted_type = str(presentation_type or "").strip().casefold()
    if wanted_type:
        match = next(
            (item for item in available
             if item["presentation_type"].casefold() == wanted_type
             or item["name"].casefold() == wanted_type),
            None,
        )
        if match:
            return match
    return next((item for item in available if item["id"] == DEFAULT_TEMPLATE_ID), available[0])


def template_for_position(template, position, total):
    sequence = template.get("sequence") or ["Contexto", "Desenvolvimento", "Síntese"]
    index = max(
        0,
        min(len(sequence) - 1, int((max(1, position) - 1) * len(sequence) / max(1, total))),
    )
    return sequence[index]


def layout_for_position(template, zero_index):
    sequence = (
        template.get("layout_sequence")
        or template.get("allowed_layouts")
        or list(SUPPORTED_LAYOUTS)
    )
    return sequence[max(0, int(zero_index)) % len(sequence)]


def import_template_file(source_path):
    """Importa JSON declarativo para ~/.slideforge/templates, sem executar conteúdo."""
    source = Path(source_path).expanduser()
    if not source.is_file():
        raise TemplateValidationError("O arquivo selecionado não existe.")
    templates = _read_catalog(source, custom=True)
    if len(templates) != 1:
        raise TemplateValidationError("Importe um arquivo JSON com exatamente um modelo.")
    template = templates[0]
    USER_TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    destination = USER_TEMPLATE_DIR / f"{template['id']}.json"
    if destination.exists():
        raise TemplateValidationError(
            f"Já existe um modelo com o identificador '{template['id']}'. Altere o id no JSON."
        )
    destination.write_text(
        json.dumps(template, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return template
