import glob
for f in sorted(glob.glob('Dataset/*.csv')):
    with open(f, encoding='utf-8-sig') as fh:
        lines = fh.read().splitlines()
    print('===', f, 'total lines:', len(lines))
    for i, l in enumerate(lines[:5], 1):
        print(i, repr(l[:160]))
    print('...')
    for i, l in enumerate(lines[-3:], len(lines)-2):
        print(i, repr(l[:160]))
    # blank lines?
    blanks = [i for i,l in enumerate(lines,1) if not l.strip()]
    print('blank lines:', blanks)
    # column counts
    counts = {}
    for i,l in enumerate(lines,1):
        if l.strip():
            counts.setdefault(l.count(';')+1, []).append(i)
    print('col counts:', {k: (len(v), v[:3]) for k,v in counts.items()})
    print('last char newline:', open(f,'rb').read().endswith(b'\n'))
    print()
