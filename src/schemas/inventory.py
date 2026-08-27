from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class RowAction(str, Enum):
    IMPORTED = "imported"
    UPDATED = "updated"
    SKIPPED = "skipped"
    INVALID = "invalid"
    DUPLICATED = "duplicated"


class ImportRowResult(BaseModel):
    row_number: int  # 1-based, matching the spreadsheet (header = row 1)
    unit_number: str | None
    action: RowAction
    errors: list[str] = []
    normalized: dict | None = None


class ImportReport(BaseModel):
    project_id: int
    committed: bool
    total: int
    imported: int = 0
    updated: int = 0
    skipped: int = 0
    invalid: int = 0
    duplicated: int = 0
    unmapped_columns: list[str] = []
    rows: list[ImportRowResult] = []

    def tally(self) -> None:
        self.imported = sum(r.action == RowAction.IMPORTED for r in self.rows)
        self.updated = sum(r.action == RowAction.UPDATED for r in self.rows)
        self.skipped = sum(r.action == RowAction.SKIPPED for r in self.rows)
        self.invalid = sum(r.action == RowAction.INVALID for r in self.rows)
        self.duplicated = sum(r.action == RowAction.DUPLICATED for r in self.rows)
        self.total = len(self.rows)
