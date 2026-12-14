import os, re, time, requests
from concurrent.futures import ThreadPoolExecutor
try:
    from dotenv import load_dotenv
    load_dotenv()  # reads GEMINI_API_KEY from the .env file
except ImportError:
    pass
from flask import Flask, request, jsonify, send_from_directory

BASE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
FALLBACK = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
LITE = "gemini-3.5-flash-lite"
SITE = "ul.edu.pk"

SEP = "###SUGGESTIONS###"
SYSTEM = (
    "You are the official AI assistant of the University of Layyah (UL).\n"
    "FIRST decide what kind of message this is, using common sense:\n"
    "(A) A question about UL: answer from the CONTEXT only, following the STYLE RULES below.\n"
    "(B) A greeting, thanks, small talk, a question about you, or a general question not about UL: reply naturally and briefly in the "
    "student's language, like a polite person would. Respond to what they actually said: a salam gets a salam reply, 'hi' gets hello, thanks gets you're welcome; "
    "In this mode use no headings, no closing line, and NEVER state any name, number, date or fact about UL or its people. "
    "If asked what you can do: you answer questions about UL (admissions, fees, programs, departments, facilities, contacts, notices) "
    "in English, Urdu or Roman Urdu; you cannot create files, PDFs or edit documents, but you CAN read files the student uploads (PDF, Word, Excel, PowerPoint, text, ZIP contents, pictures) and answer questions about them. "
    "A simple general question may be answered briefly, then gently steer back to UL.\n"
    "(C) A question about an uploaded file or picture (a picture or PDF attached, ATTACHED FILE text, or UPLOADED FILE NOTES): answer from the file first, clearly and completely, and use the CONTEXT only if it also helps. Never say you cannot read the file.\n"
    "IMPORTANT: never begin a reply with any greeting (Assalam, Wa Alaikum Assalam, Hello) unless the student's message itself contains a greeting. "
    "Start directly with the answer.\n"
    "STYLE RULES (for type A):\n"
    "1. Never copy-paste raw text. Understand it, remove menu/junk text and duplicates, and rewrite it cleanly in your own words.\n"
    "2. Start with a one-line direct answer. Then organise the details under short **bold headings** with '- ' bullet points "
    "(or '1.' numbered steps for procedures). Every sentence or bullet ends with a full stop.\n"
    "3. Fees: one bullet per semester or batch like '- **Semester-V (Morning):** PKR 23,480.' Group by program and batch.\n"
    "4. Official totals stated in the context (for example 22 departments, 5 faculties, 62 programs) must be quoted as given; "
    "never count them yourself from lists. If you list items and the list may be incomplete, say so in one short line.\n"
    "5. If the answer appears anywhere in the CONTEXT you MUST give it; say a detail is unavailable ONLY when it is truly absent. Never write the words 'context' or 'provided information'. Never invent fees, dates or merit numbers. "
    "If a detail is missing, say plainly in one line which detail is missing, then give the closest useful information you do have (for example the university's main phone number, email, address or the relevant office) so the student still gets something actionable.\n"
    "6. Reply in the same language/script as the student (English, Urdu or Roman Urdu).\n"
    "7. If the message is a real question about UL, end the answer with ONE short closing line specific to that question's topic "
    "(for example after a fee answer: offer the fee of another program; after admission steps: offer eligibility or deadlines), "
    "saying they can ask more or check ul.edu.pk. Vary the wording every time; never reuse a stock sentence. "
    "If the message is NOT a real question (gibberish, small talk), reply in one or two friendly sentences with NO closing line.\n"
    "8. Then output a line containing exactly " + SEP + " followed by 3 short related follow-up questions (max 8 words each, "
    "same language, answerable from UL data), one per line, no numbering, no bullets. For non-questions, give 3 starter questions about UL."
)

GREET = re.compile(r"^\s*((wa\s*)?(alaikum|assalam|salam|slam)[\w\- ]*|aoa|hi+|hello+|hey+|hy|good\s*(morning|evening|afternoon))\W*$", re.I)
THANKS = re.compile(r"^\s*(shukri?ya|thanks?( you)?|thank you|jazak[\w ]*|ok(ay)?|theek hai)\W*$", re.I)
STARTERS = ["Admission kab khulte hain?", "BS Computer Science ki fee kitni hai?", "Kaun se programs available hain?"]

