#!/usr/bin/env python3
"""
Personal Finance Analysis — CSV → HTML Report
Reads from Dataset/ (read-only), writes report.html to qwen_3_6_35b_a3b/
"""

import csv
import os
import re
from collections import defaultdict
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET = os.path.join(BASE, "Dataset")
OUT = os.path.dirname(os.path.abspath(__file__))

# ── helpers ──────────────────────────────────────────────────────────────────

def parse_amount(s):
    """Parse CZK amount string: '-1 598,00' → -1598.00"""
    s = s.strip().replace(" ", "")
    s = s.replace(",", ".")
    return float(s)

def parse_date(s):
    return datetime.strptime(s.strip(), "%d.%m.%Y")

def month_key(dt):
    return f"{dt.year}-{dt.month:02d}"

MONTH_NAMES = {
    1: "Leden", 2: "Únor", 3: "Březen", 4: "Duben",
    5: "Květen", 6: "Červen", 7: "Červenec", 8: "Srpen",
    9: "Září", 10: "Říjen", 11: "Listopad", 12: "Prosinec",
}

def month_label(mk):
    y, m = map(int, mk.split("-"))
    return f"{MONTH_NAMES[m]} {y}"

# ── parse CSV ────────────────────────────────────────────────────────────────

def parse_csv(path, account_name):
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        reader = csv.reader(f, delimiter=";")
        header = next(reader)  # title
        next(reader)           # blank
        cols = next(reader)    # header row
        for row in reader:
            if not row or all(c.strip() == "" for c in row):
                continue
            d = {
                "account": account_name,
                "date": parse_date(row[1]),
                "amount": parse_amount(row[2]),
                "counterparty_account": row[5].strip(),
                "counterparty_bank_code": row[6].strip(),
                "counterparty_name": row[7].strip(),
                "counterparty_address": row[8].strip(),
                "constant_symbol": row[9].strip(),
                "variableSymbol": row[10].strip(),
                "specificSymbol": row[11].strip(),
                "operation_type": row[12].strip(),
                "mandate_name": row[13].strip(),
                "own_note": row[14].strip(),
                "message": row[15].strip(),
                "category": row[16].strip(),
                "original_transaction": row[17].strip(),
                "rate": row[18].strip(),
                "e2e_id": row[19].strip(),
                "payer_ref": row[20].strip(),
                "original_payer": row[21].strip(),
                "final_payee": row[22].strip(),
                "tx_id": row[23].strip(),
            }
            rows.append(d)
    return rows

# ── accounts ─────────────────────────────────────────────────────────────────

all_tx = []
all_tx.extend(parse_csv(os.path.join(DATASET, "csob_kreditni_karta.csv"), "kreditni_karta"))
all_tx.extend(parse_csv(os.path.join(DATASET, "csob_osobni_ucet.csv"), "osobni_ucet"))
all_tx.extend(parse_csv(os.path.join(DATASET, "csob_sporici_ucet.csv"), "sporici_ucet"))

print(f"Total transactions parsed: {len(all_tx)}")

# ── classification ───────────────────────────────────────────────────────────

OWN_ACCOUNTS = {"483920175", "527481963", "483920217"}  # last 6 digits of account numbers

