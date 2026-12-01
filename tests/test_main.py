from fastapi.testclient import TestClient

from main import create_app


def test_balance_and_owner_lookup():
    client = TestClient(create_app())

    balance = client.get("/accounts/1001/balance")
    owner = client.get("/accounts/1001/owner")

    assert balance.status_code == 200
    assert balance.json() == {"account_id": "1001", "balance": "1000.00"}
    assert owner.status_code == 200
    assert owner.json() == {"account_id": "1001", "owner": "Ana Silva"}
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    assert schemas["BalanceResponse"]["properties"]["balance"]["type"] == "string"
    assert schemas["Transfer"]["properties"]["amount"]["type"] == "string"


def test_transfer_is_created_then_executed_once():
    client = TestClient(create_app())
    created = client.post(
        "/transfers",
        json={
            "source_account_id": "1001",
            "destination_account_id": "2002",
            "amount": "125.50",
        },
    )

    assert created.status_code == 201
    transfer = created.json()
    assert transfer["status"] == "pending"
    assert transfer["amount"] == "125.50"

    executed = client.post(f"/transfers/{transfer['transfer_id']}/execute")
    assert executed.status_code == 200
    assert executed.json()["status"] == "completed"
    assert client.get("/accounts/1001/balance").json()["balance"] == "874.50"
    assert client.get("/accounts/2002/balance").json()["balance"] == "625.50"
    assert (
        client.post(f"/transfers/{transfer['transfer_id']}/execute").status_code
        == 409
    )


def test_transfer_rejects_insufficient_funds_without_changing_balances():
    client = TestClient(create_app())
    created = client.post(
        "/transfers",
        json={
            "source_account_id": "2002",
            "destination_account_id": "1001",
            "amount": "600.00",
        },
    )

    assert created.status_code == 201
    transfer_id = created.json()["transfer_id"]
    executed = client.post(f"/transfers/{transfer_id}/execute")

    assert executed.status_code == 400
    assert client.get("/accounts/2002/balance").json()["balance"] == "500.00"
    assert client.get("/accounts/1001/balance").json()["balance"] == "1000.00"
