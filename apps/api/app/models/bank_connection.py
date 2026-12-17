import uuid
from datetime import UTC, date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class BankConnection(Base):
    """A bank sign-in Maalu keeps so it can read accounts and history from the bank itself
    (`app/banks`). `credentials` is what the bank needs to let Maalu in (for BML the device id and
    the refresh token, plus the current access token), encrypted with a key derived from
    `SECRET_KEY`; never a password or an authenticator secret. `accounts` is what the bank listed
    the last time it was asked (ids, numbers, names), matched to Maalu's accounts by number."""

    __tablename__ = "bank_connections"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    bank: Mapped[str] = mapped_column(String(16))  # "bml"
    credentials: Mapped[str] = mapped_column(Text)
    accounts: Mapped[list[dict]] = mapped_column(JSON, default=list)
    # "ok", or "reconnect" once the bank refused the stored sign-in
    status: Mapped[str] = mapped_column(String(16), default="ok")
    last_error: Mapped[str | None] = mapped_column(String(500), default=None)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # when the last read ended, well or not (Read now waits for it to change: a failure that
    # repeats the last one changes nothing else)
    read_ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # The ledger reads back to this day (the first read, or after it is moved earlier); later reads
    # only go back far enough to catch what is new or changed.
    read_from: Mapped[date | None] = mapped_column(Date, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=lambda: datetime.now(UTC)
    )
