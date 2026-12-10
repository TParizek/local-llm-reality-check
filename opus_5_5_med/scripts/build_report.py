"""Parse the three ČSOB exports, classify every transaction, print a reconciliation
summary and render a self-contained report.html.

Usage: python3 scripts/build_report.py  (run from anywhere)
"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT.parent / "Dataset"
OUT_HTML = ROOT / "report.html"
OUT_CSV = ROOT / "data" / "classified_transactions.csv"

FILES = {
    "kreditni_karta": "csob_kreditni_karta.csv",
    "osobni_ucet": "csob_osobni_ucet.csv",
    "sporici_ucet": "csob_sporici_ucet.csv",
}
PERSONAL, CARD, SAVINGS = "483920175", "527481963", "483920217"
OWN_ACCOUNTS = {PERSONAL, CARD, SAVINGS}
MONTHS = [f"2026-{m:02d}" for m in range(1, 12)]
MONTH_NAMES = ["Leden", "Únor", "Březen", "Duben", "Květen", "Červen",
               "Červenec", "Srpen", "Září", "Říjen", "Listopad"]

CAT_CASH = "Hotovost"
CAT_MORTGAGE = "Hypotéka"
CAT_INSURANCE = "Pojištění"
CAT_PEOPLE = "Převody na osoby"
CAT_UNKNOWN = "Neznámí příjemci"
COMPANY_MARKERS = re.compile(r"\b(S\.R\.O\.|A\.S\.|SPOL\.|LLC|INC|GMBH)\b|,", re.I)

EXPECTED_CARD_REPAYMENTS = 245463.42
EXPECTED_SAVINGS_TRANSFERS = 115826.15


def parse_amount(s):
    return float(s.replace("\xa0", "").replace(" ", "").replace(",", "."))


def load():
    txs = []
    for account, fname in FILES.items():
        with open(DATASET / fname, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f, delimiter=";"))
        data = [r for r in rows[3:] if any(c.strip() for c in r)]
        for r in data:
            d, m, y = r[1].split(".")
            txs.append({
                "id": r[23],
                "account": account,
                "date": f"{y}-{m}-{d}",
                "month": f"{y}-{m}",
                "amount": parse_amount(r[2]),
                "cp_account": r[5].strip(),
                "cp_name": r[7].strip(),
                "op": r[12].strip(),
                "note": r[14].strip(),
                "message": r[15].strip(),
                "bank_cat": r[16].strip(),
            })
        print(f"Loaded {len(data):4d} rows from {fname}")
    return txs


def merchant(tx):
    m = re.search(r"Místo:\s*(.+)$", tx["message"])
    return m.group(1).strip() if m else ""


def classify(tx):
    """Return (kind, category). Raises on anything the rules don't cover."""
    amt, op, acct = tx["amount"], tx["op"], tx["account"]

    if tx["cp_account"] in OWN_ACCOUNTS or tx["note"] == "Na spořicí" \
            or op in ("Splátka kreditní karty", "Splátka úvěru"):
        return "own_transfer", None

    if amt > 0:
        if "Vrácení" in tx["message"]:
            return "expense", tx["bank_cat"]
        if "TECHNOSYS BRNO" in tx["cp_name"].upper():
            return "income", "Mzda"
        if op == "Zúčtování kladných úroků":
            return "income", "Úroky ze spoření"
        raise ValueError(f"Unhandled inflow: {tx}")

    if op == "Výběr z bankomatu" or tx["bank_cat"] == "Výběr z bankomatu":
        return "expense", CAT_CASH
    if acct == "kreditni_karta":
        return "expense", tx["bank_cat"]

    if tx["bank_cat"] and tx["bank_cat"] != "Odchozí nezatříděná":
        return "expense", tx["bank_cat"]
    name = tx["cp_name"].upper()
    if "MBANK" in name or "hypot" in tx["note"].lower():
        return "expense", CAT_MORTGAGE
    if "GENERALI" in name or "pojišt" in tx["note"].lower():
        return "expense", CAT_INSURANCE
    if not (tx["cp_name"] or tx["cp_account"] or tx["note"] or tx["message"]):
        return "expense", CAT_UNKNOWN
    if tx["cp_name"] and not COMPANY_MARKERS.search(tx["cp_name"]):
        return "expense", CAT_PEOPLE
    raise ValueError(f"Unhandled outflow: {tx}")


def r2(x):
    return round(x + 0.0, 2)


