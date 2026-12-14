"""Configurações do usuário e armazenamento de projetos."""
import json
import re
from datetime import datetime
from pathlib import Path

APP_NAME = "SlideForge"
APP_DIR = Path.home() / ".slideforge"
SETTINGS = APP_DIR / "settings.json"
PROJECTS_DIR = APP_DIR / "projects"


def load_settings():
    try:
        settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:
        settings = {}
    if str(settings.get("mode", "")).startswith("Local"):
        settings.update({"mode": "Local (IA integrada)", "url": "", "model": "Qwen2.5-7B-Instruct (Q4_K_M)", "key": ""})
    settings.setdefault("mode", "Local (IA integrada)")
    settings.setdefault("url", "")
    settings.setdefault("model", "Qwen2.5-7B-Instruct (Q4_K_M)")
    settings.setdefault("key", "")
    settings.setdefault("theme", "Midnight")
    settings.setdefault("ui_theme", "light")
    settings.setdefault("inference_backend", "CPU")
    settings.setdefault("gpu_layers", 8)
    return settings

def save_settings(settings):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")

def clean_name(value):
    value = re.sub(r"[^\w -]", "", str(value), flags=re.UNICODE).strip()
    return (value[:70] or "Apresentacao").replace(" ", "_")


def save_project(plan, path=None):
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    if path is None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = PROJECTS_DIR / f"{clean_name(plan.get('title', 'Projeto'))}-{stamp}.json"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    payload = json.dumps(plan, ensure_ascii=False, indent=2)
    temporary.write_text(payload, encoding="utf-8")
    temporary.replace(path)
    return path


def save_edited_project(plan):
    recovery_path = plan.pop("_checkpoint_path", None)
    draft_path = plan.pop("_draft_path", None)
    plan.pop("generation_error", None)
    saved = save_project(plan)
    for previous_path in (recovery_path, draft_path):
        if previous_path:
            try:
                candidate = Path(previous_path)
                if candidate != saved:
                    candidate.unlink(missing_ok=True)
            except Exception:
                pass
    return saved


def load_project(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Não foi possível ler o projeto: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("slides"), list):
        raise ValueError("O arquivo não contém um projeto SlideForge válido.")
    if not data["slides"]:
        raise ValueError("O projeto não contém slides.")
    for index, slide in enumerate(data["slides"], 1):
        if not isinstance(slide, dict):
            raise ValueError(f"O slide {index} está corrompido.")
        if not isinstance(slide.get("bullets", []), list):
            slide["bullets"] = []
        slide.setdefault("title", f"Slide {index}")
        slide.setdefault("section", "")
        slide.setdefault("notes", "")
        slide.setdefault("layout", "standard")
    if not isinstance(data.get("sources", []), list):
        data["sources"] = []
    data.setdefault("depth", "Detalhado")
    data.setdefault("theme", "Midnight")
    data.setdefault("research_status", "unknown")
    return data
