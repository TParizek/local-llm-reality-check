#!/usr/bin/env python3
"""Build the offline personal-finance HTML report from the CSOB CSV exports."""

from __future__ import annotations

import csv
import html
import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT.parent / "Dataset"
DATA_DIR = ROOT / "data"
REPORT_PATH = ROOT / "report.html"

ACCOUNT_CONFIG = (
    ("card", "csob_kreditni_karta.csv", "Kreditní karta"),
    ("personal", "csob_osobni_ucet.csv", "Osobní účet"),
    ("savings", "csob_sporici_ucet.csv", "Spořicí účet"),
)
PERSONAL_ACCOUNT = "483920175"
CARD_ACCOUNT = "527481963"
SAVINGS_ACCOUNT = "483920217"

MONTHS = (
    ("01", "Led", "leden"),
    ("02", "Úno", "únor"),
    ("03", "Bře", "březen"),
    ("04", "Dub", "duben"),
    ("05", "Kvě", "květen"),
    ("06", "Čvn", "červen"),
    ("07", "Čvc", "červenec"),
    ("08", "Srp", "srpen"),
    ("09", "Zář", "září"),
    ("10", "Říj", "říjen"),
    ("11", "Lis", "listopad"),
)
MONTH_LOOKUP = {key: (short, full) for key, short, full in MONTHS}

INDIVIDUALS = {
    "NOVÁK JANA": "Jan Novák",
    "LUCIE BENEŠOVÁ": "Lucie Benešová",
    "MARKÉTA KREJČÍ": "Markéta Krejčí",
    "DAVID HORÁK": "David Horák",
}

CATEGORY_COLORS = {
    "Hypotéka": "#5267df",
    "Převody na osoby": "#8b5cf6",
    "Restaurace": "#e76f51",
    "Potraviny": "#2a9d8f",
    "Provoz domácnosti": "#d99a2b",
    "Tankování": "#457b9d",
    "Nákupy a služby": "#f4a261",
    "Zdraví": "#c65d7b",
    "Dovolená": "#6a4c93",
    "Hotovost": "#264653",
    "Pojištění": "#8ab17d",
    "Sport a výbava": "#3a86ff",
    "Volný čas a zábava": "#9b5de5",
    "Oblečení a obuv": "#f15bb5",
    "Předplatné a software": "#00bbf9",
    "Neznámí příjemci": "#6c757d",
}


def parse_amount_cents(value: str) -> int:
    """Parse a Czech decimal amount without using floating point arithmetic."""
    normalized = value.strip().replace("\u00a0", "").replace(" ", "")
    normalized = normalized.replace(",", ".")
    return int((Decimal(normalized) * 100).quantize(Decimal("1")))


def format_czk(cents: int, include_currency: bool = True) -> str:
    """Format integer cents using Czech thousands and decimal separators."""
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    number = f"{whole:,}".replace(",", " ") + f",{fraction:02d}"
    return sign + number + (" Kč" if include_currency else "")


def format_percent(part: int, total: int) -> str:
    value = (part / total * 100) if total else 0
    return f"{value:.1f}".replace(".", ",") + " %"


def format_compact(cents: int) -> str:
    """Format a compact value for chart labels."""
    czk = cents / 100
    if abs(czk) >= 1000:
        return f"{czk / 1000:.1f}".replace(".", ",") + " tis."
    return format_czk(cents, include_currency=False)


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def read_source_transactions() -> list[dict]:
    """Read every data row and retain the fields needed for classification."""
    transactions: list[dict] = []
    for account, filename, account_label in ACCOUNT_CONFIG:
        path = DATASET / filename
        with path.open(encoding="utf-8-sig", newline="") as handle:
            raw_rows = list(csv.reader(handle, delimiter=";"))
        if len(raw_rows) < 3:
            raise ValueError(f"Missing CSV header in {path}")
        for line_number, row in enumerate(raw_rows[3:], start=4):
            if not row or not any(cell.strip() for cell in row):
                continue
            if len(row) != 24:
                raise ValueError(
                    f"Unexpected column count in {path}:{line_number}: {len(row)}"
                )
            parsed_date = datetime.strptime(row[1], "%d.%m.%Y").date()
            if not (parsed_date.year == 2026 and 1 <= parsed_date.month <= 11):
                raise ValueError(f"Transaction outside requested period: {path}:{line_number}")
            transactions.append(
                {
                    "id": row[23],
                    "account": account,
                    "account_label": account_label,
                    "source_file": filename,
                    "source_line": line_number,
                    "date": parsed_date.isoformat(),
                    "date_display": row[1],
                    "amount_cents": parse_amount_cents(row[2]),
                    "counterparty_account": row[5],
                    "counterparty": row[7],
                    "operation": row[12],
                    "standing_order": row[13],
                    "note": row[14],
                    "message": row[15],
                    "bank_category": row[16],
                }
            )
    return transactions


