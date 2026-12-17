import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.enums import TransactionType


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
    read_ended_at: dt.datetime | None = Field(
        default=None,
        description="When the last read ended, well or not: a read started with `.../read` has "
        "ended once this changes (`last_fetched_at` changes only when it worked)",
    )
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


class BankLedgerSummary(BaseModel):
    """An account's bank, next to Maalu: what the bank says it holds, what Maalu says, and what
    of the bank's rows is not in Maalu yet."""

    bank: str
    number: str = Field(description="The bank account's number")
    linked: bool = Field(description="Its rows become transactions by themselves")
    read_at: dt.datetime | None = Field(description="When the bank was last read")
    bank_balance: Decimal | None = Field(
        description="What the bank said the account held at the last read (null: it gave none)"
    )
    maalu_balance: Decimal
    difference: Decimal | None = Field(
        description="`bank_balance` less `maalu_balance`: 0 when they match"
    )
    waiting: int = Field(description="Rows read and waiting for review: not in Maalu yet")
    waiting_amount: Decimal = Field(description="What the waiting rows move, signed (in is +)")
    left_out: int = Field(description="Rows left out on purpose")
    not_settled: int = Field(description="Rows from BML's today list that it has not settled yet")
    held: Decimal = Field(description="What the bank is holding (pending card payments)")


class BankLedgerRow(BaseModel):
    """One row the bank reported for an account, as the ledger keeps it."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    happened_on: dt.date
    happened_at: dt.time | None
    booked_on: dt.date | None
    type: TransactionType = Field(description="income (money in) or expense (money out)")
    amount: Decimal
    currency: str
    description: str
    bank_kind: str = Field(description='The bank\'s own kind of row ("Transfer Debit", ...)')
    balance_after: Decimal | None = Field(description="The bank's running balance after it")
    state: Literal["booked", "today"] = Field(
        description='"today": from the bank\'s today list, not settled yet'
    )
    status: Literal["new", "matched", "ignored"] = Field(
        description='"new": waiting for review; "matched": in Maalu (`transaction_id`); '
        '"ignored": left out on purpose'
    )
    transaction_id: uuid.UUID | None


class BmlSignInStart(BaseModel):
    url: str = Field(
        description="BML's own sign-in, to open in a browser signed in to BML Internet Banking"
    )
    link: str = Field(
        description="Sealed: send it back with the address BML ends on. Good for 15 minutes"
    )


class BmlSignInFinish(BaseModel):
    link: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    address: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ] = Field(
        description="The whole address BML's sign-in ended on "
        "(app.bankofmaldives.com.mv/oauth/mobile-callback?code=...), or just the code"
    )
    read_from: dt.date | None = Field(
        default=None, description="As in connecting: left out, everything the bank keeps"
    )
