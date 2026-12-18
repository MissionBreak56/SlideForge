"""Revis\u00e3o autom\u00e1tica de qualidade antes da exporta\u00e7\u00e3o do PowerPoint."""
from difflib import SequenceMatcher
import json
import re
import unicodedata
from pathlib import Path

SEVERITY_ORDER = {"high": 0, "warning": 1, "info": 2}


def _text(value):
    if isinstance(value, (dict, list)):
        return ""
    return str(value or "").strip()


def _tokens(value):
    normalized = unicodedata.normalize("NFKD", _text(value).casefold())
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    return re.findall(r"[a-z0-9]+", normalized)


def _normalise_slide(item):
    blocks = item.get("blocks")
    if isinstance(blocks, list) and blocks:
        result = []
        for block in blocks:
            if isinstance(block, dict):
                heading = _text(block.get("heading") or block.get("title"))
                body = _text(block.get("text") or block.get("body"))
            else:
                heading, body = "", _text(block)
            if body:
                result.append({"heading": heading, "text": body})
        if result:
            return result[:5]
    result = []
    for bullet in item.get("bullets", [])[:5] if isinstance(item.get("bullets"), list) else []:
        value = _text(bullet)
        if not value:
            continue
        heading, body = "", value
        if ": " in value:
            first, rest = value.split(": ", 1)
            if 1 <= len(first.split()) <= 6:
                heading, body = first.strip(), rest.strip()
        result.append({"heading": heading, "text": body})
    return result


def _layout_geometry(item, blocks):
    """Mirror the visible text-box dimensions used by the PPTX renderers."""
    layout = str(item.get("layout", "image_right")).strip().lower()
    legacy = {"standard": "image_right", "cards": "four_cards",
              "comparison": "split_text", "process": "three_columns"}
    layout = legacy.get(layout, layout)
    if layout not in {"image_right", "image_left", "banner", "three_columns", "four_cards", "text_focus", "split_text"}:
        layout = "image_right"
    image_path = Path(str(item.get("image_path") or ""))
    has_image = image_path.is_file()
    if layout in {"image_right", "image_left", "banner"} and not has_image:
        layout = "text_focus" if layout != "banner" else "three_columns"
    if layout == "banner" and len(blocks) > 3:
        layout = "image_right"

    title_specs = {
        "image_right": (8.65, 1.03, 31, 19), "image_left": (8.88, 1.10, 31, 19),
        "banner": (12.25, .82, 32, 20), "three_columns": (12.2, .85, 32, 20),
        "four_cards": (12.2, .86, 32, 20), "text_focus": (12.1, 1.05, 35, 23),
        "split_text": (12.1, .95, 34, 22),
    }
    lead_specs = {
        "image_right": (8.55, .75, 15.8), "image_left": (8.68, .80, 15.8),
        "banner": (12.05, .66, 16.2), "three_columns": (12.0, .62, 16.0),
        "four_cards": (12.0, .65, 15.8), "text_focus": (12.0, .80, 18.0),
        "split_text": (12.0, .62, 16.5),
    }
    title_w, title_h, title_size, title_min = title_specs[layout]
    lead_w, lead_h, lead_size = lead_specs[layout]
    boxes = [
        ("t\u00edtulo", _text(item.get("title")), title_w, title_h, title_size, title_min, "Georgia", True, .02),
        ("abertura", _text(item.get("lead")), lead_w, lead_h, lead_size, 11, "Calibri", False, .02),
    ]
    takeaway = _text(item.get("takeaway") or item.get("notes"))
    takeaway_specs = {
        "image_right": (8.65, .58, 12.6), "image_left": (8.68, .50, 12.6),
        "banner": (12.24, .62, 14.0), "three_columns": (12.16, .64, 14.2),
        "four_cards": (12.16, .64, 14.0), "text_focus": (12.15, .62, 14.0),
        "split_text": (12.15, .62, 14.0),
    }
    tw, th, ts = takeaway_specs[layout]
    boxes.append(("mensagem final", takeaway, tw - .36, th - .14, ts, 9.5, "Calibri", True, .015))

    def block_boxes(block, width, height, heading_size, body_size, panel, minimum=9):
        heading = _text(block.get("heading"))
        body = _text(block.get("text"))
        inset_w = width - .42 if panel else width
        if heading:
            boxes.append(("subt\u00edtulo", heading, inset_w, .43, heading_size, 10.5, "Calibri", True, .01))
            body_h = max(.20, height - (.84 if panel else .50))
        else:
            body_h = max(.20, height - (.29 if panel else 0))
        boxes.append(("texto do bloco", body, inset_w, body_h, body_size, minimum, "Calibri", False, .015))

    if layout == "image_right":
        if len(blocks) <= 2:
            for block in blocks:
                block_boxes(block, 8.65, 1.48, 18.5, 13.4, True)
        else:
            for block in blocks[:4]:
                block_boxes(block, 4.20, 1.48, 14.2, 10.8, True)
    elif layout == "image_left":
        if len(blocks) <= 2:
            for block in blocks:
                block_boxes(block, 8.68, 1.48, 17.0, 13.4, False)
        else:
            for block in blocks[:4]:
                block_boxes(block, 4.18, 1.48, 14.2, 10.8, True)
    elif layout == "banner":
        count = min(3, len(blocks))
        width = (12.24 - (count - 1) * .16) / max(1, count)
        for block in blocks[:3]:
            block_boxes(block, width, 1.42, 14.2, 11.8, True)
    elif layout == "three_columns":
        for block in blocks[:3]:
            block_boxes(block, 3.43, 2.13, 17.0, 13.3, False)
    elif layout == "four_cards":
        count = min(4, len(blocks))
        width, heading_size, body_size = (3.82, 16, 13.0) if count == 3 else (2.82, 16, 12.0)
        for block in blocks[:4]:
            block_boxes(block, width, 3.20, heading_size, body_size, True)
    elif layout == "text_focus":
        if len(blocks) <= 2:
            for block in blocks:
                block_boxes(block, 5.95, 2.80, 19.0, 15.3, True)
        else:
            for block in blocks[:4]:
                block_boxes(block, 5.95, 1.46, 16.2, 12.8, True)
    elif layout == "split_text":
        for block in blocks[:4]:
            block_boxes(block, 5.92, 1.38, 16.5, 13.2, True)
    return boxes


