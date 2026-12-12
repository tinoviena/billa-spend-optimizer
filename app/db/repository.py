from datetime import date
from uuid import UUID

from app.domain.models import OptimizationReport, Receipt


class InMemoryRepository:
    def __init__(self) -> None:
        self.receipts: dict[UUID, Receipt] = {}
        self.reports: dict[UUID, OptimizationReport] = {}

    def add_receipt(self, receipt: Receipt) -> Receipt:
        self.receipts[receipt.id] = receipt
        return receipt

    def find_by_hash(self, owner_id: str, file_sha256: str) -> Receipt | None:
        return next(
            (receipt for receipt in self.receipts.values()
             if receipt.owner_id == owner_id and receipt.file_sha256 == file_sha256),
            None,
        )

    def list_receipts(
        self,
        owner_id: str,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Receipt]:
        return [
            receipt for receipt in self.receipts.values()
            if receipt.owner_id == owner_id
            and (start is None or receipt.receipt_date is None or receipt.receipt_date >= start)
            and (end is None or receipt.receipt_date is None or receipt.receipt_date <= end)
        ]

    def get_receipt(self, owner_id: str, receipt_id: UUID) -> Receipt | None:
        receipt = self.receipts.get(receipt_id)
        return receipt if receipt and receipt.owner_id == owner_id else None

    def delete_receipt(self, owner_id: str, receipt_id: UUID) -> bool:
        if self.get_receipt(owner_id, receipt_id) is None:
            return False
        del self.receipts[receipt_id]
        return True

    def add_report(self, report: OptimizationReport) -> OptimizationReport:
        self.reports[report.id] = report
        return report

    def get_report(self, owner_id: str, report_id: UUID) -> OptimizationReport | None:
        report = self.reports.get(report_id)
        return report if report and report.owner_id == owner_id else None
