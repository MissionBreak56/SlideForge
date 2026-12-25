"""Exportação PowerPoint com composições editoriais, parágrafos e imagens creditadas."""
from pathlib import Path

from themes import THEMES
from charts import normalize_chart_data

Presentation = Inches = Pt = RGBColor = MSO_SHAPE = None
PP_ALIGN = MSO_ANCHOR = MSO_AUTO_SIZE = None

LEGACY_LAYOUTS = {
    "standard": "image_right",
    "cards": "four_cards",
    "comparison": "split_text",
    "process": "three_columns",
}
LAYOUTS = {
    "image_right", "image_left", "banner", "three_columns",
    "four_cards", "text_focus", "split_text",
}
# Fontes presentes em qualquer instalação do Office (Windows e macOS); o PPTX não embute fontes,
# então fontes raras seriam substituídas no computador de quem abrir o arquivo.
TITLE_FONT = "Georgia"
BODY_FONT = "Calibri"
MONO_FONT = "Consolas"

# Padr?o acad?mico de legibilidade do SlideForge (conven??o recomendada,
# n?o uma exig?ncia tipogr?fica literal da ABNT): corpo >= 18 pt, t?tulos >= 30 pt.
MIN_BODY_PT = 18
MIN_HEADING_PT = 22
MIN_TITLE_PT = 30

# Largura média de um caractere, em fração do corpo da fonte (texto em português, minúsculas e espaços).
_CHAR_EM = {"Georgia": 0.56, "Calibri": 0.50, "Consolas": 0.55}


