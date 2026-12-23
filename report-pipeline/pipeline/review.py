"""STEP 1 proposes a customer for every name and writes the ones to look at into Excel.
STEP 2 reads your corrections and remembers them for next month."""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from .intake import Stop
from .names import match

HEAD = ["country", "name in the file", "lines", "tonnes", "proposed customer", "why",
        "YOUR CORRECTION", "key"]


def propose(lines: list[dict], master: dict) -> list[dict]:
    """One proposal for every (country, key) in the month. Most frequent names go first,
    so the common spelling becomes the customer's name."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in lines:
        groups[(r["country"], r["key"])].append(r)
    known = {c: dict(v) for c, v in master.items()}
    out = []
    for (country, k), rows in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0])):
        seen = known.setdefault(country, {})
        spelling = Counter(r["spelling"] for r in rows).most_common(1)[0][0]
        if k in seen:
            name, why = seen[k]["name"], "known"
            seen[k] = {"name": name, "lines": seen[k]["lines"] + len(rows)}
        else:
            why, like = match(k, len(rows), seen)
            name = seen[like]["name"] if like else spelling
            seen[k] = {"name": name, "lines": len(rows)}
        out.append({"country": country, "key": k, "spelling": spelling, "lines": len(rows),
                    "tonnes": sum(r["tonnes"] for r in rows), "name": name, "why": why})
    return out


LABEL = {"check": "looks like an existing customer - please check", "new": "new customer",
         "typo": "one-letter slip, merged", "known": "known"}
CODE = {v: k for k, v in LABEL.items()}


def write_review(path: Path, proposals: list[dict]) -> None:
    order = {"check": 0, "new": 1, "typo": 2}
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Check names"
    ws.append(HEAD)
    for p in sorted((p for p in proposals if p["why"] in order),
                    key=lambda p: (order[p["why"]], -p["tonnes"])):
        ws.append([p["country"], p["spelling"], p["lines"], round(p["tonnes"], 1), p["name"],
                   LABEL[p["why"]], None, p["key"]])
        if p["why"] == "check":
            for c in ws[ws.max_row]:
                c.fill = PatternFill("solid", fgColor="FCE4D6")
        ws.cell(ws.max_row, 7).fill = PatternFill("solid", fgColor="FFF2A8")
        ws.cell(ws.max_row, 4).number_format = "#,##0.0"
    for c in ws[1]:
        c.font = Font(name="Arial", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0E232C")
        c.alignment = Alignment(vertical="center")
    for col, width in zip("ABCDEFGH", (13, 46, 8, 11, 46, 46, 34, 4)):
        ws.column_dimensions[col].width = width
    ws.column_dimensions["H"].hidden = True
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(path)
    except PermissionError:
        raise Stop(f"{path.name} is open in Excel. Close it and run again.") from None


def read_corrections(path: Path) -> dict[tuple, str]:
    if not path.exists():
        raise Stop(f"No names file at {path}. Run the prepare step first.")
    ws = openpyxl.load_workbook(path, read_only=True)["Check names"]
    rows = ws.iter_rows(values_only=True)
    head = list(next(rows))
    out = {}
    for row in rows:
        r = dict(zip(head, row))
        if r.get("YOUR CORRECTION"):
            out[(r["country"], r["key"])] = " ".join(str(r["YOUR CORRECTION"]).upper().split())
    return out


def apply(lines: list[dict], proposals: list[dict], fixes: dict) -> None:
    """Give every line its customer. The database keeps the decision for next month."""
    names = {(p["country"], p["key"]): fixes.get((p["country"], p["key"]), p["name"]) for p in proposals}
    for r in lines:
        r["customer"] = names[(r["country"], r["key"])]
