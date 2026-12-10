#!/usr/bin/env python3
"""Build a self-contained HTML personal-finance report from CSOB CSV exports.

Reads (read-only):  Dataset/csob_kreditni_karta.csv, csob_osobni_ucet.csv, csob_sporici_ucet.csv
Writes:             qwen4_in_codex_test/report.html and data.json
"""
import csv
import html
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "qwen4_in_codex_test"
DATASET = ROOT / "Dataset"

ACCOUNTS = {
    "card": ("csob_kreditni_karta.csv", "527481963"),
    "personal": ("csob_osobni_ucet.csv", "483920175"),
    "savings": ("csob_sporici_ucet.csv", "483920217"),
}

CASH_CATEGORY = "Hotovost"


def parse_amount(raw):
    return round(float(raw.replace(" ", "").replace(",", ".")), 2)


def load_transactions():
    txs = []
    for acct, (fname, _) in ACCOUNTS.items():
        with open(DATASET / fname, encoding="utf-8-sig") as fh:
            lines = fh.read().splitlines()
        reader = csv.reader(lines[3:], delimiter=";")
        for row in reader:
            if len(row) < 17 or not row[1].strip():
                continue
            day, month, year = row[1].split(".")
            txs.append({
                "account": acct,
                "date": f"{year}-{month}-{day}",
                "month": f"{year}-{month}",
                "amount": parse_amount(row[2]),
                "counterparty": row[7].strip(),
                "op_type": row[12].strip(),
                "note": row[14].strip(),
                "message": row[15].strip(),
                "bank_category": row[16].strip(),
            })
    return txs


def classify(tx):
    """Return (kind, category). kind in {expense, income, own_transfer}."""
    acct = tx["account"]
    amt = tx["amount"]

    # 1. Movements between the person's own accounts.
    if acct == "personal" and tx["op_type"] == "Splátka kreditní karty":
        return "own_transfer", None
    if acct == "personal" and tx["note"].lower() == "na spořicí":
        return "own_transfer", None
    if acct == "card" and amt > 0 and tx["op_type"] == "Splátka úvěru":
        return "own_transfer", None
    if acct == "savings" and amt > 0 and tx["counterparty"].upper() in ("PETR SVOBODA", "SVOBODA PETR"):
        return "own_transfer", None

    # 2. Income: salary and savings interest.
    if amt > 0 and tx["counterparty"] == "TECHNOSYS BRNO S.R.O.":
        return "income", None
    if acct == "savings" and tx["op_type"] == "Zúčtování kladných úroků":
        return "income", None

    # 3. Refunds: positive amounts with 'Vrácení' in the message offset spending.
    if amt > 0 and "vrácení" in tx["message"].lower():
        cat = tx["bank_category"] or "Nákupy a služby"
        return "expense", cat

    # From here on only outflows (negative amounts) remain.
    assert amt < 0, f"Unexpected positive transaction: {tx}"

    if acct == "card":
        cat = tx["bank_category"] or "Ostatní"
        if cat == "Výběr z bankomatu":
            cat = CASH_CATEGORY
        return "expense", cat

    # Personal account unclassified outflows -> classify by counterparty.
    cp = tx["counterparty"].upper()
    if cp.startswith("MBANK"):
        return "expense", "Hypotéka"
    if cp.startswith("GENERALI"):
        return "expense", "Pojištění"
    if not tx["counterparty"] and not tx["note"] and not tx["message"]:
        return "expense", "Neznámí příjemci"
    # Transfers to individuals (and any other remaining outflow).
    return "expense", "Převody na osoby"


