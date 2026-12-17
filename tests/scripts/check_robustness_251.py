"""Regressões da 2.5.1: roteiro com repetição/lista vazia, reparos de conteúdo, ajuste de texto,
notas do apresentador, imagens (limite/orçamento) e limpeza de assets."""
import os
import re
import tempfile
import time
from pathlib import Path

import generation
import pptx_export
import storage
import themes
import web_search
from textutils import word_count

TEXT = (
    "Este bloco explica o contexto, descreve o mecanismo principal e mostra as consequências "
    "práticas para o público acompanhar o raciocínio com clareza e segurança."
)
LEAD = (
    "Esta abertura situa o público no tema, apresenta o problema central e antecipa o caminho "
    "que o slide percorre para explicar o assunto."
)
TAKEAWAY = (
    "A mensagem final resume o aprendizado principal deste slide. "
    "Ela conecta a ideia ao próximo ponto da apresentação com clareza."
)


def content_for(title, layout="image_right"):
    return {"slides": [{
        "title": title, "layout": layout, "lead": LEAD,
        "blocks": [{"heading": f"Ponto {n}", "text": f"{TEXT} Detalhe {n}."} for n in range(1, 5)],
        "takeaway": TAKEAWAY, "image_query": "objeto concreto fotografavel",
    }]}


def make_model(mode):
    """mode: 'empty' (bloco 5 vazio + recuperação repetida) | 'partial' | 'offline'"""
    calls = {"chunk": 0, "recover": 0, "content": 0}
    catalog = {}

    def item(i, title=None):
        data = {"title": title or f"Slide {i}", "section": f"Parte {i}",
                "focus": f"Foco específico {i}", "layout": "text_focus"}
        catalog[data["title"]] = data
        return data

    def fake(client, model, messages, max_tokens=1800, temperature=0.35):
        system, prompt = messages[0]["content"], messages[1]["content"]
        if "editor-chefe" in system:
            if mode == "offline":
                raise ConnectionError("servidor indisponível")
            if "RECUPERAÇÃO INDIVIDUAL DO ROTEIRO" in prompt:
                calls["recover"] += 1
                # A IA insiste em repetir o primeiro slide do roteiro.
                return {"slides": [item(1)]}
            calls["chunk"] += 1
            start, end = map(int, re.search(r"posições (\d+) a (\d+)", prompt).groups())
            if mode == "empty" and start == 17:
                return {"slides": []}
            if mode == "partial" and start == 5:
                # 3 de 4: o primeiro repete um título do bloco anterior.
                return {"slides": [item(4, "Slide 3")] + [item(i) for i in (6, 7)]}
            return {"title": "Tema de teste", "subtitle": "Sub",
                    "slides": [item(i) for i in range(start, end + 1)]}
        calls["content"] += 1
        title = re.search(r"Título obrigatório: ([^\r\n]+)", prompt).group(1).strip().rstrip(".")
        return content_for(title)

    return fake, calls


def run(mode, count=24, **extra):
    fake, calls = make_model(mode)
    events = []
    with tempfile.TemporaryDirectory() as tmp:
        storage.PROJECTS_DIR = Path(tmp)
        storage.ASSETS_DIR = Path(tmp) / "assets"
        generation.make_client = lambda settings, progress=None: (object(), "mock")
        generation.search_web = lambda query, max_results=8, progress=None: []
        generation.request_json = fake
        plan = generation.generate_plan(
            {}, "Saúde da criança", "Público geral", count, "Editorial", "",
            use_web=extra.pop("use_web", False), depth="Detalhado",
            presentation_type="Aula / conteúdo didático", progress=events.append, **extra,
        )
    return plan, calls, events


# ---------- 1) o erro da tela: bloco 5/6 vazio + recuperação repetindo título -> não aborta
plan, calls, events = run("empty")
titles = [s["title"] for s in plan["slides"]]
focuses = [s.get("focus", "") for s in plan["slides"]]
assert len(titles) == 24, len(titles)
assert len({t.casefold() for t in titles}) == 24, titles
assert calls["recover"] >= 4, calls
assert any("reconstruído slide por slide" in e for e in events), events

# ---------- 2) bloco parcial (3 de 4, um repetido): aproveita o que veio e recupera o que falta
plan, calls, events = run("partial", count=8)
titles = [s["title"] for s in plan["slides"]]
assert len(titles) == 8 and len({t.casefold() for t in titles}) == 8, titles
assert "Slide 6" in titles and "Slide 7" in titles, titles  # slides válidos preservados
assert any("Ajustando o bloco 2/2" in e for e in events), events

# ---------- 3) falha de conexão continua abortando (não inventa roteiro)
try:
    run("offline", count=8)
    raise AssertionError("falha de conexão deveria abortar")
except ConnectionError:
    pass
except ValueError as exc:
    assert "slide" in str(exc).lower() or "conex" in str(exc).lower() or "indispon" in str(exc).lower(), exc

# ---------- 4) helpers do roteiro
used_t, used_f = {"tema"}, set()
item = generation._unique_outline_item(
    {"title": "Tema", "focus": "Foco A", "section": "S"}, used_t, used_f, 3, "Tema")
assert item["title"].casefold() != "tema" and item["layout"] in generation.EDITORIAL_LAYOUTS
fb = generation._fallback_outline_item("Saúde", 5, 24, {"saude aspecto 5"}, set())
assert fb["title"] and fb["focus"] and fb["section"]

# ---------- 5) conteúdo: abertura curta e bloco curto são reparados na última tentativa
expected = [{"title": "T", "focus": "o cuidado com a saúde infantil", "layout": "text_focus"}]
rule = themes.DEPTH_RULES["Aprofundado"]


