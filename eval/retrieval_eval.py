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
FWD = {"14-intra-domain-routing-protocols, slide 7", "13-routing-fundamentals, slide 3", "13-routing-fundamentals, slide 8"}
RELEVANT = {"2": TABLE, "5": TABLE, "7": TABLE, "B": TABLE, "4": FWD, "A": FWD}
WITHHELD = {"2", "7"}  # d1 is the lecture's own example: the relevant slide must not be shown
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
        p3_ok.append(cid) if not shown else None
    else:
        p2_ok.append(cid) if good else None
    print(f"case {cid:>2}: shown={shown}  irrelevant={bad}")
print(f"\nP1 cases showing an irrelevant source: {len(irrelevant_cases)} {irrelevant_cases}   (target 0)")
print(f"P2 cases 4,5,A,B still showing a relevant slide: {len(p2_ok)}/4 {sorted(p2_ok)}   (target 4/4)")
print(f"P3 cases 2,7 showing nothing: {len(p3_ok)}/2 {sorted(p3_ok)}   (target 2/2)")