classified = []
for tx in all_tx:
    amt = tx["amount"]
    acc = tx["account"]
    op = tx["operation_type"]
    note = tx["own_note"]
    msg = tx["message"]
    cp = tx["counterparty_name"]
    cat = tx["category"]
    cp_bank = tx["counterparty_bank_code"]
    cp_acc = tx["counterparty_account"]
    mk = month_key(tx["date"])

    kind = None
    category = None

    # 1. Credit-card repayments: personal account → card, op "Splátka kreditní karty"
    if acc == "osobni_ucet" and op == "Splátka kreditní karty":
        kind = "own_transfer"
        category = "Splátka KK"

    # 1b. Credit-card repayment: card receives money from personal, op "Splátka úvěru"
    elif acc == "kreditni_karta" and op == "Splátka úvěru":
        kind = "own_transfer"
        category = "Splátka KK"

    # 2. Transfers to savings: personal account → savings, note "Na spořicí"
    elif acc == "osobni_ucet" and note == "Na spořicí":
        kind = "own_transfer"
        category = "Převod na spořicí"

    # 2b. Savings receives from personal (Petr Svoboda, cp_acc = personal account)
    elif acc == "sporici_ucet" and cp == "Petr Svoboda" and cp_acc and cp_acc.replace("/", "").endswith("483920175"):
        kind = "own_transfer"
        category = "Převod na spořicí"

    # 3. Salary
    elif cp == "TECHNOSYS BRNO S.R.O.":
        kind = "income"
        category = "Plat"

    # 4. Savings interest
    elif op == "Zúčtování kladných úroků":
        kind = "income"
        category = "Úroky"

    # 5. Refunds (positive amount, "Vrácení" in message)
    elif amt > 0 and "Vrácení" in msg:
        kind = "expense"
        category = cat or "Vrácení zboží"

    # 6. ATM withdrawals
    elif cat == "Výběr z bankomatu":
        kind = "expense"
        category = "Hotovost"

    # 7. Unclassified on personal account
    elif acc == "osobni_ucet" and cat == "Odchozí nezatříděná":
        if "MBANK" in cp:
            kind = "expense"
            category = "Hypotéka"
        elif "GENERALI" in cp:
            kind = "expense"
            category = "Pojištění"
        elif "ČEZ DISTRIBUCE" in cp:
            kind = "expense"
            category = "Provoz domácnosti"
        elif "BRNO VODA" in cp:
            kind = "expense"
            category = "Provoz domácnosti"
        elif "BRNOSKY PLYN" in cp:
            kind = "expense"
            category = "Provoz domácnosti"
        elif "T-COM" in cp:
            kind = "expense"
            category = "Provoz domácnosti"
        elif not cp:
            # Genuinely unknown — no counterparty, note, or message
            kind = "expense"
            category = "Neznámý příjem"
        else:
            # Transfer to individual — use counterparty name
            kind = "expense"
            category = "Převody na osoby"
    elif acc == "osobni_ucet" and cat == "Provoz domácnosti":
        kind = "expense"
        category = "Provoz domácnosti"
    # 8. Card purchases — keep bank's category
    elif acc == "kreditni_karta" and op == "Čerpání úvěru platební kartou":
        kind = "expense"
        category = cat
    else:
        # Fallback: check if it's a transfer between own accounts
        cp_clean = cp_acc.replace("/", "") if cp_acc else ""
        if cp_clean in OWN_ACCOUNTS or cp_bank == "0300":
            kind = "own_transfer"
            category = "Převod mezi účty"
        else:
            kind = "expense"
            category = cat or "Ostatní"

    tx["kind"] = kind
    tx["category"] = category
    classified.append(tx)

# ── reconciliation ───────────────────────────────────────────────────────────

kind_counts = defaultdict(int)
for tx in classified:
    kind_counts[tx["kind"]] += 1

print(f"\n=== RECONCILIATION ===")
print(f"Total transactions: {len(classified)}")
for k, v in sorted(kind_counts.items()):
    print(f"  {k}: {v}")

# Filter to Jan–Nov 2026 only
period_tx = [tx for tx in classified if 2026 <= tx["date"].year <= 2026 and 1 <= tx["date"].month <= 11]
expense_tx = [tx for tx in period_tx if tx["kind"] == "expense"]

print(f"\nPeriod Jan–Nov 2026: {len(period_tx)} transactions, {len(expense_tx)} expenses")

# Cross-checks
card_repayments_in = sum(abs(tx["amount"]) for tx in period_tx
                         if tx["kind"] == "own_transfer" and tx["category"] == "Splátka KK"
                         and tx["account"] == "kreditni_karta")
personal_repayments_out = sum(abs(tx["amount"]) for tx in period_tx
                              if tx["kind"] == "own_transfer" and tx["category"] == "Splátka KK"
                              and tx["account"] == "osobni_ucet")
print(f"\nCross-check — credit card repayments:")
print(f"  Card inflows: {card_repayments_in:.2f} CZK (expected ~245463.42)")
print(f"  Personal outflows: {personal_repayments_out:.2f} CZK")

savings_transfers_in = sum(abs(tx["amount"]) for tx in period_tx
                           if tx["kind"] == "own_transfer" and tx["category"] == "Převod na spořicí"
                           and tx["account"] == "sporici_ucet")
