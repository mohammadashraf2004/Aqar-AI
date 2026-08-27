from decimal import Decimal

import pytest

from core.money import MoneyParseError, parse_money_egp

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("8200000", Decimal("8200000")),
        ("8,200,000", Decimal("8200000")),
        ("8.2M", Decimal("8200000.0")),
        ("8.2 m", Decimal("8200000.0")),
        ("1 200 000", Decimal("1200000")),
        ("EGP 500k", Decimal("500000")),
        ("500 ج.م", Decimal("500")),
        ("٨٢٠٠٠٠٠", Decimal("8200000")),
        ("٨٬٢٠٠٬٠٠٠", Decimal("8200000")),
        (2500000, Decimal("2500000")),
        (Decimal("3.5"), Decimal("3.5")),
    ],
)
def test_parse_money_egp(raw, expected):
    assert parse_money_egp(raw) == expected


@pytest.mark.parametrize("raw", ["", "  ", "abc", "12.3.4", "10 zz", None])
def test_parse_money_rejects_garbage(raw):
    with pytest.raises(MoneyParseError):
        parse_money_egp(raw)
