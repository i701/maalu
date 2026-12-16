import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class BankConnectionCreate(BaseModel):
    bank: Literal["bml"]
    device_id: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ] = Field(description="The Device-ID the refresh token was made with")
    refresh_token: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ] = Field(description="Used once to check it works; BML may replace it, so do not reuse it")
    read_from: dt.date | None = Field(
        default=None,
        description="The ledger reads the bank back to this day; left out, everything the bank "
        "keeps (BML: about a year)",
    )


class BankConnectionUpdate(BaseModel):
    read_from: dt.date | None = Field(
        description="Read the bank back to this day, or null for everything it keeps; an earlier "
        "day is read on the next read"
    )


class BankAccountLink(BaseModel):
    number: str
    name: str
    currency: str
    kind: str = Field(description='"casa" (current or savings), "card" or "loan"')
    account_id: uuid.UUID | None = Field(
        description="The Maalu account linked to it, or else the one with its number, if any"
    )
    account_name: str | None
    linked: bool = Field(
        description="Linked to `account_id`: its rows become transactions by themselves after "
        "each read"
    )
    linked_since: dt.date | None = Field(
        description="When linked: the day its rows import from; null: everything the bank has"
    )
    can_fetch: bool = Field(
        description="Whether its history is read (current and savings accounts for now)"
    )
    waiting: int = Field(description="Rows read from the bank and waiting for review")
    held: Decimal = Field(description="What the bank is holding now (pending card payments)")


class BankConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    bank: str
    status: Literal["ok", "reconnect"] = Field(
        description='"reconnect" once the bank refused the stored sign-in: connect again'
    )
    last_error: str | None
    last_fetched_at: dt.datetime | None = Field(description="When the bank was last read")
    read_from: dt.date | None = Field(
        description="How far back the ledger reads the bank; null: everything it keeps"
    )
    created_at: dt.datetime
    accounts: list[BankAccountLink]


class BankFetch(BaseModel):
    account_id: uuid.UUID
    since: dt.date | None = Field(
        default=None, description="Leave out waiting rows from before this day"
    )


class BankRowResponse(BaseModel):
    """What the bank sent for one row, kept in the ledger: the transaction's "From the bank"."""

    model_config = ConfigDict(from_attributes=True)

    bank: str
    raw: dict[str, Any] = Field(
        description="The bank's fields as it sent them, in its order (BML: description, "
        "reference, narrative1-4, bookingDate, valueDate, signed amount, running balance...)"
    )


class BankLink(BaseModel):
    number: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
    ] = Field(description="The bank account's number, as the connection lists it")
    account_id: uuid.UUID | None = Field(
        default=None,
        description="The Maalu account to link it to (same currency). Null: the one with its "
        "number, or a new one made from what the bank says (bank, number, currency)",
    )
    since: dt.date | None = Field(
        default=None,
        description="From this day its rows import by themselves, earlier ones wait for review. "
        "Null: everything the bank has",
    )


class BankUnlink(BaseModel):
    number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
