import csv, json, re, collections, os, sys
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(os.path.dirname(ROOT), "Dataset")
FILES = {"card": "csob_kreditni_karta.csv", "personal": "csob_osobni_ucet.csv", "savings": "csob_sporici_ucet.csv"}
MONTHS = ["Led", "Úno", "Bře", "Dub", "Kvě", "Čvn", "Čvc", "Srp", "Zář", "Říj", "Lis"]


def num(s):
    return Decimal(s.replace("\xa0", "").replace(" ", "").replace(",", "."))


def load(acct):
    with open(os.path.join(DATA, FILES[acct]), encoding="utf-8-sig") as fh:
        lines = fh.read().splitlines()[3:]
    out = []
    for r in csv.reader(lines, delimiter=";"):
        d, m, y = r[1].split(".")
        out.append(dict(acct=acct, date=f"{y}-{m}-{d}", month=int(m), amount=num(r[2]), cp_name=r[7].strip(),
                        op=r[12], note=r[14].strip(), msg=r[15].strip(), bank_cat=r[16].strip(), id=r[23]))
    return out


def classify(t):
    a, op, name = t["acct"], t["op"], t["cp_name"]
    amt = t["amount"]
    if op in ("Splátka kreditní karty", "Splátka úvěru"):
        return "own_transfer", "Splátka karty", None
    if a == "personal" and t["note"] == "Na spořicí":
        return "own_transfer", "Převod na spořicí", None
    if a == "savings" and name == "Petr Svoboda":
        return "own_transfer", "Příjem na spořicí", None
    if amt > 0 and "Vrácení" in t["msg"]:
        return "expense", t["bank_cat"], None
    if amt > 0:
        return "income", "Mzda" if "TECHNOSYS" in name else "Úroky", None
    if op == "Výběr z bankomatu" or t["bank_cat"] == "Výběr z bankomatu":
        return "expense", "Hotovost", None
    if a == "card":
        return "expense", t["bank_cat"], None
    if t["bank_cat"] != "Odchozí nezatříděná":
        return "expense", t["bank_cat"], None
    if "MBANK" in name:
        return "expense", "Hypotéka", None
    if "GENERALI" in name:
        return "expense", "Pojištění", None
    if not name and not t["note"] and not t["msg"]:
        return "expense", "Neznámí příjemci", None
    return "expense", "Převody na osoby", name


txs = [t for a in FILES for t in load(a)]
for t in txs:
    t["kind"], t["category"], t["person"] = classify(t)

assert len({t["id"] for t in txs}) == len(txs)
print("== RECONCILIATION ==")
print("transactions parsed:", len(txs), dict(collections.Counter(t["acct"] for t in txs)))
print("count per kind:", dict(collections.Counter(t["kind"] for t in txs)))

exp = [t for t in txs if t["kind"] == "expense"]
for t in exp:
    t["spend"] = -t["amount"]
cat_tot = collections.defaultdict(Decimal)
for t in exp:
    cat_tot[t["category"]] += t["spend"]
print("\nTotals per category (CZK):")
for c, v in sorted(cat_tot.items(), key=lambda x: -x[1]):
    print(f"  {c:28s}{v:>14,.2f}")
total = sum(t["spend"] for t in exp)
assert total == sum(cat_tot.values())
print(f"  {'TOTAL EXPENSES':28s}{total:>14,.2f}")
print("refunds:", sum(t["amount"] for t in exp if t["amount"] > 0))
print("income:", {k: str(sum(t['amount'] for t in txs if t['kind'] == 'income' and t['category'] == k)) for k in ("Mzda", "Úroky")})

card_rep = sum(t["amount"] for t in txs if t["acct"] == "card" and t["op"] == "Splátka úvěru")
pers_rep = -sum(t["amount"] for t in txs if t["acct"] == "personal" and t["op"] == "Splátka kreditní karty")
sav_in = sum(t["amount"] for t in txs if t["acct"] == "savings" and t["category"] == "Příjem na spořicí")
sav_out = -sum(t["amount"] for t in txs if t["category"] == "Převod na spořicí")
print(f"\nCard repayment: personal out {pers_rep} vs card in {card_rep}  (expect 245463.42)")
print(f"Savings: personal out {sav_out} vs savings in {sav_in}  (expect 115826.15)")
assert pers_rep == card_rep == Decimal("245463.42") and sav_out == sav_in == Decimal("115826.15")

cats = [c for c, _ in sorted(cat_tot.items(), key=lambda x: -x[1])]
matrix = {c: [float(sum((t["spend"] for t in exp if t["category"] == c and t["month"] == m), Decimal(0))) for m in range(1, 12)] for c in cats}
persons = collections.defaultdict(lambda: [Decimal(0), 0, []])
for t in exp:
    if t["person"]:
        p = persons[t["person"]]
        p[0] += t["spend"]; p[1] += 1; p[2].append(t["date"])
unknown = sorted([dict(date=t["date"], amount=float(t["spend"])) for t in exp if t["category"] == "Neznámí příjemci"], key=lambda x: x["date"])
print("\nPersons:", {k: (str(v[0]), v[1]) for k, v in persons.items()})
print("Unknown:", unknown)
payload = dict(months=MONTHS, cats=cats, matrix=matrix,
               persons=[dict(name=k, total=float(v[0]), n=v[1], dates=sorted(v[2])) for k, v in sorted(persons.items(), key=lambda x: -x[1][0])],
               unknown=unknown, counts=dict(collections.Counter(t["kind"] for t in txs)), total_tx=len(txs))

with open(os.path.join(ROOT, "scripts", "template.html"), encoding="utf-8") as fh:
    html = fh.read().replace("/*DATA*/null", json.dumps(payload, ensure_ascii=False))
with open(os.path.join(ROOT, "report.html"), "w", encoding="utf-8") as fh:
    fh.write(html)
print("\nwrote report.html")
