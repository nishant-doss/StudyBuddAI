import json, os, tempfile
from studybudd.pipeline import analyze
from studybudd.store import Store
from studybudd.trace import Trace
from studybudd.hints import make_hint, leaks
from studybudd.tools import check_arithmetic, safe_eval
from tests.test_dijkstra import LECTURE, BANK

P = BANK["d1"]["text"]


def A(work, **kw):
    d = tempfile.mkdtemp()
    return analyze(P, work, trace=Trace(d), store=kw.get("store"), student=kw.get("student", "s"), session=kw.get("session", "1"))


def test_valid_no_hint():
    r = A(LECTURE)
    assert r["verdict"] == "valid" and r["hint"] is None


def test_hint_does_not_leak_answer():
    r = A(LECTURE.replace("ux | 2,u | 4,x", "ux | 2,u | 5,u"))
    assert r["first_error"]["row"] == 1 and not leaks(r["hint"]["text"], r["first_error"])


def test_leak_guard_blocks_llm():
    class Bad:
        def text(self, *a, **k): return "The answer is 4 via x"
    f = {"kind": "relaxation_error", "severity": "error", "row": 1, "node": "w", "secret": {"dist": "4", "pred": ["x"]}}
    assert make_hint(f, 1, Bad())["source"].startswith("template")


def test_non_graph_assignment_cannot_verify():
    r = analyze("1. Explain TCP slow start. 2. Draw the congestion window.", "slow start doubles cwnd", trace=Trace(tempfile.mkdtemp()))
    assert r["verdict"] == "cannot_verify" and len(r["deliverables"]) == 2 and not r["first_error"]


def test_memory_changes_recommendation():
    s = Store(":memory:")
    bank = json.load(open("data/problems.json"))
    base = [p["id"] for p in s.recommend("x", bank)]
    for sess in ("1", "2", "3"):
        s.log("x", sess, "d1", "missing_forwarding_table")
    after = [p["id"] for p in s.recommend("x", bank)]
    assert after[0] in ("d2", "d5") and after != base


def test_unreadable_not_logged():
    s = Store(":memory:")
    s.log("x", "1", "p", "unreadable_table")
    assert s.weak_spots("x") == []


def test_arithmetic_tool():
    assert check_arithmetic("2+3*4", "14")["status"] == "correct"
    assert check_arithmetic("2+3*4", "20")["status"] == "incorrect"
    assert check_arithmetic("__import__('os')", "1")["status"] == "cannot_verify"


def test_transcribe_normalizes_checks_and_infinity():
    from studybudd.transcribe import normalize
    raw = "N' | v | w\nu | 2,u | ∞\nux | ✓ | 4,x\nuxv | - | /\nforward: v=v, w=x"
    out = normalize(raw).split("\n")
    assert out[1] == "u | 2,u | inf" and out[2] == "ux |  | 4,x" and out[3] == "uxv |  | "


def test_normalized_photo_text_checks_valid():
    from studybudd.transcribe import normalize
    raw = LECTURE.replace(" |  | ", " | ✓ | ").replace("| 2,x | inf\nuxvy", "| 2,x | inf\nuxvy")
    assert A(normalize(raw))["verdict"] == "valid"


def test_transcribe_drops_flags_without_alternatives():
    class Fake:
        def generate(self, *a, **k):
            import json
            return {"parts": [{"text": json.dumps({"table": "N' | v\nu | 2,u", "uncertain": [
                {"where": "row 6, cell z", "read_as": "4,y", "could_be": []},
                {"where": "row u, column v", "read_as": "2,u", "could_be": ["2,v"]}]})}]}
    from studybudd.transcribe import transcribe
    r = transcribe(Fake(), b"x")
    assert [u["where"] for u in r["uncertain"]] == ["row u, column v"]


def test_forwarding_hint_names_source_and_blocks_destination_as_actor():
    from studybudd.hints import make_hint, misframed_forwarding
    f = {"kind": "wrong_forwarding", "severity": "error", "node": "l", "row": None, "secret": {"pred": ["i"]}}
    assert "forwarding table at g" in make_hint(f, 1, None, src="g")["text"]
    assert misframed_forwarding("How does node l determine its next hop?", f, "g")
    assert misframed_forwarding("Which rule determines where node l should forward its packets?", f, "g")
    assert not misframed_forwarding("Trace l back through its predecessors to g; which neighbour of g do you pass through last?", f, "g")

    class Bad:
        def text(self, prompt, system=None): return "How does node l determine its next hop to a destination?"
    h = make_hint(f, 1, Bad(), src="g")
    assert h["source"] == "template(blocked)" and "forwarding table at g" in h["text"]


def test_stray_citation_marker_is_stripped_from_hint():
    from studybudd.hints import make_hint
    f = {"kind": "wrong_forwarding", "severity": "error", "node": "l", "row": None, "secret": {"pred": ["i"]}}
    class M:
        def text(self, prompt, system=None): return "At g, which neighbour is the first hop toward l [from 14-intra-domain-routing-protocols, slide 7]?"
    assert "[from" not in make_hint(f, 1, M(), passages=[{"cite": "c", "title": "t", "excerpt": "e"}], src="g")["text"]
