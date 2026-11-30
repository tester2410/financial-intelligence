from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.transactions import _account_or_404
from app.deps import get_db
from app.schemas import ImportResult
from app.services.importer import import_csv

router = APIRouter(prefix="/accounts", tags=["imports"])


@router.post("/{account_id}/import", response_model=ImportResult)
async def import_transactions(
    account_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    _account_or_404(db, account_id)
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="CSV file is empty")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8")
    try:
        return import_csv(db, account_id, text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
