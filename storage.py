"""Configurações do usuário e armazenamento de projetos."""
import json
import re
import time
import uuid
from datetime import datetime
from pathlib import Path

APP_NAME = "SlideForge"
APP_DIR = Path.home() / ".slideforge"
SETTINGS = APP_DIR / "settings.json"
PROJECTS_DIR = APP_DIR / "projects"
ASSETS_DIR = APP_DIR / "assets"


KEY_SERVICE = "SlideForge"
KEY_USER = "api_key"


def _keyring():
    """Módulo keyring (Windows Credential Manager) ou None se indisponível."""
    try:
        import keyring
        return keyring
    except Exception:
        return None


def _read_secret():
    ring = _keyring()
    if ring is None:
        return None
    try:
        return ring.get_password(KEY_SERVICE, KEY_USER)
    except Exception:
        return None


def _write_secret(value):
    """Guarda (ou apaga) a chave no cofre do sistema. Retorna True se o cofre foi usado."""
    ring = _keyring()
    if ring is None:
        return False
    try:
        if value:
            ring.set_password(KEY_SERVICE, KEY_USER, value)
        else:
            try:
                ring.delete_password(KEY_SERVICE, KEY_USER)
            except Exception:
                pass
        return True
    except Exception:
        return False


def load_settings():
    try:
        settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:
        settings = {}
    if not isinstance(settings, dict):
        settings = {}
    if str(settings.get("mode", "")).startswith("Local"):
        # Keep the last API model identifier while local mode is selected.
        # The visible local model name is derived from model_path in SettingsPage.
        settings.update({"mode": "Local (IA integrada)", "url": "", "key": ""})
    settings.setdefault("mode", "Local (IA integrada)")
    settings.setdefault("url", "")
    settings.setdefault("model", "Qwen2.5-7B-Instruct (Q4_K_M)")
    legacy_key = str(settings.get("key", "") or "")
    settings["key"] = legacy_key
    if not str(settings["mode"]).startswith("Local"):
        stored = _read_secret()
        if stored:
            settings["key"] = stored
        elif legacy_key and _write_secret(legacy_key):
            # Migra a chave que estava em texto puro no settings.json para o cofre do sistema.
            try:
                SETTINGS.write_text(
                    json.dumps({**settings, "key": ""}, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            except OSError:
                pass
    settings.setdefault("theme", "Editorial")
    settings.setdefault("ui_theme", "light")
    settings.setdefault("inference_backend", "CPU")
    settings.setdefault("gpu_layers", 8)
    settings.setdefault("ctx_size", 8192)
    settings.setdefault("model_path", "")
    settings.setdefault("searxng_url", "")
    return settings

def save_settings(settings):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    data = dict(settings)
    secret = str(data.get("key", "") or "")
    if _write_secret(secret):
        data["key"] = ""
    SETTINGS.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def clean_name(value):
    value = re.sub(r"[^\w -]", "", str(value), flags=re.UNICODE).strip()
    return (value[:70] or "Apresentacao").replace(" ", "_")


def import_local_image(source_path, max_bytes=20 * 1024 * 1024, max_pixels=40_000_000):
    """Valida e copia uma imagem escolhida pelo usuário para os assets do SlideForge."""
    from PIL import Image, ImageOps

    source = Path(source_path).expanduser()
    if not source.is_file():
        raise ValueError("O arquivo de imagem selecionado não existe.")
    if source.stat().st_size <= 0 or source.stat().st_size > max_bytes:
        raise ValueError("A imagem precisa ter até 20 MB.")
    try:
        with Image.open(source) as probe:
            image_format = str(probe.format or "").upper()
            width, height = probe.size
            if image_format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("Formato não suportado. Use JPG, PNG ou WebP.")
            if width < 1 or height < 1 or width * height > max_pixels:
                raise ValueError("A resolução da imagem excede o limite de 40 megapixels.")
            probe.verify()
        with Image.open(source) as opened:
            image = ImageOps.exif_transpose(opened).copy()
        if image_format == "JPEG":
            image = image.convert("RGB")
            suffix, save_format = ".jpg", "JPEG"
        elif image_format == "PNG":
            suffix, save_format = ".png", "PNG"
        elif image.mode in {"RGBA", "LA"}:
            suffix, save_format = ".png", "PNG"
        else:
            image = image.convert("RGB")
            suffix, save_format = ".jpg", "JPEG"
        ASSETS_DIR.mkdir(parents=True, exist_ok=True)
        destination = ASSETS_DIR / f"local-{uuid.uuid4().hex}{suffix}"
        try:
            if save_format == "JPEG":
                image.save(destination, format=save_format, quality=92, optimize=True)
            else:
                image.save(destination, format=save_format, optimize=True)
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        finally:
            image.close()
        return str(destination)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Não foi possível validar a imagem: {exc}") from exc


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


def prune_unused_assets(min_age_seconds=3600):
    """Apaga imagens baixadas que nenhum projeto salvo referencia (e com mais de 1 hora).

    Qualquer dúvida na leitura de um projeto cancela a limpeza, para nunca apagar imagem em uso.
    """
    removed = 0
    try:
        if not ASSETS_DIR.is_dir():
            return 0
        referenced = set()
        if PROJECTS_DIR.is_dir():
            for path in PROJECTS_DIR.glob("*.json"):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    return 0
                for slide in data.get("slides", []) if isinstance(data, dict) else []:
                    if isinstance(slide, dict) and slide.get("image_path"):
                        referenced.add(str(Path(str(slide["image_path"]).strip()).resolve()).casefold())
        now = time.time()
        for file in ASSETS_DIR.iterdir():
            if not file.is_file() or file.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            if str(file.resolve()).casefold() in referenced:
                continue
            if now - file.stat().st_mtime < min_age_seconds:
                continue
            file.unlink(missing_ok=True)
            removed += 1
    except Exception:
        return removed
    return removed
