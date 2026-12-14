"""Data contract: every non-blank money field in the raw exports parses in full.

parse_amount() falls back to zero so the nightly run never crashes; this test is
what stops that fallback from silently hiding a new exporter format.
"""

import pytest

from pipeline import ingest
from pipeline.parse import parse_amount_strict


@pytest.mark.parametrize("field", ["amount", "discount_pct"])
def test_every_raw_money_field_parses_in_full(field):
    unparseable = []
    for row in ingest.read_all():
        value = getattr(row, field)
        if not value.strip():
            continue
        try:
            parse_amount_strict(value)
        except ValueError:
            unparseable.append((row.source, row.txn_id, value))
    assert unparseable == []
