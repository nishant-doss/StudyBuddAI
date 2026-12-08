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