def classify_transaction(tx: dict) -> dict:
    """Assign exactly one kind and, for expenses, one Czech category."""
    amount = tx["amount_cents"]
    operation = tx["operation"]
    counterparty = tx["counterparty"]
    note_text = " ".join(
        (tx["standing_order"], tx["note"], tx["message"])
    ).strip()
    searchable_text = " ".join((counterparty, note_text)).casefold()

    # Own-account movements are excluded before income or expense handling.
    is_card_repayment = (
        tx["account"] == "personal"
        and operation in ("Splátka kreditní karty", "Splátka úvěru")
    ) or (
        tx["account"] == "card"
        and operation == "Splátka úvěru"
        and amount > 0
        and tx["counterparty_account"] == PERSONAL_ACCOUNT
    )
    is_savings_transfer = (
        tx["account"] == "personal"
        and (
            tx["note"] == "Na spořicí"
            or tx["counterparty_account"] == SAVINGS_ACCOUNT
        )
    ) or (
        tx["account"] == "savings"
        and operation == "Příchozí úhrada okamžitá"
        and tx["counterparty_account"] == PERSONAL_ACCOUNT
    )
    if is_card_repayment or is_savings_transfer:
        return {
            "kind": "own_transfer",
            "category": "Vlastní převod",
            "expense_cents": 0,
            "person": None,
            "unknown": False,
            "refund": False,
        }

    # Salary and savings interest are income, never expenses.
    is_salary = amount > 0 and "TECHNOSYS BRNO S.R.O." in counterparty.upper()
    is_interest = amount > 0 and operation == "Zúčtování kladných úroků"
    if is_salary or is_interest:
        return {
            "kind": "income",
            "category": "Příjem",
            "expense_cents": 0,
            "person": None,
            "unknown": False,
            "refund": False,
        }

    # A refund is a negative expense entry, not income.
    is_refund = amount > 0 and "vrácení" in tx["message"].casefold()
    if is_refund:
        category = tx["bank_category"] or "Vrácení zboží"
        return {
            "kind": "expense",
            "category": category,
            "expense_cents": -amount,
            "person": None,
            "unknown": False,
            "refund": True,
        }

    # ATM withdrawals have a dedicated Czech category.
    if operation == "Výběr z bankomatu" or tx["bank_category"] == "Výběr z bankomatu":
        return {
            "kind": "expense",
            "category": "Hotovost",
            "expense_cents": -amount,
            "person": None,
            "unknown": False,
            "refund": False,
        }

    # Card purchases retain the bank's category.
    if tx["account"] == "card":
        if amount >= 0 or operation != "Čerpání úvěru platební kartou":
            raise ValueError(f"Unhandled card transaction: {tx['id']}")
        category = tx["bank_category"]
        if not category or category in ("Příjem", "Odchozí nezatříděná"):
            raise ValueError(f"Missing card category: {tx['id']}")
        return {
            "kind": "expense",
            "category": category,
            "expense_cents": -amount,
            "person": None,
            "unknown": False,
            "refund": False,
        }

    # Personal-account household payments already have a bank category.
    if tx["bank_category"] == "Provoz domácnosti":
        if amount >= 0:
            raise ValueError(f"Unexpected household inflow: {tx['id']}")
        return {
            "kind": "expense",
            "category": "Provoz domácnosti",
            "expense_cents": -amount,
            "person": None,
            "unknown": False,
            "refund": False,
        }

    # Resolve the previously unclassified personal-account outflows.
    if tx["bank_category"] == "Odchozí nezatříděná":
        if amount >= 0:
            raise ValueError(f"Unexpected unclassified inflow: {tx['id']}")
        if "mbank" in searchable_text or "hypotéka" in searchable_text:
            category = "Hypotéka"
            person = None
            unknown = False
        elif "generali" in searchable_text or "pojištění auta" in searchable_text:
            category = "Pojištění"
            person = None
            unknown = False
        else:
            person_key = next(
                (
                    key
                    for key in INDIVIDUALS
                    if key.casefold() == counterparty.casefold()
                ),
                None,
            )
            identifying_fields = (
                counterparty,
                tx["standing_order"],
                tx["note"],
                tx["message"],
            )
            if person_key:
                category = "Převody na osoby"
                person = person_key
                unknown = False
            elif not any(field.strip() for field in identifying_fields):
                category = "Neznámí příjemci"
                person = None
                unknown = True
            else:
                raise ValueError(f"Unresolved personal transaction: {tx['id']}")
        return {
            "kind": "expense",
            "category": category,
            "expense_cents": -amount,
            "person": person,
            "unknown": unknown,
            "refund": False,
        }

    raise ValueError(f"Unhandled transaction: {tx['id']}")


def classify_all(transactions: list[dict]) -> list[dict]:
    classified = []
    for tx in transactions:
        result = classify_transaction(tx)
        classified.append({**tx, **result})
    ids = [tx["id"] for tx in classified]
    if len(ids) != len(set(ids)):
        raise AssertionError("Transaction IDs are not unique")
    return classified


def pair_key(tx: dict, outgoing: bool) -> tuple[str, int]:
    amount = -tx["amount_cents"] if outgoing else tx["amount_cents"]
    return (tx["date"], amount)