def _line_count(text, width_in, size_pt, font, bold=False):
    em = _CHAR_EM.get(font, 0.56) * (1.07 if bold else 1.0)
    per_line = max(6, int(width_in * 72 / (size_pt * em)))
    lines = 0
    for paragraph in str(text).split("\n"):
        lines += 1
        used = 0
        for word in paragraph.split():
            need = len(word) + (1 if used else 0)
            if used + need <= per_line:
                used += need
            else:
                lines += max(1, -(-len(word) // per_line)) if used == 0 else 1
                used = len(word) % per_line or min(len(word), per_line)
    return lines


def fit_text(value, width_in, height_in, size, min_size, font=BODY_FONT, bold=False,
             margin=0.06, line_height=1.2):
    """Escolhe o maior tamanho (até min_size) em que o texto cabe na caixa.

    O autoajuste do PowerPoint só roda quando alguém edita a caixa; por isso o tamanho é
    calculado aqui. Se nem no tamanho mínimo couber, o texto é encurtado em um limite de frase.
    Retorna (texto, tamanho).
    """
    text = str(value or "").strip()
    if not text:
        return text, size
    inner_w = max(0.3, width_in - 2 * margin)
    inner_h = max(0.15, height_in - margin * 1.3)

    def fits(candidate, pt):
        return _line_count(candidate, inner_w, pt, font, bold) * pt * line_height / 72 <= inner_h

    current = float(size)
    while True:
        if fits(text, current):
            return text, current
        if current - 0.5 < min_size:
            break
        current -= 0.5
    words = text.split()
    while len(words) > 4 and not fits(" ".join(words), min_size):
        words.pop()
    candidate = " ".join(words)
    cut = max(candidate.rfind(". "), candidate.rfind("! "), candidate.rfind("? "))
    if cut > len(candidate) * 0.6:
        candidate = candidate[:cut + 1]
    elif not candidate.endswith((".", "!", "?")):
        candidate = candidate.rstrip(",;:- ") + "…"
    return candidate, min_size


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


def add_text(slide, x, y, w, h, value, size, color, bold=False,
             align=None, valign=None, font=BODY_FONT, margin=0.06, fit=None):
    _load_pptx()
    if fit:
        value, size = fit_text(value, w, h, size, fit, font, bold, margin)
    align = PP_ALIGN.LEFT if align is None else align
    valign = MSO_ANCHOR.MIDDLE if valign is None else valign
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    tf.margin_left = Inches(margin)
    tf.margin_right = Inches(margin)
    tf.margin_top = Inches(margin * 0.65)
    tf.margin_bottom = Inches(margin * 0.65)
    tf.vertical_anchor = valign
    paragraph = tf.paragraphs[0]
    paragraph.text = str(value or "")
    paragraph.alignment = align
    paragraph.font.name = font
    paragraph.font.size = Pt(size)
    paragraph.font.bold = bold
    paragraph.font.color.rgb = color
    return shape


def add_panel(slide, x, y, w, h, colors, dark=False, radius=True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    panel = slide.shapes.add_shape(
        shape_type, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    panel.fill.solid()
    panel.fill.fore_color.rgb = ppt_color(colors["cover"] if dark else colors["card"])
    panel.line.color.rgb = ppt_color(colors["cover"] if dark else colors["line"])
    if dark:
        panel.line.fill.background()
    return panel


def add_kicker(slide, label, colors, x=0.55, y=0.30):
    width = min(4.8, max(2.0, 0.13 * len(str(label)) + 0.55))
    tag = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(width), Inches(.43)
    )
    tag.fill.solid()
    tag.fill.fore_color.rgb = ppt_color(colors["cover"])
    tag.line.fill.background()
    add_text(
        slide, x + .17, y + .03, width - .32, .34,
        str(label).upper()[:42], 9.2, ppt_color("F4F7FA"), True,
        font=MONO_FONT, margin=.01
    )


def add_title(slide, title, colors, x=.55, y=.88, w=12.2, h=.9, size=34):
    return add_text(
        slide, x, y, w, h, title, size, ppt_color(colors["ink"]), True,
        valign=MSO_ANCHOR.MIDDLE, font=TITLE_FONT, margin=.02, fit=30
    )


def add_lead(slide, lead, colors, x=.60, y=1.84, w=12.0, h=.72, size=22):
    if not str(lead or "").strip():
        return None
    return add_text(
        slide, x, y, w, h, lead, size, ppt_color(colors["ink"]),
        valign=MSO_ANCHOR.TOP, font=BODY_FONT, margin=.02, fit=20
    )


def add_block(slide, block, x, y, w, h, colors, dark=False,
              heading_size=24, body_size=20, panel=True, index=0):
    heading = str(block.get("heading", "") or "").strip()
    text = str(block.get("text", "") or "").strip()
    if panel:
        add_panel(slide, x, y, w, h, colors, dark=dark)
        stripe = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(x), Inches(y + .22),
            Inches(.055), Inches(max(.15, h - .36))
        )
        stripe.fill.solid()
        stripe.fill.fore_color.rgb = ppt_color(colors["secondary"] if index % 2 else colors["accent"])
        stripe.line.fill.background()
        inset_x = x + .22
        inset_w = w - .42
        top = y + .17
    else:
        inset_x, inset_w, top = x, w, y
    color = ppt_color("FFFFFF" if dark else colors["ink"])
    if heading:
        add_text(
            slide, inset_x, top, inset_w, .43, heading, heading_size,
            ppt_color(colors["secondary"] if dark else colors["accent"]),
            True, font=BODY_FONT, valign=MSO_ANCHOR.MIDDLE, margin=.01, fit=21
        )
        body_y = top + .50
        body_h = max(.20, y + h - body_y - (.17 if panel else 0))
    else:
        body_y = top
        body_h = max(.20, y + h - body_y - (.12 if panel else 0))
    add_text(
        slide, inset_x, body_y, inset_w, body_h, text, body_size, color,
        valign=MSO_ANCHOR.TOP, font=BODY_FONT, margin=.015, fit=18
    )


def add_takeaway(slide, value, colors, x=.55, y=6.34, w=12.2, h=.62, dark=True, size=22):
    value = str(value or "").strip()
    if not value:
        return
    add_panel(slide, x, y, w, h, colors, dark=dark, radius=False)
    add_text(
        slide, x + .18, y + .07, w - .36, h - .14, value, size,
        ppt_color("FFFFFF" if dark else colors["ink"]), True,
        valign=MSO_ANCHOR.MIDDLE, font=BODY_FONT, margin=.015, fit=18.5
    )


def add_picture_cover(slide, image_path, x, y, w, h):
    path = Path(str(image_path or ""))
    if not path.is_file():
        return None
    _load_pptx()
    try:
        from PIL import Image
        with Image.open(path) as image:
            image_ratio = image.width / max(1, image.height)
        target_ratio = w / h
        picture = slide.shapes.add_picture(str(path), Inches(x), Inches(y),
                                           width=Inches(w), height=Inches(h))
        if image_ratio > target_ratio:
            visible = target_ratio / image_ratio
            crop = (1 - visible) / 2
            picture.crop_left = crop
            picture.crop_right = crop
        else:
            visible = image_ratio / target_ratio
            crop = (1 - visible) / 2
            picture.crop_top = crop
            picture.crop_bottom = crop
        return picture
    except Exception:
        return None


def add_image_credit(slide, credit, x, y, w, colors):
    if not isinstance(credit, dict):
        return
    title = str(credit.get("title", "")).strip()
    author = str(credit.get("author", "")).strip()
    license_name = str(credit.get("license", "")).strip()
    source_url = str(credit.get("source_url", "")).strip()
    parts = [part for part in (title, author, license_name) if part]
    if not parts:
        return
    shape = add_text(
        slide, x, y, w, .20, "", 14, ppt_color(colors["muted"]),
        valign=MSO_ANCHOR.MIDDLE, font=BODY_FONT, margin=0
    )
    paragraph = shape.text_frame.paragraphs[0]
    paragraph.clear()
    source_text = "Imagem: " + " · ".join(part for part in (title, author) if part)
    source_run = paragraph.add_run()
    source_run.text = source_text[:170]
    source_run.font.name = BODY_FONT
    source_run.font.size = Pt(14)
    source_run.font.color.rgb = ppt_color(colors["muted"])
    if source_url:
        source_run.hyperlink.address = source_url
    if license_name:
        license_run = paragraph.add_run()
        license_run.text = " · licença " + license_name
        license_run.font.name = BODY_FONT
        license_run.font.size = Pt(14)
        license_run.font.color.rgb = ppt_color(colors["muted"])
        if credit.get("license_url"):
            license_run.hyperlink.address = str(credit["license_url"])


def add_footer(slide, index, colors):
    add_text(
        slide, .57, 7.14, 9.8, .16, "SLIDEFORGE  ·  APRESENTAÇÃO",
        7.5, ppt_color(colors["muted"]), True, font=MONO_FONT, margin=0
    )
    add_text(
        slide, 12.10, 7.07, .54, .24, f"{index:02d}", 8.5,
        ppt_color(colors["muted"]), True, align=PP_ALIGN.RIGHT, margin=0
    )


def add_cover(prs, plan, colors, blank):
    cover = prs.slides.add_slide(blank)
    cover.background.fill.solid()
    cover.background.fill.fore_color.rgb = ppt_color(colors["cover"])
    decor = cover.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(9.2), Inches(-1.45), Inches(5.9), Inches(5.9)
    )
    decor.fill.solid()
    decor.fill.fore_color.rgb = ppt_color(colors["cover_soft"])
    decor.fill.transparency = 17
    decor.line.fill.background()
    decor2 = cover.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(10.4), Inches(4.5), Inches(4.0), Inches(4.0)
    )
    decor2.fill.solid()
    decor2.fill.fore_color.rgb = ppt_color(colors["secondary"])
    decor2.fill.transparency = 45
    decor2.line.fill.background()
    add_text(
        cover, .85, 1.62, 7.2, .35, "APRESENTAÇÃO  /  CONTEÚDO",
        16, ppt_color(colors["secondary"]), True, font=MONO_FONT, margin=0
    )
    add_text(
        cover, .82, 2.30, 8.6, 1.65, plan.get("title", "Apresentação"),
        38, ppt_color("FFFFFF"), True, valign=MSO_ANCHOR.BOTTOM,
        font=TITLE_FONT, margin=.02
    )
    add_text(
        cover, .87, 4.22, 7.8, 1.10, plan.get("subtitle", ""),
        22, ppt_color("F4F1EC"), valign=MSO_ANCHOR.TOP, margin=.02
    )
    add_text(
        cover, .88, 6.43, 9.0, .28,
        f"{plan.get('presentation_type', 'Apresentação')}  ·  {plan.get('depth', 'Detalhado')}",
        16, ppt_color(colors["secondary"]), True, font=MONO_FONT, margin=0
    )
    return cover


