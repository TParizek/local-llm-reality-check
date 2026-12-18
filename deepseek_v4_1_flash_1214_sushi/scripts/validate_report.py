#!/usr/bin/env python3
"""Validate report.html: self-contained, no external requests, JS syntax/runtime,
totals and section presence."""
import json
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML_PATH = os.path.join(ROOT, "report.html")
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"

with open(HTML_PATH, encoding="utf-8") as fh:
    html = fh.read()

# 1. No external URLs (SVG rendered via innerHTML, no namespace URIs needed).
external = re.findall(r"https?://", html)
print(f"external http(s) occurrences: {len(external)}")
assert len(external) == 0

# 2. No external resource tags.
refs = re.findall(r"<script[^>]+src=|<link[^>]+href=|<img[^>]+src=", html)
print(f"external resource tags: {len(refs)}")
assert len(refs) == 0

# 3. Extract inline JS and check syntax + run render functions with a DOM stub.
match = re.search(r"<script>\n(.*?)\n</script>", html, re.S)
assert match, "inline script not found"
js = match.group(1)
js_path = os.path.join(ROOT, "scripts", "_extracted.js")
with open(js_path, "w", encoding="utf-8") as fh:
    fh.write(js)

check = subprocess.run(
    [JSC, "-e", "new Function(readFile('scripts/_extracted.js')); print('JS syntax OK')"],
    capture_output=True, text=True, cwd=ROOT,
)
print(check.stdout.strip())
assert check.returncode == 0 and "JS syntax OK" in check.stdout, check.stderr

smoke = subprocess.run(
    [JSC, "scripts/js_smoke.js"], capture_output=True, text=True, cwd=ROOT,
)
print(smoke.stdout.strip())
assert smoke.returncode == 0, smoke.stderr
for line in ("smoke OK", "donut segments: 16", "category bars: 16",
             "persons rows: 4", "unknowns rows: 3"):
    assert line in smoke.stdout, f"smoke assertion failed: {line}"

# 4. Parse embedded DATA and verify totals.
data_match = re.search(r"const DATA = (\{.*?\});\n", js, re.S)
assert data_match, "DATA not found"
data = json.loads(data_match.group(1))
cats = data["categories"]
cat_sum = round(sum(c["total"] for c in cats), 2)
month_sum = round(sum(m["total"] for m in data["months"]), 2)
print(f"category sum: {cat_sum} / totals.expenses: {data['totals']['expenses']}")
print(f"month sum:    {month_sum} / totals.expenses: {data['totals']['expenses']}")
assert cat_sum == data["totals"]["expenses"] == month_sum == 585410.53
assert data["totals"]["largest"]["name"] == "Hypotéka"
assert data["totals"]["monthlyAvg"] == 53219.14
assert data["personsTotal"] == 52667.94
assert data["unknownsTotal"] == 5170.0
assert len(data["persons"]) == 4
assert len(data["unknowns"]) == 3
assert len(data["months"]) == 11
assert len(cats) == 16
assert data["reconciliation"]["totalRows"] == 480
assert data["reconciliation"]["expenseRows"] == 416
assert data["reconciliation"]["incomeRows"] == 22
assert data["reconciliation"]["ownTransferRows"] == 42
assert data["reconciliation"]["cardRepayments"] == data["reconciliation"]["cardInflows"] == 245463.42
assert data["reconciliation"]["savingsTransfers"] == data["reconciliation"]["savingsInflows"] == 115826.15

# 5. Matrix row/column totals consistency.
by_month = {}
for c in cats:
    for mk, v in c["byMonth"].items():
        by_month[mk] = round(by_month.get(mk, 0) + v, 2)
for m in data["months"]:
    assert abs(by_month[m["key"]] - m["total"]) < 0.01, f"month mismatch {m['key']}"
for c in cats:
    assert abs(round(sum(c["byMonth"].values()), 2) - c["total"]) < 0.01, f"cat mismatch {c['name']}"

# 6. Basic structural checks.
for needle in ["Celkové výdaje", "Průměr za měsíc", "Největší kategorie",
               "Výdaje po měsících", "Výdaje podle kategorií", "Matice měsíc × kategorie",
               "Převody na osoby", "Neznámí příjemci", "Metodologie a kontrola"]:
    assert needle in html, f"missing section text: {needle}"

print("ALL VALIDATIONS PASSED")
