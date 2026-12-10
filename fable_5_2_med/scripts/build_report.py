#!/usr/bin/env python3
"""Classify the CSOB exports in Dataset/ and build a self-contained report.html."""
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent
DATASET = OUT.parent / "Dataset"

FILES = {
    "card": "csob_kreditni_karta.csv",
    "personal": "csob_osobni_ucet.csv",
    "savings": "csob_sporici_ucet.csv",
}
OWN_ACCOUNTS = {"527481963", "483920175", "483920217"}
MONTHS = [f"2026-{m:02d}" for m in range(1, 12)]
EXPECTED_CARD_REPAYMENTS = Decimal("245463.42")
EXPECTED_SAVINGS_TRANSFERS = Decimal("115826.15")

CAT_ATM = "Hotovost"
CAT_MORTGAGE = "Hypotéka"
CAT_INSURANCE = "Pojištění"
CAT_PEOPLE = "Převody na osoby"
CAT_UNKNOWN = "Neznámí příjemci"


def parse_amount(text):
    return Decimal(text.replace("\xa0", "").replace(" ", "").replace(",", "."))


def load():
    txs = []
    for account, name in FILES.items():
        with open(DATASET / name, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f, delimiter=";"))[3:]
        for r in rows:
            if not r:
                continue
            d, m, y = r[1].split(".")
            txs.append({
                "account": account,
                "date": f"{y}-{m}-{d}",
                "month": f"{y}-{m}",
                "amount": parse_amount(r[2]),
                "cp_account": r[5],
                "cp_name": r[7],
                "operation": r[12],
                "order_name": r[13],
                "note": r[14],
                "message": r[15],
                "bank_category": r[16],
                "id": r[23],
            })
    return txs


def classify(t):
    """Return (kind, category)."""
    amount, op = t["amount"], t["operation"]

    if t["cp_account"] in OWN_ACCOUNTS:
        return "own_transfer", None
    if amount > 0 and "Vrácení" in t["message"]:
        return "expense", t["bank_category"]
    if amount > 0:
        if "TECHNOSYS" in t["cp_name"] or op == "Zúčtování kladných úroků":
            return "income", None
        raise ValueError(f"unexpected inflow: {t}")

    if t["bank_category"] == "Výběr z bankomatu" or op == "Výběr z bankomatu":
        return "expense", CAT_ATM
    if t["account"] == "card":
        return "expense", t["bank_category"]
    if t["bank_category"] != "Odchozí nezatříděná":
        return "expense", t["bank_category"]

    label = f'{t["cp_name"]} {t["order_name"]} {t["note"]}'.upper()
    if "MBANK" in label or "HYPOT" in label:
        return "expense", CAT_MORTGAGE
    if "GENERALI" in label or "POJIŠT" in label:
        return "expense", CAT_INSURANCE
    if t["cp_name"]:
        return "expense", CAT_PEOPLE
    if not (t["note"] or t["message"] or t["order_name"]):
        return "expense", CAT_UNKNOWN
    raise ValueError(f"unclassifiable outflow: {t}")


def cents(d):
    return int(d * 100)


def fmt(d):
    return f"{d:,.2f}".replace(",", " ")