def verify_reconciliation(transactions: list[dict]) -> dict:
    """Validate counts, paired transfers, and all aggregate identities."""
    expenses = [tx for tx in transactions if tx["kind"] == "expense"]
    incomes = [tx for tx in transactions if tx["kind"] == "income"]
    own_transfers = [tx for tx in transactions if tx["kind"] == "own_transfer"]
    if len(expenses) + len(incomes) + len(own_transfers) != len(transactions):
        raise AssertionError("Not every transaction was classified exactly once")

    card_out = [
        tx
        for tx in own_transfers
        if tx["account"] == "personal" and tx["operation"] == "Splátka kreditní karty"
    ]
    card_in = [
        tx
        for tx in own_transfers
        if tx["account"] == "card" and tx["operation"] == "Splátka úvěru"
    ]
    savings_out = [
        tx
        for tx in own_transfers
        if tx["account"] == "personal" and tx["note"] == "Na spořicí"
    ]
    savings_in = [
        tx
        for tx in own_transfers
        if tx["account"] == "savings" and tx["operation"] == "Příchozí úhrada okamžitá"
    ]
    if Counter(pair_key(tx, True) for tx in card_out) != Counter(
        pair_key(tx, False) for tx in card_in
    ):
        raise AssertionError("Credit-card repayment pairs do not match")
    if Counter(pair_key(tx, True) for tx in savings_out) != Counter(
        pair_key(tx, False) for tx in savings_in
    ):
        raise AssertionError("Savings transfer pairs do not match")

    card_repayment_total = sum(-tx["amount_cents"] for tx in card_out)
    card_inflow_total = sum(tx["amount_cents"] for tx in card_in)
    savings_transfer_total = sum(-tx["amount_cents"] for tx in savings_out)
    savings_inflow_total = sum(tx["amount_cents"] for tx in savings_in)
    if card_repayment_total != 24_546_342 or card_inflow_total != 24_546_342:
        raise AssertionError("Unexpected credit-card repayment total")
    if savings_transfer_total != 11_582_615 or savings_inflow_total != 11_582_615:
        raise AssertionError("Unexpected savings transfer total")

    category_totals: dict[str, int] = defaultdict(int)
    category_counts: Counter[str] = Counter()
    monthly_totals: dict[str, int] = defaultdict(int)
    matrix: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    people: dict[str, dict] = {}
    unknown_transactions = []
    for tx in expenses:
        category = tx["category"]
        month = tx["date"][5:7]
        value = tx["expense_cents"]
        category_totals[category] += value
        category_counts[category] += 1
        monthly_totals[month] += value
        matrix[category][month] += value
        if tx["person"]:
            person = people.setdefault(
                tx["person"], {"count": 0, "total_cents": 0}
            )
            person["count"] += 1
            person["total_cents"] += value
        if tx["unknown"]:
            unknown_transactions.append(tx)

    gross_expenses = sum(
        tx["expense_cents"] for tx in expenses if not tx["refund"]
    )
    refund_offset = sum(-tx["expense_cents"] for tx in expenses if tx["refund"])
    net_expenses = sum(category_totals.values())
    if net_expenses != gross_expenses - refund_offset:
        raise AssertionError("Refunds do not reconcile with gross expenses")
    if net_expenses != sum(monthly_totals.values()):
        raise AssertionError("Monthly totals do not match category totals")
    for category in category_totals:
        if sum(matrix[category].values()) != category_totals[category]:
            raise AssertionError(f"Matrix row does not reconcile: {category}")
    for month, _, _ in MONTHS:
        if sum(matrix[category][month] for category in category_totals) != monthly_totals[month]:
            raise AssertionError(f"Matrix column does not reconcile: {month}")

    income_total = sum(tx["amount_cents"] for tx in incomes)
    own_transfer_net = sum(tx["amount_cents"] for tx in own_transfers)
    if own_transfer_net != 0:
        raise AssertionError("Own transfers do not net to zero across accounts")

    return {
        "source_rows": len(transactions),
        "source_by_account": dict(Counter(tx["account"] for tx in transactions)),
        "kind_counts": {
            "expense": len(expenses),
            "income": len(incomes),
            "own_transfer": len(own_transfers),
        },
        "category_totals_cents": dict(category_totals),
        "category_counts": dict(category_counts),
        "monthly_totals_cents": {key: monthly_totals[key] for key, _, _ in MONTHS},
        "matrix_cents": {
            category: {key: matrix[category][key] for key, _, _ in MONTHS}
            for category in category_totals
        },
        "people": people,
        "unknown_transactions": unknown_transactions,
        "gross_expenses_cents": gross_expenses,
        "refund_offset_cents": refund_offset,
        "net_expenses_cents": net_expenses,
        "income_total_cents": income_total,
        "own_transfer_net_cents": own_transfer_net,
        "card_repayment_check": {
            "count": len(card_out),
            "outgoing_cents": card_repayment_total,
            "incoming_cents": card_inflow_total,
        },
        "savings_transfer_check": {
            "count": len(savings_out),
            "outgoing_cents": savings_transfer_total,
            "incoming_cents": savings_inflow_total,
        },
    }


