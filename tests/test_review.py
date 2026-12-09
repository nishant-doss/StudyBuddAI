import json
import os
import tempfile
from studybudd.pipeline import analyze
from studybudd.review import review
from studybudd.store import Store
from studybudd.trace import Trace

TCP = "1. Explain how TCP slow start works.\n2. State the congestion window after 3 RTTs."
WORK = "Slow start doubles the congestion window every RTT until it reaches the threshold."


class Fake:
    def __init__(self, reply):
        self.reply = reply

    def generate(self, contents, system=None, tools=None, force_tool=False, json_mode=False):
        return {"parts": [{"text": json.dumps(self.reply) if json_mode else "ok"}]}


def test_missing_part_is_named_and_labelled_model_review():
    fake = Fake({"items": [{"requirement": "Explain how TCP slow start works.", "status": "addressed", "evidence": "doubles the congestion window every RTT"},
                           {"requirement": "State the congestion window after 3 RTTs.", "status": "missing", "evidence": ""}], "concerns": []})
    r = review(fake, TCP, WORK, ["Explain how TCP slow start works.", "State the congestion window after 3 RTTs."])
    kinds = [(f["kind"], f["trust"]) for f in r["findings"]]
    assert kinds == [("missing_deliverable", "model_review")]


def test_fabricated_quote_and_fake_evidence_are_rejected():
    fake = Fake({"items": [{"requirement": "Explain how TCP slow start works.", "status": "addressed", "evidence": "TCP triples the window"}],
                 "concerns": [{"quote": "the window grows linearly in slow start", "issue": "wrong growth", "passage": None}]})
    r = review(fake, TCP, WORK, ["Explain how TCP slow start works."])
    assert r["items"][0]["status"] == "unclear" and r["findings"] == []


def test_missing_claim_downgraded_when_work_already_covers_it():
    fake = Fake({"items": [{"requirement": "Explain slow start doubles congestion window", "status": "missing", "evidence": ""}], "concerns": []})
    r = review(fake, TCP, WORK, ["Explain slow start doubles congestion window"])
    assert r["items"][0]["status"] == "unclear" and r["findings"] == []


def test_real_concern_with_real_quote_is_kept():
    fake = Fake({"items": [], "concerns": [{"quote": "doubles the congestion window every RTT", "issue": "check this against the lecture on growth after the threshold", "passage": None}]})
    r = review(fake, TCP, WORK, ["x"])
    assert r["findings"][0]["severity"] == "review" and r["findings"][0]["trust"] == "model_review"


def test_bad_json_means_no_review_not_a_crash():
    class Bad:
        def generate(self, *a, **k):
            return {"parts": [{"text": "not json"}]}
    assert review(Bad(), TCP, WORK, ["x"]) is None


def test_pipeline_keeps_verdict_cannot_verify_and_does_not_log_model_guesses():
    fake = Fake({"items": [{"requirement": "State the congestion window after 3 RTTs", "status": "missing", "evidence": ""}], "concerns": []})
    d = tempfile.mkdtemp()
    st = Store(os.path.join(d, "s.db"))
    r = analyze(TCP, WORK, student="x", llm=fake, store=st, trace=Trace(d))
    assert r["verdict"] == "cannot_verify" and r["first_error"] is None
    assert [o["trust"] for o in r["omissions"]] == ["model_review"]
    assert st.weak_spots("x") == []


def test_correct_arithmetic_is_shown_as_verified_not_as_a_problem():
    class Calc:
        def generate(self, contents, system=None, tools=None, force_tool=False, json_mode=False):
            if json_mode:
                return {"parts": [{"text": json.dumps({"items": [], "concerns": []})}]}
            last = contents[-1]["parts"][0]
            if "functionResponse" in last:
                return {"parts": [{"text": "done"}]}
            return {"parts": [{"functionCall": {"name": "check_arithmetic", "args": {"expression": "2**3", "claimed": "8"}}}]}
    r = analyze("State 2^3.", "2^3 = 8", llm=Calc(), trace=Trace(tempfile.mkdtemp()))
    assert [v["kind"] for v in r["verified_ok"]] == ["arithmetic_verified"] and r["unverified"] == [] and r["first_error"] is None


class Scripted:
    """Fake agent LLM: replays the given list of tool-call turns, then answers."""
    def __init__(self, turns):
        self.turns = list(turns)
        self.seen = []

    def text(self, prompt, **kw):
        return "Look at that entry again."

    def generate(self, contents, system=None, tools=None, force_tool=False, json_mode=False):
        if json_mode:
            return {"parts": [{"text": json.dumps({"items": [], "concerns": []})}]}
        self.seen.append(contents[-1]["parts"][0])
        if self.turns:
            return {"parts": [{"functionCall": c} for c in self.turns.pop(0)]}
        return {"parts": [{"text": "done"}]}


def _run(problem, work, turns, need_fwd=True):
    llm = Scripted(turns)
    return analyze(problem, work, llm=llm, need_fwd=need_fwd, trace=Trace(tempfile.mkdtemp())), llm


