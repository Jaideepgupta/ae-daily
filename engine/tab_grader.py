"""Tableau formula grader — CPython mirror of tabCheck() in web/app.js, used by CI.

A formula matches when its normalised form equals the normalised `ref` or any `accept` entry.
Normalising removes // comments, all whitespace and trailing semicolons, uppercases everything,
and turns double quotes into single quotes. `{AGG}` in accept entries expands to SUM/MIN/MAX/AVG.
"""
import re

AGGS = ["SUM", "MIN", "MAX", "AVG"]


def norm(s):
    s = re.sub(r"//[^\n]*", "", s or "")
    s = s.replace('"', "'")
    s = re.sub(r"\s+", "", s)
    return s.rstrip(";").upper()


def accepted(variant):
    out = {norm(variant["ref"])}
    for a in variant.get("accept", []):
        for x in ([a.replace("{AGG}", g) for g in AGGS] if "{AGG}" in a else [a]):
            out.add(norm(x))
    return out


def check(answer, variant):
    if norm(answer) in accepted(variant):
        return True, []
    hints = [c["msg"] for c in variant.get("checks", []) if norm(c["has"]) not in norm(answer)]
    return False, hints