def _normalise_blocks(item):
    blocks = item.get("blocks")
    if isinstance(blocks, list) and blocks:
        result = []
        for block in blocks:
            if isinstance(block, dict):
                heading = str(block.get("heading") or block.get("title") or "").strip()
                text = str(block.get("text") or block.get("body") or "").strip()
            else:
                heading, text = "", str(block or "").strip()
            if text:
                result.append({"heading": heading, "text": text})
        if result:
            return result[:5]
    result = []
    for bullet in item.get("bullets", [])[:5]:
        value = str(bullet or "").strip()
        if not value:
            continue
        heading, text = "", value
        if ": " in value:
            first, rest = value.split(": ", 1)
            if 1 <= len(first.split()) <= 6:
                heading, text = first.strip(), rest.strip()
        result.append({"heading": heading, "text": text})
    return result


def _render_image_right(slide, item, blocks, lead, takeaway, colors, number):
    image = item.get("image_path")
    add_kicker(slide, item.get("section", "CONTEÚDO"), colors, .48, .23)
    add_title(slide, item.get("title", "Slide"), colors, .48, .82, 8.65, 1.03, 31)
    add_lead(slide, lead, colors, .55, 1.92, 8.55, .75, 20)
    image_ok = add_picture_cover(slide, image, 9.58, .47, 3.28, 6.38)
    if image_ok:
        add_image_credit(slide, item.get("image_credit"), 9.58, 6.88, 3.28, colors)
    if len(blocks) <= 2:
        positions = [(.54, 2.90, 8.65, 1.48), (.54, 4.55, 8.65, 1.48)]
        for idx, block in enumerate(blocks):
            add_block(slide, block, *positions[idx], colors,
                      heading_size=24, body_size=20, index=idx)
    else:
        for idx, block in enumerate(blocks[:4]):
            row, col = divmod(idx, 2)
            x = .54 + col * 4.43
            y = 2.83 + row * 1.62
            add_block(slide, block, x, y, 4.20, 1.48, colors,
                      heading_size=22, body_size=18, index=idx)
    add_takeaway(slide, takeaway, colors, .54, 6.34, 8.65, .58, size=22)
    add_footer(slide, number, colors)


