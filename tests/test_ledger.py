from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.categorizer import categorize


@pytest.fixture()
def client():
    app = create_app("sqlite+pysqlite:///:memory:")
    with TestClient(app) as test_client:
        yield test_client


def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_list_account(client: TestClient):
    created = client.post(
        "/api/accounts",
        json={"name": "Everyday checking", "institution": "First Bank", "account_type": "checking"},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "Everyday checking"
    assert body["currency"] == "USD"

    listed = client.get("/api/accounts")
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()] == [body["id"]]


def test_transaction_is_categorized_from_merchant_text(client: TestClient):
    account_id = client.post("/api/accounts", json={"name": "Card"}).json()["id"]
    response = client.post(
        "/api/transactions",
        json={
            "account_id": account_id,
            "posted_at": "2026-11-02",
            "amount": "-15.40",
            "merchant": "POS DEBIT",
            "description": "NETFLIX.COM",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["category"] == "subscriptions"
    assert body["category_source"] == "rule"
    assert Decimal(body["amount"]) == Decimal("-15.40")


def test_unknown_merchant_falls_back_to_other(client: TestClient):
    account_id = client.post("/api/accounts", json={"name": "Card"}).json()["id"]
    response = client.post(
        "/api/transactions",
        json={
            "account_id": account_id,
            "posted_at": str(date(2026, 11, 3)),
            "amount": "-42.00",
            "merchant": "Corner Hardware",
        },
    )
    assert response.status_code == 201
    assert response.json()["category"] == "other"
    assert response.json()["category_source"] == "fallback"


def test_missing_account_is_not_found(client: TestClient):
    response = client.post(
        "/api/transactions",
        json={
            "account_id": 999,
            "posted_at": "2026-11-03",
            "amount": "-1.00",
            "merchant": "Uber",
        },
    )
    assert response.status_code == 404


def test_duplicate_external_id_conflicts(client: TestClient):
    account_id = client.post("/api/accounts", json={"name": "Card"}).json()["id"]
    payload = {
        "account_id": account_id,
        "posted_at": "2026-11-04",
        "amount": "-8.75",
        "merchant": "Starbucks",
        "external_id": "txn-100",
    }
    assert client.post("/api/transactions", json=payload).status_code == 201
    conflict = client.post("/api/transactions", json=payload)
    assert conflict.status_code == 409


def test_list_filters_by_category(client: TestClient):
    account_id = client.post("/api/accounts", json={"name": "Card"}).json()["id"]
    for merchant, amount in (("Uber", "-22.00"), ("Kroger", "-64.10"), ("Lyft", "-18.00")):
        client.post(
            "/api/transactions",
            json={
                "account_id": account_id,
                "posted_at": "2026-11-05",
                "amount": amount,
                "merchant": merchant,
            },
        )
    listed = client.get("/api/transactions", params={"category": "transport"})
    assert listed.status_code == 200
    merchants = {row["merchant"] for row in listed.json()}
    assert merchants == {"Uber", "Lyft"}


@pytest.mark.parametrize(
    ("merchant", "description", "category"),
    [
        ("Payroll ACME", "", "income"),
        ("Landlord LLC", "November rent", "housing"),
        ("Whole Foods Market", "", "groceries"),
        ("Shell Oil", "", "transport"),
        ("Venmo", "weekend", "transfer"),
    ],
)
def test_categorizer_rules(merchant: str, description: str, category: str):
    assert categorize(merchant, description).category == category
