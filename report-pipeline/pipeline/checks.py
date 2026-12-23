"""PASS / FAIL. Reads the raw file and the finished report again and reconciles them.

It deliberately does not reuse the intake code, so a mistake there cannot hide itself.
It proves that no rows, tonnes or TEUs went missing. It does not judge customer names.
"""
from __future__ import annotations

import csv
from pathlib import Path

import openpyxl


def _number(text) -> float:
    try:
        return float(str(text or 0).replace(",", ""))
    except ValueError:
        return 0.0


def check(raw: Path, report: Path, db, month: str) -> list[tuple[str, bool, str]]:
    with open(raw, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    wb = openpyxl.load_workbook(report, read_only=True)

    def sheet(name):
        it = wb[name].iter_rows(values_only=True)
        head = next(it)
        return [dict(zip(head, r)) for r in it]

    kept, left = sheet("Data"), sheet("Left out")
    db_n, db_t, db_u = db.execute("SELECT COUNT(*), TOTAL(tonnes), TOTAL(teu) FROM lines WHERE month = ?",
                                  (month,)).fetchone()
    raw_t = sum(_number(r["gross_weight_kg"]) for r in rows) / 1000
    out_t = sum(_number(r.get("gross_weight_kg")) for r in left) / 1000
    raw_u = sum(_number(r["teu"]) for r in rows)
    out_u = sum(_number(r.get("teu")) for r in left)
    kept_t = sum(r["Tonnes"] for r in kept)
    kept_u = sum(r["TEUs"] for r in kept)
    repeats = len(rows) - len({tuple(r.values()) for r in rows})
    nameless = sum(1 for r in kept if not r["Customer"])
    wb.close()

    return [
        ("Every raw row is in the report or in 'Left out'", len(rows) == len(kept) + len(left),
         f"{len(rows):,} = {len(kept):,} + {len(left):,}"),
        ("Tonnes: raw file less left out = report = database",
         abs(raw_t - out_t - kept_t) < 0.01 and abs(kept_t - db_t) < 0.01,
         f"{raw_t - out_t:,.1f} / {kept_t:,.1f} / {db_t:,.1f}"),
        ("TEUs: raw file less left out = report = database",
         raw_u - out_u == kept_u == db_u, f"{raw_u - out_u:,.0f} / {kept_u:,.0f} / {db_u:,.0f}"),
        ("Report and database have the same number of lines", len(kept) == db_n, f"{len(kept):,} / {db_n:,}"),
        ("Every repeated row was caught", repeats == sum(r.get("reason") == "same line sent twice" for r in left),
         f"{repeats} repeats in the raw file"),
        ("Every line has a customer", nameless == 0, f"{nameless} without"),
    ]


def as_text(month: str, results: list) -> str:
    lines = [f"CHECK {month}"]
    lines += [f"{'PASS' if ok else 'FAIL'}  {name}  ({detail})" for name, ok, detail in results]
    failed = sum(not ok for _, ok, _ in results)
    lines.append("RESULT: ALL CHECKS PASSED" if not failed else
                 f"RESULT: {failed} CHECK(S) FAILED - do not send this report yet")
    return "\n".join(lines)
