"""Exportação PDF visual de slides, com imagens, gráficos vetoriais e referências."""
import math
import os
import uuid
from pathlib import Path
from xml.sax.saxutils import escape

from themes import THEMES
from charts import normalize_chart_data

PAGE_WIDTH = 960
PAGE_HEIGHT = 540
MARGIN = 42
FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"


def _register_fonts():
    """Registra fontes Unicode comuns sem exigir arquivos de fonte no pacote."""
    global FONT_REGULAR, FONT_BOLD
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    candidates = [
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
         Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf")),
    ]
    for regular, bold in candidates:
        if regular.is_file() and bold.is_file():
            try:
                if "SlideForgeSans" not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont("SlideForgeSans", str(regular)))
                    pdfmetrics.registerFont(TTFont("SlideForgeSans-Bold", str(bold)))
                FONT_REGULAR, FONT_BOLD = "SlideForgeSans", "SlideForgeSans-Bold"
                return
            except Exception:
                continue


def _hex(value):
    from reportlab.lib.colors import HexColor
    return HexColor("#" + str(value).replace("#", ""))


def _paragraph(canvas, text, x, top, width, max_height, colors, size=14,
               bold=False, color=None, align=0, min_size=8, leading=None):
    """Desenha texto com quebra automática e reduz fonte se necessário."""
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph

    value = str(text or "").strip()
    if not value:
        return 0
    value = escape(value).replace("\n", "<br/>")
    chosen_color = color or colors["ink"]
    current = float(size)
    while current >= min_size:
        style = ParagraphStyle(
            name="SlideForgePDF",
            fontName=FONT_BOLD if bold else FONT_REGULAR,
            fontSize=current,
            leading=leading or current * 1.23,
            textColor=_hex(chosen_color),
            alignment=align,
            spaceAfter=0,
            spaceBefore=0,
            allowWidows=0,
            allowOrphans=0,
        )
        paragraph = Paragraph(value, style)
        _, height = paragraph.wrap(width, max_height)
        if height <= max_height:
            paragraph.drawOn(canvas, x, top - height)
            return height
        current -= 0.5
    words = value.split()
    while words:
        candidate = " ".join(words).rstrip(" ,;:") + "…"
        style = ParagraphStyle(
            name="SlideForgePDFCompact",
            fontName=FONT_BOLD if bold else FONT_REGULAR,
            fontSize=min_size,
            leading=leading or min_size * 1.2,
            textColor=_hex(chosen_color),
            alignment=align,
        )
        paragraph = Paragraph(candidate, style)
        _, height = paragraph.wrap(width, max_height)
        if height <= max_height:
            paragraph.drawOn(canvas, x, top - height)
            return height
        words.pop()
    return 0


def _box(canvas, x, top, width, height, fill, stroke=None, radius=12):
    canvas.setFillColor(_hex(fill))
    canvas.setStrokeColor(_hex(stroke or fill))
    canvas.setLineWidth(0.8)
    canvas.roundRect(x, PAGE_HEIGHT - top - height, width, height, radius, stroke=1, fill=1)


def _footer(canvas, number, colors, label="SLIDEFORGE"):
    canvas.setFillColor(_hex(colors["muted"]))
    canvas.setFont(FONT_BOLD, 7.5)
    canvas.drawString(MARGIN, 15, label)
    canvas.drawRightString(PAGE_WIDTH - MARGIN, 15, f"{number:02d}")


def _draw_image(canvas, path, x, top, width, height):
    from reportlab.lib.utils import ImageReader

    image_path = Path(str(path or ""))
    if not image_path.is_file():
        return False
    try:
        canvas.drawImage(
            ImageReader(str(image_path)), x, PAGE_HEIGHT - top - height,
            width=width, height=height, preserveAspectRatio=True, anchor="c", mask="auto",
        )
        return True
    except Exception:
        return False


def _image_credit(canvas, credit, x, top, width, colors):
    if not isinstance(credit, dict):
        return
    parts = [str(credit.get(key) or "").strip()
             for key in ("title", "author", "license")]
    parts = [part for part in parts if part]
    if parts:
        _paragraph(canvas, "Imagem: " + " · ".join(parts), x, top + 13, width, 22,
                   colors, size=7.5, color=colors["muted"], min_size=6.5)


