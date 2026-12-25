"""Importação offline de documentos e recuperação lexical de trechos relevantes."""
from collections import Counter, defaultdict
from pathlib import Path
import math
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".txt", ".md"}
MAX_FILES = 10
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_TOTAL_BYTES = 60 * 1024 * 1024
MAX_FILE_CHARS = 180_000
MAX_TOTAL_CHARS = 700_000
MAX_PDF_PAGES = 250
MAX_SOURCE_ITEMS = 8
CHUNK_CHARS = 1_100
CHUNK_OVERLAP = 140

_STOPWORDS = frozenset("""
a o os as um uma uns umas de do da dos das e em no na nos nas por para com que se
ao aos sua suas seu seus como mais menos entre sobre isso esse essa estes estas
aquele aquela pela pelo pelas pelo tambem mas ou quando onde porque portanto assim
entao ha tem temos podem pode devem deve nao ja apos antes cada muito muita muitos
muitas qual quais cuja cujo ainda somente apenas ser estar esta estao sao foi foram
era eram havia houve sendo sido num numa nuns numas
""".split())

class DocumentImportCancelled(Exception):
    """A importação de documentos foi interrompida pelo usuário."""


def _check_cancelled(cancelled):
    if cancelled and cancelled():
        raise DocumentImportCancelled("Importação de documentos cancelada pelo usuário.")


def _clean_text(value):
    value = str(value or "").replace("\x00", " ")
    return re.sub(r"[ \t\r\f\v]+", " ", value).strip()


def _append_unit(units, text, locator, remaining):
    text = _clean_text(text)
    if not text or remaining <= 0:
        return remaining
    text = text[:remaining]
    if text:
        units.append({"text": text, "locator": locator})
        remaining -= len(text)
    return remaining


def _extract_pdf(path, remaining, cancelled):
    from pypdf import PdfReader

    units = []
    reader = PdfReader(str(path), strict=False)
    if reader.is_encrypted:
        try:
            if not reader.decrypt(""):
                raise ValueError("PDF protegido por senha; não foi possível abri-lo.")
        except Exception as exc:
            raise ValueError("PDF protegido por senha; não foi possível abri-lo.") from exc

    for page_index, page in enumerate(reader.pages[:MAX_PDF_PAGES], 1):
        _check_cancelled(cancelled)
        try:
            text = page.extract_text() or ""
        except Exception:
            continue
        remaining = _append_unit(units, text, f"página {page_index}", remaining)
        if remaining <= 0:
            break
    return units


def _validate_archive_size(path):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        expanded_size = sum(item.file_size for item in infos if not item.is_dir())
    if expanded_size > 100 * 1024 * 1024:
        raise ValueError("Conteúdo descompactado excede o limite de segurança de 100 MB.")


def _extract_docx(path, remaining, cancelled):
    units = []
    with zipfile.ZipFile(path) as archive:
        try:
            info = archive.getinfo("word/document.xml")
            if info.file_size > 100 * 1024 * 1024:
                raise ValueError("Texto interno do DOCX excede o limite de segurança.")
            xml_data = archive.read("word/document.xml")
        except KeyError as exc:
            raise ValueError("DOCX inválido: estrutura principal não encontrada.") from exc

    root = ET.fromstring(xml_data)
    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = []
    for index, paragraph in enumerate(root.findall(".//w:body//w:p", namespace), 1):
        _check_cancelled(cancelled)
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
        text = _clean_text(text)
        if text:
            paragraphs.append((index, text))

    group = []
    for item in paragraphs:
        group.append(item)
        if len(group) == 4:
            start, end = group[0][0], group[-1][0]
            text = "\n".join(value for _, value in group)
            remaining = _append_unit(
                units, text, f"parágrafos {start}–{end}", remaining
            )
            group = []
            if remaining <= 0:
                break
    if group and remaining > 0:
        start, end = group[0][0], group[-1][0]
        remaining = _append_unit(
            units, "\n".join(value for _, value in group),
            f"parágrafos {start}–{end}", remaining
        )
    return units


