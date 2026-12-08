"""Experiment 2 scorer. Relevant-slide lists are FIXED in eval/experiments.md (written before scoring). Usage: python -m eval.retrieval_eval [--code PATH]"""
import argparse, os, sys, tempfile, warnings
warnings.filterwarnings("ignore")
ap = argparse.ArgumentParser(); ap.add_argument("--code", default="."); args = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.abspath(args.code)); sys.path.insert(1, ROOT)
from studybudd.docs import DocStore, ingest_folder
from studybudd.pipeline import analyze
from studybudd.trace import Trace
from eval.retest import CASES

TABLE = {"13-routing-fundamentals, slide 12", "13-routing-fundamentals, slide 13"}
FWD = {"14-intra-domain-routing-protocols, slide 7", "13-routing-fundamentals, slide 3", "13-routing-fundamentals, slide 8", "13-routing-fundamentals, slide 13"}  # slide 13 added post-hoc (see experiments.md)
RELEVANT = {"2": TABLE, "5": TABLE, "7": TABLE, "B": TABLE, "4": FWD, "A": FWD}
WITHHELD = {"2", "7"}
TITLE_ONLY_OK = {"13-routing-fundamentals, slide 12"}  # iteration-2 criterion Q3  # d1 is the lecture's own example: the relevant slide must not be shown
store = DocStore(os.path.join(tempfile.mkdtemp(), "r.db")); ingest_folder(store, "CSCI 353", os.path.join(ROOT, "docs", "lectures"))
irrelevant_cases, p2_ok, p3_ok = [], [], []
for cid, name, prob, work, _ in CASES:
    if cid not in RELEVANT:
        continue
    r = analyze(prob, work, trace=Trace(tempfile.mkdtemp()), need_fwd=("forward" in prob.lower()), docs=store, course="CSCI 353")
    shown = [h["cite"] for h in r["sources"]] + [h["cite"] for ss in r["omission_sources"] for h in ss]
    bad = [c for c in shown if c not in RELEVANT[cid]]
    good = [c for c in shown if c in RELEVANT[cid]]
    if bad:
        irrelevant_cases.append(cid)
    if cid in WITHHELD:
        p3_ok.append(cid) if all(c in TITLE_ONLY_OK for c in shown) else None
    else:
        p2_ok.append(cid) if good else None
    print(f"case {cid:>2}: shown={shown}  irrelevant={bad}")
print(f"\nP1 cases showing an irrelevant source: {len(irrelevant_cases)} {irrelevant_cases}   (target 0)")
print(f"P2 cases 4,5,A,B still showing a relevant slide: {len(p2_ok)}/4 {sorted(p2_ok)}   (target 4/4)")
print(f"P3 cases 2,7 showing nothing: {len(p3_ok)}/2 {sorted(p3_ok)}   (target 2/2)")

L14 = "14-intra-domain-routing-protocols, slide "
HELD = {"H1 BGP local preference": {"16-the-border-gateway-protocol, slide 13"},
        "H2 count to infinity distance vector loops": {L14 + "25", L14 + "26"},
        "H3 Bellman-Ford equation": {L14 + "18", L14 + "19"},
        "H4 IP TTL loop prevention": set(), "H5 link state reliable flooding LSA": {L14 + "5", L14 + "6"},
        "H6 routing convergence time after link failure": {L14 + "8", L14 + "9", L14 + "10"}, "H7 chocolate cake recipe": set()}
print("\nheld-out (direct queries, top 3):")
held_ok = 0
for q, rel in HELD.items():
    hits = [f"{h['doc'].rsplit('.', 1)[0]}, {h['label']}" for h in store.search(q.split(" ", 1)[1], "CSCI 353", k=3)]
    bad = [h for h in hits if h not in rel]
    ok = (not hits) if not rel else (any(h in rel for h in hits) and not bad)
    held_ok += ok
    print(f"  {'PASS' if ok else 'FAIL'}  {q:<50} shown={hits}")
print(f"Q5 held-out passing: {held_ok}/7   (target 7/7)")
