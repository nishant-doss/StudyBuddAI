"""Deterministic Dijkstra-table checker. Every 'verified' verdict in the product comes from here.

Design choice: each table row is checked against what ONE Dijkstra step produces from the
STUDENT'S OWN previous row (not from a reference solution). So a valid alternative order
(ties) is accepted, and one early mistake is not reported again on every later row.
"""
import heapq
import math
import re

INF = math.inf
EPS = 1e-9
EDGE_RE = re.compile(r'^\s*([A-Za-z])\s*(?:<->|--|–|—|-)\s*([A-Za-z])\s*[:=,]?\s*(-?\d+(?:\.\d+)?)\s*$')
SOURCE_RE = re.compile(r'^\s*source(?:\s+node)?\s*[:=]?\s*([A-Za-z])\s*$', re.I)
INF_RE = re.compile(r'^(inf|infinity|∞)$', re.I)
CELL_RE = re.compile(r'^(\d+(?:\.\d+)?)\s*(?:[,\s(]\s*([A-Za-z])\s*\)?)?$')
FWD_START = re.compile(r'^\s*forward(?:ing)?(?:\s*table)?(?:\s+at\s+[A-Za-z])?\s*[:=]?\s*(.*)$', re.I)
PAIR = re.compile(r'([A-Za-z])\s*(?:->|→|=|:)\s*([A-Za-z])')
PAIR_ONLY = re.compile(r'^[\s,;]*(?:[A-Za-z]\s*(?:->|→|=|:)\s*[A-Za-z][\s,;]*)+$')


def fmt(x):
    return "inf" if x == INF else (str(int(x)) if float(x).is_integer() else str(x))


# ---------- graph ----------
def parse_graph(text):
    """Edges as 'u-v 2' lines (undirected) plus 'source: u'. Returns (graph|None, reason)."""
    adj, source = {}, None
    for line in text.replace("\r", "").split("\n"):
        for part in line.split(";"):
            m = SOURCE_RE.match(part)
            if m:
                source = m.group(1)
                continue
            m = EDGE_RE.match(part)
            if m and m.group(1) != m.group(2):
                a, b, c = m.group(1), m.group(2), float(m.group(3))
                if b in adj.get(a, {}) and adj[a][b] != c:
                    return None, f"the link {a}-{b} is listed twice with different costs ({fmt(adj[a][b])} and {fmt(c)}); list each link once"
                adj.setdefault(a, {})[b] = c
                adj.setdefault(b, {})[a] = c
    if not adj:
        if re.search(r"^\s*\w{2,}\s*[-\u2013]\s*\w+\s+\d", text, re.M) or re.search(r"^\s*\w+\s*[-\u2013]\s*\w{2,}\s+\d", text, re.M):
            return None, "node names must be single letters (for example 'u-v 2'); I found longer names"
        return None, "no edges found (write them as 'u-v 2', one per line)"
    if source is None or source not in adj:
        return None, "no source node found (write 'source: u')"
    negative = any(c < 0 for nb in adj.values() for c in nb.values())
    return {"source": source, "adj": adj, "nodes": sorted(adj), "negative": negative}, ""


