# Financial Intelligence

API for a personal ledger. It stores accounts and transactions in Postgres and tags each transaction with a spending category.

This is the first slice of the platform: ingestion and categorization. Spending analytics, insight generation, and the React dashboard come next, on top of the same ledger.

## Stack

- Python, FastAPI, SQLAlchemy
- PostgreSQL
- Docker Compose for local Postgres and the API

Amounts are signed decimals. A card purchase is negative. A paycheck is positive. Categories come from keyword rules today (`category_source = "rule"`). Anything unrecognized is `other` with source `fallback`, so later jobs can replace those labels without guessing.

## Run the API

```bash
docker compose up --build
```

The API listens on `http://localhost:8000`. Interactive docs are at `http://localhost:8000/docs`.

Create an account, then post a transaction:

```bash
curl -s -X POST http://localhost:8000/api/accounts \
  -H 'content-type: application/json' \
  -d '{"name":"Everyday checking","institution":"First Bank","account_type":"checking"}'

curl -s -X POST http://localhost:8000/api/transactions \
  -H 'content-type: application/json' \
  -d '{"account_id":1,"posted_at":"2026-11-02","amount":"-15.40","merchant":"POS DEBIT","description":"NETFLIX.COM"}'
```

The second call returns `category: "subscriptions"`.

Upload a statement for that account. Columns are `date`, `amount`, `merchant`, `description`, and `external_id`. A row whose `external_id` is already stored for the account is skipped. New rows are categorized the same way as a single transaction.

```bash
curl -s -X POST http://localhost:8000/api/accounts/1/import \
  -F 'file=@statement.csv'
```

`date` may be `YYYY-MM-DD` or `MM/DD/YYYY`. Amounts may include `$`, commas, or accounting parentheses. The response counts `inserted` and `skipped` rows, and lists any row that could not be read.

## Tests

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest
```

Tests use an in-memory SQLite database and do not need Docker.

## Configuration

Copy `.env.example` to `.env` to point the API at a different database. `DATABASE_URL` is the only setting. The Compose file sets it for the `api` service.
