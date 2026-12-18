#!/usr/bin/env python3
"""Parse the CSOB CSVs, classify every transaction exactly once, reconcile,
and render a self-contained report.html."""

import collections
import csv
import io
import json
import os
from decimal import Decimal, ROUND_HALF_UP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET = os.path.join(ROOT, "Dataset")
OUTPUT = os.path.join(ROOT, "report.html")
TEMPLATE = os.path.join(ROOT, "scripts", "report_template.html")

CZ_MONTHS = {
    "01": "leden", "02": "únor", "03": "březen", "04": "duben",
    "05": "květen", "06": "červen", "07": "červenec", "08": "srpen",
    "09": "září", "10": "říjen", "11": "listopad",
}
SHORT_MONTHS = {
    "01": "Led", "02": "Úno", "03": "Bře", "04": "Dub", "05": "Kvě",
    "06": "Čer", "07": "Čvc", "08": "Srp", "09": "Zář", "10": "Říj",
    "11": "Lis",
}

# Account metadata used for cross-checks.
ACCOUNTS = {
    "card": "527481963/0300",
    "personal": "483920175/0300",
    "savings": "483920217/0300",
}


def parse_amount(text):
    cleaned = text.strip().replace("\xa0", "").replace(" ", "").replace(",", ".")
    return Decimal(cleaned)


