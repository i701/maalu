import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AliasPath, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.enums import CategoryKind, PaymentMethod, TransactionType
from app.schemas.account import AccountRef
from app.schemas.card import CardRef
from app.schemas.group import GroupRef
from app.schemas.subscription import SubscriptionRef
from app.schemas.tag import TagNames, TagRef
from app.schemas.types import CurrencyCode, ExchangeRate, Latitude, Longitude, PlaceName
from app.schemas.vendor import VendorName, VendorRef, VendorResponse

# Decimal in, Decimal out: JSON serialises as a string, so no float rounding on the wire.
# Always positive: `type` decides whether money comes in or goes out.
Amount = Annotated[Decimal, Field(gt=0, max_digits=19, decimal_places=4)]
Category = Annotated[str, Field(min_length=1, max_length=100)]


class SplitInput(BaseModel):
    """One line of a split transaction. `amount` is the line total paid, tax included."""

    name: str = Field(min_length=1, max_length=200)
    quantity: Decimal = Field(default=Decimal(1), gt=0, max_digits=12, decimal_places=3)
    category: Category
    amount: Amount
    tax_amount: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=19,
        decimal_places=4,
        description="The part of `amount` that is tax (GST), when known.",
    )
    refund_of_split_id: uuid.UUID | None = Field(
        default=None,
        description="On a refund: the item of the purchase this line gives back. Its name and "
        "category are then taken from that item.",
    )

    @model_validator(mode="after")
    def _tax_within_amount(self):
        if self.tax_amount is not None and self.tax_amount > self.amount:
            raise ValueError("tax_amount can't be more than the line amount")
        return self


class SplitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    quantity: Decimal
    category: str
    category_id: uuid.UUID
    category_color: str
    amount: Decimal
    tax_amount: Decimal | None
    refund_of_split_id: uuid.UUID | None
    refunded_amount: Decimal = Field(
        description="How much of this item the refunds so far have given back."
    )

    @field_validator("refunded_amount", mode="before")
    @classmethod
    def _exact(cls, v):
        return Decimal(str(v or 0)).quantize(Decimal("0.0001"))