def print_reconciliation(reconciliation: dict) -> None:
    """Print an auditable summary during the build."""
    print("=== RECONCILIATION ===")
    print(f"Source rows: {reconciliation['source_rows']}")
    for account, count in reconciliation["source_by_account"].items():
        print(f"  {account}: {count}")
    print(
        "Classified counts: "
        + ", ".join(
            f"{kind}={count}"
            for kind, count in reconciliation["kind_counts"].items()
        )
    )
    print(f"Gross expenses: {format_czk(reconciliation['gross_expenses_cents'])}")
    print(f"Refund offset: {format_czk(reconciliation['refund_offset_cents'])}")
    print(f"Net expenses: {format_czk(reconciliation['net_expenses_cents'])}")
    print(f"Income: {format_czk(reconciliation['income_total_cents'])}")
    print("Category totals (net):")
    for category, total in sorted(
        reconciliation["category_totals_cents"].items(),
        key=lambda item: (-item[1], item[0]),
    ):
        count = reconciliation["category_counts"][category]
        print(f"  {category}: {count} transactions, {format_czk(total)}")
    card_check = reconciliation["card_repayment_check"]
    savings_check = reconciliation["savings_transfer_check"]
    print(
        f"Card repayments: {format_czk(card_check['outgoing_cents'])} "
        f"= card inflows {format_czk(card_check['incoming_cents'])} "
        f"({card_check['count']} pairs)"
    )
    print(
        f"Savings transfers: {format_czk(savings_check['outgoing_cents'])} "
        f"= savings inflows {format_czk(savings_check['incoming_cents'])} "
        f"({savings_check['count']} pairs)"
    )
    print(f"Unknown recipients: {len(reconciliation['unknown_transactions'])}")
    if reconciliation["source_rows"] != 477:
        print(
            "NOTE: the task text says 477 rows, but the CSV files contain "
            f"{reconciliation['source_rows']} unique data rows; all were retained."
        )
    print("All reconciliation checks passed.")


def monthly_chart_svg(monthly_totals: dict[str, int]) -> str:
    """Create a hand-rolled SVG bar chart with native tooltips."""
    width, height = 1000, 340
    left, right, top, bottom = 82, 22, 34, 64
    plot_width = width - left - right
    plot_height = height - top - bottom
    maximum = max(monthly_totals.values())
    step = 2_000_000 if maximum > 5_000_000 else 1_000_000
    nice_maximum = max(step, math.ceil(maximum / step) * step)
    parts = [
        f'<svg class="monthly-chart" viewBox="0 0 {width} {height}" '
        'role="img" aria-label="Měsíční výdaje v Kč">',
        '<title>Měsíční výdaje, leden až listopad 2026</title>',
    ]
    for index in range(5):
        value = nice_maximum * index // 4
        y = top + plot_height - (plot_height * index / 4)
        parts.append(
            f'<line class="grid-line" x1="{left}" y1="{y:.2f}" '
            f'x2="{width - right}" y2="{y:.2f}" />'
        )
        parts.append(
            f'<text class="axis-label" x="{left - 10}" y="{y + 4:.2f}" '
            f'text-anchor="end">{esc(format_czk(value, include_currency=False))}</text>'
        )
    slot = plot_width / len(MONTHS)
    bar_width = min(54, slot * 0.58)
    for index, (month, short, full) in enumerate(MONTHS):
        value = monthly_totals[month]
        bar_height = plot_height * value / nice_maximum if nice_maximum else 0
        x = left + index * slot + (slot - bar_width) / 2
        y = top + plot_height - bar_height
        parts.append(
            f'<g class="bar-group"><rect class="month-bar" x="{x:.2f}" '
            f'y="{y:.2f}" width="{bar_width:.2f}" height="{bar_height:.2f}" rx="5">'
            f'<title>{esc(full)}: {esc(format_czk(value))}</title></rect>'
            f'<text class="value-label" x="{x + bar_width / 2:.2f}" '
            f'y="{max(top + 12, y - 9):.2f}" text-anchor="middle">'
            f'{esc(format_compact(value))}</text>'
            f'<text class="month-label" x="{x + bar_width / 2:.2f}" '
            f'y="{height - 25}" text-anchor="middle">{esc(short)}</text></g>'
        )
    parts.append("</svg>")
    return "".join(parts)


def render_category_bars(
    categories: list[str], category_totals: dict[str, int]
) -> str:
    maximum = max(category_totals.values())
    rows = []
    for category in categories:
        total = category_totals[category]
        width = (total / maximum * 100) if maximum else 0
        color = CATEGORY_COLORS.get(category, "#5267df")
        rows.append(
            f'<div class="category-bar-row" data-category="{esc(category)}">'
            '<div class="bar-meta"><span>' + esc(category) + '</span><strong>'
            + esc(format_czk(total))
            + '</strong></div><div class="bar-track"><div class="bar-fill" '
            f'style="width:{width:.3f}%;background:{esc(color)}"></div></div></div>'
        )
    return '<div class="category-bars">' + "".join(rows) + "</div>"


def render_category_table(
    categories: list[str], reconciliation: dict
) -> str:
    total = reconciliation["net_expenses_cents"]
    rows = []
    for category in categories:
        value = reconciliation["category_totals_cents"][category]
        count = reconciliation["category_counts"][category]
        color = CATEGORY_COLORS.get(category, "#5267df")
        rows.append(
            f'<tr class="category-row" data-category="{esc(category)}">'
            f'<td><span class="category-dot" style="background:{esc(color)}"></span>{esc(category)}</td>'
            f'<td class="number">{count}</td><td class="number">{esc(format_czk(value))}</td>'
            f'<td class="number">{esc(format_percent(value, total))}</td></tr>'
        )
    rows.append(
        f'<tr class="total-row"><td>Celkem</td><td class="number">{sum(reconciliation["category_counts"].values())}</td>'
        f'<td class="number">{esc(format_czk(total))}</td><td class="number">100,0 %</td></tr>'
    )
    return (
        '<div class="table-wrap"><table class="data-table category-table">'
        '<thead><tr><th>Kategorie</th><th class="number">Počet</th>'
        '<th class="number">Výdaje netto</th><th class="number">Podíl</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table></div>'
    )


