"""Excel/CSV unit import (spec §11, §12).

``run(dry_run=True)`` → preview only, nothing written.
``run(dry_run=False)`` → apply valid rows in one transaction, then commit.
Either way an :class:`ImportReport` accounts for every input row.
"""
from __future__ import annotations

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import VerificationSource
from core.money import egp_to_piastres
from ingestion.excel_csv.units import (
    SheetParseError,
    map_headers,
    normalise_row,
    read_table,
)
from schemas.inventory import ImportReport, ImportRowResult, RowAction
from schemas.unit import UnitCreate, UnitUpdate
from services.inventory.service import InventoryError, InventoryService


class InventoryImporter:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.svc = InventoryService(session)

    async def run(
        self,
        developer_id: int,
        project_id: int,
        content: bytes,
        filename: str,
        *,
        dry_run: bool = True,
    ) -> ImportReport:
        """Import under a wall-clock budget (security spec §69–70).

        Parsing and row validation are CPU-bound work driven entirely by an
        uploaded file, so the whole run is bounded rather than trusted to
        finish. Ownership of the project is asserted first — the import path is
        as much a tenant boundary as any other developer route (§13).
        """
        await self.svc._owned_project(developer_id, project_id)
        return await asyncio.wait_for(
            self._run(developer_id, project_id, content, filename, dry_run=dry_run),
            timeout=get_settings().IMPORT_TIMEOUT_SECONDS,
        )

    async def _run(
        self,
        developer_id: int,
        project_id: int,
        content: bytes,
        filename: str,
        *,
        dry_run: bool = True,
    ) -> ImportReport:
        try:
            df = read_table(content, filename)
        except SheetParseError as exc:
            raise InventoryError(str(exc), status_code=422) from exc

        mapping, unmapped = map_headers(list(df.columns))
        if "unit_number" not in mapping:
            raise InventoryError(
                "sheet has no recognisable 'unit number' column", status_code=422
            )

        report = ImportReport(
            project_id=project_id, committed=False, total=len(df), unmapped_columns=unmapped
        )

        existing = await self.svc.units.existing_numbers(
            project_id, [str(v).strip() for v in df[mapping["unit_number"]].tolist() if str(v).strip()]
        )
        seen_in_file: set[str] = set()
        to_create: list[tuple[int, dict]] = []
        to_update: list[tuple[int, str, dict]] = []

        for i, (_, raw) in enumerate(df.iterrows()):
            row_no = i + 2  # header is row 1
            norm, errors = normalise_row(raw, mapping)
            unit_number = norm.get("unit_number")

            if errors:
                report.rows.append(
                    ImportRowResult(row_number=row_no, unit_number=unit_number,
                                    action=RowAction.INVALID, errors=errors, normalized=None)
                )
                continue
            if unit_number in seen_in_file:
                report.rows.append(
                    ImportRowResult(row_number=row_no, unit_number=unit_number,
                                    action=RowAction.DUPLICATED,
                                    errors=[f"unit {unit_number!r} appears more than once in the file"])
                )
                continue
            seen_in_file.add(unit_number)

            preview = _preview_dict(norm)
            if unit_number in existing:
                report.rows.append(
                    ImportRowResult(row_number=row_no, unit_number=unit_number,
                                    action=RowAction.UPDATED, normalized=preview)
                )
                to_update.append((row_no, unit_number, norm))
            else:
                report.rows.append(
                    ImportRowResult(row_number=row_no, unit_number=unit_number,
                                    action=RowAction.IMPORTED, normalized=preview)
                )
                to_create.append((row_no, norm))

        report.tally()

        if dry_run:
            return report

        # ── commit phase: all valid rows in ONE transaction ──
        try:
            for _row_no, norm in to_create:
                payload = {k: v for k, v in norm.items() if k != "phase_name"}
                await self.svc.create_unit(
                    developer_id, project_id, UnitCreate(**payload),
                    source=VerificationSource.EXCEL_UPLOAD, commit=False,
                )
            for _row_no, unit_number, norm in to_update:
                existing_unit = await self.svc.units.by_number(project_id, unit_number)
                patch = {k: v for k, v in norm.items() if k not in ("unit_number", "phase_name")}
                await self.svc.update_unit(
                    developer_id, project_id, existing_unit.id,
                    UnitUpdate(**patch), source=VerificationSource.EXCEL_UPLOAD, commit=False,
                )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        report.committed = True
        return report


def _preview_dict(norm: dict) -> dict:
    out = dict(norm)
    for money_field in ("price", "maintenance_fee"):
        if money_field in out and out[money_field] is not None:
            out[f"{money_field}_piastres"] = egp_to_piastres(out[money_field])
            out[money_field] = str(out[money_field])
    for k, v in list(out.items()):
        if hasattr(v, "value"):  # enums
            out[k] = v.value
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
    return out
