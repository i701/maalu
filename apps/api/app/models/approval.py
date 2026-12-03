import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, LargeBinary, String, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.enums import ApprovalStatus
from app.models.api_key import ApiKey
from app.models.base import Base


class Approval(Base):
    """A change asked for with an API key, held until a person approves it. An API key never
    changes anything by itself: its request is tried, undone and kept here as it was sent (method,
    path, body), and approving it sends it again as the person who approves. Deleting the key drops
    what it asked for."""

    __tablename__ = "approvals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    api_key_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("api_keys.id", ondelete="CASCADE"), index=True
    )
    method: Mapped[str] = mapped_column(String(10))
    # the full path with its query string, as the key sent it ("/api/v1/transactions?x=1")
    path: Mapped[str] = mapped_column(String(2000))
    content_type: Mapped[str | None] = mapped_column(String(200), default=None)
    body: Mapped[bytes | None] = mapped_column(LargeBinary, default=None)
    # what it does, for the person deciding: worked out when it was asked for, with names, not ids
    title: Mapped[str] = mapped_column(String(200))
    details: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)
    # the transaction as approving would leave it (`TransactionResponse`), when one is touched,
    # and what it would make along the way ({kind, name}): both read before the change is undone
    preview: Mapped[dict | None] = mapped_column(JSON, default=None)
    creates: Mapped[list[dict[str, str]]] = mapped_column(
        JSON, default=list, server_default=text("'[]'")
    )
    status: Mapped[ApprovalStatus] = mapped_column(
        Enum(
            ApprovalStatus,
            native_enum=False,
            length=32,
            create_constraint=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=ApprovalStatus.PENDING,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    key: Mapped[ApiKey] = relationship(lazy="joined")
