"""Load a bank CSV into the ledger without inserting the same charge twice."""

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from io import StringIO

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Transaction
from app.services.categorizer import categorize

REQUIRED_COLUMNS = ("date", "amount", "merchant")
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y")


def import_csv(db: Session, account_id: int, text: str) -> dict:
    reader = csv.DictReader(StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise ValueError("CSV header is missing")

    fields = {(name or "").strip().casefold(): name for name in reader.fieldnames}
    missing = [column for column in REQUIRED_COLUMNS if column not in fields]
    if missing:
        raise ValueError("CSV is missing columns: " + ", ".join(missing))

    existing = set(
        db.scalars(
            select(Transaction.external_id).where(
                Transaction.account_id == account_id,
                Transaction.external_id.is_not(None),
            )
        )
    )

    inserted = 0
    skipped = 0
    errors: list[dict[str, int | str]] = []

    for index, row in enumerate(reader, start=2):
        if _blank(row):
            continue
        try:
            parsed = _parse_row(row, fields)
        except ValueError as exc:
            errors.append({"row": index, "detail": str(exc)})
            continue

        external_id = parsed["external_id"]
        if external_id and external_id in existing:
            skipped += 1
            continue

        match = categorize(parsed["merchant"], parsed["description"])
        db.add(
            Transaction(
                account_id=account_id,
                posted_at=parsed["posted_at"],
                amount=parsed["amount"],
                merchant=parsed["merchant"],
                description=parsed["description"],
                category=match.category,
                category_source=match.source,
                external_id=external_id,
            )
        )
        if external_id:
            existing.add(external_id)
        inserted += 1

    db.commit()
    return {"inserted": inserted, "skipped": skipped, "errors": errors}


def _blank(row: dict) -> bool:
    return all(not (value or "").strip() for value in row.values())


def _parse_row(row: dict, fields: dict[str, str]) -> dict:
    def cell(column: str) -> str:
        source = fields.get(column)
        if source is None:
            return ""
        return (row.get(source) or "").strip()

    merchant = cell("merchant")
    if not merchant:
        raise ValueError("merchant is required")
    if len(merchant) > 200:
        raise ValueError("merchant is longer than 200 characters")

    description = cell("description")
    if len(description) > 500:
        raise ValueError("description is longer than 500 characters")

    external_id = cell("external_id") or None
    if external_id and len(external_id) > 120:
        raise ValueError("external_id is longer than 120 characters")

    raw_date = cell("date")
    posted_at = None
    for fmt in DATE_FORMATS:
        try:
            posted_at = datetime.strptime(raw_date, fmt).date()
            break
        except ValueError:
            continue
    if posted_at is None:
        raise ValueError(f"date {raw_date!r} is not YYYY-MM-DD or MM/DD/YYYY")

    raw_amount = cell("amount").replace("$", "").replace(",", "")
    if raw_amount.startswith("(") and raw_amount.endswith(")"):
        raw_amount = "-" + raw_amount[1:-1]
    try:
        amount = Decimal(raw_amount).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValueError(f"amount {cell('amount')!r} is not a number")
    if amount.copy_abs() >= Decimal("10000000000"):
        raise ValueError("amount is out of range")

    return {
        "posted_at": posted_at,
        "amount": amount,
        "merchant": merchant,
        "description": description,
        "external_id": external_id,
    }
