import collections

def amt(s):
    s = s.strip().replace('\xa0','').replace(' ','').replace(',', '.')
    return float(s)

def load(path):
    with open(path, encoding='utf-8-sig') as fh:
        lines = fh.read().splitlines()
    return lines[2].split(';'), [r.split(';') for r in lines[3:]]

header, rows = load('Dataset/csob_kreditni_karta.csv')
print('Card category counts / sums:')
by_cat = collections.defaultdict(lambda: [0, 0.0, 0, 0.0])
for p in rows:
    a = amt(p[2]); cat = p[16] if p[12] != 'Splátka úvěru' else '(repayment)'
    c = by_cat[cat]
    c[0] += 1; c[1] += a
    if a < 0: c[2] += 1; c[3] += -a
for cat, (n, s, nn, pos) in sorted(by_cat.items(), key=lambda x: x[1][3]):
    print(f'{cat:30s} n={n:3d} net={s:12,.2f} neg_n={nn:3d} neg_sum={pos:12,.2f}')

print('\nCard rows with category Výběr z bankomatu:')
for p in rows:
    if p[16] == 'Výběr z bankomatu':
        print(p[1], p[2], p[12], p[15])

print('\nCard rows where amount sign disagrees with op or category oddities:')
for p in rows:
    a = amt(p[2])
    if a > 0 and p[12] == 'Čerpání úvěru platební kartou' and 'Vrácení' not in p[15]:
        print('positive spend without Vrácení:', p[1], p[2], p[15])
    if a < 0 and p[12] != 'Čerpání úvěru platební kartou':
        print('negative non-spend:', p[1], p[2], p[12])
    if not p[16]:
        print('empty category:', p[1], p[2], p[12])

print('\nCard date range:', min(p[1] for p in rows), max(p[1] for p in rows))
print('Card months:', collections.Counter(p[1][3:5] for p in rows))
print('Card ops:', collections.Counter(p[12] for p in rows))

# Check messages and possible other refund-related patterns
print('\nMessages containing Vrácení:')
for p in rows:
    if 'Vrácení' in p[15] or 'Vrácení' in p[14]:
        print(p[1], p[2], p[12], p[16], p[15])
