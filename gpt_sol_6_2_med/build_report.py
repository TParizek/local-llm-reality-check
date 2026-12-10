"""Build the offline report from the three original ČSOB exports."""

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from html import escape
from pathlib import Path
from string import Template


HERE = Path(__file__).resolve().parent
DATASET = HERE.parent / "Dataset"
FILES = {
    "card": "csob_kreditni_karta.csv",
    "checking": "csob_osobni_ucet.csv",
    "savings": "csob_sporici_ucet.csv",
}
MONTHS = "Led Úno Bře Dub Kvě Čvn Čvc Srp Zář Říj Lis".split()
MONTH_NAMES = "Leden Únor Březen Duben Květen Červen Červenec Srpen Září Říjen Listopad".split()
PEOPLE = {
    "NOVÁK JANA": "Jana Novák",
    "LUCIE BENEŠOVÁ": "Lucie Benešová",
    "DAVID HORÁK": "David Horák",
    "MARKÉTA KREJČÍ": "Markéta Krejčí",
}
UNKNOWN = "Neznámí příjemci"
PERSONAL = "Převody na osoby"


@dataclass(frozen=True)
class Transaction:
    source: str
    fields: dict
    date: datetime
    cents: int

    def __getitem__(self, field):
        return self.fields[field]

    @property
    def counter_account(self):
        return self["číslo protiúčtu"] + "/" + self["kód banky protiúčtu"]


def read_transactions():
    for source, filename in FILES.items():
        with (DATASET / filename).open(encoding="utf-8-sig", newline="") as stream:
            next(stream)
            assert not next(stream).strip(), filename
            for fields in csv.DictReader(stream, delimiter=";"):
                assert None not in fields and None not in fields.values(), filename
                assert fields["měna"] == "CZK", filename
                date = datetime.strptime(fields["datum zaúčtování"], "%d.%m.%Y")
                amount = Decimal("".join(fields["částka"].split()).replace(",", ".")) * 100
                assert date.year == 2026 and 1 <= date.month <= 11, date
                assert amount == int(amount) and amount, fields["ID transakce"]
                yield Transaction(source, fields, date, int(amount))


def classify(tx, own_accounts):
    operation = tx["označení operace"]
    bank_category = tx["kategorie"]
    counterparty = tx["jméno protistrany"]
    note = tx["vlastní poznámka"] or tx["název trvalého příkazu"]
    message = tx["zpráva"]
    if tx.counter_account in own_accounts:
        return "own_transfer", None
    if tx.cents > 0 and "vrácení" in message.casefold():
        return "expense", bank_category
    if tx.cents > 0 and (counterparty == "TECHNOSYS BRNO S.R.O."
                         or operation == "Zúčtování kladných úroků"):
        return "income", None
    if tx.cents < 0:
        if "Výběr z bankomatu" in (operation, bank_category):
            return "expense", "Hotovost"
        if tx.source == "checking" and bank_category == "Odchozí nezatříděná":
            if counterparty == "MBANK, A.S." or "hypotéka" in note.casefold():
                return "expense", "Hypotéka"
            if counterparty == "GENERALI CZECH REPUBLIC" or "pojištění" in note.casefold():
                return "expense", "Pojištění"
            if counterparty in PEOPLE:
                return "expense", PERSONAL
            if not any((tx["číslo protiúčtu"], counterparty, note, message)):
                return "expense", UNKNOWN
        elif bank_category:
            return "expense", bank_category
    raise ValueError(f"Unclassified transaction {tx['ID transakce']}")


def number(cents):
    return f"{Decimal(cents) / 100:,.2f}".replace(",", " ").replace(".", ",")


def money(cents):
    return f"{number(cents)} Kč"


def share(amount, total):
    return f"{100 * Decimal(amount) / total:.1f}".replace(".", ",") + " %"


def table_row(label, values, emphasis=False):
    css = ' class="total"' if emphasis else ""
    cells = "".join(f"<td>{value}</td>" for value in values)
    return f'<tr{css}><th scope="row">{escape(label)}</th>{cells}</tr>'


