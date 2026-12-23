import csv
import sys
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import checks, report, review, store            # noqa: E402
from pipeline.intake import REQUIRED, Stop, read              # noqa: E402
from pipeline.names import key, match                         # noqa: E402

KNOWN = {"ZUVANI TRADERS": {"name": "ZUVANI TRADERS (U) LTD", "lines": 200}}


def test_endings_prefixes_and_addresses_are_ignored():
    assert key("M/S Zuvani Traders (U) Limited P.O BOX 44") == key("ZUVANI TRADERS U LTD") == "ZUVANI TRADERS"


@pytest.mark.parametrize("name,lines,expected", [
    ("ZUVANI TRADRES", 2, "typo"),      # rare slip in a later word
    ("ZUVANI TRADRES", 90, "check"),    # common, so it may be a real difference
    ("ZUVANA TRADERS", 2, "check"),     # the first word differs: a person decides
    ("ZUVANI TRD", 2, "check"),         # cut short
    ("ZUVANI", 2, "check"),             # trade word left off
    ("ZUVANI MOTORS", 2, "new"),        # another business
    ("KWEZARI FOODS", 2, "new"),
])
def test_matching_rules(name, lines, expected):
    assert match(name, lines, KNOWN)[0] == expected


def line(bill, consignee="Zuvani Traders (U) Ltd", kg="12,000", teu="1", notify=None):
    return dict(zip(REQUIRED, [bill, "2026-03-04", consignee, notify or consignee, "UG",
                               "SUGAR IN BAGS", teu, kg]))


def raw_month(folder, rows):
    path = folder / "2026-03.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=REQUIRED)
        w.writeheader()
        w.writerows(rows)
    return path


ROWS = [line("A1"), line("A1"),                                  # sent twice
        line("A2", kg=""),                                       # no weight
        line("A3", consignee="TO THE ORDER OF KESTREL UNION BANK", notify="Kiltora Millers (U) Ltd"),
        line("A4", teu="0", kg="30000")]


def run_month(folder):
    raw = raw_month(folder, ROWS)
    lines, excluded, _ = read(raw, "2026-03")
    db = store.open_db(folder / "cargo.db")
    review.apply(lines, review.propose(lines, store.master(db, "2026-03")), {})
    store.save_month(db, "2026-03", lines)
    book = folder / "report.xlsx"
    report.write(book, db, "2026-03", lines, excluded)
    return raw, book, db, lines, excluded


def test_bad_lines_are_listed_and_the_bank_is_not_the_customer(tmp_path):
    _, _, _, lines, excluded = run_month(tmp_path)
    assert sorted(r["reason"] for r in excluded) == ["no weight", "same line sent twice"]
    assert {r["customer"] for r in lines} == {"ZUVANI TRADERS (U) LTD", "KILTORA MILLERS (U) LTD"}


def test_checks_pass_and_running_twice_does_not_double_count(tmp_path):
    run_month(tmp_path)
    raw, book, db, _, _ = run_month(tmp_path)
    assert all(ok for _, ok, _ in checks.check(raw, book, db, "2026-03"))
    assert db.execute("SELECT COUNT(*) FROM lines").fetchone()[0] == 3


def test_check_fails_if_the_report_is_changed(tmp_path):
    raw, book, db, _, _ = run_month(tmp_path)
    wb = openpyxl.load_workbook(book)
    wb["Data"]["F2"] = 999
    wb.save(book)
    assert not all(ok for _, ok, _ in checks.check(raw, book, db, "2026-03"))


def test_missing_column_stops_with_a_clear_message(tmp_path):
    path = tmp_path / "2026-03.csv"
    path.write_text("consignee\nX\n", encoding="utf-8")
    with pytest.raises(Stop, match="missing columns"):
        read(path, "2026-03")