def build():
    txs = load_transactions()
    counts = defaultdict(int)
    cat_totals = defaultdict(float)
    month_cat = defaultdict(lambda: defaultdict(float))
    person_totals = defaultdict(float)
    unknown_txs = []
    card_repay_out = 0.0   # personal -> card repayments
    card_repay_in = 0.0    # inflows on the card
    savings_in = 0.0       # transfers into savings
    income_total = 0.0

    for tx in txs:
        kind, cat = classify(tx)
        counts[kind] += 1
        if kind == "own_transfer":
            if tx["account"] == "personal" and tx["op_type"] == "Splátka kreditní karty":
                card_repay_out += -tx["amount"]
            elif tx["account"] == "card" and tx["amount"] > 0:
                card_repay_in += tx["amount"]
            if tx["account"] == "personal" and tx["note"].lower() == "na spořicí":
                savings_in += -tx["amount"]
        elif kind == "income":
            income_total += tx["amount"]
        else:
            cat_totals[cat] += tx["amount"]  # refunds are negative here
            month_cat[tx["month"]][cat] += tx["amount"]
            if cat == "Převody na osoby":
                person_totals[tx["counterparty"]] += -tx["amount"]
            if cat == "Neznámí příjemci":
                unknown_txs.append(tx)

    # ---- Reconciliation summary (printed during build) ----
    print("=" * 60)
    print("RECONCILIATION SUMMARY")
    # NOTE: prompt.md states 477 transactions (338/118/21), but the actual CSVs
    # contain 480 rows (339/119/22). All rows are unique, valid and within
    # Jan-Nov 2026, and both CZK cross-checks hold with all of them included,
    # so every row is classified exactly once.
    print(f"Transactions parsed: {len(txs)} (prompt.md says 477; actual rows in CSVs: 480)")
    for kind in ("expense", "income", "own_transfer"):
        print(f"  {kind:>13}: {counts[kind]}")
    assert len(txs) == sum(counts.values()), "transaction count mismatch"

    grand_total = round(sum(cat_totals.values()), 2)
    print("-" * 60)
    print("Category totals (CZK):")
    for cat in sorted(cat_totals, key=cat_totals.get):
        print(f"  {cat:<22} {cat_totals[cat]:>12,.2f}")
    print(f"  {'GRAND TOTAL':<22} {grand_total:>12,.2f}")

    print("-" * 60)
    ok_card = abs(card_repay_out - card_repay_in) < 0.01 and abs(card_repay_in - 245463.42) < 0.01
    ok_sav = abs(savings_in - 115826.15) < 0.01
    print(f"Card repayments personal->card: {card_repay_out:,.2f} | card inflows: {card_repay_in:,.2f}"
          f" (expected 245,463.42) -> {'OK' if ok_card else 'MISMATCH'}")
    print(f"Transfers to savings:           {savings_in:,.2f} (expected 115,826.15)"
          f" -> {'OK' if ok_sav else 'MISMATCH'}")
    assert ok_card and ok_sav, "cross-check failed"

    months = sorted(month_cat)
    data = {
        "months": months,
        # Totals are negative; sort ascending so the largest spend comes first.
        "categories": [c for c, _ in sorted(cat_totals.items(), key=lambda kv: kv[1])],
        "catTotals": {k: round(v, 2) for k, v in cat_totals.items()},
        "monthCat": {m: {c: round(v, 2) for c, v in d.items()} for m, d in month_cat.items()},
        "persons": dict(sorted(person_totals.items(), key=lambda kv: -kv[1])),
        "unknown": [{"date": t["date"], "amount": t["amount"]} for t in unknown_txs],
        "grandTotal": grand_total,
        "incomeTotal": round(income_total, 2),
        "counts": dict(counts),
    }
    (OUT_DIR / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))

    report = render_report(data)
    (OUT_DIR / "report.html").write_text(report, encoding="utf-8")
    print("-" * 60)
    print(f"Wrote {OUT_DIR / 'report.html'} ({len(report):,} bytes)")


CZECH_MONTHS = ["led", "úno", "bře", "dub", "kvě", "čvn", "čvc", "srp", "zář", "říj", "lis", "pro"]


def month_label(m):
    y, mo = m.split("-")
    return f"{CZECH_MONTHS[int(mo) - 1]} {y[2:]}"


def fmt_czk(v):
    s = f"{abs(v):,.0f}".replace(",", " ")
    return ("−" if v < 0 else "") + s + " Kč"


PALETTE = ["#2563eb", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#06b6d4",
           "#ec4899", "#84cc16", "#f97316", "#64748b", "#a855f7", "#14b8a6"]