def trend_chart(monthly):
    baseline, height, left, step = 248, 200, 74, 79
    unit = 1_000_000  # 10,000 CZK, expressed in cents
    ceiling = ((max(monthly) + unit - 1) // unit) * unit
    peak = max(monthly)
    parts = ['<svg viewBox="0 0 960 287" role="img" aria-labelledby="chart-title">'
             '<title id="chart-title">Čisté výdaje po měsících v tisících Kč. Přesné částky jsou v měsíční tabulce.</title>']
    for tick in range(0, ceiling + 1, unit):
        y = baseline - height * tick / ceiling
        parts.append(f'<path class="gridline" d="M {left} {y:.2f} H 947"/>'
                     f'<text class="axis tick" x="59" y="{y + 4:.2f}">{tick // 100_000}</text>')
    for index, (month, name, amount) in enumerate(zip(MONTHS, MONTH_NAMES, monthly)):
        x = left + index * step + step / 2
        bar_height = height * amount / ceiling
        y = baseline - bar_height
        label = f"{amount / 100_000:.1f}".replace(".", ",")
        style = "bar peak" if amount == peak else "bar"
        parts.append(
            f'<rect class="{style}" x="{x - 23:.1f}" y="{y:.2f}" width="46" height="{bar_height:.2f}" rx="5">'
            f'<title>{name} 2026 · {money(amount)}</title></rect>'
            f'<text class="bar-label" x="{x:.1f}" y="{y - 9:.2f}">{label}</text>'
            f'<text class="axis" x="{x:.1f}" y="274">{month}</text>'
        )
    return "".join(parts) + "</svg>"


def reconcile(transfers, accounts, target, expected):
    sent = [-tx.cents for tx in transfers if tx.source == "checking"
            and tx.counter_account == accounts[target] and tx.cents < 0]
    received = [tx.cents for tx in transfers if tx.source == target
                and tx.counter_account == accounts["checking"] and tx.cents > 0]
    assert Counter(sent) == Counter(received), target
    assert sum(sent) == sum(received) == expected, target
    return len(sent), sum(sent), sum(received)


def main():
    transactions = list(read_transactions())
    ids = [tx["ID transakce"] for tx in transactions]
    assert all(ids) and len(ids) == len(set(ids))
    account_counts = Counter(tx.source for tx in transactions)
    assert account_counts == {"card": 339, "checking": 119, "savings": 22}
    accounts = {}
    for tx in transactions:
        assert accounts.setdefault(tx.source, tx["číslo účtu"]) == tx["číslo účtu"]
    own_accounts = set(accounts.values())
    counts = Counter()
    matrix = defaultdict(lambda: [0] * len(MONTHS))
    persons = defaultdict(list)
    unknown = []
    transfers = []
    refunds = []
    income = 0
    for tx in transactions:
        kind, category = classify(tx, own_accounts)
        counts[kind] += 1
        if kind == "own_transfer":
            transfers.append(tx)
        elif kind == "income":
            income += tx.cents
        else:
            assert category
            matrix[category][tx.date.month - 1] -= tx.cents
            if tx.cents > 0:
                refunds.append(tx)
            if category == PERSONAL:
                persons[tx["jméno protistrany"]].append(-tx.cents)
            if category == UNKNOWN:
                unknown.append(tx)

    card = reconcile(transfers, accounts, "card", 24_546_342)
    savings = reconcile(transfers, accounts, "savings", 11_582_615)
    assert 2 * (card[0] + savings[0]) == len(transfers)
    monthly = [sum(column) for column in zip(*matrix.values())]
    categories = sorted(((name, sum(values)) for name, values in matrix.items()),
                        key=lambda item: (-item[1], item[0]))
    total = sum(monthly)
    top, top_amount = categories[0]
    assert total == sum(amount for _, amount in categories)
    assert sum(counts.values()) == len(transactions)
    assert sum(sum(values) for values in persons.values()) == sum(matrix[PERSONAL])
    assert -sum(tx.cents for tx in unknown) == sum(matrix[UNKNOWN])
    assert sum(tx.cents for tx in transactions) == income - total

    print(f"Source rows: {len(transactions)} ({dict(account_counts)}); prompt lists 477.")
    print(f"Counts by kind: {dict(counts)}; income {money(income)}; "
          f"refunds {len(refunds)} / {money(sum(tx.cents for tx in refunds))}")
    for label, (pairs, sent, received) in (("Credit card", card), ("Savings", savings)):
        print(f"{label}: {pairs} pairs, {money(sent)} outgoing = {money(received)} incoming")
    for name, amount in categories:
        print(f"{name}: {money(amount)}")
    print(f"Net expenses: {money(total)}; monthly average: {money(Decimal(total) / len(MONTHS))}")

    category_rows = []
    for name, amount in categories:
        bar = (f'<span class="meter" aria-hidden="true"><i style="width:{100 * amount / top_amount:.3f}%"></i></span>')
        category_rows.append(table_row(name, [bar, money(amount), share(amount, total)]))
    matrix_rows = [
        table_row(name, [number(value) for value in matrix[name]] + [number(amount)])
        for name, amount in categories
    ]
    people_rows = [
        table_row(PEOPLE[name], [len(values), money(sum(values))])
        for name, values in sorted(persons.items(), key=lambda item: -sum(item[1]))
    ]
    unknown_rows = [
        table_row(tx.date.strftime("%d.%m.%Y"), [money(-tx.cents)])
        for tx in sorted(unknown, key=lambda tx: tx.date)
    ]
    peak_index = monthly.index(max(monthly))
    variables = {
        "total": money(total),
        "average": money(Decimal(total) / len(MONTHS)),
        "top": escape(top),
        "top_detail": f"{money(top_amount)} · {share(top_amount, total)} výdajů",
        "chart": trend_chart(monthly),
        "peak": f"{MONTH_NAMES[peak_index]} · {money(monthly[peak_index])}",
        "categories": "".join(category_rows),
        "category_total": table_row("Celkem", ["", money(total), "100 %"], True),
        "month_headers": "".join(f'<th scope="col" abbr="{name}">{short}</th>'
                                 for short, name in zip(MONTHS, MONTH_NAMES)),
        "matrix": "".join(matrix_rows),
        "month_totals": table_row("Celkem", [number(value) for value in monthly + [total]], True),
        "people": "".join(people_rows),
        "people_total": table_row("Celkem", [sum(map(len, persons.values())), money(sum(matrix[PERSONAL]))], True),
        "unknown": "".join(unknown_rows),
        "unknown_total": table_row("Celkem", [money(sum(matrix[UNKNOWN]))], True),
        "refunds": money(sum(tx.cents for tx in refunds)),
        "count": len(transactions),
        "expenses_count": counts["expense"],
        "income_count": counts["income"],
        "transfer_count": counts["own_transfer"],
        "card_transfer": money(card[1]),
        "savings_transfer": money(savings[1]),
        "card_count": account_counts["card"],
        "checking_count": account_counts["checking"],
        "savings_count": account_counts["savings"],
    }
    template = Template((HERE / "report_template.html").read_text(encoding="utf-8"))
    (HERE / "report.html").write_text(template.substitute(variables), encoding="utf-8")


if __name__ == "__main__":
    main()
