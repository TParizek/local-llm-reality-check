import csv
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from html import escape
from pathlib import Path

output = Path(__file__).resolve().parent
months = 'Leden Únor Březen Duben Květen Červen Červenec Srpen Září Říjen Listopad'.split()
expenses = defaultdict(Counter)
kinds, refunds, people, account_counts = Counter(), [], Counter(), Counter()
transfers = defaultdict(lambda: defaultdict(list))
unknown = []
seen = set()
individuals = {'MARKÉTA KREJČÍ', 'DAVID HORÁK', 'LUCIE BENEŠOVÁ', 'NOVÁK JANA'}
for account in ('kreditni_karta', 'osobni_ucet', 'sporici_ucet'):
    with (output.parent / 'Dataset' / f'csob_{account}.csv').open(encoding='utf-8-sig', newline='') as source:
        next(source)
        next(source)
        reader = csv.reader(source, delimiter=';')
        next(reader)
        for row in reader:
            date = datetime.strptime(row[1], '%d.%m.%Y')
            assert date.year == 2026 and date.month <= 11 and row[3] == 'CZK'
            key = (account, row[-1])
            assert row[-1] and key not in seen
            seen.add(key)
            account_counts[account] += 1
            amount = int(Decimal(''.join(row[2].split()).replace(',', '.')) * 100)
            name, operation, note, message, category = (row[i] for i in (7, 12, 14, 15, 16))
            kind = 'expense'
            if operation in ('Splátka kreditní karty', 'Splátka úvěru'):
                kind = 'own_transfer'
                transfers['Kreditní karta'][account].append(amount)
            elif account == 'sporici_ucet' and operation == 'Příchozí úhrada okamžitá' or note == 'Na spořicí' or (account == 'osobni_ucet' and operation == 'Bezhotovostní převod EB' and name.upper() in ('PETR SVOBODA','SVOBODA PETR')):
                kind = 'own_transfer'
                transfers['Spořicí účet'][account].append(amount)
            elif name == 'TECHNOSYS BRNO S.R.O.' or operation == 'Zúčtování kladných úroků':
                assert amount > 0
                kind = 'income'
            else:
                if amount > 0:
                    assert 'Vrácení' in message
                    refunds.append(amount)
                if 'Výběr z bankomatu' in (category, operation):
                    category = 'Hotovost'
                elif category == 'Odchozí nezatříděná':
                    if name == 'MBANK, A.S.':
                        category = 'Hypotéka'
                    elif name == 'GENERALI CZECH REPUBLIC':
                        category = 'Pojištění auta'
                    elif name in individuals:
                        category = 'Převody na osoby'
                        people[name.title()] -= amount
                    else:
                        assert not any([*row[5:8], note, message])
                        category = 'Neznámí příjemci'
                        unknown.append((row[1], -amount))
                assert category
                expenses[category][date.month] -= amount
            kinds[kind] += 1

def num(cents):
    return f'{Decimal(cents)/100:,.2f}'.replace(',', ' ').replace('.', ',')

def money(cents):
    return num(cents) + ' Kč'

totals = Counter({c: sum(v.values()) for c, v in expenses.items()})
monthly = [sum(v[m] for v in expenses.values()) for m in range(1,12)]
total = sum(monthly)
assert sum(totals.values()) == total and sum(kinds.values()) == len(seen) == 480
assert sum(people.values()) == totals['Převody na osoby']
assert sum(a for _, a in unknown) == totals['Neznámí příjemci']
checks = []
for title, destination, expected in [('Kreditní karta','kreditni_karta',24546342),('Spořicí účet','sporici_ucet',11582615)]:
    outgoing = [-x for x in transfers[title]['osobni_ucet']]
    incoming = transfers[title][destination]
    assert sorted(outgoing) == sorted(incoming) and sum(incoming) == expected
    checks.append([title, len(incoming), money(sum(outgoing)), money(sum(incoming))])
print(account_counts, kinds)
print(*[(c,money(x)) for c,x in totals.most_common()], sep='\n')
print(checks, 'Total:', money(total), 'Refunds:', money(sum(refunds)))

def table(headers, rows, footer=None):
    def line(values, heading=False):
        cells = []
        for i, value in enumerate(values):
            tag = 'th' if heading or i == 0 else 'td'
            scope = (' scope="col"' if heading else ' scope="row"') if tag == 'th' else ''
            cells.append(f'<{tag}{scope}>{escape(str(value))}</{tag}>')
        return '<tr>' + ''.join(cells) + '</tr>'
    return '<div class="scroll"><table><thead>'+line(headers,True)+'</thead><tbody>'+''.join(line(r) for r in rows)+'</tbody>'+ ('<tfoot>'+line(footer)+'</tfoot>' if footer else '')+'</table></div>'

def share(value):
    return f'{100*value/total:.2f}'.replace('.', ',')+' %'

ranked = totals.most_common()
peak = max(monthly)
bars = []
for i,v in enumerate(monthly):
    x = 70+i*81
    height = 152*v/peak
    color = '#ae551e' if v == peak else '#247469'
    bars.append(f'<g><title>{months[i]} · {money(v)}</title><rect x="{x}" y="{190-height}" width="46" height="{height}" rx="3" fill="{color}"/><text x="{x+23}" y="{182-height}">{num(v/1000)}</text><text x="{x+23}" y="214">{months[i][:3]}.</text></g>')
