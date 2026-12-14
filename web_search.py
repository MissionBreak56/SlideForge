"""Pesquisa web geral e extração limitada de trechos para contexto."""
from html import unescape
from html.parser import HTMLParser
from urllib.parse import quote, urlparse, parse_qs, urljoin
from urllib.request import Request, HTTPRedirectHandler, build_opener
import ipaddress
import json
import re
import socket

from version import __version__

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36 SlideForge/" + __version__

def _plain(value):
    value = unescape(re.sub(r"<[^>]+>", " ", value or ""))
    return re.sub(r"\s+", " ", value).strip()

def is_public_url(url):
    """True apenas para URLs http(s) cujo host resolve somente para endereços públicos."""
    try:
        parsed = urlparse(str(url))
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        infos = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
        if not infos:
            return False
        for info in infos:
            address = ipaddress.ip_address(info[4][0].split("%")[0])
            if (address.is_private or address.is_loopback or address.is_link_local
                    or address.is_reserved or address.is_multicast or address.is_unspecified):
                return False
        return True
    except Exception:
        return False


class _SafeRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_public_url(newurl):
            raise ValueError("redirecionamento para endereço não público bloqueado")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url, limit=2_000_000, timeout=22, allow_private=False):
    if not allow_private and not is_public_url(url):
        raise ValueError("URL bloqueada: somente endereços públicos http(s) são permitidos")
    req = Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json,*/*"})
    opener = build_opener() if allow_private else build_opener(_SafeRedirects())
    with opener.open(req, timeout=timeout) as response:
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

def _search_duckduckgo(query, max_results):
    html = _get("https://html.duckduckgo.com/html/?q=" + quote(query), 2_000_000, 18)
    parser = _DDGParser()
    parser.feed(html.decode("utf-8", "replace"))
    results = []
    seen = set()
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
    return results


def _search_searxng(base_url, query, max_results):
    """Consulta uma instância SearXNG (JSON) configurada pelo usuário; pode ser local/privada."""
    base = str(base_url).strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise ValueError("URL do SearXNG inválida")
    payload = _get(
        base + "/search?format=json&q=" + quote(query), 1_500_000, 18, allow_private=True
    )
    data = json.loads(payload.decode("utf-8", "replace"))
    results = []
    seen = set()
    for item in data.get("results", []):
        url = str(item.get("url", "")).strip()
        title = _plain(item.get("title", ""))
        if not title or not url.startswith(("https://", "http://")):
            continue
        key = url.split("#")[0]
        if key in seen:
            continue
        seen.add(key)
        results.append({
            "title": title[:240], "url": url[:1000],
            "snippet": _plain(item.get("content", ""))[:1400],
            "domain": urlparse(url).netloc.replace("www.", "") or "Web",
            "kind": "Página web",
        })
        if len(results) >= max_results:
            break
    return results


def search_web(query, max_results=8, progress=None, searxng_url=None):
    """Search for sources, but never make optional web research block slide generation."""
    query = (query or "").strip()
    max_results = max(1, min(20, int(max_results or 8)))
    if not query:
        return []
    if progress:
        progress("Pesquisando páginas e referências na web...")

    # Long prompts can be too specific for public search engines. Retry once with
    # a compact query before declaring the research provider temporarily unavailable.
    candidates = [query]
    compact = " ".join(re.findall(r"[\wÀ-ÿ'-]+", query)[:9]).strip()
    if compact and compact.casefold() != query.casefold():
        candidates.append(compact)

    results = []
    search_errors = []
    for candidate in candidates:
        try:
            results.extend(_wikipedia(candidate, max_results=min(2, max_results)))
        except Exception as exc:
            search_errors.append(type(exc).__name__)
        if searxng_url:
            try:
                results.extend(_search_searxng(searxng_url, candidate, max_results))
            except Exception as exc:
                search_errors.append(type(exc).__name__)
        if not results or not searxng_url:
            try:
                results.extend(_search_duckduckgo(candidate, max_results))
            except Exception as exc:
                search_errors.append(type(exc).__name__)

        unique = []
        seen = set()
        for source in results:
            url = str(source.get("url", "")).split("#")[0]
            if url and url not in seen:
                seen.add(url)
                unique.append(source)
        results = unique[:max_results]
        if results:
            break

    if not results:
        if progress:
            progress(
                "Pesquisa web indisponível ou sem resultados; continuando a geração sem fontes externas."
            )
        return []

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