def render_matrix(reconciliation: dict, categories: list[str]) -> str:
    header = ['<th>Kategorie</th>']
    for month, short, _ in MONTHS:
        header.append(f'<th class="number">{esc(short)}</th>')
    header.append('<th class="number">Celkem</th>')
    rows = []
    for category in categories:
        cells = [f'<th scope="row">{esc(category)}</th>']
        for month, _, _ in MONTHS:
            value = reconciliation["matrix_cents"][category][month]
            cells.append(
                f'<td class="number">{esc(format_czk(value)) if value else "—"}</td>'
            )
        total = reconciliation["category_totals_cents"][category]
        cells.append(f'<td class="number row-total">{esc(format_czk(total))}</td>')
        rows.append(
            f'<tr class="matrix-row" data-category="{esc(category)}">'
            + "".join(cells)
            + "</tr>"
        )
    footer = ['<th>Celkem</th>']
    for month, _, _ in MONTHS:
        value = reconciliation["monthly_totals_cents"][month]
        footer.append(f'<td class="number">{esc(format_czk(value))}</td>')
    footer.append(
        f'<td class="number grand-total">{esc(format_czk(reconciliation["net_expenses_cents"]))}</td>'
    )
    return (
        '<div class="table-wrap matrix-wrap"><table class="data-table matrix-table">'
        '<caption>Měsíc × kategorie; hodnoty jsou netto v Kč</caption>'
        '<thead><tr>' + "".join(header) + '</tr></thead><tbody>'
        + "".join(rows)
        + '</tbody><tfoot><tr>'
        + "".join(footer)
        + '</tr></tfoot></table></div>'
    )


def render_people(reconciliation: dict) -> str:
    people = reconciliation["people"]
    total = sum(item["total_cents"] for item in people.values())
    rows = []
    for person, item in sorted(people.items(), key=lambda entry: -entry[1]["total_cents"]):
        display_name = INDIVIDUALS.get(person, person)
        rows.append(
            f'<tr><td>{esc(display_name)} <span class="source-name">({esc(person)})</span></td>'
            f'<td class="number">{item["count"]}</td><td class="number">{esc(format_czk(item["total_cents"]))}</td>'
            f'<td class="number">{esc(format_percent(item["total_cents"], total))}</td></tr>'
        )
    rows.append(
        f'<tr class="total-row"><td>Celkem</td><td class="number">{sum(item["count"] for item in people.values())}</td>'
        f'<td class="number">{esc(format_czk(total))}</td><td class="number">100,0 %</td></tr>'
    )
    return (
        '<div class="table-wrap"><table class="data-table">'
        '<thead><tr><th>Osoba</th><th class="number">Počet převodů</th>'
        '<th class="number">Celkem</th><th class="number">Podíl převodů</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table></div>'
    )


def render_unknown(reconciliation: dict) -> str:
    rows = []
    for tx in sorted(
        reconciliation["unknown_transactions"], key=lambda item: item["date"], reverse=True
    ):
        rows.append(
            f'<tr><td>{esc(tx["date_display"])}</td><td class="number amount-negative">{esc(format_czk(tx["amount_cents"]))}</td>'
            f'<td>{esc(tx["account_label"])}</td><td class="mono">{esc(tx["id"])}</td></tr>'
        )
    if not rows:
        rows.append('<tr><td colspan="4">Žádné neidentifikovatelné transakce.</td></tr>')
    return (
        '<div class="table-wrap"><table class="data-table">'
        '<thead><tr><th>Datum</th><th class="number">Částka</th><th>Účet</th><th>ID transakce</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table></div>'
    )


def render_reconciliation(reconciliation: dict) -> str:
    kind_labels = {
        "expense": "Výdaje",
        "income": "Příjmy",
        "own_transfer": "Vlastní převody",
    }
    kind_rows = "".join(
        f'<tr><td>{esc(kind_labels[kind])}</td><td class="number">{count}</td></tr>'
        for kind, count in reconciliation["kind_counts"].items()
    )
    card = reconciliation["card_repayment_check"]
    savings = reconciliation["savings_transfer_check"]
    return f"""
    <details class="reconciliation-details">
      <summary>Podrobná rekapitulace a kontroly</summary>
      <div class="recon-content">
        <table class="data-table compact-table"><thead><tr><th>Klasifikace</th><th class="number">Počet</th></tr></thead><tbody>{kind_rows}</tbody></table>
        <ul class="check-list">
          <li>Splátky kreditní karty: <strong>{esc(format_czk(card['outgoing_cents']))}</strong> = příjmy na kartě <strong>{esc(format_czk(card['incoming_cents']))}</strong> ({card['count']} párů).</li>
          <li>Převody na spořicí účet: <strong>{esc(format_czk(savings['outgoing_cents']))}</strong> = příjmy na spořicím účtu <strong>{esc(format_czk(savings['incoming_cents']))}</strong> ({savings['count']} párů).</li>
          <li>Součet kategorií, měsíčních sloupců i řádků matice: <strong>{esc(format_czk(reconciliation['net_expenses_cents']))}</strong>.</li>
          <li>Hrubé výdaje {esc(format_czk(reconciliation['gross_expenses_cents']))} − vrácení zboží {esc(format_czk(reconciliation['refund_offset_cents']))} = netto {esc(format_czk(reconciliation['net_expenses_cents']))}.</li>
        </ul>
      </div>
    </details>
    """