def _render_image_left(slide, item, blocks, lead, takeaway, colors, number):
    image_ok = add_picture_cover(slide, item.get("image_path"), .52, .93, 3.10, 5.92)
    if image_ok:
        add_image_credit(slide, item.get("image_credit"), .52, 6.89, 3.10, colors)
    add_kicker(slide, item.get("section", "CONTEÚDO"), colors, 3.88, .28)
    add_title(slide, item.get("title", "Slide"), colors, 3.84, .88, 8.88, 1.10, 31)
    add_lead(slide, lead, colors, 3.92, 2.05, 8.68, .80, 20)
    if len(blocks) <= 2:
        for idx, block in enumerate(blocks):
            add_block(
                slide, block, 3.90, 3.10 + idx * 1.62, 8.68, 1.48,
                colors, heading_size=23, body_size=20, panel=False, index=idx
            )
    else:
        for idx, block in enumerate(blocks[:4]):
            row, col = divmod(idx, 2)
            x = 3.90 + col * 4.40
            y = 3.05 + row * 1.62
            add_block(
                slide, block, x, y, 4.18, 1.48,
                colors, heading_size=22, body_size=18, panel=True, index=idx
            )
    add_takeaway(slide, takeaway, colors, 3.90, 6.46, 8.68, .50, size=22)
    add_footer(slide, number, colors)


def _render_banner(slide, item, blocks, lead, takeaway, colors, number):
    add_kicker(slide, item.get("section", "CONTEXTO"), colors, .50, .26)
    add_title(slide, item.get("title", "Slide"), colors, .50, .89, 12.25, .82, 32)
    add_lead(slide, lead, colors, .58, 1.78, 12.05, .66, 20)
    image_ok = add_picture_cover(slide, item.get("image_path"), .53, 2.55, 12.24, 1.48)
    if image_ok:
        add_image_credit(slide, item.get("image_credit"), .56, 4.06, 11.8, colors)
    # The wide image introduces the subject; the lower section still carries
    # the actual explanatory blocks, so no generated information is discarded.
    cards = blocks[:3]
    columns = 3 if len(cards) == 3 else max(1, len(cards))
    gap = .16
    available = 12.24 - (columns - 1) * gap
    card_width = available / columns
    for idx, block in enumerate(cards):
        row, col = divmod(idx, columns)
        x = .53 + col * (card_width + gap)
        y = 4.30 + row * 1.55
        if not image_ok:
            y = 2.62 + row * 1.55
        add_block(
            slide, block, x, y, card_width, 1.42, colors,
            heading_size=22, body_size=18, panel=True, index=idx
        )
    add_takeaway(slide, takeaway, colors, .53, 6.23, 12.24, .62, size=22)
    add_footer(slide, number, colors)


