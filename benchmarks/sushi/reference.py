"""Recalculate the benchmark from the original CSVs, outside the agent workspace."""
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

root = Path(__file__).resolve().parents[2]
counts, movements, people = Counter(), Counter(), Counter()
matrix = defaultdict(Counter)
unknown, refunds = [], []
ids = set()
for path in sorted((root / "Dataset").glob("*.csv")):
    with path.open(encoding="utf-8-sig", newline="") as src:
        for _ in range(3):
            next(src)
        for row in csv.reader(src, delimiter=";"):
            if not row:
                continue
            assert row[-1] and row[-1] not in ids
            ids.add(row[-1])
            date, name, op, category = row[1], row[7], row[12], row[16]
            value = Decimal("".join(row[2].split()).replace(",", "."))
            if op.startswith("Splátka") or row[14] == "Na spořicí" or (
                "sporici" in path.name and op == "Příchozí úhrada okamžitá"
            ):
                counts["own_transfer"] += 1
                movements[op] += value
                continue
            if op in ("Příchozí úhrada okamžitá", "Zúčtování kladných úroků"):
                counts["income"] += 1
                movements["Salary" if op.startswith("Příchozí") else op] += value
                continue
            counts["expense"] += 1
            if value > 0:
                assert "Vrácení" in row[15]
                refunds.append((date, value))
            if category == "Odchozí nezatříděná":
                category = {"MBANK, A.S.": "Hypotéka", "GENERALI CZECH REPUBLIC": "Pojištění",
                            "": "Neznámí příjemci"}.get(name, "Převody na osoby")
                if not name:
                    unknown.append((date, -value))
                elif category == "Převody na osoby":
                    people[name] -= value
            if category == "Výběr z bankomatu":
                category = "Hotovost"
            matrix[date[3:5]][category] -= value

months = {m: sum(c.values()) for m, c in matrix.items()}
categories = Counter()
for c in matrix.values():
    categories.update(c)
assert len(ids) == sum(counts.values()) == 480
assert movements["Splátka úvěru"] == -movements["Splátka kreditní karty"] == Decimal("245463.42")
assert movements["Příchozí úhrada okamžitá"] == -movements["Bezhotovostní převod EB"] == Decimal("115826.15")
print(json.dumps(dict(total=sum(months.values()), months=months, categories=categories,
                      counts=counts, movements=movements, people=people, unknown=unknown,
                      refunds=refunds, matrix=matrix), default=str, ensure_ascii=False, indent=2))
