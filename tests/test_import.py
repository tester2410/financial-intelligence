from fastapi.testclient import TestClient


STATEMENT = """date,amount,merchant,description,external_id
2026-11-02,-15.40,POS DEBIT,NETFLIX.COM,txn-1
11/03/2026,"$64.10",Kroger,weekly,txn-2
2026-11-04,(8.75),Starbucks,,txn-3
"""


def _account(client: TestClient) -> int:
    return client.post("/api/accounts", json={"name": "Checking"}).json()["id"]


def _upload(client: TestClient, account_id: int, text: str):
    return client.post(
        f"/api/accounts/{account_id}/import",
        files={"file": ("statement.csv", text, "text/csv")},
    )


def test_import_inserts_and_categorizes(client: TestClient):
    account_id = _account(client)
    response = _upload(client, account_id, STATEMENT)
    assert response.status_code == 200
    assert response.json() == {"inserted": 3, "skipped": 0, "errors": []}

    listed = client.get("/api/transactions", params={"account_id": account_id}).json()
    by_merchant = {row["merchant"]: row for row in listed}
    assert by_merchant["POS DEBIT"]["category"] == "subscriptions"
    assert by_merchant["Kroger"]["category"] == "groceries"
    assert by_merchant["Starbucks"]["amount"] == "-8.75"
    assert by_merchant["Starbucks"]["category"] == "dining"


def test_reupload_skips_existing_external_ids(client: TestClient):
    account_id = _account(client)
    assert _upload(client, account_id, STATEMENT).json()["inserted"] == 3

    again = _upload(
        client,
        account_id,
        "date,amount,merchant,description,external_id\n"
        "2026-11-02,-15.40,POS DEBIT,NETFLIX.COM,txn-1\n"
        "2026-11-05,-22.00,Uber,ride,txn-4\n",
    )
    assert again.status_code == 200
    assert again.json()["inserted"] == 1
    assert again.json()["skipped"] == 1

    listed = client.get("/api/transactions", params={"account_id": account_id}).json()
    assert len(listed) == 4


def test_duplicate_inside_one_file_is_skipped(client: TestClient):
    account_id = _account(client)
    text = (
        "date,amount,merchant,external_id\n"
        "2026-11-02,-15.40,Netflix,txn-1\n"
        "2026-11-02,-15.40,Netflix,txn-1\n"
    )
    body = _upload(client, account_id, text).json()
    assert body["inserted"] == 1
    assert body["skipped"] == 1


def test_rows_without_external_id_are_both_stored(client: TestClient):
    account_id = _account(client)
    text = "date,amount,merchant\n2026-11-02,-4.00,Cafe\n2026-11-03,-5.00,Cafe\n"
    body = _upload(client, account_id, text).json()
    assert body == {"inserted": 2, "skipped": 0, "errors": []}


def test_bad_row_is_reported_and_good_rows_insert(client: TestClient):
    account_id = _account(client)
    text = "date,amount,merchant,external_id\nnot-a-date,-1.00,Uber,txn-x\n2026-11-02,-9.00,Lyft,txn-y\n"
    body = _upload(client, account_id, text).json()
    assert body["inserted"] == 1
    assert body["errors"] == [{"row": 2, "detail": "date 'not-a-date' is not YYYY-MM-DD or MM/DD/YYYY"}]


def test_missing_column_is_rejected(client: TestClient):
    account_id = _account(client)
    response = _upload(client, account_id, "merchant,amount\nUber,-1.00\n")
    assert response.status_code == 400
    assert "date" in response.json()["detail"]


def test_unknown_account_is_not_found(client: TestClient):
    response = _upload(client, 999, STATEMENT)
    assert response.status_code == 404