def _render_three_columns(slide, item, blocks, lead, takeaway, colors, number):
    if len(blocks) > 3:
        _render_four_cards(slide, item, blocks, lead, takeaway, colors, number)
        return
    add_kicker(slide, item.get("section", "IDEIAS PRINCIPAIS"), colors, .50, .26)
    add_title(slide, item.get("title", "Slide"), colors, .50, .88, 12.2, .85, 32)
    add_lead(slide, lead, colors, .58, 1.78, 12.0, .62, 20)
    blocks = blocks[:3]
    for idx, block in enumerate(blocks):
        x = .52 + idx * 4.12
        add_panel(slide, x, 2.65, 3.85, 3.28, colors, dark=False)
        badge = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, Inches(x + .22), Inches(2.89), Inches(.52), Inches(.52)
        )
        badge.fill.solid()
        badge.fill.fore_color.rgb = ppt_color(colors["accent"] if idx % 2 == 0 else colors["secondary"])
        badge.line.fill.background()
        add_text(slide, x + .22, 2.90, .52, .48, str(idx + 1), 11,
                 ppt_color("FFFFFF"), True, align=PP_ALIGN.CENTER, margin=0)
        add_block(
            slide, block, x + .20, 3.57, 3.43, 2.13, colors,
            heading_size=23, body_size=20, panel=False, index=idx
        )
    add_takeaway(slide, takeaway, colors, .52, 6.23, 12.16, .64, size=22)
    add_footer(slide, number, colors)


def _render_four_cards(slide, item, blocks, lead, takeaway, colors, number):
    add_kicker(slide, item.get("section", "PONTOS-CHAVE"), colors, .50, .26)
    add_title(slide, item.get("title", "Slide"), colors, .50, .88, 12.2, .86, 32)
    add_lead(slide, lead, colors, .58, 1.78, 12.0, .65, 20)
    cards = blocks[:4]
    if len(cards) == 3:
        card_width = 3.82
        start_x = .73
        step = 4.08
    else:
        card_width = 2.82
        start_x = .52
        step = 3.08
    for idx, block in enumerate(cards):
        x = start_x + idx * step
        add_block(
            slide, block, x, 2.70, card_width, 3.20, colors,
            heading_size=22, body_size=18 if len(cards) == 4 else 20,
            panel=True, index=idx
        )
    add_takeaway(slide, takeaway, colors, .52, 6.22, 12.16, .64, size=22)
    add_footer(slide, number, colors)


def _render_text_focus(slide, item, blocks, lead, takeaway, colors, number):
    add_kicker(slide, item.get("section", "ANÁLISE"), colors, .52, .27)
    add_title(slide, item.get("title", "Slide"), colors, .52, .90, 12.1, 1.05, 35)
    add_lead(slide, lead, colors, .62, 2.02, 12.0, .80, 22)
    if len(blocks) <= 2:
        positions = [(.58, 3.02, 5.95, 2.80), (6.78, 3.02, 5.95, 2.80)]
        for idx, block in enumerate(blocks):
            add_block(slide, block, *positions[idx], colors,
                      heading_size=25, body_size=21, panel=True, index=idx)
    else:
        for idx, block in enumerate(blocks[:4]):
            col = idx % 2
            row = idx // 2
            x = .58 + col * 6.18
            y = 2.96 + row * 1.62
            add_block(slide, block, x, y, 5.95, 1.46, colors,
                      heading_size=22, body_size=18, panel=True, index=idx)
    add_takeaway(slide, takeaway, colors, .58, 6.25, 12.15, .62, size=22)
    add_footer(slide, number, colors)


