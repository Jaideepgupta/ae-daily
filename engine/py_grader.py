"""Python-card grader. Runs in Pyodide inside the app and in CPython in CI.

handle(request_json) -> response_json, request = {kind: "py_check", code, fn, setup, tests}
Each test is {"args": "<python args>", "expect": "<python expr>"} or {"args": ..., "raises": "ErrorName"}.
"""
import contextlib
import io
import json
import math
import traceback


def _eq(a, b):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return math.isclose(float(a), float(b), rel_tol=1e-6, abs_tol=1e-6)
        except (TypeError, ValueError):
            return False
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def py_check(req):
    ns, buf = {"__name__": "__drill__"}, io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            exec(req.get("setup", ""), ns)
            exec(req["code"], ns)
    except Exception:
        tb = traceback.format_exc(limit=0).strip().splitlines()[-1]
        return {"correct": False, "feedback": f"Code didn't run: {tb}", "results": [], "stdout": buf.getvalue()}
    fn = ns.get(req["fn"])
    if not callable(fn):
        return {"correct": False, "feedback": f"Define a function named {req['fn']}.", "results": [], "stdout": buf.getvalue()}
    results = []
    for t in req["tests"]:
        call = f"{req['fn']}({t['args']})"
        try:
            with contextlib.redirect_stdout(buf):
                got = eval(call, ns)
            if "raises" in t:
                results.append({"call": call, "ok": False, "got": repr(got), "want": f"raises {t['raises']}"})
                continue
            want = eval(t["expect"], ns)
            results.append({"call": call, "ok": _eq(got, want), "got": repr(got)[:200], "want": repr(want)[:200]})
        except Exception as e:
            ok = "raises" in t and type(e).__name__ == t["raises"]
            results.append({"call": call, "ok": ok, "got": f"{type(e).__name__}: {e}"[:200],
                            "want": f"raises {t['raises']}" if "raises" in t else t.get("expect", "")})
    passed = sum(r["ok"] for r in results)
    return {"correct": passed == len(results), "feedback": f"{passed}/{len(results)} tests passed.",
            "results": results, "stdout": buf.getvalue()[-2000:]}


def handle(raw):
    req = json.loads(raw)
    try:
        return json.dumps(py_check(req))
    except Exception as e:  # never let a grader bug crash the worker
        return json.dumps({"correct": False, "feedback": f"{type(e).__name__}: {e}", "results": []})
