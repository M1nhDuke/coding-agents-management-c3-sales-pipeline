"""Field-level parsing for incoming sales rows.

Source systems disagree about formatting, so every raw field goes through
here before anything else touches it.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

ZERO = Decimal("0.00")

# Amounts arrive in a few shapes depending on the exporter:
#   "42.50"   POS terminals (US-style decimal point)
#   "42,50"   partner exports (European decimal comma)
#   "1 321,49" partner exports, thousands grouped with a no-break space
#   "-8.00"   refunds
# Anything we cannot make sense of is treated as zero rather than crashing
# the nightly run.
_AMOUNT_RE = re.compile(r"[-+]?[0-9]+(?:[.,][0-9]{1,2})?")


def parse_amount_strict(raw: str) -> Decimal:
    """Parse a monetary amount, raising ValueError unless the whole field is one."""
    # Whitespace inside the number is a thousands separator (U+00A0 from the partner).
    cleaned = re.sub(r"\s", "", raw)
    # fullmatch, not search: a matching prefix ("1" of "1 321,49") is not the amount.
    if not _AMOUNT_RE.fullmatch(cleaned):
        raise ValueError(f"unparseable amount: {raw!r}")
    return Decimal(cleaned.replace(",", "."))


def parse_amount(raw: str) -> Decimal:
    """Parse a monetary amount from an exporter's raw string field."""
    try:
        return parse_amount_strict(raw)
    except (TypeError, ValueError):
        return ZERO


def parse_date(raw: str) -> date:
    """Parse a transaction date. Exporters use ISO or DD/MM/YYYY."""
    raw = raw.strip()
    if "/" in raw:
        day, month, year = raw.split("/")
        return date(int(year), int(month), int(day))
    return date.fromisoformat(raw)


def parse_quantity(raw: str) -> int:
    raw = raw.strip()
    if not raw:
        return 1
    return int(raw)
