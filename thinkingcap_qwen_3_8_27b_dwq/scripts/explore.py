#!/usr/bin/env python3
"""Exploration helper: dump key fields of every transaction for manual review."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "Dataset"
FILES = {
    "card": ROOT / "csob_kreditni_karta.csv",
    "personal": ROOT / "csob_osobni_ucet.csv",
    "savings": ROOT / "csob_sporici_ucet.csv",
}

def parse(path):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        lines = [ln for ln in f.read().splitlines() if ln.strip()]
    # line 0 = title, line 1 = header (blank line removed), rest data
    reader = csv.DictReader(lines[1:], delimiter=";")
    for r in reader:
        rows.append(r)
    return rows

for name, path in FILES.items():
    rows = parse(path)
    print(f"=== {name}: {len(rows)} rows ===")
    for r in rows:
        amt = r["částka"].replace(" ", "").replace(",", ".")
        print(
            f"{r['datum zaúčtování']} | {amt:>12} | op={r['označení operace']!r:40} "
            f"| tp={r['název trvalého příkazu']!r:25} | note={r['vlastní poznámka']!r:20} "
            f"| msg={r['zpráva'][:60]!r:62} | cat={r['kategorie']!r:30} "
            f"| cp_acct={r['číslo protiúčtu']!r:14} | cp_name={r['jméno protistrany']!r}"
        )
    print()