def _extract_pptx(path, remaining, cancelled):
    from pptx import Presentation

    units = []
    presentation = Presentation(str(path))
    for slide_number, slide in enumerate(presentation.slides, 1):
        _check_cancelled(cancelled)
        parts = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                text = shape.text.strip()
                if text:
                    parts.append(text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    values = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if values:
                        parts.append(" | ".join(values))
        remaining = _append_unit(
            units, "\n".join(parts), f"slide {slide_number}", remaining
        )
        if remaining <= 0:
            break
    return units


def _decode_text(path):
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def _extract_text_file(path, remaining, cancelled):
    text = _decode_text(path)
    lines = text.splitlines()
    units = []
    for start in range(0, len(lines), 45):
        _check_cancelled(cancelled)
        chunk = "\n".join(lines[start:start + 45])
        remaining = _append_unit(
            units, chunk, f"linhas {start + 1}–{min(start + 45, len(lines))}", remaining
        )
        if remaining <= 0:
            break
    return units


def _tokenize(text):
    normalized = unicodedata.normalize("NFKD", str(text or "").casefold())
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    return [
        token for token in re.findall(r"[a-z0-9]+", normalized)
        if len(token) > 2 and token not in _STOPWORDS
    ]


def _split_chunks(text):
    text = _clean_text(text)
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + CHUNK_CHARS)
        if end < len(text):
            boundary = max(
                text.rfind("\n", start + CHUNK_CHARS // 2, end),
                text.rfind(". ", start + CHUNK_CHARS // 2, end),
                text.rfind(" ", start + CHUNK_CHARS // 2, end),
            )
            if boundary > start:
                end = boundary + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(start + 1, end - CHUNK_OVERLAP)
    return chunks


def _rank_chunks(chunks, query):
    query_terms = Counter(_tokenize(query))
    tokenized = [
        Counter(_tokenize(item.get("text", item.get("snippet", ""))))
        for item in chunks
    ]
    if not chunks:
        return []
    document_frequency = Counter()
    for frequencies in tokenized:
        document_frequency.update(frequencies.keys())
    average_length = sum(sum(item.values()) for item in tokenized) / len(tokenized) or 1
    total = len(chunks)
    scored = []

    for index, frequencies in enumerate(tokenized):
        length = sum(frequencies.values()) or 1
        score = 0.0
        for term, query_frequency in query_terms.items():
            term_frequency = frequencies.get(term, 0)
            if not term_frequency:
                continue
            df = document_frequency[term]
            inverse_frequency = math.log(1 + (total - df + 0.5) / (df + 0.5))
            denominator = term_frequency + 1.5 * (
                1 - 0.75 + 0.75 * length / average_length
            )
            score += (
                inverse_frequency * term_frequency * 2.5 / denominator
                * min(query_frequency, 2)
            )
        scored.append((score, index, chunks[index]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return scored


def load_document_sources(paths, query="", progress=None, cancelled=None):
    """Lê documentos locais e retorna até oito referências com trechos ranqueados."""
    selected = list(paths or [])
    warnings = []
    if len(selected) > MAX_FILES:
        warnings.append(
            f"Foram selecionados mais de {MAX_FILES} arquivos; somente os primeiros "
            f"{MAX_FILES} serão processados."
        )
        selected = selected[:MAX_FILES]

    chunks = []
    total_bytes = 0
    total_chars = 0
    dispatch = {
        ".pdf": _extract_pdf,
        ".docx": _extract_docx,
        ".pptx": _extract_pptx,
        ".txt": _extract_text_file,
        ".md": _extract_text_file,
    }

    for file_index, raw_path in enumerate(selected, 1):
        _check_cancelled(cancelled)
        path = Path(str(raw_path)).expanduser()
        label = path.name or "arquivo"
        suffix = path.suffix.casefold()
        if suffix not in SUPPORTED_EXTENSIONS:
            warnings.append(f"{label}: formato não suportado.")
            continue
        try:
            if not path.is_file():
                warnings.append(f"{label}: arquivo não encontrado ou inacessível.")
                continue
            size = path.stat().st_size
            if size > MAX_FILE_BYTES:
                warnings.append(f"{label}: excede o limite de {MAX_FILE_BYTES // (1024 * 1024)} MB.")
                continue
            if total_bytes + size > MAX_TOTAL_BYTES:
                warnings.append("Limite total de tamanho dos documentos atingido.")
                break
            if suffix in {".docx", ".pptx"}:
                _validate_archive_size(path)
            total_bytes += size
            remaining = min(MAX_FILE_CHARS, MAX_TOTAL_CHARS - total_chars)
            if remaining <= 0:
                warnings.append("Limite total de texto extraído atingido.")
                break
            if progress:
                progress(f"Lendo documento {file_index}/{len(selected)}: {label}")
            units = dispatch[suffix](path, remaining, cancelled)
            used_chars = 0
            for unit in units:
                text = unit.get("text", "")
                used_chars += len(text)
                if len(text) < 30:
                    continue
                for part in _split_chunks(text):
                    chunks.append({
                        "title": label[:140],
                        "domain": f"Arquivo local • {suffix[1:].upper()} • {unit['locator']}",
                        "snippet": part,
                        "kind": "document",
                        "locator": unit["locator"],
                    })
            total_chars += min(used_chars, remaining)
            if not units or not any(len(unit.get("text", "")) >= 30 for unit in units):
                if suffix == ".pdf":
                    warnings.append(
                        f"{label}: nenhum texto extraível. PDFs digitalizados precisam de OCR; "
                        "o SlideForge não executa OCR."
                    )
                else:
                    warnings.append(f"{label}: nenhum texto legível foi encontrado.")
        except DocumentImportCancelled:
            raise
        except Exception as exc:
            warnings.append(f"{label}: não foi possível ler ({type(exc).__name__}: {str(exc)[:180]}).")

    ranked = _rank_chunks(chunks, query)
    grouped = defaultdict(list)
    group_scores = {}
    for score, index, chunk in ranked:
        key = (chunk["title"], chunk["domain"])
        grouped[key].append(chunk["snippet"])
        group_scores[key] = max(score, group_scores.get(key, 0.0))

    ordered_groups = sorted(grouped, key=lambda key: -group_scores[key])
    sources = []
    for title, domain in ordered_groups:
        excerpts = []
        for excerpt in grouped[(title, domain)]:
            if excerpt not in excerpts:
                excerpts.append(excerpt)
            if len(excerpts) == 2:
                break
        sources.append({
            "title": title,
            "url": "",
            "domain": domain,
            "snippet": "\n\n".join(excerpts)[:1900],
            "kind": "document",
            "local": True,
        })
        if len(sources) >= MAX_SOURCE_ITEMS:
            break

    if progress and selected and sources:
        progress(f"{len(sources)} trechos de documentos locais selecionados como fontes.")
    return sources, warnings
