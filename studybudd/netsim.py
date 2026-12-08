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
