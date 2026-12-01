from decimal import Decimal
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field, field_serializer


class TransferRequest(BaseModel):
    source_account_id: str
    destination_account_id: str
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class BalanceResponse(BaseModel):
    account_id: str
    balance: Decimal

    @field_serializer("balance", return_type=str)
    def serialize_balance(self, balance: Decimal) -> str:
        return f"{balance:.2f}"


class Transfer(BaseModel):
    transfer_id: str
    source_account_id: str
    destination_account_id: str
    amount: Decimal
    status: Literal["pending", "completed"]

    @field_serializer("amount", return_type=str)
    def serialize_amount(self, amount: Decimal) -> str:
        return f"{amount:.2f}"


def create_app() -> FastAPI:
    accounts = {
        "1001": {"owner": "Ana Silva", "balance": Decimal("1000.00")},
        "2002": {"owner": "Bruno Costa", "balance": Decimal("500.00")},
    }
    transfers: dict[str, Transfer] = {}
    state_lock = Lock()

    app = FastAPI(title="Banking API", version="1.0.0")

    @app.get("/accounts/{account_id}/balance")
    def get_balance(account_id: str) -> BalanceResponse:
        with state_lock:
            account = accounts.get(account_id)
            if account is None:
                raise HTTPException(status_code=404, detail="Account not found")
            return BalanceResponse(
                account_id=account_id, balance=account["balance"]
            )

    @app.get("/accounts/{account_id}/owner")
    def get_owner(account_id: str) -> dict[str, str]:
        with state_lock:
            account = accounts.get(account_id)
            if account is None:
                raise HTTPException(status_code=404, detail="Account not found")
            return {"account_id": account_id, "owner": account["owner"]}

    @app.post(
        "/transfers",
        response_model=Transfer,
        status_code=status.HTTP_201_CREATED,
    )
    def create_transfer(request: TransferRequest) -> Transfer:
        with state_lock:
            if request.source_account_id not in accounts:
                raise HTTPException(status_code=404, detail="Source account not found")
            if request.destination_account_id not in accounts:
                raise HTTPException(
                    status_code=404, detail="Destination account not found"
                )
            if request.source_account_id == request.destination_account_id:
                raise HTTPException(
                    status_code=400,
                    detail="Source and destination accounts must be different",
                )

            transfer = Transfer(
                transfer_id=str(uuid4()),
                source_account_id=request.source_account_id,
                destination_account_id=request.destination_account_id,
                amount=request.amount,
                status="pending",
            )
            transfers[transfer.transfer_id] = transfer
            return transfer

    @app.post("/transfers/{transfer_id}/execute", response_model=Transfer)
    def execute_transfer(transfer_id: str) -> Transfer:
        with state_lock:
            transfer = transfers.get(transfer_id)
            if transfer is None:
                raise HTTPException(status_code=404, detail="Transfer not found")
            if transfer.status == "completed":
                raise HTTPException(
                    status_code=409, detail="Transfer has already been completed"
                )

            source = accounts[transfer.source_account_id]
            destination = accounts[transfer.destination_account_id]
            if source["balance"] < transfer.amount:
                raise HTTPException(status_code=400, detail="Insufficient funds")

            source["balance"] -= transfer.amount
            destination["balance"] += transfer.amount
            completed = transfer.model_copy(update={"status": "completed"})
            transfers[transfer_id] = completed
            return completed

    return app


app = create_app()
