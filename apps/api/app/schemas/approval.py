import uuid
from datetime import datetime

from pydantic import AliasPath, BaseModel, ConfigDict, Field

from app.enums import ApprovalStatus


class ApprovalDetail(BaseModel):
    label: str
    value: str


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
    key_name: str = Field(
        validation_alias=AliasPath("key", "name"), description="The API key that asked"
    )
    method: str
    created_at: datetime
    decided_at: datetime | None


class ApprovalCount(BaseModel):
    count: int
