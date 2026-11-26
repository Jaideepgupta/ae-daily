"""CPython mirror of the in-app SQL grader (web/app.js: sqlCheck) used by CI.

Both normalise every value the same way (floats rounded to 2 dp, integral floats as ints,
then stringified) and compare result sets as multisets unless the card says ordered.
"""
import json
import pathlib
import sqlite3

SEED = (pathlib.Path(__file__).resolve().parent.parent / "data" / "seed.sql").read_text()


def fresh():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SEED)
    conn.execute("PRAGMA query_only = ON")
    return conn


def norm(v):
    if isinstance(v, float):
        v = round(v, 2)
        if v == int(v):
            v = int(v)
    return None if v is None else str(v)


def run(conn, sql):
    cur = conn.execute(sql.strip().rstrip(";"))
    return [d[0] for d in cur.description or []], [[norm(x) for x in row] for row in cur.fetchall()]


def check(user_sql, ref_sql, ordered=False):
    conn = fresh()
    ec, er = run(conn, ref_sql)
    uc, ur = run(conn, user_sql)
    if len(uc) != len(ec):
        return False, er
    key = json.dumps
    a, b = (ur, er) if ordered else (sorted(ur, key=key), sorted(er, key=key))
    return a == b, er
