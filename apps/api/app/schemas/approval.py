import uuid
from datetime import datetime
from typing import Literal

from pydantic import AliasPath, BaseModel, ConfigDict, Field

from app.enums import ApprovalStatus
from app.schemas.transaction import TransactionResponse


class ApprovalDetail(BaseModel):
    label: str
    value: str


class ApprovalCreates(BaseModel):
    """Something approving would also make, found by name and not there yet."""

    kind: Literal["category", "vendor", "tag"]
    name: str


class ApprovalResponse(BaseModel):
    """A change asked for with an API key. An API key gets this back (202) instead of the change:
    nothing happens until the user approves it in Maalu."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: ApprovalStatus
    title: str = Field(description='What it does, such as "Create transaction"')
    details: list[ApprovalDetail] = Field(
        description="What was sent, one line a field, with names in place of ids"
    )
    preview: TransactionResponse | None = Field(
        description="The transaction as approving would make or leave it, when the change "
        "touches exactly one",
    )
    creates: list[ApprovalCreates] = Field(
        description="What approving would also make along the way"
    )
    key_name: str = Field(
        validation_alias=AliasPath("key", "name"), description="The API key that asked"
    )
    method: str
    created_at: datetime
    decided_at: datetime | None


class ApprovalCount(BaseModel):
    count: int
