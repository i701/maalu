import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    Uuid,
    and_,
    case,
    exists,
    false,
    func,
    or_,
    select,
)
from sqlalchemy.orm import Mapped, aliased, column_property, mapped_column, relationship

from app.enums import ADJUSTMENT_LABEL, PaymentMethod, TransactionType
from app.models.account import Account
from app.models.attachment import TransactionAttachment
from app.models.bank_entry import BankEntry
from app.models.base import Base
from app.models.card import Card
from app.models.category import Category
from app.models.group import TransactionGroup
from app.models.link import TransactionLink
from app.models.subscription import Subscription
from app.models.tag import Tag, transaction_tags
from app.models.vendor import Vendor


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_user_id_transaction_date", "user_id", "transaction_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Optional payee. Deleting a vendor keeps the transaction and just unlinks it.
    vendor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("vendors.id", ondelete="SET NULL"), index=True, default=None
    )
    vendor: Mapped[Vendor | None] = relationship(lazy="joined")
    # Optional recurring charge this payment belongs to. Deleting the subscription unlinks it.
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("subscriptions.id", ondelete="SET NULL"), index=True, default=None
    )
    subscription: Mapped[Subscription | None] = relationship(lazy="joined")
    # Optional account this moved money in/out of. Deleting the account only unlinks it.
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("accounts.id", ondelete="SET NULL"), index=True, default=None
    )
    account: Mapped[Account | None] = relationship(lazy="joined", foreign_keys=[account_id])
    # The card it was paid with, if any. Deleting the card only unlinks it.
    card_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("cards.id", ondelete="SET NULL"), index=True, default=None
    )
    card: Mapped[Card | None] = relationship(lazy="joined")
    # Transfers only: the destination account and the amount that arrived there (in that
    # account's currency). `account` is then the source and `amount` what left it.
    to_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("accounts.id", ondelete="SET NULL"), index=True, default=None
    )
    to_account: Mapped[Account | None] = relationship(lazy="joined", foreign_keys=[to_account_id])
    to_amount: Mapped[Decimal | None] = mapped_column(Numeric(19, 4), default=None)
    type: Mapped[TransactionType] = mapped_column(
        Enum(
            TransactionType,
            native_enum=False,
            length=32,
            create_constraint=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        index=True,
    )
    # Always positive and never a float; `type` decides the direction (income in, expense and
    # transfer out). In `currency`.
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    # `exchange_rate` = units of the user's base currency per 1 unit of `currency` (1 when they
    # match); base_amount = amount * exchange_rate, in base currency.
    currency: Mapped[str] = mapped_column(String(3))
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(19, 8))
    base_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    payment_method: Mapped[PaymentMethod] = mapped_column(
        Enum(
            PaymentMethod,
            native_enum=False,
            length=32,
            create_constraint=False,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    # What it was for. For a split transaction this is the category of the biggest line; transfers
    # have none. A category in use can't be deleted (the service refuses): merge it instead.
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("categories.id"), index=True, default=None
    )
    category_ref: Mapped[Category | None] = relationship(lazy="joined")
    description: Mapped[str | None] = mapped_column(Text, default=None)
    # Optional breakdown of `amount` by item and category (a shopping trip that mixes groceries and
    # snacks). When present the lines add up exactly to `amount`, and `category` above is the
    # category of the biggest line.
    splits: Mapped[list["TransactionSplit"]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
        order_by="TransactionSplit.position",
        back_populates="transaction",
    )
    transaction_date: Mapped[date] = mapped_column(Date)
    # Optional time of day on that date, as the clock on the wall read (no time zone). It only
    # orders the transactions of one day; the ones without a time come after the ones with one.
    transaction_time: Mapped[time | None] = mapped_column(Time, default=None)
    # Where it happened, as a point on the map (degrees, six decimals) with an optional name. Both
    # coordinates or neither; a name needs them. Nothing here is looked up: you drop the pin.
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), default=None)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), default=None)
    place: Mapped[str | None] = mapped_column(String(200), default=None)
    # Labels that cut across categories. Belong to the whole transaction, not to its items.
    tags: Mapped[list[Tag]] = relationship(
        secondary=transaction_tags, lazy="selectin", order_by=Tag.normalized_name
    )
    # A refund: an income transaction that gives back part of an earlier expense. It counts as
    # money back toward that spending (the same category, in the month it arrives), not as income.
    # Deleting the purchase for good only unlinks it.
    refund_of_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="SET NULL"), index=True, default=None
    )
    refund_of: Mapped["Transaction | None"] = relationship(
        lazy="joined", join_depth=1, remote_side="Transaction.id", foreign_keys=[refund_of_id]
    )
    # The salary this transfer was made from, by a salary split (see `SalarySplitService`). Deleting
    # the salary for good only unlinks it.
    split_from_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="SET NULL"), index=True, default=None
    )
    # The group this belongs to, if any (see `TransactionGroup`). Deleting the group only unlinks.
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("transaction_groups.id", ondelete="SET NULL"), index=True, default=None
    )
    group: Mapped[TransactionGroup | None] = relationship(lazy="joined")
    # Something coming up that has not happened yet (rent due next month). It is listed under
    # "upcoming" but counts toward nothing (balances, budgets, totals, stats) until it is posted,
    # which just turns this off.
    planned: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), index=True
    )
    # A balance adjustment: a correction that makes an account match its bank. It moves the
    # account's balance (and its history) but is not income or spending, so every report leaves it
    # out (`reported()`). Made only by `POST /accounts/{id}/adjust`, and never edited.
    adjustment: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Made by importing a statement: the batch it came in with (undoing the import trashes the whole
    # batch; deleting the batch row only unlinks) and the bank's own id for the row, which is what
    # keeps a second import of the same statement from making it twice.
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("import_batches.id", ondelete="SET NULL"), index=True, default=None
    )
    import_ref: Mapped[str | None] = mapped_column(String(100), index=True, default=None)
    # Set when the transaction is moved to the trash. A trashed row is hidden everywhere and
    # counts toward nothing (balances, budgets, stats) until it is restored or deleted for good.
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, default=None
    )

    @classmethod
    def live(cls):
        """Not in the trash. Planned ones are live too."""
        return cls.deleted_at.is_(None)

    @classmethod
    def counted(cls):
        """What counts toward money: not in the trash and not just planned. Use this for balances,
        budgets, goals, totals and stats; use `live()` for anything that only needs the row."""
        return and_(cls.deleted_at.is_(None), cls.planned.is_(False))

    @classmethod
    def reported(cls, *, include_excluded_accounts: bool = False):
        """What counts as income and spending in the reports: `counted()` less balance adjustments
        (a correction is not money earned or spent) and less transactions in an account that is
        excluded from the stats. Use it wherever income or spending is summed across accounts
        (totals, category totals, the budget, monthly stats); balances still use `counted()`.
        `include_excluded_accounts` is for a view of one account the user asked for by name."""
        conditions = [cls.counted(), cls.adjustment.is_(False)]
        if not include_excluded_accounts:
            conditions.append(~cls.account.has(Account.exclude_from_stats.is_(True)))
        return and_(*conditions)

    @classmethod
    def is_refund(cls):
        """A refund of an earlier purchase (see `refund_of_id`)."""
        return cls.refund_of_id.is_not(None)

    @classmethod
    def spending(cls):
        """What counts as spending: expenses, and refunds, which are money back for spending. Pair
        it with `spending_base()` or `spending_sign` so refunds take away instead of adding."""
        refund = and_(cls.type == TransactionType.INCOME, cls.refund_of_id.is_not(None))
        return or_(cls.type == TransactionType.EXPENSE, refund)

    @classmethod
    def spending_base(cls):
        """`base_amount` as spending: negative for a refund."""
        return case((cls.refund_of_id.is_not(None), -cls.base_amount), else_=cls.base_amount)

    @property
    def spending_sign(self) -> int:
        """-1 for a refund, +1 for an expense (what to multiply a share of its amount by)."""
        return -1 if self.refund_of_id is not None else 1

    def bank_facts(self, *, as_live: bool = False) -> frozenset[tuple]:
        """What a linked account's bank says about this transaction (`docs/claude/api/banks.md`):
        for each linked account it touches on or after the link day, the account, the direction,
        the amount in that account and the day. Only the bank changes these; the rest (category,
        vendor, notes, tags, splits, the other side of a transfer out) is yours. Empty when it is
        planned, in the trash (unless `as_live`), or touches no linked account that day."""
        if self.planned or (self.deleted_at is not None and not as_live):
            return frozenset()

        def held(account: Account | None) -> bool:
            return account is not None and account.bank_holds(self.transaction_date)

        facts: set[tuple] = set()
        if self.type is TransactionType.TRANSFER:
            if held(self.account):
                facts.add((self.account.id, "out", self.amount, self.transaction_date))
            if held(self.to_account):
                facts.add((self.to_account.id, "in", self.to_amount, self.transaction_date))
        elif held(self.account):
            way = "in" if self.type is TransactionType.INCOME else "out"
            facts.add((self.account.id, way, self.amount, self.transaction_date))
        return frozenset(facts)

    @property
    def bank_held(self) -> bool:
        """Its amount, day and account come from a linked account's bank (`bank_facts`)."""
        return bool(self.bank_facts())

    @property
    def category(self) -> str:
        if self.category_ref:
            return self.category_ref.name
        # no category row: a transfer, or a balance adjustment (income or expense, but not spending)
        return ADJUSTMENT_LABEL if self.adjustment else "Transfer"

    @property
    def category_color(self) -> str | None:
        return self.category_ref.color if self.category_ref else None

    @property
    def category_is_salary(self) -> bool:
        """In the default Salary category: pay, which is never a refund."""
        return bool(self.category_ref and self.category_ref.is_salary)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
    )