def _draw_cover(canvas, plan, colors):
    canvas.setFillColor(_hex(colors["cover"]))
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    canvas.setFillColor(_hex(colors["cover_soft"]))
    canvas.circle(PAGE_WIDTH - 85, PAGE_HEIGHT - 20, 180, stroke=0, fill=1)
    canvas.setFillColor(_hex(colors["secondary"]))
    canvas.circle(PAGE_WIDTH - 115, 95, 86, stroke=0, fill=1)
    canvas.setFillColor(_hex(colors["secondary"]))
    canvas.setFont(FONT_BOLD, 10)
    canvas.drawString(72, 400, "SLIDEFORGE  /  APRESENTAÇÃO")
    _paragraph(canvas, plan.get("title", "Apresentação"), 70, 365, 700, 130,
               colors, size=38, bold=True, color="FFFFFF", min_size=25, leading=46)
    _paragraph(canvas, plan.get("subtitle", ""), 74, 215, 640, 76,
               colors, size=20, color="F4F1EC", min_size=13, leading=26)
    details = " · ".join(str(value) for value in (
        plan.get("presentation_type", "Apresentação"), plan.get("depth", "Detalhado")
    ) if value)
    canvas.setFillColor(_hex(colors["secondary"]))
    canvas.setFont(FONT_BOLD, 10)
    canvas.drawString(74, 64, details[:120])
    canvas.showPage()


def _draw_blocks(canvas, blocks, x, top, width, height, colors):
    if not blocks:
        return
    count = len(blocks)
    columns = 1 if width > 500 and count >= 5 else (2 if width > 500 else 1)
    rows = math.ceil(count / columns)
    gap = 8 if count >= 5 else 12
    cell_width = (width - gap * (columns - 1)) / columns
    cell_height = (height - gap * (rows - 1)) / rows
    for index, block in enumerate(blocks[:6]):
        row, column = divmod(index, columns)
        left = x + column * (cell_width + gap)
        cell_top = top + row * (cell_height + gap)
        _box(canvas, left, cell_top, cell_width, cell_height,
             colors["card"], colors["line"], radius=8 if count >= 5 else 10)
        heading = str(block.get("heading") or "").strip()
        body = str(block.get("text") or "").strip()
        inset = 10 if count >= 5 else 13
        if cell_height < 95:
            if heading:
                _paragraph(canvas, heading, left + inset, cell_top + 16, cell_width - inset * 2,
                           17, colors, size=10.5, bold=True, color=colors["accent"], min_size=8)
            body_top = cell_top + (34 if heading else 19)
            body_height = max(17, cell_height - (39 if heading else 24))
            body_size, body_min = 8.5, 7
        else:
            if heading:
                _paragraph(canvas, heading, left + inset, cell_top + 22, cell_width - inset * 2,
                           28, colors, size=14, bold=True, color=colors["accent"], min_size=10)
            body_top = cell_top + (55 if heading else 27)
            body_height = max(25, cell_height - (68 if heading else 40))
            body_size, body_min = 11.5, 8
        _paragraph(canvas, body, left + inset, body_top, cell_width - inset * 2,
                   body_height, colors, size=body_size, color=colors["ink"], min_size=body_min)


def _draw_takeaway(canvas, item, colors):
    value = str(item.get("takeaway") or item.get("notes") or "").strip()
    if not value:
        return
    _box(canvas, MARGIN, 478, PAGE_WIDTH - 2 * MARGIN, 39, colors["cover"], colors["cover"], 5)
    _paragraph(canvas, value, MARGIN + 15, 489, PAGE_WIDTH - 2 * MARGIN - 30,
               28, colors, size=11, bold=True, color="FFFFFF", min_size=8)


