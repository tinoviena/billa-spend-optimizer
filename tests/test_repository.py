from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from app.db.repository import SqlAlchemyRepository
from app.domain.models import OptimizationReport, Receipt, ReceiptLineItem


def make_receipt(owner_id: str = "owner-a") -> Receipt:
    receipt_id = uuid4()
    return Receipt(
        id=receipt_id,
        owner_id=owner_id,
        source_filename="receipt.pdf",
        file_sha256=f"hash-{owner_id}",
        receipt_date=date(2026, 11, 1),
        total_amount=Decimal("3.00"),
        created_at=datetime.now(timezone.utc),
        line_items=[ReceiptLineItem(
            receipt_id=receipt_id,
            line_index=0,
            raw_label="Brand item",
            quantity=Decimal("1"),
            line_total=Decimal("3.00"),
        )],
    )


def test_receipt_and_line_items_survive_new_repository(tmp_path) -> None:
    database_url = f"sqlite:///{tmp_path / 'receipts.db'}"
    receipt = make_receipt()
    SqlAlchemyRepository(database_url).add_receipt(receipt)

    reopened = SqlAlchemyRepository(database_url, create_schema=False)
    loaded = reopened.get_receipt("owner-a", receipt.id)

    assert loaded is not None
    assert loaded.total_amount == Decimal("3.00")
    assert loaded.line_items[0].raw_label == "Brand item"


def test_receipts_are_owner_scoped_and_deleted_with_line_items() -> None:
    repository = SqlAlchemyRepository("sqlite:///:memory:")
    receipt = make_receipt()
    repository.add_receipt(receipt)

    assert repository.get_receipt("other-owner", receipt.id) is None
    assert repository.delete_receipt("other-owner", receipt.id) is False
    assert repository.delete_receipt("owner-a", receipt.id) is True
    assert repository.get_receipt("owner-a", receipt.id) is None


def test_optimization_reports_are_persisted_and_owner_scoped() -> None:
    repository = SqlAlchemyRepository("sqlite:///:memory:")
    report = OptimizationReport(
        owner_id="owner-a",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        total_spend=Decimal("10.00"),
        eligible_spend_20pct=Decimal("8.00"),
        actual_20pct_savings=Decimal("1.60"),
        estimated_missed_savings=Decimal("0.40"),
        clever_vs_brand_recommendations=[{"estimated_saving": Decimal("0.40")}],
    )
    repository.add_report(report)

    loaded = repository.get_report("owner-a", report.id)
    assert loaded is not None
    assert loaded.estimated_missed_savings == Decimal("0.40")
    assert loaded.clever_vs_brand_recommendations[0]["estimated_saving"] == Decimal("0.40")
    assert repository.get_report("other-owner", report.id) is None
