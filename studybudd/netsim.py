"""Deterministic simulators for two exam-style question types (Final Q4, Q5).

dv_rounds: synchronous distance-vector rounds after a link failure, with or without poison reverse.
as_path_check: Gao-Rexford (valley-free) export check for an AS path.
Both are exact; neither calls a model.
"""
INF = float("inf")


def dv_rounds(edges, dest, failed, poison, rounds):
    """edges: {(u, v): cost}; failed: (u, v) removed at round 1.
    Round 0 is the converged state; each later round every node recomputes from the vectors
    its neighbours sent at the end of the previous round. Returns [dict node->cost] for 0..rounds."""
    nodes = sorted({n for e in edges for n in e} - {dest})
    cost = {}
    for (u, v), c in edges.items():
        cost[(u, v)] = cost[(v, u)] = c
    live = dict(cost)
    # converged round 0 (Bellman-Ford to a fixed point)
    d = {n: INF for n in nodes}
    d[dest] = 0
    for _ in range(len(nodes) + 2):
        for n in nodes:
            for m in list(nodes) + [dest]:
                if (n, m) in live:
                    dm = 0 if m == dest else d[m]
                    d[n] = min(d[n], live[(n, m)] + dm)
    via = {}
    for n in nodes:
        for m in list(nodes) + [dest]:
            if (n, m) in live and live[(n, m)] + (0 if m == dest else d[m]) == d[n]:
                via[n] = m
                break
    for k in (failed, failed[::-1]):
        live.pop(k, None)
    d = dict(d)
    hist = [{n: d[n] for n in nodes}]
    for _ in range(rounds):
        prev, prev_via = dict(d), dict(via)
        for n in nodes:
            best, bv = INF, None
            for m in nodes + [dest]:
                if (n, m) not in live:
                    continue
                if m == dest:
                    adv = 0
                else:
                    adv = prev[m]
                    if poison and prev_via.get(m) == n:
                        adv = INF
                t = live[(n, m)] + adv
                if t < best:
                    best, bv = t, m
            d[n], via[n] = best, bv
        hist.append({n: d[n] for n in nodes})
    return hist


def as_path_check(cust_prov, peers, path):
    """cust_prov: set of (customer, provider); peers: set of frozenset({a, b}).
    path: origin first. Returns (valid, reason). A route learned from a peer or provider may only be
    exported to customers; a route learned from a customer may go to anyone."""
    def rel(a, b):  # what b is to a
        if (a, b) in cust_prov:
            return "provider"
        if (b, a) in cust_prov:
            return "customer"
        if frozenset((a, b)) in peers:
            return "peer"
        return None
    for i in range(len(path) - 1):
        if rel(path[i], path[i + 1]) is None:
            return False, f"{path[i]} and {path[i+1]} are not neighbours"
    for i in range(1, len(path) - 1):
        prev, cur, nxt = path[i - 1], path[i], path[i + 1]
        learned = rel(cur, prev)
        if learned != "customer" and rel(cur, nxt) != "customer":
            return False, (f"{cur} learned the route from its {learned} {prev} and exports it to its "
                           f"{rel(cur, nxt)} {nxt} (segment {prev} {cur} {nxt})")
    return True, "valley-free"


# ---- wrappers used by the agent: parse what the model copied, never trust it ----
import re


def _val(s):
    s = str(s).strip().lower().replace("∞", "inf")
    if s in ("inf", "infinity", "infinite"):
        return INF
    return float(s)


