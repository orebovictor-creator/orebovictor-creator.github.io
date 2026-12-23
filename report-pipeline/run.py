"""Monthly cargo report pipeline (demo on made-up data).

    python run.py prepare --month 2026-11    STEP 1: clean the file, write the names to check
    (open output/2026-11/check_names.xlsx, fix names in the yellow column, save)
    python run.py build --month 2026-11      STEP 2: report, checks, dashboard
    python run.py demo                       make the invented data and run all months
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

from pipeline import checks, dashboard, report, review, store
from pipeline.intake import Stop, read

ROOT = Path(__file__).resolve().parent


def raw_file(month: str) -> Path:
    return ROOT / "data" / "raw" / f"{month}.csv"


def prepare(db, month: str, out: Path):
    lines, excluded, n = read(raw_file(month), month)
    proposals = review.propose(lines, store.master(db, month))
    names = out / month / "check_names.xlsx"
    if names.exists():
        shutil.copy2(names, names.with_name("check_names_previous.xlsx"))
    review.write_review(names, proposals)
    flagged = sum(p["why"] == "check" for p in proposals)
    print(f"{month}: {n:,} rows read, {len(excluded)} left out, {flagged} names to check -> {names}")
    return lines, excluded, proposals


def build(db, month: str, out: Path, prepared=None) -> bool:
    if prepared:
        lines, excluded, proposals = prepared
    else:
        lines, excluded, _ = read(raw_file(month), month)
        proposals = review.propose(lines, store.master(db, month))
    fixes = review.read_corrections(out / month / "check_names.xlsx")
    review.apply(lines, proposals, fixes)
    store.save_month(db, month, lines)
    book = out / month / f"cargo_report_{month}.xlsx"
    report.write(book, db, month, lines, excluded)
    results = checks.check(raw_file(month), book, db, month)
    text = checks.as_text(month, results)
    (out / month / "checks.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    return all(ok for _, ok, _ in results)


# --------------------------------------------------------------------------- demo only
def _truth() -> dict:
    with open(ROOT / "data" / "truth.csv", newline="", encoding="utf-8") as fh:
        return {r["bill_of_lading"]: r["customer"] for r in csv.DictReader(fh)}


def _reviewer(path: Path, db, month: str, lines: list, proposals: list, truth: dict) -> int:
    """Stands in for a person: corrects only the orange rows, using the answer key."""
    import openpyxl
    owner: dict[str, Counter] = defaultdict(Counter)
    for bill, customer in db.execute("SELECT bill, customer FROM lines WHERE month <> ?", (month,)):
        owner[customer][truth[bill]] += 1
    group: dict[tuple, Counter] = defaultdict(Counter)
    for r in lines:
        group[(r["country"], r["key"])][truth[r["bill"]]] += 1
    for p in proposals:
        if p["why"] != "check":
            owner[p["name"]].update(group[(p["country"], p["key"])])
    wb = openpyxl.load_workbook(path)
    ws, changed = wb["Check names"], 0
    for row in ws.iter_rows(min_row=2):
        country, proposed, why, key = row[0].value, row[4].value, row[5].value, row[7].value
        if review.CODE[why] != "check":
            continue
        true = group[(country, key)].most_common(1)[0][0]
        if owner[proposed] and owner[proposed].most_common(1)[0][0] == true:
            owner[proposed].update(group[(country, key)])
            continue
        right = next((n for n, c in owner.items() if c and c.most_common(1)[0][0] == true), true)
        row[6].value = right
        owner[right].update(group[(country, key)])
        changed += 1
    wb.save(path)
    return changed


def accuracy(db, truth: dict) -> dict:
    """A line is right only if its customer holds that one company, and most of that company."""
    pairs = [(truth[bill], name) for bill, name in db.execute("SELECT bill, customer FROM lines")]
    by_true, by_name = defaultdict(Counter), defaultdict(Counter)
    for t, n in pairs:
        by_true[t][n] += 1
        by_name[n][t] += 1
    right = sum(by_true[t].most_common(1)[0][0] == n and by_name[n].most_common(1)[0][0] == t
                for t, n in pairs)
    return {"lines": len(pairs), "right": right, "share": right / len(pairs),
            "customers": len(by_name), "true_customers": len(by_true)}


def demo() -> bool:
    import make_data
    make_data.main()
    truth = _truth()
    months = [f"{m:%Y-%m}" for m in make_data.MONTHS]
    out = ROOT / "output"
    shutil.rmtree(out, ignore_errors=True)

    # first without any human review, to show what the review step is worth
    alone = store.open_db(out / "no_review.db")
    spellings = set()
    for month in months:
        lines, _, _ = read(raw_file(month), month)
        review.apply(lines, review.propose(lines, store.master(alone, month)), {})
        store.save_month(alone, month, lines)
        spellings.update((r["country"], r["spelling"]) for r in lines)
    before = accuracy(alone, truth)
    alone.close()
    (out / "no_review.db").unlink()

    db = store.open_db(out / "cargo.db")
    facts = {"months": {}, "spellings": len(spellings)}
    passed = True
    for month in months:
        lines, excluded, proposals = prepare(db, month, out)
        flagged = sum(p["why"] == "check" for p in proposals)
        fixed = _reviewer(out / month / "check_names.xlsx", db, month, lines, proposals, truth)
        passed &= build(db, month, out, (lines, excluded, proposals))
        facts["months"][month] = {"flagged": flagged, "fixed": fixed, "lines": len(lines),
                                  "left_out": dict(Counter(r["reason"] for r in excluded))}
    facts["before"], facts["after"] = before, accuracy(db, truth)
    (out / "facts.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
    dashboard.write(ROOT, db, out, facts)
    print(json.dumps({k: facts[k] for k in ("spellings", "before", "after")}, indent=1))
    return passed


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["prepare", "build", "demo"])
    ap.add_argument("--month", help="for example 2026-11")
    a = ap.parse_args()
    try:
        if a.command == "demo":
            sys.exit(0 if demo() else 1)
        if not a.month:
            raise Stop("Give the month, for example --month 2026-11")
        out = ROOT / "output"
        db = store.open_db(out / "cargo.db")
        if a.command == "prepare":
            prepare(db, a.month, out)
        else:
            ok = build(db, a.month, out)
            dashboard.write(ROOT, db, out)
            sys.exit(0 if ok else 1)
    except Stop as e:
        print(f"STOPPED: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