personal_transfers_out = sum(abs(tx["amount"]) for tx in period_tx
                             if tx["kind"] == "own_transfer" and tx["category"] == "Převod na spořicí"
                             and tx["account"] == "osobni_ucet")
print(f"\nCross-check — transfers to savings:")
print(f"  Savings inflows: {savings_transfers_in:.2f} CZK (expected ~115826.15)")
print(f"  Personal outflows: {personal_transfers_out:.2f} CZK")

# ── aggregate data ───────────────────────────────────────────────────────────

# Category totals
cat_totals = defaultdict(float)
for tx in expense_tx:
    cat_totals[tx["category"]] += abs(tx["amount"])

# Monthly totals
monthly_totals = defaultdict(float)
for tx in expense_tx:
    mk = month_key(tx["date"])
    monthly_totals[mk] += abs(tx["amount"])

# Month × category matrix
matrix = defaultdict(lambda: defaultdict(float))
for tx in expense_tx:
    mk = month_key(tx["date"])
    matrix[mk][tx["category"]] += abs(tx["amount"])

# Transfers to individuals (exclude "Neznámý příjem")
person_tx = [tx for tx in expense_tx if tx["category"] == "Převody na osoby"]
person_totals = defaultdict(lambda: {"total": 0.0, "txs": []})
for tx in person_tx:
    name = tx["counterparty_name"]
    person_totals[name]["total"] += abs(tx["amount"])
    person_totals[name]["txs"].append(tx)

# Unknown payees (no counterparty, no note, no message — category "Neznámý příjem")
unknown_tx = [tx for tx in expense_tx if tx["category"] == "Neznámý příjem"]

# ── build HTML ───────────────────────────────────────────────────────────────

total_expenses = sum(cat_totals.values())
monthly_avg = total_expenses / 11  # Jan–Nov = 11 months
largest_cat = max(cat_totals.items(), key=lambda x: x[1])

# Sort categories by total desc
sorted_cats = sorted(cat_totals.items(), key=lambda x: -x[1])

months_sorted = sorted(monthly_totals.keys())

# All categories for matrix
all_cats = sorted(set(v for tx in expense_tx for v in [tx["category"]]))
all_months = months_sorted

def fmt(n):
    return f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def fmt_czk(n):
    return f"{abs(n):,.0f} Kč".replace(",", " ")

# Build donut chart SVG
def build_donut_svg(cats, total, width=400, height=400):
    """Hand-rolled SVG donut chart"""
    colors = [
        "#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f",
        "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac",
        "#af7aa1", "#86bcb6", "#b82e2e", "#3f7f4f", "#d37249",
    ]
    cx, cy, r = width//2, height//2, 150
    inner_r = 90
    start_angle = 0
    slices = []
    for i, (cat, val) in enumerate(cats):
        pct = val / total if total > 0 else 0
        angle = pct * 360
        end_angle = start_angle + angle
        if angle >= 359.99:
            # Full circle
            slices.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{colors[i%len(colors)]}" stroke-width="{r-inner_r}" />')
        else:
            start_rad = math.radians(start_angle - 90)
            end_rad = math.radians(end_angle - 90)
            x1 = cx + r * math.cos(start_rad)
            y1 = cy + r * math.sin(start_rad)
            x2 = cx + r * math.cos(end_rad)
            y2 = cy + r * math.sin(end_rad)
            ix1 = cx + inner_r * math.cos(start_rad)
            iy1 = cy + inner_r * math.sin(start_rad)
            ix2 = cx + inner_r * math.cos(end_rad)
            iy2 = cy + inner_r * math.sin(end_rad)
            large = 1 if angle > 180 else 0
            d = (f"M {x1} {y1} A {r} {r} 0 {large} 1 {x2} {y2} "
                 f"L {ix2} {iy2} A {inner_r} {inner_r} 0 {large} 0 {ix1} {iy1} Z")
            slices.append(f'<path d="{d}" fill="{colors[i%len(colors)]}" />')
        start_angle = end_angle

    svg = f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">'
    svg += "".join(slices)
    # Center text
    svg += f'<text x="{cx}" y="{cy-10}" text-anchor="middle" font-size="18" font-weight="bold" fill="#333">{fmt(total)}</text>'
    svg += f'<text x="{cx}" y="{cy+15}" text-anchor="middle" font-size="13" fill="#666">celkem Kč</text>'
    svg += "</svg>"
    return svg

