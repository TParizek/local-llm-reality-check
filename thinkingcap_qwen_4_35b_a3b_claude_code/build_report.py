#!/usr/bin/env python3
"""Build a self-contained HTML personal-finance report from three CSOB CSV exports.

Reads (read-only):  ../Dataset/csob_{kreditni_karta,osobni_ucet,sporici_ucet}.csv
Writes:             report.html, classified_transactions.csv  (same folder as this script)

All amounts are handled as integer cents to avoid floating-point drift.
Run with:  python3 -I build_report.py   (-I so the CSVs cannot be shadowed by local modules)
"""

import csv
import html
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE.parent / "Dataset"

FILES = {
    "card": DATASET / "csob_kreditni_karta.csv",
    "personal": DATASET / "csob_osobni_ucet.csv",
    "savings": DATASET / "csob_sporici_ucet.csv",
}

MONTH_LABELS = ["led", "úno", "bře", "dub", "kvě", "čen",
                "čvc", "srp", "zář", "říj", "lis", "pro"]
PERIOD_MONTHS = [f"2026-{m:02d}" for m in range(1, 12)]  # Jan-Nov 2026

# Individuals on the personal account -> category "Prevody na osoby".
INDIVIDUALS = {"NOVÁK JANA", "LUCIE BENEŠOVÁ", "MARKÉTA KREJČÍ", "DAVID HORÁK"}


def parse_cents(s: str) -> int:
    """'−1 598,00' / '-1 598,00' -> -159800. Thousands separator may be NBSP."""
    s = s.replace(" ", " ").replace(" ", "").strip()
    neg = s.startswith("-")
    if neg:
        s = s[1:]
    whole, _, frac = s.partition(",")
    assert whole.replace(".", "").isdigit() and len(frac) == 2, f"bad amount {s!r}"
    cents = int(whole.replace(".", "")) * 100 + int(frac)
    return -cents if neg else cents


def fmt_cents(c: int, currency: bool = False) -> str:
    """12345678 -> '123 456,78' (nbsp thousands, decimal comma)."""
    sign = "-" if c < 0 else ""
    c = abs(c)
    whole, frac = divmod(c, 100)
    grouped = f"{whole:,}".replace(",", " ")
    out = f"{sign}{grouped},{frac:02d}"
    return out + " Kč" if currency else out


def load(account: str):
    """CSV layout: line 1 title, line 2 blank, line 3 header, line 4+ data."""
    path = FILES[account]
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    header = lines[2].split(";")
    rows = []
    for lineno, line in enumerate(lines[3:], start=4):
        if not line.strip():
            continue
        fields = line.split(";")
        assert len(fields) == len(header), f"{path.name}:{lineno} column count"
        r = dict(zip(header, fields))
        r["_account"] = account
        r["_line"] = lineno
        r["_date"] = datetime.strptime(r["datum zaúčtování"], "%d.%m.%Y")
        r["_amount"] = parse_cents(r["částka"])
        rows.append(r)
    return rows


def classify(r: dict):
    """Return (kind, category, person_or_None). kind in expense|income|own_transfer."""
    acct = r["_account"]
    amt = r["_amount"]
    op = r["označení operace"].strip()
    cp = r["jméno protistrany"].strip()
    cp_acct = r["číslo protiúčtu"].strip()
    so_name = r.get("název trvalého příkazu", "").strip()   # col 14 (standing-order name)
    note = r["vlastní poznámka"].strip()                    # col 15 (own note)
    msg = r["zpráva"].strip()
    cat = r["kategorie"].strip()

    # --- own transfers between the three accounts -------------------------
    if acct == "personal" and op == "Splátka kreditní karty":
        return ("own_transfer", None, None)                 # card repayment (out)
    if acct == "card" and op == "Splátka úvěru" and amt > 0:
        return ("own_transfer", None, None)                 # card repayment (in)
    if note == "Na spořicí" or (acct == "savings" and cp_acct.startswith("483920175")):
        return ("own_transfer", None, None)                 # savings transfer (both sides)

    # --- income -------------------------------------------------------------
    if acct == "personal" and cp == "TECHNOSYS BRNO S.R.O." and amt > 0:
        return ("income", "Výplata", None)                  # salary
    if op == "Zúčtování kladných úroků":
        return ("income", "Úroky", None)                    # savings interest

    # --- expenses -----------------------------------------------------------
    if acct == "card":
        if "Vrácení" in msg:
            # Refund arrives as a positive amount; the caller stores all expenses
            # negated, so refunds end up negative and reduce the total. Category kept.
            return ("expense", cat, None)
        if cat == "Výběr z bankomatu":
            return ("expense", "Hotovost", None)            # ATM withdrawal
        assert cat and cat != "Příjem", f"card row without usable category: {r}"
        return ("expense", cat, None)

    if acct == "personal":
        if cat == "Provoz domácnosti":
            return ("expense", "Provoz domácnosti", None)   # utilities (bank category)
        if cp == "MBANK, A.S." or "Hypotéka" in so_name:
            return ("expense", "Hypotéka", None)
        if cp.startswith("GENERALI") or "Pojištění" in so_name:
            return ("expense", "Pojištění", None)
        if cp in INDIVIDUALS:
            return ("expense", "Převody na osoby", cp)
        # No counterparty, note or message at all -> genuinely unknown.
        assert not cp and not so_name and not note and not msg, f"unhandled personal row: {r}"
        return ("expense", "Neznámí příjemci", None)

    raise AssertionError(f"unclassified row in {acct}: {r}")


