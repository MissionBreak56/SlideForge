"""Pesquisa web geral e extração limitada de trechos para contexto."""
from html import unescape
from html.parser import HTMLParser
from urllib.parse import quote, urlparse, parse_qs, urljoin
from urllib.request import Request, urlopen
import json
import re

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36 SlideForge/2.1"

def _plain(value):
    value = unescape(re.sub(r"<[^>]+>", " ", value or ""))
    return re.sub(r"\s+", " ", value).strip()

def _get(url, limit=2_000_000, timeout=22):
    req = Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json,*/*"})
    with urlopen(req, timeout=timeout) as response:
        return response.read(limit)

class _DDGParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self.current = None
        self.mode = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if tag == "a" and "result__a" in classes:
            self.current = {"title": "", "url": attrs.get("href", ""), "snippet": ""}
            self.mode = "title"
        elif tag in ("a", "div", "td", "span") and "result__snippet" in classes:
            if self.items:
                self.mode = "snippet"

    def handle_data(self, data):
        if self.mode == "title" and self.current is not None:
            self.current["title"] += data
        elif self.mode == "snippet" and self.items:
            self.items[-1]["snippet"] += data

    def handle_endtag(self, tag):
        if self.current is not None and tag == "a" and self.mode == "title":
            href = self.current["url"]
            if href.startswith("//duckduckgo.com/l/") or href.startswith("/l/?"):
                query = parse_qs(urlparse(href).query)
                href = query.get("uddg", [href])[0]
            elif href.startswith("/"):
                href = urljoin("https://duckduckgo.com", href)
            self.current["url"] = href
            self.items.append(self.current)
            self.current = None
            self.mode = None
        elif tag in ("a", "div", "td", "span") and self.mode == "snippet":
            self.mode = None

class _ReadablePageParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form"}
    BLOCKS = {"p", "li", "h1", "h2", "h3", "blockquote"}
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.active = False
        self.parts = []
        self.blocks = []
    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.hidden += 1
        elif tag in self.BLOCKS and not self.hidden:
            self.active = True
            self.parts = []
    def handle_data(self, data):
        if self.active and not self.hidden:
            self.parts.append(data)
    def handle_endtag(self, tag):
        if tag in self.SKIP and self.hidden:
            self.hidden -= 1
        elif tag in self.BLOCKS and self.active:
            value = re.sub(r"\s+", " ", " ".join(self.parts)).strip()
            if len(value) > 45:
                self.blocks.append(value)
            self.active = False
            self.parts = []

def _page_excerpt(url, limit=3200):
    try:
        payload = _get(url, 1_200_000, 10)
        parser = _ReadablePageParser()
        parser.feed(payload.decode("utf-8", "replace"))
        # Ignore duplicated navigation fragments; retain the most useful explanatory paragraphs.
        text = "\n".join(parser.blocks[:18])
        return text[:limit]
    except Exception:
        return ""

def _wikipedia(query, max_results=2):
    results = []
    try:
        search_url = (
            "https://pt.wikipedia.org/w/api.php?action=query&list=search&srsearch="
            + quote(query) + "&srlimit=" + str(max_results)
            + "&format=json&utf8=1"
        )
        data = json.loads(_get(search_url, 500_000, 12).decode("utf-8", "replace"))
        pages = data.get("query", {}).get("search", [])
        for page in pages[:max_results]:
            title = page.get("title", "")
            pageid = page.get("pageid")
            if not title or not pageid:
                continue
            extract_url = (
                "https://pt.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1"
                "&exchars=2800&pageids=" + str(pageid) + "&format=json&utf8=1"
            )
            try:
                detail = json.loads(_get(extract_url, 500_000, 12).decode("utf-8", "replace"))
                page_data = detail.get("query", {}).get("pages", {}).get(str(pageid), {})
                snippet = _plain(page_data.get("extract", ""))[:2800]
            except Exception:
                snippet = _plain(page.get("snippet", ""))[:1000]
            url = "https://pt.wikipedia.org/wiki/" + quote(title.replace(" ", "_"))
            results.append({
                "title": title, "url": url, "snippet": snippet,
                "domain": "Wikipédia (pt)", "kind": "Enciclopédia"
            })
    except Exception:
        pass
    return results

def search_web(query, max_results=8, progress=None):
    query = (query or "").strip()
    if not query:
        return []
    if progress:
        progress("Pesquisando páginas e referências na web...")
    results = _wikipedia(query, max_results=2)
    try:
        html = _get("https://html.duckduckgo.com/html/?q=" + quote(query), 2_000_000, 18)
        parser = _DDGParser()
        parser.feed(html.decode("utf-8", "replace"))
        seen = {r["url"].split("#")[0] for r in results}
        for item in parser.items:
            title = _plain(item.get("title", ""))
            url = (item.get("url", "") or "").strip()
            snippet = _plain(item.get("snippet", ""))
            if not title or not url.startswith(("https://", "http://")):
                continue
            if "duckduckgo.com" in urlparse(url).netloc:
                continue
            key = url.split("#")[0]
            if key in seen:
                continue
            seen.add(key)
            results.append({
                "title": title[:240], "url": url[:1000],
                "snippet": snippet[:1400],
                "domain": urlparse(url).netloc.replace("www.", "") or "Web",
                "kind": "Página web"
            })
            if len(results) >= max_results:
                break
    except Exception:
        pass
    if not results:
        raise RuntimeError("A pesquisa não retornou páginas. Verifique a conexão ou reformule o tema.")

    # Extract real page paragraphs from up to three results; failures leave the search snippet intact.
    if progress:
        progress("Lendo trechos das páginas encontradas...")
    fetched = 0
    for source in results:
        if fetched >= 3:
            break
        host = urlparse(source["url"]).netloc.lower()
        if "wikipedia.org" in host and len(source.get("snippet", "")) > 900:
            continue
        excerpt = _page_excerpt(source["url"])
        if excerpt:
            source["snippet"] = excerpt
            source["kind"] = "Trecho da página"
            fetched += 1
    return results[:max_results]