def render_report(data):
    months = data["months"]
    cats = data["categories"]
    cat_totals = data["catTotals"]
    month_cat = data["monthCat"]

    monthly = {m: round(sum(d.values()), 2) for m, d in month_cat.items()}
    avg = data["grandTotal"] / len(months)
    top_cat = cats[0]

    # ---- Monthly bar chart (SVG); monthly sums are negative, scale by magnitude ----
    max_m = max(abs(v) for v in monthly.values())
    bw, gap, h = 64, 28, 260
    w = len(months) * (bw + gap) + gap
    bars = []
    for i, m in enumerate(months):
        v = monthly[m]
        bh = max(2, round(abs(v) / max_m * h))
        x = gap + i * (bw + gap)
        y = h - bh + 30
        bars.append(
            f'<g class="bar" data-month="{m}">'
            f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="4"></rect>'
            f'<text class="bv" x="{x + bw / 2}" y="{y - 8}">{fmt_czk(v)}</text>'
            f'<text class="bl" x="{x + bw / 2}" y="{h + 50}">{month_label(m)}</text></g>'
        )
    bar_svg = (f'<svg viewBox="0 0 {w} {h + 70}" role="img" '
               f'aria-label="Měsíční výdaje">' + "".join(bars) + "</svg>")

    # ---- Category donut (SVG) ----
    total = data["grandTotal"]
    cx, cy, r_out, r_in = 110, 110, 100, 62
    slices = []
    angle = -90.0
    for i, c in enumerate(cats):
        frac = cat_totals[c] / total
        a0, a1 = angle, angle + frac * 360
        angle = a1
        large = 1 if (a1 - a0) > 180 else 0
        x0o = cx + r_out * math.cos(math.radians(a0))
        y0o = cy + r_out * math.sin(math.radians(a0))
        x1o = cx + r_out * math.cos(math.radians(a1))
        y1o = cy + r_out * math.sin(math.radians(a1))
        x0i = cx + r_in * math.cos(math.radians(a1))
        y0i = cy + r_in * math.sin(math.radians(a1))
        x1i = cx + r_in * math.cos(math.radians(a0))
        y1i = cy + r_in * math.sin(math.radians(a0))
        slices.append(
            f'<path class="slice" data-cat="{html.escape(c)}" fill="{PALETTE[i % len(PALETTE)]}" '
            f'd="M{x0o:.2f},{y0o:.2f} A{r_out},{r_out} 0 {large} 1 {x1o:.2f},{y1o:.2f} '
            f'L{x0i:.2f},{y0i:.2f} A{r_in},{r_in} 0 {large} 0 {x1i:.2f},{y1i:.2f} Z">'
            f'<title>{html.escape(c)}: {fmt_czk(cat_totals[c])}</title></path>'
        )
    donut_svg = (f'<svg viewBox="0 0 220 220" class="donut">' + "".join(slices) +
                 f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" class="dtotal">{fmt_czk(total)}</text>'
                 f'<text x="{cx}" y="{cy + 16}" text-anchor="middle" class="dcap">celkem</text></svg>')

    # ---- Category table ----
    cat_rows = "".join(
        f"<tr data-cat='{html.escape(c)}'><td><span class='dot' style='background:{PALETTE[i % len(PALETTE)]}'></span>"
        f"{html.escape(c)}</td><td class='num'>{fmt_czk(cat_totals[c])}</td>"
        f"<td class='num'>{cat_totals[c] / total * 100:.1f} %</td></tr>"
        for i, c in enumerate(cats)
    )

    # ---- Month x category matrix ----
    head = "".join(f"<th>{html.escape(c)}</th>" for c in cats)
    body_rows = []
    col_tot = defaultdict(float)
    for m in months:
        cells = []
        for c in cats:
            v = month_cat[m].get(c, 0.0)
            col_tot[c] += v
            cls = "num zero" if not v else "num"
            cells.append(f"<td class='{cls}'>{fmt_czk(v) if v else '—'}</td>")
        row_sum = round(sum(month_cat[m].values()), 2)
        body_rows.append(f"<tr><th>{month_label(m)}</th>{''.join(cells)}"
                         f"<td class='num total'>{fmt_czk(row_sum)}</td></tr>")
    foot_cells = "".join(
        f"<td class='num total'>{fmt_czk(round(col_tot[c], 2))}</td>" for c in cats)
    matrix = (f"<table class='matrix'><thead><tr><th>Měsíc</th>{head}"
              f"<th>Celkem</th></tr></thead><tbody>{''.join(body_rows)}</tbody>"
              f"<tfoot><tr><th>Celkem</th>{foot_cells}<td class='num total'>{fmt_czk(total)}</td></tr></tfoot></table>")

    # ---- Persons table ----
    person_rows = "".join(
        f"<tr><td>{html.escape(p)}</td><td class='num'>{fmt_czk(v)}</td>"
        f"<td class='num'>{v / cat_totals['Převody na osoby'] * 100:.1f} %</td></tr>"
        for p, v in data["persons"].items()
    )

    # ---- Unknown recipients table ----
    unknown_rows = "".join(
        f"<tr><td>{t['date']}</td><td class='num'>{fmt_czk(t['amount'])}</td></tr>"
        for t in data["unknown"]
    )

    return (TEMPLATE.replace("{{BARS}}", bar_svg)
            .replace("{{DONUT}}", donut_svg)
            .replace("{{CAT_ROWS}}", cat_rows)
            .replace("{{MATRIX}}", matrix)
            .replace("{{PERSON_ROWS}}", person_rows)
            .replace("{{UNKNOWN_ROWS}}", unknown_rows)
            .replace("{{TOTAL}}", fmt_czk(total))
            .replace("{{AVG}}", fmt_czk(round(avg, 2)))
            .replace("{{TOPCAT}}", html.escape(top_cat))
            .replace("{{INCOME}}", fmt_czk(data["incomeTotal"]))
            .replace("{{DATA_JSON}}", json.dumps({"monthCat": month_cat}, ensure_ascii=False)))