def test_invented_arithmetic_expression_is_rejected_with_an_actionable_error():
    r, llm = _run("State the window after 3 RTTs.", "it is 2, 4, then 8 (2^3 = 8).",
                  [[{"name": "check_arithmetic", "args": {"expression": "1*2*2*2", "claimed": "8"}}]])
    assert r["verified_ok"] == [] and r["unverified"] == []
    err = llm.seen[-1]["functionResponse"]["response"]["error"]
    assert "does not appear in the student's work" in err and "15*4+6" in err


def test_copied_equation_is_checked():
    r, _ = _run("State the window after 3 RTTs.", "it is 8 (2^3 = 8).",
                [[{"name": "check_arithmetic", "args": {"expression": "2^3", "claimed": "8"}}]])
    assert [v["kind"] for v in r["verified_ok"]] == ["arithmetic_verified"]


def test_arithmetic_error_alone_gives_verdict_error_and_a_visible_first_error():
    r, _ = _run("Total packets?", "15*4+6 = 70", [[{"name": "check_arithmetic", "args": {"expression": "15*4+6", "claimed": "70"}}]])
    assert r["verdict"] == "error" and r["first_error"]["kind"] == "arithmetic_error"
    assert r["sources"] == [] and r["hint"]["text"] == "Recheck that calculation step by step."


def test_arithmetic_error_outranks_a_correct_table():
    work = open(os.path.join(os.path.dirname(__file__), "..", "eval", "fixtures", "case1.txt")).read() + "\ntotal: 1 + 1 + 2 = 5"
    problem = "Run Dijkstra from u and give the table. Then compute the path cost.\nsource: u\nu-v 2\nu-x 1\nu-w 5\nv-x 2\nv-w 3\nx-w 3\nx-y 1\nw-y 1\nw-z 5\ny-z 2"
    r, _ = _run(problem, work, [[{"name": "check_dijkstra_table", "args": {}}, {"name": "check_arithmetic", "args": {"expression": "1+1+2", "claimed": "5"}}]])
    assert r["verdict"] == "error" and r["first_error"]["kind"] == "arithmetic_error"


def test_need_forwarding_comes_from_the_app_not_from_the_model():
    problem = "Run Dijkstra from u.\nsource: u\nu-v 2\nu-x 1\nv-x 2"
    r, _ = _run(problem, "N' | v | x\nu | 2,u | 1,u\nux | 2,u |\nuxv | | \n", [[{"name": "check_dijkstra_table", "args": {"need_forwarding": False}}]], need_fwd=True)
    assert any(f["kind"] == "missing_forwarding_table" for f in r["findings"])


def test_unknown_tool_error_lists_valid_tools():
    _, llm = _run("x", "y", [[{"name": "delete_everything", "args": {}}]])
    assert "check_dijkstra_table" in llm.seen[-1]["functionResponse"]["response"]["error"]


DV_PROBLEM = ("Distance vector, rounds. Link S-a 1, a-b 1, b-c 1, a-c 5. Destination S. The link S-a fails. No poison reverse. "
              "Fill D_a(S), D_b(S), D_c(S) for rounds 1 and 2.")


def test_dv_tool_flags_wrong_cell_without_revealing_value_and_rejects_invented_edges():
    work = "round 1: a=3 b=2 c=3\nround 2: a=3 b=9 c=3"
    cells = ["1,a,3", "1,b,2", "1,c,3", "2,a,3", "2,b,9", "2,c,3"]
    args = {"edges": ["S-a 1", "a-b 1", "b-c 1", "a-c 5"], "dest": "S", "failed_link": "S-a", "poison_reverse": False, "cells": cells}
    r, llm = _run(DV_PROBLEM, work, [[{"name": "check_dv_table", "args": args}]])
    fe = r["first_error"]
    assert fe["kind"] == "dv_error" and fe["node"] == "b" and "round 2" in fe["detail"]
    assert "4" not in r["hint"]["text"]
    bad = dict(args, edges=["S-a 1", "a-z 1"])
    r2, llm2 = _run(DV_PROBLEM, work, [[{"name": "check_dv_table", "args": bad}]])
    assert "error" in llm2.seen[-1]["functionResponse"]["response"] and r2["first_error"] is None


def test_as_path_tool_checks_only_the_valid_invalid_call():
    prob = "Relationships: c1 is a customer of p, p and q are peers, q and r are peers. Is the path p q r valid or invalid?"
    r, _ = _run(prob, "p q r: valid", [[{"name": "check_as_path", "args": {"relationships": ["c1>p", "p~q", "q~r"], "path": "p q r", "claimed": "valid"}}]])
    assert r["first_error"]["kind"] == "aspath_error" and "invalid" in r["first_error"]["detail"]
    r, _ = _run(prob, "p q r: invalid", [[{"name": "check_as_path", "args": {"relationships": ["c1>p", "p~q", "q~r"], "path": "p q r", "claimed": "invalid"}}]])
    assert r["first_error"] is None and r["verdict"] != "error"


class _Docs:
    def __init__(self, text):
        self.text = text

    def search(self, q, course, k=3, **kw):
        return [{"doc": "lec.pdf", "label": "slide 4", "text": self.text, "excerpt": self.text[:80], "score": 1.0}]