def round2(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def load_csv(filename):
    with open(os.path.join(DATASET, filename), encoding="utf-8-sig") as fh:
        lines = fh.read().splitlines()
    # Line 1: account preamble, line 2: blank, line 3: header, line 4+: data.
    reader = csv.reader(io.StringIO("\n".join(lines[3:])), delimiter=";", quotechar='"')
    rows = [r for r in reader if r]
    for r in rows:
        assert len(r) == 24, f"{filename}: expected 24 columns, got {len(r)}: {r[:5]}"
    return rows


def month_key(date_str):
    dd, mm, yyyy = date_str.split(".")
    return f"{yyyy}-{mm}"


def czech_date(date_str):
    dd, mm, yyyy = date_str.split(".")
    return f"{dd}.{mm}.{yyyy}"


def classify():
    card_rows = load_csv("csob_kreditni_karta.csv")
    personal_rows = load_csv("csob_osobni_ucet.csv")
    savings_rows = load_csv("csob_sporici_ucet.csv")

    # Basic integrity checks.
    all_rows = [("card", r) for r in card_rows] + \
               [("personal", r) for r in personal_rows] + \
               [("savings", r) for r in savings_rows]
    ids = [r[23] for _, r in all_rows]
    assert len(ids) == len(set(ids)), "Duplicate transaction IDs found"
    for _, r in all_rows:
        assert r[1] and r[2] and r[3] == "CZK", f"Bad row: {r[:4]}"
        m = month_key(r[1])
        assert m.startswith("2026-") and 1 <= int(m.split("-")[1]) <= 11, f"Out of period: {r[1]}"
        assert len(r[16].strip()) == len(r[16]), "Stray whitespace in category"

    # Keep per-account row accounting so every row is assigned exactly once.
    account_assignments = collections.defaultdict(collections.Counter)

    expenses = []   # each: dict with account, date, month, amount (positive = cost, negative = refund)
    incomes = []
    own_transfers = []

    # ---- Credit card ----
    card_repayment_inflow = Decimal("0")
    card_spend_gross = Decimal("0")
    refund_rows = []
    for r in card_rows:
        account_assignments["card"]["total"] += 1
        amount = parse_amount(r[2])
        op = r[12].strip()
        bank_cat = r[16].strip()
        msg = r[15].strip()
        date = czech_date(r[1])
        mk = month_key(r[1])

        if op == "Splátka úvěru":
            assert amount > 0, f"Card repayment should be positive: {amount}"
            own_transfers.append({
                "account": "card", "kind": "card_repayment_inflow", "date": date,
                "month": mk, "amount": amount, "counterparty": r[7].strip(),
                "operation": op, "note": r[14].strip(), "message": msg,
            })
            card_repayment_inflow += amount
            account_assignments["card"]["own_transfer"] += 1
        elif op == "Čerpání úvěru platební kartou":
            is_refund = amount > 0 and "Vrácení" in msg
            if amount > 0:
                assert is_refund, f"Unexpected positive card spend without refund text: {r}"
            # Expense contribution: spending is positive cost, refund offsets it.
            contribution = -amount
            if is_refund:
                refund_rows.append({"date": date, "amount": amount, "message": msg, "category": bank_cat})
                card_spend_gross -= amount  # gross spend excludes refund (subtract negative contribution)
            category = "Hotovost" if bank_cat == "Výběr z bankomatu" else bank_cat
            assert category, f"Missing card category on row {r[0]}: {r}"
            expenses.append({
                "account": "card", "date": date, "month": mk,
                "amount": contribution, "category": category,
                "counterparty": r[7].strip(), "operation": op,
                "note": r[14].strip(), "message": msg,
                "refund": is_refund,
            })
            account_assignments["card"]["expense"] += 1
        else:
            raise AssertionError(f"Unhandled card operation: {op}")

    # Gross card spending = sum of positive costs before refunds.
    gross_card_spending = sum(
        e["amount"] for e in expenses if e["account"] == "card" and not e["refund"]
    )
    refund_total = sum(r["amount"] for r in refund_rows)

    # ---- Personal account ----
    personal_card_repayment_out = Decimal("0")
    personal_savings_transfer_out = Decimal("0")
    salary_total = Decimal("0")
    salary_rows = 0
    for r in personal_rows:
        account_assignments["personal"]["total"] += 1
        amount = parse_amount(r[2])
        op = r[12].strip()
        bank_cat = r[16].strip()
        counterparty = r[7].strip()
        note = r[14].strip()
        msg = r[15].strip()
        date = czech_date(r[1])
        mk = month_key(r[1])

        if op == "Příchozí úhrada okamžitá":
            assert amount > 0 and bank_cat == "Příjem", f"Unexpected personal inflow: {r}"
            incomes.append({
                "account": "personal", "source": "salary", "date": date,
                "month": mk, "amount": amount, "counterparty": counterparty,
            })
            salary_total += amount
            salary_rows += 1
            account_assignments["personal"]["income"] += 1
        elif op == "Splátka kreditní karty":
            assert amount < 0
            own_transfers.append({
                "account": "personal", "kind": "card_repayment", "date": date,
                "month": mk, "amount": -amount, "counterparty": counterparty,
                "operation": op, "note": note, "message": msg,
            })
            personal_card_repayment_out += -amount
            account_assignments["personal"]["own_transfer"] += 1
        elif op == "Bezhotovostní převod EB" and note == "Na spořicí":
            assert amount < 0
            own_transfers.append({
                "account": "personal", "kind": "savings_transfer", "date": date,
                "month": mk, "amount": -amount, "counterparty": counterparty,
                "operation": op, "note": note, "message": msg,
            })
            personal_savings_transfer_out += -amount
            account_assignments["personal"]["own_transfer"] += 1
        elif bank_cat == "Provoz domácnosti":
            assert amount < 0, f"Utility expense should be negative: {r}"
            expenses.append({
                "account": "personal", "date": date, "month": mk,
                "amount": -amount, "category": "Provoz domácnosti",
                "counterparty": counterparty, "operation": op,
                "note": note, "message": msg, "refund": False,
            })
            account_assignments["personal"]["expense"] += 1
        elif op in ("Odchozí úhrada okamžitá", "Trvalý příkaz elektronicky 214",
                    "Trvalý příkaz elektronicky 215") and bank_cat == "Odchozí nezatříděná":
            assert amount < 0, f"Personal expense should be negative: {r}"
            if counterparty == "MBANK, A.S.":
                category = "Hypotéka"
            elif counterparty == "GENERALI CZECH REPUBLIC":
                category = "Pojištění"
            elif counterparty:
                category = "Převody na osoby"
            else:
                category = "Neznámí příjemci"
            expenses.append({
                "account": "personal", "date": date, "month": mk,
                "amount": -amount, "category": category,
                "counterparty": counterparty, "operation": op,
                "note": note, "message": msg, "refund": False,
            })
            account_assignments["personal"]["expense"] += 1
        else:
            raise AssertionError(f"Unhandled personal row: {r}")

    # ---- Savings account ----
    savings_inflow = Decimal("0")
    savings_inflow_rows = 0
    interest_total = Decimal("0")
    interest_rows = 0
    for r in savings_rows:
        account_assignments["savings"]["total"] += 1
        amount = parse_amount(r[2])
        op = r[12].strip()
        bank_cat = r[16].strip()
        msg = r[15].strip()
        date = czech_date(r[1])
        mk = month_key(r[1])

        if op == "Příchozí úhrada okamžitá":
            assert amount > 0 and bank_cat == "Příjem", f"Unexpected savings inflow: {r}"
            savings_inflow += amount
            savings_inflow_rows += 1
            own_transfers.append({
                "account": "savings", "kind": "savings_inflow", "date": date,
                "month": mk, "amount": amount, "counterparty": r[7].strip(),
                "operation": op, "note": r[14].strip(), "message": msg,
            })
            account_assignments["savings"]["own_transfer"] += 1
        elif op == "Zúčtování kladných úroků":
            assert amount > 0, f"Interest should be positive: {r}"
            incomes.append({
                "account": "savings", "source": "interest", "date": date,
                "month": mk, "amount": amount, "counterparty": "",
            })
            interest_total += amount
            interest_rows += 1
            account_assignments["savings"]["income"] += 1
        else:
            raise AssertionError(f"Unhandled savings operation: {op} ({r})")

    # ---- Accounting assertions ----
    counts = {
        "card": len(card_rows),
        "personal": len(personal_rows),
        "savings": len(savings_rows),
        "total": len(all_rows),
        "expenseRows": len(expenses),
        "incomeRows": len(incomes),
        "ownTransferRows": len(own_transfers),
    }
    assert counts["expenseRows"] + counts["incomeRows"] + counts["ownTransferRows"] == counts["total"]
    for account, expected in (("card", 339), ("personal", 119), ("savings", 22)):
        assert account_assignments[account]["total"] == expected
        assert sum(
            v for k, v in account_assignments[account].items() if k != "total"
        ) == expected

    # ---- Cross-checks ----
    card_repayments_total = sum(
        t["amount"] for t in own_transfers if t["kind"] == "card_repayment"
    )
    savings_transfers_total = sum(
        t["amount"] for t in own_transfers if t["kind"] == "savings_transfer"
    )
    assert card_repayment_inflow == card_repayments_total == Decimal("245463.42"), \
        f"Card repayment mismatch: card inflow {card_repayment_inflow}, personal out {card_repayments_total}"
    assert savings_inflow == savings_transfers_total == Decimal("115826.15"), \
        f"Savings transfer mismatch: savings inflow {savings_inflow}, personal out {savings_transfers_total}"
    assert personal_card_repayment_out == card_repayment_inflow
    assert personal_savings_transfer_out == savings_inflow
    assert salary_total == Decimal("638000.00") and salary_rows == 11
    assert interest_rows == 11 and savings_inflow_rows == 11
    assert counts["ownTransferRows"] == 42

    # ---- Aggregation ----
    total_expenses = sum(e["amount"] for e in expenses)
    total_income = sum(i["amount"] for i in incomes)

    cat_totals = collections.defaultdict(Decimal)
    cat_counts = collections.defaultdict(int)
    cat_by_month = collections.defaultdict(lambda: collections.defaultdict(Decimal))
    month_totals = collections.defaultdict(Decimal)
    for e in expenses:
        cat_totals[e["category"]] += e["amount"]
        cat_counts[e["category"]] += 1
        cat_by_month[e["category"]][e["month"]] += e["amount"]
        month_totals[e["month"]] += e["amount"]

    assert sum(cat_totals.values()) == total_expenses
    assert sum(month_totals.values()) == total_expenses

    months_sorted = sorted(month_totals)
    assert len(months_sorted) == 11

    def pct(part, whole):
        return float(round2(part / whole * 100)) if whole else 0.0

    categories = []
    for name, val in sorted(cat_totals.items(), key=lambda kv: (-kv[1], kv[0])):
        categories.append({
            "name": name,
            "total": float(round2(val)),
            "count": cat_counts[name],
            "pct": pct(val, total_expenses),
            "byMonth": {
                m: float(round2(cat_by_month[name].get(m, Decimal("0"))))
                for m in months_sorted
            },
        })

    months = []
    for m in months_sorted:
        mm = m.split("-")[1]
        months.append({
            "key": m,
            "label": SHORT_MONTHS[mm],
            "name": CZ_MONTHS[mm],
            "total": float(round2(month_totals[m])),
        })

    monthly_avg = round2(total_expenses / Decimal(len(months_sorted)))

    # Persons: personal outflows to individuals, per person.
    person_tx = collections.defaultdict(list)
    for e in expenses:
        if e["category"] == "Převody na osoby":
            person_tx[e["counterparty"]].append({
                "date": e["date"],
                "amount": float(round2(e["amount"])),
            })
    persons = []
    for name, txs in sorted(person_tx.items(), key=lambda kv: -sum(t["amount"] for t in kv[1])):
        total = sum(Decimal(str(t["amount"])) for t in txs)
        persons.append({
            "name": name,
            "count": len(txs),
            "total": float(round2(total)),
            "pct": pct(total, total_expenses),
            "transactions": sorted(txs, key=lambda t: t["date"].split(".")[::-1]),
        })
    persons_total = sum(Decimal(str(p["total"])) for p in persons)
    assert persons_total == cat_totals["Převody na osoby"]

    # Unknown counterparty rows (no counterparty, note or message at all).
    unknowns = []
    for e in expenses:
        if e["category"] == "Neznámí příjemci":
            unknowns.append({"date": e["date"], "amount": float(round2(e["amount"]))})
    unknowns.sort(key=lambda u: u["date"].split(".")[::-1])
    unknowns_total = sum(Decimal(str(u["amount"])) for u in unknowns)
    assert unknowns_total == cat_totals["Neznámí příjemci"]

    largest = categories[0]

    reconciliation = {
        "cardRows": counts["card"],
        "personalRows": counts["personal"],
        "savingsRows": counts["savings"],
        "totalRows": counts["total"],
        "statedRows": 477,
        "statedCardRows": 338,
        "statedPersonalRows": 118,
        "statedSavingsRows": 21,
        "expenseRows": counts["expenseRows"],
        "incomeRows": counts["incomeRows"],
        "ownTransferRows": counts["ownTransferRows"],
        "cardRepayments": float(round2(card_repayments_total)),
        "cardInflows": float(round2(card_repayment_inflow)),
        "savingsTransfers": float(round2(savings_transfers_total)),
        "savingsInflows": float(round2(savings_inflow)),
        "salaryTotal": float(round2(salary_total)),
        "interestTotal": float(round2(interest_total)),
        "incomeTotal": float(round2(total_income)),
        "grossCardSpending": float(round2(gross_card_spending)),
        "refundTotal": float(round2(refund_total)),
        "refundCount": len(refund_rows),
        "refunds": [
            {"date": r["date"], "amount": float(round2(r["amount"])), "message": r["message"]}
            for r in refund_rows
        ],
        "categorySum": float(round2(sum(cat_totals.values()))),
        "grandTotal": float(round2(total_expenses)),
        "allOk": True,
    }
    assert reconciliation["categorySum"] == reconciliation["grandTotal"]

    data = {
        "generated": "17. 12. 2026",
        "period": "leden – listopad 2026",
        "months": months,
        "categories": categories,
        "totals": {
            "expenses": float(round2(total_expenses)),
            "monthlyAvg": float(round2(monthly_avg)),
            "income": float(round2(total_income)),
            "largest": {
                "name": largest["name"],
                "total": largest["total"],
                "pct": largest["pct"],
            },
        },
        "persons": persons,
        "personsTotal": float(round2(persons_total)),
        "unknowns": unknowns,
        "unknownsTotal": float(round2(unknowns_total)),
        "reconciliation": reconciliation,
    }

    # Print reconciliation summary.
    print("=" * 66)
    print("RECONCILIATION SUMMARY (CSOB Jan-Nov 2026)")
    print("=" * 66)
    print(f"Rows parsed: card {counts['card']}, personal {counts['personal']}, "
          f"savings {counts['savings']} = {counts['total']}")
    print(f"  (stated in task: 338 + 118 + 21 = 477; actual difference: +{counts['total'] - 477})")
    print(f"Row classification: {counts['expenseRows']} expenses, "
          f"{counts['incomeRows']} incomes, {counts['ownTransferRows']} own transfers")
    print(f"Own-transfer rows exclude from spending; every row assigned exactly once: OK")
    print("-" * 66)
    print(f"Card repayments personal out : {card_repayments_total:>12,.2f}")
    print(f"Card inflows 'Splátka úvěru' : {card_repayment_inflow:>12,.2f}  MATCH")
    print(f"Savings transfers personal   : {savings_transfers_total:>12,.2f}")
    print(f"Savings inflows              : {savings_inflow:>12,.2f}  MATCH")
    print("-" * 66)
    print(f"Salary (11 x 58,000)         : {salary_total:>12,.2f}")
    print(f"Savings interest (11 months) : {interest_total:>12,.2f}")
    print(f"Total income                 : {total_income:>12,.2f}")
    print(f"Gross card spending          : {gross_card_spending:>12,.2f}")
    print(f"Refunds ({len(refund_rows)} rows)          : {refund_total:>12,.2f} (reduces spending)")
    print(f"Category totals sum          : {reconciliation['categorySum']:>12,.2f}")
    print(f"Grand total expenses         : {reconciliation['grandTotal']:>12,.2f}  MATCH")
    print(f"Monthly average (11 months)  : {monthly_avg:>12,.2f}")
    print("-" * 66)
    print("Categories (net of refunds):")
    for c in categories:
        print(f"  {c['name']:<22} {c['total']:>12,.2f}  {c['pct']:>5.2f}%  n={c['count']}")
    print("-" * 66)
    print("Persons:")
    for p in persons:
        print(f"  {p['name']:<22} {p['total']:>12,.2f}  n={p['count']}")
    print(f"  TOTAL                  {reconciliation['grandTotal'] and float(persons_total):>12,.2f}")
    print("Unknown counterparty rows:")
    for u in unknowns:
        print(f"  {u['date']}  {u['amount']:>12,.2f}")
    print(f"  TOTAL                  {float(unknowns_total):>12,.2f}")
    print("=" * 66)

    return data


def build():
    data = classify()
    with open(TEMPLATE, encoding="utf-8") as fh:
        template = fh.read()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = template.replace("/*__DATA__*/null", payload)
    assert payload in html, "Data placeholder was not replaced"
    with open(OUTPUT, "w", encoding="utf-8") as fh:
        fh.write(html)
    print(f"Wrote {OUTPUT} ({len(html):,} bytes)")
    print(f"Self-contained: external http(s) links = {html.count('http://') + html.count('https://')}")


if __name__ == "__main__":
    build()
