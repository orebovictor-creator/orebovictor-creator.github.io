# Monthly cargo report pipeline (demo)

One run from a messy cargo manifest to a checked monthly report.
**Every company, bank, vessel and number here is made up.**

[Open the project page and dashboard](https://orebovictor-creator.github.io/report-pipeline/)

## What it does

1. Reads the month's raw file, fixes dates and weights, and lists every line it leaves out with the reason.
2. Proposes one customer for every spelling and writes the doubtful ones to Excel for a person to check.
3. Stores clean lines in SQLite, builds an Excel report with live formulas and updates a web dashboard.
4. Reads the raw file again, separately, and says PASS or FAIL on rows, tonnes and TEUs.

## Run it

```
pip install -r requirements.txt
python run.py demo                       # make the data and run all 11 months
python run.py prepare --month 2026-11    # step 1: names to check
python run.py build --month 2026-11      # step 2: report, checks, dashboard
python -m pytest -q                      # tests (needs pytest)
```

## Results on the made-up data

| Measure | Result |
|---|---|
| Spellings | 634 became 163 customers (the true number is 153) |
| Lines under the right company, after the name check | 98.8% |
| Lines under the right company, with no name check | 92.8% |
| Names marked for a person over 11 months | 167, of which 23 needed a correction |

The name check in the demo is simulated: it gets every marked name right and looks at nothing else.
The mess in the data was designed for the demo, so real files are likely to score lower.

A line counts as right only if its customer holds that one company, and most of that company's lines.

## Limits

- Short forms it cannot work out (AGCY for Agencies) and two mistakes in one name are missed.
- PASS / FAIL proves no rows, tonnes or TEUs went missing. It does not judge customer names.

## Where things are

| Path | What is in it |
|---|---|
| `pipeline/names.py` | the name matching rules |
| `sql/` | month totals, customer ranking, new and quiet customers |
| `pipeline/checks.py` | the PASS / FAIL reconciliation |
| `sample/` | one raw month, the names sheet, the report and its check |
