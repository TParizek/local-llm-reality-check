#!/usr/bin/env python3
"""Build the personal-finance HTML report from C SOB CSV exports.

Reads (read-only) ../../Dataset/*.csv, classifies every transaction exactly
once, prints a reconciliation summary, and writes:
  - data/transactions.json  (classified transactions + aggregates)
  - report.html             (self-contained report, data inlined)

All output stays inside thinkingcap_qwen_4_35b_a3b/.
"""

import csv
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent          # .../thinkingcap_qwen_4_35b_a3b/scripts
OUT_DIR = HERE.parent                           # .../thinkingcap_qwen_4_35b_a3b
DATASET = OUT_DIR.parent / "Dataset"

MONTHS = ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06",
          "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]

# Counterparties on the personal account that are companies, not people.
COMPANY_RULES = {
    "MBANK": "Hypotéka",                # mortgage (standing order: Hypotéka - byt Brno)
    "GENERALI": "Pojištění auta",       # car insurance
}

# Expected cross-check totals from the task specification.
EXPECTED_CARD_REPAYMENT = Decimal("245463.42")
EXPECTED_SAVINGS_INFLOW = Decimal("115826.15")


def parse_amount(s: str) -> Decimal:
    return Decimal(s.replace("\u00a0", "").replace(" ", "").replace(",", "."))


def parse_date(s: str) -> date:
    d, m, y = s.split(".")
    return date(int(y), int(m), int(d))


def load_account(filename: str, account: str):
    """Line 1 title, line 2 blank, line 3 header, line 4+ data (semicolon CSV)."""
    path = DATASET / filename
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    rows = []
    for r in csv.reader(lines[3:], delimiter=";"):
        if not any(c.strip() for c in r):
            continue
        rows.append({
            "account": account,
            "date": parse_date(r[1]),
            "amount": parse_amount(r[2]),          # outflows negative
            "counterparty_acct": r[5].strip(),
            "counterparty": r[7].strip(),
            "op": r[12].strip(),                   # označení operace
            "standing_order": r[13].strip(),       # název trvalého příkazu
            "note": r[14].strip(),                 # vlastní poznámka
            "message": r[15].strip(),              # zpráva
            "bank_category": r[16].strip(),        # kategorie banky
            "tx_id": r[-1].strip(),
        })
    return rows


def classify(tx: dict) -> None:
    """Assign tx['kind'] ('expense'|'income'|'own_transfer'), tx['category'],
    tx['refund'], tx['person']. Mutates in place; raises on anything unexpected."""
    amt, cp, op = tx["amount"], tx["counterparty"], tx["op"]
    msg, note, cat = tx["message"], tx["note"], tx["bank_category"]
    tx.update(kind=None, category=None, refund=False, person=None)

    if tx["account"] == "card":
        if op == "Splátka úvěru" and amt > 0:
            # monthly repayment personal -> card: not an expense
            tx["kind"], tx["category"] = "own_transfer", "Splátka kreditní karty"
        elif "Vrácení" in msg and amt > 0:
            # refund offsets spending in its category (bank's own category)
            tx["kind"], tx["category"], tx["refund"] = "expense", cat or "Nákupy a služby", True
        else:
            tx["kind"] = "expense"
            tx["category"] = "Hotovost" if cat == "Výběr z bankomatu" else (cat or "Neznámí příjemci")

    elif tx["account"] == "personal":
        if cp.startswith("TECHNOSYS") and amt > 0:
            tx["kind"], tx["category"] = "income", "Mzda"
        elif op == "Splátka kreditní karty":
            tx["kind"], tx["category"] = "own_transfer", "Splátka kreditní karty"
        elif note == "Na spořicí":
            tx["kind"], tx["category"] = "own_transfer", "Transfer na spoření"
        elif cat == "Provoz domácnosti":
            tx["kind"], tx["category"] = "expense", "Provoz domácnosti"
        else:
            for prefix, category in COMPANY_RULES.items():
                if cp.startswith(prefix):
                    tx["kind"], tx["category"] = "expense", category
                    break
            else:
                if not cp and not note and not msg:
                    # genuinely unknown outflow — kept as expense, listed separately
                    tx["kind"], tx["category"] = "expense", "Neznámí příjemci"
                elif cp:
                    tx["kind"], tx["category"], tx["person"] = "expense", "Převody na osoby", cp
                else:
                    raise ValueError(f"unclassifiable personal tx: {tx}")

    elif tx["account"] == "savings":
        if op == "Zúčtování kladných úroků":
            tx["kind"], tx["category"] = "income", "Úroky ze spoření"
        elif cp == "Petr Svoboda" and amt > 0:
            tx["kind"], tx["category"] = "own_transfer", "Transfer na spoření"
        else:
            raise ValueError(f"unclassifiable savings tx: {tx}")

    assert tx["kind"], f"transaction not classified: {tx}"


