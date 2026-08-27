"""Money helpers. D11: money is stored as integer piastres (1 EGP = 100 piastres).

Never use float for money. Convert to EGP only at the display boundary.
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

PIASTRES_PER_EGP = 100

_SUFFIX = {"k": 1_000, "m": 1_000_000, "mm": 1_000_000, "bn": 1_000_000_000, "b": 1_000_000_000}
# Arabic-Indic digits + arabic comma/decimal/thousands separators
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩،٬٫", "0123456789,,.")


class MoneyParseError(ValueError):
    pass


def parse_money_egp(value: object) -> Decimal:
    """Lenient EGP parser for spreadsheet cells.

    Handles ``"8,200,000"``, ``"8.2M"``, ``"1 200 000 ج.م"``, ``"EGP 500k"``,
    Arabic-Indic digits, and plain numbers. Raises ``MoneyParseError`` otherwise.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        raise MoneyParseError("empty")
    if isinstance(value, int | float | Decimal):
        return Decimal(str(value))

    s = str(value).strip().lower().translate(_ARABIC_DIGITS)
    s = s.replace("egp", "").replace("le", "").replace("ج.م", "").replace("جنيه", "")
    s = re.sub(r"[,\s ']", "", s).strip()
    m = re.fullmatch(r"(-?\d*\.?\d+)\s*([a-z]{0,2})", s)
    if not m:
        raise MoneyParseError(f"cannot parse money: {value!r}")
    num, suffix = m.group(1), m.group(2)
    try:
        amount = Decimal(num)
    except InvalidOperation as exc:
        raise MoneyParseError(f"cannot parse money: {value!r}") from exc
    if suffix:
        if suffix not in _SUFFIX:
            raise MoneyParseError(f"unknown magnitude suffix {suffix!r}")
        amount *= _SUFFIX[suffix]
    return amount


def egp_to_piastres(egp: str | int | float | Decimal) -> int:
    return int((Decimal(str(egp)) * PIASTRES_PER_EGP).quantize(Decimal("1"), ROUND_HALF_UP))


def piastres_to_egp(piastres: int) -> Decimal:
    return (Decimal(piastres) / PIASTRES_PER_EGP).quantize(Decimal("0.01"))


def format_egp(piastres: int, *, symbol: str = "EGP") -> str:
    return f"{piastres_to_egp(piastres):,.2f} {symbol}"
