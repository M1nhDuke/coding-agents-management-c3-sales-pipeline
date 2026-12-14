# Diagnosis: S-014 August revenue 50 043,47 € instead of 56 232,09 €

## The command that went red

```bash
pytest tests/test_pipeline.py::test_s014_august_total_matches_finance
```

Runs ingest → transform → load into a temp database built from `data/raw/` and asserts the
S-014 total **`== Decimal("56232.09")`**, Finance's reconciled figure. Not `!= 50043.47`, which would go green on any other wrong number.
Before the fix: `AssertionError: assert Decimal('50043.47') == Decimal('56232.09')` (commit `c1a603f`).

## What it ruled out

| Hypothesis | Check | Result |
| --- | --- | --- |
| H1: rows missing or duplicated | S-014 row count, unique `txn_id` | 420 / 420: **ruled out** (matches Finance's count) |
| H2: rows dated outside August | months of parsed dates | 0 outside August: **ruled out** |
| H3: discount applied wrongly | total with every discount ignored | 52 448,67 €, still below 56 232,09 €, so discounts can't explain the gap: **ruled out** |
| H4: amounts parsed wrongly | raw amount vs parsed `gross_amount` | 5 rows like `"1 321,49"` parsed as `1`: **confirmed** |

## Cause

The partner exporter groups thousands with a **no-break space (U+00A0)**: `"1 321,49"`.
`parse_amount` used `_AMOUNT_RE.search()`, which accepted the first matching *prefix*, `"1"`.
Five S-014 sales were loaded as 1 €: 6 700,29 € of gross missing, which is 6 188,62 € of net after discounts, exactly the gap Finance reported.
This explains every point in the bug report: the count was right, most days were "a little low", a few days were exact, and there was no error and no alert.

## The fix

`src/pipeline/parse.py`: whitespace inside an amount is removed as a thousands separator, and the
pattern must **fullmatch** the whole field. `parse_amount_strict` raises on anything else, and
`parse_amount` keeps the documented zero fallback for the nightly run. Differential run of
`python -m pipeline totals` before and after the fix: only S-014 changes, and the other 13 stores are identical.

## Regression test

`tests/test_parse.py::test_parses_thousands_separator_from_partner_export`, at the `parse_amount`
seam rather than in internals. Watched it fail on the old code (`Decimal('1') == Decimal('1321.49')`) before fixing.

## Why it was possible, and the check that now blocks it

The zero fallback in `parse_amount` turns any format it doesn't recognise into a silent wrong number, and nothing
checked the raw exports. That alone is the reason "the pipeline ran without errors and nobody got an alert".
`tests/test_raw_contract.py` asserts that every non-blank amount and discount in `data/raw/` parses
**in full**. With the separator handling removed, it goes red and names the 5 rows. CI runs it
(`.github/workflows/tests.yml`) on every push, so the next new exporter format fails the build
instead of reaching Finance.

## Finding placement

- **Enforcement (CI):** this bug class should never have been possible, so it is covered by the contract test above.
- **Remaining judgement call:** whether `parse_amount` should keep falling back to zero in production at all
  (for example, `"n/a"`). That is a product decision, so it is left as an open question for the issue tracker
  rather than changed here.
