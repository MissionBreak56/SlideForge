from urllib.error import URLError
import web_search

original_wikipedia = web_search._wikipedia
original_get = web_search._get
progress = []

try:
    web_search._wikipedia = lambda query, max_results=2: []

    def offline_get(*args, **kwargs):
        raise URLError("offline test")

    web_search._get = offline_get
    results = web_search.search_web(
        "tema sem resultados em provedor offline",
        max_results=8,
        progress=progress.append,
    )
    assert results == [], results
    assert any("continuando a geração" in item for item in progress), progress
    print("WEB_RESEARCH_SOFT_FAILURE_OK")
finally:
    web_search._wikipedia = original_wikipedia
    web_search._get = original_get
