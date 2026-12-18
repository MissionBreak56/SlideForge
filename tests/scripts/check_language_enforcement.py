"""Regression checks for mandatory Brazilian Portuguese output."""
import generation

assert "portugu\u00eas do Brasil (pt-BR)" in generation.LANGUAGE_INSTRUCTION
assert generation._looks_english("The benefits of renewable energy are clear.")
assert generation._looks_english("Key findings")
assert not generation._looks_english("A preven\u00e7\u00e3o contribui para a sa\u00fade das crian\u00e7as.")
assert not generation._looks_english("Acompanhamento regular")

outline = {
    "title": "The future of energy",
    "subtitle": "Key trends and challenges",
    "slides": [{
        "title": "Energy transition",
        "section": "Key benefits",
        "focus": "How the transition changes everyday life",
        "layout": "text_focus",
    }],
}
outline_errors = generation.validate_outline(outline, 1)
assert any("Apresenta\u00e7\u00e3o" in error and "ingl\u00eas" in error for error in outline_errors), outline_errors
assert any("Slide 1" in error and "ingl\u00eas" in error for error in outline_errors), outline_errors

expected = [{"title": "Transi\u00e7\u00e3o energ\u00e9tica", "focus": "mudan\u00e7as no sistema", "layout": "text_focus"}]
english_text = (
    "This section explains the main changes in the energy system and shows how these "
    "developments affect households, companies, public services and long term planning."
)
english_lead = (
    "The energy transition changes how electricity is produced, distributed and consumed. "
    "It also creates new challenges for infrastructure, investment and public policy."
)
english_takeaway = (
    "The transition depends on coordinated decisions. It requires reliable information "
    "and long term planning to produce lasting benefits for society."
)
slide = {
    "slides": [{
        "title": "Transi\u00e7\u00e3o energ\u00e9tica",
        "section": "Key benefits",
        "layout": "text_focus",
        "lead": english_lead,
        "blocks": [
            {"heading": "Key factors", "text": english_text},
            {"heading": "Main challenges", "text": english_text + " Additional measures are required."},
            {"heading": "Public policy", "text": english_text + " These changes require careful evaluation."},
            {"heading": "Long term effects", "text": english_text + " The results depend on local conditions."},
        ],
        "takeaway": english_takeaway,
    }]
}
errors = generation.validate_slide_batch(slide, expected, "Detalhado")
assert any("ingl\u00eas" in error for error in errors), errors

# Natural pt-BR text should pass the language gate.
portuguese = {
    "slides": [{
        "title": "Transi\u00e7\u00e3o energ\u00e9tica",
        "section": "Contexto",
        "layout": "text_focus",
        "lead": "A transi\u00e7\u00e3o energ\u00e9tica transforma a forma como a eletricidade \u00e9 produzida e distribu\u00edda. "
                "Esse processo exige planejamento e investimentos ao longo do tempo.",
        "blocks": [
            {"heading": "Mudan\u00e7as principais", "text": "A produ\u00e7\u00e3o de energia depende de diferentes fontes e tecnologias. "
             "Cada alternativa apresenta caracter\u00edsticas pr\u00f3prias e exige avalia\u00e7\u00e3o cuidadosa."},
            {"heading": "Novas demandas", "text": "A infraestrutura precisa acompanhar o crescimento do consumo. "
             "O planejamento reduz falhas e melhora a qualidade do fornecimento."},
            {"heading": "Impactos sociais", "text": "As decis\u00f5es do setor afetam fam\u00edlias, empresas e servi\u00e7os p\u00fablicos. "
             "O acesso confi\u00e1vel \u00e0 energia contribui para o desenvolvimento."},
            {"heading": "Planejamento", "text": "As pol\u00edticas p\u00fablicas orientam investimentos e prioridades. "
             "A an\u00e1lise de resultados permite corrigir problemas e aperfei\u00e7oar a\u00e7\u00f5es."},
        ],
        "takeaway": "A transi\u00e7\u00e3o depende de decis\u00f5es coordenadas. "
                    "O planejamento consistente favorece resultados duradouros para toda a sociedade brasileira, em diferentes regi\u00f5es do pa\u00eds.",
    }]
}
assert generation.validate_slide_batch(portuguese, expected, "Detalhado") == []
print("LANGUAGE_ENFORCEMENT_OK")
