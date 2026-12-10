#!/usr/bin/env python3
"""Build the personal finance HTML report from the ČSOB CSV exports.

Reads Dataset/ (read-only), classifies every transaction exactly once,
prints a reconciliation summary and writes report.html into the output
folder (qwen_3_8_med_26_12_11/).

Classification kinds:
  expense       - real spending (refunds are negative expenses that offset)
  income        - salary, savings interest
  own_transfer  - movement between the person's three accounts (excluded)

All amounts are handled as integer CZK cents to avoid float drift.
"""
import csv
import json
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[1]          # qwen_3_8_med_26_12_11
DATA_DIR = OUT_DIR.parent / "Dataset"

# The person's three accounts: personal, credit card, savings
OWN_ACCOUNTS = {"483920175", "527481963", "483920217"}

FILES = [
    ("card", DATA_DIR / "csob_kreditni_karta.csv"),
    ("personal", DATA_DIR / "csob_osobni_ucet.csv"),
    ("savings", DATA_DIR / "csob_sporici_ucet.csv"),
]

# Expected cross-check totals from the task description (CZK cents)
EXPECTED_CARD_REPAYMENT = 245_463_42      # 245,463.42 CZK
EXPECTED_SAVINGS_TRANSFER = 11_582_615    # 115,826.15 CZK


def parse_amount(s: str) -> int:
    """'-1 598,00' -> -159800 (integer CZK cents)."""
    return round(float(s.replace(" ", "").replace(",", ".")) * 100)


def parse_date(s: str) -> str:
    """'27.11.2026' -> '2026-11-27'."""
    d, m, y = s.split(".")
    return f"{y}-{m}-{d}"


