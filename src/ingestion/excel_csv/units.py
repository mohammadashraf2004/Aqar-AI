"""Parse + validate a developer unit sheet (xlsx / csv).

Flow (spec §11): parse → normalise headers → per-row validate → dedupe →
preview / commit. Invalid rows are never silently dropped — every input row
appears in the report with an action and, if rejected, its reasons.
"""
from __future__ import annotations

import datetime as _dt
import io
from decimal import Decimal

import pandas as pd

from core.enums import Finishing, PropertyType, UnitStatus
from core.money import MoneyParseError, parse_money_egp

# canonical field -> accepted header spellings (lowercased, stripped)
HEADER_ALIASES: dict[str, set[str]] = {
    "unit_number": {"unit_number", "unit", "unit no", "unit no.", "unit code", "code", "رقم الوحدة", "الوحدة", "كود"},
    "property_type": {"property_type", "type", "unit type", "نوع", "النوع", "نوع الوحدة"},
    "area": {"area", "size", "bua", "area (m2)", "area sqm", "م2", "المساحة", "مساحة"},
    "bedrooms": {"bedrooms", "beds", "rooms", "br", "عدد الغرف", "غرف", "الغرف"},
    "bathrooms": {"bathrooms", "baths", "wc", "حمامات", "الحمامات", "دورات المياه"},
    "floor": {"floor", "level", "الدور", "الطابق"},
    "view": {"view", "الإطلالة", "الاطلالة", "المنظر"},
    "finishing": {"finishing", "finish", "التشطيب", "التشطيبات"},
    "price": {"price", "total price", "unit price", "amount", "السعر", "السعر الإجمالي", "الإجمالي"},
    "maintenance_fee": {"maintenance", "maintenance fee", "الصيانة", "وديعة الصيانة"},
    "status": {"status", "availability", "الحالة", "التوفر"},
    "delivery_date": {"delivery", "delivery date", "handover", "التسليم", "تاريخ التسليم"},
    "phase": {"phase", "stage", "المرحلة"},
}

_STATUS_ALIASES = {
    "available": UnitStatus.AVAILABLE, "avail": UnitStatus.AVAILABLE, "متاح": UnitStatus.AVAILABLE,
    "متاحة": UnitStatus.AVAILABLE, "for sale": UnitStatus.AVAILABLE,
    "reserved": UnitStatus.RESERVED, "hold": UnitStatus.RESERVED, "محجوز": UnitStatus.RESERVED,
    "محجوزة": UnitStatus.RESERVED,
    "sold": UnitStatus.SOLD, "مباع": UnitStatus.SOLD, "مباعة": UnitStatus.SOLD,
    "unavailable": UnitStatus.UNAVAILABLE, "غير متاح": UnitStatus.UNAVAILABLE,
    "hidden": UnitStatus.HIDDEN,
}
_TYPE_ALIASES = {
    "apartment": PropertyType.APARTMENT, "flat": PropertyType.APARTMENT, "شقة": PropertyType.APARTMENT,
    "duplex": PropertyType.DUPLEX, "دوبلكس": PropertyType.DUPLEX,
    "penthouse": PropertyType.PENTHOUSE, "بنتهاوس": PropertyType.PENTHOUSE,
    "studio": PropertyType.STUDIO, "استوديو": PropertyType.STUDIO,
    "villa": PropertyType.VILLA, "فيلا": PropertyType.VILLA,
    "townhouse": PropertyType.TOWNHOUSE, "تاون هاوس": PropertyType.TOWNHOUSE,
    "twinhouse": PropertyType.TWINHOUSE, "twin house": PropertyType.TWINHOUSE, "توين هاوس": PropertyType.TWINHOUSE,
    "chalet": PropertyType.CHALET, "شاليه": PropertyType.CHALET,
    "cabin": PropertyType.CABIN, "office": PropertyType.OFFICE, "retail": PropertyType.RETAIL,
    "clinic": PropertyType.CLINIC, "land": PropertyType.LAND, "أرض": PropertyType.LAND,
    "محل": PropertyType.RETAIL, "مكتب": PropertyType.OFFICE, "عيادة": PropertyType.CLINIC,
}
_FINISH_ALIASES = {
    "none": Finishing.NONE, "without finishing": Finishing.NONE, "بدون تشطيب": Finishing.NONE,
    "core and shell": Finishing.CORE_AND_SHELL, "core & shell": Finishing.CORE_AND_SHELL,
    "semi finished": Finishing.SEMI_FINISHED, "semi-finished": Finishing.SEMI_FINISHED, "نصف تشطيب": Finishing.SEMI_FINISHED,
    "fully finished": Finishing.FULLY_FINISHED, "finished": Finishing.FULLY_FINISHED, "تشطيب كامل": Finishing.FULLY_FINISHED,
    "furnished": Finishing.FURNISHED, "مفروش": Finishing.FURNISHED,
}


