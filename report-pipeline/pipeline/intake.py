"""Read one raw manifest: standardise it and list every line left out, with the reason."""
from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

from .names import key, shown

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["bill_of_lading", "arrival_date", "consignee", "notify_party", "destination",
            "description", "teu", "gross_weight_kg"]


class Stop(Exception):
    """A problem the person running the pipeline has to fix."""


def _table(name: str) -> list[dict]:
    with open(ROOT / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def parse_date(text: str) -> dt.date | None:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%y"):
        try:
            return dt.datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            pass
    return None


def read(path: Path, month: str) -> tuple[list[dict], list[dict], int]:
    """Returns (clean lines, excluded lines, number of rows in the file)."""
    if not path.exists():
        raise Stop(f"No raw file for {month}: expected {path}")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise Stop(f"{path.name} is missing columns: {', '.join(missing)}")
        rows = list(reader)

    destinations = {d["typed"]: d["country"] for d in _table("destinations.csv")}
    commodities = _table("commodities.csv")
    lines, excluded, seen = [], [], set()
    for r in rows:
        identity = tuple(r.values())
        date = parse_date(r["arrival_date"])
        country = destinations.get(r["destination"].strip().upper())
        try:
            kg = float(r["gross_weight_kg"].replace(",", "") or 0)
            teu = int(r["teu"] or 0)
        except ValueError:
            kg, teu = 0, 0
        reason = ("same line sent twice" if identity in seen
                  else "no weight" if kg <= 0
                  else "date not readable" if date is None
                  else "date outside the month" if f"{date:%Y-%m}" != month
                  else "destination not recognised" if country is None
                  else None)
        seen.add(identity)
        if reason:
            excluded.append({**r, "reason": reason})
            continue
        buyer = r["consignee"]
        if buyer.upper().startswith(("TO ORDER", "TO THE ORDER")):
            buyer = r["notify_party"]                # the bank holds title, the buyer is notified
        words = r["description"].upper()
        lines.append({
            "month": month, "bill": r["bill_of_lading"], "country": country,
            "cargo_type": "Containerised" if teu > 0 else "Conventional",
            "commodity": next((c["group"] for c in commodities if c["keyword"] in words), "Unclassified"),
            "spelling": shown(buyer), "key": key(buyer),
            "tonnes": kg / 1000, "teu": teu,
        })
    return lines, excluded, len(rows)
