"""Class materials (the 'docs' section): ingest -> one passage per slide/page -> BM25 keyword retrieval -> citations.
No model is involved here, so every citation can be checked mechanically: the passage exists, and a quoted excerpt is a real substring of it.
Slide decks export animation builds as repeated pages that share one 'N / M' footer; builds are merged by keeping the fullest one."""
import math
import re
import sqlite3
import time
from collections import Counter

FOOT = re.compile(r"(\d+)\s*/\s*(\d+)\s*$")
STOP = set("""a an the and or of to in on for with is are was were be been it its this that these those as at by from into
not no do does did can could should would will you your we our they their then than so if but about which what when where how
why each one two also may must use used using""".split())


def tokens(text):
    out = []
    for t in re.findall(r"[a-z0-9]+", text.lower()):
        if t in STOP or (len(t) < 2 and not t.isdigit()):
            continue
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        out.append(t)
    return out


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def verify_quote(passage_text, quote):
    """True if `quote` really appears in the passage (ignoring case, spacing and punctuation)."""
    q = _norm(quote)
    return bool(q) and q in _norm(passage_text)


def extract_pages(data, name):
    """bytes -> [(pdf_page_number, text)]. PDF via PyMuPDF (keeps word spaces); .txt/.md split into ~1200-char chunks."""
    low = name.lower()
    if low.endswith(".pdf"):
        try:
            import fitz  # PyMuPDF
        except ImportError as e:
            raise RuntimeError("Reading PDFs needs PyMuPDF. In your terminal (venv active) run: pip install pymupdf") from e
        try:
            doc = fitz.open(stream=data, filetype="pdf")
            return [(i + 1, p.get_text()) for i, p in enumerate(doc)]
        except Exception as e:  # corrupt, encrypted or not really a PDF
            raise RuntimeError(f"Could not read {name}: the file looks corrupt, encrypted or is not a PDF.") from e
    text = data.decode("utf-8", errors="replace")
    chunks, cur = [], ""
    for para in re.split(r"\n\s*\n", text):
        if cur and len(cur) + len(para) > 1200:
            chunks.append(cur)
            cur = ""
        cur += ("\n\n" if cur else "") + para
    if cur.strip():
        chunks.append(cur)
    return [(i + 1, c) for i, c in enumerate(chunks)]


def build_passages(pages):
    """Group animation builds by slide number (footer 'N / M'), keep the fullest build; pages without a footer stay as pages."""
    best, order = {}, []
    for pdf_page, raw in pages:
        text = re.sub(r"[ \t]+", " ", raw or "").strip()
        if len(text) < 15:
            continue
        m = FOOT.search(text[-30:])
        slide = int(m.group(1)) if m else None
        if m:
            text = FOOT.sub("", text).strip()
        key = ("s", slide) if slide is not None else ("p", pdf_page)
        if key not in best:
            order.append(key)
        if key not in best or len(text) >= len(best[key][1]):
            best[key] = (pdf_page, text, slide)
    out = []
    for key in order:
        pdf_page, text, slide = best[key]
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        out.append({"label": f"slide {slide}" if slide is not None else f"p. {pdf_page}", "pdf_page": pdf_page,
                    "title": lines[0][:100] if lines else "", "text": re.sub(r"\s*\n\s*", "\n", text)[:3000]})
    return out


def excerpt(text, query, width=300):
    """The line window of the passage that best overlaps the query (a verbatim slice, so it passes verify_quote)."""
    qt = set(tokens(query))
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return text[:width]
    scores = [len(qt & set(tokens(ln))) for ln in lines]
    i = max(range(len(lines)), key=lambda j: scores[j])
    seg = lines[i]
    j = i + 1
    while j < len(lines) and len(seg) + len(lines[j]) + 1 <= width:
        seg += "\n" + lines[j]
        j += 1
    return seg[:width]