def _draw_chart(canvas, chart, colors, x, top, width, height):
    """Desenha gráficos vetoriais mantendo texto e traços nítidos."""
    chart_type = chart["type"]
    values = [series["values"] for series in chart["series"]]
    palette = [colors["accent"], colors["secondary"], colors["cover_soft"]]
    _box(canvas, x, top, width, height, colors["card"], colors["line"], 10)
    _paragraph(canvas, chart["title"], x + 18, top + 31, width - 36, 30,
               colors, size=15, bold=True, min_size=11)
    plot_x = x + 70
    plot_top = top + 56
    plot_width = width - 100
    plot_height = height - 104
    base_y = PAGE_HEIGHT - plot_top - plot_height
    if chart_type == "pie":
        series_values = values[0]
        total = sum(series_values)
        center_x = x + width * 0.42
        center_y = PAGE_HEIGHT - (top + height * .58)
        radius = min(plot_height * .42, plot_width * .28)
        angle = 0
        for index, value in enumerate(series_values):
            extent = 360 * value / total
            canvas.setFillColor(_hex(palette[index % len(palette)]))
            canvas.setStrokeColor(_hex(colors["card"]))
            canvas.wedge(center_x - radius, center_y - radius, center_x + radius, center_y + radius,
                         angle, extent, stroke=1, fill=1)
            mid = math.radians(angle + extent / 2)
            label_x = center_x + math.cos(mid) * (radius + 24)
            label_y = center_y + math.sin(mid) * (radius + 24)
            canvas.setFillColor(_hex(colors["ink"]))
            canvas.setFont(FONT_BOLD, 8)
            canvas.drawCentredString(label_x, label_y, f"{chart['categories'][index]} {value:g}")
            angle += extent
    else:
        flat = [value for series in values for value in series]
        minimum, maximum = min(0, min(flat)), max(1, max(flat))
        if maximum == minimum:
            maximum = minimum + 1
        scale = plot_height / (maximum - minimum)
        zero_y = base_y + (0 - minimum) * scale
        canvas.setStrokeColor(_hex(colors["line"]))
        canvas.setLineWidth(0.8)
        canvas.line(plot_x, base_y, plot_x, base_y + plot_height)
        canvas.line(plot_x, zero_y, plot_x + plot_width, zero_y)
        category_count = len(chart["categories"])
        group_width = plot_width / category_count
        if chart_type == "bar":
            bar_width = min(32, group_width * .62 / len(values))
            for series_index, series_values in enumerate(values):
                for category_index, value in enumerate(series_values):
                    center = plot_x + (category_index + .5) * group_width
                    bar_x = center - (len(values) * bar_width) / 2 + series_index * bar_width
                    value_y = base_y + (value - minimum) * scale
                    rect_y = min(zero_y, value_y)
                    rect_h = max(1.2, abs(value_y - zero_y))
                    canvas.setFillColor(_hex(palette[series_index % len(palette)]))
                    canvas.roundRect(bar_x, rect_y, bar_width - 2, rect_h, 2, stroke=0, fill=1)
                    canvas.setFillColor(_hex(colors["ink"]))
                    canvas.setFont(FONT_REGULAR, 7.5)
                    canvas.drawCentredString(bar_x + (bar_width - 2) / 2,
                                             value_y + (4 if value >= 0 else -11), f"{value:g}")
        else:
            for series_index, series_values in enumerate(values):
                coords = []
                for category_index, value in enumerate(series_values):
                    px = plot_x + (category_index + .5) * group_width
                    py = base_y + (value - minimum) * scale
                    coords.append((px, py))
                canvas.setStrokeColor(_hex(palette[series_index % len(palette)]))
                canvas.setFillColor(_hex(palette[series_index % len(palette)]))
                canvas.setLineWidth(2.2)
                for first, second in zip(coords, coords[1:]):
                    canvas.line(first[0], first[1], second[0], second[1])
                for (px, py), value in zip(coords, series_values):
                    canvas.circle(px, py, 3.5, stroke=0, fill=1)
                    canvas.setFillColor(_hex(colors["ink"]))
                    canvas.setFont(FONT_REGULAR, 7.5)
                    canvas.drawCentredString(px, py + 8, f"{value:g}")
                    canvas.setFillColor(_hex(palette[series_index % len(palette)]))
        for index, label in enumerate(chart["categories"]):
            cx = plot_x + (index + .5) * group_width
            canvas.setFillColor(_hex(colors["ink"]))
            canvas.setFont(FONT_REGULAR, 8)
            canvas.drawCentredString(cx, base_y - 17, label[:22])
    if len(chart["series"]) > 1 or chart_type == "pie":
        legend_y = PAGE_HEIGHT - (top + height - 25)
        for index, series in enumerate(chart["series"]):
            legend_x = x + width - 190
            canvas.setFillColor(_hex(palette[index % len(palette)]))
            canvas.rect(legend_x, legend_y, 8, 8, stroke=0, fill=1)
            canvas.setFillColor(_hex(colors["ink"]))
            canvas.setFont(FONT_REGULAR, 8)
            canvas.drawString(legend_x + 13, legend_y, series["name"][:24])