def _render_split_text(slide, item, blocks, lead, takeaway, colors, number):
    add_kicker(slide, item.get("section", "PERSPECTIVAS"), colors, .52, .27)
    add_title(slide, item.get("title", "Slide"), colors, .52, .90, 12.1, .95, 34)
    add_lead(slide, lead, colors, .62, 1.91, 12.0, .62, 20)
    columns = [blocks[::2], blocks[1::2]]
    labels = ["PERSPECTIVA A", "PERSPECTIVA B"]
    for col, subset in enumerate(columns):
        x = .58 + col * 6.17
        add_text(slide, x + .08, 2.70, 5.72, .29, labels[col], 9.2,
                 ppt_color(colors["accent"] if col == 0 else colors["secondary"]),
                 True, font=MONO_FONT, margin=0)
        for row, block in enumerate(subset[:2]):
            y = 3.12 + row * 1.52
            add_block(slide, block, x, y, 5.92, 1.38, colors,
                      heading_size=23, body_size=19, panel=True, index=row + col * 2)
    add_takeaway(slide, takeaway, colors, .58, 6.25, 12.15, .62, size=22)
    add_footer(slide, number, colors)


def add_native_chart(slide, chart_data, colors, x=.82, y=2.62, w=11.68, h=3.25):
    """Insere um gráfico nativo editável no PowerPoint."""
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION

    chart_types = {"bar": XL_CHART_TYPE.BAR_CLUSTERED, "line": XL_CHART_TYPE.LINE_MARKERS,
                   "pie": XL_CHART_TYPE.PIE}
    data = CategoryChartData()
    data.categories = chart_data["categories"]
    for item in chart_data["series"]:
        data.add_series(item["name"], item["values"])
    shape = slide.shapes.add_chart(chart_types[chart_data["type"]],
                                   Inches(x), Inches(y), Inches(w), Inches(h), data)
    chart = shape.chart
    chart.has_title = True
    chart.chart_title.text_frame.text = chart_data["title"]
    chart.chart_title.text_frame.paragraphs[0].font.name = BODY_FONT
    chart.chart_title.text_frame.paragraphs[0].font.size = Pt(15)
    chart.has_legend = chart_data["type"] == "pie" or len(chart_data["series"]) > 1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.name = BODY_FONT
        chart.legend.font.size = Pt(10)
    palette = [colors["accent"], colors["secondary"], colors["cover_soft"]]
    if chart_data["type"] == "pie":
        plot = chart.plots[0]
        plot.has_data_labels = True
        plot.data_labels.show_category_name = True
        plot.data_labels.show_percentage = True
        plot.data_labels.font.name = BODY_FONT
        plot.data_labels.font.size = Pt(10)
        for index, point in enumerate(chart.series[0].points):
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = ppt_color(palette[index % len(palette)])
    else:
        for index, series in enumerate(chart.series):
            if chart_data["type"] == "line":
                series.format.line.color.rgb = ppt_color(palette[index % len(palette)])
                series.format.line.width = Pt(2.5)
            else:
                series.format.fill.solid()
                series.format.fill.fore_color.rgb = ppt_color(palette[index % len(palette)])
        if chart_data["type"] == "bar":
            chart.category_axis.reverse_order = True
        chart.category_axis.tick_labels.font.name = BODY_FONT
        chart.category_axis.tick_labels.font.size = Pt(10)
        chart.value_axis.tick_labels.font.name = BODY_FONT
        chart.value_axis.tick_labels.font.size = Pt(10)
        chart.value_axis.has_major_gridlines = True
        plot = chart.plots[0]
        plot.has_data_labels = True
        plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        plot.data_labels.font.name = BODY_FONT
        plot.data_labels.font.size = Pt(10)
    return shape


def _render_chart_slide(slide, item, chart_data, colors, number):
    add_kicker(slide, item.get("section", "DADOS E EVIDÊNCIAS"), colors, .52, .27)
    add_title(slide, item.get("title", "Análise de dados"), colors, .52, .86, 12.1, .86, 32)
    add_lead(slide, item.get("lead", ""), colors, .62, 1.78, 12.0, .65, 19)
    add_native_chart(slide, chart_data, colors, .78, 2.48, 11.78, 3.48)
    refs = ", ".join(f"[{value}]" for value in chart_data["source_refs"])
    add_text(slide, .82, 5.98, 11.7, .22, "Dados: fontes " + refs,
             9, ppt_color(colors["muted"]), font=BODY_FONT, margin=0)
    add_takeaway(slide, item.get("takeaway") or item.get("notes"), colors,
                 .55, 6.30, 12.18, .60, size=20)
    add_footer(slide, number, colors)