class DocStore:
    def __init__(self, path="studybudd.db"):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY, course TEXT, name TEXT, added REAL, UNIQUE(course, name));
        CREATE TABLE IF NOT EXISTS passages(id INTEGER PRIMARY KEY, doc_id INTEGER, course TEXT, doc TEXT, label TEXT,
                                           pdf_page INTEGER, title TEXT, text TEXT);""")

    def add_document(self, course, name, data):
        self.delete_document(course, name)
        passages = build_passages(extract_pages(data, name))
        cur = self.db.execute("INSERT INTO docs(course, name, added) VALUES (?,?,?)", (course, name, time.time()))
        for p in passages:
            self.db.execute("INSERT INTO passages(doc_id, course, doc, label, pdf_page, title, text) VALUES (?,?,?,?,?,?,?)",
                            (cur.lastrowid, course, name, p["label"], p["pdf_page"], p["title"], p["text"]))
        self.db.commit()
        return len(passages)

    def delete_document(self, course, name):
        row = self.db.execute("SELECT id FROM docs WHERE course=? AND name=?", (course, name)).fetchone()
        if row:
            self.db.execute("DELETE FROM passages WHERE doc_id=?", (row[0],))
            self.db.execute("DELETE FROM docs WHERE id=?", (row[0],))
            self.db.commit()

    def list_documents(self, course=None):
        q = "SELECT d.course, d.name, COUNT(p.id) FROM docs d LEFT JOIN passages p ON p.doc_id=d.id"
        args = ()
        if course:
            q += " WHERE d.course=?"
            args = (course,)
        return [{"course": c, "name": n, "passages": k} for c, n, k in self.db.execute(q + " GROUP BY d.id ORDER BY d.name", args)]

    def courses(self):
        return [r[0] for r in self.db.execute("SELECT DISTINCT course FROM docs ORDER BY course")]

    def search(self, query, course=None, k=3, min_score=0.01, min_cov=0.75):
        q = "SELECT id, doc, label, pdf_page, title, text FROM passages"
        args = ()
        if course:
            q += " WHERE course=?"
            args = (course,)
        rows = self.db.execute(q, args).fetchall()
        if not rows:
            return []
        docs = [(r, tokens(r[4]) * 2 + tokens(r[5])) for r in rows]  # title counts double
        N = len(docs)
        avg = sum(len(t) for _, t in docs) / N or 1
        df = Counter(t for _, toks in docs for t in set(toks))
        qt = tokens(query)
        qset = set(qt)
        scored = []
        for r, toks in docs:
            tf, dl, s = Counter(toks), len(toks), 0.0
            if not qset or len(qset & tf.keys()) / len(qset) < min_cov:
                continue  # off-topic: most of the query's terms are absent. Better nothing than a wrong slide
            for t in set(qt):
                if t in tf:
                    idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
                    s += idf * tf[t] * 2.5 / (tf[t] + 1.5 * (0.25 + 0.75 * dl / avg))
            if s >= min_score:
                scored.append((s, r))
        scored.sort(key=lambda x: -x[0])
        return [{"id": r[0], "doc": r[1], "label": r[2], "pdf_page": r[3], "title": r[4], "text": r[5],
                 "excerpt": excerpt(r[5], query), "score": round(s, 2)} for s, r in scored[:k]]

    def get(self, passage_id):
        r = self.db.execute("SELECT id, doc, label, pdf_page, title, text FROM passages WHERE id=?", (passage_id,)).fetchone()
        return dict(zip(("id", "doc", "label", "pdf_page", "title", "text"), r)) if r else None


def ingest_folder(store, course, folder):
    import os
    n = 0
    for fn in sorted(os.listdir(folder)):
        if fn.lower().endswith((".pdf", ".txt", ".md")) and not fn.lower().startswith("readme"):
            with open(os.path.join(folder, fn), "rb") as f:
                n += store.add_document(course, fn, f.read())
    return n