def _dijkstra(adj, src):
    dist, heap = {src: 0.0}, [(0.0, src)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist.get(u, INF):
            continue
        for v, c in adj[u].items():
            if d + c < dist.get(v, INF):
                dist[v] = d + c
                heapq.heappush(heap, (d + c, v))
    return dist


def truth(graph):
    """True distances and the set of valid next hops per destination (ties allowed)."""
    adj, src = graph["adj"], graph["source"]
    dist = _dijkstra(adj, src)
    hops = {}
    for h, c in adj[src].items():
        dh = _dijkstra(adj, h)
        for d in dist:
            if d != src and abs(c + dh.get(d, INF) - dist[d]) < EPS:
                hops.setdefault(d, set()).add(h)
    return dist, hops


# ---------- submission parsing ----------
def parse_cell(s):
    s = s.strip()
    if s in ("", "-", "—", "–"):
        return None
    if INF_RE.match(s):
        return (INF, None)
    m = CELL_RE.match(s)
    if m:
        return (float(m.group(1)), m.group(2))
    raise ValueError(f"cannot read cell {s!r}")


def _split_row(line):
    return [p.strip() for p in line.strip().split("|")]


def _fit(parts, width):
    """Tolerate border pipes and trailing blank cells; return None if the row is too long."""
    if len(parts) > width and parts[0] == "":
        parts = parts[1:]
    if len(parts) > width and parts[-1] == "":
        parts = parts[:-1]
    if len(parts) > width:
        return None
    return parts + [""] * (width - len(parts))


def parse_submission(text, nodes):
    """Returns {'rows': [...], 'header': [...], 'forwarding': dict|None, 'issues': [...]}.
    Lines without '|' are ignored (so text written on the page is never interpreted)."""
    issues, rows, header, fwd = [], [], [], None
    lines = text.replace("\r", "").split("\n")
    in_fwd = False
    table = []
    for line in lines:
        if "|" in line:
            in_fwd = False
            parts = _split_row(line)
            if parts and all(re.fullmatch(r":?-{2,}:?", p) for p in parts):
                continue
            table.append(parts)
            continue
        m = FWD_START.match(line)
        if m and line.strip().lower().startswith("forward"):
            fwd, in_fwd = {} if fwd is None else fwd, True
            for a, b in PAIR.findall(m.group(1)):
                fwd[a] = b
            continue
        if in_fwd and PAIR_ONLY.match(line):
            for a, b in PAIR.findall(line):
                fwd[a] = b
            continue
        in_fwd = False
    if table:
        while table[0] and table[0][0] == "" and len(table[0]) > 1:
            table[0] = table[0][1:]
        while table[0] and table[0][-1] == "" and len(table[0]) > 1:
            table[0] = table[0][:-1]
        header = table[0][1:]
        for h in header:
            if not (len(h) == 1 and h.isalpha()):
                issues.append(f"column header {h!r} is not a single node name")
            elif h not in nodes:
                issues.append(f"column {h!r} is not a node in this graph")
        for i, parts in enumerate(table[1:]):
            fitted = _fit(parts, len(table[0]))
            if fitted is None:
                issues.append(f"row {i} has {len(parts)} cells but the header has {len(table[0])}")
                continue
            parts = fitted
            label = re.sub(r"^\s*\d+\s*[:.)\-]?\s*", "", parts[0])
            members = set(re.findall(r"[A-Za-z]", label))
            bad = members - set(nodes)  # handled in check_table (label may be a misread; see _rebuild_labels)
            cells = {}
            for node, raw in zip(header, parts[1:]):
                try:
                    cells[node] = parse_cell(raw)
                except ValueError as e:
                    cells[node] = "bad:" + str(e)
            rows.append({"index": i, "N": members & set(nodes), "bad_label": sorted(bad), "cells": cells})
    return {"rows": rows, "header": header, "forwarding": fwd, "issues": issues, "has_table": bool(table)}


# ---------- checking ----------
def _finding(row, kind, severity, node, detail, secret=None):
    return {"row": row, "kind": kind, "severity": severity, "node": node, "detail": detail,
            "secret": secret or {}, "trust": "verified"}


def _plausible(label, prev, i, src):
    if i == 0:
        return label == {src}
    return prev <= label and len(label - prev) == 1


def _rebuild_labels(graph, rows):
    """Experiment 1. The N' label is redundant with the table: a reachable node is finished once its cell is blank.
    If a row's label is implausible (non-nodes, drops a node, not exactly one added) AND the label rebuilt from the
    blank cells is plausible, use the rebuilt one and return a note so the student is told. Plausible labels are never touched."""
    src, nodes = graph["source"], graph["nodes"]
    dist, _ = truth(graph)
    reach = {m for m in nodes if dist.get(m, INF) < INF}
    notes, prev = [], {src}
    for i, row in enumerate(rows):
        ok = not row.get("bad_label") and _plausible(row["N"], prev, i, src)
        if not ok:
            rebuilt = {src} | {m for m in nodes if m != src and m in reach and row["cells"].get(m, 0) is None}
            if _plausible(rebuilt, prev, i, src):
                shown = "".join(sorted(row["N"] | set(row.get("bad_label") or [])))
                row["N"] = rebuilt
                notes.append(_finding(i, "label_rebuilt", "note", None,
                    f"Row {i}: the N' label ({shown or 'blank'}) did not make sense, so I worked out N' from which cells are finished instead. If that is wrong, fix the label."))
        else:
            row["N"] = row["N"] & set(nodes)
        prev = row["N"] if _plausible(row["N"], prev, i, src) else prev | row["N"]
    return notes


def check_table(graph, sub, need_forwarding=True):
    findings = []
    if graph["negative"]:
        return _result([_finding(None, "unsupported_negative_costs", "unverified", None,
                                 "Dijkstra's algorithm needs non-negative link costs, so this table cannot be verified.")], 0)
    if sub["issues"] or not sub["has_table"]:
        reasons = sub["issues"] or ["no table found (rows are written as 'N' | D(v),p(v) | ...')"]
        return _result([_finding(None, "unreadable_table", "unverified", None, "; ".join(reasons))], 0)

    adj, src, nodes = graph["adj"], graph["source"], graph["nodes"]
    c = lambda a, b: adj[a].get(b, INF)
    rows = sub["rows"]
    if not rows:
        return _result([_finding(None, "no_rows", "omission", None, "The table has a header but no rows.")], 0)

    findings.extend(_rebuild_labels(graph, rows))
    for row in rows:
        bad = row.get("bad_label")
        if bad and row["N"] is not None and not any(f["kind"] == "label_rebuilt" and f["row"] == row["index"] for f in findings):
            return _result([_finding(None, "unreadable_table", "unverified", None,
                                     f"row {row['index']}: N' lists {bad} which are not nodes")], 0)
    Ncur, state = {src}, {}

    def compare(i, row, expected):
        """expected: node -> (dist, valid preds). Updates `state` with the student's own values."""
        for m, (ed, epreds) in expected.items():
            cell = row["cells"].get(m)
            if isinstance(cell, str):
                findings.append(_finding(i, "unreadable_cell", "unverified", m, f"Row {i}, column {m}: {cell[4:]}"))
                state[m] = (ed, next(iter(epreds), None) if epreds else None)
            elif cell is None and ed == INF:
                state[m] = (INF, None)
            elif cell is None:
                findings.append(_finding(i, "missing_cell", "omission", m, f"Row {i}, column {m} is blank but {m} is not in N' yet."))
                state[m] = (ed, next(iter(epreds), None) if epreds else None)
            else:
                d, p = cell
                if abs(d - ed) > EPS and not (d == INF and ed == INF):
                    kind = "initial_cost_error" if i == 0 else "relaxation_error"
                    findings.append(_finding(i, kind, "error", m,
                                             f"Row {i}, column {m}: the distance is not what this step should give.",
                                             {"dist": fmt(ed), "pred": sorted(epreds)}))
                elif ed != INF and p is None:
                    findings.append(_finding(i, "missing_predecessor", "omission", m,
                                             f"Row {i}, column {m}: no predecessor is given.", {"pred": sorted(epreds)}))
                elif ed != INF and p not in epreds:
                    findings.append(_finding(i, "wrong_predecessor", "error", m,
                                             f"Row {i}, column {m}: the distance fits but the predecessor does not.",
                                             {"pred": sorted(epreds)}))
                state[m] = (d, p)

    # row 0
    r0 = rows[0]
    if r0["N"] != {src}:
        findings.append(_finding(0, "bad_start", "error", None, "Row 0 should start with N' containing only the source."))
    compare(0, r0, {m: ((c(src, m), {src}) if c(src, m) < INF else (INF, set())) for m in nodes if m != src})
    state[src] = (0.0, None)

    for i, row in enumerate(rows[1:], start=1):
        if not Ncur <= row["N"]:
            findings.append(_finding(i, "n_not_cumulative", "error", None, f"Row {i}: N' dropped a node that was already in it."))
        new = row["N"] - Ncur
        outside = [m for m in nodes if m not in Ncur]
        if len(new) != 1:
            findings.append(_finding(i, "wrong_number_added", "error", None,
                                     f"Row {i}: N' should gain exactly one node per row."))
            for m, cell in row["cells"].items():
                if isinstance(cell, tuple):
                    state[m] = cell
            Ncur |= row["N"]
            continue
        n = next(iter(new))
        dn = state[n][0]
        mind = min((state[m][0] for m in outside), default=INF)
        if dn == INF or abs(dn - mind) > EPS:
            findings.append(_finding(i, "wrong_pick", "error", n,
                                     f"Row {i}: the node added to N' is not one with the smallest current distance outside N'."))
        Ncur = Ncur | {n}
        expected = {}
        for m in nodes:
            if m in Ncur:
                continue
            old = state[m][0]
            cand = dn + c(n, m) if dn < INF else INF
            if cand < old - EPS:
                expected[m] = (cand, {n})
            elif abs(cand - old) <= EPS and old < INF:
                expected[m] = (old, {x for x in (n, state[m][1]) if x})
            else:
                expected[m] = (old, {x for x in (state[m][1],) if x} if old < INF else set())
        compare(i, row, expected)

    dist, hops = truth(graph)
    missing_nodes = [m for m in dist if m not in Ncur]
    if missing_nodes:
        findings.append(_finding(None, "table_incomplete", "omission", None,
                                 "The table stops before every reachable node has been added to N'."))
    if need_forwarding:
        f = sub["forwarding"]
        if f is None:
            findings.append(_finding(None, "missing_forwarding_table", "omission", None,
                                     "The question asks for a forwarding table but none was found (write 'forward: v=v, x=x, ...')."))
        else:
            for d in sorted(dist):
                if d == src:
                    continue
                if d not in f:
                    findings.append(_finding(None, "missing_forwarding_entry", "omission", d,
                                             f"The forwarding table has no entry for {d}."))
                elif f[d] not in hops.get(d, set()):
                    findings.append(_finding(None, "wrong_forwarding", "error", d,
                                             f"The next hop given for {d} is not on a shortest path.", {"pred": sorted(hops.get(d, set()))}))
    return _result(findings, len(rows))


def _result(findings, nrows):
    order = lambda f: (10**6 if f["row"] is None else f["row"])
    findings = sorted(findings, key=order)
    errors = [f for f in findings if f["severity"] == "error"]
    if errors:
        verdict = "error"
    elif any(f["severity"] == "unverified" for f in findings):
        verdict = "cannot_verify"
    elif any(f["severity"] != "note" for f in findings):
        verdict = "incomplete"
    else:
        verdict = "valid"
    return {"verdict": verdict, "findings": findings, "first_error": errors[0] if errors else None,
            "rows_checked": nrows, "tool": "check_dijkstra_table", "trust": "verified"}