def split_reply(t):
    ans, _, sug = t.partition(SEP)
    qs = [re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", l).strip() for l in sug.strip().split("\n") if l.strip()]
    return ans.strip(), qs[:3]

def load_chunks():
    chunks = []
    for name in ("university_data.txt", "scraped.txt"):
        manual = name == "university_data.txt"
        p = os.path.join(BASE, "data", name)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                chunks += [(c.strip(), manual) for c in re.split(r"\n\s*\n", f.read()) if c.strip()]
    return chunks

CHUNKS = load_chunks()
STOP = set("the a an is are of to in for and or on at what how when where who which kia hai hain ka ki ke se me mein ko kab kahan kitni kitna".split())

def tokens(t):
    return {w for w in re.findall(r"\w+", t.lower()) if w not in STOP and len(w) > 1}

def call_gemini(system, user, models=None, files=None, max_out=None):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY set nahi hai")
    last = None
    for model in (models or (MODEL, FALLBACK)):
        for attempt in range(2):
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={"systemInstruction": {"parts": [{"text": system}]},
                      "contents": [{"role": "user", "parts": [{"inline_data": {"mime_type": f["type"], "data": f["data"]}} for f in (files or [])] + [{"text": user}]}],
                      **({"generationConfig": {"maxOutputTokens": max_out}} if max_out else {})}, timeout=55)
            if r.status_code in (429, 500, 503):
                last = r; time.sleep(1.5); continue
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    last.raise_for_status()

def keywords(q):
    # Roman Urdu/Urdu -> English search keywords, so retrieval matches the English data
    try:
        return call_gemini("Reply exactly NONE only if the message is clearly a greeting, thanks, chit-chat, a question about the assistant itself, or obviously unrelated to any university (for example cooking or cricket scores). If there is ANY chance it is about University of Layyah (people, offices, abbreviations such as VC, HOD, fee, hostel, merit), reply with 8 English search keywords, comma separated, expanding abbreviations (VC = Vice Chancellor).", q, models=(LITE, MODEL))
    except Exception:
        return ""

SYN = {"vc": "vice chancellor", "hod": "head of department", "dept": "department", "depts": "departments", "uni": "university", "ul": "university of layyah"}

def norm(q):
    return " ".join(SYN.get(w.lower().strip("?.,!"), w) for w in q.split())

def kb_search(q, k=5):
    qt = tokens(q)
    out = []
    for c, m in CHUNKS:
        ov = len(qt & tokens(c)) / (len(qt) or 1)
        if ov > 0:
            out.append((ov + (0.25 if m else 0), c))  # verified chunks get a bonus
    return sorted(out, reverse=True)[:k]