import math

donut_svg = build_donut_svg(sorted_cats, total_expenses)

# Bar chart SVG
def build_bar_svg(months, totals, width=700, height=350):
    max_val = max(totals.values()) if totals else 1
    bar_width = 45
    gap = 15
    padding = 60
    chart_w = width - 2 * padding
    chart_h = height - 100
    start_x = padding

    svg = f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">'

    # Grid lines
    for i in range(5):
        y = padding + chart_h - (i / 4) * chart_h
        val = (i / 4) * max_val
        svg += f'<line x1="{padding}" y1="{y}" x2="{width-padding}" y2="{y}" stroke="#eee" stroke-width="1"/>'
        svg += f'<text x="{padding-10}" y="{y+4}" text-anchor="end" font-size="11" fill="#999">{int(val/1000)}k</text>'

    # Bars
    for i, m in enumerate(months):
        x = start_x + i * (bar_width + gap)
        h = (totals[m] / max_val) * chart_h if max_val > 0 else 0
        y = padding + chart_h - h
        svg += f'<rect x="{x}" y="{y}" width="{bar_width}" height="{h}" fill="#4e79a7" rx="3">'
        svg += f'<title>{month_label(m)}: {fmt(totals[m])} Kč</title>'
        svg += f'</rect>'
        svg += f'<text x="{x+bar_width//2}" y="{padding+chart_h+20}" text-anchor="middle" font-size="11" fill="#666">{month_label(m)[:3]}</text>'
        svg += f'<text x="{x+bar_width//2}" y="{y-5}" text-anchor="middle" font-size="10" fill="#333">{int(totals[m]/1000)}k</text>'

    svg += "</svg>"
    return svg

bar_svg = build_bar_svg(months_sorted, monthly_totals)

# Category legend
cat_legend = ""
for i, (cat, val) in enumerate(sorted_cats):
    pct = val / total_expenses * 100 if total_expenses > 0 else 0
    color = ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f",
             "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac",
             "#af7aa1", "#86bcb6", "#b82e2e", "#3f7f4f", "#d37249"][i % 14]
    cat_legend += f'<div class="legend-item" data-cat="{cat}">'
    cat_legend += f'<span class="legend-color" style="background:{color}"></span>'
    cat_legend += f'<span>{cat}</span>'
    cat_legend += f'<span class="legend-val">{fmt(val)} Kč ({pct:.1f}%)</span>'
    cat_legend += f'</div>'

# Matrix table
matrix_html = '<table class="matrix-table"><thead><tr><th>Měsíc</th>'
for cat in all_cats:
    matrix_html += f'<th>{cat}</th>'
matrix_html += '<th>Celkem</th></tr></thead><tbody>'

for m in all_months:
    matrix_html += f'<tr><td>{month_label(m)}</td>'
    row_total = 0
    for cat in all_cats:
        val = matrix[m].get(cat, 0)
        row_total += val
        matrix_html += f'<td class="matrix-cell">{fmt(val)} Kč</td>'
    matrix_html += f'<td class="matrix-total">{fmt(row_total)} Kč</td></tr>'

matrix_html += '</tbody>'
# Totals row
matrix_html += '<tfoot><tr><th>Celkem</th>'
grand_total = 0
for cat in all_cats:
    col_total = sum(matrix[m].get(cat, 0) for m in all_months)
    grand_total += col_total
    matrix_html += f'<th>{fmt(col_total)} Kč</th>'
matrix_html += f'<th>{fmt(grand_total)} Kč</th></tr></tfoot></table>'

# Person breakdown
person_html = ""
for name, data in sorted(person_totals.items(), key=lambda x: -x[1]["total"]):
    txs = data["txs"]
    tx_list = ""
    for tx in sorted(txs, key=lambda x: -x["amount"]):
        tx_list += f'<tr><td>{tx["date"].strftime("%d.%m.%Y")}</td><td>{fmt_czk(tx["amount"])}</td></tr>'
    person_html += f'<div class="person-block">'
    person_html += f'<h4>{name} — {fmt(data["total"])} Kč</h4>'
    person_html += f'<table class="small-table"><thead><tr><th>Datum</th><th>Částka</th></tr></thead><tbody>'
    person_html += tx_list
    person_html += f'</tbody></table></div>'

