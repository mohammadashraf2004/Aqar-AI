"""Money helpers. D11: money is stored as integer piastres (1 EGP = 100 piastres).

Never use float for money. Convert to EGP only at the display boundary.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

PIASTRES_PER_EGP = 100


def egp_to_piastres(egp: str | int | float | Decimal) -> int:
    return int((Decimal(str(egp)) * PIASTRES_PER_EGP).quantize(Decimal("1"), ROUND_HALF_UP))


def piastres_to_egp(piastres: int) -> Decimal:
    return (Decimal(piastres) / PIASTRES_PER_EGP).quantize(Decimal("0.01"))


def format_egp(piastres: int, *, symbol: str = "EGP") -> str:
    return f"{piastres_to_egp(piastres):,.2f} {symbol}"
