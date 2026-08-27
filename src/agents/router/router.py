"""Intent router (spec §15). Rule-based, Arabic + English, multi-agent aware.

Returns an ordered list of agent names to run. Dependency order matters:
property (produces units) → investment / lead (analyse those units) → rag
(project knowledge). The graph runs them in that order; each is a no-op unless
selected.
"""
from __future__ import annotations

import re

AGENTS = ("property", "investment", "rag", "lead")

_INVESTMENT = re.compile(
    r"استثمار|للاستثمار|عائد|العائد|إيجار|ايجار|rental|invest(?:ment)?|roi|yield|return|"
    r"appreciat|رأس المال|كويس.*استثمار|good.*invest",
    re.I,
)
_RAG = re.compile(
    r"مرافق|امكانيات|إمكانيات|امنيات|تشطيب|التشطيب|المطور|السمعة|reputation|amenit|finish(?:ing)?|"
    r"سياسة|السياسة|policy|الصيانة|صيانة|maintenance|التسليم|موعد التسليم|delivery date|"
    r"معلومات عن|اخبرني عن|tell me about|about the (?:project|developer|compound)|"
    r"هل المشروع|is the project|is this project|كام سنة|كام غرفة|"
    r"brochure|بروشور|faq|الاسئلة الشائعة|الأسئلة الشائعة",
    re.I,
)
_LEAD = re.compile(
    r"معاينة|زيارة|احجزلي|احجز لي|اطلبلي|اطلب لي|book (?:a )?viewing|schedule (?:a )?viewing|"
    r"request (?:a )?viewing|عايز اشوفها|أحب أزور|contact.*sales|كلم المبيعات|"
    r"save (?:this|the) unit|احفظ|shortlist",
    re.I,
)
_PROPERTY = re.compile(
    r"شقة|شقه|فيلا|دوبلكس|بنتهاوس|وحدة|وحده|unit|apartment|flat|villa|duplex|penthouse|"
    r"عايز|عاوز|ابحث|دور لي|بدور على|looking for|find me|show me|search|أوض|اوض|غرف|"
    r"بكام|السعر|price|مقدم|قسط|budget|تحت \d|less than|under \d|متر|m2|compare (?:these )?units|قارن",
    re.I,
)


def route(message: str, preferences: dict | None = None) -> list[str]:
    prefs = preferences or {}
    picked: list[str] = []

    wants_property = bool(_PROPERTY.search(message)) or any(
        prefs.get(k) is not None for k in ("bedrooms", "budget", "monthly_budget", "locations")
    )
    wants_investment = bool(_INVESTMENT.search(message)) or prefs.get("purpose") == "investment"
    wants_rag = bool(_RAG.search(message))
    wants_lead = bool(_LEAD.search(message))

    if wants_property:
        picked.append("property")
    if wants_investment:
        picked.append("investment")
    if wants_rag:
        picked.append("rag")
    if wants_lead:
        picked.append("lead")

    # investment/lead need units in context
    if ("investment" in picked or "lead" in picked) and "property" not in picked:
        picked.insert(0, "property")

    if not picked:
        picked = ["property"] if _looks_like_search(message) else ["rag"]

    return [a for a in AGENTS if a in picked]  # canonical order


def _looks_like_search(message: str) -> bool:
    return bool(re.search(r"\d|عايز|عاوز|شق|فيلا|apartment|villa|unit|بحث|search", message, re.I))
