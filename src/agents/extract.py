"""Rule-based natural-language → structured preferences (Arabic + English).

Deterministic and key-free. An LLM extractor can layer on top later; this is
the always-available floor and what the tests pin.
"""
from __future__ import annotations

import re
from decimal import Decimal

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩،٬", "0123456789,,")

# canonical location -> spellings (lowercased)
LOCATIONS: dict[str, tuple[str, ...]] = {
    "New Cairo": ("new cairo", "التجمع", "تجمع", "القاهرة الجديدة", "fifth settlement", "التجمع الخامس"),
    "Sheikh Zayed": ("sheikh zayed", "الشيخ زايد", "زايد"),
    "6th of October": ("6 october", "6th of october", "6 أكتوبر", "اكتوبر", "٦ اكتوبر"),
    "Mostakbal City": ("mostakbal", "mostakbal city", "المستقبل", "مدينة المستقبل"),
    "New Capital": ("new capital", "administrative capital", "العاصمة", "العاصمة الادارية", "العاصمة الإدارية"),
    "North Coast": ("north coast", "sahel", "الساحل", "الساحل الشمالي"),
    "Madinaty": ("madinaty", "مدينتي"),
    "Al Rehab": ("rehab", "al rehab", "الرحاب"),
    "Nasr City": ("nasr city", "مدينة نصر"),
    "Maadi": ("maadi", "المعادي"),
    "Zamalek": ("zamalek", "الزمالك"),
    "New Zayed": ("new zayed", "زايد الجديدة"),
}

PROPERTY_TYPES: dict[str, tuple[str, ...]] = {
    "apartment": ("apartment", "flat", "شقة", "شقه"),
    "villa": ("villa", "فيلا", "فيلة"),
    "duplex": ("duplex", "دوبلكس"),
    "penthouse": ("penthouse", "بنتهاوس"),
    "townhouse": ("townhouse", "تاون هاوس", "تاونهاوس"),
    "twinhouse": ("twinhouse", "twin house", "توين هاوس"),
    "studio": ("studio", "استوديو", "ستوديو"),
    "chalet": ("chalet", "شاليه"),
    "office": ("office", "مكتب", "اداري", "إداري"),
    "retail": ("retail", "shop", "محل", "تجاري"),
}

_MAGNITUDE = [
    (("مليون", "million", "m ", "m.", " m", "mn"), 1_000_000),
    (("الف", "ألف", "thousand", "k ", " k", "k."), 1_000),
]


def _to_number(raw: str) -> Decimal | None:
    raw = raw.translate(_AR_DIGITS).lower()
    m = re.search(r"(\d[\d,\.]*)\s*(مليون|million|m\b|mn|الف|ألف|thousand|k\b)?", raw)
    if not m:
        return None
    num = m.group(1).replace(",", "")
    try:
        val = Decimal(num)
    except Exception:  # noqa: BLE001
        return None
    unit = (m.group(2) or "").strip()
    for keys, mult in _MAGNITUDE:
        if any(unit == k.strip() or unit in k for k in keys):
            val *= mult
            break
    return val


def extract_preferences(message: str, existing: dict | None = None) -> dict:
    prefs = dict(existing or {})
    text = message.translate(_AR_DIGITS)
    low = text.lower()

    # ── money ──
    _amt = r"([\d,\.]+\s*(?:مليون|million|m|mn|الف|ألف|k)?)"
    down_m = (
        re.search(rf"(?:مقدم|مقدمه|مقدّم|down\s*payment|deposit)\s*[:\-]?\s*{_amt}", low)
        or re.search(rf"(?:معايا|معي|عندي|i have|have)\s*{_amt}\s*(?:مقدم|كمقدم|down)", low)
        or re.search(rf"{_amt}\s*(?:مقدم|كمقدم|as (?:a )?down\s*payment)", low)
    )
    if down_m:
        v = _to_number(down_m.group(1))
        if v and v >= 10_000:
            prefs["down_payment"] = float(v)

    monthly_m = re.search(
        r"([\d,\.]+\s*(?:الف|ألف|k|thousand)?)\s*(?:في\s*الشهر|شهري|شهريا|monthly|/\s*month|per\s*month|بالشهر)",
        low,
    ) or re.search(r"(?:قسط|installment|قسط شهري)\s*[:\-]?\s*(?:اقل من|less than|<|أقل من)?\s*([\d,\.]+\s*(?:الف|ألف|k)?)", low)
    if monthly_m:
        v = _to_number(monthly_m.group(1))
        if v:
            prefs["monthly_budget"] = float(v)

    budget_m = re.search(
        r"(?:budget|ميزانية|السعر|بحدود|في حدود|تحت|اقل من|أقل من|less than|under|up to|حتى)\s*[:\-]?\s*"
        r"([\d,\.]+\s*(?:مليون|million|m|الف|ألف|k)?)",
        low,
    )
    if budget_m:
        v = _to_number(budget_m.group(1))
        if v and v >= 100_000:  # ignore small numbers that are really bedrooms etc.
            prefs["budget"] = float(v)

    # ── bedrooms ──
    bed_m = re.search(r"(\d+)\s*(?:أوض|اوض|أوضة|اوضه|غرف|غرفة|bed(?:room)?s?|br\b|-?bedroom)", low)
    if bed_m:
        prefs["bedrooms"] = int(bed_m.group(1))

    # ── locations ──
    found_locs: list[str] = list(prefs.get("locations", []))
    for canon, spellings in LOCATIONS.items():
        if canon in found_locs:
            continue
        if any(sp in low for sp in spellings):
            found_locs.append(canon)
    if found_locs:
        prefs["locations"] = found_locs

    # ── property types ──
    ptypes: list[str] = list(prefs.get("property_types", []))
    for canon, spellings in PROPERTY_TYPES.items():
        if canon not in ptypes and any(sp in low for sp in spellings):
            ptypes.append(canon)
    if ptypes:
        prefs["property_types"] = ptypes

    # ── 3D ──
    if re.search(r"\b3\s*d\b|ثري دي|تلات دي|ثلاثي الابعاد|ثلاثي الأبعاد", low):
        prefs["wants_3d"] = True

    # ── purpose ──
    if re.search(r"استثمار|invest|عائد|rental|rent out|للايجار", low):
        prefs["purpose"] = "investment"
    elif re.search(r"للسكن|سكن|residence|live in|to live", low):
        prefs["purpose"] = "personal_residence"

    # ── area ──
    area_m = re.search(r"(\d{2,4})\s*(?:متر|م2|m2|sqm|sq\.?\s*m)", low)
    if area_m:
        prefs["min_area"] = float(area_m.group(1))

    return prefs
