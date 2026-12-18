from pptx_export import fit_text, MIN_BODY_PT, MIN_HEADING_PT, MIN_TITLE_PT

assert MIN_BODY_PT == 18
assert MIN_HEADING_PT >= MIN_BODY_PT
assert MIN_TITLE_PT >= 30

# A compact box must never silently reduce body text below the legibility floor.
text, size = fit_text("Texto acad?mico de exemplo para validar a legibilidade.", 5.0, 1.0, 22, MIN_BODY_PT)
assert size >= MIN_BODY_PT, size

# Large blocks should preserve the requested readable size.
text, size = fit_text("Texto curto e objetivo.", 10.0, 2.0, 22, MIN_BODY_PT)
assert size == 22, size
