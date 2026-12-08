"""Small deterministic tools besides the Dijkstra checker."""
import ast
import math
import operator
import re

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}


def safe_eval(expr):
    """Arithmetic only: numbers, + - * / ** and parentheses. Never executes code."""
    if len(expr) > 200:
        raise ValueError("expression too long")

    def ev(n, depth=0):
        if depth > 30:
            raise ValueError("too deep")
        if isinstance(n, ast.Expression):
            return ev(n.body, depth + 1)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left, depth + 1), ev(n.right, depth + 1)
            if isinstance(n.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6):
                raise ValueError("power too large")
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand, depth + 1))
        raise ValueError("unsupported expression")

    try:
        v = ev(ast.parse(expr.replace("^", "**").replace("×", "*").replace("÷", "/"), mode="eval"))
        if isinstance(v, complex):
            raise ValueError("the result is not a real number")
        return v
    except (SyntaxError, ZeroDivisionError, OverflowError, TypeError, RecursionError, MemoryError) as e:
        raise ValueError(str(e) or type(e).__name__)


def _decimals(text):
    m = re.search(r"\.(\d+)\s*$", str(text).strip())
    return len(m.group(1)) if m else 0


def check_arithmetic(expression, claimed):
    try:
        value = safe_eval(str(expression))
        claimed_v = safe_eval(str(claimed))
    except ValueError as e:
        return {"status": "cannot_verify", "reason": str(e)}
    try:
        if not (math.isfinite(value) and math.isfinite(claimed_v)):
            return {"status": "cannot_verify", "reason": "the value is too large to compare"}
        d = _decimals(claimed)
        # a student who rounds (10/3 = 3.33) is not wrong: accept the value rounded to the decimals they wrote
        ok = abs(value - claimed_v) <= (0.5 * 10 ** -d + 1e-9 if d else 1e-6 * max(1, abs(value)))
        if not ok and value != 0 and claimed_v != 0:
            ratio = abs(claimed_v / value)
            if any(abs(ratio / 10.0 ** k - 1) < 1e-6 for k in (-12, -9, -6, -3, 3, 6, 9, 12)):
                return {"status": "cannot_verify", "reason": "the numbers match up to a power of ten (a unit change such as seconds vs microseconds); check your units"}
        return {"status": "correct" if ok else "incorrect", "secret": {"dist": ("%g" % value)}}
    except (OverflowError, TypeError, ValueError):
        return {"status": "cannot_verify", "reason": "the value is too large to compare"}
