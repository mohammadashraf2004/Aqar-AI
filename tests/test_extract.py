import pytest

from agents.extract import extract_preferences

pytestmark = pytest.mark.unit


def test_arabic_full_sentence():
    p = extract_preferences(
        "أنا معايا ٢.٥ مليون مقدم وأقدر أدفع ٥٠ ألف في الشهر، عايز ٣ أوض في التجمع أو المستقبل، ويفضل تكون 3D."
    )
    assert p["down_payment"] == 2_500_000
    assert p["monthly_budget"] == 50_000
    assert p["bedrooms"] == 3
    assert set(p["locations"]) == {"New Cairo", "Mostakbal City"}
    assert p["wants_3d"] is True


def test_english_search():
    p = extract_preferences("show me 3 bedroom apartments in New Cairo under 10 million")
    assert p["bedrooms"] == 3
    assert "apartment" in p["property_types"]
    assert "New Cairo" in p["locations"]
    assert p["budget"] == 10_000_000


def test_investment_purpose():
    p = extract_preferences("عايز حاجة للاستثمار في الشيخ زايد")
    assert p["purpose"] == "investment"
    assert "Sheikh Zayed" in p["locations"]


def test_monthly_via_installment_phrasing():
    p = extract_preferences("عايز قسط أقل من ٤٥ ألف")
    assert p["monthly_budget"] == 45_000


def test_merges_into_existing():
    p1 = extract_preferences("عايز شقة في التجمع")
    p2 = extract_preferences("ميزانية 8 مليون و 3 غرف", existing=p1)
    assert p2["locations"] == ["New Cairo"]
    assert p2["budget"] == 8_000_000
    assert p2["bedrooms"] == 3


def test_area_in_m2():
    p = extract_preferences("عايز 150 متر على الأقل")
    assert p["min_area"] == 150.0


def test_no_false_budget_from_bedrooms():
    p = extract_preferences("3 bedrooms please")
    assert "budget" not in p
    assert p["bedrooms"] == 3
