"""One run: intake -> verify (agent if a key exists, else fixed pipeline) -> trust-labelled findings -> hints -> state."""
import re
from .dijkstra import parse_graph, parse_submission, check_table
from .hints import make_hint
from .trace import Trace
from .ground import ground, KIND_QUERY
from .review import review, model_answer


def heuristic_deliverables(problem):
    """Split on '1.' / '(a)' / bullets, even when written inline; else fall back to instruction verbs."""
    parts = re.split(r"(?:(?<=\s)|^)(?:Q\d+[.:)]?|Part\s+\d+[.:)]?|\d+[.)]|\([a-z]\)|[a-z]\)|[-*•])\s+", problem, flags=re.I)
    parts = [p.strip() for p in parts[1:] if p.strip()]
    if len(parts) >= 2:
        return [p[:120] for p in parts][:12]
    return re.findall(r"\b(?:give|find|compute|draw|show|write|list|explain)\b[^.?!\n]*", problem, re.I)[:8]


MAX_CHARS, MAX_LINE = 20000, 500


def clean_input(text):
    """Collapse runs of spaces and cap line and total length before any regex runs (quadratic backtracking on a huge line)."""
    text = str(text)[:MAX_CHARS]
    return "\n".join(re.sub(r"[ \t]{2,}", " ", ln)[:MAX_LINE] for ln in text.replace("\r", "").split("\n"))


