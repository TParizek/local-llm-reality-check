import glob

def amt(s):
    s = s.strip().replace('\xa0','').replace(' ','').replace(',', '.')
    return float(s)

for f in sorted(glob.glob('Dataset/*.csv')):
    with open(f, encoding='utf-8-sig') as fh:
        lines = fh.read().splitlines()
    rows = [r.split(';') for r in lines[3:]]
    print(f, len(rows), 'sum amount:', round(sum(amt(p[2]) for p in rows),2))

# card repayments inflows on card
with open('Dataset/csob_kreditni_karta.csv', encoding='utf-8-sig') as fh:
    rows=[r.split(';') for r in fh.read().splitlines()[3:]]
print('card inflows Splátka úvěru', len([p for p in rows if p[12]=='Splátka úvěru']), round(sum(amt(p[2]) for p in rows if p[12]=='Splátka úvěru'),2))
print('card refunds', [(p[1],p[2],p[15]) for p in rows if amt(p[2])>0 and p[12]!='Splátka úvěru'])

with open('Dataset/csob_osobni_ucet.csv', encoding='utf-8-sig') as fh:
    rows=[r.split(';') for r in fh.read().splitlines()[3:]]
print('personal card repayments', len([p for p in rows if p[12]=='Splátka kreditní karty']), round(sum(amt(p[2]) for p in rows if p[12]=='Splátka kreditní karty'),2))
print('personal savings transfers', len([p for p in rows if p[14]=='Na spořicí']), round(sum(amt(p[2]) for p in rows if p[14]=='Na spořicí'),2))

with open('Dataset/csob_sporici_ucet.csv', encoding='utf-8-sig') as fh:
    rows=[r.split(';') for r in fh.read().splitlines()[3:]]
print('savings inflows', len([p for p in rows if p[12]=='Příchozí úhrada okamžitá']), round(sum(amt(p[2]) for p in rows if p[12]=='Příchozí úhrada okamžitá'),2))
print('savings interest', len([p for p in rows if p[12]=='Zúčtování kladných úroků']), round(sum(amt(p[2]) for p in rows if p[12]=='Zúčtování kladných úroků'),2))
