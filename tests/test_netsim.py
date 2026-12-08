from studybudd.netsim import dv_rounds, as_path_check, INF

E = {("X", "A"): 1, ("A", "B"): 1, ("A", "D"): 1, ("B", "C"): 1, ("D", "C"): 10}
CP = {("C", "A"), ("D", "A"), ("D", "B"), ("F", "C"), ("G", "C"), ("G", "D"), ("H", "D"), ("I", "D"), ("I", "E"), ("J", "E"), ("E", "B")}
PE = {frozenset(p) for p in [("A", "B"), ("C", "D"), ("D", "E")]}


def row(h, r):
    return [h[r][n] for n in "ABCD"]


def test_q4_round0_and_no_poison_pattern():
    h = dv_rounds(E, "X", ("X", "A"), False, 5)
    assert row(h, 0) == [1, 2, 3, 2]
    assert row(h, 1) == [3, 2, 3, 2]  # official key
    assert row(h, 2) == [3, 4, 3, 4]


def test_q5_official_key():
    ok = lambda p: as_path_check(CP, PE, p.split())[0]
    assert ok("G C A B E J") and ok("J E D G") and ok("H D I")
    assert not ok("F C D B E J") and not ok("H D E B A C G")
    assert "C D B" in as_path_check(CP, PE, "F C D B E J".split())[1]
    assert "D E B" in as_path_check(CP, PE, "H D E B A C G".split())[1]
