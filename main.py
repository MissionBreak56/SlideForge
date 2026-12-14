import sys, json, re, math, traceback
from pathlib import Path
from datetime import datetime
from collections import Counter

from PySide6.QtCore import QThread, Signal, Qt, QSize
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPen, QBrush, QColor, QLinearGradient, QPainterPath, QFont, QAction
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox, QPushButton,
    QFileDialog, QMessageBox, QDialog, QListWidget, QListWidgetItem, QSplitter,
    QScrollArea, QCheckBox, QFrame, QStackedWidget, QProgressBar, QGridLayout,
    QButtonGroup, QRadioButton, QSizePolicy, QAbstractItemView,
    QSystemTrayIcon, QMenu
)
from local_ai import ensure_local_server, stop_local_server, list_gpu_devices
from web_search import search_web

APP_NAME = "SlideForge"
APP_DIR = Path.home() / ".slideforge"
SETTINGS = APP_DIR / "settings.json"
PROJECTS_DIR = APP_DIR / "projects"

THEMES = {
    "Midnight": {
        "bg": "F4F6FA", "ink": "172238", "accent": "6C63FF", "secondary": "21A6A1",
        "card": "FFFFFF", "muted": "748094", "line": "E1E6EF", "cover": "111A2E",
        "cover_soft": "263653"
    },
    "Editorial": {
        "bg": "F7F4EF", "ink": "292B32", "accent": "B65045", "secondary": "D7A45B",
        "card": "FFFFFF", "muted": "79746E", "line": "E8E0D5", "cover": "28252B",
        "cover_soft": "4A3438"
    },
    "Aurora": {
        "bg": "F1F8F8", "ink": "15343A", "accent": "0D9488", "secondary": "6574CD",
        "card": "FFFFFF", "muted": "648087", "line": "D7E8E8", "cover": "102F35",
        "cover_soft": "1D5356"
    },
    "Minimal": {
        "bg": "FFFFFF", "ink": "202124", "accent": "52525B", "secondary": "A1A1AA",
        "card": "F7F7F8", "muted": "71717A", "line": "E4E4E7", "cover": "18181B",
        "cover_soft": "3F3F46"
    },
    "Oceanic": {
        "bg": "EFF7FA", "ink": "143047", "accent": "087EAA", "secondary": "36B7A6",
        "card": "FFFFFF", "muted": "607D8B", "line": "D4E5EC", "cover": "102A43",
        "cover_soft": "1C4966"
    },
    "Terracota": {
        "bg": "FAF3EE", "ink": "3D2924", "accent": "B6533C", "secondary": "D49A62",
        "card": "FFFFFF", "muted": "8B6E62", "line": "E9D8CE", "cover": "35221F",
        "cover_soft": "684036"
    },
    "Esmeralda": {
        "bg": "F0F7F2", "ink": "173B2D", "accent": "16865D", "secondary": "A5C96B",
        "card": "FFFFFF", "muted": "688274", "line": "D7E8DC", "cover": "103328",
        "cover_soft": "245A45"
    },
    "Sunset": {
        "bg": "FFF6F0", "ink": "39253F", "accent": "D65A75", "secondary": "F0A34A",
        "card": "FFFFFF", "muted": "896C83", "line": "F0DCE0", "cover": "32213B",
        "cover_soft": "6C3454"
    },
    "Blueprint": {
        "bg": "F1F5FC", "ink": "172C52", "accent": "2864C7", "secondary": "44A7C8",
        "card": "FFFFFF", "muted": "637A9B", "line": "D8E2F2", "cover": "13284B",
        "cover_soft": "244B7A"
    },
    "Lavanda": {
        "bg": "F7F4FC", "ink": "30274A", "accent": "8064C8", "secondary": "C18BBF",
        "card": "FFFFFF", "muted": "796E91", "line": "E5DDF1", "cover": "2D2347",
        "cover_soft": "514071"
    },
}
DEPTH_RULES = {
    # Calibrated for the integrated 7B model: concise, readable slide text is
    # paired with progressively richer presenter notes at higher depths.
    "Equilibrado": {
        "bullets": 3, "min": 3, "max": 26, "target": "8 a 16 palavras",
        "notes": "pelo menos 8 palavras em 1 frase completa",
        "notes_min_words": 8, "notes_min_sentences": 1,
    },
    "Detalhado": {
        "bullets": 4, "min": 4, "max": 36, "target": "10 a 20 palavras",
        "notes": "pelo menos 18 palavras em 2 frases completas",
        "notes_min_words": 18, "notes_min_sentences": 2,
    },
    "Aprofundado": {
        "bullets": 4, "min": 5, "max": 44, "target": "12 a 24 palavras",
        "notes": "pelo menos 30 palavras em 3 frases completas",
        "notes_min_words": 30, "notes_min_sentences": 3,
    },
}

def qcolor(value):
    return QColor("#" + str(value).replace("#", ""))

Presentation = Inches = Pt = RGBColor = MSO_SHAPE = None
PP_ALIGN = MSO_ANCHOR = MSO_AUTO_SIZE = None

def _load_pptx():
    global Presentation, Inches, Pt, RGBColor, MSO_SHAPE
    global PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
    if Presentation is not None:
        return
    from pptx import Presentation as _Presentation
    from pptx.util import Inches as _Inches, Pt as _Pt
    from pptx.dml.color import RGBColor as _RGBColor
    from pptx.enum.shapes import MSO_SHAPE as _MSO_SHAPE
    from pptx.enum.text import PP_ALIGN as _PP_ALIGN, MSO_ANCHOR as _MSO_ANCHOR
    from pptx.enum.text import MSO_AUTO_SIZE as _MSO_AUTO_SIZE
    Presentation, Inches, Pt, RGBColor = _Presentation, _Inches, _Pt, _RGBColor
    MSO_SHAPE, PP_ALIGN, MSO_ANCHOR = _MSO_SHAPE, _PP_ALIGN, _MSO_ANCHOR
    MSO_AUTO_SIZE = _MSO_AUTO_SIZE

def ppt_color(value):
    _load_pptx()
    value = str(value).replace("#", "")
    return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))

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

def word_count(value):
    return len(re.findall(r"\b[\wÀ-ÿ'-]+\b", str(value)))

def sentence_count(value):
    return len([x for x in re.split(r"[.!?]+", str(value)) if x.strip()])

def make_client(settings, progress=None):
    # OpenAI/Pydantic are imported only when generation is requested.
    from openai import OpenAI
    if str(settings.get("mode", "")).startswith("Local"):
        base_url = ensure_local_server(
            progress,
            backend=settings.get("inference_backend", "CPU"),
            gpu_layers=settings.get("gpu_layers", 8),
            gpu_device=settings.get("gpu_device", ""),
        )
        return OpenAI(base_url=base_url, api_key="local", timeout=600, max_retries=1), "slideforge-local"
    base_url = str(settings.get("url", "")).rstrip("/")
    model = str(settings.get("model", "")).strip()
    if not base_url or not model:
        raise ValueError("Informe a URL base e o modelo da IA.")
    if progress:
        progress("IA online selecionada para esta execução.")
    return OpenAI(base_url=base_url, api_key=settings.get("key") or "not-needed", timeout=600, max_retries=1), model

def request_json(client, model, messages, max_tokens=1800, temperature=0.35):
    response = client.chat.completions.create(
        model=model, temperature=temperature, max_tokens=max_tokens,
        response_format={"type": "json_object"}, messages=messages
    )
    choice = response.choices[0]
    message = choice.message
    content = message.content
    if isinstance(content, list):
        raw = "".join(
            str(getattr(part, "text", "") or "")
            for part in content
            if getattr(part, "type", "text") == "text"
        ).strip()
    else:
        raw = str(content or "").strip()

    finish_reason = getattr(choice, "finish_reason", None)
    if not raw:
        refusal = str(getattr(message, "refusal", "") or "").strip()
        detail = f" Motivo: {refusal[:160]}." if refusal else ""
        raise ValueError(
            f"A IA retornou conteúdo vazio (finalização: {finish_reason or 'não informada'}).{detail}"
        )

    # Accept plain JSON and JSON embedded in a short Markdown wrapper, but
    # never turn an empty response into an apparently valid empty object.
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw, flags=re.I)
    decoder = json.JSONDecoder()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        data = None
        for index, char in enumerate(cleaned):
            if char != "{":
                continue
            try:
                candidate, _ = decoder.raw_decode(cleaned[index:])
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict):
                data = candidate
                break
        if data is None:
            preview = re.sub(r"\s+", " ", raw[:180])
            raise ValueError(
                f"A IA não retornou um JSON completo. Finalização: {finish_reason or 'não informada'}. "
                f"Início da resposta: {preview!r}"
            ) from exc

    if not isinstance(data, dict):
        raise ValueError("A IA retornou JSON, mas o conteúdo principal não é um objeto.")
    return data

def source_context_text(sources):
    if not sources:
        return "Nenhuma fonte externa foi fornecida. Não invente referências ou citações."
    blocks = []
    for i, source in enumerate(sources, 1):
        snippet = str(source.get("snippet", "")).strip()[:1050]
        blocks.append(
            f"[{i}] {source.get('title', 'Fonte')} | {source.get('domain', '')}\n"
            f"URL: {source.get('url', '')}\nConteúdo disponível na busca: {snippet}"
        )
    return "\n\n".join(blocks)[:10500]

def _normalize_text(value):
    return re.sub(r"\W+", " ", str(value or "").casefold()).strip()


def validate_outline(data, count):
    errors = []
    if not isinstance(data, dict):
        return ["A resposta do roteiro não é um objeto JSON."]
    slides = data.get("slides")
    # Some local models encode one requested slide as an object, not an array.
    # Normalize this unambiguous single-item response before validation.
    if isinstance(slides, dict) and count == 1:
        slides = [slides]
        data["slides"] = slides
    if not isinstance(slides, list):
        return ["A chave 'slides' precisa conter uma lista."]
    if len(slides) != count:
        errors.append(f"A estrutura precisa conter exatamente {count} slides.")
    titles = set()
    focuses = set()
    for i, item in enumerate(slides, 1):
        if not isinstance(item, dict):
            errors.append(f"Slide {i}: estrutura inválida.")
            continue
        title = str(item.get("title", "")).strip()
        focus = str(item.get("focus", "")).strip()
        if not title:
            errors.append(f"Slide {i}: título ausente.")
        else:
            key = _normalize_text(title)
            if key in titles:
                errors.append(f"Slide {i}: título repetido.")
            titles.add(key)
        if not focus:
            errors.append(f"Slide {i}: foco de conteúdo ausente.")
        else:
            key = _normalize_text(focus)
            if key in focuses:
                errors.append(f"Slide {i}: foco repetido.")
            focuses.add(key)
        layout = str(item.get("layout", "standard")).strip().lower()
        if layout not in {"standard", "cards", "comparison", "process"}:
            errors.append(f"Slide {i}: layout inválido.")
    return errors


def validate_slide_batch(data, expected, depth):
    rule = DEPTH_RULES.get(depth, DEPTH_RULES["Detalhado"])
    errors = []
    if not isinstance(data, dict):
        return ["A resposta do conteúdo não é um objeto JSON."]
    slides = data.get("slides")
    # The content stage asks the model for one slide per request. Accept a
    # single slide object and normalize it to the canonical list representation.
    if isinstance(slides, dict) and len(expected) == 1:
        slides = [slides]
        data["slides"] = slides
    if not isinstance(slides, list):
        return ["A chave 'slides' precisa conter uma lista."]
    if len(slides) != len(expected):
        return [
            f"A chamada solicitava {len(expected)} slide(s), mas a IA devolveu {len(slides)}. "
            "A lista slides deve conter exatamente a quantidade solicitada."
        ]
    for i, slide in enumerate(slides, 1):
        if not isinstance(slide, dict):
            errors.append(
                f"Slide {i}: estrutura inválida (tipo {type(slide).__name__})."
            )
            continue
        expected_item = expected[i - 1] if i <= len(expected) else {}
        title = str(slide.get("title", "")).strip()
        if not title:
            errors.append(f"Slide {i}: título ausente.")
        elif expected_item.get("title") and _normalize_text(title) != _normalize_text(expected_item["title"]):
            errors.append(f"Slide {i}: o título deve corresponder ao roteiro: {expected_item['title']}.")
        bullets = slide.get("bullets", [])
        if not isinstance(bullets, list) or len(bullets) != rule["bullets"]:
            errors.append(f"Slide {i}: precisa conter exatamente {rule['bullets']} tópicos.")
            continue
        normalized_bullets = set()
        for j, bullet in enumerate(bullets, 1):
            if not isinstance(bullet, str) or not bullet.strip():
                errors.append(f"Slide {i}, tópico {j}: conteúdo vazio ou inválido.")
                continue
            key = _normalize_text(bullet)
            if key in normalized_bullets:
                errors.append(f"Slide {i}, tópico {j}: conteúdo repetido.")
            normalized_bullets.add(key)
            size = word_count(bullet)
            if size < rule["min"]:
                errors.append(f"Slide {i}, tópico {j}: curto ({size} palavras; mínimo {rule['min']}).")
            if size > rule["max"] + 12:
                errors.append(f"Slide {i}, tópico {j}: excessivamente longo ({size} palavras).")
            # Slide copy can be concise; normalize final punctuation rather than
            # rejecting an otherwise valid idea for a missing terminal period.
            if not bullet.strip().endswith((".", "!", "?", "”", '"', "]")):
                slide["bullets"][j - 1] = bullet.strip().rstrip(",;:") + "."
        notes = str(slide.get("notes", "")).strip()
        minimum_notes = rule["notes_min_words"]
        minimum_sentences = rule["notes_min_sentences"]
        if word_count(notes) < minimum_notes:
            errors.append(
                f"Slide {i}: notas curtas ({word_count(notes)} palavras; mínimo {minimum_notes})."
            )
        if sentence_count(notes) < minimum_sentences:
            errors.append(
                f"Slide {i}: notas precisam conter pelo menos {minimum_sentences} frases completas."
            )
        layout = str(slide.get("layout", "standard")).strip().lower()
        if layout not in {"standard", "cards", "comparison", "process"}:
            errors.append(f"Slide {i}: layout inválido.")
    return errors