def main():
    txs = load()
    for tx in txs:
        tx["kind"], tx["category"] = classify(tx)
        # Spending is positive; refunds become negative and offset their category.
        tx["spend"] = -tx["amount"] if tx["kind"] == "expense" else 0.0

    ids = [t["id"] for t in txs]
    assert len(ids) == len(set(ids)), "duplicate transaction IDs"
    assert all(t["month"] in MONTHS for t in txs), "transaction outside Jan–Nov 2026"

    expenses = [t for t in txs if t["kind"] == "expense"]
    cat_tot = defaultdict(float)
    matrix = defaultdict(lambda: defaultdict(float))
    for t in expenses:
        cat_tot[t["category"]] += t["spend"]
        matrix[t["category"]][t["month"]] += t["spend"]
    grand = sum(t["spend"] for t in expenses)
    assert abs(grand - sum(cat_tot.values())) < 0.005
    month_tot = {m: sum(matrix[c][m] for c in cat_tot) for m in MONTHS}
    assert abs(grand - sum(month_tot.values())) < 0.005

    repay_out = -sum(t["amount"] for t in txs if t["account"] == "osobni_ucet" and t["op"] == "Splátka kreditní karty")
    repay_in = sum(t["amount"] for t in txs if t["account"] == "kreditni_karta" and t["op"] == "Splátka úvěru")
    sav_out = -sum(t["amount"] for t in txs if t["account"] == "osobni_ucet" and t["kind"] == "own_transfer" and t["cp_account"] == SAVINGS)
    sav_in = sum(t["amount"] for t in txs if t["account"] == "sporici_ucet" and t["kind"] == "own_transfer")
    checks = {
        "card_repayments_out": r2(repay_out), "card_repayments_in": r2(repay_in),
        "savings_transfers_out": r2(sav_out), "savings_transfers_in": r2(sav_in),
    }
    assert abs(repay_out - repay_in) < 0.005 and abs(repay_in - EXPECTED_CARD_REPAYMENTS) < 0.005
    assert abs(sav_out - sav_in) < 0.005 and abs(sav_in - EXPECTED_SAVINGS_TRANSFERS) < 0.005
    own_net = sum(t["amount"] for t in txs if t["kind"] == "own_transfer")
    assert abs(own_net) < 0.005, "own transfers must net to zero across accounts"

    # ---- reconciliation summary ----
    kinds = Counter(t["kind"] for t in txs)
    print("\n=== RECONCILIATION ===")
    print(f"Total transactions: {len(txs)}  (by account: {dict(Counter(t['account'] for t in txs))})")
    for k in ("expense", "income", "own_transfer"):
        print(f"  {k:13s} {kinds[k]:4d}  sum of raw amounts {sum(t['amount'] for t in txs if t['kind'] == k):14,.2f}")
    assert sum(kinds.values()) == len(txs)
    print(f"Card repayments:  personal out {repay_out:,.2f} = card in {repay_in:,.2f}")
    print(f"Savings transfer: personal out {sav_out:,.2f} = savings in {sav_in:,.2f}")
    print(f"Own transfers net across accounts: {own_net:.2f}")
    print("\nExpense totals per category:")
    cnt = Counter(t["category"] for t in expenses)
    for c, v in sorted(cat_tot.items(), key=lambda x: -x[1]):
        print(f"  {c:24s} {cnt[c]:4d} tx  {v:14,.2f}")
    print(f"  {'GRAND TOTAL':24s} {len(expenses):4d} tx  {grand:14,.2f}")
    refunds = [t for t in expenses if t["spend"] < 0]
    print(f"Refunds offsetting spend: {len(refunds)} tx, {sum(t['spend'] for t in refunds):,.2f}")
    inc = defaultdict(float)
    for t in txs:
        if t["kind"] == "income":
            inc[t["category"]] += t["amount"]
    print("Income:", {k: r2(v) for k, v in inc.items()})

    # ---- report payload ----
    cats = sorted(cat_tot, key=lambda c: -cat_tot[c])
    people = defaultdict(lambda: {"count": 0, "total": 0.0, "months": defaultdict(float), "account": ""})
    for t in expenses:
        if t["category"] == CAT_PEOPLE:
            p = people[t["cp_name"]]
            p["count"] += 1
            p["total"] += t["spend"]
            p["months"][t["month"]] += t["spend"]
            p["account"] = t["cp_account"]
    payload = {
        "months": MONTHS,
        "monthNames": MONTH_NAMES,
        "categories": cats,
        "catTotals": {c: r2(cat_tot[c]) for c in cats},
        "catCounts": {c: cnt[c] for c in cats},
        "matrix": {c: {m: r2(matrix[c][m]) for m in MONTHS} for c in cats},
        "monthTotals": {m: r2(month_tot[m]) for m in MONTHS},
        "grand": r2(grand),
        "expenseCount": len(expenses),
        "people": sorted(
            [{"name": n, "account": v["account"], "count": v["count"], "total": r2(v["total"]),
              "months": {m: r2(v["months"][m]) for m in MONTHS}} for n, v in people.items()],
            key=lambda p: -p["total"]),
        "unknown": [{"date": t["date"], "amount": r2(t["amount"]), "op": t["op"]}
                    for t in sorted(expenses, key=lambda t: t["date"]) if t["category"] == CAT_UNKNOWN],
        "refunds": [{"date": t["date"], "amount": r2(t["amount"]), "merchant": merchant(t), "category": t["category"]}
                    for t in sorted(refunds, key=lambda t: t["date"])],
        "income": {k: r2(v) for k, v in inc.items()},
        "kinds": {k: kinds[k] for k in ("expense", "income", "own_transfer")},
        "accountCounts": dict(Counter(t["account"] for t in txs)),
        "total": len(txs),
        "checks": checks,
        "ownTransferCounts": {
            "repayments": sum(1 for t in txs if t["op"] == "Splátka kreditní karty"),
            "savings": sum(1 for t in txs if t["account"] == "osobni_ucet" and t["cp_account"] == SAVINGS),
        },
    }

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "account", "date", "amount", "kind", "category", "spend", "counterparty", "op", "note", "message"])
        for t in sorted(txs, key=lambda t: (t["date"], t["account"])):
            w.writerow([t["id"], t["account"], t["date"], f"{t['amount']:.2f}", t["kind"], t["category"] or "",
                        f"{t['spend']:.2f}", t["cp_name"], t["op"], t["note"], t["message"]])

    template = (ROOT / "scripts" / "report_template.html").read_text(encoding="utf-8")
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    OUT_HTML.write_text(template.replace("/*__DATA__*/null", data_json), encoding="utf-8")
    print(f"\nWrote {OUT_HTML} and {OUT_CSV}")


if __name__ == "__main__":
    main()
