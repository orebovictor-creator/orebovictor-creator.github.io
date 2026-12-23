"""Make invented, deliberately messy cargo manifests for the demo.

Every company, bank and vessel here is made up. The generator also writes truth.csv
(which real customer each line belongs to). The pipeline never reads it; it is only
used to measure how well the name matching did.
"""
from __future__ import annotations

import csv
import datetime as dt
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
MONTHS = [dt.date(2026, m, 1) for m in range(1, 12)]          # Jan - Nov 2026
LINES_PER_MONTH = 1500

STEMS = ["Zuvani", "Kiltora", "Obrenda", "Tavuka", "Nilorex", "Amvera", "Quorin", "Belmazi",
         "Sorvani", "Dakelo", "Ferunda", "Gostavi", "Hulenga", "Ivomba", "Jarsolo", "Kwezari",
         "Lumoran", "Mivetta", "Nakerra", "Orvandi", "Pelunga", "Ravoti", "Setambu", "Tirazzo",
         "Ubanga", "Velkano", "Wazimo", "Xandora", "Yevuna", "Zembira", "Arkendo", "Boruvi",
         "Cendaro", "Dovimba", "Elkazi", "Fumora"]
TRADES = ["Traders", "Industries", "Supplies", "Holdings", "Enterprises", "Agencies",
          "Hardware", "Millers", "Motors", "Chemicals", "Textiles", "Transporters"]
BANKS = ["Kestrel Union Bank", "Highland Merchant Bank", "Blue Acacia Bank"]
VESSELS = ["Demo Star", "Sample Trader", "Test Horizon", "Mock Pioneer", "Example Bay"]

# country: (share of customers, legal endings, cities, ways the destination gets typed)
COUNTRIES = {
    "Uganda": (0.52, ["(U) Ltd"], ["Kampala", "Jinja"], ["UGANDA", "UG", "Kampala, Uganda", "Uganda"]),
    "Rwanda": (0.22, ["(R) Ltd"], ["Kigali"], ["RWANDA", "RW", "Kigali, Rwanda"]),
    "South Sudan": (0.18, ["Co Ltd"], ["Juba"], ["SOUTH SUDAN", "S. SUDAN", "SSD", "Juba"]),
    "Burundi": (0.08, ["SPRL", "SA"], ["Bujumbura"], ["BURUNDI", "BI", "Bujumbura"]),
}

# commodity words, mostly containerised?
COMMODITIES = [
    (["PORTLAND CEMENT IN BAGS", "CEMENT CLINKER IN BULK"], False),
    (["HOT ROLLED STEEL COILS", "DEFORMED STEEL BARS"], False),
    (["CRUDE PALM OIL", "EDIBLE VEGETABLE OIL"], True),
    (["WHEAT GRAIN IN BULK", "WHEAT IN BULK"], False),
    (["UREA FERTILISER IN BAGS", "DAP FERTILIZER"], False),
    (["SPARE PARTS FOR MACHINERY", "AGRICULTURAL MACHINERY"], True),
    (["USED MOTOR VEHICLES", "MOTORCYCLE KITS"], True),
    (["INDUSTRIAL CHEMICALS", "CAUSTIC SODA FLAKES"], True),
    (["TEXTILES AND FABRICS", "USED CLOTHING IN BALES"], True),
    (["SUGAR IN BAGS", "RICE IN BAGS"], True),
]


def make_customers(rng: random.Random) -> list[dict]:
    out, seen = [], set()
    stems = STEMS[:]
    rng.shuffle(stems)
    names = [(s, rng.choice(TRADES)) for s in stems for _ in range(5)]
    rng.shuffle(names)
    countries, weights = list(COUNTRIES), [v[0] for v in COUNTRIES.values()]
    for stem, trade in names:
        if (stem, trade) in seen or len(out) >= 150:
            continue
        seen.add((stem, trade))
        out.append({"stem": stem, "trade": trade, "country": rng.choices(countries, weights)[0]})
    # look-alike companies that must NOT be merged: one letter apart, same trade and country
    for twin, of in zip(["Zuvana", "Kiltoro", "Amvela"], ["Zuvani", "Kiltora", "Amvera"]):
        base = next(c for c in out if c["stem"] == of)
        out.append({"stem": twin, "trade": base["trade"], "country": base["country"]})
    for i, c in enumerate(out):
        c["id"] = i + 1
        c["ending"] = rng.choice(COUNTRIES[c["country"]][1])
        c["name"] = f'{c["stem"]} {c["trade"]} {c["ending"]}'
        c["commodity"] = rng.randrange(len(COMMODITIES))
        c["size"] = min(rng.paretovariate(1.3), 12)
        c["from"], c["to"] = 0, len(MONTHS) - 1
    for c in rng.sample(out, 14):                      # customers who stop shipping
        c["to"] = rng.randrange(4, 9)
    for c in rng.sample([c for c in out if c["to"] == len(MONTHS) - 1], 12):   # new ones
        c["from"] = rng.randrange(4, 10)
    return out