def check_dv_cells(edges, dest, failed, poison, cells, rounds=12):
    """edges: ['X-A 1', ...]; failed: 'X-A'; cells: ['round,node,value', ...] copied from the student's table.
    Returns status plus the first wrong (round, node) without the right value."""
    try:
        E = {}
        for e in edges:
            m = re.fullmatch(r"\s*(\w+)\s*[-–]\s*(\w+)\s*[: ]\s*(\d+(?:\.\d+)?)\s*", str(e))
            if not m:
                return {"status": "cannot_verify", "reason": f"could not read edge '{e}'; use the form 'u-v cost'"}
            E[(m.group(1), m.group(2))] = float(m.group(3))
        f = tuple(re.split(r"\s*[-–]\s*", str(failed).strip()))
        if len(f) != 2 or (f not in E and f[::-1] not in E):
            return {"status": "cannot_verify", "reason": "the failed link is not one of the edges"}
        f = f if f in E else f[::-1]
        parsed = []
        for c in cells:
            r, n, v = [x.strip() for x in str(c).split(",")]
            parsed.append((int(r), n, _val(v)))
    except (ValueError, TypeError):
        return {"status": "cannot_verify", "reason": "could not read the cells; use 'round,node,value' such as '2,B,inf'"}
    if not parsed:
        return {"status": "cannot_verify", "reason": "no cells to check"}
    hist = dv_rounds(E, dest, f, bool(poison), max(rounds, max(p[0] for p in parsed)))
    wrong = []
    for r, n, v in parsed:
        if r < 0 or n not in hist[0]:
            return {"status": "cannot_verify", "reason": f"cell {r},{n} is outside the network or rounds"}
        if hist[r][n] != v:
            wrong.append((r, n))
    if wrong:
        wrong.sort()
        return {"status": "incorrect", "round": wrong[0][0], "node": wrong[0][1], "n_wrong": len(wrong), "n_checked": len(parsed)}
    return {"status": "correct", "n_checked": len(parsed)}


def check_aspath_claim(relationships, path, claimed):
    """relationships: ['C>A' (C is a customer of A), 'A~B' (peers)]; path origin first; claimed 'valid' or 'invalid'."""
    cp, peers = set(), set()
    for r in relationships:
        m = re.fullmatch(r"\s*(\w+)\s*([>~])\s*(\w+)\s*", str(r))
        if not m:
            return {"status": "cannot_verify", "reason": f"could not read relationship '{r}'; use 'C>A' (C is a customer of A) or 'A~B' (peers)"}
        (cp.add((m.group(1), m.group(3))) if m.group(2) == ">" else peers.add(frozenset((m.group(1), m.group(3)))))
    p = [x for x in re.split(r"[\s,>-]+", str(path).strip()) if x]
    if len(p) < 2:
        return {"status": "cannot_verify", "reason": "path too short"}
    c = str(claimed).strip().lower()
    if c.startswith("valid"):
        c = "valid"
    elif c.startswith("invalid"):
        c = "invalid"
    else:
        return {"status": "cannot_verify", "reason": "claimed type must be valid or invalid (preferred-ness cannot be verified)"}
    ok, why = as_path_check(cp, peers, p)
    if ok == (c == "valid"):
        return {"status": "correct", "path": " ".join(p)}
    return {"status": "incorrect", "path": " ".join(p), "is_valid": ok, "why": why}


def relationship_in_text(rel, text):
    """Direction matters: 'C>A' (C is a customer of A) must be stated that way in the text; 'A~B' as peers.
    Returns True only when a recognised phrase in `text` states exactly that relationship."""
    m = re.fullmatch(r"\s*(\w+)\s*([>~])\s*(\w+)\s*", str(rel))
    if not m:
        return False
    a, op, b = (re.escape(m.group(1)), m.group(2), re.escape(m.group(3)))
    t = " ".join(str(text).split())
    if op == "~":
        pats = [rf"\b{a}\s+and\s+{b}\s+(?:are\s+)?peers?\b", rf"\b{b}\s+and\s+{a}\s+(?:are\s+)?peers?\b",
                rf"\b{a}\s+(?:is\s+)?(?:a\s+)?peers?\s+(?:of|with)\s+{b}\b", rf"\b{b}\s+(?:is\s+)?(?:a\s+)?peers?\s+(?:of|with)\s+{a}\b",
                rf"\bpeers?\s*(?:[:(]\s*)?{a}\s*[-,~]\s*{b}\b", rf"\bpeers?\s*(?:[:(]\s*)?{b}\s*[-,~]\s*{a}\b"]
    else:  # a is a customer of b
        pats = [rf"\b{a}\s+is\s+(?:a\s+|the\s+)?customer\s+of\s+{b}\b", rf"\b{b}\s+has\s+(?:a\s+|the\s+)?customer\s+{a}\b",
                rf"\b{b}\s+is\s+(?:a\s+|the\s+)?provider\s+(?:of|to|for)\s+{a}\b", rf"\b{a}\s+is\s+{b}'s\s+customer\b",
                rf"\b{a}\s+buys\s+transit\s+from\s+{b}\b", rf"\b{a}\s*>\s*{b}\b"]
    return any(re.search(p, t, re.I) for p in pats)
