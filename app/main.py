from fastapi import FastAPI

from app.api import accounts, health, imports, transactions
from app.db import create_engine_and_session, init_db


def create_app(database_url: str | None = None) -> FastAPI:
    engine, session_factory = create_engine_and_session(database_url)
    init_db(engine)

    app = FastAPI(
        title="Financial Intelligence",
        version="0.1.0",
        summary="Ledger API for accounts, transactions, and spending categories.",
    )
    app.state.session_factory = session_factory
    app.include_router(health.router)
    app.include_router(accounts.router, prefix="/api")
    app.include_router(imports.router, prefix="/api")
    app.include_router(transactions.router, prefix="/api")
    return app
