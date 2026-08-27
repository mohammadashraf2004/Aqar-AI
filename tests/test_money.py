import pytest

from core.money import egp_to_piastres, format_egp, piastres_to_egp

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("egp", "piastres"),
    [
        (0, 0),
        (1, 100),
        ("2500000", 250_000_000),
        ("8_200_000".replace("_", ""), 820_000_000),
        (1234.56, 123_456),
        ("0.005", 1),  # ROUND_HALF_UP
    ],
)
def test_egp_to_piastres(egp, piastres):
    assert egp_to_piastres(egp) == piastres


def test_round_trip_is_stable():
    for p in (0, 1, 99, 100, 123_456_789):
        assert egp_to_piastres(piastres_to_egp(p)) == p


def test_format_egp():
    assert format_egp(820_000_000) == "8,200,000.00 EGP"
    assert format_egp(47_000_00, symbol="ج.م") == "47,000.00 ج.م"