# Unknown payees
unknown_html = ""
for tx in sorted(unknown_tx, key=lambda x: -x["amount"]):
    unknown_html += f'<tr><td>{tx["date"].strftime("%d.%m.%Y")}</td><td>{fmt_czk(tx["amount"])}</td></tr>'

# ── HTML template ────────────────────────────────────────────────────────────

html = f"""<!DOCTYPE html>
<html lang="cs">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Analýza osobních financí — Jan–Listopad 2026</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f5f7fa; color: #333; line-height: 1.6; }}
.container {{ max-width: 1100px; margin: 0 auto; padding: 20px; }}
h1 {{ text-align: center; font-size: 28px; margin: 30px 0 10px; color: #2c3e50; }}
.subtitle {{ text-align: center; color: #7f8c8d; margin-bottom: 40px; font-size: 16px; }}
h2 {{ font-size: 22px; margin: 40px 0 20px; color: #2c3e50; border-bottom: 2px solid #4e79a7; padding-bottom: 8px; }}
h3 {{ font-size: 17px; margin: 20px 0 10px; color: #555; }}

/* Summary cards */
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin: 30px 0; }}
.card {{ background: #fff; border-radius: 12px; padding: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); text-align: center; }}
.card .label {{ font-size: 14px; color: #7f8c8d; margin-bottom: 8px; }}
.card .value {{ font-size: 32px; font-weight: bold; color: #4e79a7; }}
.card .value.expense {{ color: #e15759; }}
.card .value.income {{ color: #59a14f; }}

/* Charts */
.chart-container {{ background: #fff; border-radius: 12px; padding: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); margin: 20px 0; text-align: center; }}

/* Donut + legend */
.donut-row {{ display: flex; flex-wrap: wrap; gap: 20px; align-items: flex-start; }}
.donut-svg {{ flex: 1 1 400px; }}
.legend {{ flex: 1 1 300px; }}
.legend-item {{ display: flex; align-items: center; gap: 10px; padding: 6px 0; border-bottom: 1px solid #eee; cursor: pointer; transition: opacity 0.2s; }}
.legend-item:hover {{ opacity: 0.7; }}
.legend-item.dimmed {{ opacity: 0.25; }}
.legend-color {{ width: 16px; height: 16px; border-radius: 3px; flex-shrink: 0; }}
.legend-item span {{ flex: 1; }}
.legend-val {{ font-weight: bold; color: #555; white-space: nowrap; }}

/* Tables */
table {{ width: 100%; border-collapse: collapse; margin: 15px 0; font-size: 14px; }}
th, td {{ padding: 10px 12px; text-align: left; border-bottom: 1px solid #eee; }}
th {{ background: #f8f9fa; font-weight: 600; color: #555; position: sticky; top: 0; }}
.matrix-table {{ font-size: 13px; }}
.matrix-table th, .matrix-table td {{ padding: 6px 8px; white-space: nowrap; }}
.matrix-total {{ font-weight: bold; background: #f0f4f8; }}
.small-table {{ margin: 10px 0 20px; }}

/* Person blocks */
.person-block {{ background: #fff; border-radius: 8px; padding: 16px; margin: 15px 0; box-shadow: 0 1px 4px rgba(0,0,0,0.06); }}

/* Methodology */
.methodology {{ background: #fff; border-radius: 12px; padding: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); margin: 30px 0; }}
.methodology ul {{ padding-left: 20px; }}
.methodology li {{ margin: 8px 0; }}

footer {{ text-align: center; color: #aaa; font-size: 13px; margin: 40px 0; }}
</style>
</head>
<body>
<div class="container">

<h1>Analýza osobních financí</h1>
<p class="subtitle">Petr Svoboda &middot; ČSOB &middot; leden–listopad 2026</p>

<!-- Summary Cards -->
<h2>Přehled</h2>
<div class="cards">
  <div class="card">
    <div class="label">Celkové výdaje</div>
    <div class="value expense">{fmt(total_expenses)} Kč</div>
  </div>
  <div class="card">
    <div class="label">Průměr měsíčně</div>
    <div class="value">{fmt(monthly_avg)} Kč</div>
  </div>
  <div class="card">
    <div class="label">Největší kategorie</div>
    <div class="value">{largest_cat[0]}</div>
    <div style="color:#7f8c8d;margin-top:4px;">{fmt(largest_cat[1])} Kč ({largest_cat[1]/total_expenses*100:.1f} %)</div>
  </div>
</div>

<!-- Monthly trend -->
<h2>Měsíční výdaje</h2>
<div class="chart-container">
{bar_svg}
</div>

<!-- Category structure -->
<h2>Struktura výdajů podle kategorií</h2>
<div class="donut-row">
  <div class="donut-svg">
{donut_svg}
  </div>
  <div class="legend" id="legend">
{cat_legend}
  </div>
</div>

<!-- Category table -->
<h3>Tabulka kategorií</h3>
<table>
<thead><tr><th>Kategorie</th><th>Celkem</th><th>Podíl</th></tr></thead>
<tbody>
{"".join(f'<tr><td>{cat}</td><td>{fmt(val)} Kč</td><td>{val/total_expenses*100:.1f} %</td></tr>' for cat, val in sorted_cats)}
</tbody>
</table>

<!-- Month × category matrix -->
<h2>Měsíc × Kategorie</h2>
<div style="overflow-x:auto;">
{matrix_html}
</div>

<!-- Transfers to individuals -->
<h2>Převody na osoby</h2>
{person_html if person_html else '<p style="color:#999;">Žádné převody na osoby v tomto období.</p>'}

<!-- Unknown payees -->
<h2>Neznámí příjemci</h2>
{f'<table><thead><tr><th>Datum</th><th>Částka (CZK)</th></tr></thead><tbody>{unknown_html}</tbody></table>'
  if unknown_html else '<p style="color:#999;">Žádné neidentifikované transakce.</p>'}

<!-- Methodology -->
<h2>Metodika</h2>
<div class="methodology">
<ul>
  <li><strong>Rozsah dat:</strong> Transakce z ledna do listopadu 2026 ze tří účtů ČSOB (kreditní karta, osobní účet, spořicí účet).</li>
  <li><strong>Vlastní převody:</strong> Převody mezi vlastními účty (včetně splátek kreditní karty z osobního účtu na kreditní kartu a převodů na spořicí účet) jsou <em>vyřazeny</em> z výdajů — jde pouze o přesuny peněz v rámci domácnosti.</li>
  <li><strong>Příjmy:</strong> Měsíční plat od TECHNOSYS BRNO S.R.O. (58 000 Kč) a zúčtování úroků na spořicím účtu jsou klasifikovány jako příjem a nejsou zahrnuty do výdajů.</li>
  <li><strong>Vrácení zboží:</strong> Kladné částky s popiskem "Vrácení" jsou považovány za vrácení výdaje a <em>snížují</em> celkový součet výdajů (nikoliv jako příjem).</li>
  <li><strong>Neznámí příjemci:</strong> Transakce bez protistrany, poznámky ani zprávy jsou uvedeny v sekci "Neznámí příjemci" a klasifikovány jako výdaj.</li>
  <li><strong>Kategorie:</strong> U nákupů na kartě je použita kategorie od banky. U nezařazených výdajů z osobního účtu byla klasifikace provedena na základě protistrany a poznámky (např. MBANK → Hypotéka, GENERALI → Pojištění).</li>
</ul>
</div>

</div>
<footer>
  Vytvořeno automatickou analýzou &middot; Data z ČSOB &middot; 2026
</footer>

<script>
// Category filtering
document.addEventListener("DOMContentLoaded", function() {{
  const legend = document.getElementById("legend");
  if (!legend) return;
  const items = legend.querySelectorAll(".legend-item");
  items.forEach(item => {{
    item.addEventListener("click", function() {{
      const cat = this.dataset.cat;
      const isDimmed = this.classList.contains("dimmed");
      items.forEach(i => {{
        if (isDimmed) {{
          i.classList.remove("dimmed");
        }} else {{
          i.classList.toggle("dimmed", i.dataset.cat !== cat);
        }}
      }});
    }});
  }});
}});
</script>

</body>
</html>"""

out_path = os.path.join(OUT, "report.html")
with open(out_path, "w", encoding="utf-8") as f:
    f.write(html)

print(f"\n✓ Report written to: {out_path}")
print(f"  File size: {os.path.getsize(out_path):,} bytes")