class RefundOfRef(BaseModel):
    """The purchase a refund gives money back for."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount: Decimal
    currency: str
    category: str
    transaction_date: date
    vendor_name: str | None = Field(default=None, validation_alias=AliasPath("vendor", "name"))


class TransactionCreate(VendorRef):
    """Income and expense need a category and payment method. A transfer needs a from-account and
    a to-account, plus `to_amount` when the two accounts use different currencies."""

    type: TransactionType
    amount: Amount = Field(description="Always positive. `type` decides the direction.")
    payment_method: PaymentMethod | None = None
    category: Category | None = None
    description: str | None = None
    transaction_date: date
    transaction_time: time | None = Field(
        default=None,
        description="Optional time of day, as read on the clock. It only orders one day.",
    )
    planned: bool = Field(
        default=False,
        description="Something coming up that has not happened yet. It counts toward nothing "
        "until it is posted.",
    )
    splits: list[SplitInput] | None = Field(
        default=None,
        min_length=1,
        description="Optional breakdown by item and category. The line amounts must add up to "
        "`amount`; `category` is then taken from the biggest line, so it can be left out.",
    )
    subscription_id: uuid.UUID | None = None
    refund_of_id: uuid.UUID | None = Field(
        default=None,
        description="Income only: makes this a refund of that expense. It gives back part of what "
        "that purchase cost, in its currency and category, and counts as money back toward that "
        "spending, not as income. A purchase with items needs `splits` that name the items being "
        "refunded.",
    )
    tags: TagNames | None = Field(
        default=None,
        description="Tags by name, found or created. They belong to the whole transaction.",
    )
    latitude: Latitude | None = Field(
        default=None, description="Where it happened. Send both coordinates or neither."
    )
    longitude: Longitude | None = None
    place: PlaceName | None = Field(
        default=None, description="A name for that spot, such as a shop. Needs the coordinates."
    )
    account_id: uuid.UUID | None = Field(
        default=None,
        description="Income/expense: optional, and the transaction uses its currency. "
        "Transfer: the account the money leaves.",
    )
    card_id: uuid.UUID | None = Field(
        default=None,
        description="The card it was paid with. The transaction then takes the card's account "
        "(`account_id` may be left out, but must match if given) and, unless `payment_method` is "
        "given, the method of its kind. Only for expenses.",
    )
    to_account_id: uuid.UUID | None = Field(
        default=None, description="Transfers only: the account the money arrives in."
    )
    to_amount: Amount | None = Field(
        default=None,
        description="Transfers between accounts in different currencies: the amount received.",
    )
    currency: CurrencyCode | None = Field(
        default=None, description="Defaults to your base currency"
    )
    exchange_rate: ExchangeRate | None = Field(
        default=None,
        description="Base-currency units per 1 unit of `currency`. "
        "Required when `currency` differs from your base currency.",
    )

    @model_validator(mode="after")
    def _check_shape(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Send both a latitude and a longitude, or neither")
        if self.place and self.latitude is None:
            raise ValueError("A place needs its coordinates")
        if self.type is TransactionType.TRANSFER:
            if self.account_id is None or self.to_account_id is None:
                raise ValueError("A transfer needs account_id (from) and to_account_id (to)")
            if self.account_id == self.to_account_id:
                raise ValueError("Choose two different accounts")
            if self.vendor_id or self.vendor_name or self.subscription_id:
                raise ValueError("Transfers can't have a vendor or subscription")
            if self.card_id:
                raise ValueError("A transfer is not paid with a card")
            if self.splits:
                raise ValueError("Transfers can't be split")
            return self
        # A refund takes its category (and, by default, payment method) from the purchase.
        if self.refund_of_id is None:
            if not self.category and not self.splits:
                raise ValueError("category is required")
            if self.payment_method is None and self.card_id is None:
                raise ValueError("payment_method is required")
        if self.to_account_id is not None or self.to_amount is not None:
            raise ValueError("Only transfers have to_account_id / to_amount")
        if self.subscription_id is not None and self.type is not TransactionType.EXPENSE:
            raise ValueError("Only expenses can belong to a subscription")
        if self.card_id is not None and self.type is not TransactionType.EXPENSE:
            raise ValueError("Only an expense is paid with a card")
        if self.refund_of_id is not None and self.type is not TransactionType.INCOME:
            raise ValueError("A refund is income")
        return self


class TransactionUpdate(VendorRef):
    """Partial update: only provided fields are changed. The combined result is validated, so
    e.g. switching an expense to a transfer must also provide the accounts.

    Sending `vendor_id: null` (or `vendor_name: null`) unlinks the vendor, and likewise for
    `subscription_id`, `account_id` and `to_account_id`.
    """

    type: TransactionType | None = None
    amount: Amount | None = None
    subscription_id: uuid.UUID | None = None  # explicit null unlinks
    account_id: uuid.UUID | None = None  # explicit null unlinks
    card_id: uuid.UUID | None = None  # explicit null unlinks
    to_account_id: uuid.UUID | None = None  # explicit null unlinks
    to_amount: Amount | None = None
    refund_of_id: uuid.UUID | None = Field(
        default=None,
        description="A purchase's id turns this income into a refund of it (same currency, at "
        "most what is left of the purchase; it takes the purchase's category, and a purchase "
        "with items needs `splits` naming the items, adding up to the amount). Null turns a "
        "refund back into plain income.",
    )
    currency: CurrencyCode | None = None
    exchange_rate: ExchangeRate | None = None
    payment_method: PaymentMethod | None = None
    category: Category | None = None
    description: str | None = None
    transaction_date: date | None = None
    transaction_time: time | None = None  # explicit null clears
    latitude: Latitude | None = Field(
        default=None, description="Explicit null removes the location (send all three as null)."
    )
    longitude: Longitude | None = None
    place: PlaceName | None = None
    planned: bool | None = None
    splits: list[SplitInput] | None = Field(
        default=None,
        min_length=1,
        description="Replaces all the lines. Explicit null removes the split.",
    )
    tags: TagNames | None = Field(
        default=None, description="Replaces all the tags. An empty list or null removes them."
    )

    @field_validator(
        "type",
        "amount",
        "currency",
        "exchange_rate",
        "payment_method",
        "category",
        "transaction_date",
        "planned",
    )
    @classmethod
    def _required_fields_not_null(cls, v):
        # Only runs when the field is sent, so omitting it is fine but null is not.
        if v is None:
            raise ValueError("cannot be null")
        return v


class TransactionResponse(BaseModel):
    """Public shape. `user_id` is deliberately omitted."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: TransactionType
    amount: Decimal
    to_amount: Decimal | None
    payment_method: PaymentMethod
    category: str
    category_id: uuid.UUID | None
    category_color: str | None = Field(description="The category's accent colour")
    category_is_salary: bool = Field(
        description="In the default Salary category: pay, which can't be linked to a purchase"
    )
    description: str | None
    transaction_date: date
    transaction_time: time | None
    latitude: Decimal | None = Field(description="Where it happened, if you marked it")
    longitude: Decimal | None
    place: str | None = Field(description="A name for that spot, if you gave one")
    planned: bool
    splits: list[SplitResponse]
    refund_of: RefundOfRef | None = Field(
        description="Set on a refund: the purchase it gives money back for."
    )
    refunded_amount: Decimal = Field(
        description="On a purchase: how much the refunds so far have given back, in its currency."
    )
    group: GroupRef | None = Field(default=None, description="The group it belongs to, if any")
    bank_held: bool = Field(
        description="It comes from a linked account's bank: its amount, day and account are the "
        "bank's and can't be changed by hand, nor can it be deleted (leave it out instead); the "
        "category, vendor, tags, notes and splits are yours"
    )
    bank_time: bool = Field(
        default=False,
        description="The bank gave its time, so with `bank_held` that is the bank's too; false "
        "when the bank gave none (a card purchase): a time added to it is yours to change or clear",
    )
    adjustment: bool = Field(
        default=False,
        description="A balance adjustment: it moves the account's balance but is not income or "
        "spending",
    )
    attachment_count: int = Field(default=0, description="How many files are attached")
    link_count: int = Field(default=0, description="How many web links are attached")
    currency: str
    exchange_rate: Decimal
    base_amount: Decimal
    vendor: VendorResponse | None
    subscription: SubscriptionRef | None
    account: AccountRef | None
    card: CardRef | None
    to_account: AccountRef | None
    tags: list[TagRef]
    created_at: datetime
    deleted_at: datetime | None = Field(
        description="When it was moved to the trash; null for a live transaction"
    )

    @field_validator("refunded_amount", mode="before")
    @classmethod
    def _exact(cls, v):
        return Decimal(str(v or 0)).quantize(Decimal("0.0001"))