def typo(word: str, rng: random.Random) -> str:
    if len(word) < 5:
        return word
    i = rng.randrange(1, len(word) - 2)
    if rng.random() < 0.5:
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    return word[:i] + word[i + 1:]


SHORT = {"TRADERS": "TRD", "INDUSTRIES": "IND", "SUPPLIES": "SUPP", "HOLDINGS": "HLDGS",
         "ENTERPRISES": "ENT", "AGENCIES": "AGCY", "HARDWARE": "HDWE", "MILLERS": "MLRS",
         "MOTORS": "MTRS", "CHEMICALS": "CHEM", "TEXTILES": "TXTL", "TRANSPORTERS": "TRANS"}


def spellings(c: dict, rng: random.Random) -> list[str]:
    """The ways one company gets typed. The first (tidy) one is the most common."""
    city = rng.choice(COUNTRIES[c["country"]][2])
    base = c["name"].upper()
    out = [base]
    endings = {"(U) Ltd": ["(U) LIMITED", "U LTD", "(UGANDA) LTD", "LTD", "(U) LIMTED"],
               "(R) Ltd": ["(R) LIMITED", "LTD", "RWANDA LTD", "(R) LTD."],
               "Co Ltd": ["CO. LTD", "COMPANY LIMITED", "LTD", "CO LTD."],
               "SPRL": ["S.P.R.L", "SPRL."], "SA": ["S.A.", "S A"]}[c["ending"]]
    stem = f'{c["stem"]} {c["trade"]}'.upper()
    for _ in range(rng.randint(2, 9)):
        name = stem
        r = rng.random()
        if r < 0.06:                                           # trade word shortened
            name = f'{c["stem"]} {SHORT[c["trade"].upper()]}'.upper()
        elif r < 0.09:                                         # trade word left off
            name = c["stem"].upper()
        elif r < 0.12:                                         # words run together
            name = stem.replace(" ", "")
        s = f"{name} {rng.choice(endings)}"
        r = rng.random()
        if r < 0.10:
            s = f"M/S {s}"
        elif r < 0.17:
            s = f"MESSRS {s}"
        elif r < 0.23:
            s = f"CONSIGNEE: {s}"
        r = rng.random()
        if r < 0.15:
            s += f" P.O BOX {rng.randint(100, 99999)}"
        elif r < 0.25:
            s += f" {city.upper()}"
        if rng.random() < 0.10:
            words = s.split()
            found = [i for i, w in enumerate(words) if w in stem.split() and len(w) >= 5]
            for k in found[:2 if rng.random() < 0.2 else 1]:    # sometimes two slips
                words[k] = typo(words[k], rng)
            s = " ".join(words)
        if rng.random() < 0.15:
            s = s.title()
        out.append(s)
    return out


def main(seed: int = 7, out: Path | None = None) -> None:
    out = out or HERE / "data"
    (out / "raw").mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    customers = make_customers(rng)
    forms = {c["id"]: spellings(c, rng) for c in customers}
    truth = []
    for mi, month in enumerate(MONTHS):
        active = [c for c in customers if c["from"] <= mi <= c["to"]]
        weights = [c["size"] for c in active]
        rows = []
        for n, c in enumerate(rng.choices(active, weights, k=LINES_PER_MONTH), 1):
            f = forms[c["id"]]
            consignee = f[0] if rng.random() < 0.45 else rng.choice(f)
            notify = consignee
            if rng.random() < 0.05:                    # bank is consignee, buyer is notify party
                consignee = f"TO THE ORDER OF {rng.choice(BANKS).upper()}"
            words, boxed = COMMODITIES[c["commodity"]]
            if rng.random() < 0.15:
                words, boxed = COMMODITIES[rng.randrange(len(COMMODITIES))]
            boxed = boxed if rng.random() < 0.9 else not boxed
            teu = rng.choice([1, 2, 2]) if boxed else 0
            kg = int(rng.uniform(8_000, 27_000) if boxed else rng.lognormvariate(10.9, 0.8))
            day = month + dt.timedelta(days=rng.randrange(28))
            date = day.strftime(rng.choices(["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%y"], [6, 2, 2])[0])
            line_id = f"DEMO{month:%y%m}{n:05d}"
            rows.append({
                "bill_of_lading": line_id, "arrival_date": date, "vessel": rng.choice(VESSELS),
                "consignee": consignee, "notify_party": notify,
                "destination": rng.choice(COUNTRIES[c["country"]][3]),
                "description": rng.choice(words),
                "teu": teu or rng.choice(["", "0"]),
                "gross_weight_kg": f"{kg:,}" if rng.random() < 0.2 else str(kg),
            })
            truth.append((line_id, c["id"], c["name"].upper()))
        for r in rng.sample(rows, 6):                  # weight missing
            r["gross_weight_kg"] = ""
        rows += [dict(r) for r in rng.sample(rows, 12)]   # the same line sent twice
        rng.shuffle(rows)
        with open(out / "raw" / f"{month:%Y-%m}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    with open(out / "truth.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["bill_of_lading", "customer_id", "customer"])
        w.writerows(truth)


if __name__ == "__main__":
    main()
    print(f"Invented manifests written to {HERE / 'data' / 'raw'}")