def main():
    txs = load()
    assert len({t["id"] for t in txs}) == len(txs), "duplicate transaction IDs"
    for t in txs:
        t["kind"], t["category"] = classify(t)
        assert t["month"] in MONTHS, t

    expenses = [t for t in txs if t["kind"] == "expense"]
    matrix = defaultdict(lambda: defaultdict(Decimal))
    counts = Counter()
    for t in expenses:
        matrix[t["category"]][t["month"]] -= t["amount"]
        counts[t["category"]] += 1
    cat_totals = {c: sum(by_month.values()) for c, by_month in matrix.items()}
    categories = sorted(cat_totals, key=cat_totals.get, reverse=True)
    grand_total = -sum(t["amount"] for t in expenses)
    assert grand_total == sum(cat_totals.values())

    def total(pred):
        return sum((t["amount"] for t in txs if pred(t)), Decimal(0))

    repay_out = -total(lambda t: t["account"] == "personal" and t["operation"] == "Splátka kreditní karty")
    repay_in = total(lambda t: t["account"] == "card" and t["kind"] == "own_transfer")
    sav_out = -total(lambda t: t["account"] == "personal" and t["note"] == "Na spořicí")
    sav_in = total(lambda t: t["account"] == "savings" and t["kind"] == "own_transfer")
    own_net = total(lambda t: t["kind"] == "own_transfer")
    salary = total(lambda t: t["kind"] == "income" and t["account"] == "personal")
    interest = total(lambda t: t["kind"] == "income" and t["account"] == "savings")
    refunds = [t for t in expenses if t["amount"] > 0]
    refund_total = sum(t["amount"] for t in refunds)

    people = defaultdict(lambda: {"count": 0, "total": Decimal(0), "months": defaultdict(Decimal), "last": ""})
    for t in expenses:
        if t["category"] == CAT_PEOPLE:
            p = people[t["cp_name"].title()]
            p["count"] += 1
            p["total"] -= t["amount"]
            p["months"][t["month"]] -= t["amount"]
            p["last"] = max(p["last"], t["date"])
    unknown = sorted((t for t in expenses if t["category"] == CAT_UNKNOWN), key=lambda t: t["date"])

    per_account = Counter(t["account"] for t in txs)
    per_kind = Counter(t["kind"] for t in txs)

    print("=== RECONCILIATION ===")
    print(f"Transactions parsed: {len(txs)}  " + ", ".join(f"{a}={n}" for a, n in per_account.items()))
    print("Per kind: " + ", ".join(f"{k}={n}" for k, n in sorted(per_kind.items()))
          + f"  (sum {sum(per_kind.values())})")
    print("\nExpenses per category:")
    for c in categories:
        print(f"  {c:<24}{counts[c]:>4} tx {fmt(cat_totals[c]):>14}")
    print(f"  {'TOTAL':<24}{len(expenses):>4} tx {fmt(grand_total):>14}")
    print(f"  of which refunds: {len(refunds)} tx, -{fmt(refund_total)}")
    print(f"\nIncome: salary {fmt(salary)}, interest {fmt(interest)}")
    print(f"Card repayments: personal out {fmt(repay_out)} / card in {fmt(repay_in)} "
          f"(expected {fmt(EXPECTED_CARD_REPAYMENTS)})")
    print(f"Savings transfers: personal out {fmt(sav_out)} / savings in {fmt(sav_in)} "
          f"(expected {fmt(EXPECTED_SAVINGS_TRANSFERS)})")
    print(f"Own transfers net across accounts: {fmt(own_net)}")
    print(f"Unknown recipients: {len(unknown)} tx, {fmt(cat_totals.get(CAT_UNKNOWN, Decimal(0)))}")

    assert repay_out == repay_in == EXPECTED_CARD_REPAYMENTS
    assert sav_out == sav_in == EXPECTED_SAVINGS_TRANSFERS
    assert own_net == 0
    assert sum(per_kind.values()) == len(txs)
    print("All cross-checks passed.")

    data_dir = OUT / "data"
    data_dir.mkdir(exist_ok=True)
    with open(data_dir / "classified_transactions.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "account", "date", "amount", "kind", "category", "counterparty", "operation", "note", "message"])
        for t in sorted(txs, key=lambda t: (t["date"], t["id"])):
            w.writerow([t["id"], t["account"], t["date"], t["amount"], t["kind"], t["category"] or "",
                        t["cp_name"], t["operation"], t["note"], t["message"]])

    data = {
        "months": MONTHS,
        "categories": [
            {"name": c, "count": counts[c], "byMonth": [cents(matrix[c][m]) for m in MONTHS]}
            for c in categories
        ],
        "people": [
            {"name": n, "count": p["count"], "total": cents(p["total"]), "last": p["last"],
             "byMonth": [cents(p["months"][m]) for m in MONTHS]}
            for n, p in sorted(people.items(), key=lambda kv: kv[1]["total"], reverse=True)
        ],
        "unknown": [{"date": t["date"], "amount": cents(-t["amount"])} for t in unknown],
        "refunds": [{"date": t["date"], "amount": cents(t["amount"]), "category": t["category"],
                     "place": t["message"].split("Místo: ")[-1]} for t in refunds],
        "check": {
            "total": len(txs),
            "perAccount": dict(per_account),
            "perKind": dict(per_kind),
            "repayments": cents(repay_out),
            "savings": cents(sav_out),
            "salary": cents(salary),
            "interest": cents(interest),
            "refundTotal": cents(refund_total),
        },
    }
    template = (OUT / "scripts" / "template.html").read_text(encoding="utf-8")
    html = template.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False))
    (OUT / "report.html").write_text(html, encoding="utf-8")
    print(f"\nWrote {OUT / 'report.html'}")


if __name__ == "__main__":
    main()