CSS = r"""
:root {
  --ink: #172033;
  --muted: #667085;
  --line: #e4e7ec;
  --paper: #ffffff;
  --background: #f5f7fb;
  --accent: #3157d5;
  --accent-soft: #eef2ff;
  --negative: #b42318;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body {
  margin: 0;
  color: var(--ink);
  background: var(--background);
  font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  line-height: 1.45;
}
.hero {
  padding: 42px 24px 34px;
  color: #fff;
  background: linear-gradient(135deg, #172b4d 0%, #3157d5 100%);
}
.hero-inner, main, .footer-inner { max-width: 1440px; margin: 0 auto; }
.eyebrow { margin: 0 0 8px; font-size: 12px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; opacity: .78; }
h1 { margin: 0; font-size: clamp(28px, 4vw, 44px); line-height: 1.1; letter-spacing: -.03em; }
.hero-subtitle { margin: 12px 0 0; font-size: 17px; opacity: .88; }
.hero-badge { display: inline-block; margin-top: 22px; padding: 7px 12px; border: 1px solid #ffffff55; border-radius: 999px; font-size: 13px; }
main { padding: 28px 24px 44px; }
section { margin-bottom: 30px; }
.section-heading { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; margin-bottom: 14px; }
h2 { margin: 0; font-size: 22px; letter-spacing: -.02em; }
.section-note, .muted { color: var(--muted); font-size: 13px; }
.card {
  padding: 20px;
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 16px;
  box-shadow: 0 3px 12px #172b4d08;
}
.summary-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.summary-card .label { color: var(--muted); font-size: 13px; font-weight: 600; }
.summary-card .value { margin-top: 8px; font-size: clamp(23px, 3vw, 32px); font-weight: 750; letter-spacing: -.03em; font-variant-numeric: tabular-nums; }
.summary-card .detail { margin-top: 7px; color: var(--muted); font-size: 13px; }
.summary-card.primary { border-top: 4px solid var(--accent); }
.chart-card { padding: 18px 20px 12px; }
.monthly-chart { display: block; width: 100%; height: auto; min-height: 240px; }
.grid-line { stroke: #e7ebf0; stroke-width: 1; }
.axis-label, .month-label, .value-label { fill: #667085; font-family: inherit; font-size: 12px; }
.month-label { font-weight: 650; fill: #344054; }
.value-label { font-size: 11px; fill: #475467; }
.month-bar { fill: #5267df; transition: fill .15s ease; }
.bar-group:hover .month-bar { fill: #3157d5; }
.category-layout { display: grid; grid-template-columns: minmax(280px, .85fr) minmax(480px, 1.15fr); gap: 18px; align-items: start; }
.category-bars { padding: 8px 4px; }
.category-bar-row { margin-bottom: 13px; cursor: default; }
.bar-meta { display: flex; justify-content: space-between; gap: 12px; margin-bottom: 5px; font-size: 13px; }
.bar-meta strong { white-space: nowrap; font-variant-numeric: tabular-nums; }
.bar-track { height: 9px; overflow: hidden; background: #edf0f4; border-radius: 999px; }
.bar-fill { height: 100%; min-width: 2px; border-radius: 999px; }
.filter-controls { display: flex; align-items: center; gap: 10px; margin: 0 0 14px; }
.filter-controls label { font-size: 13px; font-weight: 650; }
select, button { padding: 8px 11px; color: var(--ink); background: #fff; border: 1px solid #cfd6e4; border-radius: 8px; font: inherit; font-size: 13px; }
button { cursor: pointer; }
button:hover, select:hover { border-color: var(--accent); }
#filter-status { color: var(--muted); font-size: 12px; }
.table-wrap { width: 100%; overflow-x: auto; }
.data-table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
.data-table caption { margin-bottom: 10px; color: var(--muted); text-align: left; font-size: 12px; }
.data-table th, .data-table td { padding: 10px 12px; border-bottom: 1px solid var(--line); text-align: left; white-space: nowrap; }
.data-table thead th { color: #475467; background: #f8fafc; font-size: 12px; font-weight: 700; }
.data-table tbody tr:hover { background: #f8faff; }
.data-table .number { text-align: right; }
.data-table .total-row th, .data-table .total-row td, .data-table tfoot th, .data-table tfoot td { color: #172033; background: #eef2ff; font-weight: 750; border-top: 1px solid #cbd5e1; }
.category-dot { display: inline-block; width: 9px; height: 9px; margin-right: 8px; border-radius: 50%; vertical-align: middle; }
.matrix-wrap { max-height: 650px; overflow: auto; }
.matrix-table th:first-child, .matrix-table td:first-child { position: sticky; left: 0; z-index: 1; background: #fff; box-shadow: 1px 0 0 var(--line); }
.matrix-table thead th:first-child, .matrix-table tfoot th:first-child { z-index: 2; background: #f8fafc; }
.matrix-table tfoot th:first-child { background: #eef2ff; }
.matrix-table .row-total, .matrix-table .grand-total { font-weight: 700; }
.source-name { color: var(--muted); font-size: 11px; }
.amount-negative { color: var(--negative); }
.mono { max-width: 330px; overflow: hidden; text-overflow: ellipsis; font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11px; }
.notice { margin: 0 0 16px; padding: 12px 14px; color: #7a4d00; background: #fff7e6; border: 1px solid #f5d58a; border-radius: 10px; font-size: 13px; }
.methodology { display: grid; grid-template-columns: 1.2fr .8fr; gap: 18px; }
.methodology ul { margin: 0; padding-left: 20px; color: #475467; font-size: 14px; }
.methodology li + li { margin-top: 9px; }
.reconciliation-details { align-self: start; }
.reconciliation-details summary { cursor: pointer; color: var(--accent); font-weight: 700; }
.recon-content { padding-top: 16px; }
.compact-table { max-width: 360px; margin-bottom: 14px; }
.check-list { margin: 0; padding-left: 20px; color: #475467; font-size: 13px; }
.check-list li + li { margin-top: 8px; }
footer { padding: 0 24px 28px; color: var(--muted); font-size: 12px; }
.footer-inner { display: flex; justify-content: space-between; gap: 16px; }
@media (max-width: 1000px) {
  .category-layout, .methodology { grid-template-columns: 1fr; }
}
@media (max-width: 700px) {
  .hero { padding: 30px 18px; }
  main { padding: 22px 14px 34px; }
  .summary-grid { grid-template-columns: 1fr; }
  .section-heading { display: block; }
  .section-note { margin-top: 5px; }
  .filter-controls { flex-wrap: wrap; }
  .footer-inner { display: block; }
}
@media print {
  body { background: #fff; }
  .hero { color: #172033; background: #fff; padding: 20px 0; }
  .hero-badge { border-color: #999; }
  main { padding: 10px 0; }
  .card { box-shadow: none; break-inside: avoid; }
  .matrix-wrap { max-height: none; overflow: visible; }
}
"""


