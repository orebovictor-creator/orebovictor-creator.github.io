"""One customer, many spellings.

Rules, in order:
1. Endings, addresses and prefixes are ignored ("LTD" and "LIMITED" are the same company).
2. A one-letter slip in a later word ("TRADRES") is merged if it is rare.
3. A difference in the FIRST word (ZUVANI / ZUVANA) always goes to a person, because
   that word is usually what tells two companies apart.
4. A name cut short ("ZUVANI TRD", "ZUVANI") goes to a person.
5. Anything else that only looks similar is also sent to a person.
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz
from rapidfuzz.distance import DamerauLevenshtein

ENDINGS = {"LTD", "LIMITED", "LIMTED", "CO", "COMPANY", "SPRL", "SA"}
PLACES = {"U", "UGANDA", "R", "RW", "RWANDA", "KAMPALA", "JINJA", "KIGALI", "JUBA", "BUJUMBURA"}
_PREFIX = re.compile(r"^\s*(CONSIGNEE\s*:|M/S\b|MESSRS\b\.?)\s*")
_PO_BOX = re.compile(r"\bP\.?\s?O\.?\s?BOX\b.*$")


def shown(raw: str) -> str:
    """The spelling as it would appear in a report: no prefix, no P.O. box."""
    s = _PO_BOX.sub("", _PREFIX.sub("", raw.upper()))
    s = " ".join(s.split())
    return re.sub(r"\bLIMI?TED\b|\bLIMTED\b", "LTD", s).strip(" ,.-")


def key(raw: str) -> str:
    """The part of a name that identifies the company."""
    s = shown(raw).replace("S.P.R.L", "SPRL").replace("S.A.", "SA").replace("&", " AND ")
    words = re.sub(r"[^A-Z0-9 ]+", " ", s).split()
    if words[-2:] == ["S", "A"]:
        words = words[:-2]
    while len(words) > 1 and words[-1] in ENDINGS | PLACES:
        words.pop()
    return " ".join(words)


def _one_slip(a: str, b: str) -> int | None:
    """Position of the only word that differs by one edit, else None."""
    x, y = a.split(), b.split()
    if len(x) != len(y):
        return None
    diff = [i for i, (p, q) in enumerate(zip(x, y)) if p != q]
    if len(diff) != 1:
        return None
    i = diff[0]
    if min(len(x[i]), len(y[i])) < 4 or DamerauLevenshtein.distance(x[i], y[i]) > 1:
        return None
    return i


def _short_for(a: list[str], b: list[str]) -> bool:
    """True if one name is the other cut short: "ZUVANI TRD" or "ZUVANI" for "ZUVANI TRADERS"."""
    if a[0] != b[0]:
        return False
    x, y = sorted((a[1:], b[1:]), key=lambda w: len("".join(w)))
    if not x:
        return bool(y)
    if len(x) != 1 or len(y) != 1 or x[0][0] != y[0][0] or len(x[0]) >= len(y[0]):
        return False
    rest = iter(y[0])
    return all(letter in rest for letter in x[0])


def match(k: str, lines: int, known: dict[str, dict]) -> tuple[str, str | None]:
    """Compare a new key with the customers of the same country.

    Returns ("typo" | "check" | "new", key of the customer it resembles).
    """
    near = None
    for other, info in known.items():
        word = _one_slip(k, other)
        if word is None:
            continue
        if word > 0 and lines <= max(3, info["lines"] // 10):
            return "typo", other
        near = other
    if near:
        return "check", near
    for other in known:
        if _short_for(k.split(), other.split()):
            return "check", other
    best = max(known, key=lambda o: fuzz.ratio(k.replace(" ", ""), o.replace(" ", "")), default=None)
    if best and fuzz.ratio(k.replace(" ", ""), best.replace(" ", "")) >= 85:
        return "check", best
    return "new", None
