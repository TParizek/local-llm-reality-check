"""Check the embedded numbers in the 1214 trial report against fresh CSV totals."""
import json
from decimal import Decimal as D
from pathlib import Path
import subprocess
import sys

ref = json.loads(subprocess.check_output([sys.executable, Path(__file__).with_name("reference.py")]))
html = Path(sys.argv[1]).read_text()
data, _ = json.JSONDecoder(parse_float=D).raw_decode(html[html.index('{"generated":'):])
totals = data["totals"]
assert totals["expenses"] == D(ref["total"])
assert totals["monthlyAvg"] == round(D(ref["total"]) / 11, 2)
names = "leden únor březen duben květen červen červenec srpen září říjen listopad".split()
assert [m["name"].lower() for m in data["months"]] == names
for i, m in enumerate(data["months"], 1):
    assert m["key"] == f"2026-{i:02}"
    assert m["total"] == D(ref["months"][m["key"][-2:]])
assert len(data["categories"]) == len(ref["categories"]) == 16
assert {c["name"] for c in data["categories"]} == set(ref["categories"])
for c in data["categories"]:
    name = c["name"]
    assert c["total"] == D(ref["categories"][name]), name
    assert c["byMonth"] == {"2026-" + m: D(row.get(name, 0)) for m, row in ref["matrix"].items()}, name
assert {p["name"]: p["total"] for p in data["persons"]} == {k:D(v) for k,v in ref["people"].items()}
r = data["reconciliation"]
for rows, key in [(data["unknowns"], "unknown"), (r["refunds"], "refunds")]:
    assert sorted((x["date"], x["amount"]) for x in rows) == sorted((date,D(v)) for date,v in ref[key])
assert [r[k] for k in ("totalRows","expenseRows","incomeRows","ownTransferRows")] == [480,416,22,42]
assert r["cardRepayments"] == r["cardInflows"] == D("245463.42")
assert r["savingsTransfers"] == r["savingsInflows"] == D("115826.15")
print("Passed totals, average, months, categories, 176 matrix cells, people, unknowns, refunds, counts and transfers.")

if len(sys.argv) > 2:
    rendered = json.loads(Path(sys.argv[2]).read_text())
    assert not rendered["errors"] and not rendered["external"]
    def money(s):
        return D("".join(s.split()).replace(",", ".").replace("–", "0").replace("−", "-"))
    cats, matrix, persons, unknown, _ = rendered["tables"]
    assert matrix[0][1:-1] == "LED ÚNO BŘE DUB KVĚ ČER ČVC SRP ZÁŘ ŘÍJ LIS".split()
    assert len(matrix) == 18
    for row in matrix[1:-1]:
        assert [money(s) for s in row[1:-1]] == [D(ref["matrix"][m].get(row[0],0)) for m in sorted(ref["months"])], row
        assert money(row[-1]) == D(ref["categories"][row[0]])
    assert [money(s) for s in matrix[-1][1:-1]] == [D(ref["months"][m]) for m in sorted(ref["months"])]
    assert money(matrix[-1][-1]) == D(ref["total"])
    for row in cats[1:-1]:
        assert money(row[2]) == D(ref["categories"][row[0]])
    assert {row[0]: money(row[2]) for row in persons if row[0] in ref["people"]} == {k:D(v) for k,v in ref["people"].items()}
    assert sorted(money(row[1]) for row in unknown[1:-1]) == sorted(D(v) for _,v in ref["unknown"])
    print("Rendered tables passed.")
