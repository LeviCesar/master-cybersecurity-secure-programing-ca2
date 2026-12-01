from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from main import create_app


def test_transfer_to_same_account_is_rejected_without_changing_balance():
    client = TestClient(create_app())

    response = client.post(
        "/transfers",
        json={
            "source_account_id": "1001",
            "destination_account_id": "1001",
            "amount": "25.00",
        },
    )

    assert response.status_code == 400
    assert client.get("/accounts/1001/balance").json()["balance"] == "1000.00"


def test_concurrent_execution_cannot_apply_a_transfer_twice():
    client = TestClient(create_app())
    created = client.post(
        "/transfers",
        json={
            "source_account_id": "1001",
            "destination_account_id": "2002",
            "amount": "125.50",
        },
    )
    transfer_id = created.json()["transfer_id"]

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(
            executor.map(
                lambda _: client.post(f"/transfers/{transfer_id}/execute"),
                range(2),
            )
        )

    assert sorted(response.status_code for response in responses) == [200, 409]
    assert client.get("/accounts/1001/balance").json()["balance"] == "874.50"
    assert client.get("/accounts/2002/balance").json()["balance"] == "625.50"