def render_content_slide(prs, item, colors, number, blank):
    slide = prs.slides.add_slide(blank)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = ppt_color(colors["bg"])
    # A subtle top rule keeps the deck coherent without forcing the same layout.
    top = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(.075)
    )
    top.fill.solid()
    top.fill.fore_color.rgb = ppt_color(colors["secondary"])
    top.line.fill.background()

    blocks = _normalise_blocks(item)
    lead = str(item.get("lead", "") or "").strip()
    try:
        chart_data = normalize_chart_data(item.get("chart"))
    except ValueError:
        chart_data = None
    if chart_data:
        _render_chart_slide(slide, item, chart_data, colors, number)
        return slide
    takeaway = str(item.get("takeaway") or item.get("notes") or "").strip()
    layout = str(item.get("layout", "image_right")).strip().lower()
    layout = LEGACY_LAYOUTS.get(layout, layout)
    if layout not in LAYOUTS:
        layout = "image_right"

    # Image-dependent compositions fall back to typography-led layouts when
    # no licensed image could be retrieved or the image file has disappeared.
    image_path = item.get("image_path")
    has_image = Path(str(image_path or "")).is_file()
    if layout in {"image_right", "image_left", "banner"} and not has_image:
        layout = "text_focus" if layout != "banner" else "three_columns"
    if layout == "banner" and len(blocks) > 3:
        # A banner with four long explanations gets too compressed; keep the
        # same image but switch to the more spacious right-image composition.
        layout = "image_right"

    renderer = {
        "image_right": _render_image_right,
        "image_left": _render_image_left,
        "banner": _render_banner,
        "three_columns": _render_three_columns,
        "four_cards": _render_four_cards,
        "text_focus": _render_text_focus,
        "split_text": _render_split_text,
    }[layout]
    renderer(slide, item, blocks, lead, takeaway, colors, number)
    return slide


def add_sources_slide(prs, sources, colors, page_number, blank):
    if not sources:
        return 0
    page_count = 0
    for offset in range(0, len(sources), 8):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = ppt_color(colors["bg"])
        top = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(.075)
        )
        top.fill.solid()
        top.fill.fore_color.rgb = ppt_color(colors["secondary"])
        top.line.fill.background()
        add_kicker(slide, "REFERÊNCIAS", colors, .56, .30)
        add_title(slide, "Fontes e materiais consultados", colors, .56, .90, 12.0, .82, 30)
        add_lead(
            slide,
            "Consulte os materiais originais para conferir o contexto, as datas e a interpretação das informações utilizadas.",
            colors, .62, 1.82, 12.0, .55, 18
        )
        for local_index, source in enumerate(sources[offset:offset + 8]):
            index = offset + local_index
            col = local_index // 4
            row = local_index % 4
            x = .60 + col * 6.15
            y = 2.55 + row * .91
            add_panel(slide, x, y, 5.90, .78, colors)
            title = str(source.get("title", "Fonte"))[:145]
            link = add_text(slide, x + .16, y + .09, 5.55, .30,
                            f"[{index + 1}] {title}", 18,
                            ppt_color(colors["accent"]), True, margin=.01)
            source_url = str(source.get("url", "")).strip()
            if source_url.startswith(("https://", "http://")):
                try:
                    if link.text_frame.paragraphs[0].runs:
                        link.text_frame.paragraphs[0].runs[0].hyperlink.address = source_url
                except Exception:
                    pass
            add_text(slide, x + .17, y + .43, 5.48, .20,
                     str(source.get("domain", ""))[:95], 16,
                     ppt_color(colors["muted"]), margin=0)
        add_footer(slide, page_number + page_count, colors)
        page_count += 1
    return page_count


def make_pptx(plan, path, theme):
    _load_pptx()
    colors = THEMES.get(theme, THEMES.get("Editorial", THEMES["Midnight"]))
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    add_cover(prs, plan, colors, blank)
    slides = plan.get("slides", [])
    for index, item in enumerate(slides, start=1):
        render_content_slide(prs, item, colors, index, blank)
    add_sources_slide(prs, plan.get("sources", []), colors, len(slides) + 1, blank)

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
