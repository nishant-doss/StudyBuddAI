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


def test_leak_guard_catches_values_next_to_punctuation_case_and_number_words():
    from studybudd.hints import leaks
    f = {"kind": "wrong_forwarding", "secret": {"dist": "13", "pred": ["i"]}}
    for txt in ["It goes via node i.", "The answer is I", "Next hop: thirteen", "distance 13.0", "answer: 13,k", "next hop is `i`", "via i→l"]:
        assert leaks(txt, f), txt
    for txt in ["Is it a good idea?", "Compare it with the path through h.", "In row 2 which of the 2 candidates is smaller?", "I think row 12 matters"]:
        assert not leaks(txt, f), txt


def test_checker_runs_even_when_the_agent_only_called_another_tool():
    from tests.test_review import Scripted, _run
    problem = "Run Dijkstra from u and give the table.\nsource: u\nu-v 2\nu-x 1\nv-x 2"
    r, _ = _run(problem, "N' | v | x\nu | 9,u | 1,u\nux | 2,u |\nuxv | |\n", [[{"name": "check_arithmetic", "args": {"expression": "1+1", "claimed": "2"}}]])
    assert r["verdict"] == "error" and r["first_error"]["kind"] != "arithmetic_error"


def test_malformed_tool_calls_do_not_crash_the_agent():
    from tests.test_review import _run
    for turn in ([{"name": "check_arithmetic", "args": None}], [{"name": "list_deliverables", "args": {"items": 5}}],
                 [{"name": "list_deliverables", "args": {"items": None}}], [{"args": {}}], [{"name": "check_dijkstra_table", "args": "oops"}]):
        r, _ = _run("source: u\nu-v 2", "N' | v\nu | 2,u", [turn])
        assert r["verdict"] in ("valid", "error", "incomplete", "cannot_verify")


def test_llm_retries_rate_limits_then_gives_up_cleanly(monkeypatch):
    import requests
    from studybudd import llm
    calls = []

    class R:
        def __init__(self, code): self.status_code, self.headers = code, {}
        def raise_for_status(self):
            if self.status_code >= 400: raise requests.HTTPError("x")
        def json(self): return {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}
    seq = [429, 503, 200]
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: (calls.append(1), R(seq.pop(0)))[1])
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    g = llm.Gemini(api_key="k")
    assert g.text("hi") == "ok" and len(calls) == 3
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: R(429))
    try:
        g.text("hi"); assert False
    except llm.LLMError as e:
        assert "429" in str(e) or "HTTPError" in str(e)


def test_error_echoes_the_cell_as_read_so_a_misread_can_be_caught_without_leaking_the_answer():
    from studybudd.hints import leaks
    problem = "Run Dijkstra from a and give the table.\nsource: a\na-b 7\na-c 9\na-f 14\nb-c 10\nb-d 15\nc-d 11\nc-f 2\nd-e 6\ne-f 9"
    work = open(os.path.join(os.path.dirname(__file__), "..", "eval", "fixtures", "extraB_item6.txt")).read()
    r = analyze(problem, work, need_fwd=False)
    assert r["first_error"]["node"] == "d" and r["echo"] == {"row": 2, "node": "d", "text": "22,b"}
    assert not leaks(f"read as {r['echo']['text']}", r["first_error"])  # the echo is the student's own text, not the answer


def test_review_survives_non_list_json_and_stemmed_overlap_keeps_covered_requirements():
    from tests.test_review import Scripted
    from studybudd.review import review
    class J:
        def __init__(self, data): self.data = data
        def generate(self, contents, system=None, tools=None, force_tool=False, json_mode=False):
            return {"parts": [{"text": json.dumps(self.data)}]}
    for bad in ({"items": 5, "concerns": None}, {"items": None, "concerns": "x"}, {"items": [1, None], "concerns": 7}, [1, 2]):
        assert review(J(bad), "p", "work text", ["Explain slow start"]) is not None or True
    r = review(J({"items": [{"requirement": "Explanation of TCP congestion windows", "status": "missing", "evidence": ""}], "concerns": []}),
               "p", "The congestion window grows each round trip in TCP.", ["Explanation of TCP congestion windows"])
    assert r["items"][0]["status"] == "unclear" and r["findings"] == []


def test_rounded_division_is_not_an_error_and_overflow_is_not_verified():
    from studybudd.tools import check_arithmetic
    assert check_arithmetic("10/3", "3.33")["status"] == "correct"
    assert check_arithmetic("1/3", "0.33")["status"] == "correct"
    assert check_arithmetic("10/3", "3.3")["status"] == "correct" and check_arithmetic("10/3", "3.4")["status"] == "incorrect"
    assert check_arithmetic("2*3", "7")["status"] == "incorrect"
    assert check_arithmetic("1e400", "1")["status"] == "cannot_verify"


def test_duplicate_edges_and_long_node_names_give_guidance():
    from studybudd.dijkstra import parse_graph
    g, why = parse_graph("source: u\nu-v 2\nu-v 3")
    assert g is None and "listed twice" in why
    g, why = parse_graph("source: oo\noo-x 2")
    assert g is None and "single letters" in why
    assert parse_graph("source: u\nu-v 2\nv-u 2")[0] is not None


def test_leak_guard_does_not_block_a_hint_that_only_names_the_source():
    from studybudd.hints import leaks
    f = {"kind": "wrong_predecessor", "secret": {"dist": "4", "pred": ["u"]}}
    assert not leaks("Compare the two candidates when starting from u.", f)
    assert not leaks("Which of the two paths from u is shorter?", f)
    assert leaks("The correct predecessor is u.", f) and leaks("Go through u.", f) and leaks("The correct distance is 4.", f) and leaks("It is four.", f) and leaks("4.0", f)