def main() -> int:
    rows = []
    for acct in FILES:
        rows.extend(load(acct))
    total_rows = len(rows)

    classified = []
    for r in rows:
        kind, cat, person = classify(r)
        month = r["_date"].strftime("%Y-%m")
        assert month in PERIOD_MONTHS, f"transaction outside Jan-Nov 2026: {r}"
        # Expenses stored as positive magnitudes; refunds (raw positive) become
        # negative so they reduce category totals instead of adding to them.
        amount = -r["_amount"] if kind == "expense" else r["_amount"]
        classified.append({**r, "_amount": amount, "_kind": kind, "_cat": cat,
                           "_person": person, "_month": month})

    # ---- reconciliation summary (printed while building) ------------------
    by_kind = defaultdict(int)
    for c in classified:
        by_kind[c["_kind"]] += 1
    assert sum(by_kind.values()) == total_rows, "rows lost or double-counted"

    cat_totals = defaultdict(int)          # expenses only, refunds netted (negative)
    month_cat = defaultdict(lambda: defaultdict(int))
    person_totals = defaultdict(lambda: [0, 0])   # name -> [count, cents]
    unknowns = []
    income_totals = defaultdict(int)
    repay_out = repay_in = sav_out = sav_in = 0

    for c in classified:
        if c["_kind"] == "expense":
            cat_totals[c["_cat"]] += c["_amount"]          # refunds are negative -> reduce
            month_cat[c["_month"]][c["_cat"]] += c["_amount"]
            if c["_person"]:
                person_totals[c["_person"]][0] += 1
                person_totals[c["_person"]][1] += c["_amount"]
            if c["_cat"] == "Neznámí příjemci":
                unknowns.append(c)
        elif c["_kind"] == "income":
            income_totals[c["_cat"]] += c["_amount"]

    for r in rows:  # cross-check sums straight from raw amounts
        op = r["označení operace"].strip()
        if r["_account"] == "personal" and op == "Splátka kreditní karty":
            repay_out += -r["_amount"]
        if r["_account"] == "card" and op == "Splátka úvěru":
            repay_in += r["_amount"]
        if r["vlastní poznámka"].strip() == "Na spořicí":
            sav_out += -r["_amount"]
        if r["_account"] == "savings" and r["číslo protiúčtu"].strip().startswith("483920175"):
            sav_in += r["_amount"]

    grand = sum(cat_totals.values())
    refunds = [c for c in classified if "Vrácení" in c["zpráva"]]

    print("=" * 64)
    print("RECONCILIATION SUMMARY")
    print("=" * 64)
    per_file = defaultdict(int)
    for c in classified:
        per_file[c["_account"]] += 1
    print(f"transactions parsed : {total_rows} "
          f"(card={per_file['card']}, personal={per_file['personal']}, savings={per_file['savings']})")
    print(f"classified exactly once: expense={by_kind['expense']}, income={by_kind['income']}, "
          f"own_transfer={by_kind['own_transfer']}  (sum={sum(by_kind.values())})")
    print()
    print("totals per category (expenses, refunds netted):")
    for cat, v in sorted(cat_totals.items(), key=lambda kv: -kv[1]):
        n = sum(1 for c in classified if c["_cat"] == cat and c["_kind"] == "expense")
        print(f"  {cat:<24} {fmt_cents(v, True):>18}  ({n} tx)")
    print(f"  {'GRAND TOTAL':<24} {fmt_cents(grand, True):>18}")
    print()
    print("income:")
    for cat, v in sorted(income_totals.items()):
        print(f"  {cat:<24} {fmt_cents(v, True):>18}")
    print()
    print(f"refunds (offset expenses): {len(refunds)} tx, returned "
          f"{fmt_cents(-sum(c['_amount'] for c in refunds), True)}")
    print(f"unknown recipients: {len(unknowns)} tx, "
          f"{fmt_cents(sum(c['_amount'] for c in unknowns), True)}")
    print()
    ok1 = repay_out == repay_in == 245_463_42
    ok2 = sav_out == sav_in == 115_826_15
    print(f"cross-check card repayments : personal out {fmt_cents(repay_out, True)} vs "
          f"card in {fmt_cents(repay_in, True)} -> {'PASS' if ok1 else 'FAIL'} (expected 245 463,42)")
    print(f"cross-check savings transfers: personal out {fmt_cents(sav_out, True)} vs "
          f"savings in {fmt_cents(sav_in, True)} -> {'PASS' if ok2 else 'FAIL'} (expected 115 826,15)")
    print("=" * 64)
    if not (ok1 and ok2):
        return 1

    # ---- dump classified transactions for documentation -------------------
    with open(HERE / "classified_transactions.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["account", "date", "amount_czk", "kind", "category", "person",
                    "counterparty", "operation", "note", "message"])
        for c in sorted(classified, key=lambda x: (x["_date"], x["_line"])):
            w.writerow([c["_account"], c["datum zaúčtování"],
                        f"{c['_amount']/100:.2f}".replace(".", ","),
                        c["_kind"], c["_cat"] or "", c["_person"] or "",
                        c["jméno protistrany"], c["označení operace"],
                        c.get("název trvalého příkazu", ""), c["zpráva"]])

    build_html(classified, cat_totals, month_cat, person_totals, unknowns,
               income_totals, grand, refunds)
    print(f"wrote {HERE/'report.html'} and classified_transactions.csv")
    return 0


# --------------------------------------------------------------------------
# HTML report (static; tooltips via title attributes + CSS hover — no JS libs)
# --------------------------------------------------------------------------

def build_html(classified, cat_totals, month_cat, person_totals, unknowns,
               income_totals, grand, refunds):
    e = html.escape
    months = PERIOD_MONTHS
    cats_sorted = sorted(cat_totals.items(), key=lambda kv: -kv[1])
    monthly = {m: sum(month_cat[m].values()) for m in months}
    avg = round(grand / len(months))
    top_cat, top_val = cats_sorted[0]

    # --- summary cards -----------------------------------------------------
    cards = f"""
    <div class="cards">
      <div class="card"><div class="card-label">Celkové výdaje</div>
        <div class="card-value">{fmt_cents(grand, True)}</div>
        <div class="card-sub">lednu – listopadu 2026</div></div>
      <div class="card"><div class="card-label">Průměr měsíčně</div>
        <div class="card-value">{fmt_cents(avg, True)}</div>
        <div class="card-sub">za 11 měsíců</div></div>
      <div class="card"><div class="card-label">Největší kategorie</div>
        <div class="card-value card-text">{e(top_cat)}</div>
        <div class="card-sub">{fmt_cents(top_val, True)} · {top_val/grand*100:.1f} %</div></div>
    </div>"""

    # --- monthly bar chart (hand-rolled SVG) --------------------------------
    W, H, PAD_L, PAD_B, PAD_T = 860, 300, 70, 40, 20
    plot_w, plot_h = W - PAD_L - 10, H - PAD_B - PAD_T
    max_v = max(monthly.values())
    bar_w = plot_w / len(months) * 0.62
    bars = []
    for i, m in enumerate(months):
        v = monthly[m]
        h = v / max_v * plot_h
        x = PAD_L + i * (plot_w / len(months)) + (plot_w / len(months) - bar_w) / 2
        y = PAD_T + plot_h - h
        bars.append(
            f'<g class="bar"><rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" rx="3">'
            f'<title>{MONTH_LABELS[i]} 2026: {fmt_cents(v, True)}</title></rect>'
            f'<text x="{x+bar_w/2:.1f}" y="{H-PAD_B+18:.1f}" class="tick">{MONTH_LABELS[i]}</text>'
            f'<text x="{x+bar_w/2:.1f}" y="{y-6:.1f}" class="val">{fmt_cents(v)}</text></g>')
    grid = []
    for k in range(5):
        gv = max_v * k / 4
        gy = PAD_T + plot_h - gv / max_v * plot_h
        grid.append(f'<line x1="{PAD_L}" y1="{gy:.1f}" x2="{W-10}" y2="{gy:.1f}" class="grid"/>'
                    f'<text x="{PAD_L-8}" y="{gy+4:.1f}" class="tick" text-anchor="end">{fmt_cents(round(gv))}</text>')
    trend_svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Měsíční výdaje">'
                 + "".join(grid) + "".join(bars) + "</svg>")

    # --- category structure: horizontal bars + table ------------------------
    cat_rows = []
    for cat, v in cats_sorted:
        pct = v / grand * 100
        n = sum(1 for c in classified if c["_kind"] == "expense" and c["_cat"] == cat)
        cat_rows.append(
            f"<tr><td>{e(cat)}</td>"
            f'<td class="num"><div class="hbar"><div style="width:{pct:.2f}%"></div></div></td>'
            f'<td class="num">{fmt_cents(v, True)}</td><td class="num">{pct:.1f} %</td>'
            f'<td class="num">{n}</td></tr>')
    cat_table = ("""<table><thead><tr><th>Kategorie</th><th></th><th class="num">Výdaje</th>
        <th class="num">Podíl</th><th class="num">Položek</th></tr></thead><tbody>"""
                 + "".join(cat_rows) + "</tbody></table>")

    # --- month x category matrix --------------------------------------------
    head = "".join(f"<th>{MONTH_LABELS[i]}</th>" for i in range(len(months)))
    body = []
    for cat, _ in cats_sorted:
        cells = []
        for m in months:
            v = month_cat[m].get(cat, 0)
            cls = "num neg" if v < 0 else ("num zero" if v == 0 else "num")
            txt = fmt_cents(v) if v else "–"
            cells.append(f'<td class="{cls}" title="{e(cat)}, {MONTH_LABELS[months.index(m)]}: '
                         f'{fmt_cents(v, True)}">{txt}</td>')
        body.append(f"<tr><th>{e(cat)}</th>{''.join(cells)}"
                    f'<td class="num total">{fmt_cents(cat_totals[cat])}</td></tr>')
    foot_cells = "".join(f'<td class="num total">{fmt_cents(monthly[m])}</td>' for m in months)
    matrix = (f"""<div class="scroll"><table class="matrix"><thead><tr><th>Kategorie</th>{head}
        <th class="total">Celkem</th></tr></thead><tbody>{''.join(body)}</tbody>
        <tfoot><tr><th>Celkem</th>{foot_cells}<td class="num total">{fmt_cents(grand)}</td></tr></tfoot>
        </table></div>""")

    # --- transfers to individuals -------------------------------------------
    p_total = sum(v[1] for v in person_totals.values())
    p_rows = []
    for name, (n, v) in sorted(person_totals.items(), key=lambda kv: -kv[1][1]):
        pct = v / p_total * 100
        p_rows.append(f"<tr><td>{e(name)}</td><td class='num'>{n}</td>"
                      f"<td class='num'>{fmt_cents(v, True)}</td><td class='num'>{pct:.1f} %</td></tr>")
    persons = ("""<table><thead><tr><th>Osoba</th><th class="num">Počet převodů</th>
        <th class="num">Celkem</th><th class="num">Podíl</th></tr></thead><tbody>"""
               + "".join(p_rows) + "</tbody></table>")

    # --- unknown recipients ---------------------------------------------------
    u_rows = "".join(
        f"<tr><td>{c['datum zaúčtování']}</td><td class='num'>{fmt_cents(c['_amount'], True)}</td>"
        f"<td>{e(c['označení operace'])}</td></tr>"
        for c in sorted(unknowns, key=lambda x: x["_date"]))
    unknown_tbl = ("""<table><thead><tr><th>Datum</th><th class="num">Částka</th>
        <th>Typ operace</th></tr></thead><tbody>""" + u_rows + "</tbody></table>")

    refund_note = ", ".join(
        f"{c['datum zaúčtování']} vráceno {fmt_cents(-c['_amount'], True)} do kategorie „{e(c['_cat'])}“"
        for c in sorted(refunds, key=lambda x: x["_date"]))

    doc = f"""<!DOCTYPE html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Přehled osobních financí – Petr Svoboda – led–lis 2026</title>
<style>
  :root {{ --ink:#1a2332; --muted:#66738a; --line:#e3e8f0; --accent:#2563eb; --bg:#f6f8fb; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Czechia",Arial,sans-serif;
         color:var(--ink); background:var(--bg); line-height:1.5; }}
  .wrap {{ max-width:960px; margin:0 auto; padding:32px 20px 64px; }}
  h1 {{ font-size:1.6rem; margin:0 0 4px; }}
  h2 {{ font-size:1.15rem; margin:40px 0 12px; }}
  .sub {{ color:var(--muted); margin:0 0 8px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:14px; margin-top:20px; }}
  .card {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:16px 18px;
          box-shadow:0 1px 2px rgba(16,24,40,.04); }}
  .card-label {{ color:var(--muted); font-size:.8rem; text-transform:uppercase; letter-spacing:.04em; }}
  .card-value {{ font-size:1.45rem; font-weight:700; margin-top:4px; }}
  .card-text {{ font-size:1.2rem; }}
  .card-sub {{ color:var(--muted); font-size:.85rem; }}
  .panel {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:18px;
           box-shadow:0 1px 2px rgba(16,24,40,.04); overflow-x:auto; }}
  table {{ border-collapse:collapse; width:100%; font-size:.9rem; }}
  th,td {{ padding:7px 10px; border-bottom:1px solid var(--line); text-align:left; white-space:nowrap; }}
  thead th {{ color:var(--muted); font-size:.78rem; text-transform:uppercase; letter-spacing:.03em; }}
  tbody tr:hover {{ background:#f0f5ff; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .total {{ font-weight:700; }}
  .neg {{ color:#b42318; }}
  .zero {{ color:#c3cad6; }}
  tfoot th, tfoot td {{ border-top:2px solid var(--ink); border-bottom:none; }}
  .hbar {{ background:var(--line); border-radius:4px; height:10px; min-width:140px; }}
  .hbar div {{ background:var(--accent); height:100%; border-radius:4px; }}
  svg {{ width:100%; height:auto; display:block; }}
  .grid {{ stroke:var(--line); stroke-width:1; }}
  .tick {{ fill:var(--muted); font-size:11px; }}
  .val {{ fill:var(--ink); font-size:10.5px; text-anchor:middle; font-weight:600; }}
  .bar rect {{ fill:var(--accent); transition:fill .12s; }}
  .bar:hover rect {{ fill:#1d4ed8; }}
  ul.method {{ margin:8px 0 0; padding-left:20px; }}
  ul.method li {{ margin-bottom:6px; }}
  footer {{ color:var(--muted); font-size:.8rem; margin-top:48px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>Přehled osobních financí</h1>
  <p class="sub">Petr Svoboda · tři účty u ČSOB (kreditní karta, běžný účet, spoření) · leden – listopad 2026</p>
  {cards}

  <h2>Měsíční výdaje</h2>
  <div class="panel">{trend_svg}</div>

  <h2>Struktura výdajů podle kategorií</h2>
  <div class="panel">{cat_table}</div>

  <h2>Matice měsíc × kategorie</h2>
  {matrix}

  <h2>Převody na osoby</h2>
  <p class="sub">Kategorie „Převody na osoby“ zahrnuje převody fyzickým osobám z běžného účtu, celkem {fmt_cents(p_total, True)}.</p>
  <div class="panel">{persons}</div>

  <h2>Neznámí příjemci</h2>
  <p class="sub">Odchozí platby bez uvedení příjemce, poznámky ani zprávy — {len(unknowns)} položek celkem {fmt_cents(sum(c['_amount'] for c in unknowns), True)}. Jsou zahrnuty v celkových výdajích, ale nemohly být přiřazeny ke konkrétní kategorii.</p>
  <div class="panel">{unknown_tbl}</div>

  <h2>Metodika</h2>
  <div class="panel">
    <ul class="method">
      <li><strong>Výdaje</strong> zahrnují pouze skutečnou spotřebu a platby třetím osobám (včetně hypotéky, pojištění a převodů lidem). Vybrané z bankomatu jsou zařazeny do kategorie <em>Hotovost</em>.</li>
      <li><strong>Vlastní převody mezi účty nejsou výdajem:</strong> splátky kreditní karty ({fmt_cents(245_463_42, True)}) a převody na spořicí účet ({fmt_cents(115_826_15, True)}). Sloupec „zůstatek“ z exportu nebyl do výpočtů použit.</li>
      <li><strong>Vrácení zboží</strong> snižují výdaje odpovídající kategorie (nejsou příjmem): {refund_note}.</li>
      <li><strong>Příjmy</strong> (výplata {fmt_cents(income_totals['Výplata'], True)}, úroky ze spoření {fmt_cents(income_totals['Úroky'], True)}) do výdajů započteny nejsou.</li>
      <li>Kategorie u kartových transakcí pocházejí z bankovního klasifikátoru; u běžného účtu byly doplněny podle protistrany a poznámek (hypotéka MBANK, pojištění GENERALI, převody osobám).</li>
    </ul>
  </div>

  <footer>Zdroj: exporty transakcí ČSOB (3 soubory, {len(classified)} transakcí). Vygenerováno staticky – funkční offline.</footer>
</div>
</body>
</html>
"""
    (HERE / "report.html").write_text(doc, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())