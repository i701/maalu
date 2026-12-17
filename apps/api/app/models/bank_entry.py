import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.enums import PaymentMethod, TransactionType
from app.models.base import Base


def _enum(kind):
    return Enum(
        kind,
        native_enum=False,
        length=32,
        create_constraint=False,
        values_callable=lambda e: [m.value for m in e],
    )


def _now() -> datetime:
    return datetime.now(UTC)


class BankEntry(Base):
    """One thing a bank reported, kept as the bank reported it: the **bank ledger**, beside the
    transactions (what the user says happened). Only reading the bank writes it
    (`BankLedgerService`).

    A `booked` entry is a history row; a `hold` is an amount the bank is holding, `pending` until it
    goes away (`released`). Entries are keyed by the bank's own ids, not by the connection, so a
    reconnect continues the same ledger, and they are in backups because the bank only keeps about
    a year. `status` is the review's: `new` (waiting), `matched` (it has its `transaction`) or
    `ignored` (left out on purpose)."""

    __tablename__ = "bank_entries"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "bank",
            "remote_account_id",
            "kind",
            "external_id",
            name="uq_bank_entries_source",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    bank: Mapped[str] = mapped_column(String(16))  # "bml"
    remote_account_id: Mapped[str] = mapped_column(String(64))  # the bank's id for the account
    # The Maalu account it belongs to (the one with the same number), when there is one.
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("accounts.id", ondelete="SET NULL"), index=True, default=None
    )
    kind: Mapped[str] = mapped_column(String(8))  # "booked" or "hold"
    external_id: Mapped[str] = mapped_column(String(100))  # the bank's id for the row or hold
    state: Mapped[str] = mapped_column(String(16))  # "booked", "today", "pending" or "released"
    type: Mapped[TransactionType] = mapped_column(_enum(TransactionType))
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4))  # positive; `type` is the direction
    currency: Mapped[str] = mapped_column(String(3))
    happened_on: Mapped[date] = mapped_column(Date, index=True)  # the card-use or transfer day
    happened_at: Mapped[time | None] = mapped_column(Time, default=None)
    booked_on: Mapped[date | None] = mapped_column(Date, default=None)
    counterparty: Mapped[str] = mapped_column(String(200), default="")
    description: Mapped[str] = mapped_column(String(1000), default="")
    bank_kind: Mapped[str] = mapped_column(String(100), default="")  # "Purchase", "Transfer Debit"
    payment_method: Mapped[PaymentMethod] = mapped_column(_enum(PaymentMethod))
    balance_after: Mapped[Decimal | None] = mapped_column(Numeric(19, 4), default=None)
    raw: Mapped[dict] = mapped_column(JSON, default=dict)  # as it came, to read again later
    status: Mapped[str] = mapped_column(String(16), default="new")
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="SET NULL"), index=True, default=None
    )
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
