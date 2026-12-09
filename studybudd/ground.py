"""Grounding: find the class-material passages that explain a finding, without leaking the student's own answer.
Source tags: 'materials' (verbatim excerpt with doc + slide, quote-checked), 'model' (model's own knowledge), 'both'."""
import re
from collections import Counter
from .dijkstra import truth, fmt
from .docs import verify_quote

KIND_QUERY = {
    "relaxation_error": "Dijkstra update D(v) min",
    "initial_cost_error": "Dijkstra initialization N' neighbours",
    "wrong_pick": "Dijkstra pick smallest D outside N'",
    "wrong_predecessor": "Dijkstra update predecessor p(v)",
    "missing_predecessor": "Dijkstra update predecessor p(v)",
    "wrong_number_added": "Dijkstra add node to N'",
    "n_not_cumulative": "Dijkstra N' least-cost path",
    "bad_start": "Dijkstra initialization N' source",
    "table_incomplete": "Dijkstra algorithm N' all nodes",
    "missing_cell": "Dijkstra D(v) p(v) outside N'",
    "missing_forwarding_table": "forwarding table next hop least-cost-path tree",
    "missing_forwarding_entry": "forwarding table next hop least-cost-path tree",
    "wrong_forwarding": "forwarding table next hop least-cost-path tree",
}


def same_example(graph, text):
    """True if the passage is a worked example of THIS graph (it would contain the answer), so it must not be shown."""
    if not graph:
        return False
    costs, seen = Counter(), set()
    for a, nb in graph["adj"].items():
        for b, c in nb.items():
            if (b, a) not in seen:
                seen.add((a, b))
                costs[str(int(c)) if float(c).is_integer() else str(c)] += 1
    have = Counter(re.findall(r"\d+(?:\.\d+)?", text))
    letters = set(re.findall(r"(?<![A-Za-z])[A-Za-z](?![A-Za-z])", text))
    if all(have[k] >= v for k, v in costs.items()) and set(graph["nodes"]) <= letters:
        return True
    return contains_solution(graph, text)


def contains_solution(graph, text):
    """A passage that gives two or more of this graph's final answers is a key, not a lecture. Recognised forms: 'v: d,p' and D(v)=d,
    'cost to v is d', and forwarding entries 'v -> hop', 'v = hop', "'v': 'hop'" (also inside code). Other wordings can still slip through."""
    try:
        dist, hops = truth(graph)
    except Exception:
        return False
    revealed = set()
    for v, d in dist.items():
        if v == graph["source"] or d == float("inf"):
            continue
        ds = re.escape(fmt(d))
        for p in graph["adj"].get(v, {}):
            if re.search(rf"(?<![A-Za-z0-9]){v}(?![A-Za-z0-9])\W{{0,14}}{ds}\W{{0,6}}(?:via\s+)?{p}(?![A-Za-z0-9])", text) or \
               re.search(rf"D\(\s*{v}\s*\)[^\n]{{0,40}}=\s*{ds}(?![\d.])", text):
                revealed.add(v)
                break
        if re.search(rf"(?:cost|distance)\s+(?:to\s+)?{v}(?![A-Za-z0-9])\W{{0,6}}(?:is|=|of)?\s*{ds}(?![\d.])", text, re.I):
            revealed.add(v)
    for v, nexts in hops.items():
        for h in nexts:
            if re.search(rf"(?<![A-Za-z0-9]){v}['\"]?\s*(?:->|\u2192|=>|=|:)\s*['\"]?{h}(?![A-Za-z0-9])", text):
                revealed.add(v)
    return len(revealed) >= 2


def cite(h):
    return f"{h['doc'].rsplit('.', 1)[0]}, {h['label']}"


def ground(docs, course, query, graph=None, k=2, trace=None, kind=None, min_cov=0.75):
    if docs is None or not query:
        return []
    hits = docs.search(query, course, k=k + 4, min_cov=min_cov)
    kept = [h for h in hits if not same_example(graph, h["text"])]
    dropped = [h["label"] for h in hits if h not in kept]
    out = []
    for h in kept[:k]:
        assert verify_quote(h["text"], h["excerpt"])
        out.append({**h, "cite": cite(h), "tag": "materials"})
    if trace:
        trace.add("retrieval", kind=kind, query=query, hits=[{"doc": h["doc"], "label": h["label"], "score": h["score"]} for h in out],
                  withheld_same_example=dropped)
    return out
