import collections
from decimal import Decimal
def amt(s):
    s = s.strip().replace('\xa0','').replace(' ','').replace(',', '.')
    return Decimal(s)
def load(path):
    with open(path, encoding='utf-8-sig') as fh:
        lines = fh.read().splitlines()
    return [r.split(';') for r in lines[3:]]

card = load('Dataset/csob_kreditni_karta.csv')
for p in card:
    if p[16] == 'Nákupy a služby' and p[1][3:5] in ('03','06'):
        print(p[1], p[2], p[15])

# month cell for Nakupy in 03 and 06
for mm in ('03','06'):
    vals = [amt(p[2]) for p in card if p[16]=='Nákupy a služby' and p[1][3:5]==mm and p[12]!='Splátka úvěru']
    print(mm, 'rows', len(vals), 'net expense', sum(-v for v in vals))

# check category presence by month for matrix sparsity
cats = collections.defaultdict(collections.Counter)
for p in card:
    if p[12] == 'Splátka úvěru': continue
    mm = p[1][3:5]
    c = 'Hotovost' if p[16]=='Výběr z bankomatu' else p[16]
    cats[c][mm] += 1
print('\ncard category month presence:')
for c, cnt in cats.items():
    print(c, dict(sorted(cnt.items())))
