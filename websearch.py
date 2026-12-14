"""Keyless web access: DuckDuckGo HTML search + page/arXiv-abstract scraping. Used (1) for general questions that need current facts and
(2) as a paper-search fallback when arXiv/OpenAlex are slow or out of quota. Fetching is limited to public http(s) hosts."""
import re, json, os, time, hashlib, socket, ipaddress, urllib.parse, threading
import httpx
from bs4 import BeautifulSoup
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache"); os.makedirs(CACHE, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15", "Accept-Language": "en-US,en;q=0.9"}
_down = [0.0]; _last = [0.0]; _lk = threading.Lock()

def _cached(key, ttl, fn):
    p = os.path.join(CACHE, "web_" + hashlib.md5(key.encode()).hexdigest())
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < ttl: return json.load(open(p))
    v = fn(); json.dump(v, open(p, "w")); return v

def ddg(q, n=8):
    """Returns [{title, url, snippet}]. Raises on block/timeouts (callers treat that as 'no web results')."""
    if time.time() < _down[0]: raise RuntimeError("web search paused after a block")
    def go():
        with _lk:
            time.sleep(max(0, 1.0 - (time.time() - _last[0]))); _last[0] = time.time()
        r = httpx.post("https://html.duckduckgo.com/html/", data={"q": q}, headers=UA, timeout=8, follow_redirects=True)
        if r.status_code in (202, 403, 429) or "anomaly" in r.text[:3000].lower():
            _down[0] = time.time() + 300; raise RuntimeError("search engine asked for a challenge")
        r.raise_for_status(); out = []
        for el in BeautifulSoup(r.text, "lxml").select(".result"):
            a = el.select_one("a.result__a"); sn = el.select_one(".result__snippet")
            if not a: continue
            href = a.get("href", ""); m = re.search(r"uddg=([^&]+)", href)
            url = urllib.parse.unquote(m.group(1)) if m else href
            if url.startswith("http") and "duckduckgo.com/y.js" not in url: out.append(dict(title=a.get_text(" ", strip=True), url=url, snippet=sn.get_text(" ", strip=True) if sn else ""))
        return out
    return _cached("ddg:" + q, 3600, go)[:n]

def _public(url):
    try:
        u = urllib.parse.urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname: return False
        return all(not (ipaddress.ip_address(i[4][0]).is_private or ipaddress.ip_address(i[4][0]).is_loopback or ipaddress.ip_address(i[4][0]).is_link_local) for i in socket.getaddrinfo(u.hostname, None))
    except Exception: return False

def page_text(url, max_chars=2500):
    if not _public(url): return ""
    def go():
        r = httpx.get(url, headers=UA, timeout=8, follow_redirects=True)
        if "text/html" not in r.headers.get("content-type", ""): return ""
        s = BeautifulSoup(r.text[:600000], "lxml")
        for t in s(["script", "style", "nav", "footer", "header", "aside", "form"]): t.decompose()
        main = s.find("article") or s.find("main") or s.body or s
        return re.sub(r"\s+", " ", main.get_text(" ", strip=True))
    try: return _cached("page:" + url, 6 * 3600, go)[:max_chars]
    except Exception: return ""

def arxiv_abs(aid):
    """Scrape an arXiv abstract page (the website stays up when the API times out)."""
    def go():
        r = httpx.get(f"https://arxiv.org/abs/{aid}", headers=UA, timeout=8, follow_redirects=True); r.raise_for_status()
        s = BeautifulSoup(r.text, "lxml"); meta = lambda n: [m.get("content", "") for m in s.find_all("meta", attrs={"name": n})]
        ab = s.select_one("blockquote.abstract"); title = (meta("citation_title") or [""])[0]
        abstract = re.sub(r"^\s*Abstract:\s*", "", re.sub(r"\s+", " ", ab.get_text(" ", strip=True))) if ab else ""
        d = (meta("citation_date") or meta("citation_online_date") or ["0000"])[0]
        return dict(source="arxiv", id=aid, title=re.sub(r"\s+", " ", title).strip(), authors=[re.sub(r"(.*), (.*)", r"\2 \1", a) for a in meta("citation_author")][:6], year=int(d[:4]) if d[:4].isdigit() else 0,
                    abstract=abstract, url=f"https://arxiv.org/abs/{aid}", venue="arXiv", citations=None)
    return _cached("abs:" + aid, 30 * 86400, go)

_ARX = re.compile(r"arxiv\.org/(?:abs|pdf)/([a-z\-]+/\d{7}|\d{4}\.\d{4,5})", re.I)
def search_web_papers(q, n=6):
    from concurrent.futures import ThreadPoolExecutor
    hits = ddg(q + " site:arxiv.org", 12); ids = []
    for h in hits:
        m = _ARX.search(h["url"])
        if m and m.group(1) not in ids: ids.append(m.group(1))
    out = []
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(lambda i: _safe(arxiv_abs, i), ids[:n]):
            if r and r["title"]: out.append(r)
    return out
def _safe(f, *a):
    try: return f(*a)
    except Exception: return None

def research_web(q, n=5, read=2):
    """For general questions: top results, plus the first `read` pages' text, as grounding context with numbered sources."""
    res = ddg(q, n); texts = {}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        for h, t in zip(res[:read], ex.map(lambda h: page_text(h["url"], 1800), res[:read])): texts[h["url"]] = t
    return [dict(n=i + 1, **h, text=texts.get(h["url"], "")) for i, h in enumerate(res)]
