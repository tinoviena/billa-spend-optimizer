from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import joinedload, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base, OptimizationReportRow, ReceiptLineItemRow, ReceiptRow
from app.domain.models import OptimizationReport, Receipt, ReceiptLineItem, VatBreakdown


def _database_url(url: str) -> str:
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    return url


def _json_value(value: object) -> object:
    if isinstance(value, Decimal):
        return {"__decimal__": str(value)}
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    return value


def _restore_json_value(value: object) -> object:
    if isinstance(value, dict):
        if set(value) == {"__decimal__"}:
            return Decimal(str(value["__decimal__"]))
        return {key: _restore_json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_restore_json_value(item) for item in value]
    return value


class SqlAlchemyRepository:
    def __init__(self, database_url: str, *, create_schema: bool = True) -> None:
        normalized_url = _database_url(database_url)
        kwargs: dict[str, Any] = {}
        if normalized_url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
            if normalized_url == "sqlite:///:memory:":
                kwargs["poolclass"] = StaticPool
        self.engine: Engine = create_engine(normalized_url, **kwargs)
        self.session_factory = sessionmaker(self.engine, expire_on_commit=False)
        if create_schema:
            Base.metadata.create_all(self.engine)

    def add_receipt(self, receipt: Receipt) -> Receipt:
        with self.session_factory.begin() as session:
            row = ReceiptRow(
                id=str(receipt.id),
                owner_id=receipt.owner_id,
                source_filename=receipt.source_filename,
                file_sha256=receipt.file_sha256,
                store_chain=receipt.store_chain,
                receipt_date=receipt.receipt_date,
                total_amount=receipt.total_amount,
                currency=receipt.currency,
                oes_earned=receipt.oes_earned,
                oes_redeemed=receipt.oes_redeemed,
                rabattsammler_pct=receipt.rabattsammler_pct,
                raw_text=receipt.raw_text,
                receipt_level_discounts=[str(value) for value in receipt.receipt_level_discounts],
                vat_breakdown=[
                    {key: str(value) for key, value in entry.model_dump().items()}
                    for entry in receipt.vat_breakdown
                ],
                parse_status=receipt.parse_status,
                warnings=receipt.warnings,
                created_at=receipt.created_at,
            )
            row.line_items = [
                ReceiptLineItemRow(
                    id=str(item.id),
                    line_index=item.line_index,
                    raw_label=item.raw_label,
                    normalized_name=item.normalized_name,
                    brand=item.brand,
                    is_clever=item.is_clever,
                    is_immer_clever_price=item.is_immer_clever_price,
                    is_promo_or_sticker=item.is_promo_or_sticker,
                    is_discount_excluded=item.is_discount_excluded,
                    is_deposit=item.is_deposit,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    line_total=item.line_total,
                    discount_applied=item.discount_applied,
                    category=item.category,
                    tax_code=item.tax_code,
                )
                for item in receipt.line_items
            ]
            session.add(row)
        return receipt

    def find_by_hash(self, owner_id: str, file_sha256: str) -> Receipt | None:
        with self.session_factory() as session:
            row = session.scalar(
                select(ReceiptRow)
                .options(joinedload(ReceiptRow.line_items))
                .where(ReceiptRow.owner_id == owner_id, ReceiptRow.file_sha256 == file_sha256)
            )
            return self._to_receipt(row) if row else None

    def list_receipts(
        self,
        owner_id: str,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Receipt]:
        with self.session_factory() as session:
            statement = (
                select(ReceiptRow)
                .options(joinedload(ReceiptRow.line_items))
                .where(ReceiptRow.owner_id == owner_id)
                .order_by(ReceiptRow.receipt_date, ReceiptRow.created_at)
            )
            if start is not None:
                statement = statement.where(ReceiptRow.receipt_date >= start)
            if end is not None:
                statement = statement.where(ReceiptRow.receipt_date <= end)
            return [self._to_receipt(row) for row in session.scalars(statement).unique().all()]

    def get_receipt(self, owner_id: str, receipt_id: UUID) -> Receipt | None:
        with self.session_factory() as session:
            row = session.scalar(
                select(ReceiptRow)
                .options(joinedload(ReceiptRow.line_items))
                .where(ReceiptRow.owner_id == owner_id, ReceiptRow.id == str(receipt_id))
            )
            return self._to_receipt(row) if row else None

    def delete_receipt(self, owner_id: str, receipt_id: UUID) -> bool:
        with self.session_factory.begin() as session:
            row = session.scalar(
                select(ReceiptRow).where(ReceiptRow.owner_id == owner_id, ReceiptRow.id == str(receipt_id))
            )
            if row is None:
                return False
            session.delete(row)
            return True

    def add_report(self, report: OptimizationReport) -> OptimizationReport:
        with self.session_factory.begin() as session:
            session.add(OptimizationReportRow(
                id=str(report.id),
                owner_id=report.owner_id,
                period_start=report.period_start,
                period_end=report.period_end,
                total_spend=report.total_spend,
                eligible_spend_20pct=report.eligible_spend_20pct,
                actual_20pct_savings=report.actual_20pct_savings,
                estimated_missed_savings=report.estimated_missed_savings,
                clever_vs_brand_recommendations=_json_value(report.clever_vs_brand_recommendations),
                oes_progress=_json_value(report.oes_progress),
                notes=report.notes,
                created_at=report.created_at,
            ))
        return report

    def get_report(self, owner_id: str, report_id: UUID) -> OptimizationReport | None:
        with self.session_factory() as session:
            row = session.scalar(
                select(OptimizationReportRow).where(
                    OptimizationReportRow.owner_id == owner_id,
                    OptimizationReportRow.id == str(report_id),
                )
            )
            if row is None:
                return None
            return OptimizationReport.model_validate({
                "id": UUID(row.id),
                "owner_id": row.owner_id,
                "period_start": row.period_start,
                "period_end": row.period_end,
                "total_spend": row.total_spend,
                "eligible_spend_20pct": row.eligible_spend_20pct,
                "actual_20pct_savings": row.actual_20pct_savings,
                "estimated_missed_savings": row.estimated_missed_savings,
                "clever_vs_brand_recommendations": _restore_json_value(
                    row.clever_vs_brand_recommendations or []
                ),
                "oes_progress": _restore_json_value(row.oes_progress or {}),
                "notes": row.notes or [],
                "created_at": row.created_at,
            })

    @staticmethod
    def _to_receipt(row: ReceiptRow) -> Receipt:
        return Receipt.model_validate({
            "id": UUID(row.id),
            "owner_id": row.owner_id,
            "source_filename": row.source_filename,
            "file_sha256": row.file_sha256,
            "store_chain": row.store_chain,
            "receipt_date": row.receipt_date,
            "total_amount": row.total_amount,
            "currency": row.currency,
            "oes_earned": row.oes_earned,
            "oes_redeemed": row.oes_redeemed,
            "rabattsammler_pct": row.rabattsammler_pct,
            "raw_text": row.raw_text,
            "receipt_level_discounts": row.receipt_level_discounts or [],
            "vat_breakdown": [VatBreakdown.model_validate(value) for value in (row.vat_breakdown or [])],
            "parse_status": row.parse_status,
            "warnings": row.warnings or [],
            "line_items": [
                ReceiptLineItem.model_validate({
                    "id": UUID(item.id),
                    "receipt_id": UUID(item.receipt_id),
                    "line_index": item.line_index,
                    "raw_label": item.raw_label,
                    "normalized_name": item.normalized_name,
                    "brand": item.brand,
                    "is_clever": item.is_clever,
                    "is_immer_clever_price": item.is_immer_clever_price,
                    "is_promo_or_sticker": item.is_promo_or_sticker,
                    "is_discount_excluded": item.is_discount_excluded,
                    "is_deposit": item.is_deposit,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "line_total": item.line_total,
                    "discount_applied": item.discount_applied,
                    "category": item.category,
                    "tax_code": item.tax_code,
                })
                for item in row.line_items
            ],
            "created_at": row.created_at,
        })