def analyze(problem, work, student="student", session="s1", need_fwd=True, llm=None, store=None, problem_id="custom", trace=None, hint_level=1, docs=None, course=None):
    trace = trace or Trace()
    problem, work = clean_input(problem), clean_input(work)
    trace.add("input", problem_id=problem_id, student=student, problem=problem[:2000], work=work[:4000], mode="agent" if llm else "pipeline")
    report = {"findings": [], "verdict": None, "notes": [], "deliverables": [], "trace": trace.path, "mode": "pipeline"}
    graph, why = parse_graph(problem)
    report["graph_summary"] = (f"source {graph['source']}, {sum(len(v) for v in graph['adj'].values()) // 2} links, nodes {', '.join(graph['nodes'])}") if graph else None
    agent_out = None
    if llm is not None:
        from .agent import run_agent
        agent_out = run_agent(llm, problem, work, trace, need_fwd)
        if agent_out is not None:
            report["mode"] = "agent"
    dres = None
    if agent_out is not None:
        report["deliverables"] = agent_out["deliverables"]
        det = [d for d in heuristic_deliverables(problem)]
        numbered = len(re.findall(r"(?:^|\s)(?:Q\d+|Part\s+\d+|\d+[.)])\s", problem, re.I)) >= 2
        if numbered and len(det) > len(report["deliverables"]):  # the model dropped numbered parts: code counts them
            trace.add("deliverables_mismatch", model=len(report["deliverables"]), parsed=len(det))
            report["deliverables"] = det
        dres = next((r for r in agent_out["results"] if r.get("tool") == "check_dijkstra_table"), None)
        for r in agent_out["results"]:
            if r.get("tool") == "check_arithmetic":
                st = r["result"]["status"]
                report["findings"].append({"row": None, "kind": {"incorrect": "arithmetic_error", "correct": "arithmetic_verified"}.get(st, "arithmetic_unverified"),
                    "severity": {"incorrect": "error", "correct": "note"}.get(st, "unverified"), "node": None,
                    "detail": f"{r['args'].get('expression')} = {r['args'].get('claimed')}: {st}" + (f" ({r['result']['reason']})" if r["result"].get("reason") else ""), "secret": r["result"].get("secret", {}), "trust": "verified" if st != "cannot_verify" else "cannot_verify"})
        for r in agent_out["results"]:
            if r.get("tool") in ("check_dv_table", "check_as_path"):
                st, rr = r["result"]["status"], r["result"]
                if r["tool"] == "check_dv_table":
                    where = f"round {rr.get('round')}, D_{rr.get('node')}({r['args'].get('dest')})"
                    detail = f"distance-vector trace: {where} is not what the protocol gives ({rr.get('n_wrong')} of {rr.get('n_checked')} cells checked are off)" if st == "incorrect" else f"distance-vector trace: {rr.get('n_checked', 0)} cells you wrote are consistent with the protocol (only the cells you filled in were checked)" if st == "correct" else f"distance-vector trace: {rr.get('reason') or rr.get('error')}"
                    kind, node = "dv_error", rr.get("node")
                else:
                    detail = f"path {rr.get('path') or r['args'].get('path')}: " + (f"your valid/invalid call disagrees with the export rules ({'the path is valid' if rr.get('is_valid') else 'the path is invalid: ' + str(rr.get('why'))})" if st == "incorrect" else "valid/invalid call matches the export rules (preferred-ness not checked)" if st == "correct" else rr.get("reason", "cannot verify"))
                    kind, node = "aspath_error", None
                report["findings"].append({"row": None, "kind": kind if st == "incorrect" else kind.replace("_error", "_verified") if st == "correct" else kind.replace("_error", "_unverified"),
                    "severity": {"incorrect": "error", "correct": "note"}.get(st, "unverified"), "node": node, "detail": detail, "secret": {},
                    "trust": "verified" if st != "cannot_verify" else "cannot_verify"})
    if dres is None and graph is not None:  # the agent may skip the tool (or only call another one): the checker still runs
        dres = check_table(graph, parse_submission(work, graph["nodes"]), need_fwd)
        trace.add("tool_call", name="check_dijkstra_table", args={"need_forwarding": need_fwd}, result={"verdict": dres["verdict"], "n_findings": len(dres["findings"])})
    if dres is not None:
        report["findings"] += dres["findings"]
        report["verdict"] = dres["verdict"]
        if report["verdict"] == "valid" and any(f["kind"] == "arithmetic_error" for f in report["findings"]):
            report["verdict"] = "error"  # a verified arithmetic mistake outranks a correct table
    elif graph is None:
        if any(f["kind"].startswith(("dv_", "aspath_", "arithmetic_")) for f in report["findings"]):
            report["notes"].append("A tool verified only the parts marked [verified by tool]. Anything else below is model review and may be wrong.")
        else:
            note = ("No tool in this app checks this kind of question, so nothing here is verified by a tool. "
                    "Any comments are model review and may be wrong.")
            if re.search(r"dijkstra|forwarding table|shortest[- ]path|link[- ]state|least[- ]cost", problem, re.I):
                note += f" (If this is a graph question: {why}.)"  # the graph hint only appears for questions that look like one
            report["notes"].append(note)
        report["verdict"] = "cannot_verify"
    if report["verdict"] == "cannot_verify" and any(f["kind"] in ("arithmetic_error", "dv_error", "aspath_error") for f in report["findings"]):
        report["verdict"] = "error"  # the tool did verify a mistake, even though the rest cannot be checked
    if not report["deliverables"]:
        report["deliverables"] = heuristic_deliverables(problem)
    report["review_items"] = []
    report["review_clear"] = False
    report["model_answer"] = None
    if graph is None and llm is not None:  # no tool applies: model review, clearly labelled, grounded in the class materials if any
        rp = ground(docs, course, problem[:300], None, k=2, trace=trace, kind="assignment")
        rv = review(llm, problem, work, report["deliverables"], rp, trace)
        if rv:
            report["review_items"] = rv["items"]
            n = len(rv["items"])
            report["review_summary"] = (f"Model review looked at {n} of {max(n, len(report['deliverables']))} parts: "
                                        f"{sum(i['status'] == 'addressed' for i in rv['items'])} look addressed, "
                                        f"{sum(i['status'] == 'unclear' for i in rv['items'])} unclear, {sum(i['status'] == 'missing' for i in rv['items'])} missing.")
            for f in rv["findings"]:
                if f.get("passage") is not None:
                    f["source"] = rp[f["passage"]]
            report["findings"] += rv["findings"]
            if any(f["kind"].startswith(("dv_", "aspath_")) for f in report["findings"]):  # a simulation settled that part: do not let the model second-guess it
                report["findings"] = [f for f in report["findings"] if f["kind"] != "model_concern"]
            # say so when the review found nothing to flag, without calling the work correct: no tool verified it
            report["model_answer"] = model_answer(llm, problem, trace)
            report["review_clear"] = bool(rv["items"]) and all(i["status"] == "addressed" for i in rv["items"]) and not any(
                f["kind"] in ("model_concern", "missing_deliverable") for f in report["findings"])
        from .tfcheck import parse_tf, check_tf
        tf = parse_tf(problem, work)
        if len(tf) >= 2 and docs is not None:
            t = check_tf(llm, docs, course, tf, trace)
            # the free-text review can state the right answer to a True/False item; the statement check replaces it
            report["findings"] = [f for f in report["findings"] if f["kind"] != "model_concern"] + t["findings"]
            report["tf_summary"] = t["summary"]
            report["review_clear"] = False  # the statement check reports for itself
            report["model_answer"] = None
            report["deliverables"] = [f"Statement {n}" for n, _, _ in tf]  # the code counts the statements; the model may drop one
        elif len(tf) >= 2:
            report["tf_summary"] = "True/False set detected, but no class materials are loaded, so nothing here can be checked against your slides."
    # tag trust
    for f in report["findings"]:
        f.setdefault("trust", "verified")
    errors = sorted([f for f in report["findings"] if f["severity"] == "error"], key=lambda f: f["kind"] == "arithmetic_error")  # table errors first
    omissions = [f for f in report["findings"] if f["severity"] == "omission"]
    report["review_notes"] = [f for f in report["findings"] if f["severity"] == "review"]
    first = errors[0] if errors else None
    report["first_error"] = first
    report["echo"] = None
    if first and isinstance(first.get("row"), int) and first.get("node") and graph is not None:
        sub = parse_submission(work, graph["nodes"])
        row = next((r for r in sub["rows"] if r["index"] == first["row"]), None)
        c = row["cells"].get(first["node"]) if row else None
        if isinstance(c, tuple):
            d, pred = c
            report["echo"] = {"row": first["row"], "node": first["node"], "text": ("inf" if d == float("inf") else "%g" % d) + (f",{pred}" if pred else "")}
    report["omissions"] = omissions
    report["label_notes"] = [f for f in report["findings"] if f["severity"] == "note" and f["kind"] == "label_rebuilt"]
    report["verified_ok"] = [f for f in report["findings"] if f["kind"] == "arithmetic_verified"]
    report["tool_notes"] = [f["detail"] for f in report["findings"] if f["kind"] in ("dv_verified", "aspath_verified")]
    report["unverified"] = [f for f in report["findings"] if f["severity"] == "unverified"]
    def _src(f):
        if f["kind"].startswith("arithmetic"):
            return []  # arithmetic mistakes are not a course-topic question; do not retrieve unrelated slides
        q = KIND_QUERY.get(f["kind"]) or problem[:300]
        return ground(docs, course, q, graph, k=2, trace=trace, kind=f["kind"])
    report["sources"] = _src(first) if first else []
    report["omission_sources"] = [_src(o) for o in omissions]
    report["related"] = ground(docs, course, problem[:300], graph, k=2, trace=trace, kind="assignment") if (docs and report["verdict"] == "cannot_verify") else []
    report["hint"] = make_hint(first, hint_level, llm, trace, report["sources"], src=(graph or {}).get("source")) if first else None
    report["omission_hints"] = [make_hint(o, 1, None, src=(graph or {}).get("source")) for o in omissions]
    if store is not None:
        for f in report["findings"]:
            if f["severity"] in ("error", "omission") and f.get("trust") == "verified":
                store.log(student, session, problem_id, f["kind"])
        trace.add("state_update", student=student, logged=[f["kind"] for f in report["findings"] if f["severity"] in ("error", "omission") and f.get("trust") == "verified"])
    trace.add("report", verdict=report["verdict"], first_error=first and first["kind"], hint=report["hint"], n_omissions=len(omissions))
    return report