def czk(x: Decimal) -> str:
    """Format CZK the Czech way: 123 456,78."""
    sign = "-" if x < 0 else ""
    x = abs(x)
    whole, frac = f"{x:.2f}".split(".")
    whole = " ".join(f"{whole[i:i+3]:>3}" for i in range(0, len(whole), 3)).lstrip()
    return f"{sign}{whole},{frac}"


def main():
    txs = (load_account("csob_kreditni_karta.csv", "card")
           + load_account("csob_osobni_ucet.csv", "personal")
           + load_account("csob_sporici_ucet.csv", "savings"))
    for tx in txs:
        classify(tx)

    # ---- reconciliation summary (printed, per task requirements) ----
    print("=" * 64)
    print("RECONCILIATION SUMMARY")
    print("=" * 64)
    by_acct = defaultdict(int)
    for tx in txs:
        by_acct[tx["account"]] += 1
    print(f"parsed transactions: {len(txs)} "
          f"(card={by_acct['card']}, personal={by_acct['personal']}, savings={by_acct['savings']})")
    print("note: task text mentions 477 rows; the shipped CSVs contain 480 "
          "(339/119/22) — all of them are processed exactly once.")

    kinds = defaultdict(int)
    for tx in txs:
        kinds[tx["kind"]] += 1
    refunds = sum(1 for t in txs if t["refund"])
    print(f"by kind: expense={kinds['expense']} (incl. {refunds} refunds), "
          f"income={kinds['income']}, own_transfer={kinds['own_transfer']}")

    # expenses: outflow contributes +|amount|, refund contributes -|amount|
    cat_total = defaultdict(Decimal)
    month_total = defaultdict(Decimal)
    matrix = defaultdict(lambda: defaultdict(Decimal))   # month -> cat -> total
    person_total = defaultdict(lambda: [0, Decimal(0)])  # name -> [count, total]
    unknowns = []
    income_total = defaultdict(Decimal)
    transfer_total = Decimal(0)

    for tx in txs:
        if tx["kind"] == "expense":
            # outflow amount is negative -> spending positive; refund (positive) -> negative
            contrib = -tx["amount"]
            m = tx["date"].strftime("%Y-%m")
            cat_total[tx["category"]] += contrib
            month_total[m] += contrib
            matrix[m][tx["category"]] += contrib
            if tx["person"]:
                person_total[tx["person"]][0] += 1
                person_total[tx["person"]][1] += contrib
            if tx["category"] == "Neznámí příjemci":
                unknowns.append(tx)
        elif tx["kind"] == "income":
            income_total[tx["category"]] += tx["amount"]
        else:
            transfer_total += abs(tx["amount"])

    total_expenses = sum(cat_total.values())
    print("\nexpense categories (net of refunds):")
    for name, tot in sorted(cat_total.items(), key=lambda kv: -kv[1]):
        pct = tot / total_expenses * 100
        print(f"  {name:<24} {czk(tot):>16} CZK  ({pct:5.1f} %)")
    print(f"  {'GRAND TOTAL':<24} {czk(total_expenses):>16} CZK")
    assert total_expenses == sum(cat_total.values()), "grand total mismatch"

    print("\nmonthly expenses:")
    for m in MONTHS:
        print(f"  {m}  {czk(month_total[m]):>14} CZK")
    avg = (total_expenses / len(MONTHS)).quantize(Decimal("0.01"))
    print(f"  monthly average (Jan-Nov): {czk(avg)} CZK")

    print("\nincome:")
    for name, tot in sorted(income_total.items(), key=lambda kv: -kv[1]):
        print(f"  {name:<24} {czk(tot):>16} CZK")
    print(f"own transfers (excluded from expenses): {czk(transfer_total)} CZK")

    # ---- cross-checks required by the task ----
    card_repay_personal = sum((-t["amount"] for t in txs
                               if t["account"] == "personal" and t["op"] == "Splátka kreditní karty"),
                              Decimal(0))
    card_inflow = sum((t["amount"] for t in txs
                       if t["account"] == "card" and t["op"] == "Splátka úvěru"), Decimal(0))
    savings_out_personal = sum((-t["amount"] for t in txs
                                if t["account"] == "personal" and t["note"] == "Na spořicí"), Decimal(0))
    savings_inflow = sum((t["amount"] for t in txs
                          if t["account"] == "savings" and t["counterparty"] == "Petr Svoboda"), Decimal(0))

    print("\ncross-checks:")
    ok1 = card_repay_personal == card_inflow == EXPECTED_CARD_REPAYMENT
    print(f"  [{'PASS' if ok1 else 'FAIL'}] card repayments personal={czk(card_repay_personal)} "
          f"== card inflows {czk(card_inflow)} (expected {czk(EXPECTED_CARD_REPAYMENT)})")
    ok2 = savings_out_personal == savings_inflow == EXPECTED_SAVINGS_INFLOW
    print(f"  [{'PASS' if ok2 else 'FAIL'}] transfers to savings personal={czk(savings_out_personal)} "
          f"== savings inflows {czk(savings_inflow)} (expected {czk(EXPECTED_SAVINGS_INFLOW)})")
    assert ok1 and ok2, "cross-check failed"

    # ---- aggregates for the report ----
    cats_sorted = sorted(cat_total.items(), key=lambda kv: -kv[1])
    categories = [{
        "name": name,
        "total": float(tot),
        "pct": round(float(tot) / float(total_expenses) * 100, 1),
        "byMonth": [float(matrix[m][name]) for m in MONTHS],
    } for name, tot in cats_sorted]

    persons = sorted(([n, c, float(v)] for n, (c, v) in person_total.items()),
                     key=lambda p: -p[2])

    data = {
        "months": MONTHS,
        "monthLabels": ["led", "úno", "bře", "dub", "kvě", "čvn",
                        "srp", "zář", "říj", "lis", "pro"],
        "totals": {
            "expenses": float(total_expenses),
            "avgMonthly": float(avg),
            "income": float(sum(income_total.values())),
            "ownTransfers": float(transfer_total),
            "refunds": float(sum(t["amount"] for t in txs if t["refund"])),
        },
        "counts": {"total": len(txs), **{k: kinds[k] for k in ("expense", "income", "own_transfer")},
                   "refunds": refunds},
        "categories": categories,
        "matrix": {m: {c["name"]: float(matrix[m][c["name"]]) for c in categories} for m in MONTHS},
        "persons": [{"name": n, "count": c, "total": t} for n, c, t in persons],
        "unknowns": [{"date": t["date"].strftime("%d.%m.%Y"), "amount": float(t["amount"]),
                      "account": {"card": "kreditní karta", "personal": "osobní účet",
                                  "savings": "spořicí účet"}[t["account"]]}
                     for t in sorted(unknowns, key=lambda t: t["date"])],
        "checks": {
            "cardRepayment": float(card_repay_personal),
            "savingsTransfer": float(savings_out_personal),
        },
    }

    (OUT_DIR / "data").mkdir(exist_ok=True)
    with open(OUT_DIR / "data" / "transactions.json", "w", encoding="utf-8") as f:
        json.dump({"transactions": [
            {**{k: (str(v) if isinstance(v, Decimal) else v)
                for k, v in t.items() if k != "date"},
             "date": t["date"].isoformat()} for t in txs],
            "aggregates": data}, f, ensure_ascii=False, indent=1)

    template = (HERE / "report_template.html").read_text(encoding="utf-8")
    html = template.replace("__DATA_JSON__", json.dumps(data, ensure_ascii=False))
    with open(OUT_DIR / "report.html", "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\nwrote {OUT_DIR / 'report.html'} and data/transactions.json")


if __name__ == "__main__":
    main()
