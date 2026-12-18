import collections
from decimal import Decimal, ROUND_HALF_UP

def amt(s):
    s = s.strip().replace('\xa0','').replace(' ','').replace(',', '.')
    return Decimal(s)

def load(path):
    with open(path, encoding='utf-8-sig') as fh:
        lines = fh.read().splitlines()
    return [r.split(';') for r in lines[3:]]

card = load('Dataset/csob_kreditni_karta.csv')
personal = load('Dataset/csob_osobni_ucet.csv')
savings = load('Dataset/csob_sporici_ucet.csv')

month_totals = collections.defaultdict(Decimal)
cat_totals = collections.defaultdict(Decimal)
cat_counts = collections.defaultdict(int)

def month_of(row):
    d = row[1]
    dd, mm, yyyy = d.split('.')
    return f'{yyyy}-{mm}'

# card
for p in card:
    a = amt(p[2]); m = month_of(p)
    if p[12] == 'Splátka úvěru':
        continue
    cat = 'Hotovost' if p[16] == 'Výběr z bankomatu' else p[16]
    exp = -a
    month_totals[m] += exp
    cat_totals[cat] += exp
    cat_counts[cat] += 1

# personal
for p in personal:
    a = amt(p[2]); m = month_of(p)
    op = p[12]; cat0 = p[16]
    if op == 'Příchozí úhrada okamžitá' and cat0 == 'Příjem':
        continue
    if op == 'Splátka kreditní karty':
        continue
    if op == 'Bezhotovostní převod EB' and p[14] == 'Na spořicí':
        continue
    if cat0 == 'Provoz domácnosti':
        cat = 'Provoz domácnosti'
    else:
        name = p[7].strip()
        if name == 'MBANK, A.S.':
            cat = 'Hypotéka'
        elif name == 'GENERALI CZECH REPUBLIC':
            cat = 'Pojištění'
        elif name:
            cat = 'Převody na osoby'
        else:
            cat = 'Neznámí příjemci'
    exp = -a
    month_totals[m] += exp
    cat_totals[cat] += exp
    cat_counts[cat] += 1

print('Month totals:')
for m in sorted(month_totals):
    print(m, f'{month_totals[m]:>12,.2f}')
total = sum(month_totals.values())
print('TOTAL', f'{total:,.2f}', 'monthly avg', f'{total/11:,.2f}')
print('\nCategory totals:')
for cat, val in sorted(cat_totals.items(), key=lambda x: -x[1]):
    print(f'{cat:25s} {val:>12,.2f}  {val/total*100:6.2f}%  n={cat_counts[cat]}')
print('sum cat', sum(cat_totals.values()))
print('\nRefunds:', [p for p in card if amt(p[2]) > 0 and p[12] == 'Čerpání úvěru platební kartou'])
print('refund total:', sum(amt(p[2]) for p in card if amt(p[2]) > 0 and p[12] == 'Čerpání úvěru platební kartou'))
print('\nGross card spending:', -sum(amt(p[2]) for p in card if p[12] == 'Čerpání úvěru platební kartou'))
print('Personal transfers:', collections.defaultdict(Decimal))
people = collections.defaultdict(lambda: [0, Decimal(0)])
for p in personal:
    if p[12] != 'Splátka kreditní karty' and p[14] != 'Na spořicí' and p[16] == 'Odchozí nezatříděná' and p[7].strip() not in ('MBANK, A.S.', 'GENERALI CZECH REPUBLIC'):
        name = p[7].strip()
        if name:
            people[name][0] += 1
            people[name][1] += -amt(p[2])
for k,v in sorted(people.items(), key=lambda x: -x[1][1]):
    print(k, v[0], f'{v[1]:,.2f}')
print('people total', sum(v[1] for v in people.values()))
print('\nUnknowns:')
for p in personal:
    if p[16] == 'Odchozí nezatříděná' and not p[7].strip():
        print(p[1], p[2], f'{abs(amt(p[2])):,.2f}')
print('unknown total', sum(-amt(p[2]) for p in personal if p[16] == 'Odchozí nezatříděná' and not p[7].strip()))
print('\nIncome:', 58000*11 + sum(amt(p[2]) for p in savings if p[12] == 'Zúčtování kladných úroků'))
