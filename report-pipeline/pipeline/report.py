"""The monthly Excel report. Totals are live formulas over the Data sheet."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill

from .intake import Stop
from .store import query, shift

COUNTRIES = ["Uganda", "Rwanda", "South Sudan", "Burundi"]
DATA_HEAD = ["Bill of lading", "Country", "Cargo type", "Commodity", "Customer", "Tonnes", "TEUs",
             "Name as typed"]
DATA_KEYS = ["bill", "country", "cargo_type", "commodity", "customer", "tonnes", "teu", "spelling"]
ONE, WHOLE, PCT = "#,##0.0", "#,##0", "+0.0%;-0.0%;0.0%"


def month_name(month: str) -> str:
    return dt.date.fromisoformat(month + "-01").strftime("%B %Y")


def _head(ws, row: int, values: list, widths: list | None = None) -> None:
    for i, v in enumerate(values, 1):
        c = ws.cell(row, i, v)
        c.font = Font(name="Arial", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0E232C")
        c.alignment = Alignment(vertical="center")
    for i, w in enumerate(widths or [], 1):
        ws.column_dimensions[chr(64 + i)].width = w


def _title(ws, text: str) -> None:
    ws["A1"] = text
    ws["A1"].font = Font(name="Arial", bold=True, size=15)


def write(path: Path, db, month: str, lines: list[dict], excluded: list[dict]) -> None:
    wb = Workbook()
    summary, customers, changes, history, out, data = (
        wb.active, wb.create_sheet("Customers"), wb.create_sheet("New and quiet"),
        wb.create_sheet("History"), wb.create_sheet("Left out"), wb.create_sheet("Data"))
    summary.title = "Summary"

    _head(data, 1, DATA_HEAD, [18, 13, 15, 13, 44, 11, 8, 48])
    for r in lines:
        data.append([r[k] for k in DATA_KEYS])
        data.cell(data.max_row, 6).number_format = "#,##0.000"
    n = data.max_row
    col = {name: f"Data!${c}$2:${c}${n}" for name, c in
           [("country", "B"), ("type", "C"), ("commodity", "D"), ("customer", "E"),
            ("tonnes", "F"), ("teu", "G")]}
    data.freeze_panes = "A2"
    data.auto_filter.ref = data.dimensions

    ranked = query(db, "customers", month)
    _head(customers, 1, ["Position", "Customer", "Tonnes", "TEUs", "Month before (t)", "Change"],
          [10, 46, 13, 9, 18, 10])
    for i, r in enumerate(ranked, 2):
        customers.append([r["position"], r["customer"],
                          f'=SUMIFS({col["tonnes"]},{col["customer"]},B{i})',
                          f'=SUMIFS({col["teu"]},{col["customer"]},B{i})',
                          r["previous"], f'=IF(E{i}=0,"new",C{i}/E{i}-1)'])
        for c, fmt in zip("CDEF", (ONE, WHOLE, ONE, PCT)):
            customers[f"{c}{i}"].number_format = fmt
    customers.freeze_panes = "C2"

    totals = query(db, "monthly_totals", month)
    months = sorted({r["month"] for r in totals})
    _head(history, 1, ["Month"] + COUNTRIES + ["All tonnes", "All TEUs"], [12, 13, 13, 15, 13, 14, 12])
    for i, m in enumerate(months, 2):
        by = {r["country"]: r for r in totals if r["month"] == m}
        history.append([m] + [by[c]["tonnes"] if c in by else 0 for c in COUNTRIES]
                       + [f"=SUM(B{i}:E{i})", sum(r["teu"] for r in by.values())])
        for c in "BCDEF":
            history[f"{c}{i}"].number_format = WHOLE
        history[f"G{i}"].number_format = WHOLE
    chart = BarChart()
    chart.type, chart.grouping, chart.overlap = "col", "stacked", 100
    chart.title, chart.y_axis.title = "Tonnes by month and country", "Tonnes"
    chart.add_data(Reference(history, min_col=2, max_col=5, min_row=1, max_row=len(months) + 1),
                   titles_from_data=True)
    chart.set_categories(Reference(history, min_col=1, min_row=2, max_row=len(months) + 1))
    for series, colour in zip(chart.series, ["2A62A8", "C2451C", "0F6B66", "B07D0F"]):
        series.graphicalProperties.solidFill = colour
    chart.roundedCorners = False
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.legend.position, chart.legend.overlay = "b", False
    chart.title.overlay = chart.y_axis.title.overlay = False
    chart.width, chart.height = 22, 10
    history.add_chart(chart, "I2")

    _title(summary, f"Cargo report, {month_name(month)} (made-up data)")
    _head(summary, 3, ["Measure", "This month", "Month before", "Change"], [18, 19, 19, 12, 16])
    last = len(months) + 1
    before = last - 1 if len(months) > 1 and months[-2] == shift(month, -1) else None
    rows = [("Tonnes", f'=SUM({col["tonnes"]})', f"=History!F{before}" if before else None, ONE),
            ("TEUs", f'=SUM({col["teu"]})', f"=History!G{before}" if before else None, WHOLE),
            ("Customers", f"=COUNTA(Customers!B2:B{len(ranked) + 1})", len(query(db, "customers", shift(month, -1))) if before else None, WHOLE)]
    for i, (label, now, prev, fmt) in enumerate(rows, 4):
        summary.append([label, now, prev, f"=B{i}/C{i}-1" if prev else None])
        summary[f"B{i}"].number_format = summary[f"C{i}"].number_format = fmt
        summary[f"D{i}"].number_format = PCT
    top = 9
    _head(summary, top, ["Country", "Containerised (t)", "Conventional (t)", "TEUs", "All tonnes"])
    for i, country in enumerate(COUNTRIES, top + 1):
        summary.append([country,
                        f'=SUMIFS({col["tonnes"]},{col["country"]},A{i},{col["type"]},"Containerised")',
                        f'=SUMIFS({col["tonnes"]},{col["country"]},A{i},{col["type"]},"Conventional")',
                        f'=SUMIFS({col["teu"]},{col["country"]},A{i})', f"=B{i}+C{i}"])
        for c, fmt in zip("BCDE", (ONE, ONE, WHOLE, ONE)):
            summary[f"{c}{i}"].number_format = fmt
    end = top + len(COUNTRIES)
    summary.append(["Total"] + [f"=SUM({c}{top + 1}:{c}{end})" for c in "BCDE"])
    for c, fmt in zip("BCDE", (ONE, ONE, WHOLE, ONE)):
        summary[f"{c}{end + 1}"].number_format = fmt
        summary[f"{c}{end + 1}"].font = Font(name="Arial", bold=True)
    summary[f"A{end + 1}"].font = Font(name="Arial", bold=True)

    _head(changes, 1, ["Status", "Customer", "Tonnes a month", "Last shipped"], [13, 46, 17, 14])
    for r in query(db, "new_and_stopped", month):
        changes.append([r["status"], r["customer"], r["tonnes"], r["last_month"]])
        changes.cell(changes.max_row, 3).number_format = ONE
    changes["F1"] = ("Went quiet: shipped in 2 of the 3 months before, average tonnes a month. "
                     "New: this month's tonnes.")

    heads = [k for k in excluded[0]] if excluded else ["reason"]
    _head(out, 1, heads, [18, 13, 14, 44, 44, 18, 34, 6, 16, 26])
    for r in excluded:
        out.append([r[k] for k in heads])

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(path)
    except PermissionError:
        raise Stop(f"{path.name} is open in Excel. Close it and run again.") from None