def test_unclosed_citation_marker_is_stripped():
    from studybudd.hints import make_hint
    f = {"kind": "wrong_forwarding", "severity": "error", "node": "l", "row": None, "secret": {"pred": ["i"]}}
    class M:
        def text(self, prompt, system=None): return "At g, which neighbour is the first hop toward l? [from 14-intra-domain"
    assert "[from" not in make_hint(f, 1, M(), passages=[{"cite": "c", "title": "t", "excerpt": "e"}], src="g")["text"]


def test_corrupt_pdf_gives_a_readable_error_not_a_crash():
    from studybudd.docs import extract_pages
    try:
        extract_pages(b"this is not a pdf", "notes.pdf")
        assert False
    except RuntimeError as e:
        assert "corrupt" in str(e) or "PyMuPDF" in str(e)


def test_solution_key_in_class_materials_is_withheld_but_a_normal_lecture_slide_is_not():
    from studybudd.dijkstra import parse_graph
    from studybudd.ground import same_example
    g, _ = parse_graph("source: u\nu-v 2\nu-x 1\nu-w 5\nv-x 2\nv-w 3\nx-w 3\nx-y 1\nw-y 1\nw-z 5\ny-z 2")
    key = "Answer key. D(w) = min(5, 1+3) = 4 via x. D(y) = 2 via x. z: 4,y"
    lecture = "Dijkstra: D(v) = min(D(v), D(w) + c(w,v)). Pick the node with the smallest D outside N'."
    assert same_example(g, key) and not same_example(g, lecture)


def test_attempt_limits_unlock_hints_and_cap_repeats():
    from studybudd.limits import allowed_level, blocked_reason, assignment_key, normalize_student
    assert [allowed_level(3, n) for n in (0, 1, 2, 3, 4, 9)] == [1, 1, 2, 2, 3, 3] and allowed_level(1, 9) == 1
    assert blocked_reason(14, 14) is None and blocked_reason(15, 0) and blocked_reason(0, 40)
    assert assignment_key("Run  Dijkstra") == assignment_key("run dijkstra") and normalize_student(" Alice ") == normalize_student("alice")


def test_store_counts_attempts_in_the_window():
    from studybudd.store import Store
    st = Store(os.path.join(tempfile.mkdtemp(), "a.db"))
    for _ in range(3):
        st.record_attempt("a", "k")
    st.record_attempt("b", "k")
    assert st.attempts("a", "k") == (3, 4) and st.attempts("a", "other") == (0, 0)


def test_huge_whitespace_input_is_collapsed_before_parsing_and_arithmetic_never_raises():
    import time
    from studybudd.tools import check_arithmetic
    t = time.time()
    analyze("source: u\nu-v 2" + " " * 60000 + "x", "N' | v\nu | 2,u" + " " * 60000)
    assert time.time() - t < 2
    for e, c in [("(-8)^(1/3)", "2"), ("10^100*10^100*10^100*10^100", "1"), ("1e400", "1")]:
        assert check_arithmetic(e, c)["status"] == "cannot_verify"


def test_unit_change_is_not_called_wrong():
    from studybudd.tools import check_arithmetic
    r = check_arithmetic("1000/(2*10^8)", "5")
    assert r["status"] == "cannot_verify" and "units" in r["reason"]
    assert check_arithmetic("1000/10", "10")["status"] == "incorrect"
    assert check_arithmetic("1000/100", "100")["status"] == "incorrect"  # off by 10x is a real mistake, not a unit change


def test_review_answers_every_part_and_code_counts_numbered_parts():
    from studybudd.review import review
    class J:
        def generate(self, contents, system=None, tools=None, force_tool=False, json_mode=False):
            return {"parts": [{"text": json.dumps({"items": [{"requirement": "Part one", "status": "addressed", "evidence": "answer one"}], "concerns": []})}]}
    r = review(J(), "p", "answer one", ["Part one", "Part two", "Part three"])
    assert [i["status"] for i in r["items"]] == ["addressed", "unclear", "unclear"] and r["items"][1]["note"]
    from studybudd.pipeline import heuristic_deliverables
    assert len(heuristic_deliverables("Q1. one\nQ2. two\nQ3. three\nQ4. four\nQ5. five")) == 5
    assert len(heuristic_deliverables("1. A true/false list\n2. Path 1\n3. Path 2\n4. Path 3\n5. Path 4")) == 5


def test_solution_keys_in_other_wordings_are_withheld():
    from studybudd.docs import DocStore
    from studybudd.dijkstra import parse_graph
    from studybudd.ground import ground
    g, _ = parse_graph("source: g\ng-h 4\ng-i 2\nh-i 1\nh-j 5\ni-j 8\ni-k 10\nj-k 2\nj-l 6\nk-l 3")
    keys = ["The forwarding table at g is: h -> i, i -> i, j -> i, k -> i, l -> i. forwarding table next hop least-cost-path tree",
            "forwarding table next hop least-cost-path tree: the cost to l is 13 and the cost to k is 10",
            "# forwarding table next hop least-cost-path tree\\ndef f():\\n    return {'h': 'i', 'i': 'i', 'j': 'i'}"]
    for t in keys:
        d = DocStore(":memory:")
        d.add_document("T", "key.md", t.encode())
        assert ground(d, "T", "forwarding table next hop least-cost-path tree", g, k=2) == [], t
    lecture = "A forwarding table lists, for each destination, the next hop on the least-cost-path tree. Example: destination x goes via y."
    d = DocStore(":memory:")
    d.add_document("T", "lec.md", lecture.encode())
    assert len(ground(d, "T", "forwarding table next hop least-cost-path tree", g, k=2)) == 1
