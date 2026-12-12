"""Run:  python scrape.py            -> builds data/scraped.txt from ul.edu.pk
        python scrape.py --find-api -> prints hidden data URLs used by Fee/Eligibility pages"""
import re, sys, time, requests
from collections import Counter
from urllib.parse import urljoin
from bs4 import BeautifulSoup

BASE = "https://ul.edu.pk"
H = {"User-Agent": "Mozilla/5.0 (UL-Chatbot scraper)"}
KEEP = ("/page/", "/faculty-detail/", "/department-detail/", "/program-detail/", "/academic-calendar", "/contact", "/story/")
SKIP = ("Tender", "challan", "login", "/careers")

def get(u):
    try:
        r = requests.get(u, headers=H, timeout=20); r.raise_for_status(); return r.text
    except Exception as e:
        print("  fail:", u, e); return ""

def links(html, cur):
    out = set()
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        u = urljoin(cur, a["href"]).split("#")[0].replace("https://www.ul.edu.pk", BASE)
        if u.startswith(BASE) and any(k in u for k in KEEP) and not any(s in u for s in SKIP):
            out.add(u)
    return out

def lines(html):
    s = BeautifulSoup(html, "html.parser")
    for t in s(["script", "style", "noscript", "svg"]): t.decompose()
    return [l.strip() for l in s.get_text("\n").split("\n") if len(l.strip()) > 2]

def find_api():
    pat = re.compile(r"""(?:url\s*:|fetch\(|\.get\(|\.post\(|action=)\s*['"`]([^'"`]+)['"`]""")
    for page in ("/page/Fee-Structure", "/page/Eligibility-Criteria", "/program_merit_list", "/page/Admission-Schedule"):
        html = get(BASE + page); found = set(pat.findall(html))
        for src in re.findall(r'<script[^>]+src="([^"]+)"', html):
            if "ul.edu.pk" in urljoin(BASE, src) or src.startswith("/"):
                found |= set(pat.findall(get(urljoin(BASE, src))))
        print("\n==", page); [print("  ", f) for f in sorted(found)]

def crawl():
    seen, todo, pages = set(), [BASE, BASE + "/contact", BASE + "/academic-calendar", BASE + "/page/public-notices"], {}
    stories = 0
    while todo and len(pages) < 220:
        u = todo.pop(0)
        if u in seen: continue
        seen.add(u)
        if "/story/" in u:
            stories += 1
            if stories > 10: continue
        html = get(u)
        if not html: continue
        pages[u] = lines(html); print("ok", u)
        todo += [l for l in links(html, u) if l not in seen]
        time.sleep(0.3)
    return pages

if __name__ == "__main__":
    if "--find-api" in sys.argv: find_api(); sys.exit()
    pages = crawl()
    freq = Counter(l for ls in pages.values() for l in set(ls))
    cut = max(3, int(len(pages) * 0.4))
    out = []
    for u, ls in pages.items():
        body = " ".join(l for l in ls if freq[l] < cut)
        slug = u.replace(BASE, "").strip("/").split("/")[-1].replace("-", " ")
        for i in range(0, len(body), 1200):
            out.append(f"[Page: {slug} | {u}] {body[i:i+1200]}")
    open("data/scraped.txt", "w", encoding="utf-8").write("\n\n".join(out))
    print(f"Done: {len(pages)} pages, {len(out)} chunks -> data/scraped.txt")