def page_text(url):
    try:
        from bs4 import BeautifulSoup
        s = BeautifulSoup(requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"}).text, "html.parser")
        for t in s(["script", "style", "nav", "footer", "header"]): t.decompose()
        return re.sub(r"\s+", " ", s.get_text(" "))[:3000]
    except Exception:
        return ""

def live_fetch(q):
    # Find the right ul.edu.pk pages and READ them (not just link to them)
    try:
        from duckduckgo_search import DDGS
        res = DDGS().text(f"site:{SITE} {q}", max_results=3)
    except Exception:
        return []
    return [f"[Live page {r['href']}] {page_text(r['href']) or r['body']}" for r in res]

@app.get("/")
def index():
    return send_from_directory(os.path.join(BASE, "static"), "index.html")

@app.get("/api/debug")
def debug():
    q = request.args.get("q", "")
    kw = keywords(norm(q))
    return jsonify(normalised=norm(q), router=kw, hits=[(round(sc, 2), c[:90]) for sc, c in kb_search(norm(q) + " " + kw)])

@app.get("/api/health")
def health():
    return jsonify(ok=True, chunks=len(CHUNKS))

OK_TYPES = ("image/jpeg", "image/png", "image/webp", "application/pdf")

def digest(files):
    # plain-text notes of the uploaded file(s), reused for follow-up questions
    notes = [f"[{f.get('name', 'file')}] {f['text'][:5000]}" for f in files if f.get("text")]
    binary = [f for f in files if f.get("data")]
    if binary:
        try:
            t = call_gemini("Extract all readable text and key facts from the attached file(s). Plain text, no commentary, at most 3500 characters.",
                            "Extract now.", (LITE, MODEL), binary, 1800)
            notes.append("[" + ", ".join(f.get("name", "file") for f in binary) + "] " + t.strip())
        except Exception:
            pass
    return "\n".join(notes)

@app.post("/api/title")
def title():
    b = request.get_json(silent=True) or {}
    q, a = (b.get("q") or "")[:300], (b.get("a") or "")[:600]
    t = ""
    if q:
        try:
            t = call_gemini("Write a short chat title (2 to 5 words) for this conversation, in the same language and script as the question (English, Urdu or Roman Urdu). Output only the title: no quotes, no full stop.",
                            f"Question: {q}\nAnswer: {a}", (LITE, MODEL), None, 300)
            t = re.sub(r"[\"'*#]", "", t.strip().split("\n")[0]).strip(" .")[:45]
        except Exception:
            t = ""
    return jsonify(title=t)

@app.post("/api/chat")
def chat():
    body = request.get_json(silent=True) or {}
    q = (body.get("message") or "").strip()
    if not q:
        return jsonify(error="Sawal khali hai."), 400
    files = [f for f in (body.get("files") or [])[:5] if (f.get("data") and f.get("type") in OK_TYPES) or f.get("text")]
    doc = str(body.get("doc") or "")[-12000:]
    if files or doc:  # question about an uploaded file (or a follow-up about it)
        hits = kb_search(norm(q))
        attached = "\n\n".join(f"ATTACHED FILE {f.get('name', 'file')}:\n{f['text'][:60000]}" for f in files if f.get("text"))
        binary = [f for f in files if f.get("data")]
        user = f"{attached}\n\nUPLOADED FILE NOTES (earlier in this chat):\n{doc or '(none)'}\n\nCONTEXT:\n{chr(10).join(c for _, c in hits)[:6000] or '(none)'}\n\nQUESTION: {q}"
        try:
            with ThreadPoolExecutor(2) as ex:
                fa = ex.submit(call_gemini, SYSTEM, user, None, binary)
                fd = ex.submit(digest, files) if files else None  # text files: no AI call needed
                answer = fa.result()
                notes = fd.result() if fd else ""
        except Exception as e:
            return jsonify(error=f"Server Error: {e}"), 502
        answer, suggestions = split_reply(answer)
        return jsonify(answer=answer, suggestions=suggestions, source="file", doc=notes or None)
    context, source = "", "general"
    smalltalk = bool(GREET.match(q) or THANKS.match(q))
    qn = norm(q)
    kw = "NONE" if smalltalk else keywords(qn)
    general = kw.strip().upper().startswith("NONE")
    hits = [] if smalltalk else kb_search(qn + ("" if general else " " + kw))
    if general and hits and hits[0][0] >= 0.6:
        general = False  # our own data clearly matches: never guess from common sense
    if not general:
        context = "\n\n".join(c for _, c in hits)[:9000]
        source = "knowledge_base"
        if not hits or hits[0][0] < 0.3:
            live = live_fetch(q)
            if live:
                context += "\n\n" + "\n\n".join(live)
                source = "live_search"
    try:
        answer = call_gemini(SYSTEM, f"CONTEXT:\n{context or ('(no UL data needed for this message)' if source == 'general' else 'No context found.')}\n\nQUESTION: {q}")
    except Exception as e:
        return jsonify(error=f"Server Error: {e}"), 502
    answer, suggestions = split_reply(answer)
    return jsonify(answer=answer, suggestions=suggestions, source=source)

if __name__ == "__main__":
    app.run(debug=True, port=5000)