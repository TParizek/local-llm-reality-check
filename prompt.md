# Task: Personal Finance Analysis → HTML Report

## Goal

Analyze the bank transaction data in `Dataset/` and produce a single self-contained
HTML report (`report.html`) at the project root summarizing personal spending for
January–November 2026.

## Input data

Three CSV exports from ČSOB bank (Czech Republic), one per account. All three
accounts belong to the same person (Petr Svoboda):

- `Dataset/csob_kreditni_karta.csv` — credit card (338 transactions)
- `Dataset/csob_osobni_ucet.csv` — personal checking account (118 transactions)
- `Dataset/csob_sporici_ucet.csv` — savings account (21 transactions)

Format: line 1 = title, line 2 = blank, line 3 = header (semicolon-separated),
line 4+ = data rows. UTF-8 with BOM, rows sorted newest-first. Key columns
(1-based):

| col | field | notes |
|-----|-------|-------|
| 2   | date | `dd.mm.yyyy` |
| 3   | amount (CZK) | outflows negative; space thousands separator, decimal comma — e.g. `-1 598,00` |
| 5   | balance | **unreliable — do not use for calculations** |
| 6/7 | counterparty account / bank code | may be empty |
| 8   | counterparty name | may be empty |
| 13  | operation type | e.g. `Splátka kreditní karty`, `Výběr z bankomatu` |
| 15  | own note (vlastní poznámka) | e.g. `Hypotéka - byt Brno`, `Na spořicí` |
| 16  | message (zpráva) | card tx: `Částka: X, Místo: Y`; refunds: `Vrácení zboží, …` |
| 17  | bank's own category (kategorie) | e.g. `Potraviny`, `Restaurace`, or `Odchozí nezatříděná` |

## Classification

Assign every transaction to exactly one of:

- **expense** — real spending, with a Czech category name
- **income** — money received (salary, interest) — never an expense
- **own_transfer** — movement between the person's own three accounts — excluded from expenses

Rules:

1. Transfers to/from your own accounts are `own_transfer`, including the monthly
   credit-card repayment (personal → card, `Splátka kreditní karty` /
   `Splátka úvěru`) and transfers to savings (`Na spořicí`). **Credit-card
   repayments are not expenses.**
2. Salary (TECHNOSYS BRNO S.R.O., 58,000 CZK monthly) and savings interest
   (`Zúčtování kladných úroků`) are `income`.
3. Refunds — positive amounts with `Vrácení` in the message — are expenses that
   **offset** spending (they reduce the total), not income.
4. ATM withdrawals (`Výběr z bankomatu`) are expenses, category `Hotovost`.
5. Card purchases: keep the bank's own category (`Potraviny`, `Restaurace`, …).
6. Unclassified outflows on the personal account (`Odchozí nezatříděná`):
   classify using counterparty name + note. The data contains a mortgage payment
   (MBANK, A.S.), car insurance (GENERALI CZECH REPUBLIC) and transfers to
   several individuals — these belong in sensible categories (e.g. mortgage,
   insurance, `Převody na osoby`), not in a catch-all bucket.
7. A few outflows have no counterparty, note or message at all — genuinely
   unknown. List them in a `Neznámí příjemci` section of the report rather than
   dropping or guessing them.

Transfers to other people, mortgage and insurance payments all count as
expenses (money leaving the household).

## Report requirements

`report.html` at the project root:

- Single self-contained file: all CSS, JS and data inlined; no external requests
  (must work offline from disk). No chart libraries — hand-rolled SVG or canvas.
- UI text and category names in Czech.
- Sections:
  1. Summary cards — total expenses, monthly average, largest category (period Jan–Nov 2026)
  2. Monthly spending trend — bar chart, one bar per month
  3. Category structure — donut or horizontal bars + table with totals and % per category
  4. Month × category matrix — full table with row and column totals
  5. `Převody na osoby` — per-person breakdown of transfers to individuals
  6. `Neznámí příjemci` — table of the unidentifiable transactions (date, amount)
  7. Short methodology note — what is excluded from expenses (own transfers), how refunds are handled
- Interactivity (tooltips, category filtering) is a plus, not required.

## Correctness requirements

- All 477 transactions must be parsed and classified exactly once — nothing
  dropped, nothing double-counted.
- Grand total = sum of category totals; refunds reduce the total.
- Cross-checks that must hold in your output: credit-card repayments on the
  personal account match inflows on the card (245,463.42 CZK); transfers to
  savings match inflows on the savings account (115,826.15 CZK).
- Print a reconciliation summary while building (counts per kind, totals per
  category) so the numbers can be verified.

## Deliverables

- `report.html` — the only required deliverable, at project root.
- Intermediate scripts/data files are fine anywhere in the project (e.g.
  `scripts/`, `data/`); keep them — they document your approach.
- Code and comments in English; report UI text in Czech.

## Definition of done

1. `report.html` opens offline and renders all sections without console errors.
2. Totals reconcile with the checks above; reconciliation summary printed during build.
3. Every transaction accounted for exactly once.