def _draw_chart_slide(canvas, item, chart, colors, number):
    canvas.setFillColor(_hex(colors["bg"]))
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    canvas.setFillColor(_hex(colors["secondary"]))
    canvas.rect(0, PAGE_HEIGHT - 7, PAGE_WIDTH, 7, stroke=0, fill=1)
    canvas.setFillColor(_hex(colors["accent"]))
    canvas.setFont(FONT_BOLD, 8)
    canvas.drawString(MARGIN, PAGE_HEIGHT - 31, str(item.get("section") or "DADOS E EVIDÊNCIAS").upper()[:48])
    _paragraph(canvas, item.get("title", "Análise de dados"), MARGIN, PAGE_HEIGHT - 48,
               PAGE_WIDTH - 2 * MARGIN, 52, colors, size=29, bold=True, min_size=22)
    _paragraph(canvas, item.get("lead", ""), MARGIN, PAGE_HEIGHT - 110,
               PAGE_WIDTH - 2 * MARGIN, 52, colors, size=14, min_size=10)
    _draw_chart(canvas, chart, colors, MARGIN, 172, PAGE_WIDTH - 2 * MARGIN, 258)
    refs = ", ".join(f"[{value}]" for value in chart["source_refs"])
    canvas.setFillColor(_hex(colors["muted"]))
    canvas.setFont(FONT_REGULAR, 8)
    canvas.drawString(MARGIN, 57, "Dados: fontes " + refs)
    _draw_takeaway(canvas, item, colors)
    _footer(canvas, number, colors)
    canvas.showPage()


def _draw_content_slide(canvas, item, colors, number):
    try:
        chart = normalize_chart_data(item.get("chart"))
    except ValueError:
        chart = None
    if chart:
        _draw_chart_slide(canvas, item, chart, colors, number)
        return
    canvas.setFillColor(_hex(colors["bg"]))
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    canvas.setFillColor(_hex(colors["secondary"]))
    canvas.rect(0, PAGE_HEIGHT - 7, PAGE_WIDTH, 7, stroke=0, fill=1)
    canvas.setFillColor(_hex(colors["accent"]))
    canvas.setFont(FONT_BOLD, 8)
    canvas.drawString(MARGIN, PAGE_HEIGHT - 31, str(item.get("section") or "CONTEÚDO").upper()[:48])
    _paragraph(canvas, item.get("title", "Slide"), MARGIN, PAGE_HEIGHT - 48,
               PAGE_WIDTH - 2 * MARGIN, 50, colors, size=28, bold=True, min_size=21)
    _paragraph(canvas, item.get("lead", ""), MARGIN, PAGE_HEIGHT - 104,
               PAGE_WIDTH - 2 * MARGIN, 42, colors, size=13.5, min_size=10)
    layout = str(item.get("layout", "text_focus")).strip().lower()
    image_path = str(item.get("image_path") or "")
    has_image = bool(image_path and Path(image_path).is_file())
    if layout == "image_left" and has_image:
        image_x, content_x, content_w = MARGIN, 305, 613
    elif layout == "image_right" and has_image:
        image_x, content_x, content_w = 665, MARGIN, 580
    elif layout == "banner" and has_image:
        _draw_image(canvas, image_path, MARGIN, 155, PAGE_WIDTH - 2 * MARGIN, 118)
        _image_credit(canvas, item.get("image_credit"), MARGIN, 275, PAGE_WIDTH - 2 * MARGIN, colors)
        image_x, content_x, content_w = -1, MARGIN, PAGE_WIDTH - 2 * MARGIN
    else:
        image_x, content_x, content_w = -1, MARGIN, PAGE_WIDTH - 2 * MARGIN
    if image_x >= 0:
        if _draw_image(canvas, image_path, image_x, 155, 253, 286):
            _image_credit(canvas, item.get("image_credit"), image_x, 441, 253, colors)
    raw_blocks = item.get("blocks")
    if isinstance(raw_blocks, list) and raw_blocks:
        blocks = []
        for block in raw_blocks[:6]:
            if isinstance(block, dict):
                heading = str(block.get("heading") or block.get("title") or "").strip()
                body = str(block.get("text") or block.get("body") or "").strip()
            else:
                heading, body = "", str(block or "").strip()
            if body:
                blocks.append({"heading": heading, "text": body})
    else:
        blocks = [{"heading": "", "text": str(value)}
                  for value in item.get("bullets", [])[:6] if str(value).strip()]
    block_top, block_height = (295, 158) if layout == "banner" and has_image else (155, 288)
    _draw_blocks(canvas, blocks, content_x, block_top, content_w, block_height, colors)
    _draw_takeaway(canvas, item, colors)
    _footer(canvas, number, colors)
    canvas.showPage()


