import glob, collections

def parse_amount(s):
    s = s.strip().replace('\xa0','')
    s = s.replace(' ','').replace(',', '.')
    return float(s)

for f in sorted(glob.glob('Dataset/*.csv')):
    with open(f, encoding='utf-8-sig') as fh:
        lines = fh.read().splitlines()
    rows = [r.split(';') for r in lines[3:]]
    print('\n===', f, len(rows))
    for p in rows:
        print(p[1], p[2], '| op:', p[12], '| note:', p[14], '| msg:', p[15][:50], '| cat:', p[16], '| name:', p[7], '| acct:', p[5], p[6])
