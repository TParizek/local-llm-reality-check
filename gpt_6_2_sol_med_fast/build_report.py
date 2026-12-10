"""Rebuild report.html from the three original ČSOB exports."""
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from html import escape
from pathlib import Path
from string import Template
from xml.etree import ElementTree

OUTPUT = Path(__file__).resolve().parent
DATASET = OUTPUT.parent / "Dataset"
FILES = {
    "card": "csob_kreditni_karta.csv",
    "checking": "csob_osobni_ucet.csv",
    "savings": "csob_sporici_ucet.csv",
}
ACCOUNTS = {
    "card": "527481963/0300",
    "checking": "483920175/0300",
    "savings": "483920217/0300",
}
ACCOUNT_LABELS = {
    "card": "Kreditní karta",
    "checking": "Běžný účet",
    "savings": "Spořicí účet",
}
BRIEF_COUNTS = {"card": 338, "checking": 118, "savings": 21}
TRANSFER_CHECKS = {"card": 24546342, "savings": 11582615}
PERSON_TRANSFERS = "Převody na osoby"
UNKNOWN = "Neznámí příjemci"
PEOPLE = {
    "NOVÁK JANA": "Jana Novák",
    "LUCIE BENEŠOVÁ": "Lucie Benešová",
    "MARKÉTA KREJČÍ": "Markéta Krejčí",
    "DAVID HORÁK": "David Horák",
}
MONTHS = (
    "Leden", "Únor", "Březen", "Duben", "Květen", "Červen",
    "Červenec", "Srpen", "Září", "Říjen", "Listopad",
)
MONTH_SHORT = ("Led", "Úno", "Bře", "Dub", "Kvě", "Čvn", "Čvc", "Srp", "Zář", "Říj", "Lis")


@dataclass(frozen=True)
class Transaction:
    account: str
    transaction_id: str
    booked: date
    amount: int
    counteraccount: str
    name: str
    operation: str
    note: str
    message: str
    category: str


@dataclass(frozen=True)
class Classification:
    kind: str
    category: str = ""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse_export(account, filename):
    with (DATASET / filename).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter=";")
        next(reader)  # Title
        next(reader)  # Blank line
        header = next(reader)
        require(len(header) == 24 and header[-1] == "ID transakce", f"Unexpected header in {filename}")
        for row in reader:
            location = f"{filename}:{reader.line_num}"
            require(len(row) == len(header), f"Invalid row width at {location}")
            require(row[0] == ACCOUNTS[account] and row[3] == "CZK", f"Unexpected account or currency at {location}")
            booked = datetime.strptime(row[1], "%d.%m.%Y").date()
            require(booked.year == 2026 and 1 <= booked.month <= 11, f"Unexpected date at {location}")
            cents = Decimal("".join(row[2].split()).replace(",", ".")) * 100
            require(cents == int(cents) and cents != 0, f"Invalid amount at {location}")
            require(bool(row[23].strip()), f"Missing transaction ID at {location}")
            yield Transaction(
                account, row[23].strip(), booked, int(cents),
                "/".join(row[i].strip() for i in (5, 6)).rstrip("/"),
                row[7].strip(), row[12].strip(), row[14].strip(),
                row[15].strip(), row[16].strip(),
            )


def classify(tx):
    repayment = tx.operation in {"Splátka kreditní karty", "Splátka úvěru"}
    if repayment or tx.note == "Na spořicí" or tx.counteraccount in ACCOUNTS.values():
        return Classification("own_transfer")
    if tx.amount > 0:
        if "vrácení" in tx.message.casefold():
            require(bool(tx.category), f"Missing refund category for {tx.transaction_id}")
            return Classification("expense", tx.category)
        if tx.name.upper() == "TECHNOSYS BRNO S.R.O." or tx.operation == "Zúčtování kladných úroků":
            return Classification("income")
    elif "Výběr z bankomatu" in (tx.operation, tx.category):
        return Classification("expense", "Hotovost")
    elif not any((tx.counteraccount, tx.name, tx.note, tx.message)):
        return Classification("expense", UNKNOWN)
    elif tx.account == "card" and tx.category:
        return Classification("expense", tx.category)
    elif tx.account == "checking":
        if tx.category and tx.category != "Odchozí nezatříděná":
            return Classification("expense", tx.category)
        if tx.name.upper() == "MBANK, A.S." or "hypotéka" in tx.note.casefold():
            return Classification("expense", "Hypotéka")
        if tx.name.upper() == "GENERALI CZECH REPUBLIC":
            return Classification("expense", "Pojištění auta")
        if tx.name.upper() in PEOPLE:
            return Classification("expense", PERSON_TRANSFERS)
    raise ValueError(f"No classification for {tx.account} transaction {tx.transaction_id}")