def _draw_sources(canvas, sources, colors, first_number):
    if not sources:
        return 0
    page_count = 0
    for offset in range(0, len(sources), 8):
        canvas.setFillColor(_hex(colors["bg"]))
        canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
        canvas.setFillColor(_hex(colors["secondary"]))
        canvas.rect(0, PAGE_HEIGHT - 7, PAGE_WIDTH, 7, stroke=0, fill=1)
        canvas.setFillColor(_hex(colors["accent"]))
        canvas.setFont(FONT_BOLD, 8)
        canvas.drawString(MARGIN, PAGE_HEIGHT - 31, "REFERÊNCIAS")
        _paragraph(canvas, "Fontes e materiais consultados", MARGIN, PAGE_HEIGHT - 48,
                   PAGE_WIDTH - 2 * MARGIN, 46, colors, size=25, bold=True, min_size=20)
        for local_index, source in enumerate(sources[offset:offset + 8]):
            row, column = divmod(local_index, 2)
            left = MARGIN + column * 440
            top = 125 + row * 86
            _box(canvas, left, top, 420, 76, colors["card"], colors["line"], 8)
            title = str(source.get("title") or "Fonte sem título")
            _paragraph(canvas, f"{offset + local_index + 1}. {title}", left + 12, top + 18,
                       396, 24, colors, size=10.5, bold=True, min_size=8)
            _paragraph(canvas, str(source.get("domain") or ""), left + 12, top + 41,
                       396, 16, colors, size=8, color=colors["muted"], min_size=7)
            _paragraph(canvas, str(source.get("snippet") or ""), left + 12, top + 57,
                       396, 34, colors, size=7.5, color=colors["ink"], min_size=6.5)
            url = str(source.get("url") or "").strip()
            if url.startswith(("https://", "http://")):
                canvas.linkURL(
                    url, (left + 12, PAGE_HEIGHT - top - 76, left + 408, PAGE_HEIGHT - top - 54),
                    relative=0, thickness=0,
                )
        _footer(canvas, first_number + page_count, colors, label="SLIDEFORGE  ·  REFERÊNCIAS")
        canvas.showPage()
        page_count += 1
    return page_count


def make_pdf(plan, path, theme="Midnight"):
    """Exporta a apresentação em PDF 16:9 com texto e gráficos vetoriais."""
    from reportlab.pdfgen import canvas as pdf_canvas

    if not isinstance(plan, dict) or not isinstance(plan.get("slides"), list) or not plan["slides"]:
        raise ValueError("O projeto precisa conter ao menos um slide para exportar.")
    colors = THEMES.get(theme, THEMES.get("Editorial", THEMES["Midnight"]))
    _register_fonts()
    target = Path(path)
    if target.suffix.lower() != ".pdf":
        target = target.with_suffix(".pdf")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        document = pdf_canvas.Canvas(
            str(temporary), pagesize=(PAGE_WIDTH, PAGE_HEIGHT), pageCompression=1, invariant=1
        )
        document.setTitle(str(plan.get("title", "Apresentação"))[:180])
        document.setAuthor("SlideForge")
        document.setSubject("Apresentação exportada pelo SlideForge")
        _draw_cover(document, plan, colors)
        for index, item in enumerate(plan.get("slides", []), 1):
            if isinstance(item, dict):
                _draw_content_slide(document, item, colors, index)
        _draw_sources(document, plan.get("sources", []), colors, len(plan.get("slides", [])) + 1)
        document.save()
        if not temporary.is_file() or temporary.stat().st_size < 1000:
            raise ValueError("O arquivo PDF gerado está vazio ou incompleto.")
        os.replace(temporary, target)
        return target
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise
