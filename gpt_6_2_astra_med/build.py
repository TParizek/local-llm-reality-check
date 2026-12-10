"""Rebuild the offline spending report from the three original bank exports."""
import csv
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent
DATA = OUT.parent / 'Dataset'
MONTHS = 'Leden Únor Březen Duben Květen Červen Červenec Srpen Září Říjen Listopad'.split()
SHORT = 'Led Úno Bře Dub Kvě Čvn Čvc Srp Zář Říj Lis'.split()
PEOPLE = {'DAVID HORÁK', 'MARKÉTA KREJČÍ', 'LUCIE BENEŠOVÁ', 'NOVÁK JANA'}
FILES = {'card': 'kreditni_karta', 'checking': 'osobni_ucet', 'savings': 'sporici_ucet'}
TRANSFERS = {
    ('card', 'Splátka úvěru'): 'card',
    ('checking', 'Splátka kreditní karty'): 'card',
    ('checking', 'Bezhotovostní převod EB'): 'savings',
    ('savings', 'Příchozí úhrada okamžitá'): 'savings',
}


def classify(account, r, value):
    name, operation, note, message, category = (r[i] for i in (7, 12, 14, 15, 16))
    route = TRANSFERS.get((account, operation))
    if route and name.upper() in {'PETR SVOBODA', 'SVOBODA PETR'}:
        return 'own_transfer', route
    if value > 0 and (name == 'TECHNOSYS BRNO S.R.O.' or operation == 'Zúčtování kladných úroků'):
        return 'income', ''
    assert value < 0 or 'Vrácení' in message
    if category == 'Výběr z bankomatu' or operation == 'Výběr z bankomatu':
        return 'expense', 'Hotovost'
    if category == 'Odchozí nezatříděná':
        if name in PEOPLE:
            category = 'Převody na osoby'
        elif name == 'MBANK, A.S.' or 'Hypotéka' in note:
            category = 'Hypotéka'
        elif name == 'GENERALI CZECH REPUBLIC':
            category = 'Pojištění auta'
        elif not any((name, note, message)):
            category = 'Neznámí příjemci'
        else:
            raise ValueError(f'Unrecognized payee: {name}')
    assert category
    return 'expense', category


def amount(cents):
    return f'{Decimal(cents) / 100:,.2f}'.replace(',', ' ').replace('.', ',')


def money(cents):
    return amount(cents) + ' Kč'


counts, sources, signed = Counter(), Counter(), Counter()
cells, people = Counter(), defaultdict(list)
unknown, seen = [], set()
legs = defaultdict(Counter)
refunds = []
for account, filename in FILES.items():
    with (DATA / f'csob_{filename}.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = csv.reader(stream, delimiter=';')
        title, blank, header = next(rows), next(rows), next(rows)
        assert not blank and header[-1] == 'ID transakce'
        for r in rows:
            date = datetime.strptime(r[1], '%d.%m.%Y').date()
            assert r[3] == 'CZK' and date.year == 2026 and date.month <= 11
            assert len(r) == len(header) and r[-1] and r[-1] not in seen
            seen.add(r[-1])
            cents = Decimal(''.join(r[2].split()).replace(',', '.')) * 100
            assert cents == int(cents)
            value = int(cents)
            kind, category = classify(account, r, value)
            counts[kind] += 1
            sources[account] += 1
            signed[kind] += value
            if kind == 'own_transfer':
                legs[category, account][abs(value)] += 1
                assert (value < 0) == (account == 'checking')
            if kind == 'expense':
                cells[category, date.month] -= value
                if value > 0:
                    refunds.append(value)
                if category == 'Převody na osoby':
                    people[r[7].title()].append(-value)
                if category == 'Neznámí příjemci':
                    unknown.append((date, -value))

totals = Counter()
monthly = Counter()
for (category, month), value in cells.items():
    totals[category] += value
    monthly[month] += value
total = sum(totals.values())
assert total == sum(monthly.values()) == -signed['expense']
assert len(seen) == sum(counts.values()) == sum(sources.values())
assert sum(map(sum, people.values())) == totals['Převody na osoby']
assert sum(v for _, v in unknown) == totals['Neznámí příjemci']
for route, expected in [('card', 24546342), ('savings', 11582615)]:
    outgoing = legs[route, 'checking']
    assert outgoing == legs[route, route]
    assert sum(v * n for v, n in outgoing.items()) == expected
assert signed['own_transfer'] == 0
print('Source counts:', dict(sources))
for kind, n in counts.items():
    print(kind, n, 'signed total', money(signed[kind]))
for cat, v in totals.most_common():
    print(cat, money(v))
print('Net expenses:', money(total), '| Matched repayments: 245 463,42 Kč | Matched savings: 115 826,15 Kč')

def table(headers, rows, footer=None):
    def row(items, head=False):
        return '<tr>' + ''.join(
            f'<th scope="col">{s}</th>' if head else
            (f'<th scope="row">{s}</th>' if i == 0 else f'<td>{s}</td>')
            for i, s in enumerate(items)) + '</tr>'
    return ('<div class="scroll"><table><thead>' + row(headers, True) +
            '</thead><tbody>' + ''.join(row(r) for r in rows) + '</tbody>' +
            ('<tfoot>' + row(footer) + '</tfoot>' if footer else '') + '</table></div>')


def pct(v):
    return f'{v / total * 100:.1f}'.replace('.', ',') + ' %'


ranked = totals.most_common()
leader, lead_amount = ranked[0]
peak = max(monthly, key=monthly.get)
svg = ['<svg viewBox="0 0 960 245" role="img" aria-labelledby="plot-title"><title id="plot-title">Měsíční výdaje v tisících korun</title>']
ceiling = ((monthly[peak] + 999999) // 1000000) * 1000000
for val in range(0, ceiling + 1, 1000000):
    y = 201 - 165 * val / ceiling
    svg.append(f'<path d="M44 {y}H948" stroke="#deded4"/><text x="32" y="{y+4}" text-anchor="end">{val//100000}</text>')
for i in range(1, 12):
    x = 86 + (i-1)*82
    h = monthly[i] * 165 / ceiling
    fill = '#a94429' if i == peak else '#286658'
    label = f'{MONTHS[i-1]} · {money(monthly[i])}'
    tick = f'{monthly[i]/100000:.1f}'.replace('.', ',')
    svg.append(f'<g tabindex="0" aria-label="{label}"><title>{label}</title><rect x="{x-22}" y="{201-h}" width="44" height="{h}" rx="3" fill="{fill}"/><text x="{x}" y="{193-h}" text-anchor="middle">{tick}</text><text x="{x}" y="226" text-anchor="middle">{SHORT[i-1]}</text></g>')
svg.append('</svg>')
categories = table(['Kategorie','Výdaje (Kč)','Podíl'], (
    [escape(cat) + f'<svg class="meter" viewBox="0 0 200 4" preserveAspectRatio="none" aria-hidden="true"><rect width="200" height="4" fill="#e5e9e1"/><rect width="{200*v/lead_amount:.3f}" height="4" fill="#39806c"/></svg>', amount(v), pct(v)]
    for cat,v in ranked), ['Celkem',amount(total),'100,0 %'])
matrix = table(['Kategorie', *SHORT, 'Celkem'], (
    [cat, *(amount(cells[cat,i]) for i in range(1,12)), amount(v)] for cat,v in ranked
), ['Celkem', *(amount(monthly[i]) for i in range(1,12)), amount(total)])
recipients = table(['Příjemce','Počet plateb','Výdaje (Kč)'],
    ([name, len(vals), amount(sum(vals))] for name,vals in sorted(people.items(), key=lambda p:-sum(p[1]))),
    ['Celkem',sum(map(len,people.values())),amount(totals['Převody na osoby'])])
unidentified = table(['Datum','Výdaje (Kč)'], ([d.strftime('%d.%m.%Y'),amount(v)] for d,v in sorted(unknown)), ['Celkem',amount(totals['Neznámí příjemci'])])
style = """
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:18px}body{margin:0;background:#f7f6f0;color:#182d28;font:15px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}main,header>div{max-width:1180px;margin:auto;padding:0 32px}header{background:#193e35;color:#fcfaf0}header>div{display:flex;align-items:center;justify-content:space-between;padding-top:15px;padding-bottom:15px}header strong{letter-spacing:.04em}header span{color:#d0dfd5}nav{display:flex;gap:22px;flex-wrap:wrap;border-bottom:1px solid #cbd4c8;padding:16px 0}nav a{color:#345e50;text-decoration:none;font-size:14px}nav a:hover{text-decoration:underline}h1,h2,.value{font-family:Georgia,serif;font-weight:normal;line-height:1.12}h1{font-size:clamp(42px,6vw,80px);margin:10px 0 18px;letter-spacing:-.05em}h2{font-size:clamp(27px,3vw,39px);letter-spacing:-.035em;margin:0 0 8px}p{margin:6px 0 16px}.intro{padding:42px 0 15px}.eyebrow{font-weight:650;font-size:12px;letter-spacing:.13em;text-transform:uppercase;color:#466557}.cards,.pair{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.card,section{background:#fffefa;border:1px solid #d5dacd;border-radius:10px;padding:24px}.card:first-child{background:#1c5042;color:white}.value{display:block;font-size:clamp(24px,3vw,42px);margin:13px 0 9px}.card small{opacity:.82}section{margin:22px 0;padding:26px 30px}.muted{color:#52665e}.plot,.scroll{overflow-x:auto}.plot svg{display:block;width:100%;min-width:660px}.plot text{fill:#4a6056;font:13px system-ui}.meter{display:block;width:85%;max-width:420px;height:4px;margin:6px 0 2px}.pair{grid-template-columns:1.15fr 1fr}.pair section{margin:0;min-width:0}table{width:100%;border-collapse:collapse;font-size:14px;text-align:right}th,td{padding:9px 12px;border-bottom:1px solid #dee3d9;white-space:nowrap}th:first-child{text-align:left}tbody th{font-weight:500}thead{color:#4d6257;background:#f0f3eb}tfoot{background:#e8eee4;font-weight:700}#matice table{font-size:12px}#matice th:first-child{position:sticky;left:0;background:#f3f5ef}#matice th,#matice td{padding:9px 8px}.method{background:transparent}.method p{max-width:95ch}.method p:last-child{margin-bottom:0}footer{margin:20px 0 36px;color:#51655c;font-size:13px}@media(max-width:720px){main,header>div{padding-left:16px;padding-right:16px}.cards,.pair{grid-template-columns:1fr}.intro{padding-top:25px}section,.card{padding:18px}nav{gap:12px}.value{margin:6px 0}.card{padding:16px 18px}th,td{padding:7px}.plot svg{min-width:590px}}@media print{body{background:white}nav{display:none}.plot svg{min-width:0}#matice table{font-size:8px}#matice th,#matice td{padding:4px 2px}.scroll{overflow:visible}.pair{display:block}section{break-inside:avoid}}
"""
html = f"""<!doctype html><html lang="cs"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Osobní výdaje · Petr Svoboda · 2026</title><style>{style}</style></head>
<body><header><div><strong>Osobní finance</strong><span>Petr Svoboda</span></div></header><main>
<nav aria-label="Obsah"><a href="#trend">Měsíční vývoj</a><a href="#kategorie">Kategorie</a><a href="#matice">Měsíční rozpis</a><a href="#prijemci">Příjemci</a><a href="#metodika">Metodika</a></nav>
<div class="intro"><div class="eyebrow">Leden — listopad 2026</div><h1>Přehled výdajů</h1></div>
<div class="cards"><div class="card">Celkové výdaje<strong class="value">{money(total)}</strong><small>Po odečtení vratek</small></div>
<div class="card">Měsíční průměr<strong class="value">{money(Decimal(total)/11)}</strong><small>Za 11 měsíců</small></div>
<div class="card">Největší kategorie<strong class="value">{leader}</strong><small>{money(lead_amount)} · {pct(lead_amount)} výdajů</small></div></div>
<section id="trend"><h2>Měsíční vývoj</h2><p class="muted">Výdaje v tisících Kč. Nejvyšší výdaje měl {MONTHS[peak-1].lower()} ({money(monthly[peak])}).</p><div class="plot">{''.join(svg)}</div></section>
<section id="kategorie"><h2>Výdaje podle kategorií</h2><p class="muted">Podíl každé kategorie na celkových výdajích za období.</p>{categories}</section>
<section id="matice"><h2>Měsíční rozpis</h2><p class="muted">Čisté výdaje podle kategorie a měsíce v Kč.</p>{matrix}</section>
<div class="pair" id="prijemci"><section><h2>Převody na osoby</h2>{recipients}</section><section><h2>Neznámí příjemci</h2><p class="muted">U těchto plateb chybí jméno příjemce, poznámka i zpráva.</p>{unidentified}</section></div>
<section class="method" id="metodika"><h2>Metodika a kontrola</h2>
<p>Zpracováno {len(seen)} jedinečných transakcí ze tří výpisů ČSOB. Kreditní karta obsahuje {sources['card']} řádků, osobní účet {sources['checking']} a spořicí účet {sources['savings']}. Zadání uvádí 477 transakcí. Výpočet zahrnuje všechny řádky z výpisů.</p>
<p>Do výdajů vstupuje {counts['expense']} transakcí včetně {len(refunds)} vratek. Vratky snížily výdaje v původních kategoriích celkem o {money(sum(refunds))}. Platby kartou přebírají kategorii banky, výběry z bankomatu spadají do hotovosti. Částky vycházejí ze zaúčtovaných pohybů.</p>
<p>Mzda a úroky tvoří {counts['income']} příjmových transakcí ve výši {money(signed['income'])}. Příjmy i {counts['own_transfer']} pohybů mezi vlastními účty jsou z výdajů vyloučeny.</p>
{table(['Vlastní převody','Odesláno (Kč)','Přijato (Kč)','Rozdíl (Kč)'], [[name,amount(v),amount(v),'0,00'] for name,v in [('Splátky kreditní karty',24546342),('Převody na spořicí účet',11582615)]])}</section>
<footer>Petr Svoboda · Výpisy ČSOB · Leden až listopad 2026</footer></main></body></html>"""
(OUT / 'report.html').write_text(html, encoding='utf-8')
