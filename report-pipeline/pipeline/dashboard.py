"""Writes index.html: the project page with the dashboard data inside it."""
from __future__ import annotations

import json
from collections import Counter

TYPES = ["Containerised", "Conventional"]


def _example(db) -> dict:
    """A real example from the run: the customer with the most spellings, and a near twin."""
    name, = db.execute("SELECT customer FROM lines GROUP BY customer "
                       "ORDER BY COUNT(DISTINCT spelling) DESC, COUNT(*) DESC LIMIT 1").fetchone()
    typed = [r[0] for r in db.execute("SELECT spelling FROM lines WHERE customer = ? GROUP BY spelling "
                                      "ORDER BY COUNT(*) DESC, spelling", (name,))]
    mixed = [typed[i] for i in range(1, len(typed), max(1, (len(typed) - 1) // 5))][:5]
    twins = []
    names = [r[0] for r in db.execute("SELECT DISTINCT customer FROM lines")]
    for a, b in (("ZUVANI", "ZUVANA"), ("KILTORA", "KILTORO"), ("AMVERA", "AMVELA")):
        for n in sorted(names):
            if n.startswith(b + " "):
                other = a + n[len(b):]
                if other in names:
                    twins = [other, n]
                    break
        if twins:
            break
    return {"typed": mixed, "customer": name, "twins": twins}


def write(root, db, out, facts: dict | None = None) -> None:
    if facts is None:
        saved = out / "facts.json"
        facts = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else {}
    months = [r[0] for r in db.execute("SELECT DISTINCT month FROM lines ORDER BY month")]
    countries = ["Uganda", "Rwanda", "South Sudan", "Burundi"]
    commodities = [r[0] for r in db.execute("SELECT DISTINCT commodity FROM lines ORDER BY commodity")]
    customers = [r[0] for r in db.execute("SELECT DISTINCT customer FROM lines ORDER BY customer")]
    ci = {c: i for i, c in enumerate(customers)}
    mi = {m: i for i, m in enumerate(months)}
    rows = [[mi[m], countries.index(c), TYPES.index(t), commodities.index(k), ci[n], round(w, 3), u]
            for m, c, t, k, n, w, u in db.execute(
                "SELECT month, country, cargo_type, commodity, customer, SUM(tonnes), SUM(teu) FROM lines "
                "GROUP BY 1, 2, 3, 4, 5 ORDER BY 1, 2, 3, 4, 5")]
    per_month = {}
    for m in months:
        left = facts.get("months", {}).get(m, {}).get("left_out", {})
        checks = []
        text = out / m / "checks.txt"
        if text.exists():
            for line in text.read_text(encoding="utf-8").splitlines():
                if line.startswith(("PASS", "FAIL")):
                    name, detail = line[6:].rsplit("  (", 1)
                    checks.append([name, line.startswith("PASS"), detail[:-1]])
        per_month[m] = {"left_out": left, "checks": checks}
    summary = {}
    if "after" in facts:
        flagged = [facts["months"][m]["flagged"] for m in months]
        summary = {"spellings": facts["spellings"], "before": facts["before"], "after": facts["after"],
                   "flagged": sum(flagged), "first_flagged": flagged[0],
                   "fixed": sum(facts["months"][m]["fixed"] for m in months)}
    data = {"months": months, "countries": countries, "types": TYPES, "commodities": commodities,
            "customers": customers, "rows": rows, "facts": per_month, "summary": summary,
            "example": _example(db)}
    page = (root / "page_template.html").read_text(encoding="utf-8")
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    (root / "index.html").write_text(page.replace("__DATA__", blob), encoding="utf-8")