svg = '<div class="scroll"><svg viewBox="0 0 980 230" role="img" aria-label="Měsíční výdaje v tisících korun, přesné hodnoty jsou v tabulce podle měsíců."><path d="M50 190H960" stroke="#aabdb5"/>'+''.join(bars)+'</svg></div>'
structure = ''.join(f'<div class="rank"><span>{c}</span><div class="track"><i style="width:{v/ranked[0][1]*100:.3f}%"></i></div><b>{share(v)}</b></div>' for c,v in ranked)
matrix = table(['Kategorie / Kč',*months,'Celkem'],[[c,*[num(expenses[c][m]) for m in range(1,12)],num(v)] for c,v in ranked],['Celkem',*map(num,monthly),num(total)])
html = f'''<!doctype html><html lang="cs"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Osobní výdaje · Petr Svoboda</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f6f6f0;color:#173c36;font:16px/1.5 system-ui,sans-serif}}main{{max-width:1220px;margin:auto;padding:38px clamp(16px,4vw,54px) 60px}}header{{padding:22px 0 28px;border-top:4px solid #225f55}}h1,h2{{font-family:Georgia,serif;font-weight:normal;line-height:1.13}}h1{{font-size:clamp(42px,6vw,80px);margin:14px 0}}h2{{font-size:31px;margin:0 0 15px}}p{{margin:8px 0 16px}}.meta{{letter-spacing:.08em;text-transform:uppercase;font-size:12px;font-weight:700}}.cards,.pair{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.cards article{{background:#174d46;color:white;padding:22px;border-radius:8px}}article strong{{font-size:clamp(20px,2.4vw,34px);display:block;margin:10px 0 4px}}article small{{color:#d6e8df}}section{{background:#fffefa;border:1px solid #d5dfd6;border-radius:10px;padding:clamp(16px,3vw,32px);margin-top:20px;min-width:0}}.pair{{grid-template-columns:1fr 1fr}}.scroll{{overflow:auto}}table{{font-size:13px;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}td,th{{text-align:right;padding:8px 10px;border-bottom:1px solid #dde4de;white-space:nowrap}}th:first-child{{text-align:left}}tbody th{{font-weight:500}}thead,tfoot{{background:#edf3ed}}.rank{{display:grid;grid-template-columns:minmax(125px,185px) 1fr 65px;align-items:center;gap:12px;font-size:14px;margin:8px 0}}.rank b{{text-align:right}}.track,i{{height:8px;border-radius:4px;background:#e8eee8}}i{{display:block;background:#247469}}svg{{display:block;width:100%;min-width:680px}}svg text{{font:13px system-ui;fill:#27443d;text-anchor:middle}}details{{margin-top:20px}}summary{{cursor:pointer;font-weight:600}}@media(max-width:720px){{.cards,.pair{{grid-template-columns:1fr}}.cards article{{padding:15px}}}}
</style><main><header><div class="meta">Petr Svoboda · Leden až listopad 2026</div><h1>Osobní výdaje</h1></header>
<div class="cards"><article>Výdaje celkem<strong>{money(total)}</strong><small>Po odečtení vratek</small></article><article>Měsíční průměr<strong>{money(Decimal(total)/11)}</strong><small>Za 11 měsíců</small></article><article>Největší kategorie<strong>{ranked[0][0]}</strong><small>{money(ranked[0][1])} · {share(ranked[0][1])} výdajů</small></article></div>
<section><h2>Měsíční výdaje</h2><p>V tisících Kč. Nejvyšší výdaje připadly na měsíc {months[monthly.index(peak)].lower()} ({money(peak)}).</p>{svg}</section>
<section><h2>Výdaje podle kategorií</h2>{structure}<details open><summary>Částky a podíly</summary>{table(['Kategorie','Výdaje','Podíl'],[[c,money(v),share(v)] for c,v in ranked],['Celkem',money(total),'100 %'])}</details></section>
<section><h2>Kategorie po měsících</h2><p>Částky v Kč. Tabulku lze posouvat do stran.</p>{matrix}</section>
<div class="pair"><section><h2>Převody na osoby</h2>{table(['Příjemce','Částka'],[[n,money(v)] for n,v in people.most_common()],['Celkem',money(sum(people.values()))])}</section>
<section><h2>Neznámí příjemci</h2>{table(['Datum','Částka'],[[d,money(v)] for d,v in unknown],['Celkem',money(sum(v for _,v in unknown))])}</section></div>
<section><h2>Metodika a kontrola</h2><p>Podle data zaúčtování bylo zpracováno {len(seen)} transakcí (kreditní karta 339, osobní účet 119, spořicí účet 22). Zadání uvádí 477 transakcí. Každý export obsahuje o jeden řádek více a všechny jsou zahrnuty.</p><p>Výdaje tvoří {kinds['expense']} transakcí včetně výběrů hotovosti a převodů jiným osobám. Dvě vratky v souhrnné výši {money(sum(refunds))} snižují výdaje v kategorii Nákupy a služby v měsíci zaúčtování.</p><p>Mzda a připsané úroky ({kinds['income']} příjmů) jsou z výdajů vyloučeny. Stejně tak bylo vyloučeno {kinds['own_transfer']} zápisů převodů mezi vlastními účty. U každé splátky karty a každého převodu na spoření odpovídá odeslaná částka přijaté.</p>{table(['Cílový účet','Počet převodů','Odesláno','Přijato'],checks)}</section></main></html>'''
(output / 'report.html').write_text(html, encoding='utf-8')