# The most transactions one bulk request can touch.
MAX_BULK = 500
# The most transactions "select everything that matches" will hand back at once.
MAX_SELECT_ALL = 5000


class BulkIds(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=MAX_BULK)


class BulkUpdate(BulkIds):
    """Change the same things on many transactions. Only the fields you send change.

    What does not apply to a transaction is left alone: transfers have no category, vendor or
    payment method, and a split transaction takes its category from its items. A transaction
    where nothing could be applied is reported in `skipped`.
    """

    category: Category | None = Field(default=None, description="By name: found or created")
    vendor_name: VendorName | None = Field(default=None, description="By name: found or created")
    payment_method: PaymentMethod | None = None
    add_tags: TagNames = Field(default_factory=list, description="Tags to add, by name")
    remove_tags: TagNames = Field(default_factory=list, description="Tags to remove, by name")

    @model_validator(mode="after")
    def _something_to_change(self):
        if not (
            self.category
            or self.vendor_name
            or self.payment_method
            or self.add_tags
            or self.remove_tags
        ):
            raise ValueError("Choose something to change")
        return self


class PostPlanned(BaseModel):
    """Turn a planned transaction into a real one. Every field is optional: leave one out to keep
    it as planned (an explicit `null` time clears the planned one)."""

    transaction_date: date | None = Field(default=None, description="The day it actually happened")
    transaction_time: time | None = Field(default=None, description="The time it happened")
    amount: Amount | None = Field(default=None, description="What it actually came to")
    exchange_rate: ExchangeRate | None = Field(
        default=None,
        description="For a bill in another currency: the rate it was really paid at (base-currency "
        "units per 1 unit of its currency)",
    )
    base_amount: Amount | None = Field(
        default=None,
        description="For a bill in another currency: what it really cost in your base currency "
        "(the amount charged to your account). The rate is worked out from it.",
    )

    @model_validator(mode="after")
    def _one_way_to_price_it(self):
        if self.exchange_rate is not None and self.base_amount is not None:
            raise ValueError(
                "Give the exchange rate or what it cost in your base currency, not both"
            )
        return self


