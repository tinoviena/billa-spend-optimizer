import hashlib
import io
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel

from app.api.deps import current_principal
from app.core.config import Settings, get_settings
from app.core.security import Principal
from app.db.deps import get_repository
from app.db.repository import SqlAlchemyRepository
from app.domain.optimization import analyze_receipts
from app.services.parser.billa_parser import parse_receipt_text

router = APIRouter(prefix="/api/v1")


class AnalyzeRequest(BaseModel):
    period_start: date
    period_end: date
    receipt_ids: list[UUID] | None = None


@router.get("/auth/me")
async def auth_me(principal: Annotated[Principal, Depends(current_principal)]) -> dict[str, str | None]:
    return {"owner_id": principal.owner_id, "email": principal.email, "display_name": principal.display_name}


@router.post("/receipts/upload", status_code=status.HTTP_201_CREATED)
async def upload_receipt(
    file: Annotated[UploadFile, File()],
    principal: Annotated[Principal, Depends(current_principal)],
    settings: Settings = Depends(get_settings),
    repo: SqlAlchemyRepository = Depends(get_repository),
) -> object:
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=422, detail="Only application/pdf uploads are accepted")
    payload = await file.read(settings.max_upload_bytes + 1)
    if len(payload) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Upload exceeds configured size limit")
    if not payload.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="File is not a PDF")
    digest = hashlib.sha256(payload).hexdigest()
    if repo.find_by_hash(principal.owner_id, digest):
        raise HTTPException(status_code=409, detail="Receipt already exists")
    try:
        from pypdf import PdfReader
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(payload)).pages)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="PDF text extraction failed") from exc
    receipt = parse_receipt_text(text, principal.owner_id, file.filename or "receipt.pdf", digest)
    return repo.add_receipt(receipt)


@router.get("/receipts")
async def list_receipts(
    principal: Annotated[Principal, Depends(current_principal)],
    repo: SqlAlchemyRepository = Depends(get_repository),
    start: date | None = Query(default=None, alias="from"),
    end: date | None = Query(default=None, alias="to"),
) -> list[object]:
    return repo.list_receipts(principal.owner_id, start, end)


@router.get("/receipts/{receipt_id}")
async def get_receipt(
    receipt_id: UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    repo: SqlAlchemyRepository = Depends(get_repository),
) -> object:
    receipt = repo.get_receipt(principal.owner_id, receipt_id)
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt not found")
    return receipt


@router.delete("/receipts/{receipt_id}", status_code=204)
async def delete_receipt(
    receipt_id: UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    repo: SqlAlchemyRepository = Depends(get_repository),
) -> None:
    if not repo.delete_receipt(principal.owner_id, receipt_id):
        raise HTTPException(status_code=404, detail="Receipt not found")


@router.post("/optimizations/analyze")
async def analyze(
    request: AnalyzeRequest,
    principal: Annotated[Principal, Depends(current_principal)],
    repo: SqlAlchemyRepository = Depends(get_repository),
) -> object:
    receipts = repo.list_receipts(principal.owner_id)
    if request.receipt_ids is not None:
        receipts = [receipt for receipt in receipts if receipt.id in request.receipt_ids]
    return repo.add_report(analyze_receipts(principal.owner_id, receipts, request.period_start, request.period_end))


@router.get("/optimizations/{report_id}")
async def get_report(
    report_id: UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    repo: SqlAlchemyRepository = Depends(get_repository),
) -> object:
    report = repo.get_report(principal.owner_id, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Optimization report not found")
    return report
