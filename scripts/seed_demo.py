"""Seed a demo student so the memory demo works without three live sessions.

    python -m scripts.seed_demo            # adds student "demo" with 3 past sessions
    python -m scripts.seed_demo --reset    # removes the demo rows again (other students untouched)

Everything here is invented demo data: the same mistake (a relaxation error, keeping the old cost) in three
different sessions on three problems, plus one wrong forwarding entry. In the app, set Student name = demo.
"""
import sys
from studybudd.store import Store

DEMO = "demo"
EVENTS = [("s1", "d1", "relaxation_error"), ("s2", "d2", "relaxation_error"), ("s3", "d3", "relaxation_error"), ("s3", "d5", "wrong_forwarding")]

if __name__ == "__main__":
    s = Store()
    if "--reset" in sys.argv:
        with s.db:
            s.db.execute("DELETE FROM events WHERE student=?", (DEMO,))
        print("demo rows removed")
    else:
        for sess, prob, kind in EVENTS:
            s.log(DEMO, sess, prob, kind)
        print("seeded", DEMO, "->", s.weak_spots(DEMO))
