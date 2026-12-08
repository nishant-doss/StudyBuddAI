"""Generic behaviour tests for the simulators, on small made-up topologies (nothing exam-specific)."""
from studybudd.netsim import dv_rounds, as_path_check, INF


def test_dv_converged_start_and_link_failure_without_poison():
    # chain S-a-b plus a long backup a-c-b; fail S-a, then a and b count up through each other
    e = {("S", "a"): 1, ("a", "b"): 1, ("b", "c"): 1, ("a", "c"): 5}
    h = dv_rounds(e, "S", ("S", "a"), False, 4)
    assert h[0] == {"a": 1, "b": 2, "c": 3}
    assert h[1]["a"] == 3 and h[1]["b"] == 2  # a falls back on b's stale advert


def test_dv_poison_reverse_never_advertises_back_to_next_hop():
    e = {("S", "a"): 1, ("a", "b"): 1}
    h = dv_rounds(e, "S", ("S", "a"), True, 3)
    assert h[1]["a"] == INF and h[3]["a"] == INF and h[3]["b"] == INF  # two-node loop does not count up


def test_as_path_valley_free():
    cp = {("c1", "p"), ("c2", "p"), ("p", "top")}
    peers = {frozenset(("p", "q")), frozenset(("q", "r"))}
    ok = lambda s: as_path_check(cp, peers, s.split())
    assert ok("c1 p c2")[0] and ok("c1 p top")[0]
    assert ok("top p c1")[0]
    v, why = ok("p q r")  # q exports a peer route to a peer
    assert not v and "q" in why
    assert not ok("c1 c2")[0]  # not neighbours


def test_relationship_direction_must_match_the_text():
    from studybudd.netsim import relationship_in_text as r
    t = "p and q are peers. c1 is a customer of p. r has a customer c3. d is a provider of e."
    assert r("p~q", t) and r("q~p", t) and r("c1>p", t) and r("c3>r", t) and r("e>d", t)
    assert not r("r>c3", t) and not r("p>c1", t) and not r("q~z", t) and not r("d>e", t)