def inspect_presentation(plan):
    """Run deterministic checks without changing slide content."""
    from generation import _looks_english
    findings = []

    def add(severity, category, message, slide=None, suggestion=""):
        findings.append({
            "severity": severity, "category": category, "slide": slide,
            "message": str(message)[:360], "suggestion": str(suggestion)[:300],
            "source": "autom\u00e1tica",
        })

    if not _text(plan.get("title")):
        add("high", "estrutura", "A apresenta\u00e7\u00e3o est\u00e1 sem t\u00edtulo.", suggestion="Defina um t\u00edtulo antes de exportar.")
    if not _text(plan.get("subtitle")):
        add("info", "estrutura", "A capa est\u00e1 sem subt\u00edtulo ou contexto.", suggestion="Inclua uma frase que explique o objetivo da apresenta\u00e7\u00e3o.")
    if _looks_english(_text(plan.get("title")) + " " + _text(plan.get("subtitle"))):
        add("high", "idioma", "O texto da capa parece conter ingl\u00eas.", suggestion="Reescreva a capa em portugu\u00eas do Brasil.")
    try:
        from pptx_export import fit_text
        for field, value, width, height, size, minimum in (
            ("t\u00edtulo da capa", _text(plan.get("title")), 8.6, 1.65, 38, 26),
            ("subt\u00edtulo da capa", _text(plan.get("subtitle")), 7.8, 1.10, 19, 12),
        ):
            if value and fit_text(value, width, height, size, minimum, "Georgia" if "t\u00edtulo" in field else "Calibri", "t\u00edtulo" in field, .02)[0].strip() != value:
                add("warning", "layout", f"O {field} pode ultrapassar a caixa da capa.", suggestion="Resuma o texto da capa para evitar cortes ou redu\u00e7\u00e3o excessiva da fonte.")
    except Exception:
        pass

    slides = plan.get("slides") if isinstance(plan.get("slides"), list) else []
    if not slides:
        add("high", "estrutura", "A apresenta\u00e7\u00e3o n\u00e3o possui slides de conte\u00fado.")
        return _finalize(findings)

    normalized = []
    seen_titles = {}
    for index, item in enumerate(slides, 1):
        if not isinstance(item, dict):
            add("high", "estrutura", "O item do roteiro n\u00e3o est\u00e1 no formato esperado.", index)
            continue
        title = _text(item.get("title"))
        lead = _text(item.get("lead"))
        takeaway = _text(item.get("takeaway") or item.get("notes"))
        blocks = _normalise_slide(item)
        if len(blocks) > 4:
            add("warning", "estrutura", f"O slide possui {len(blocks)} blocos, mas o layout atual exibe no m\u00e1ximo quatro.", index, "Redistribua a informa\u00e7\u00e3o em outro slide para n\u00e3o perder o quinto bloco.")
        if not title:
            add("high", "estrutura", "O slide est\u00e1 sem t\u00edtulo.", index, "Adicione um t\u00edtulo curto e espec\u00edfico.")
        elif len(title) > 95:
            add("warning", "texto", "O t\u00edtulo \u00e9 muito longo e pode ficar visualmente comprimido.", index, "Resuma o t\u00edtulo sem perder o assunto principal.")
        key = " ".join(_tokens(title))
        if key:
            if key in seen_titles:
                add("warning", "repeti\u00e7\u00e3o", f"O t\u00edtulo repete o slide {seen_titles[key]}.", index, "Confira se os dois slides t\u00eam objetivos diferentes.")
            else:
                seen_titles[key] = index

        visible_fields = [("t\u00edtulo", title), ("se\u00e7\u00e3o", _text(item.get("section"))), ("abertura", lead), ("mensagem final", takeaway)]
        for block_number, block in enumerate(blocks, 1):
            visible_fields.extend([
                (f"subt\u00edtulo do bloco {block_number}", block["heading"]),
                (f"texto do bloco {block_number}", block["text"]),
            ])
        english_fields = [name for name, value in visible_fields if value and _looks_english(value)]
        if english_fields:
            add("high", "idioma", "Trechos possivelmente em ingl\u00eas: " + ", ".join(english_fields[:5]) + ".", index, "Traduza o conte\u00fado para portugu\u00eas do Brasil; preserve apenas nomes oficiais e termos t\u00e9cnicos sem tradu\u00e7\u00e3o.")
        if not blocks:
            add("high", "explica\u00e7\u00e3o", "O slide n\u00e3o possui blocos explicativos.", index, "Inclua pelo menos dois blocos com explica\u00e7\u00f5es concretas.")
        elif len(blocks) < 2:
            add("warning", "explica\u00e7\u00e3o", "H\u00e1 apenas um bloco explicativo; o assunto pode estar superficial.", index, "Acrescente contexto, evid\u00eancias ou consequ\u00eancias relevantes.")
        body_words = sum(len(_tokens(block["text"])) for block in blocks)
        if blocks and body_words < 24:
            add("warning", "explica\u00e7\u00e3o", f"O slide apresenta apenas {body_words} palavras nos blocos explicativos.", index, "Desenvolva o racioc\u00ednio com contexto, mecanismo e um exemplo ou consequ\u00eancia.")
        if not takeaway:
            add("warning", "conclus\u00e3o", "O slide n\u00e3o possui mensagem final ou s\u00edntese.", index, "Acrescente uma frase que destaque o aprendizado principal.")
        elif len(_tokens(takeaway)) < 6:
            add("info", "conclus\u00e3o", "A mensagem final est\u00e1 muito curta.", index, "Torne expl\u00edcita a rela\u00e7\u00e3o entre a explica\u00e7\u00e3o e a ideia que deve ser lembrada.")

        # The exporter truncates text when it cannot fit even at its minimum font.
        try:
            from pptx_export import fit_text
            for field, value, width, height, size, minimum, font, bold, margin in _layout_geometry(item, blocks):
                if not value:
                    continue
                fitted, _ = fit_text(value, width, height, size, minimum, font, bold, margin)
                if fitted.strip() != value.strip():
                    add("warning", "layout", f"O campo '{field}' pode ser encurtado automaticamente no PowerPoint.", index, "Resuma o texto ou redistribua a informa\u00e7\u00e3o para evitar perda de conte\u00fado.")
        except Exception as exc:
            add("info", "layout", f"N\u00e3o foi poss\u00edvel estimar o encaixe de texto: {exc}", index)

        image_path = _text(item.get("image_path"))
        if image_path:
            path = Path(image_path)
            if not path.is_file():
                add("warning", "imagem", "O arquivo de imagem n\u00e3o foi encontrado; o layout ser\u00e1 convertido para uma composi\u00e7\u00e3o sem imagem.", index, "Selecione uma imagem existente ou escolha um layout sem imagem.")
            else:
                try:
                    from PIL import Image
                    with Image.open(path) as image:
                        width, height = image.size
                        if min(width, height) < 480:
                            add("warning", "imagem", f"A imagem tem resolu\u00e7\u00e3o baixa ({width}\u00d7{height}).", index, "Use uma imagem maior para evitar perda de nitidez no tel\u00e3o ou projetor.")
                        ratio = width / max(1, height)
                        if ratio > 3.2 or ratio < .32:
                            add("info", "imagem", "A propor\u00e7\u00e3o da imagem pode exigir um corte muito forte no slide.", index, "Confira se o assunto principal permanece vis\u00edvel depois do recorte.")
                except Exception:
                    add("warning", "imagem", "O arquivo existe, mas n\u00e3o p\u00f4de ser lido como imagem.", index, "Substitua a imagem por um PNG ou JPEG v\u00e1lido.")
            credit = item.get("image_credit")
            if not isinstance(credit, dict) or not (_text(credit.get("title")) or _text(credit.get("author")) or _text(credit.get("source_url"))):
                add("info", "imagem", "A imagem n\u00e3o possui dados de autoria ou origem registrados.", index, "Registre fonte, autoria e licen\u00e7a quando aplic\u00e1vel.")

        combined = " ".join([title, lead] + [b["heading"] + " " + b["text"] for b in blocks] + [takeaway])
        normalized.append((index, key, combined))

    for pos, (index, title_key, content) in enumerate(normalized):
        content_tokens = set(_tokens(content))
        for other_index, other_title, other_content in normalized[pos + 1:]:
            other_tokens = set(_tokens(other_content))
            if not content_tokens or not other_tokens:
                continue
            overlap = len(content_tokens & other_tokens) / max(1, len(content_tokens | other_tokens))
            title_similarity = SequenceMatcher(None, title_key, other_title).ratio() if title_key and other_title else 0
            text_similarity = SequenceMatcher(None, " ".join(_tokens(content)), " ".join(_tokens(other_content))).ratio()
            if title_similarity >= .88 or text_similarity >= .90 or overlap >= .86:
                add("warning", "repeti\u00e7\u00e3o", f"O conte\u00fado est\u00e1 muito parecido com o slide {other_index}.", index, "Confira se este slide acrescenta uma informa\u00e7\u00e3o nova ou se repete a explica\u00e7\u00e3o anterior.")

    return _finalize(findings)


