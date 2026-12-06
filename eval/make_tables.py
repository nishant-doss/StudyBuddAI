"""Generates correct Dijkstra tables for each bank problem (typed format) and checks them with the checker."""
import json
from studybudd.dijkstra import parse_graph, parse_submission, check_table, truth, fmt, INF

def solve(g):
    adj, src, nodes = g["adj"], g["source"], g["nodes"]
    others = [n for n in nodes if n != src]
    D = {m: (adj[src][m] if m in adj[src] else INF) for m in others}
    P = {m: (src if m in adj[src] else None) for m in others}
    N = [src]
    rows = [(list(N), dict(D), dict(P))]
    while True:
        cand = [m for m in others if m not in N and D[m] < INF]
        if not cand: break
        n = min(cand, key=lambda m: (D[m], m))
        N.append(n)
        for m in others:
            if m in N: continue
            if D[n] + adj[n].get(m, INF) < D[m]:
                D[m], P[m] = D[n] + adj[n][m], n
        rows.append((list(N), dict(D), dict(P)))
    return others, rows

def render(g, others, rows):
    out = ["N' | " + " | ".join(others)]
    for N, D, P in rows:
        cells = []
        for m in others:
            if m in N: cells.append("")
            elif D[m] == INF: cells.append("inf")
            else: cells.append(f"{fmt(D[m])},{P[m]}")
        out.append("".join(N) + " | " + " | ".join(cells))
    _, hops = truth(g)
    return "\n".join(out), hops

def first_hop(g, hops):
    return "forward: " + ", ".join(f"{d}={sorted(h)[0]}" for d, h in sorted(hops.items()))

if __name__ == "__main__":
    md = ["# Practice tables (generated and verified by the checker)\n",
          "Format: one row per line, cells separated by `|`, each cell `distance,predecessor`, blank once a node is in N', `inf` if unreachable.\n"]
    for p in json.load(open("data/problems.json")):
        g, _ = parse_graph(p["text"])
        others, rows = solve(g)
        table, hops = render(g, others, rows)
        text = table + "\n" + first_hop(g, hops)
        assert check_table(g, parse_submission(text, g["nodes"]), True)["verdict"] == "valid", p["id"]
        md += [f"## {p['id']}: {p['title']}\n", "Assignment text:\n```", p["text"], "```\n", "Correct table (copy this onto paper):\n```", text, "```\n"]
    open("evidence/practice_tables.md", "w").write("\n".join(md))
    print("\n".join(md))