def validate_citations(slides, source_count):
    errors = []
    for index, slide in enumerate(slides, 1):
        text = " ".join(
            [str(value) for value in slide.get("bullets", [])]
            + [str(slide.get("notes", ""))]
        )
        for source_id in re.findall(r"\[(\d{1,2})\]", text):
            if int(source_id) < 1 or int(source_id) > source_count:
                errors.append(
                    f"Slide {index}: referência [{source_id}] não existe na lista de fontes."
                )
    return errors

def _recover_outline_chunk(client, model, outline_system, topic, audience,
                          presentation_type, count, start, end, already_planned,
                          progress=None):
    """Recover a failed multi-slide outline block using focused one-slide requests."""
    recovered = []

    for zero_index in range(start, end):
        position = zero_index + 1
        used = list(already_planned) + recovered
        used_titles = {
            _normalize_text(item.get("title", ""))
            for item in used if isinstance(item, dict)
        }
        used_focuses = {
            _normalize_text(item.get("focus", ""))
            for item in used if isinstance(item, dict)
        }
        sequence_context = [
            {
                "title": item.get("title", ""),
                "focus": item.get("focus", ""),
            }
            for item in used[-6:]
        ]
        prompt = (
            "RECUPERAÇÃO INDIVIDUAL DO ROTEIRO.\n"
            f"Tema: {topic}\nPúblico: {audience}\nTipo: {presentation_type}\n"
            f"Posição obrigatória: slide {position} de {count}.\n"
            "Continue a sequência didática sem repetir os títulos ou focos já usados. "
            "Não antecipe a conclusão, exceto quando este for o último slide.\n"
            "Slides anteriores já planejados (contexto, não copie):\n"
            + json.dumps(sequence_context, ensure_ascii=False)
            + "\nCrie somente UM slide de conteúdo, com título específico, seção, foco exclusivo "
            "e layout válido. O foco deve explicar o que este slide acrescenta ao tema.\n"
            "Retorne somente JSON válido neste formato: "
            "{\"slides\":[{\"title\":\"...\",\"section\":\"...\","
            "\"focus\":\"...\",\"layout\":\"standard|cards|comparison|process\"}]}. "
            "A lista slides deve conter exatamente um elemento objeto. Não retorne lista vazia, "
            "comentários, markdown, texto extra, fontes ou citações."
        )

        last_error = ""
        for attempt in range(2):
            if progress:
                progress(
                    f"Recuperando roteiro: slide {position}/{count} "
                    f"(tentativa {attempt + 1}/2)..."
                )
            attempt_prompt = prompt
            if attempt:
                attempt_prompt += (
                    "\nA resposta anterior não passou na validação. Refaça do zero. "
                    "Retorne exatamente um slide, com título e foco inéditos, e todos os campos obrigatórios."
                )
            try:
                data = request_json(
                    client, model,
                    [
                        {"role": "system", "content": outline_system},
                        {"role": "user", "content": attempt_prompt},
                    ],
                    max_tokens=550,
                    temperature=0.22,
                )
                issues = validate_outline(data, 1)
                items = data.get("slides", []) if isinstance(data, dict) else []
                if len(items) == 1 and isinstance(items[0], dict):
                    item = items[0]
                    if not str(item.get("section", "")).strip():
                        issues.append("seção ausente")
                    if _normalize_text(item.get("title", "")) in used_titles:
                        issues.append("título repetido em relação aos slides anteriores")
                    if _normalize_text(item.get("focus", "")) in used_focuses:
                        issues.append("foco repetido em relação aos slides anteriores")
                if not issues:
                    recovered.append(items[0])
                    break
                last_error = "; ".join(issues[:4])
            except Exception as exc:
                last_error = str(exc).replace("\n", " ")[:220]

            if attempt == 1:
                raise ValueError(
                    f"Não foi possível recuperar o slide {position}/{count}: "
                    f"{last_error or 'resposta inválida'}"
                )

    return recovered