def reconcile_transfers(transfers):
    checked = 0
    for target, expected in TRANSFER_CHECKS.items():
        outflows = Counter(
            (tx.booked, -tx.amount) for tx in transfers
            if tx.account == "checking" and tx.amount < 0 and tx.counteraccount == ACCOUNTS[target]
        )
        inflows = Counter(
            (tx.booked, tx.amount) for tx in transfers
            if tx.account == target and tx.amount > 0 and tx.counteraccount == ACCOUNTS["checking"]
        )
        out_total = sum(amount * count for (_, amount), count in outflows.items())
        in_total = sum(amount * count for (_, amount), count in inflows.items())
        require(outflows == inflows and out_total == in_total == expected, f"Transfer mismatch for {target}")
        checked += outflows.total() + inflows.total()
        print(f"  checking → {target}: {outflows.total()} pairs; {money(out_total)} out / {money(in_total)} in")
    require(checked == len(transfers), "Unmatched own transfer")


def number(amount):
    return f"{Decimal(amount) / 100:,.2f}".replace(",", " ").replace(".", ",").replace("-", "−")


def money(amount):
    return f"{number(amount)} Kč"


def percentage(value, total):
    return f"{100 * Decimal(value) / total:.1f}".replace(".", ",") + " %"


def monthly_chart(totals, average):
    width, height = 1000, 262
    left, top, baseline = 55, 20, 220
    maximum = max(1000000, ((max(totals) + 999999) // 1000000) * 1000000)
    stride = (width - left - 12) / len(totals)

    def y(value):
        return baseline - value / maximum * (baseline - top)

    peak = max(totals)
    chart = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        'role="img" aria-labelledby="chart-title chart-desc">',
        '<title id="chart-title">Měsíční výdaje</title>',
        '<desc id="chart-desc">' + escape("; ".join(
            f"{month}: {money(value)}" for month, value in zip(MONTHS, totals)
        )) + '</desc>',
    ]
    for tick in range(0, maximum + 1, 2000000):
        chart.append(
            f'<line class="gridline" x1="{left}" y1="{y(tick):.2f}" x2="988" y2="{y(tick):.2f}"/>'
            f'<text class="axis" x="44" y="{y(tick) + 4:.2f}" text-anchor="end">{tick // 100000} tis.</text>'
        )
    for index, value in enumerate(totals):
        x = left + stride * (index + 0.5)
        bar_y = y(value)
        color = " peak" if value == peak else ""
        chart.append(
            f'<rect class="bar{color}" x="{x - 24:.2f}" y="{bar_y:.2f}" width="48" '
            f'height="{baseline - bar_y:.2f}" rx="5"><title>{MONTHS[index]}: {money(value)}</title></rect>'
            f'<text class="axis month" x="{x:.2f}" y="245" text-anchor="middle">{MONTH_SHORT[index]}</text>'
            f'<text class="bar-value" x="{x:.2f}" y="{bar_y - 9:.2f}" text-anchor="middle">'
            f'{round(value / 100):,}'.replace(",", " ") + '</text>'
        )
    chart.append(
        f'<line class="average-line" x1="{left}" y1="{y(average):.2f}" x2="988" '
        f'y2="{y(average):.2f}"><title>Průměr: {money(average)}</title></line></svg>'
    )
    svg = "".join(chart)
    ElementTree.fromstring(svg)
    return svg


def cells(values):
    return "".join(f"<td>{number(value)}</td>" for value in values)


def build():
    transactions = [tx for account, filename in FILES.items() for tx in parse_export(account, filename)]
    identifiers = {(tx.account, tx.transaction_id) for tx in transactions}
    require(len(identifiers) == len(transactions), "Duplicate transaction ID within an account")
    classified = [(tx, classify(tx)) for tx in transactions]
    counts = Counter(result.kind for _, result in classified)
    accounts = Counter(tx.account for tx in transactions)
    net_amounts = Counter()
    category_counts = Counter()
    matrix = defaultdict(lambda: [0] * len(MONTHS))
    people = defaultdict(list)
    unknown = []
    transfers = []
    refunds = []

    for tx, result in classified:
        net_amounts[result.kind] += tx.amount
        if result.kind == "own_transfer":
            transfers.append(tx)
        if result.kind != "expense":
            continue
        category_counts[result.category] += 1
        matrix[result.category][tx.booked.month - 1] -= tx.amount
        if tx.amount > 0:
            refunds.append(tx)
        if result.category == PERSON_TRANSFERS:
            people[PEOPLE[tx.name.upper()]].append(-tx.amount)
        if result.category == UNKNOWN:
            unknown.append(tx)

    ranked = sorted(matrix, key=lambda category: (-sum(matrix[category]), category))
    totals = [sum(column) for column in zip(*(matrix[category] for category in ranked))]
    grand_total = sum(totals)
    average = round(Decimal(grand_total) / len(MONTHS))
    largest = ranked[0]
    largest_total = sum(matrix[largest])
    require(sum(counts.values()) == len(transactions), "Classification count mismatch")
    require(sum(category_counts.values()) == counts["expense"], "Category count mismatch")
    require(grand_total == -net_amounts["expense"], "Expense amount mismatch")
    require(sum(sum(values) for values in people.values()) == sum(matrix[PERSON_TRANSFERS]), "Person total mismatch")
    require(-sum(tx.amount for tx in unknown) == sum(matrix[UNKNOWN]), "Unknown total mismatch")

    print(f"Source rows: {len(transactions)} (brief: {sum(BRIEF_COUNTS.values())})")
    for account in FILES:
        print(f"  {account}: {accounts[account]} (brief: {BRIEF_COUNTS[account]})")
    print("Classification (signed bank amounts):")
    for kind in ("expense", "income", "own_transfer"):
        print(f"  {kind}: {counts[kind]} | {money(net_amounts[kind])}")
    print("Own-transfer reconciliation:")
    reconcile_transfers(transfers)
    print("Expenses by category (net of refunds):")
    for category in ranked:
        print(f"  {category}: {category_counts[category]} | {money(sum(matrix[category]))}")
    print(f"  Total: {money(grand_total)}; refunds: {len(refunds)} / {money(sum(tx.amount for tx in refunds))}")

    category_rows = []
    matrix_rows = []
    for category in ranked:
        value = sum(matrix[category])
        label = escape(category)
        fill = 100 * value / largest_total
        category_rows.append(
            f'<tr><th scope="row">{label}</th><td class="meter-cell">'
            f'<div class="meter" aria-hidden="true"><span style="width:{fill:.3f}%"></span></div></td>'
            f'<td>{number(value)}</td><td>{percentage(value, grand_total)}</td></tr>'
        )
        matrix_rows.append(
            f'<tr><th scope="row">{label}</th>{cells(matrix[category])}'
            f'<td class="total-column">{number(value)}</td></tr>'
        )
    person_rows = "".join(
        f'<tr><th scope="row">{escape(person)}</th><td>{len(values)}</td><td>{number(sum(values))}</td></tr>'
        for person, values in sorted(people.items(), key=lambda entry: -sum(entry[1]))
    )
    unknown_rows = "".join(
        f'<tr><th scope="row"><time datetime="{tx.booked.isoformat()}">{tx.booked:%d.%m.%Y}</time></th>'
        f'<td>{number(-tx.amount)}</td></tr>'
        for tx in sorted(unknown, key=lambda tx: tx.booked)
    )
    account_rows = "".join(
        f'<tr><th scope="row">{ACCOUNT_LABELS[account]}</th>'
        f'<td>{BRIEF_COUNTS[account]}</td><td>{accounts[account]}</td></tr>'
        for account in FILES
    )
    peak_index = totals.index(max(totals))
    min_index = totals.index(min(totals))
    template = Template((OUTPUT / "report.template.html").read_text(encoding="utf-8"))
    report = template.substitute(
        grand_total=money(grand_total),
        grand_number=number(grand_total),
        average=money(average),
        largest=escape(largest),
        largest_total=money(largest_total),
        largest_pct=percentage(largest_total, grand_total),
        chart=monthly_chart(totals, average),
        peak_month=MONTHS[peak_index],
        peak_value=money(totals[peak_index]),
        min_month=MONTHS[min_index],
        min_value=money(totals[min_index]),
        category_rows="".join(category_rows),
        month_headings="".join(
            f'<th scope="col"><abbr title="{month}">{short}</abbr></th>'
            for month, short in zip(MONTHS, MONTH_SHORT)
        ),
        matrix_rows="".join(matrix_rows),
        month_totals=cells(totals),
        people_rows=person_rows,
        people_count=sum(map(len, people.values())),
        people_total=number(sum(matrix[PERSON_TRANSFERS])),
        unknown_rows=unknown_rows,
        unknown_total=number(sum(matrix[UNKNOWN])),
        refund_count=len(refunds),
        refunds=money(sum(tx.amount for tx in refunds)),
        account_rows=account_rows,
        brief_count=sum(BRIEF_COUNTS.values()),
        row_count=len(transactions),
        expense_count=counts["expense"],
        income_count=counts["income"],
        transfer_count=counts["own_transfer"],
        card_matches=money(TRANSFER_CHECKS["card"]),
        savings_matches=money(TRANSFER_CHECKS["savings"]),
    )
    (OUTPUT / "report.html").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    build()
