"""Spreadsheet-export safety (security spec §82–83).

A CSV is data until Excel, LibreOffice or Google Sheets opens it — at which
point a cell beginning ``=``, ``+``, ``-``, ``@``, tab or carriage return is a
*formula*. Export a lead whose "name" is ``=cmd|'/c calc'!A0`` and the developer
who opens the file in Excel runs it. The attack needs no vulnerability in this
codebase at all; it borrows the spreadsheet's.

The fix is to make such a cell unambiguously text. Two options exist:

* prefix with an apostrophe — Excel-specific, and the apostrophe shows up in
  other tools;
* wrap in quotes and prefix with a tab.

We use the apostrophe, because these exports are opened in Excel and Sheets in
practice and it is the form both recognise.

Nothing exports today. This module exists so that when an export lands it has
somewhere obvious to call, rather than the escaping being rediscovered — the
spec's §82 requirements (authorize, scope, rate limit, audit, never cross
tenant) belong on the route, and :func:`escape_cell` belongs on every value.
"""
from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Mapping
from typing import Any

# Leading characters a spreadsheet treats as the start of a formula.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def escape_cell(value: Any) -> str:
    """Render one value as text that no spreadsheet will evaluate."""
    if value is None:
        return ""
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text


def write_csv(
    rows: Iterable[Mapping[str, Any]], *, columns: list[str], include_header: bool = True
) -> str:
    """Serialise ``rows`` to a CSV string with every cell escaped.

    ``columns`` is explicit so an export can never widen to whatever keys happen
    to be on the row — the same reason response schemas are explicit (§66).
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    if include_header:
        writer.writerow([escape_cell(c) for c in columns])
    for row in rows:
        writer.writerow([escape_cell(row.get(c)) for c in columns])
    return buffer.getvalue()