def generate_plan(settings, topic, audience, count, theme, extra, use_web=True,
                  depth="Detalhado", presentation_type="Aula / conteúdo didático", progress=None):
    topic = str(topic).strip()
    if not topic:
        raise ValueError("Informe o tema da apresentação.")
    try:
        count = int(count)
    except (TypeError, ValueError) as exc:
        raise ValueError("A quantidade de slides precisa ser um número inteiro.") from exc
    if not 3 <= count <= 24:
        raise ValueError("A quantidade de slides deve ficar entre 3 e 24.")
    depth = depth if depth in DEPTH_RULES else "Detalhado"
    theme = theme if theme in THEMES else "Midnight"
    rule = DEPTH_RULES[depth]
    client, model = make_client(settings, progress)
    sources = []
    research_status = "disabled"
    if use_web:
        # Keep research optional: a blocked provider, timeout or empty result must
        # never cancel an otherwise valid local presentation.
        research_status = "unavailable"
        query = topic
        if extra and len(str(extra).strip()) <= 140:
            query = (topic + " " + str(extra).strip())[:260]
        try:
            sources = search_web(query, max_results=8, progress=progress) or []
        except Exception as exc:
            sources = []
            if progress:
                progress(
                    "Pesquisa web falhou (" + type(exc).__name__ +
                    "); continuando com o conhecimento do modelo, sem fontes externas."
                )
        if sources:
            research_status = "available"
        elif progress:
            progress(
                "Nenhuma fonte externa disponível. A geração continuará sem citações web."
            )
    source_context = source_context_text(sources)

    if progress:
        progress("Planejando a sequência didática e a ordem dos slides...")
    outline_system = (
        "Você é um editor-chefe de apresentações. Retorne somente JSON válido no formato "
        "{\"title\":\"...\",\"subtitle\":\"...\",\"slides\":[{\"title\":\"...\","
        "\"section\":\"...\",\"focus\":\"...\",\"layout\":\"standard|cards|comparison|process\"}]}. "
        "Crie uma narrativa progressiva, sem repetição, com introdução, desenvolvimento e síntese. "
        "Cada slide deve acrescentar conhecimento específico. Não coloque fontes nem tópicos nesta etapa."
    )
    presentation_guidance = {
        "Aula / conteúdo didático": (
            "Estruture como uma aula: ative conhecimentos prévios, apresente conceitos em ordem crescente, "
            "inclua exemplos concretos e encerre com síntese e aplicação."
        ),
        "Relatório": (
            "Estruture como relatório: contexto e objetivo, método ou critérios, evidências, análise, "
            "limitações e conclusões apoiadas no material disponível."
        ),
        "Apresentação executiva": (
            "Priorize decisão e impacto: contexto, problema, evidências, alternativas, riscos, "
            "recomendação fundamentada e próximos passos."
        ),
        "Resumo de estudo": (
            "Organize para revisão: conceitos-chave, relações entre conceitos, exemplos, distinções, "
            "erros comuns e síntese para memorização."
        ),
        "Linha do tempo": (
            "Use sequência cronológica rigorosa. Em cada etapa, explique o que mudou, por que mudou "
            "e quais consequências levaram ao evento seguinte."
        ),
        "Seminário acadêmico": (
            "Apresente problema ou pergunta de pesquisa, conceitos e contexto, argumentos, evidências, "
            "perspectivas divergentes, limitações e conclusão."
        ),
    }.get(presentation_type, "Mantenha uma narrativa coerente e adequada ao público.")
    outline_base_prompt = (
        f"Tema: {topic}\nPúblico: {audience}\nTipo: {presentation_type}\n"
        f"Orientação específica do formato: {presentation_guidance}\n"
        f"Quantidade total obrigatória: {count} slides de conteúdo.\nProfundidade: {depth}.\n"
        f"Orientações: {extra or 'Nenhuma'}\n"
        "Planeje uma narrativa completa, com introdução, desenvolvimento e síntese. "
        "Em temas históricos, organize cronologia, contexto, atores, mudanças e consequências, "
        "sem inverter datas ou atribuir causalidade incorreta. Inclua temas frequentemente omitidos "
        "quando forem relevantes. Não repita o mesmo acontecimento em slides diferentes.\n"
    )

    # Smaller independent requests reduce empty or truncated outlines on local 7B models.
    outline_chunk_size = 4 if count > 4 else count
    outline_total_chunks = math.ceil(count / outline_chunk_size)
    outline_slides = []
    outline_title = topic
    outline_subtitle = ""

    for chunk_index, start in enumerate(range(0, count, outline_chunk_size), 1):
        end = min(count, start + outline_chunk_size)
        expected_chunk_count = end - start
        chunk_prompt = (
            outline_base_prompt
            + f"\nBLOCO {chunk_index}/{outline_total_chunks}. "
            + f"Crie somente os slides de conteúdo nas posições {start + 1} a {end} "
            + f"de um total de {count}. Retorne exatamente {expected_chunk_count} objetos em 'slides'.\n"
        )
        if outline_slides:
            already_planned = [
                {"title": item.get("title", ""), "focus": item.get("focus", "")}
                for item in outline_slides
            ]
            chunk_prompt += (
                "Slides já planejados. Continue a sequência e NÃO repita títulos, eventos ou focos:\n"
                + json.dumps(already_planned, ensure_ascii=False) + "\n"
            )
        chunk_prompt += (
            "Cada objeto deve ter título específico, seção, foco exclusivo e layout válido. "
            "Não resuma vários slides em um único objeto, não pule posições e não gere slides extras. "
            "Mantenha progressão lógica entre os blocos. "
            "Use somente os trechos de fontes abaixo; não invente referências.\n"
            "Fontes disponíveis:\n" + source_context[:3000 if chunk_index == 1 else 1800]
        )

        chunk_outline = None
        chunk_errors = []
        last_failure = ""
        for attempt in range(3):
            attempt_prompt = chunk_prompt
            if attempt:
                attempt_prompt += (
                    "\nA resposta anterior não foi válida ou veio incompleta. Ignore-a e gere novamente "
                    "o bloco inteiro do zero. Retorne um objeto JSON com a chave 'slides' contendo "
                    f"EXATAMENTE {expected_chunk_count} slides completos, nas posições {start + 1} a {end}. "
                    "Não retorne lista vazia, comentários, markdown nem texto fora do JSON."
                )
            if progress:
                progress(
                    f"Planejando roteiro: bloco {chunk_index}/{outline_total_chunks} "
                    f"(slides {start + 1}-{end}, tentativa {attempt + 1}/3)..."
                )

            # Start each retry from a clean conversation. Reusing a broken assistant
            # response was causing the local model to echo the failure instead of fixing it.
            messages = [
                {"role": "system", "content": outline_system},
                {"role": "user", "content": attempt_prompt},
            ]
            chunk_tokens = min(1600, max(1100, expected_chunk_count * 250 + 300))
            try:
                chunk_outline = request_json(
                    client, model, messages,
                    max_tokens=chunk_tokens,
                    temperature=0.2 if attempt else 0.3,
                )
                chunk_errors = validate_outline(
                    {"slides": chunk_outline.get("slides", []) if isinstance(chunk_outline, dict) else []},
                    expected_chunk_count,
                )
                if not chunk_errors:
                    break
                last_failure = "; ".join(chunk_errors[:4]) or "O roteiro retornou uma estrutura incompleta."
            except Exception as exc:
                chunk_outline = {}
                last_failure = str(exc).replace("\n", " ")[:220]
                chunk_errors = [last_failure]

        if chunk_errors:
            returned_count = (
                len(chunk_outline.get("slides", []))
                if isinstance(chunk_outline, dict) and isinstance(chunk_outline.get("slides"), list)
                else 0
            )
            original_failure = last_failure or "; ".join(chunk_errors[:4]) or "estrutura incompleta"
            try:
                recovered_slides = _recover_outline_chunk(
                    client, model, outline_system, topic, audience,
                    presentation_type, count, start, end, outline_slides, progress
                )
                chunk_outline = {"slides": recovered_slides}
                chunk_errors = []
                if progress:
                    progress(
                        f"Roteiro recuperado: bloco {chunk_index}/{outline_total_chunks} "
                        "reconstruído slide por slide."
                    )
            except Exception as recovery_exc:
                raise ValueError(
                    f"A IA não conseguiu completar o bloco {chunk_index}/{outline_total_chunks}: "
                    f"foram retornados {returned_count} de {expected_chunk_count} slides após 3 tentativas. "
                    f"Falha original: {original_failure}. "
                    f"Falha na recuperação individual: {recovery_exc}"
                ) from recovery_exc

        if chunk_index == 1 and isinstance(chunk_outline, dict):
            outline_title = str(chunk_outline.get("title") or topic).strip()[:120]
            outline_subtitle = str(chunk_outline.get("subtitle") or "").strip()[:220]
        outline_slides.extend(chunk_outline["slides"])

    # Validate continuity across independently generated chunks. The model may
    # obey uniqueness inside each block but repeat a title/focus from an earlier
    # block. Regenerate only the conflicting slide, preserving the rest.
    repaired_outline = []
    for zero_index, item in enumerate(outline_slides):
        used_titles = {
            _normalize_text(previous.get("title", ""))
            for previous in repaired_outline if isinstance(previous, dict)
        }
        used_focuses = {
            _normalize_text(previous.get("focus", ""))
            for previous in repaired_outline if isinstance(previous, dict)
        }
        title_key = _normalize_text(item.get("title", "")) if isinstance(item, dict) else ""
        focus_key = _normalize_text(item.get("focus", "")) if isinstance(item, dict) else ""
        if not isinstance(item, dict) or not title_key or not focus_key or title_key in used_titles or focus_key in used_focuses:
            if progress:
                progress(
                    f"Corrigindo repetição no roteiro: slide {zero_index + 1}/{count}..."
                )
            replacement_items = _recover_outline_chunk(
                client, model, outline_system, topic, audience,
                presentation_type, count, zero_index, zero_index + 1,
                repaired_outline, progress
            )
            item = replacement_items[0]
            replacement_title = _normalize_text(item.get("title", ""))
            replacement_focus = _normalize_text(item.get("focus", ""))
            if not replacement_title or not replacement_focus or replacement_title in used_titles or replacement_focus in used_focuses:
                raise ValueError(
                    f"A IA não conseguiu corrigir os títulos/focos repetidos do slide {zero_index + 1}."
                )
        repaired_outline.append(item)
    outline_slides = repaired_outline

    outline = {
        "title": outline_title,
        "subtitle": outline_subtitle,
        "slides": outline_slides,
    }
    last_outline_errors = validate_outline(outline, count)
    if last_outline_errors:
        raise ValueError(
            "A IA montou blocos com títulos ou focos repetidos:\n- "
            + "\n- ".join(last_outline_errors)
        )

    plan = {
        "title": str(outline.get("title", topic)).strip()[:120],
        "subtitle": str(outline.get("subtitle", "")).strip()[:220],
        "topic": topic, "audience": audience, "theme": theme,
        "depth": depth, "presentation_type": presentation_type,
        "sources": sources, "research_status": research_status, "slides": []
    }
    checkpoint_path = PROJECTS_DIR / (
        "RECUPERACAO-" + clean_name(topic) + "-" +
        datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".json"
    )
    outline_slides = outline["slides"]
    outline_context = [
        {"title": item.get("title", ""), "focus": item.get("focus", "")}
        for item in outline_slides
    ]
    # A single slide per call improves adherence to depth and exact structure
    # on the integrated 7B model, at the cost of a few more short requests.
    batch_size = 1
    for start in range(0, len(outline_slides), batch_size):
        batch_outline = outline_slides[start:start + batch_size]
        batch_number = start // batch_size + 1
        total_batches = math.ceil(len(outline_slides) / batch_size)
        if progress:
            progress(f"Desenvolvendo conteúdo: bloco {batch_number}/{total_batches}...")
        target_bullets = rule["bullets"]
        system = (
            "Você escreve conteúdo para apresentações em português do Brasil. "
            "Responda apenas com um objeto JSON válido, sem markdown. "
            "A chave slides deve conter uma lista com exatamente um objeto. "
            "Esse objeto tem title, section, bullets, layout e notes. "
            f"bullets deve ser uma lista com exatamente {target_bullets} textos. "
            "Cada texto explica uma ideia diferente. "
            "Use linguagem clara, natural e concreta. Não invente fatos ou números."
        )
        length_instruction = (
            f"Crie exatamente {target_bullets} tópicos diferentes. "
            f"Cada tópico deve ter pelo menos {rule['min']} palavras e no máximo {rule['max']}. "
            f"Como referência, tente {rule['target']} sem alongar artificialmente. "
            "Cada tópico deve transmitir uma informação concreta; não use tópicos vazios ou repetidos. "
            f"Nas notas do apresentador, escreva {rule['notes']}. "
            "Explique o sentido dos tópicos, acrescente contexto útil e faça uma transição oral."
        )
        citation_instruction = (
            "Quando uma fonte sustentar uma afirmação, adicione [n] ao final da frase. "
            f"Use somente identificadores entre 1 e {len(sources)}."
            if sources else
            "Não adicione marcações de citação [n], pois nenhuma fonte externa foi validada. "
            "Não invente referências; sinalize nas notas quando um dado precisar de verificação."
        )
        previous_title = (
            outline_slides[start - 1].get("title", "")
            if start > 0 else "Início da apresentação"
        )
        next_title = (
            outline_slides[start + 1].get("title", "")
            if start + 1 < len(outline_slides) else "Síntese e encerramento"
        )
        batch_prompt = (
            f"Tema: {topic}. Público: {audience}. Tipo: {presentation_type}.\n"
            f"Formato: {presentation_guidance}\n"
            f"Profundidade: {depth}. Instruções adicionais: {extra or 'Nenhuma'}.\n"
            f"Contexto narrativo: o slide anterior foi '{previous_title}' e o próximo será '{next_title}'.\n"
            f"Título obrigatório: {batch_outline[0].get('title', '')}.\n"
            f"Foco central: {batch_outline[0].get('focus', '')}.\n"
            f"Seção: {batch_outline[0].get('section', '')}.\n"
            "Gere um slide que explique o foco de forma concreta e acrescente algo novo à apresentação. "
            + length_instruction
            + "\nRetorne exatamente este formato JSON, sem markdown: "
            "{\"slides\":[{\"title\":\"título exato\",\"section\":\"seção\","
            "\"bullets\":[\"tópicos conforme quantidade solicitada\"],\"layout\":\"standard\","
            "\"notes\":\"notas do apresentador\"}]}. "
            "A lista slides deve conter exatamente um elemento objeto e bullets deve conter exatamente a quantidade solicitada. "
            "Não invente fatos, números, datas ou referências. "
            + citation_instruction
            + ("\nFontes disponíveis:\n" + source_context[:1800] if sources else "")
        )
        last_errors = []
        batch_data = None
        content_tokens = 2300 if depth == "Aprofundado" else 1900
        for attempt in range(3):
            attempt_prompt = batch_prompt
            if attempt:
                draft_slides = (
                    batch_data.get("slides")
                    if isinstance(batch_data, dict) and isinstance(batch_data.get("slides"), list)
                    else []
                )
                candidate = (
                    draft_slides[0]
                    if len(draft_slides) == 1 and isinstance(draft_slides[0], dict)
                    else None
                )
                if candidate:
                    expected_item = batch_outline[0]
                    # Use a short, focused repair request for one slide. This avoids
                    # making the 7B model repeat a long context when only length/notes
                    # need correction, while keeping the original draft available.
                    attempt_prompt = (
                        f"Tema: {topic}\nPúblico: {audience}\nFormato: {presentation_type}\n"
                        f"Profundidade: {depth}\nFoco: {expected_item.get('focus', '')}\n"
                        f"Título obrigatório: {expected_item.get('title', '')}\n"
                        f"Seção: {expected_item.get('section', '')}\n"
                        "O rascunho abaixo contém ideias úteis, mas falhou na validação. "
                        "Reescreva o slide completo em português claro, preservando os fatos e as ideias "
                        "válidas, sem copiar frases curtas literalmente.\n"
                        "RASCUNHO:\n"
                        + json.dumps(candidate, ensure_ascii=False)
                        + "\n\nFORMATO OBRIGATÓRIO: devolva somente um objeto JSON com a chave slides, "
                        "contendo exatamente um objeto slide com title, section, bullets, layout e notes. "
                        f"Preserve exatamente o título {expected_item.get('title', '')!r}. "
                        f"O campo bullets deve ter exatamente {rule['bullets']} frases completas. "
                        f"Cada frase precisa ter no mínimo {rule['min']} e no máximo {rule['max']} palavras "
                        f"(meta: {rule['target']}). Não use rótulos, fragmentos ou frases telegráficas. "
                        f"As notas devem ter {rule['notes']}, explicar contexto e desenvolver um exemplo. "
                        "Não repita apenas os tópicos do slide. "
                        + citation_instruction
                        + "\nFontes disponíveis:\n" + source_context[:1800]
                    )
                else:
                    attempt_prompt = (
                        f"Tema: {topic}\nPúblico: {audience}\nFormato: {presentation_type}\n"
                        f"Título obrigatório: {batch_outline[0].get('title', '')}\n"
                        f"Foco: {batch_outline[0].get('focus', '')}\n"
                        "A resposta anterior não tinha estrutura válida. Gere exatamente UM slide do zero. "
                        "A lista slides deve conter exatamente um elemento objeto; não gere um objeto por tópico. "
                        f"Esse slide único deve conter exatamente {rule['bullets']} tópicos completos, cada um com "
                        f"no mínimo {rule['min']} e no máximo {rule['max']} palavras, e notas com {rule['notes']}. "
                        + citation_instruction
                    )
                if progress:
                    progress(
                        f"Reparando slide {batch_number}/{total_batches}: " + "; ".join(last_errors[:3])
                    )
            if progress:
                progress(
                    f"Desenvolvendo bloco {batch_number}/{total_batches} "
                    f"(tentativa {attempt + 1}/3)..."
                )
            messages = [
                {"role": "system", "content": system},
                {"role": "user", "content": attempt_prompt},
            ]
            try:
                batch_data = request_json(
                    client, model, messages,
                    max_tokens=content_tokens,
                    temperature=0.22 if attempt else 0.32,
                )
                last_errors = validate_slide_batch(batch_data, batch_outline, depth)
                if not last_errors:
                    last_errors = validate_citations(batch_data["slides"], len(sources))
                if not last_errors:
                    break
                last_failure = "A resposta não passou na validação de conteúdo."
                if progress and attempt < 2:
                    progress(
                        f"Revisão do bloco {batch_number}: " + "; ".join(last_errors[:4])
                    )
            except Exception as exc:
                batch_data = {}
                last_failure = str(exc).replace("\n", " ")[:220]
                last_errors = [last_failure]
        if last_errors:
            checkpoint = ""
            if plan["slides"]:
                plan["generation_status"] = "interrupted"
                plan["generation_error"] = (
                    f"Falha no bloco {batch_number}/{total_batches}: " + " ".join(last_errors[:5])
                )
                try:
                    checkpoint = str(save_project(plan, checkpoint_path))
                except Exception as save_exc:
                    checkpoint = ""
                    last_errors.append("Falha ao salvar recuperação: " + str(save_exc)[:120])
            message = (
                f"A IA não conseguiu concluir o bloco {batch_number}/{total_batches} após 3 tentativas: "
                + "; ".join(last_errors[:8])
            )
            if checkpoint:
                message += "\n\nOs slides concluídos foram preservados em:\n" + checkpoint
            raise ValueError(message)
        for slide, outline_item in zip(batch_data["slides"], batch_outline):
            slide["section"] = slide.get("section") or outline_item.get("section", "")
            slide["title"] = outline_item["title"]
            slide["layout"] = slide.get("layout", outline_item.get("layout", "standard"))
            plan["slides"].append(slide)

        # Persist every completed content block so an interruption never loses
        # the work already produced by the local model.
        plan["generation_status"] = "in_progress"
        plan["_checkpoint_path"] = str(checkpoint_path)
        save_project(plan, checkpoint_path)

    plan.pop("generation_status", None)
    plan.pop("generation_error", None)
    plan.pop("_checkpoint_path", None)
    try:
        checkpoint_path.unlink(missing_ok=True)
    except Exception:
        pass
    return plan

def regenerate_slide(settings, plan, index, progress=None):
    if index < 0 or index >= len(plan.get("slides", [])):
        raise ValueError("Slide selecionado não existe.")
    client, model = make_client(settings, progress)
    depth = plan.get("depth", "Detalhado")
    rule = DEPTH_RULES.get(depth, DEPTH_RULES["Detalhado"])
    current = plan["slides"][index]
    other_titles = [x.get("title", "") for i, x in enumerate(plan["slides"]) if i != index]
    sources = plan.get("sources", [])
    citation_instruction = (
        f"Use somente referências [n] existentes entre 1 e {len(sources)}."
        if sources else
        "Não inclua marcadores de citação [n], pois não há fontes externas."
    )
    prompt = (
        f"Tema: {plan.get('topic','')}\nPúblico: {plan.get('audience','')}\n"
        f"Profundidade: {depth}\nTítulo exato: {current.get('title','')}\n"
        f"Foco: {current.get('focus','')}\nSeção: {current.get('section','')}\n"
        f"Não repetir estes outros slides: {other_titles}\n"
        f"Fontes e trechos: {source_context_text(sources)}\n"
        f"Retorne JSON {{\"slides\":[{{\"title\":\"...\",\"section\":\"...\",\"bullets\":[...],"
        "\"layout\":\"standard|cards|comparison|process\",\"notes\":\"...\"}]}}. "
        f"Preserve exatamente o título {current.get('title','')!r}. "
        f"Use exatamente {rule['bullets']} tópicos, com {rule['target']} por tópico. "
        f"Notas com {rule['notes']}. Seja específico, preciso, contextualizado e não invente fatos. "
        + citation_instruction
    )
    system = "Você é um editor didático. Retorne somente JSON válido, sem markdown."
    errors = []
    for attempt in range(3):
        attempt_prompt = prompt
        if attempt:
            attempt_prompt += (
                "\nA resposta anterior falhou na validação. Gere o slide novamente do zero. "
                "Não copie a resposta anterior. Corrija: " + " ".join(errors[:8])
            )
        if progress:
            progress(f"Regenerando slide {index + 1} (tentativa {attempt + 1}/3)...")
        try:
            data = request_json(
                client, model,
                [{"role": "system", "content": system}, {"role": "user", "content": attempt_prompt}],
                max_tokens=1800 if depth == "Aprofundado" else 1500,
                temperature=0.2 if attempt else 0.3,
            )
            errors = validate_slide_batch(data, [current], depth)
            if not errors:
                errors = validate_citations(data["slides"], len(sources))
            if not errors:
                item = data["slides"][0]
                item["section"] = item.get("section") or current.get("section", "")
                item["title"] = current.get("title", item.get("title", "Slide"))
                return item
        except Exception as exc:
            errors = [str(exc).replace("\n", " ")[:220]]
    raise ValueError(
        "O slide regenerado não atingiu a qualidade mínima após 3 tentativas:\n- "
        + "\n- ".join(errors[:8])
    )