def load_rows(path: Path):
    lines = [ln for ln in path.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    return list(csv.DictReader(lines[1:], delimiter=";"))


def classify(account: str, r: dict) -> tuple[str, str | None]:
    """Return (kind, category) for one transaction row."""
    amount = parse_amount(r["částka"])
    cp_acct = r["číslo protiúčtu"].strip()
    op = r["označení operace"].strip()
    note = r["vlastní poznámka"].strip()
    msg = r["zpráva"].strip()
    cat = r["kategorie"].strip()
    cp_name = r["jméno protistrany"].strip()

    # 1. Transfers between the person's own three accounts (incl. card
    #    repayments and 'Na spořicí') are never expenses.
    if cp_acct in OWN_ACCOUNTS:
        return "own_transfer", None

    # 2. Income: salary and savings interest.
    if amount > 0 and cp_name == "TECHNOSYS BRNO S.R.O.":
        return "income", None
    if op == "Zúčtování kladných úroků":
        return "income", None

    # 3. Refunds: positive amount with 'Vrácení' in the message ->
    #    offsetting expense, keep the bank's category.
    if amount > 0 and "Vrácení" in msg:
        return "expense", cat or "Nákupy a služby"

    if amount > 0:
        raise ValueError(f"Unexplained positive amount on {account}: {r}")

    # Outflows from here on.
    # 4. ATM withdrawals -> Hotovost (bank labels them 'Výběr z bankomatu').
    if cat == "Výběr z bankomatu" or op == "Výběr z bankomatu":
        return "expense", "Hotovost"

    # 5. Keep the bank's own category (card purchases, 'Provoz domácnosti').
    if cat and cat not in ("Odchozí nezatříděná", "Příjem"):
        return "expense", cat

    # 6. Unclassified outflows on the personal account: use counterparty + note.
    if cp_name == "MBANK, A.S.":
        return "expense", "Hypotéka"
    if cp_name.startswith("GENERALI"):
        return "expense", "Pojištění"
    if cp_name:  # transfer to an individual
        return "expense", "Převody na osoby"

    # 7. No counterparty, note or message at all -> genuinely unknown.
    if not cp_name and not note and not msg:
        return "expense", "Neznámí příjemci"
    raise ValueError(f"Cannot classify outflow on {account}: {r}")


def main() -> None:
    txs = []  # (account, kind, category, date_iso, amount_cents, cp_name)
    for account, path in FILES:
        rows = load_rows(path)
        print(f"Parsed {path.name}: {len(rows)} transactions")
        for r in rows:
            kind, cat = classify(account, r)
            txs.append((account, kind, cat, parse_date(r["datum zaúčtování"]),
                        parse_amount(r["částka"]), r["jméno protistrany"].strip()))

    # ---- reconciliation summary -------------------------------------------
    n = len(txs)
    by_kind = {}
    for t in txs:
        by_kind[t[1]] = by_kind.get(t[1], 0) + 1
    print(f"\nTotal transactions: {n}")
    for k in ("expense", "income", "own_transfer"):
        print(f"  {k}: {by_kind.get(k, 0)}")

    # Expense amounts are stored as positive spending; refunds (positive raw
    # amounts) contribute negatively and offset the category total.
    cat_totals: dict[str, int] = {}
    for acc, kind, cat, d, a, cp in txs:
        if kind == "expense":
            cat_totals[cat] = cat_totals.get(cat, 0) - a
    grand_total = sum(cat_totals.values())
    print("\nTotals per category (CZK):")
    for cat, tot in sorted(cat_totals.items(), key=lambda kv: -kv[1]):
        print(f"  {cat}: {tot / 100:,.2f}")
    print(f"Grand total (expenses): {grand_total / 100:,.2f}")
    assert grand_total == sum(cat_totals.values())

    # ---- aggregation -------------------------------------------------------
    months = [f"2026-{m:02d}" for m in range(1, 12)]
    monthly = {m: 0 for m in months}
    matrix = {m: {} for m in months}
    persons: dict[str, list[int]] = {}   # name -> [count, total]
    unknowns = []                        # (date_iso, amount_cents)
    refunds_total = 0

    for acc, kind, cat, d, a, cp in txs:
        if kind != "expense":
            continue
        spending = -a  # outflows -> positive, refunds -> negative offset
        m = d[:7]
        monthly[m] += spending
        matrix[m][cat] = matrix[m].get(cat, 0) + spending
        if cat == "Převody na osoby":
            p = persons.setdefault(cp, [0, 0])
            p[0] += 1
            p[1] += spending
        if cat == "Neznámí příjemci":
            unknowns.append({"date": d, "amount": spending})
        if a > 0:
            refunds_total += a

    # Cross-checks: inflows on the card / savings side are unambiguous per
    # destination account; personal outflows must equal their sum.
    card_in = sum(a for acc, k, c, d, a, cp in txs
                  if acc == "card" and k == "own_transfer")
    sav_in = sum(a for acc, k, c, d, a, cp in txs
                 if acc == "savings" and k == "own_transfer")
    pers_out = sum(-a for acc, k, c, d, a, cp in txs
                   if acc == "personal" and k == "own_transfer")

    print("\nCross-checks:")
    print(f"  Card inflows from personal:        {card_in / 100:,.2f} CZK (expected "
          f"{EXPECTED_CARD_REPAYMENT / 100:,.2f})")
    print(f"  Savings inflows from personal:     {sav_in / 100:,.2f} CZK (expected "
          f"{EXPECTED_SAVINGS_TRANSFER / 100:,.2f})")
    print(f"  Personal own-transfer outflows:    {pers_out / 100:,.2f} CZK "
          f"(= card {card_in / 100:,.2f} + savings {sav_in / 100:,.2f}: "
          f"{pers_out == card_in + sav_in})")
    assert card_in == EXPECTED_CARD_REPAYMENT, "card repayment cross-check failed"
    assert sav_in == EXPECTED_SAVINGS_TRANSFER, "savings transfer cross-check failed"
    assert pers_out == card_in + sav_in, "personal outflow split mismatch"

    income_total = sum(t[4] for t in txs if t[1] == "income")
    salary_total = sum(t[4] for t in txs if t[1] == "income"
                       and t[5] == "TECHNOSYS BRNO S.R.O.")
    print(f"\nIncome: {income_total / 100:,.2f} CZK "
          f"(salary {salary_total / 100:,.2f} + interest "
          f"{(income_total - salary_total) / 100:,.2f})")
    print(f"Refunds (offsetting expenses): {refunds_total / 100:,.2f} CZK")

    # ---- build report data --------------------------------------------------
    categories = sorted(cat_totals.items(), key=lambda kv: -kv[1])
    data = {
        "period": "leden – listopad 2026",
        "months": months,
        "monthlyTotals": [monthly[m] for m in months],
        "grandTotal": grand_total,
        "categories": [{"name": c, "total": t} for c, t in categories],
        "matrix": matrix,
        "persons": [{"name": k, "count": v[0], "total": v[1]}
                    for k, v in sorted(persons.items(), key=lambda kv: -kv[1][1])],
        "unknowns": sorted(unknowns, key=lambda u: u["date"]),
        "counts": by_kind,
        "refundsTotal": refunds_total,
        "incomeTotal": income_total,
        "cardRepayment": card_in,
        "savingsTransfer": sav_in,
    }

    html = (OUT_DIR / "template.html").read_text(encoding="utf-8")
    out_path = OUT_DIR / "report.html"
    out_path.write_text(html.replace("__DATA_JSON__", json.dumps(data, ensure_ascii=False)),
                        encoding="utf-8")
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
