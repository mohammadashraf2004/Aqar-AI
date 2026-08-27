import pytest

from core.enums import InstallmentFrequency, StrEnum, UnitStatus

pytestmark = pytest.mark.unit


def test_str_enum_renders_value():
    assert f"{UnitStatus.AVAILABLE}" == "available"
    assert str(UnitStatus.SOLD) == "sold"


def test_only_available_is_recommendable():
    assert UnitStatus.recommendable() == {UnitStatus.AVAILABLE}
    for bad in (UnitStatus.RESERVED, UnitStatus.SOLD, UnitStatus.UNAVAILABLE, UnitStatus.HIDDEN):
        assert bad not in UnitStatus.recommendable()


@pytest.mark.parametrize(
    ("freq", "months"),
    [
        (InstallmentFrequency.MONTHLY, 1),
        (InstallmentFrequency.QUARTERLY, 3),
        (InstallmentFrequency.SEMI_ANNUAL, 6),
        (InstallmentFrequency.ANNUAL, 12),
        (InstallmentFrequency.CUSTOM, None),
    ],
)
def test_installment_frequency_months(freq, months):
    assert freq.months == months


def test_all_enum_values_are_lowercase_strings():
    for cls in StrEnum.__subclasses__():
        for member in cls:
            assert member.value == member.value.lower()
