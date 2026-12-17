"""Temas visuais do PowerPoint e regras de profundidade."""

THEMES = {
    "Midnight": {
        "bg": "F4F6FA", "ink": "172238", "accent": "6C63FF", "secondary": "21A6A1",
        "card": "FFFFFF", "muted": "748094", "line": "E1E6EF", "cover": "111A2E",
        "cover_soft": "263653"
    },
    "Editorial": {
        "bg": "F4F1EC", "ink": "1A1413", "accent": "352C2B", "secondary": "B98762",
        "card": "FFFFFF", "muted": "766D69", "line": "E3DAD4", "cover": "352C2B",
        "cover_soft": "5A4540"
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
    # Calibrated for the integrated 7B model: concise topics are paired with
    # progressively richer explanatory text displayed directly on each slide.
    "Equilibrado": {
        "bullets": 3, "min": 3, "max": 26, "target": "8 a 16 palavras",
        "notes": "pelo menos 8 palavras em 1 frase completa",
        "notes_min_words": 8, "notes_min_sentences": 1,
        "block_min": 12, "block_max": 26, "lead_min": 12,
    },
    "Detalhado": {
        "bullets": 4, "min": 4, "max": 36, "target": "10 a 20 palavras",
        "notes": "pelo menos 18 palavras em 2 frases completas",
        "notes_min_words": 18, "notes_min_sentences": 2,
        "block_min": 16, "block_max": 34, "lead_min": 14,
    },
    "Aprofundado": {
        "bullets": 4, "min": 5, "max": 44, "target": "12 a 24 palavras",
        "notes": "pelo menos 30 palavras em 3 frases completas",
        "notes_min_words": 30, "notes_min_sentences": 3,
        "block_min": 20, "block_max": 42, "lead_min": 18,
    },
}