class SheetParseError(Exception):
    pass


def read_table(content: bytes, filename: str) -> pd.DataFrame:
    """Parse an uploaded sheet under explicit resource limits (security spec §84).

    Spreadsheets are untrusted input and a natural denial-of-service vector: a
    small file can declare an enormous grid, and a legitimate-looking workbook
    can be a zip bomb. So:

    * size ceiling before parsing (``IMPORT_MAX_MB``);
    * only ``.csv`` and ``.xlsx``. ``.xlsm``/``.xltm`` are refused outright —
      openpyxl does not execute macros, but there is no reason to accept a
      macro-bearing workbook, and ``.xls`` (the OLE2 format) is a different
      parser surface we do not want;
    * ``openpyxl`` in read-only mode with the shape checked before materialising
      cells, so a sheet claiming a million rows is rejected rather than
      allocated;
    * row and column caps on the resulting frame.
    """
    from core.config import get_settings
    from core.files import safe_filename

    s = get_settings()
    name = safe_filename(filename, fallback="upload.csv").lower()

    if not content:
        raise SheetParseError("file is empty")
    if len(content) > s.IMPORT_MAX_MB * 1024 * 1024:
        raise SheetParseError(f"file exceeds {s.IMPORT_MAX_MB} MB")
    if name.endswith((".xlsm", ".xltm", ".xls", ".xlsb")):
        raise SheetParseError(
            "macro-enabled and legacy Excel formats are not accepted — save as .xlsx or .csv"
        )

    try:
        if name.endswith(".csv"):
            df = pd.read_csv(
                io.BytesIO(content),
                dtype=str,
                keep_default_na=False,
                nrows=s.IMPORT_MAX_ROWS + 1,
            )
        elif name.endswith(".xlsx"):
            _check_xlsx_shape(content, s.IMPORT_MAX_ROWS, s.IMPORT_MAX_COLUMNS)
            df = pd.read_excel(io.BytesIO(content), dtype=str, engine="openpyxl").fillna("")
        else:
            raise SheetParseError("unsupported file type — use .csv or .xlsx")
    except SheetParseError:
        raise
    except Exception as exc:  # noqa: BLE001
        # Never surface the parser's own message: it can contain file paths
        # and library internals (§59).
        raise SheetParseError("could not read spreadsheet — check the file format") from exc

    if len(df.columns) > s.IMPORT_MAX_COLUMNS:
        raise SheetParseError(f"sheet has more than {s.IMPORT_MAX_COLUMNS} columns")
    if len(df) > s.IMPORT_MAX_ROWS:
        raise SheetParseError(f"sheet has more than {s.IMPORT_MAX_ROWS} rows")
    return df


def _check_xlsx_shape(content: bytes, max_rows: int, max_cols: int) -> None:
    """Read only the worksheet dimensions before letting pandas load cells."""
    import openpyxl

    try:
        wb = openpyxl.load_workbook(
            io.BytesIO(content), read_only=True, data_only=True, keep_links=False
        )
    except Exception as exc:  # noqa: BLE001
        raise SheetParseError("could not read spreadsheet — check the file format") from exc
    try:
        ws = wb.worksheets[0] if wb.worksheets else None
        if ws is None:
            raise SheetParseError("workbook has no sheets")
        if (ws.max_row or 0) > max_rows:
            raise SheetParseError(f"sheet has more than {max_rows} rows")
        if (ws.max_column or 0) > max_cols:
            raise SheetParseError(f"sheet has more than {max_cols} columns")
    finally:
        wb.close()