def structured(lead, texts, takeaway=TAKEAWAY):
    return {"slides": [{"title": "T", "layout": "text_focus", "lead": lead, "takeaway": takeaway,
                        "blocks": [{"heading": f"H{n}", "text": t} for n, t in enumerate(texts)]}]}


def words(n, tag):
    return " ".join(f"{tag}{i}" for i in range(n)) + "."


texts = [words(14, "alfa"), words(15, "beta"), words(13, "gama"), words(14, "delta")]
data = structured(words(8, "abre"), texts)
errors = generation.validate_slide_batch(data, expected, "Aprofundado")
assert any("curto" in e or "abertura" in e for e in errors), errors
data = structured(words(8, "abre"), texts)
errors = generation.validate_slide_batch(data, expected, "Aprofundado", final_attempt=True)
assert errors == [], errors
assert word_count(data["slides"][0]["lead"]) >= rule["lead_min"], data["slides"][0]["lead"]
assert "o cuidado com a saúde infantil" in data["slides"][0]["lead"]

# ---------- 6) ajuste de texto: cabe na caixa, preserva texto curto e encurta só em último caso
short, size = pptx_export.fit_text("Texto curto.", 3.78, 0.64, 10.8, 9)
assert short == "Texto curto." and size == 10.8
long_text = " ".join(f"palavra{i}" for i in range(80)) + "."
fitted, size = pptx_export.fit_text(long_text, 3.78, 0.64, 10.8, 9)
assert 9 <= size < 10.8 and word_count(fitted) < 80
inner_h = 0.64 - 0.06 * 1.3
assert pptx_export._line_count(fitted, 3.78 - 0.12, size, pptx_export.BODY_FONT) * size * 1.2 / 72 <= inner_h
medium = ("saúde cuidado vacina rotina " * 6).strip() + "."
fitted_m, size_m = pptx_export.fit_text(medium, 3.78, 0.64, 10.8, 9)
assert fitted_m == medium and size_m >= 9  # 24 palavras comuns cabem sem cortar

# ---------- 7) PPTX: fontes seguras e sem notas do apresentador (como na 2.5.0)
plan, _, _ = run("empty", count=8)
with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, "t.pptx")
    pptx_export.make_pptx(plan, out, "Editorial")
    from pptx import Presentation
    prs = Presentation(out)
    assert not any(s.has_notes_slide for s in prs.slides)
    fonts = set()
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    for run_ in para.runs:
                        if run_.font.name:
                            fonts.add(run_.font.name)
    assert fonts <= {"Georgia", "Calibri", "Consolas"}, fonts

# ---------- 8) imagens: serviço recusa -> para; orçamento de tempo -> para
for scenario in ("recusa", "tempo"):
    attempts = []
    with tempfile.TemporaryDirectory() as tmp:
        storage.PROJECTS_DIR = Path(tmp)
        storage.ASSETS_DIR = Path(tmp) / "assets"
        storage.ASSETS_DIR.mkdir()

        def fake_download(query, destination, timeout=10):
            attempts.append(query)
            if scenario == "recusa" and len(attempts) == 2:
                raise generation.ImageServiceUnavailable("HTTP 429")
            Path(destination).write_bytes(b"x")
            return {"path": str(destination), "title": f"img{len(attempts)}", "author": "a",
                    "license": "CC BY", "license_url": "u", "source_url": "s"}

        clock = {"t": 0.0}

        def fake_monotonic():
            clock["t"] += 100.0 if scenario == "tempo" and attempts else 0.0
            return clock["t"]

        generation.download_commons_image = fake_download
        real_monotonic = generation.time.monotonic
        generation.time.monotonic = fake_monotonic
        try:
            plan, _, events = run("none", count=6, use_web=True)
        except Exception:
            raise
        finally:
            generation.time.monotonic = real_monotonic
    assert len(attempts) == 2 if scenario == "recusa" else len(attempts) == 1, (scenario, attempts)
    assert any("imagens" in e.lower() for e in events), (scenario, events)

# ---------- 9) limpeza de assets
with tempfile.TemporaryDirectory() as tmp:
    storage.PROJECTS_DIR = Path(tmp) / "projects"
    storage.ASSETS_DIR = Path(tmp) / "assets"
    storage.PROJECTS_DIR.mkdir()
    storage.ASSETS_DIR.mkdir()
    used, old, fresh = (storage.ASSETS_DIR / n for n in ("used.jpg", "old.jpg", "fresh.jpg"))
    for f in (used, old, fresh):
        f.write_bytes(b"x")
    past = time.time() - 7200
    os.utime(used, (past, past))
    os.utime(old, (past, past))
    import json
    (storage.PROJECTS_DIR / "p.json").write_text(
        json.dumps({"slides": [{"image_path": str(used)}]}), encoding="utf-8")
    assert storage.prune_unused_assets() == 1
    assert used.exists() and fresh.exists() and not old.exists()
    # projeto ilegível => não apaga nada
    old.write_bytes(b"x")
    os.utime(old, (past, past))
    (storage.PROJECTS_DIR / "quebrado.json").write_text("{", encoding="utf-8")
    assert storage.prune_unused_assets() == 0 and old.exists()

# ---------- 10) 429 do Openverse vira ImageServiceUnavailable
from urllib.error import HTTPError
real_get = web_search._get


def boom(*a, **k):
    raise HTTPError("https://api.openverse.org", 429, "Too Many Requests", {}, None)


web_search._get = boom
try:
    with tempfile.TemporaryDirectory() as tmp:
        try:
            web_search.download_commons_image("gato", Path(tmp) / "x.jpg", timeout=5)
            raise AssertionError("deveria sinalizar limite de uso")
        except web_search.ImageServiceUnavailable:
            pass
finally:
    web_search._get = real_get

print("ROBUSTNESS_251_OK")