def make_app_icon():
    pix = QPixmap(128, 128)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    gradient = QLinearGradient(8, 8, 118, 120)
    gradient.setColorAt(0, QColor("#786BFF"))
    gradient.setColorAt(1, QColor("#10A7A1"))
    painter.setBrush(QBrush(gradient))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(8, 8, 112, 112, 30, 30)
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawRoundedRect(31, 34, 66, 58, 10, 10)
    painter.setBrush(QColor("#786BFF"))
    painter.drawRoundedRect(42, 46, 43, 7, 3, 3)
    painter.drawRoundedRect(42, 61, 32, 6, 3, 3)
    painter.setBrush(QColor("#10A7A1"))
    painter.drawRoundedRect(42, 75, 38, 6, 3, 3)
    painter.end()
    return QIcon(pix)

def add_text(slide, x, y, w, h, value, size, color, bold=False,
             align=None, valign=None, font="Aptos"):
    _load_pptx()
    if align is None:
        align = PP_ALIGN.LEFT
    if valign is None:
        valign = MSO_ANCHOR.MIDDLE
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    tf.margin_left = Inches(.08)
    tf.margin_right = Inches(.08)
    tf.margin_top = Inches(.04)
    tf.margin_bottom = Inches(.04)
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.text = str(value)
    p.alignment = align
    p.font.name = font
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = color
    return shape

def add_brand_mark(slide, x, y, size, colors):
    for i, (dx, dy, width, height, key) in enumerate([
        (0, .12, .56, .62, "accent"), (.22, 0, .56, .62, "secondary"),
        (.44, .20, .56, .62, "accent")
    ]):
        shape = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Inches(x + size * dx), Inches(y + size * dy),
            Inches(size * width), Inches(size * height)
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = ppt_color(colors[key])
        shape.line.fill.background()

def add_card(slide, x, y, w, h, value, index, colors, size=14):
    card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    card.fill.solid()
    card.fill.fore_color.rgb = ppt_color(colors["card"])
    card.line.color.rgb = ppt_color(colors["line"])
    stripe = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x + .15), Inches(y + .18),
        Inches(.075), Inches(h - .36)
    )
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = ppt_color(colors["accent"] if index % 2 == 0 else colors["secondary"])
    stripe.line.fill.background()
    count = word_count(value)
    font_size = max(11.4, size - max(0, count - 30) * .10)
    add_text(slide, x + .34, y + .13, w - .5, h - .26, value, font_size,
             ppt_color(colors["ink"]), valign=MSO_ANCHOR.MIDDLE)

def add_footer(slide, index, colors):
    add_text(slide, .70, 7.12, 9.8, .18, "SLIDEFORGE  •  APRESENTAÇÕES COM IA",
             8, ppt_color(colors["muted"]), True)
    add_text(slide, 12.05, 7.04, .52, .28, f"{index:02d}", 9,
             ppt_color(colors["muted"]), True, PP_ALIGN.RIGHT)
    add_brand_mark(slide, 11.72, 7.07, .22, colors)

def make_pptx(plan, path, theme):
    _load_pptx()
    colors = THEMES.get(theme, THEMES["Midnight"])
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    cover = prs.slides.add_slide(blank)
    cover.background.fill.solid()
    cover.background.fill.fore_color.rgb = ppt_color(colors["cover"])
    decor = cover.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.4), Inches(-1.5), Inches(5.6), Inches(5.6))
    decor.fill.solid()
    decor.fill.fore_color.rgb = ppt_color(colors["cover_soft"])
    decor.fill.transparency = 22
    decor.line.fill.background()
    decor2 = cover.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.7), Inches(3.8), Inches(3.8), Inches(3.8))
    decor2.fill.solid()
    decor2.fill.fore_color.rgb = ppt_color(colors["accent"])
    decor2.fill.transparency = 45
    decor2.line.fill.background()
    add_brand_mark(cover, .95, .86, .58, colors)
    add_text(cover, 2.0, .92, 6.5, .35, "SLIDEFORGE  /  APRESENTAÇÃO", 10,
             ppt_color(colors["secondary"]), True)
    add_text(cover, .98, 2.05, 10.7, 2.2, plan.get("title", "Apresentação"),
             34, ppt_color("FFFFFF"), True, valign=MSO_ANCHOR.BOTTOM)
    add_text(cover, 1.03, 4.55, 9.1, 1.0, plan.get("subtitle", ""),
             18, ppt_color("D9E1EF"), False, valign=MSO_ANCHOR.TOP)
    add_text(cover, 1.05, 6.55, 9.5, .3,
             f"{plan.get('presentation_type','Apresentação')}  •  {plan.get('depth','Detalhado')}",
             10, ppt_color(colors["secondary"]), True)

    for idx, item in enumerate(plan.get("slides", []), start=1):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = ppt_color(colors["bg"])
        top = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(.10))
        top.fill.solid()
        top.fill.fore_color.rgb = ppt_color(colors["accent"])
        top.line.fill.background()
        section = str(item.get("section", "CONTEÚDO")).upper()[:42]
        add_text(slide, .78, .35, 10.9, .27, section, 9, ppt_color(colors["accent"]), True)
        add_text(slide, .72, .67, 11.9, .76, item.get("title", "Slide"), 25,
                 ppt_color(colors["ink"]), True, valign=MSO_ANCHOR.MIDDLE)
        rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(.80), Inches(1.48), Inches(.82), Inches(.045))
        rule.fill.solid()
        rule.fill.fore_color.rgb = ppt_color(colors["secondary"])
        rule.line.fill.background()

        bullets = item.get("bullets", [])[:5]
        layout = item.get("layout", "standard")
        # Five-card grids use non-overlapping 3+2 placement. Process and comparison
        # layouts are limited to four items to keep content clear of the footer.
        if layout == "cards" and len(bullets) == 5:
            positions = [
                (.78, 1.78), (4.82, 1.78), (8.86, 1.78),
                (2.80, 4.12), (6.84, 4.12)
            ]
            for j, bullet in enumerate(bullets):
                x, y = positions[j]
                add_card(slide, x, y, 3.68, 1.98, bullet, j, colors, 12.8)
        elif layout == "cards" and len(bullets) >= 3:
            positions = [
                (.78, 1.78), (6.78, 1.78), (.78, 4.15), (6.78, 4.15)
            ]
            for j, bullet in enumerate(bullets[:4]):
                x, y = positions[j]
                add_card(slide, x, y, 5.75, 2.05, bullet, j, colors, 14.2)
        elif layout == "comparison" and len(bullets) == 4:
            add_text(slide, .95, 1.68, 5.4, .34, "PERSPECTIVA A", 10,
                     ppt_color(colors["accent"]), True)
            add_text(slide, 6.95, 1.68, 5.4, .34, "PERSPECTIVA B", 10,
                     ppt_color(colors["secondary"]), True)
            for j, bullet in enumerate(bullets):
                col = 0 if j < 2 else 1
                row = j if col == 0 else j - 2
                x = .80 + col * 5.95
                y = 2.08 + row * 2.25
                add_card(slide, x, y, 5.55, 1.95, bullet, j, colors, 13.8)
        elif layout == "process" and len(bullets) <= 4:
            for j, bullet in enumerate(bullets):
                y = 1.74 + j * 1.24
                circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(.90), Inches(y + .19), Inches(.44), Inches(.44))
                circle.fill.solid()
                circle.fill.fore_color.rgb = ppt_color(colors["accent"] if j % 2 == 0 else colors["secondary"])
                circle.line.fill.background()
                add_text(slide, .90, y + .19, .44, .44, str(j + 1), 11,
                         ppt_color("FFFFFF"), True, PP_ALIGN.CENTER)
                add_card(slide, 1.58, y, 10.75, 1.02, bullet, j, colors, 13.6)
                if j < len(bullets) - 1:
                    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.10), Inches(y + .63), Inches(.045), Inches(.58))
                    line.fill.solid()
                    line.fill.fore_color.rgb = ppt_color(colors["line"])
                    line.line.fill.background()
        else:
            count = max(1, len(bullets))
            gap = 5.25 / count
            for j, bullet in enumerate(bullets):
                y = 1.72 + j * gap
                h = gap - .11
                add_card(slide, .82, y, 11.65, h, bullet, j, colors, 15.0)
        add_footer(slide, idx, colors)
        notes = str(item.get("notes", "")).strip()
        if notes:
            try:
                slide.notes_slide.notes_text_frame.text = notes
            except Exception:
                pass

    sources = plan.get("sources", [])
    if sources:
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = ppt_color(colors["bg"])
        top = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(.10))
        top.fill.solid()
        top.fill.fore_color.rgb = ppt_color(colors["accent"])
        top.line.fill.background()
        add_text(slide, .78, .45, 11.8, .7, "Fontes e materiais consultados", 24,
                 ppt_color(colors["ink"]), True)
        add_text(slide, .82, 1.15, 11.6, .36,
                 "Resultados encontrados na web. Consulte as páginas originais e confira os dados antes de reutilizar.",
                 9.5, ppt_color(colors["muted"]))
        for j, source in enumerate(sources[:8]):
            col = j // 4
            row = j % 4
            x = .82 + col * 6.05
            y = 1.75 + row * 1.25
            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(x), Inches(y), Inches(5.75), Inches(1.08))
            card.fill.solid()
            card.fill.fore_color.rgb = ppt_color(colors["card"])
            card.line.color.rgb = ppt_color(colors["line"])
            title = str(source.get("title", "Fonte"))[:150]
            link = add_text(slide, x + .12, y + .08, 5.48, .40,
                            f"[{j+1}] {title}", 10.5, ppt_color(colors["accent"]), True,
                            valign=MSO_ANCHOR.MIDDLE)
            try:
                if link.text_frame.paragraphs[0].runs:
                    link.text_frame.paragraphs[0].runs[0].hyperlink.address = source.get("url", "")
            except Exception:
                pass
            add_text(slide, x + .14, y + .52, 5.42, .20,
                     str(source.get("domain", ""))[:90], 8.5, ppt_color(colors["muted"]))
            snippet = str(source.get("snippet", "")).strip()[:160]
            add_text(slide, x + .14, y + .70, 5.42, .30, snippet, 8.2,
                     ppt_color(colors["ink"]), valign=MSO_ANCHOR.TOP)
        add_footer(slide, len(plan.get("slides", [])) + 1, colors)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        prs.save(str(temporary))
        temporary.replace(path)
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except Exception:
            pass
        raise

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

class Worker(QThread):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, function, args):
        super().__init__()
        self.function = function
        self.args = args

    def run(self):
        try:
            result = self.function(*self.args, progress=self.progress.emit)
            self.done.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))

