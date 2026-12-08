"""Attempt limits. A tutor that reveals the first wrong step on every submission can be used as an oracle:
trying values until the checker is satisfied recovers the answer. Hints therefore unlock with real attempts, and
repeated checks of one assignment are capped per hour. Set STUDYBUDD_NO_LIMITS=1 only for evaluation runs."""
import hashlib
import os
import time

WINDOW = 3600
PER_STUDENT = 15   # checks of the same assignment per student per hour
PER_ASSIGNMENT = 40  # checks of the same assignment by anyone per hour


def disabled():
    return os.environ.get("STUDYBUDD_NO_LIMITS") == "1"


def assignment_key(problem):
    return hashlib.sha1(" ".join(str(problem).split()).lower().encode()).hexdigest()[:16]


def allowed_level(requested, prior_attempts):
    """Level 1 at once, level 2 after 2 earlier checks, level 3 after 4."""
    return min(max(1, int(requested)), 1 + prior_attempts // 2)


def blocked_reason(student_attempts, assignment_attempts):
    if student_attempts >= PER_STUDENT:
        return (f"You have checked this assignment {student_attempts} times in the last hour. "
                "Step away, re-read the lecture slides on the algorithm, and try again later.")
    if assignment_attempts >= PER_ASSIGNMENT:
        return "This assignment has been checked very many times in the last hour. Please try again later."
    return None


def normalize_student(name):
    return " ".join(str(name).split()).casefold() or "student"
