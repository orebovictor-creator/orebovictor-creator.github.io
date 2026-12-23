"""SQLite keeps every clean line. It is also the memory of which spelling is which customer."""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path

SQL = Path(__file__).resolve().parents[1] / "sql"
COLUMNS = ["month", "bill", "country", "cargo_type", "commodity", "spelling", "key", "customer",
           "tonnes", "teu"]


def open_db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS lines (month TEXT, bill TEXT, country TEXT, cargo_type TEXT, "
               "commodity TEXT, spelling TEXT, key TEXT, customer TEXT, tonnes REAL, teu INTEGER)")
    return db


def shift(month: str, by: int) -> str:
    d = dt.date.fromisoformat(month + "-01")
    y, m = divmod(d.year * 12 + d.month - 1 + by, 12)
    return f"{y}-{m + 1:02d}"


def query(db, name: str, month: str) -> list[sqlite3.Row]:
    sql = (SQL / f"{name}.sql").read_text(encoding="utf-8")
    return db.execute(sql, {"month": month, "previous": shift(month, -1),
                            "three_back": shift(month, -3)}).fetchall()


def master(db, month: str) -> dict:
    out: dict = {}
    for r in query(db, "names_so_far", month):
        out.setdefault(r["country"], {})[r["key"]] = {"name": r["customer"], "lines": r["lines"]}
    return out


def save_month(db, month: str, lines: list[dict]) -> None:
    """Running a month again replaces it, so nothing is counted twice."""
    with db:
        db.execute("DELETE FROM lines WHERE month = ?", (month,))
        db.executemany(f"INSERT INTO lines VALUES ({','.join('?' * len(COLUMNS))})",
                       [[r[c] for c in COLUMNS] for r in lines])