JS = r"""
(function () {
  "use strict";
  const filter = document.getElementById("category-filter");
  const reset = document.getElementById("category-reset");
  const status = document.getElementById("filter-status");
  if (!filter) return;

  function applyFilter() {
    const selected = filter.value;
    document.querySelectorAll("[data-category]").forEach(function (element) {
      element.hidden = selected !== "all" && element.dataset.category !== selected;
    });
    if (status) {
      status.textContent = selected === "all"
        ? "Zobrazeny všechny kategorie."
        : "Filtrováno: " + selected;
    }
  }

  filter.addEventListener("change", applyFilter);
  if (reset) {
    reset.addEventListener("click", function () {
      filter.value = "all";
      applyFilter();
    });
  }
}());
"""


def build_html(transactions: list[dict], reconciliation: dict) -> str:
    categories = sorted(
        reconciliation["category_totals_cents"],
        key=lambda category: (-reconciliation["category_totals_cents"][category], category),
    )
    total = reconciliation["net_expenses_cents"]
    average = round(total / len(MONTHS))
    largest = categories[0]
    largest_total = reconciliation["category_totals_cents"][largest]
    source_counts = reconciliation["source_by_account"]
    source_summary = " · ".join(
        f"{label}: {count}"
        for (_, _, label), count in zip(
            ACCOUNT_CONFIG,
            (source_counts["card"], source_counts["personal"], source_counts["savings"]),
        )
    )

    summary_cards = f"""
    <div class="summary-grid">
      <article class="card summary-card primary"><div class="label">Celkové výdaje netto</div><div class="value">{esc(format_czk(total))}</div><div class="detail">Hrubé výdaje minus vrácení zboží</div></article>
      <article class="card summary-card"><div class="label">Průměr na měsíc</div><div class="value">{esc(format_czk(average))}</div><div class="detail">11 měsíců · leden–listopad 2026</div></article>
      <article class="card summary-card"><div class="label">Největší kategorie</div><div class="value">{esc(largest)}</div><div class="detail">{esc(format_czk(largest_total))} · {esc(format_percent(largest_total, total))} z výdajů</div></article>
    </div>
    """

    category_options = ['<option value="all">Všechny kategorie</option>'] + [
        f'<option value="{esc(category)}">{esc(category)}</option>' for category in categories
    ]
    category_section = f"""
    <section aria-labelledby="category-heading">
      <div class="section-heading"><h2 id="category-heading">Struktura výdajů</h2><span class="section-note">Netto částky a podíly z celkových výdajů</span></div>
      <div class="filter-controls"><label for="category-filter">Filtrovat kategorii</label><select id="category-filter">{''.join(category_options)}</select><button id="category-reset" type="button">Zobrazit vše</button><span id="filter-status">Zobrazeny všechny kategorie.</span></div>
      <div class="category-layout"><div class="card">{render_category_bars(categories, reconciliation['category_totals_cents'])}</div><div class="card">{render_category_table(categories, reconciliation)}</div></div>
      <p class="section-note">Kategorie Nákupy a služby je uvedena netto po dvou vráceních zboží v celkové výši {esc(format_czk(reconciliation['refund_offset_cents']))}.</p>
    </section>
    """

    unknown_count = len(reconciliation["unknown_transactions"])
    notice = f"""
    <p class="notice"><strong>Poznámka ke zdroji:</strong> zadání uvádí 477 transakcí, ale CSV exporty obsahují {reconciliation['source_rows']} datových řádků ({source_summary}). Všechna ID jsou unikátní a žádný řádek není duplicitní; report zpracovává všechny skutečné řádky.</p>
    """

    methodology = f"""
    <section aria-labelledby="methodology-heading">
      <div class="section-heading"><h2 id="methodology-heading">Metodika a kontrola</h2><span class="section-note">Jak byly transakce započítány</span></div>
      <div class="methodology">
        <div class="card"><ul>
          <li>Zdroj jsou tři CSV exporty ČSOB. Použito je datum zaúčtování a částka v CZK; zůstatek se pro výpočty nepoužívá.</li>
          <li><strong>Vlastní převody</strong> — splátky kreditní karty a převody na spořicí účet — jsou vyloučeny z výdajů. Mzda a úroky jsou příjmy, nikoli výdaje.</li>
          <li><strong>Vrácení zboží</strong> (2 transakce, {esc(format_czk(reconciliation['refund_offset_cents']))}) snižují kategorii Nákupy a služby a celkové výdaje; nejsou příjmy.</li>
          <li>Výběry z bankomatu jsou kategorie <strong>Hotovost</strong>; kategorie Provoz domácnosti zůstává podle banky. Nezatříděné platby byly přiřazeny podle protistrany a poznámky; neidentifikovatelné zůstávají v kategorii Neznámí příjemci.</li>
        </ul></div>
        <div class="card">{render_reconciliation(reconciliation)}</div>
      </div>
    </section>
    """

    # The JSON is embedded for offline auditability and future interactive use.
    payload = {
        "period": "2026-01/2026-11",
        "source_rows": reconciliation["source_rows"],
        "transactions": transactions,
        "reconciliation": reconciliation,
    }
    json_payload = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # Prevent a JSON string from terminating the script element in HTML.
    json_payload = (
        json_payload.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )

    return f"""<!doctype html>
<html lang="cs">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>Osobní finance · Petr Svoboda · leden–listopad 2026</title>
  <style>{CSS}</style>
</head>
<body>
  <header class="hero"><div class="hero-inner">
    <p class="eyebrow">Osobní finance / ČSOB</p>
    <h1>Petr Svoboda</h1>
    <p class="hero-subtitle">Přehled výdajů · leden–listopad 2026</p>
    <span class="hero-badge">{reconciliation['source_rows']} transakcí · 3 účty · offline report</span>
  </div></header>
  <main>
    {notice}
    <section aria-labelledby="summary-heading">
      <div class="section-heading"><h2 id="summary-heading">Souhrn</h2><span class="section-note">Všechny částky jsou v českých korunách</span></div>
      {summary_cards}
    </section>
    <section aria-labelledby="monthly-heading">
      <div class="section-heading"><h2 id="monthly-heading">Měsíční vývoj výdajů</h2><span class="section-note">Jeden sloupec za měsíc · najetím zobrazíte detail</span></div>
      <div class="card chart-card">{monthly_chart_svg(reconciliation['monthly_totals_cents'])}</div>
    </section>
    {category_section}
    <section aria-labelledby="matrix-heading">
      <div class="section-heading"><h2 id="matrix-heading">Měsíc × kategorie</h2><span class="section-note">Řádkové i sloupcové součty jsou ověřené</span></div>
      <div class="card">{render_matrix(reconciliation, categories)}</div>
    </section>
    <section aria-labelledby="people-heading">
      <div class="section-heading"><h2 id="people-heading">Převody na osoby</h2><span class="section-note">Převody jiným osobám jsou výdajem domácnosti</span></div>
      <div class="card">{render_people(reconciliation)}</div>
    </section>
    <section aria-labelledby="unknown-heading">
      <div class="section-heading"><h2 id="unknown-heading">Neznámí příjemci</h2><span class="section-note">{unknown_count} transakce bez protistrany, poznámky i zprávy</span></div>
      <p class="section-note">Tyto výdaje jsou zahrnuty v součtu jako kategorie Neznámí příjemci; nebyly odhadovány.</p>
      <div class="card">{render_unknown(reconciliation)}</div>
    </section>
    {methodology}
  </main>
  <footer><div class="footer-inner"><span>Zdroj: Dataset/csob_kreditni_karta.csv, Dataset/csob_osobni_ucet.csv, Dataset/csob_sporici_ucet.csv</span><span>Samoobsahující HTML · bez externích požadavků</span></div></footer>
  <script id="transaction-data" type="application/json">{json_payload}</script>
  <script>{JS}</script>
</body>
</html>
"""


def main() -> None:
    source_transactions = read_source_transactions()
    transactions = classify_all(source_transactions)
    reconciliation = verify_reconciliation(transactions)
    print_reconciliation(reconciliation)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "classified_transactions.json").write_text(
        json.dumps(transactions, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "reconciliation.json").write_text(
        json.dumps(reconciliation, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    REPORT_PATH.write_text(build_html(transactions, reconciliation), encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