TEMPLATE = """<!DOCTYPE html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Přehled osobních financí — led–lis 2026</title>
<style>
:root { --bg:#f4f6fa; --card:#fff; --ink:#1e293b; --muted:#64748b; --line:#e2e8f0; --accent:#2563eb; }
* { box-sizing: border-box; }
body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif; background:var(--bg); color:var(--ink); }
.wrap { max-width:1100px; margin:0 auto; padding:24px 20px 60px; }
h1 { font-size:1.6rem; margin:8px 0 2px; }
.sub { color:var(--muted); margin-bottom:24px; }
section { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:20px 22px; margin-bottom:22px; }
h2 { font-size:1.1rem; margin:0 0 14px; }
.cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:16px; margin-bottom:22px; }
.kpi { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:18px 20px; }
.kpi .v { font-size:1.5rem; font-weight:700; margin-top:4px; }
.kpi .l { color:var(--muted); font-size:.85rem; text-transform:uppercase; letter-spacing:.04em; }
svg { max-width:100%; height:auto; display:block; }
.bar rect { fill:var(--accent); transition:opacity .15s; cursor:pointer; }
.bar:hover rect { opacity:.75; }
.bv { font-size:12px; text-anchor:middle; fill:var(--ink); font-weight:600; }
.bl { font-size:13px; text-anchor:middle; fill:var(--muted); }
.donut { width:240px; margin:0 auto 10px; }
.slice { cursor:pointer; stroke:#fff; stroke-width:1.5; transition:opacity .15s; }
.dtotal { font-size:17px; font-weight:700; fill:var(--ink); }
.dcap { font-size:12px; fill:var(--muted); }
table { border-collapse:collapse; width:100%; font-size:.9rem; }
th,td { padding:7px 10px; border-bottom:1px solid var(--line); text-align:left; }
tfoot th,tfoot td { border-top:2px solid var(--ink); border-bottom:none; font-weight:700; }
.num { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }
.zero { color:#cbd5e1; }
.total { font-weight:700; }
.dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:8px; }
.matrix-wrap { overflow-x:auto; }
.flex { display:flex; gap:26px; flex-wrap:wrap; align-items:center; }
.flex > div:first-child { flex:0 0 auto; }
.flex > table { flex:1 1 320px; min-width:300px; }
tbody tr[data-cat] { cursor:pointer; }
tbody tr.dim, .slice.dimmed { opacity:.35; }
.note { color:var(--muted); font-size:.9rem; line-height:1.55; }
#tooltip { position:fixed; pointer-events:none; background:#0f172a; color:#fff; padding:6px 10px; border-radius:8px; font-size:.8rem; opacity:0; transition:opacity .1s; z-index:9; white-space:nowrap; }
</style>
</head>
<body>
<div class="wrap">
<h1>Přehled osobních financí</h1>
<div class="sub">Petr Svoboda · leden–listopad 2026 · tři účty ČSOB (kreditní karta, běžný účet, spořicí účet)</div>

<div class="cards">
  <div class="kpi"><div class="l">Celkové výdaje</div><div class="v">{{TOTAL}}</div></div>
  <div class="kpi"><div class="l">Průměr měsíčně</div><div class="v">{{AVG}}</div></div>
  <div class="kpi"><div class="l">Největší kategorie</div><div class="v">{{TOPCAT}}</div></div>
  <div class="kpi"><div class="l">Příjmy (mzda + úroky)</div><div class="v">{{INCOME}}</div></div>
</div>

<section><h2>Měsíční výdaje</h2>{{BARS}}
<p class="note">Najeďte myší na sloupec pro zobrazení detailu. Kliknutím na kategorii níže ji zvýrazníte ve struktuře výdajů.</p></section>

<section><h2>Struktura výdajů podle kategorií</h2>
<div class="flex"><div>{{DONUT}}</div>
<table id="cattable"><thead><tr><th>Kategorie</th><th class="num">Celkem</th><th class="num">Podíl</th></tr></thead>
<tbody>{{CAT_ROWS}}</tbody></table></div></section>

<section><h2>Matice měsíc × kategorie</h2>
<div class="matrix-wrap">{{MATRIX}}</div></section>

<section><h2>Převody na osoby</h2>
<table><thead><tr><th>Osoba</th><th class="num">Celkem</th><th class="num">Podíl</th></tr></thead>
<tbody>{{PERSON_ROWS}}</tbody></table></section>

<section><h2>Neznámí příjemci</h2>
<p class="note">Transakce bez uvedené protistrany, poznámky ani zprávy — kategorii nelze spolehlivě určit.</p>
<table><thead><tr><th>Datum</th><th class="num">Částka</th></tr></thead>
<tbody>{{UNKNOWN_ROWS}}</tbody></table></section>

<section><h2>Metodika</h2>
<p class="note">Výdaje zahrnují veškeré prostředky odcházející z domácnosti: nákupy kartou (kategorie dle banky),
hotovost z bankomatů, náklady na domácnost, hypotéku, pojištění a převody fyzickým osobám.
Z výdajů jsou <strong>vyloučeny vlastní převody</strong> mezi třemi účty téže osoby — měsíční splátky kreditní karty
(245&nbsp;463,&nbsp;42 Kč) a převody na spořicí účet (115&nbsp;826,&nbsp;15 Kč); ty vznikají pouze přesunem hotovosti,
nikoli spotřebou. <strong>Refundace</strong> (vrácení zboží) snižují celkové výdaje v kategorii odpovídající
bankovní klasifikaci, nikoli příjem. Mzda a úroky ze spoření jsou příjmy a do výdajů nepatří.
Transakce bez určení příjemce jsou vykázány samostatně výše, aby bylo zahrnuto všech 480 transakcí právě jednou.</p></section>
</div>
<div id="tooltip"></div>
<script>
const DATA = {{DATA_JSON}};
const tip = document.getElementById('tooltip');
document.querySelectorAll('.bar').forEach(g => {
  const m = g.dataset.month;
  const v = Object.values(DATA.monthCat[m]).reduce((a, b) => a + b, 0);
  g.addEventListener('mousemove', e => {
    tip.textContent = m + ' — ' + Math.round(v).toLocaleString('cs-CZ') + ' Kč';
    tip.style.left = (e.clientX + 12) + 'px';
    tip.style.top = (e.clientY - 30) + 'px';
    tip.style.opacity = 1;
  });
  g.addEventListener('mouseleave', () => { tip.style.opacity = 0; });
});
let activeCat = null;
function applyFilter(cat) {
  activeCat = (activeCat === cat) ? null : cat;
  document.querySelectorAll('#cattable tbody tr').forEach(tr =>
    tr.classList.toggle('dim', !!activeCat && tr.dataset.cat !== activeCat));
  document.querySelectorAll('.slice').forEach(p =>
    p.classList.toggle('dimmed', !!activeCat && p.dataset.cat !== activeCat));
}
document.querySelectorAll('#cattable tbody tr').forEach(tr =>
  tr.addEventListener('click', () => applyFilter(tr.dataset.cat)));
document.querySelectorAll('.slice').forEach(p =>
  p.addEventListener('click', () => applyFilter(p.dataset.cat)));
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()