class BulkSkipped(BaseModel):
    id: uuid.UUID
    reason: str


class BulkResult(BaseModel):
    updated: int = Field(description="How many transactions were changed")
    skipped: list[BulkSkipped] = Field(description="The ones that were not, with the reason")


class CategoryTotal(BaseModel):
    type: Literal["income", "expense"]  # transfers have no category, so are never reported
    category_id: uuid.UUID
    category: str
    color: str = Field(description="The category's accent colour")
    kind: CategoryKind | None = Field(
        description="Need or want: the category's own, or its parent's; null when not sorted"
    )
    parent_id: uuid.UUID | None = Field(description="Set on a sub-category")
    parent: str | None = Field(description="The parent's name")
    parent_color: str | None = Field(description="The parent's accent colour")
    total: Decimal = Field(description="In your base currency")
    count: int = Field(description="Transactions with money in this category")


class CategoryTotals(BaseModel):
    """Income and expense per category, in your base currency. A split transaction counts toward
    each of its items' categories, so its lines are not lumped under one. Transfers are not
    counted."""

    currency: str
    categories: list[CategoryTotal]


class CategoryMonthRow(BaseModel):
    type: Literal["income", "expense"]
    category_id: uuid.UUID
    category: str
    color: str = Field(description="The category's accent colour")
    kind: CategoryKind | None = Field(
        description="Need or want: the category's own, or its parent's; null when not sorted"
    )
    parent_id: uuid.UUID | None = Field(description="Set on a sub-category")
    parent: str | None = Field(description="The parent's name")
    parent_color: str | None = Field(description="The parent's accent colour")
    amounts: list[Decimal] = Field(
        description="In your base currency, one for each entry of `months` (zero where nothing "
        "happened)"
    )
    total: Decimal = Field(description="All of `amounts` added up")


class CategoryMonths(BaseModel):
    """Income and expense per category for each calendar month, in your base currency: the same
    numbers as the category totals, split by month. Transfers and balance adjustments are not
    counted, a split transaction counts under its items' categories, and a refund takes away from
    spending."""

    currency: str
    months: list[str] = Field(description="Every month in the range, oldest first, as YYYY-MM")
    categories: list[CategoryMonthRow]


class TransactionTotals(BaseModel):
    """Totals of the matching income and expense transactions, in your base currency. Transfers
    only move money between your accounts, so they are not counted. A refund is money back for
    spending, so it lowers `expense` and is not part of `income`."""

    income: Decimal = Field(description="Income, not counting refunds.")
    expense: Decimal = Field(description="Spending, less what refunds gave back.")
    refunded: Decimal = Field(
        default=Decimal(0), description="What refunds gave back, already taken off `expense`."
    )
    currency: str


class PlaceTotal(BaseModel):
    """Spending at one spot: transactions marked within about 100 m of each other."""

    latitude: Decimal = Field(description="The middle of the transactions at this spot")
    longitude: Decimal
    place: str | None = Field(description="The name most of them gave it, if any")
    count: int
    spent: Decimal = Field(description="In your base currency, with refunds taken off")
    last_date: date = Field(description="The most recent of them")


class PlaceTotals(BaseModel):
    currency: str
    places: list[PlaceTotal]
