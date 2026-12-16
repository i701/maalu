import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class BankConnectionCreate(BaseModel):
    bank: Literal["bml"]
    device_id: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ] = Field(description="The Device-ID the refresh token was made with")
    refresh_token: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ] = Field(description="Used once to check it works; BML may replace it, so do not reuse it")


class BankAccountLink(BaseModel):
    number: str
    name: str
    currency: str
    kind: str = Field(description='"casa" (current or savings), "card" or "loan"')
    account_id: uuid.UUID | None = Field(description="The Maalu account with this number, if any")
    account_name: str | None
    can_fetch: bool = Field(
        description="Whether its history can be fetched (current and savings accounts for now)"
    )


class BankConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    bank: str
    status: Literal["ok", "reconnect"] = Field(
        description='"reconnect" once the bank refused the stored sign-in: connect again'
    )
    last_error: str | None
    last_fetched_at: dt.datetime | None
    created_at: dt.datetime
    accounts: list[BankAccountLink]


class BankFetch(BaseModel):
    account_id: uuid.UUID
    since: dt.date | None = Field(
        default=None,
        description="Leave out rows before this day. Without it the fetch goes back to the rows "
        "an earlier import already brought in",
    )
