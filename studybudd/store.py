"""Persistent state: a per-student log of mistakes that changes what practice is recommended."""
import sqlite3
import time
from collections import Counter

NOT_LOGGED = {"unreadable_table", "unreadable_cell", "unsupported_negative_costs", "no_rows"}


class Store:
    def __init__(self, path="studybudd.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS events(
            student TEXT, session TEXT, problem TEXT, kind TEXT, ts REAL,
            UNIQUE(student, session, problem, kind))""")

    def log(self, student, session, problem, kind):
        if kind in NOT_LOGGED:
            return
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)", (student, session, problem, kind, time.time()))

    def weak_spots(self, student):
        """(kind, count, distinct sessions); recurring across sessions ranks first."""
        return self.db.execute(
            """SELECT kind, COUNT(*), COUNT(DISTINCT session) FROM events WHERE student=?
               GROUP BY kind ORDER BY COUNT(DISTINCT session) DESC, COUNT(*) DESC, MAX(ts) DESC""", (student,)).fetchall()

    def recommend(self, student, bank, k=3):
        spots = self.weak_spots(student)
        if not spots:
            return bank[:k]
        weight = {kind: sessions * 10 + n for kind, n, sessions in spots}
        seen = Counter(r[0] for r in self.db.execute("SELECT problem FROM events WHERE student=?", (student,)))
        top = spots[0][0]

        def rank(p):
            t = p.get("targets", [])
            return (top not in t, -sum(weight.get(x, 0) for x in t), seen[p["id"]], p["id"])
        return sorted(bank, key=rank)[:k]
