"""Funções utilitárias de texto."""
import re

_ABBREVIATIONS = re.compile(
    r"\b(dr|dra|sr|sra|srs|prof|profa|ex|art|arts|fig|vol|cap|pág|págs|ed|obs|tel|aprox|etc|cia|ltda)\.(?=\s+[a-zà-ÿ0-9(\[])",
    re.I,
)


def word_count(value):
    return len(re.findall(r"\b[\wÀ-ÿ'-]+\b", str(value)))


def sentence_count(value):
    """Conta frases com pelo menos duas palavras.

    Não separa decimais (3.5), abreviações comuns (Dr. Silva, ex. isso) nem reticências
    em excesso; quebras de linha também encerram uma frase.
    """
    text = str(value or "")
    text = re.sub(r"(?<=\d)\.(?=\d)", "", text)
    text = _ABBREVIATIONS.sub(lambda m: m.group(1), text)
    pieces = re.split(r"[.!?…]+|\n+", text)
    return len([piece for piece in pieces if word_count(piece) >= 2])
