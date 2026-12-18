def amt(s):
    s = s.strip().replace('\xa0','').replace(' ','').replace(',', '.')
    return float(s)

def load(path):
    with open(path, encoding='utf-8-sig') as fh:
        lines = fh.read().splitlines()
    header = lines[2].split(';')
    rows = [r.split(';') for r in lines[3:]]
    return header, rows

for name, path in [('PERSONAL', 'Dataset/csob_osobni_ucet.csv'), ('SAVINGS', 'Dataset/csob_sporici_ucet.csv')]:
    header, rows = load(path)
    print('===', name, len(rows))
    print(header)
    for p in rows:
        print(p[1], p[2].rjust(10), '| op:', p[12], '| cat:', p[16], '| note:', p[14], '| msg:', p[15], '| name:', p[7], '| acct:', p[5], p[6])
    print()

print('=== CARD all positive / non-spending rows')
header, rows = load('Dataset/csob_kreditni_karta.csv')
for p in rows:
    if amt(p[2]) > 0:
        print(p[1], p[2], '| op:', p[12], '| cat:', p[16], '| note:', p[14], '| msg:', p[15], '| name:', p[7], '| acct:', p[5], p[6])
