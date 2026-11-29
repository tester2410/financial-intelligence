from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import Account, Transaction
from app.schemas import TransactionCreate, TransactionRead
from app.services.categorizer import categorize

router = APIRouter(prefix="/transactions", tags=["transactions"])


def _account_or_404(db: Session, account_id: int) -> Account:
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.post("", response_model=TransactionRead, status_code=201)
def create_transaction(payload: TransactionCreate, db: Session = Depends(get_db)) -> Transaction:
    _account_or_404(db, payload.account_id)
    match = categorize(payload.merchant, payload.description)
    external_id = payload.external_id.strip() if payload.external_id else None
    transaction = Transaction(
        account_id=payload.account_id,
        posted_at=payload.posted_at,
        amount=payload.amount,
        merchant=payload.merchant.strip(),
        description=payload.description.strip(),
        category=match.category,
        category_source=match.source,
        external_id=external_id or None,
    )
    db.add(transaction)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A transaction with this external_id already exists")
    db.refresh(transaction)
    return transaction


@router.get("", response_model=list[TransactionRead])
def list_transactions(
    account_id: int | None = None,
    category: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[Transaction]:
    stmt = select(Transaction)
    if account_id is not None:
        stmt = stmt.where(Transaction.account_id == account_id)
    if category is not None:
        stmt = stmt.where(Transaction.category == category)
    stmt = stmt.order_by(Transaction.posted_at.desc(), Transaction.id.desc()).limit(limit)
    return list(db.scalars(stmt))