class ThemeTile(QFrame):
    clicked = Signal(str)

    def __init__(self, name, description):
        super().__init__()
        self.name = name
        self.dark = False
        self.setObjectName("ThemeTile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        preview = QFrame()
        preview.setFixedHeight(48)
        preview.setStyleSheet(
            f"background: #{THEMES[name]['cover']}; border-radius: 8px;"
        )
        row = QHBoxLayout(preview)
        row.setContentsMargins(8, 8, 8, 8)
        for color in (THEMES[name]["accent"], THEMES[name]["secondary"], "#FFFFFF"):
            dot = QFrame()
            dot.setFixedSize(18, 18)
            dot.setStyleSheet(f"background:{color};border-radius:9px;")
            row.addWidget(dot)
        row.addStretch()
        layout.addWidget(preview)
        title = QLabel(name)
        title.setStyleSheet("font-weight:700;color:#202A3B;")
        layout.addWidget(title)
        desc = QLabel(description)
        desc.setWordWrap(True)
        desc.setStyleSheet("color:#7B8494;font-size:9pt;")
        layout.addWidget(desc)
        self.set_selected(False)

    def set_dark(self, dark):
        self.dark = bool(dark)
        for label in self.findChildren(QLabel):
            if label.text() == self.name:
                label.setStyleSheet(
                    "font-weight:700;color:" + ("#F1F5F9;" if self.dark else "#202A3B;")
                )
            elif label.text() not in ("",):
                label.setStyleSheet(
                    "color:" + ("#A8B3C7;font-size:9pt;" if self.dark else "#7B8494;font-size:9pt;")
                )
        self.set_selected(self.property("selected") is True)

    def set_selected(self, selected):
        self.setProperty("selected", selected)
        background = "#202A3D" if self.dark else "#FFFFFF"
        border = "#8A80FF" if selected else ("#354258" if self.dark else "#E1E6EF")
        self.setStyleSheet(
            "QFrame#ThemeTile {background:" + background
            + ";border:1px solid " + border + ";border-radius:12px;}"
        )

    def mousePressEvent(self, event):
        self.clicked.emit(self.name)
        super().mousePressEvent(event)

class ProjectEditor(QDialog):
    def __init__(self, plan, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editor de apresentação  •  SlideForge")
        self.setWindowIcon(make_app_icon())
        self.resize(1260, 820)
        self.plan = plan
        self.settings = settings
        self.current_index = -1
        self.worker = None
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        head = QVBoxLayout()
        title = QLabel("Editor de apresentação")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Revise textos, reorganize os slides e regenere partes específicas.")
        subtitle.setObjectName("PageSubtitle")
        head.addWidget(title)
        head.addWidget(subtitle)
        header.addLayout(head)
        header.addStretch()
        self.save_button = QPushButton("Salvar projeto")
        self.save_button.clicked.connect(self.save_current_project)
        header.addWidget(self.save_button)
        root.addLayout(header)

        generation_status = self.plan.get("generation_status")
        research_status = self.plan.get("research_status")
        notice_text = ""
        if generation_status in ("interrupted", "in_progress"):
            notice_text = (
                f"Projeto recuperado com {len(self.plan.get('slides', []))} slides. "
                "A geração original foi interrompida; revise e complete o material antes de exportar."
            )
        elif research_status == "unavailable":
            notice_text = (
                "A pesquisa web não encontrou fontes nesta execução. "
                "O roteiro foi gerado sem referências externas; confira dados e citações antes de usar."
            )
        elif research_status == "disabled":
            notice_text = "Pesquisa web desativada. O conteúdo foi gerado sem fontes externas."
        if notice_text:
            notice = QLabel(notice_text)
            notice.setObjectName("WarningLabel")
            notice.setWordWrap(True)
            root.addWidget(notice)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QFrame()
        left.setObjectName("EditorSide")
        left.setMinimumWidth(260)
        left.setMaximumWidth(320)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.addWidget(QLabel("ESTRUTURA"))
        self.slide_list = QListWidget()
        self.slide_list.setSpacing(4)
        self.slide_list.currentRowChanged.connect(self.select_slide)
        left_layout.addWidget(self.slide_list, 1)

        controls = QGridLayout()
        self.up_button = QPushButton("↑")
        self.down_button = QPushButton("↓")
        self.add_button = QPushButton("+ Adicionar")
        self.remove_button = QPushButton("Excluir")
        self.up_button.clicked.connect(lambda: self.move_slide(-1))
        self.down_button.clicked.connect(lambda: self.move_slide(1))
        self.add_button.clicked.connect(self.add_slide)
        self.remove_button.clicked.connect(self.remove_slide)
        controls.addWidget(self.up_button, 0, 0)
        controls.addWidget(self.down_button, 0, 1)
        controls.addWidget(self.add_button, 1, 0)
        controls.addWidget(self.remove_button, 1, 1)
        left_layout.addLayout(controls)
        split.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(20, 12, 14, 12)
        right_layout.setSpacing(10)
        self.section = QLineEdit()
        self.title_edit = QLineEdit()
        self.layout_combo = QComboBox()
        self.layout_combo.addItems(["standard", "cards", "comparison", "process"])
        self.bullets = QPlainTextEdit()
        self.bullets.setPlaceholderText("Um tópico por linha. Use frases completas e explicativas.")
        self.bullets.setMinimumHeight(250)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Notas de apoio para a apresentação oral.")
        self.notes.setMinimumHeight(110)
        right_layout.addWidget(QLabel("Seção"))
        right_layout.addWidget(self.section)
        right_layout.addWidget(QLabel("Título do slide"))
        right_layout.addWidget(self.title_edit)
        line = QHBoxLayout()
        line.addWidget(QLabel("Layout visual"))
        line.addWidget(self.layout_combo)
        line.addStretch()
        self.regen_button = QPushButton("Regenerar este slide com IA")
        self.regen_button.clicked.connect(self.regenerate_current)
        line.addWidget(self.regen_button)
        right_layout.addLayout(line)
        right_layout.addWidget(QLabel("Conteúdo  •  um tópico por linha"))
        right_layout.addWidget(self.bullets, 3)
        right_layout.addWidget(QLabel("Notas do apresentador"))
        right_layout.addWidget(self.notes, 1)
        self.editor_status = QLabel("As alterações são aplicadas ao selecionar outro slide ou salvar.")
        self.editor_status.setObjectName("MutedLabel")
        right_layout.addWidget(self.editor_status)
        split.addWidget(right)
        split.setSizes([290, 900])
        root.addWidget(split, 1)

        footer = QHBoxLayout()
        self.slide_count_label = QLabel()
        footer.addWidget(self.slide_count_label)
        footer.addStretch()
        self.cancel_button = QPushButton("Fechar")
        self.export_button = QPushButton("Exportar PowerPoint")
        self.export_button.setProperty("primary", True)
        self.cancel_button.clicked.connect(self.reject)
        self.export_button.clicked.connect(self.accept_export)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.export_button)
        root.addLayout(footer)
        self.refresh_list()
        if self.plan.get("slides"):
            self.slide_list.setCurrentRow(0)

    def refresh_list(self, selected=None):
        if selected is None:
            selected = max(0, self.slide_list.currentRow())
        if hasattr(self, "slide_count_label"):
            count = len(self.plan.get("slides", []))
            self.slide_count_label.setText(f"{count} slides de conteúdo")
        self.slide_list.blockSignals(True)
        self.slide_list.clear()
        for i, item in enumerate(self.plan.get("slides", []), 1):
            row = QListWidgetItem(f"{i:02d}   {item.get('title', 'Slide sem título')}")
            row.setToolTip(item.get("section", ""))
            self.slide_list.addItem(row)
        self.slide_list.blockSignals(False)
        self.current_index = -1
        if self.slide_list.count():
            self.slide_list.setCurrentRow(min(selected, self.slide_list.count() - 1))

    def save_current(self):
        if self.current_index < 0 or self.current_index >= len(self.plan.get("slides", [])):
            return
        item = self.plan["slides"][self.current_index]
        item["section"] = self.section.text().strip()
        item["title"] = self.title_edit.text().strip() or "Slide sem título"
        item["layout"] = self.layout_combo.currentText()
        item["bullets"] = [
            re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", line).strip()
            for line in self.bullets.toPlainText().splitlines() if line.strip()
        ]
        item["notes"] = self.notes.toPlainText().strip()
        row = self.slide_list.item(self.current_index)
        if row:
            row.setText(f"{self.current_index + 1:02d}   {item['title']}")

    def select_slide(self, index):
        if index < 0 or index >= len(self.plan.get("slides", [])):
            self.current_index = -1
            return
        if self.current_index != index:
            self.save_current()
        self.current_index = index
        item = self.plan["slides"][index]
        self.section.setText(item.get("section", ""))
        self.title_edit.setText(item.get("title", ""))
        self.layout_combo.setCurrentText(item.get("layout", "standard"))
        self.bullets.setPlainText("\n".join(item.get("bullets", [])))
        self.notes.setPlainText(item.get("notes", ""))
        self.editor_status.setText(
            f"Slide {index + 1} de {len(self.plan['slides'])}  •  {word_count(' '.join(item.get('bullets', [])))} palavras"
        )

    def move_slide(self, delta):
        self.save_current()
        source = self.current_index
        target = source + delta
        if source < 0 or target < 0 or target >= len(self.plan["slides"]):
            return
        self.plan["slides"][source], self.plan["slides"][target] = (
            self.plan["slides"][target], self.plan["slides"][source]
        )
        self.current_index = target
        self.refresh_list(target)

    def add_slide(self):
        self.save_current()
        item = {
            "title": "Novo slide", "section": "Nova seção",
            "bullets": ["Escreva uma explicação completa.", "Acrescente contexto ou exemplo.", "Explique a consequência ou importância.", "Conecte o tema ao restante da apresentação."],
            "layout": "standard", "notes": "Inclua aqui informações complementares para a apresentação oral."
        }
        index = max(0, self.current_index + 1)
        self.plan["slides"].insert(index, item)
        self.current_index = index
        self.refresh_list(index)

    def remove_slide(self):
        self.save_current()
        if len(self.plan.get("slides", [])) <= 1:
            QMessageBox.warning(self, "Não permitido", "O projeto precisa manter ao menos um slide.")
            return
        index = self.current_index
        if index < 0:
            return
        del self.plan["slides"][index]
        self.current_index = min(index, len(self.plan["slides"]) - 1)
        self.refresh_list(self.current_index)

    def set_regeneration_busy(self, busy):
        for widget in (
            self.slide_list, self.up_button, self.down_button, self.add_button,
            self.remove_button, self.section, self.title_edit, self.layout_combo,
            self.bullets, self.notes, self.save_button, self.cancel_button,
            self.export_button, self.regen_button,
        ):
            widget.setEnabled(not busy)

    def regenerate_current(self):
        self.save_current()
        if self.current_index < 0:
            return
        target_index = self.current_index
        self.set_regeneration_busy(True)
        self.editor_status.setText(f"A IA está reescrevendo o slide {target_index + 1}...")
        self.worker = Worker(regenerate_slide, (self.settings, self.plan, target_index))
        self.worker.done.connect(
            lambda item, index=target_index: self.regenerated(item, index)
        )
        self.worker.failed.connect(self.regeneration_failed)
        self.worker.progress.connect(self.editor_status.setText)
        self.worker.start()

    def regenerated(self, item, target_index=None):
        index = self.current_index if target_index is None else target_index
        if index < 0 or index >= len(self.plan.get("slides", [])):
            self.set_regeneration_busy(False)
            self.editor_status.setText("O slide original não existe mais; a resposta foi descartada.")
            return
        selected_row = max(0, self.slide_list.currentRow())
        self.plan["slides"][index] = item
        self.set_regeneration_busy(False)
        self.refresh_list(selected_row)
        self.editor_status.setText(f"Slide {index + 1} regenerado. Confira o texto antes de exportar.")

    def regeneration_failed(self, error):
        self.set_regeneration_busy(False)
        self.editor_status.setText("Não foi possível regenerar o slide.")
        QMessageBox.critical(self, "Falha na regeneração", error)

    def reject(self):
        if self.worker is not None and self.worker.isRunning():
            self.editor_status.setText(
                "A IA ainda está trabalhando. Aguarde a conclusão antes de fechar o editor."
            )
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            event.ignore()
            self.editor_status.setText(
                "A IA ainda está trabalhando. Aguarde a conclusão antes de fechar o editor."
            )
            return
        super().closeEvent(event)

    def save_current_project(self):
        self.save_current()
        try:
            path = save_edited_project(self.plan)
            self.editor_status.setText("Projeto salvo em: " + str(path))
            QMessageBox.information(self, "Projeto salvo", str(path))
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar", str(exc))

    def accept_export(self):
        self.save_current()
        if not self.plan.get("slides"):
            QMessageBox.warning(self, "Projeto vazio", "Adicione ao menos um slide.")
            return
        if self.plan.get("generation_status") in ("interrupted", "in_progress"):
            answer = QMessageBox.warning(
                self,
                "Projeto incompleto",
                "Este projeto contém apenas os slides que foram concluídos antes da interrupção. "
                "Revise a quantidade e o conteúdo antes de exportar.\n\nDeseja exportar mesmo assim?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.plan["generation_status"] = "reviewed_partial"
        self.accept()

class CreatePage(QWidget):
    generate_requested = Signal(dict)

    def __init__(self, settings):
        super().__init__()
        self.setObjectName("CreatePage")
        self.settings = settings
        self.theme = settings.get("theme", "Midnight")
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 28, 34, 28)
        root.setSpacing(16)
        title = QLabel("Crie uma apresentação com profundidade")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Transforme um tema, referências e instruções em um roteiro editável e um PowerPoint pronto.")
        subtitle.setObjectName("PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(2, 4, 12, 4)
        layout.setSpacing(16)

        content_card = QFrame()
        content_card.setObjectName("SurfaceCard")
        form = QVBoxLayout(content_card)
        form.setContentsMargins(22, 20, 22, 20)
        form.setSpacing(12)
        form.addWidget(self.section_title("01", "Conteúdo e objetivo"))
        self.topic = QLineEdit()
        self.topic.setPlaceholderText("Ex.: Revolução Francesa: causas, fases, personagens e impactos")
        self.topic.setMinimumHeight(46)
        self.audience = QComboBox()
        self.audience.addItems([
            "Ensino fundamental", "Ensino médio", "Ensino técnico",
            "Graduação", "Profissional", "Público geral"
        ])
        self.presentation_type = QComboBox()
        self.presentation_type.addItems([
            "Aula / conteúdo didático", "Relatório", "Apresentação executiva",
            "Resumo de estudo", "Linha do tempo", "Seminário acadêmico"
        ])
        self.count = QSpinBox()
        self.count.setRange(3, 24)
        self.count.setValue(12)
        self.depth = QComboBox()
        self.depth.addItems(["Equilibrado", "Detalhado", "Aprofundado"])
        self.depth.setCurrentText("Detalhado")
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        grid.addWidget(self.field("Tema principal"), 0, 0)
        grid.addWidget(self.topic, 1, 0, 1, 2)
        grid.addWidget(self.field("Público"), 2, 0)
        grid.addWidget(self.field("Tipo de apresentação"), 2, 1)
        grid.addWidget(self.audience, 3, 0)
        grid.addWidget(self.presentation_type, 3, 1)
        grid.addWidget(self.field("Slides de conteúdo"), 4, 0)
        grid.addWidget(self.field("Profundidade"), 4, 1)
        grid.addWidget(self.count, 5, 0)
        grid.addWidget(self.depth, 5, 1)
        form.addLayout(grid)
        self.extra = QTextEdit()
        self.extra.setPlaceholderText(
            "Detalhe o que precisa aparecer: períodos, conceitos, exemplos, comparações, dados, "
            "perguntas para discussão, nível de detalhe ou fontes obrigatórias..."
        )
        self.extra.setMinimumHeight(100)
        form.addWidget(self.field("Orientações e recortes específicos"))
        form.addWidget(self.extra)
        layout.addWidget(content_card)

        research_card = QFrame()
        research_card.setObjectName("SurfaceCard")
        research_layout = QVBoxLayout(research_card)
        research_layout.setContentsMargins(22, 18, 22, 18)
        research_layout.addWidget(self.section_title("02", "Pesquisa e referências"))
        self.web_search = QCheckBox("Pesquisar na web e usar fontes como contexto")
        self.web_search.setChecked(True)
        research_layout.addWidget(self.web_search)
        research_info = QLabel(
            "Busca geral por páginas, materiais educacionais e referências. Os links serão anexados "
            "ao PowerPoint; confirme afirmações importantes nas páginas originais."
        )
        research_info.setObjectName("MutedLabel")
        research_info.setWordWrap(True)
        research_layout.addWidget(research_info)
        layout.addWidget(research_card)

        design_card = QFrame()
        design_card.setObjectName("SurfaceCard")
        design_layout = QVBoxLayout(design_card)
        design_layout.setContentsMargins(22, 18, 22, 20)
        design_layout.addWidget(self.section_title("03", "Identidade visual"))
        theme_grid = QGridLayout()
        theme_grid.setSpacing(12)
        self.tiles = {}
        descriptions = {
            "Midnight": "Contraste escuro e acentos digitais.",
            "Editorial": "Visual de revista e material didático.",
            "Aurora": "Tons frios, limpos e contemporâneos.",
            "Minimal": "Neutro, discreto e focado no texto.",
            "Oceanic": "Azul oceano e verde-água, ideal para ciência.",
            "Terracota": "Tons quentes e naturais, com estilo editorial.",
            "Esmeralda": "Verdes elegantes para sustentabilidade e negócios.",
            "Sunset": "Rosa e âmbar para apresentações criativas.",
            "Blueprint": "Azul técnico para tecnologia e engenharia.",
            "Lavanda": "Roxo suave para educação e temas criativos."
        }
        for i, name in enumerate(THEMES):
            tile = ThemeTile(name, descriptions[name])
            tile.clicked.connect(self.select_theme)
            self.tiles[name] = tile
            theme_grid.addWidget(tile, i // 3, i % 3)
        design_layout.addLayout(theme_grid)
        layout.addWidget(design_card)

        action_card = QFrame()
        action_card.setObjectName("SurfaceCard")
        action_layout = QVBoxLayout(action_card)
        action_layout.setContentsMargins(22, 18, 22, 18)
        row = QHBoxLayout()
        self.generate_button = QPushButton("Criar apresentação")
        self.generate_button.setProperty("primary", True)
        self.generate_button.setMinimumHeight(48)
        self.generate_button.setMinimumWidth(230)
        self.generate_button.clicked.connect(self.request_generate)
        row.addWidget(self.generate_button)
        self.status = QLabel("IA local integrada em CPU • Pesquisa na web opcional")
        self.status.setObjectName("MutedLabel")
        row.addWidget(self.status, 1)
        action_layout.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        action_layout.addWidget(self.progress)
        layout.addWidget(action_card)
        layout.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)
        self.select_theme(self.theme)

    def field(self, label):
        widget = QLabel(label)
        widget.setObjectName("FieldLabel")
        return widget

    def section_title(self, number, title):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        pill = QLabel(number)
        pill.setObjectName("StepPill")
        pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pill.setFixedSize(30, 30)
        text = QLabel(title)
        text.setObjectName("SectionTitle")
        layout.addWidget(pill)
        layout.addWidget(text)
        layout.addStretch()
        return row

    def select_theme(self, theme):
        self.theme = theme
        for name, tile in self.tiles.items():
            tile.set_selected(name == theme)

    def request_generate(self):
        if not self.topic.text().strip():
            QMessageBox.warning(self, "Tema ausente", "Informe o tema da apresentação.")
            return
        payload = {
            "topic": self.topic.text().strip(),
            "audience": self.audience.currentText(),
            "count": self.count.value(),
            "theme": self.theme,
            "extra": self.extra.toPlainText().strip(),
            "use_web": self.web_search.isChecked(),
            "depth": self.depth.currentText(),
            "presentation_type": self.presentation_type.currentText()
        }
        self.generate_requested.emit(payload)

    def set_busy(self, busy, status=None):
        self.generate_button.setEnabled(not busy)
        self.progress.setVisible(busy)
        if status:
            self.status.setText(status)

class LibraryPage(QWidget):
    open_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("LibraryPage")
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 28, 34, 28)
        title = QLabel("Sua biblioteca")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Projetos salvos localmente neste computador.")
        subtitle.setObjectName("PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)
        card = QFrame()
        card.setObjectName("SurfaceCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        row = QHBoxLayout()
        row.addWidget(QLabel("PROJETOS RECENTES"))
        row.addStretch()
        refresh = QPushButton("Atualizar")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        open_file = QPushButton("Abrir projeto...")
        open_file.clicked.connect(self.open_file)
        row.addWidget(open_file)
        layout.addLayout(row)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda item: self.open_requested.emit(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.list, 1)
        self.open_button = QPushButton("Abrir projeto selecionado")
        self.open_button.clicked.connect(self.open_selected)
        layout.addWidget(self.open_button)
        root.addWidget(card, 1)
        self.refresh()

    def refresh(self):
        self.list.clear()
        PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        files = sorted(PROJECTS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for path in files[:100]:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                title = data.get("title", path.stem)
                count = len(data.get("slides", []))
                modified = datetime.fromtimestamp(path.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
                recovery_status = data.get("generation_status")
                recovery_tag = (
                    "⚠ RECUPERAÇÃO • "
                    if recovery_status in ("interrupted", "in_progress")
                    else "PARCIAL REVISADO • " if recovery_status == "reviewed_partial"
                    else ""
                )
                row = QListWidgetItem(f"{recovery_tag}{title}   •   {count} slides   •   {modified}")
                row.setData(Qt.ItemDataRole.UserRole, str(path))
                self.list.addItem(row)
            except Exception:
                continue
        if not files:
            self.list.addItem(QListWidgetItem("Nenhum projeto salvo ainda."))

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Abrir projeto SlideForge", str(PROJECTS_DIR), "Projeto SlideForge (*.json)")
        if path:
            self.open_requested.emit(path)

    def open_selected(self):
        item = self.list.currentItem()
        path = item.data(Qt.ItemDataRole.UserRole) if item else None
        if path:
            self.open_requested.emit(path)

class GpuScanWorker(QThread):
    completed = Signal(object)

    def run(self):
        try:
            self.completed.emit(list_gpu_devices())
        except Exception:
            self.completed.emit([])


class SettingsPage(QWidget):
    save_requested = Signal(dict)
    theme_changed = Signal(bool)

    def __init__(self, settings):
        super().__init__()
        self.setObjectName("SettingsPage")
        # Keep settings usable on shorter displays: the entire page scrolls.
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        scroll = QScrollArea(self)
        scroll.setObjectName("SettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        body.setObjectName("SettingsBody")
        content = QVBoxLayout(body)
        content.setContentsMargins(34, 28, 34, 28)
        content.setSpacing(16)
        scroll.setWidget(body)
        root.addWidget(scroll)
        root = content

        title = QLabel("Configurações")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Ajuste a aparência e o mecanismo de IA do SlideForge.")
        subtitle.setObjectName("PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        appearance_card = QFrame()
        appearance_card.setObjectName("SurfaceCard")
        appearance_layout = QVBoxLayout(appearance_card)
        appearance_layout.setContentsMargins(22, 18, 22, 18)
        appearance_layout.setSpacing(10)
        appearance_title = QLabel("Aparência")
        appearance_title.setObjectName("SectionTitle")
        appearance_layout.addWidget(appearance_title)
        self.theme_switch = QCheckBox("Modo escuro")
        self.theme_switch.setObjectName("ThemeSwitch")
        self.theme_switch.setChecked(settings.get("ui_theme", "light") == "dark")
        self.theme_switch.toggled.connect(self.theme_changed.emit)
        appearance_layout.addWidget(self.theme_switch)
        appearance_hint = QLabel("Altera imediatamente as cores da interface e mantém a preferência salva.")
        appearance_hint.setObjectName("MutedLabel")
        appearance_hint.setWordWrap(True)
        appearance_layout.addWidget(appearance_hint)
        root.addWidget(appearance_card)

        ai_card = QFrame()
        ai_card.setObjectName("SurfaceCard")
        ai_layout = QVBoxLayout(ai_card)
        ai_layout.setContentsMargins(22, 22, 22, 22)
        ai_layout.setSpacing(12)
        ai_title = QLabel("Mecanismo de IA")
        ai_title.setObjectName("SectionTitle")
        ai_layout.addWidget(ai_title)

        form = QFormLayout()
        self.mode = QComboBox()
        self.mode.addItems(["Local (IA integrada)", "Online (API compatível)"])
        self.mode.setCurrentText(settings.get("mode", "Local (IA integrada)"))
        self.url = QLineEdit(settings.get("url", ""))
        self.model = QLineEdit(settings.get("model", "Qwen2.5-7B-Instruct (Q4_K_M)"))
        self.key = QLineEdit(settings.get("key", ""))
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Modo de IA", self.mode)
        form.addRow("URL base", self.url)
        form.addRow("Modelo", self.model)
        form.addRow("Chave API", self.key)
        ai_layout.addLayout(form)
        root.addWidget(ai_card)

        acceleration_card = QFrame()
        acceleration_card.setObjectName("SurfaceCard")
        acceleration_layout = QVBoxLayout(acceleration_card)
        acceleration_layout.setContentsMargins(22, 22, 22, 22)
        acceleration_layout.setSpacing(12)
        acceleration_title = QLabel("Aceleração de hardware")
        acceleration_title.setObjectName("SectionTitle")
        acceleration_layout.addWidget(acceleration_title)

        self.backend = QComboBox()
        self.backend.addItem("CPU — recomendado", "CPU")
        self.backend.addItem("GPU Vulkan", "GPU")
        self.backend.setMinimumHeight(42)
        self.backend.setMinimumContentsLength(26)
        self.backend.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        saved_backend = str(settings.get("inference_backend", "CPU")).upper()
        self.backend.setCurrentIndex(1 if saved_backend == "GPU" else 0)

        self.gpu_device = QComboBox()
        self.gpu_device.setMinimumHeight(42)
        self.gpu_device.addItem("Detecção automática", "")
        saved_gpu_device = str(settings.get("gpu_device", ""))
        self.gpu_layers = QSpinBox()
        self.gpu_layers.setRange(1, 28)
        self.gpu_layers.setValue(max(1, min(28, int(settings.get("gpu_layers", 8) or 8))))
        self.gpu_layers.setSuffix(" camadas")
        self.gpu_layers.setMinimumHeight(42)
        self.gpu_layers.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.gpu_layers.setToolTip(
            "Número de camadas Transformer do Qwen 7B que o llama.cpp tenta manter na VRAM. "
            "Mais camadas podem reduzir o trabalho da CPU, mas consomem mais memória de vídeo."
        )
        self.offload_help = QLabel(
            "O que significa: o Qwen2.5 7B possui 28 camadas Transformer. "
            "1–4 camadas = teste conservador; 8 = divisão entre GPU e CPU; "
            "28 = tenta transferir todas as camadas Transformer para a GPU. "
            "Quanto maior o valor, maior o uso de VRAM. Se faltar memória, a inicialização "
            "pode falhar. O restante do programa e a interface do Windows continuam separados "
            "da inferência. Zero camadas significa CPU. Depois de escolher o valor, clique em "
            "Salvar configurações; somente então ele será aplicado na próxima geração local."
        )
        self.offload_help.setObjectName("MutedLabel")
        self.offload_help.setWordWrap(True)
        self.offload_help.setMinimumHeight(58)
        self.offload_help.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )

        # Device enumeration starts only after opening Settings, in a worker thread.
        self.gpu_devices = []
        self.vulkan_devices = []
        self._saved_gpu_device = saved_gpu_device
        self._gpu_scan_done = False
        self._gpu_scan_worker = None
        self.gpu_info = QLabel(
            "A detecção Vulkan será realizada ao abrir esta tela. "
            "Isso não atrasa a inicialização do SlideForge."
        )
        self.gpu_info.setWordWrap(True)
        self.gpu_info.setObjectName("MutedLabel")
        warning = QLabel(
            "A compatibilidade e a estabilidade dependem do driver e da placa de vídeo. "
            "Em um teste anterior neste computador houve perda de sinal de vídeo. "
            "Salve seus trabalhos antes de usar a GPU. Se houver falhas, selecione CPU."
        )
        warning.setWordWrap(True)
        warning.setMinimumHeight(76)
        warning.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        warning.setObjectName("WarningLabel")
        self.gpu_warning = warning

        acceleration_form = QFormLayout()
        acceleration_form.addRow("Processador de inferência", self.backend)
        acceleration_form.addRow("Offload inicial", self.gpu_layers)
        acceleration_layout.addLayout(acceleration_form)
        acceleration_layout.addWidget(self.offload_help)
        acceleration_layout.addWidget(self.gpu_info)

        self.acceleration_state = QLabel()
        self.acceleration_state.setObjectName("BackendStatus")
        self.acceleration_state.setWordWrap(True)
        self.acceleration_state.setMinimumHeight(32)
        acceleration_layout.addWidget(self.acceleration_state)
        acceleration_layout.addWidget(warning)
        root.addWidget(acceleration_card)

        info = QLabel(
            "A detecção Vulkan apenas lista a placa disponível. A inferência usa GPU somente "
            "quando GPU Vulkan está selecionada e a configuração é salva."
        )
        info.setWordWrap(True)
        info.setObjectName("MutedLabel")
        root.addWidget(info)

        button = QPushButton("Salvar configurações")
        button.setProperty("primary", True)
        button.clicked.connect(self.save)
        root.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
        root.addStretch()

        self.mode.currentTextChanged.connect(self.mode_changed)
        self.backend.currentIndexChanged.connect(self.backend_changed)
        self.mode_changed(self.mode.currentText())
        self.backend_changed()
        self.backend.currentIndexChanged.connect(self.update_acceleration_state)
        self.gpu_layers.valueChanged.connect(self.update_acceleration_state)
        self.update_acceleration_state()

    def start_gpu_scan(self):
        if self._gpu_scan_done:
            return
        if self._gpu_scan_worker is not None and self._gpu_scan_worker.isRunning():
            return
        self.gpu_info.setText("Detectando dispositivos Vulkan em segundo plano...")
        self._gpu_scan_worker = GpuScanWorker(self)
        self._gpu_scan_worker.completed.connect(self.gpu_scan_finished)
        self._gpu_scan_worker.start()

    def gpu_scan_finished(self, devices):
        self.gpu_devices = list(devices or [])
        self.vulkan_devices = [
            item for item in self.gpu_devices
            if str(item).lower().startswith("vulkan")
        ]
        self._gpu_scan_done = True
        self.gpu_device.blockSignals(True)
        self.gpu_device.clear()
        self.gpu_device.addItem("Detecção automática", "")
        for device in self.vulkan_devices:
            device_id = str(device).split(":", 1)[0].strip()
            self.gpu_device.addItem(str(device), device_id)
        saved_index = self.gpu_device.findData(str(getattr(self, "_saved_gpu_device", "")))
        if saved_index >= 0:
            self.gpu_device.setCurrentIndex(saved_index)
        self.gpu_device.blockSignals(False)
        gpu_item = self.backend.model().item(1)
        if gpu_item is not None:
            gpu_item.setEnabled(bool(self.vulkan_devices))
        if self.vulkan_devices:
            self.gpu_info.setText("GPU Vulkan detectada: " + "; ".join(self.vulkan_devices))
        else:
            self.gpu_info.setText("Nenhuma GPU Vulkan compatível foi detectada pelo runtime.")
            if self.backend.currentData() == "GPU":
                self.backend.setCurrentIndex(0)
        self.mode_changed(self.mode.currentText())
        self.backend_changed()
        self.update_acceleration_state()

    def update_acceleration_state(self, *_):
        local = self.mode.currentText().startswith("Local")
        if not local:
            message = "IA online selecionada • aceleração local não será utilizada."
        elif self.backend.currentData() == "GPU":
            message = (
                f"Configuração atual: GPU Vulkan • "
                f"{self.gpu_layers.value()} de 28 camadas solicitadas para a VRAM."
            )
        else:
            message = "Configuração atual: CPU • inferência sem offload para a GPU."
        self.acceleration_state.setText(message)

    def mode_changed(self, value):
        local = value.startswith("Local")
        self.url.setEnabled(not local)
        self.model.setEnabled(not local)
        self.key.setEnabled(not local)
        self.backend.setEnabled(local)
        if self._gpu_scan_done:
            gpu_item = self.backend.model().item(1)
            if gpu_item is not None:
                gpu_item.setEnabled(bool(self.vulkan_devices))
        self.gpu_layers.setEnabled(local and self.backend.currentData() == "GPU")
        self.gpu_device.setEnabled(local and self.backend.currentData() == "GPU")
        if local:
            self.url.setText("")
            self.model.setText("Qwen2.5-7B-Instruct (Q4_K_M)")
            self.key.clear()

    def backend_changed(self, *_):
        use_gpu = self.backend.currentData() == "GPU"
        self.gpu_layers.setEnabled(use_gpu and self.mode.currentText().startswith("Local"))
        self.gpu_device.setEnabled(use_gpu and self.mode.currentText().startswith("Local"))

    def save(self):
        local = self.mode.currentText().startswith("Local")
        backend = self.backend.currentData() if local else "CPU"
        if backend == "GPU":
            if not self.vulkan_devices:
                QMessageBox.warning(self, "GPU indisponível", "O runtime não detectou uma GPU Vulkan.")
                return
            answer = QMessageBox.warning(
                self,
                "Ativar GPU",
                "A GPU será usada na próxima geração local. Neste computador já ocorreu perda de sinal "
                "de vídeo em um teste anterior. Salve seus trabalhos antes de continuar.\\n\\n"
                "Deseja salvar esta configuração?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self.save_requested.emit({
            "mode": self.mode.currentText(),
            "url": self.url.text().strip() if not local else "",
            "model": self.model.text().strip() if not local else "Qwen2.5-7B-Instruct (Q4_K_M)",
            "key": self.key.text().strip() if not local else "",
            "inference_backend": backend,
            "gpu_layers": self.gpu_layers.value(),
            "gpu_device": str(self.gpu_device.currentData() or ""),
            "ui_theme": "dark" if self.theme_switch.isChecked() else "light",
        })

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SlideForge  •  Apresentações com IA")
        self.setWindowIcon(make_app_icon())
        self.resize(1320, 900)
        self.setMinimumSize(1080, 720)
        self.settings = load_settings()
        self.worker = None
        self.last_payload = None
        self._allow_quit = False
        self._tray_icon = None
        self.build()
        self.apply_styles()
        self.setup_tray()

    def setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray_icon = None
            app = QApplication.instance()
            if app is not None:
                app.setQuitOnLastWindowClosed(True)
            return
        app = QApplication.instance()
        if app is not None:
            app.setQuitOnLastWindowClosed(False)
        tray = QSystemTrayIcon(self)
        tray.setIcon(make_app_icon())
        tray.setToolTip("SlideForge • IA local")
        menu = QMenu()
        open_action = QAction("Abrir SlideForge", self)
        open_action.triggered.connect(self.restore_from_tray)
        quit_action = QAction("Sair completamente", self)
        quit_action.triggered.connect(self.quit_application)
        menu.addAction(open_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(self.tray_activated)
        tray.show()
        self._tray_icon = tray

    def tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self.restore_from_tray()

    def restore_from_tray(self):
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_application(self):
        self._allow_quit = True
        if self._tray_icon is not None:
            self._tray_icon.hide()
        self.close()

    def build(self):
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.setCentralWidget(central)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(238)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 22, 18, 18)
        side.setSpacing(10)
        brand = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(make_app_icon().pixmap(40, 40))
        brand.addWidget(mark)
        brand_text = QVBoxLayout()
        brand_title = QLabel("SLIDEFORGE")
        brand_title.setStyleSheet("color:#FFFFFF;font-weight:900;letter-spacing:1.8px;font-size:13pt;")
        brand_sub = QLabel("AI PRESENTATION STUDIO")
        brand_sub.setStyleSheet("color:#9BA8C0;font-size:6.5pt;font-weight:700;letter-spacing:1.2px;")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_sub)
        brand.addLayout(brand_text)
        brand.addStretch()
        side.addLayout(brand)
        side.addSpacing(26)
        small = QLabel("WORKSPACE")
        small.setStyleSheet("color:#7E8AA2;font-size:8pt;font-weight:700;letter-spacing:1.4px;")
        side.addWidget(small)
        self.stack = QStackedWidget()
        self.create_page = CreatePage(self.settings)
        self.library_page = LibraryPage()
        self.settings_page = SettingsPage(self.settings)
        self.pages = [self.create_page, self.library_page, self.settings_page]
        for page in self.pages:
            self.stack.addWidget(page)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = []
        for label, icon_text, index in [
            ("Nova apresentação", "✦", 0),
            ("Biblioteca", "▤", 1),
            ("Configurações", "⚙", 2)
        ]:
            button = QPushButton(f"{icon_text}    {label}")
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, i=index: self.stack.setCurrentIndex(i))
            self.nav_group.addButton(button, index)
            self.nav_buttons.append(button)
            side.addWidget(button)
        self.nav_buttons[0].setChecked(True)
        side.addStretch()

        # Runtime indicator stays pinned to the bottom-left of the sidebar.
        self.sidebar_status = QFrame()
        self.sidebar_status.setObjectName("SidebarStatus")
        status_layout = QVBoxLayout(self.sidebar_status)
        status_layout.setContentsMargins(12, 11, 12, 11)
        status_layout.setSpacing(7)
        status_heading = QLabel("MECANISMO DE IA")
        status_heading.setStyleSheet(
            "color:#AAB6CC;font-size:7.5pt;font-weight:800;letter-spacing:1px;"
        )
        status_layout.addWidget(status_heading)
        self.runtime_status = QLabel()
        self.runtime_status.setObjectName("BackendStatus")
        self.runtime_status.setWordWrap(True)
        self.runtime_status.setMinimumHeight(76)
        status_layout.addWidget(self.runtime_status)
        side.addWidget(self.sidebar_status)

        root.addWidget(sidebar)
        root.addWidget(self.stack, 1)

        self.create_page.generate_requested.connect(self.generate)
        self.library_page.open_requested.connect(self.open_project)
        self.settings_page.save_requested.connect(self.save_config)
        self.settings_page.theme_changed.connect(self.set_theme_preference)
        self.settings_page.backend.currentIndexChanged.connect(self.backend_choice_changed)
        self.settings_page.gpu_layers.valueChanged.connect(self.backend_choice_changed)
        self.settings_page.mode.currentTextChanged.connect(self.backend_choice_changed)
        self.stack.currentChanged.connect(self.page_changed)
        self._active_backend = None
        self._active_gpu_layers = 0
        self._active_mode = None
        self._backend_activity = ""
        self.refresh_backend_indicator()

    def page_changed(self, index):
        if index == 2:
            self.settings_page.start_gpu_scan()

    def backend_choice_changed(self, *_):
        page = self.settings_page
        self.refresh_backend_indicator(
            backend=page.backend.currentData() or "CPU",
            layers=page.gpu_layers.value(),
            mode=page.mode.currentText(),
        )

    def refresh_backend_indicator(self, activity=None, backend=None, layers=None, mode=None):
        page = getattr(self, "settings_page", None)
        if backend is None:
            backend = (
                page.backend.currentData() if page is not None
                else self.settings.get("inference_backend", "CPU")
            )
        if layers is None:
            layers = page.gpu_layers.value() if page is not None else self.settings.get("gpu_layers", 8)
        if mode is None:
            mode = page.mode.currentText() if page is not None else self.settings.get("mode", "Local (IA integrada)")
        backend = str(backend or "CPU").upper()
        local = str(mode).startswith("Local")
        layers = max(1, min(28, int(layers or 8)))
        if not local:
            text = "IA online selecionada" + chr(10) + "CPU/GPU local não utilizada"
        elif backend == "GPU":
            text = "GPU Vulkan selecionada" + chr(10) + f"Offload: {layers}/28 camadas"
        else:
            text = "CPU selecionada" + chr(10) + "Offload: 0 camadas • GPU desativada"

        saved_backend = str(self.settings.get("inference_backend", "CPU")).upper()
        saved_mode = str(self.settings.get("mode", "Local (IA integrada)"))
        saved_layers = max(1, min(28, int(self.settings.get("gpu_layers", 8) or 8)))
        if local and (backend != saved_backend or str(mode) != saved_mode or (backend == "GPU" and layers != saved_layers)):
            text += chr(10) + "Alteração ainda não salva"
        elif local:
            text += chr(10) + "Configuração salva"

        selected_mode = "Online (API compatível)" if not local else (
            "IA local • GPU Vulkan" if backend == "GPU" else "IA local • CPU"
        )
        if local and backend == "GPU":
            selected_mode += f" • {layers}/28 camadas"

        if self._active_mode == "Online":
            active_line = "Última execução iniciada: Online (API compatível)"
        elif self._active_mode == "Local":
            active = "GPU Vulkan" if self._active_backend == "GPU" else "CPU"
            active_line = f"Última execução iniciada: IA local • {active}"
            if self._active_backend == "GPU":
                active_line += f" • {self._active_gpu_layers}/28 camadas"
        else:
            active_line = "Execução nesta sessão: ainda não iniciada"

        lines = [f"MECANISMO SELECIONADO: {selected_mode}", active_line]
        if local and (backend != saved_backend or str(mode) != saved_mode or (backend == "GPU" and layers != saved_layers)):
            lines.append("Alteração não salva")
        elif not local and str(mode) != saved_mode:
            lines.append("Alteração não salva")
        else:
            lines.append("Configuração salva")

        if activity:
            lines.append(str(activity)[:110])
        elif self._backend_activity:
            lines.append(self._backend_activity[:110])
        self.runtime_status.setText(chr(10).join(lines))

    def set_theme_preference(self, enabled):
        self.settings["ui_theme"] = "dark" if enabled else "light"
        save_settings(self.settings)
        self.apply_styles()

    def apply_styles(self):
        dark = self.settings.get("ui_theme", "light") == "dark"
        if dark:
            stylesheet = """
                QWidget { font-family:'Segoe UI'; font-size:10pt; color:#EAF0F8; }
                QMainWindow, QStackedWidget, QWidget#CreatePage, QWidget#LibraryPage,
                QWidget#SettingsPage, QWidget#SettingsBody { background:#0D1524; }
                QFrame#Sidebar { background:#080F1C; border-right:1px solid #1C2B40; }
                QFrame#SidebarStatus { background:#15233A; border:1px solid #344762; border-radius:12px; }
                QPushButton#NavButton { color:#B4C0D2; background:transparent; text-align:left; padding:13px 12px; border:0; border-radius:9px; font-weight:600; }
                QPushButton#NavButton:hover { background:#1B2B43; color:#FFFFFF; }
                QPushButton#NavButton:checked { background:#303F60; color:#FFFFFF; border-left:3px solid #A093FF; }
                QPushButton#ThemeToggle { color:#E8EEF8; background:#18263B; border:1px solid #344762; text-align:left; padding:11px 12px; border-radius:9px; }
                QFrame#SurfaceCard { background:#152238; border:1px solid #2B3E59; border-radius:14px; }
                QLabel#PageTitle { color:#F4F7FC; font-size:23pt; font-weight:750; }
                QLabel#PageSubtitle { color:#B0BDD0; font-size:10pt; }
                QLabel#SectionTitle { color:#EDF2FA; font-size:13pt; font-weight:700; }
                QLabel#StepPill { background:#302D59; color:#D0C9FF; border-radius:15px; font-weight:800; }
                QLabel#FieldLabel { color:#D0D9E6; font-size:9pt; font-weight:700; }
                QLabel#MutedLabel { color:#A9B7CA; font-size:9pt; }
                QLabel#WarningLabel { color:#FFD39A; background:#382B22; border:1px solid #765638; border-radius:9px; padding:10px; }
                QLabel#BackendStatus { color:#F0F4FC; background:transparent; border:0; padding:0; font-weight:700; font-size:9pt; }
                QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {
                    background:#0B1728; border:1px solid #354A65; border-radius:9px;
                    padding:9px 11px; color:#EAF0F8; selection-background-color:#665BCF;
                }
                QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border:1px solid #A093FF; }
                QComboBox::drop-down { border:0; width:24px; }
                QPushButton { background:#1E2D44; color:#E8EEF7; border:1px solid #3A4D67; border-radius:9px; padding:9px 14px; font-weight:600; }
                QPushButton:hover { background:#2A3C58; }
                QPushButton[primary="true"] { background:#685DE0; color:#FFFFFF; border:1px solid #887EFF; }
                QPushButton[primary="true"]:hover { background:#7A70EE; }
                QPushButton:disabled { background:#1A2638; color:#77869C; }
                QCheckBox { color:#E1E8F2; spacing:8px; font-weight:600; }
                QCheckBox::indicator { width:18px; height:18px; }
                QCheckBox#ThemeSwitch { spacing:12px; padding:8px 0; font-weight:700; }
                QCheckBox#ThemeSwitch::indicator { width:42px; height:22px; border-radius:11px; background:#35465E; border:1px solid #526984; }
                QCheckBox#ThemeSwitch::indicator:checked { background:#7569EB; border:1px solid #A093FF; }
                QProgressBar { border:0; background:#2A3A52; border-radius:4px; height:7px; }
                QProgressBar::chunk { background:#9488FF; border-radius:4px; }
                QListWidget { background:#0F1B2D; border:1px solid #30435E; border-radius:10px; padding:6px; }
                QListWidget::item { padding:12px; border-radius:7px; color:#E0E8F3; }
                QListWidget::item:selected { background:#39446C; color:#F0EDFF; }
                QFrame#EditorSide { background:#111E31; border:1px solid #30435E; border-radius:12px; }
                QScrollArea { background:transparent; border:0; }
                QScrollBar:vertical { background:#101B2C; width:10px; margin:2px; border-radius:5px; }
                QScrollBar::handle:vertical { background:#3A4B66; min-height:28px; border-radius:5px; }
                QScrollBar::handle:vertical:hover { background:#596A88; }
                QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
            """
        else:
            stylesheet = """
                QWidget { font-family:'Segoe UI'; font-size:10pt; color:#202A3B; }
                QMainWindow, QStackedWidget, QWidget#CreatePage, QWidget#LibraryPage,
                QWidget#SettingsPage, QWidget#SettingsBody { background:#F3F5F9; }
                QFrame#Sidebar { background:#101827; border-right:1px solid #27344B; }
                QFrame#SidebarStatus { background:#202E46; border:1px solid #354862; border-radius:12px; }
                QPushButton#NavButton { color:#AEB8CA; background:transparent; text-align:left; padding:13px 12px; border:0; border-radius:9px; font-weight:600; }
                QPushButton#NavButton:hover { background:#1D293E; color:#FFFFFF; }
                QPushButton#NavButton:checked { background:#2B3653; color:#FFFFFF; border-left:3px solid #8D83FF; }
                QPushButton#ThemeToggle { color:#E0E7F2; background:#202B40; border:1px solid #35435B; text-align:left; padding:11px 12px; border-radius:9px; }
                QFrame#SurfaceCard { background:#FFFFFF; border:1px solid #DDE4EF; border-radius:14px; }
                QLabel#PageTitle { color:#172238; font-size:23pt; font-weight:750; }
                QLabel#PageSubtitle { color:#7A8495; font-size:10pt; }
                QLabel#SectionTitle { color:#202B3E; font-size:13pt; font-weight:700; }
                QLabel#StepPill { background:#EEEAFE; color:#665DE0; border-radius:15px; font-weight:800; }
                QLabel#FieldLabel { color:#536073; font-size:9pt; font-weight:700; }
                QLabel#MutedLabel { color:#7D8798; font-size:9pt; }
                QLabel#WarningLabel { color:#8A4B12; background:#FFF4E5; border:1px solid #F1D1A9; border-radius:9px; padding:10px; }
                QLabel#BackendStatus { color:#E4EAF5; background:transparent; border:0; padding:0; font-weight:700; font-size:8.5pt; }
                QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {
                    background:#FFFFFF; border:1px solid #DDE3EC; border-radius:9px;
                    padding:9px 11px; color:#202A3B; selection-background-color:#6C63FF;
                }
                QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border:1px solid #7C73F2; }
                QComboBox::drop-down { border:0; width:24px; }
                QPushButton { background:#F1F3F7; color:#344054; border:1px solid #E1E6EE; border-radius:9px; padding:9px 14px; font-weight:600; }
                QPushButton:hover { background:#E9EDF4; }
                QPushButton[primary="true"] { background:#675DE8; color:#FFFFFF; border:1px solid #675DE8; }
                QPushButton[primary="true"]:hover { background:#554BCB; }
                QPushButton:disabled { background:#E8EBF0; color:#99A1AE; }
                QCheckBox { color:#354154; spacing:8px; font-weight:600; }
                QCheckBox::indicator { width:18px; height:18px; }
                QCheckBox#ThemeSwitch { spacing:12px; padding:8px 0; font-weight:700; }
                QCheckBox#ThemeSwitch::indicator { width:42px; height:22px; border-radius:11px; background:#D9DEE8; border:1px solid #B8C1D0; }
                QCheckBox#ThemeSwitch::indicator:checked { background:#675DE8; border:1px solid #675DE8; }
                QProgressBar { border:0; background:#E9ECF2; border-radius:4px; height:7px; }
                QProgressBar::chunk { background:#6C63FF; border-radius:4px; }
                QListWidget { background:#FFFFFF; border:1px solid #E4E8EF; border-radius:10px; padding:6px; }
                QListWidget::item { padding:12px; border-radius:7px; color:#354154; }
                QListWidget::item:selected { background:#EEEAFE; color:#5147C8; }
                QFrame#EditorSide { background:#F8F9FC; border:1px solid #E4E8EF; border-radius:12px; }
                QScrollArea { background:transparent; border:0; }
            """
        self.setStyleSheet(stylesheet)
        self.settings_page.theme_switch.blockSignals(True)
        self.settings_page.theme_switch.setChecked(dark)
        self.settings_page.theme_switch.blockSignals(False)
        for tile in self.create_page.tiles.values():
            tile.set_dark(dark)


    def save_config(self, values):
        self.settings.update(values)
        self.settings["theme"] = self.create_page.theme
        self.settings.setdefault("ui_theme", "light")
        save_settings(self.settings)
        if str(self.settings.get("inference_backend", "CPU")).upper() == "GPU":
            self._backend_activity = (
                f"Offload salvo: {self.settings.get('gpu_layers', 8)}/28 camadas; "
                "será aplicado na próxima geração local."
            )
        else:
            self._backend_activity = "Preferência salva • será aplicada na próxima geração."
        self.refresh_backend_indicator(
            backend=self.settings.get("inference_backend", "CPU"),
            layers=self.settings.get("gpu_layers", 8),
            mode=self.settings.get("mode", "Local (IA integrada)"),
        )
        QMessageBox.information(self, "SlideForge", "Configurações salvas.")

    def generate(self, payload):
        self.last_payload = payload
        self.settings["theme"] = payload["theme"]
        save_settings(self.settings)
        self.create_page.set_busy(True, "Preparando a pesquisa e o modelo de IA...")
        args = (
            self.settings, payload["topic"], payload["audience"], payload["count"],
            payload["theme"], payload["extra"], payload["use_web"],
            payload["depth"], payload["presentation_type"]
        )
        self.worker = Worker(generate_plan, args)
        self.worker.done.connect(self.generation_done)
        self.worker.failed.connect(self.generation_failed)
        def on_progress(message):
            self.create_page.set_busy(True, message)
            message_text = str(message)
            if "IA online selecionada para esta execução." in message_text:
                self._active_mode = "Online"
                self._active_backend = None
                self._active_gpu_layers = 0
                self._backend_activity = "Requisição preparada para o provedor online."
                self.refresh_backend_indicator()
            elif "IA integrada pronta:" in message_text:
                self._active_mode = "Local"
                self._active_backend = "GPU" if "GPU Vulkan" in message_text else "CPU"
                match = re.search(r"(\d+) camadas", message_text)
                self._active_gpu_layers = int(match.group(1)) if match and self._active_backend == "GPU" else 0
                self._backend_activity = "Servidor local inicializado."
                self.refresh_backend_indicator()
            elif "Reutilizando o servidor local de IA" in message_text:
                self._active_mode = "Local"
                self._active_backend = str(self.settings.get("inference_backend", "CPU")).upper()
                self._active_gpu_layers = int(self.settings.get("gpu_layers", 8) or 8) if self._active_backend == "GPU" else 0
                self._backend_activity = "Servidor local existente reutilizado."
                self.refresh_backend_indicator()
            elif "Iniciando IA integrada:" in message_text or "GPU detectada:" in message_text:
                self._backend_activity = "Inicializando o mecanismo escolhido..."
                self.refresh_backend_indicator(activity=self._backend_activity)
        self.worker.progress.connect(on_progress)
        self.worker.start()

    def generation_done(self, plan):
        self.create_page.set_busy(False, "Roteiro criado. Revise e edite antes de exportar.")
        # Save a complete draft before the editor opens, so closing the editor
        # or cancelling the export never discards a successful generation.
        try:
            draft_path = save_project(plan)
            plan["_draft_path"] = str(draft_path)
            self.library_page.refresh()
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Rascunho não salvo",
                "A apresentação foi gerada, mas o rascunho automático não pôde ser salvo: "
                + str(exc),
            )
        editor = ProjectEditor(plan, self.settings, self)
        if editor.exec() == QDialog.DialogCode.Accepted:
            final_plan = editor.plan
            try:
                saved = save_edited_project(final_plan)
                suggested = Path.home() / "Downloads" / (clean_name(final_plan.get("title", "SlideForge")) + ".pptx")
                path, _ = QFileDialog.getSaveFileName(
                    self, "Exportar apresentação", str(suggested), "PowerPoint (*.pptx)"
                )
                if path:
                    if not path.lower().endswith(".pptx"):
                        path += ".pptx"
                    make_pptx(final_plan, Path(path), final_plan.get("theme", "Midnight"))
                    self.library_page.refresh()
                    QMessageBox.information(
                        self, "Apresentação exportada",
                        "PowerPoint editável criado.\n\n" + path + "\n\nProjeto salvo em:\n" + str(saved)
                    )
                    self.create_page.status.setText("Apresentação exportada: " + path)
                else:
                    QMessageBox.information(self, "Projeto salvo", "O projeto foi salvo para continuar editando:\n" + str(saved))
                    self.library_page.refresh()
            except Exception as exc:
                QMessageBox.critical(self, "Falha ao exportar", str(exc))
        else:
            self.library_page.refresh()
            self.create_page.status.setText(
                "Rascunho salvo na biblioteca. Você pode continuar a edição depois."
            )
        self.create_page.set_busy(False)

    def generation_failed(self, message):
        self.create_page.set_busy(False, "A geração não foi concluída.")
        self.library_page.refresh()
        QMessageBox.critical(self, "Não foi possível criar a apresentação", message)

    def open_project(self, path):
        try:
            plan = load_project(path)
            editor = ProjectEditor(plan, self.settings, self)
            if editor.exec() == QDialog.DialogCode.Accepted:
                final_plan = editor.plan
                saved = save_edited_project(final_plan)
                suggested = Path.home() / "Downloads" / (clean_name(final_plan.get("title", "SlideForge")) + ".pptx")
                out, _ = QFileDialog.getSaveFileName(self, "Exportar apresentação", str(suggested), "PowerPoint (*.pptx)")
                if out:
                    if not out.lower().endswith(".pptx"):
                        out += ".pptx"
                    make_pptx(final_plan, Path(out), final_plan.get("theme", "Midnight"))
                    QMessageBox.information(self, "Exportação concluída", "Arquivo criado:\n" + out + "\nProjeto salvo:\n" + str(saved))
                self.library_page.refresh()
        except Exception as exc:
            QMessageBox.critical(self, "Não foi possível abrir o projeto", str(exc))

    def closeEvent(self, event):
        if not self._allow_quit and self._tray_icon is not None and self._tray_icon.isVisible():
            event.ignore()
            self.hide()
            self._tray_icon.showMessage(
                "SlideForge continua ativo",
                "O aplicativo foi minimizado para a bandeja. Use o ícone para restaurar ou sair.",
                QSystemTrayIcon.MessageIcon.Information,
                3500,
            )
            return
        # If the tray icon is unavailable or no longer visible, a normal close
        # must terminate the Qt event loop instead of leaving a hidden process.
        app = QApplication.instance()
        if app is not None:
            app.setQuitOnLastWindowClosed(True)
        stop_local_server()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("SlideForge")
    app.setOrganizationName("SlideForge")
    app.setWindowIcon(make_app_icon())

    # Single-instance guard: a second launch asks the existing window to restore.
    instance_name = "SlideForge_MissionBreak56_SingleInstance"
    probe = QLocalSocket()
    probe.connectToServer(instance_name)
    if probe.waitForConnected(350):
        probe.write(b"show")
        probe.flush()
        probe.waitForBytesWritten(350)
        probe.disconnectFromServer()
        sys.exit(0)

    QLocalServer.removeServer(instance_name)
    instance_server = QLocalServer()
    if not instance_server.listen(instance_name):
        QMessageBox.critical(None, "SlideForge", "Não foi possível garantir a execução de uma única instância.")
        sys.exit(1)

    window = Window()

    def restore_existing_window():
        while instance_server.hasPendingConnections():
            client = instance_server.nextPendingConnection()
            if client:
                client.waitForReadyRead(100)
                client.readAll()
                window.showNormal()
                window.raise_()
                window.activateWindow()
                client.disconnectFromServer()
                client.deleteLater()

    instance_server.newConnection.connect(restore_existing_window)
    window.show()
    sys.exit(app.exec())