class TransactionSplit(Base):
    """One line of a split transaction: an item (or group of items) in a single category."""

    __tablename__ = "transaction_splits"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )
    transaction: Mapped[Transaction] = relationship(back_populates="splits")
    position: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal(1))
    category_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("categories.id"), index=True)
    category_ref: Mapped[Category] = relationship(lazy="joined")

    @property
    def category(self) -> str:
        return self.category_ref.name

    @property
    def category_color(self) -> str:
        return self.category_ref.color

    # On a refund's line: the item of the purchase this line gives back. Deleting that item (it
    # only goes with its purchase) just unlinks.
    refund_of_split_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("transaction_splits.id", ondelete="SET NULL"), index=True, default=None
    )

    # What this line cost in the transaction's currency, tax included, so the lines add up to the
    # transaction's amount. `tax_amount` is the part of it that is tax (GST), when known.
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    tax_amount: Mapped[Decimal | None] = mapped_column(Numeric(19, 4), default=None)


# How much of a purchase (and of each of its items) has been refunded so far: what the live refunds
# give back, in the purchase's currency. A refund in the trash gives nothing back, a planned one is
# counted so the total can't be promised twice. Loaded with every purchase, so the list can show it.
_refund = aliased(Transaction)
Transaction.refunded_amount = column_property(  # type: ignore[attr-defined]
    select(func.coalesce(func.sum(_refund.amount), 0))
    .where(_refund.refund_of_id == Transaction.id, _refund.deleted_at.is_(None))
    .correlate_except(_refund)
    .scalar_subquery()
)
_refund_line = aliased(TransactionSplit)
_refund_owner = aliased(Transaction)
TransactionSplit.refunded_amount = column_property(  # type: ignore[attr-defined]
    select(func.coalesce(func.sum(_refund_line.amount), 0))
    .join(_refund_owner, _refund_owner.id == _refund_line.transaction_id)
    .where(
        _refund_line.refund_of_split_id == TransactionSplit.id,
        _refund_owner.deleted_at.is_(None),
    )
    .correlate_except(_refund_line, _refund_owner)
    .scalar_subquery()
)

# How many files are attached, loaded with every transaction so the list can show a paperclip.
Transaction.attachment_count = column_property(  # type: ignore[attr-defined]
    select(func.count(TransactionAttachment.id))
    .where(TransactionAttachment.transaction_id == Transaction.id)
    .correlate_except(TransactionAttachment)
    .scalar_subquery()
)

# How many web links are attached, loaded with every transaction like `attachment_count`.
Transaction.link_count = column_property(  # type: ignore[attr-defined]
    select(func.count(TransactionLink.id))
    .where(TransactionLink.transaction_id == Transaction.id)
    .correlate_except(TransactionLink)
    .scalar_subquery()
)

# Whether the bank gave its time: a row of the bank ledger behind it has one (a transfer's does; a
# purchase's has none). That time is the bank's; one added to a row without it is the user's, to
# change or clear. Loaded with every transaction like `attachment_count`, for the form's lock.
Transaction.bank_time = column_property(  # type: ignore[attr-defined]
    exists()
    .where(BankEntry.transaction_id == Transaction.id, BankEntry.happened_at.is_not(None))
    .correlate_except(BankEntry)
)
