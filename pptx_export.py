"""Exportação de apresentações para PowerPoint (.pptx)."""
from pathlib import Path

from themes import THEMES
from textutils import word_count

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
