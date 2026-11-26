"""Quality gate for the question bank. Runs in CI on every push."""
import json
import pathlib
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "scripts"))
import py_grader  # noqa: E402
import sql_grader  # noqa: E402
from build import load_bank  # noqa: E402

BANK = load_bank()
VARIANTS = [(c, i, v) for c in BANK for i, v in enumerate(c["variants"])]
ids = lambda cases: [f"{c['id']}[{i}]" for c, i, _ in cases]  # noqa: E731


def test_ids_unique():
    seen = [c["id"] for c in BANK]
    assert len(seen) == len(set(seen))


@pytest.mark.parametrize("c,i,v", VARIANTS, ids=ids(VARIANTS))
def test_shape(c, i, v):
    assert len(c["variants"]) >= 2, "each concept needs at least 2 variants"
    assert v.get("prompt") and v.get("ref")
    assert len(v["prompt"]) <= 220, "keep prompts to one or two lines"
    if c["grader"] == "python":
        assert v.get("fn") and v.get("tests")
    if c["grader"] == "claude":
        assert v.get("points"), "Claude-graded cards need key points"


SQL = [x for x in VARIANTS if x[0]["grader"] == "sql"]


@pytest.mark.parametrize("c,i,v", SQL, ids=ids(SQL))
def test_sql_reference_runs_and_returns_rows(c, i, v):
    ok, rows = sql_grader.check(v["ref"], v["ref"], v.get("ordered", False))
    assert ok and rows, "reference must run and return at least one row"


PY = [x for x in VARIANTS if x[0]["grader"] == "python"]


@pytest.mark.parametrize("c,i,v", PY, ids=ids(PY))
def test_python_reference_passes(c, i, v):
    res = json.loads(py_grader.handle(json.dumps({"code": v["ref"], "fn": v["fn"], "setup": v.get("setup", ""), "tests": v["tests"]})))
    assert res["correct"], res


# Known-wrong answers must fail: the grader has to catch the classic traps.
TRAPS = [
    ("sql-null-trap", 0, "SELECT customer_id FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM blocked_customers)"),
    ("sql-fanout", 0, """SELECT o.order_id, SUM(i.qty * i.unit_price), COALESCE(SUM(p.amount), 0) FROM orders o
        JOIN order_items i ON i.order_id = o.order_id LEFT JOIN payments p ON p.order_id = o.order_id
        WHERE o.status <> 'cancelled' GROUP BY o.order_id"""),
    ("sql-pivot", 1, "SELECT customer_id, COUNT(*), ROUND(SUM(status = 'returned') / COUNT(*), 2) FROM orders GROUP BY customer_id"),
    ("sql-nth", 0, "SELECT salary FROM (SELECT salary, RANK() OVER (ORDER BY salary DESC) r FROM employees) WHERE r = 7"),
    ("sql-scd2", 0, "SELECT o.order_id, h.segment FROM orders o JOIN customer_history h ON h.customer_id = o.customer_id WHERE h.valid_to IS NULL"),
]


@pytest.mark.parametrize("cid,i,wrong", TRAPS, ids=[t[0] for t in TRAPS])
def test_traps_are_caught(cid, i, wrong):
    v = next(c for c in BANK if c["id"] == cid)["variants"][i]
    ok, _ = sql_grader.check(wrong, v["ref"], v.get("ordered", False))
    assert not ok