def map_headers(columns: list[str]) -> tuple[dict[str, str], list[str]]:
    """Return {canonical: original_column} and the list of unmapped originals."""
    mapping: dict[str, str] = {}
    unmapped: list[str] = []
    for original in columns:
        key = str(original).strip().lower()
        for canonical, aliases in HEADER_ALIASES.items():
            if key == canonical or key in aliases:
                mapping.setdefault(canonical, original)
                break
        else:
            unmapped.append(str(original))
    return mapping, unmapped


def _cell(row, mapping, key):
    col = mapping.get(key)
    if col is None:
        return None
    val = row.get(col)
    if val is None:
        return None
    s = str(val).strip()
    return s or None


def normalise_row(row, mapping) -> tuple[dict, list[str]]:
    """Return (normalised dict, errors). Money fields are integer piastres."""
    errors: list[str] = []
    out: dict = {}

    unit_number = _cell(row, mapping, "unit_number")
    if not unit_number:
        errors.append("missing unit_number")
    out["unit_number"] = unit_number

    raw_type = _cell(row, mapping, "property_type")
    if not raw_type:
        errors.append("missing property_type")
    elif raw_type.lower() not in _TYPE_ALIASES:
        errors.append(f"unknown property_type {raw_type!r}")
    else:
        out["property_type"] = _TYPE_ALIASES[raw_type.lower()]

    raw_area = _cell(row, mapping, "area")
    try:
        area = Decimal(str(raw_area).replace(",", "")) if raw_area else None
        if area is None or area <= 0:
            errors.append("invalid area (must be > 0)")
        else:
            out["area"] = area
    except Exception:  # noqa: BLE001
        errors.append(f"invalid area {raw_area!r}")

    raw_price = _cell(row, mapping, "price")
    try:
        price = parse_money_egp(raw_price) if raw_price else None
        if price is None or price <= 0:
            errors.append("invalid price (must be > 0)")
        else:
            out["price"] = price
    except MoneyParseError as exc:
        errors.append(f"invalid price: {exc}")

    for fld in ("bedrooms", "bathrooms", "floor"):
        raw = _cell(row, mapping, fld)
        if raw in (None, ""):
            continue
        try:
            n = int(float(raw))
            if fld in ("bedrooms", "bathrooms") and n < 0:
                errors.append(f"invalid {fld} (negative)")
            else:
                out[fld] = n
        except ValueError:
            errors.append(f"invalid {fld} {raw!r}")

    raw_status = _cell(row, mapping, "status")
    if raw_status:
        st = _STATUS_ALIASES.get(raw_status.lower())
        if st is None:
            errors.append(f"unknown status {raw_status!r}")
        else:
            out["status"] = st
    else:
        out["status"] = UnitStatus.AVAILABLE

    raw_finish = _cell(row, mapping, "finishing")
    if raw_finish:
        fin = _FINISH_ALIASES.get(raw_finish.lower())
        if fin is None:
            errors.append(f"unknown finishing {raw_finish!r}")
        else:
            out["finishing"] = fin

    raw_date = _cell(row, mapping, "delivery_date")
    if raw_date:
        parsed = _parse_date(raw_date)
        if parsed is None:
            errors.append(f"invalid delivery_date {raw_date!r}")
        else:
            out["delivery_date"] = parsed

    if (v := _cell(row, mapping, "view")):
        out["view"] = v
    raw_maint = _cell(row, mapping, "maintenance_fee")
    if raw_maint:
        try:
            out["maintenance_fee"] = parse_money_egp(raw_maint)
        except MoneyParseError as exc:
            errors.append(f"invalid maintenance_fee: {exc}")
    if (ph := _cell(row, mapping, "phase")):
        out["phase_name"] = ph

    return out, errors


def _parse_date(value: str) -> _dt.date | None:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d", "%b %Y", "%B %Y", "%Y"):
        try:
            return _dt.datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    # quarter notation e.g. "Q3 2027"
    try:
        q, y = value.upper().replace("QUARTER", "Q").split()
        month = {"Q1": 3, "Q2": 6, "Q3": 9, "Q4": 12}[q]
        return _dt.date(int(y), month, 1)
    except (ValueError, KeyError):
        return None