class _TF:
    def __init__(self, stance, quote):
        self.r = {"stance": stance, "quote": quote, "verdict": "false" if stance == "contradicts" else "true"}

    def generate(self, contents, system=None, tools=None, force_tool=False, json_mode=False):
        return {"parts": [{"text": json.dumps(self.r)}]}


def test_tf_flags_only_answers_a_slide_contradicts_and_quote_must_be_real():
    from studybudd.tfcheck import parse_tf, check_tf
    prob = "True or False. 1. Cats can fly. 2. Water is wet."
    items = parse_tf(prob, "1. True\n2. False")
    assert [(n, a) for n, _, a in items] == [(1, "true"), (2, "false")]
    docs = _Docs("Cats cannot fly because they have no wings at all.")
    out = check_tf(_TF("contradicts", "cats cannot fly"), docs, None, items)
    assert out["n"] == 2 and len(out["findings"]) == 1 and out["findings"][0]["quote"].startswith("1.")  # answer True vs slide says false; answer False is not flagged
    fake = check_tf(_TF("contradicts", "this quote is invented"), docs, None, items)
    assert fake["findings"] == [] and "could not be checked" in fake["summary"]
    assert parse_tf("Explain slow start. 1. why 2. how", "1. True") == []  # not a T/F assignment


def test_tf_flag_needs_the_second_call_to_agree():
    from studybudd.tfcheck import parse_tf, check_tf
    items = parse_tf("True or False. 1. Cats can fly. 2. Water is wet.", "1. True\n2. False")
    class Split(_TF):
        def generate(self, contents, system=None, tools=None, force_tool=False, json_mode=False):
            self.r["verdict"] = "unclear"
            return super().generate(contents, system, tools, force_tool, json_mode)
    out = check_tf(Split("contradicts", "cats cannot fly"), _Docs("Cats cannot fly because they have no wings at all."), None, items)
    assert out["findings"] == [] and "could not be checked" in out["summary"]


def test_tf_answers_on_one_line_are_all_read():
    from studybudd.tfcheck import parse_tf
    items = parse_tf("True or False. 1. A. 2. B. 3. C.", "1. True 2. False, 3. T")
    assert [a for _, _, a in items] == ["true", "false", "true"]


def test_review_clear_is_set_only_when_every_part_is_addressed_and_nothing_flagged():
    d = tempfile.mkdtemp()
    ok = Fake({"items": [{"requirement": "Explain how TCP slow start works", "status": "addressed", "evidence": "doubles the congestion window every RTT"}], "concerns": []})
    r = analyze("1. Explain how TCP slow start works.", WORK, trace=Trace(d), llm=ok)
    assert r["verdict"] == "cannot_verify" and r["review_clear"] is True and "No tool in this app checks" in r["notes"][0]
    bad = Fake({"items": [{"requirement": "Explain how TCP slow start works", "status": "addressed", "evidence": "doubles the congestion window every RTT"}],
                "concerns": [{"quote": "doubles the congestion window every RTT", "issue": "re-check the growth rule", "passage": None}]})
    r2 = analyze("1. Explain how TCP slow start works.", WORK, trace=Trace(d), llm=bad)
    assert r2["review_clear"] is False
    missing = Fake({"items": [{"requirement": "State the congestion window after 3 RTTs.", "status": "missing", "evidence": ""}], "concerns": []})
    r3 = analyze(TCP, WORK, trace=Trace(d), llm=missing)
    assert r3["review_clear"] is False


def test_no_llm_means_no_clear_message():
    r = analyze(TCP, WORK, trace=Trace(tempfile.mkdtemp()))
    assert r["review_clear"] is False


def test_graph_hint_only_for_graph_like_questions():
    tcp = analyze(TCP, WORK, trace=Trace(tempfile.mkdtemp()))
    assert "u-v 2" not in " ".join(tcp["notes"])
    g = analyze("Run Dijkstra from g and give the forwarding table.", "x", trace=Trace(tempfile.mkdtemp()))
    assert "u-v 2" in " ".join(g["notes"])


def test_model_answer_is_independent_and_failure_safe():
    from studybudd.review import model_answer
    seen = {}

    class Rec:
        def generate(self, contents, system=None, **k):
            seen["prompt"] = contents[0]["parts"][0]["text"]
            return {"parts": [{"text": "Part 1: 12 RTTs"}]}
    assert model_answer(Rec(), TCP) == "Part 1: 12 RTTs" and WORK not in seen["prompt"]

    class Boom:
        def generate(self, *a, **k):
            from studybudd.llm import LLMError
            raise LLMError("x")
    assert model_answer(Boom(), TCP) is None


def test_pipeline_attaches_model_answer_only_when_review_ran():
    d = tempfile.mkdtemp()
    ok = Fake({"items": [], "concerns": []})
    r = analyze(TCP, WORK, trace=Trace(d), llm=ok)
    assert r["model_answer"] == "ok"
    assert analyze(TCP, WORK, trace=Trace(d))["model_answer"] is None
