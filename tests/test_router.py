import pytest

from agents.extract import extract_preferences
from agents.router.router import route

pytestmark = pytest.mark.unit


def _route(msg):
    return route(msg, extract_preferences(msg))


def test_property_only():
    assert _route("عايز شقة 3 أوض تحت 10 مليون") == ["property"]


def test_investment_question_pulls_rag_too():
    r = _route("هل المشروع ده كويس للاستثمار؟")
    assert "investment" in r
    assert "rag" in r
    # investment needs units -> property is prepended
    assert r[0] == "property"


def test_property_plus_investment():
    r = _route("عايز شقة 3 أوض تحت 10 مليون وقولي هل أفضلهم استثمارياً")
    assert r[:2] == ["property", "investment"]


def test_knowledge_only():
    assert _route("ما هي مرافق كمبوند تاج سيتي؟") == ["rag"]


def test_english_investment():
    r = _route("is New Cairo a good area for rental investment returns?")
    assert "investment" in r


def test_viewing_intent_routes_lead():
    r = _route("احجزلي معاينة للوحدة دي")
    assert "lead" in r
    assert "property" in r  # need a unit in context


def test_canonical_order():
    r = _route("عايز شقة للاستثمار واحجزلي معاينة واعرفني عن المطور")
    assert r == ["property", "investment", "rag", "lead"]
