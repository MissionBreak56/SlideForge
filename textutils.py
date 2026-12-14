"""Funções utilitárias de texto."""
import re


def word_count(value):
    return len(re.findall(r"\b[\wÀ-ÿ'-]+\b", str(value)))

def sentence_count(value):
    return len([x for x in re.split(r"[.!?]+", str(value)) if x.strip()])