def _finalize(findings, ai_reviewed=False, ai_error=""):
    findings.sort(key=lambda item: (SEVERITY_ORDER.get(item.get("severity"), 3), item.get("slide") or 0, item.get("category", "")))
    summary = {level: sum(1 for item in findings if item.get("severity") == level) for level in SEVERITY_ORDER}
    return {"findings": findings, "summary": summary, "ai_reviewed": bool(ai_reviewed), "ai_error": str(ai_error or "")[:240]}


def run_presentation_review(settings, plan, progress=None, cancelled=None):
    """Run deterministic checks and one conservative AI pass; never mutate the presentation."""
    if progress:
        progress("Revis\u00e3o autom\u00e1tica: verificando idioma, repeti\u00e7\u00f5es, imagens e encaixe do texto...")
    report = inspect_presentation(plan)
    findings = list(report["findings"])
    ai_reviewed = False
    ai_error = ""
    if cancelled and cancelled():
        return _finalize(findings, False, "Revis\u00e3o cancelada.")
    try:
        import generation
        client, model = generation.make_client(settings, progress)
        if progress:
            progress("Revis\u00e3o sem\u00e2ntica: conferindo coer\u00eancia, explica\u00e7\u00f5es e rela\u00e7\u00e3o entre imagens e conte\u00fado...")
        compact = {
            "title": _text(plan.get("title")),
            "subtitle": _text(plan.get("subtitle")),
            "slides": [],
        }
        for index, item in enumerate(plan.get("slides", [])[:32], 1):
            if not isinstance(item, dict):
                continue
            blocks = _normalise_slide(item)
            credit = item.get("image_credit") if isinstance(item.get("image_credit"), dict) else {}
            image_description = _text(item.get("image_query") or credit.get("title"))
            compact["slides"].append({
                "number": index,
                "title": _text(item.get("title")),
                "section": _text(item.get("section")),
                "lead": _text(item.get("lead"))[:300],
                "blocks": [{"heading": b["heading"][:80], "text": b["text"][:420]} for b in blocks[:4]],
                "takeaway": _text(item.get("takeaway") or item.get("notes"))[:220],
                "image_description": image_description[:180],
            })
        system = (
            "Voc\u00ea \u00e9 um revisor editorial rigoroso de apresenta\u00e7\u00f5es em portugu\u00eas do Brasil. "
            "Analise apenas o material fornecido; n\u00e3o pesquise e n\u00e3o tente validar fatos externos. "
            "Procure somente: contradi\u00e7\u00f5es diretas entre slides, repeti\u00e7\u00f5es de ideias que a revis\u00e3o textual possa n\u00e3o ter captado, "
            "explica\u00e7\u00f5es sem contexto ou sem mecanismo compreens\u00edvel, conclus\u00e3o final fraca e incompatibilidade evidente "
            "entre a descri\u00e7\u00e3o da imagem e o assunto do slide. N\u00e3o invente problemas: se n\u00e3o houver evid\u00eancia clara, n\u00e3o sinalize. "
            "N\u00e3o confunda perspectivas diferentes com contradi\u00e7\u00e3o. Retorne somente JSON: "
            "{\"findings\":[{\"slide\":1,\"category\":\"coerencia|explicacao|conclusao|imagem|repeticao\","
            "\"severity\":\"warning|info\",\"message\":\"descri\u00e7\u00e3o objetiva\",\"suggestion\":\"a\u00e7\u00e3o sugerida\"}]}. "
            "Mensagens e sugest\u00f5es em portugu\u00eas do Brasil. Limite a 12 achados de maior relev\u00e2ncia."
        )
        result = generation.request_json(
            client, model,
            [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(compact, ensure_ascii=False)},
            ],
            max_tokens=1900,
            temperature=0.1,
        )
        raw_findings = result.get("findings", []) if isinstance(result, dict) else []
        valid_categories = {"coerencia", "explicacao", "conclusao", "imagem", "repeticao"}
        slide_count = len(plan.get("slides", []))
        for item in raw_findings[:12] if isinstance(raw_findings, list) else []:
            if not isinstance(item, dict):
                continue
            try:
                slide_number = int(item.get("slide", 0) or 0)
            except (TypeError, ValueError):
                slide_number = 0
            if slide_number < 1 or slide_number > slide_count:
                continue
            category = str(item.get("category", "coerencia")).strip().lower()
            if category not in valid_categories:
                category = "coerencia"
            message = _text(item.get("message"))
            if not message:
                continue
            severity = "info" if str(item.get("severity", "warning")).lower() == "info" else "warning"
            suggestion = _text(item.get("suggestion"))
            findings.append({
                "severity": severity,
                "category": category,
                "slide": slide_number,
                "message": message[:360],
                "suggestion": suggestion[:300],
                "source": "IA",
            })
        ai_reviewed = True
    except Exception as exc:
        ai_error = str(exc) or exc.__class__.__name__
    if cancelled and cancelled():
        return _finalize(findings, ai_reviewed, ai_error or "Revis\u00e3o cancelada.")
    return _finalize(findings, ai_reviewed, ai_error)
