from enum import StrEnum
from typing import Literal

# The colours a tag or category can have: the names of the web app's accent colours. A new one gets
# the one its owner uses least, so neighbours rarely look alike.
ACCENT_COLORS = ("blue", "green", "orange", "violet", "pink", "amber", "lime", "slate")
AccentColor = Literal["blue", "green", "orange", "violet", "pink", "amber", "lime", "slate"]


class SplitTaskStatus(StrEnum):
    """Where a salary's split stands on the Pending screen."""

    PENDING = "pending"  # waiting to be approved
    DONE = "done"  # every line that can be made has been
    DISMISSED = "dismissed"  # the user chose not to split it (it can still be split by hand)


class ApprovalStatus(StrEnum):
    """Where a change asked for with an API key stands: it waits until a person decides."""

    PENDING = "pending"  # held, nothing changed yet
    APPROVED = "approved"  # made, as the person who approved it
    REJECTED = "rejected"  # dropped
    REPLACED = "replaced"  # changed by the key that asked: a new request took its place


class SalaryRuleMode(StrEnum):
    """How much of a salary a rule sends on: a share of it, or a fixed amount."""

    PERCENT = "percent"
    FIXED = "fixed"


class CategoryKind(StrEnum):
    """How necessary spending in a category is. A category with no kind is "unsorted"."""

    NEED = "need"
    WANT = "want"


class PaymentMethod(StrEnum):
    """Stored as VARCHAR (not a native DB enum), so adding a member needs no migration."""

    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"
    DEBIT_CARD = "debit_card"
    CREDIT_CARD = "credit_card"
    OTHER = "other"


class IntervalUnit(StrEnum):
    WEEK = "week"
    MONTH = "month"
    YEAR = "year"


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    COMPLETED = "completed"  # an installment plan whose last payment was made


class CardKind(StrEnum):
    """A debit card spends from its bank account; a credit card is an account of its own (what you
    owe) that is repaid from a bank account."""

    DEBIT = "debit"
    CREDIT = "credit"


class AccountGroup(StrEnum):
    CASH = "cash"
    ACCOUNTS = "accounts"
    CARD = "card"  # a credit card: what you owe. A debit card belongs to its bank account.
    SAVINGS = "savings"
    PREPAID = "prepaid"  # Top-Up / Prepaid
    INVESTMENTS = "investments"
    OVERDRAFTS = "overdrafts"
    LOAN = "loan"
    INSURANCE = "insurance"
    OTHERS = "others"


# The payment method a new transaction in an account of this group starts with (the web's
# SUGGESTED_PAYMENT_METHOD in lib/accounts.ts: keep the two alike). It only saves a step.
SUGGESTED_PAYMENT_METHOD: dict[AccountGroup, PaymentMethod] = {
    AccountGroup.CASH: PaymentMethod.CASH,
    AccountGroup.ACCOUNTS: PaymentMethod.BANK_TRANSFER,
    AccountGroup.CARD: PaymentMethod.CREDIT_CARD,
    AccountGroup.SAVINGS: PaymentMethod.BANK_TRANSFER,
    AccountGroup.PREPAID: PaymentMethod.OTHER,
    AccountGroup.INVESTMENTS: PaymentMethod.OTHER,
    AccountGroup.OVERDRAFTS: PaymentMethod.BANK_TRANSFER,
    AccountGroup.LOAN: PaymentMethod.OTHER,
    AccountGroup.INSURANCE: PaymentMethod.OTHER,
    AccountGroup.OTHERS: PaymentMethod.OTHER,
}

# Balances in these groups are money you owe; everything else is an asset.
LIABILITY_GROUPS = frozenset({AccountGroup.CARD, AccountGroup.OVERDRAFTS, AccountGroup.LOAN})
# Accounts that hold money you spend from day to day: what "available to spend" starts from.
SPENDABLE_GROUPS = frozenset({AccountGroup.CASH, AccountGroup.ACCOUNTS, AccountGroup.PREPAID})


def is_spendable(group: AccountGroup, override: bool | None) -> bool:
    """Whether an account's money counts as everyday money: the user's own choice when they made
    one, otherwise what its group says. What is owed (cards, overdrafts, loans) never does."""
    if group in LIABILITY_GROUPS:
        return False
    return (group in SPENDABLE_GROUPS) if override is None else override


# Only these have a credit limit: the most you can owe on them.
CREDIT_LIMIT_GROUPS = frozenset({AccountGroup.CARD, AccountGroup.OVERDRAFTS})
# What a balance adjustment is called when it has no description of its own, and what its
# `category` reads. It has no category row: a correction is not spending, so nothing asks you to
# sort it, no picker offers it and no budget limit can be put on it.
ADJUSTMENT_LABEL = "Balance adjustment"
# The default category for pay. Income in it is never a refund, and nothing but income goes in it.
SALARY_CATEGORY = "Salary"


class TransactionType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"
    TRANSFER = "transfer"  # moves money between two of the user's accounts


class VendorLocality(StrEnum):
    """Filter for vendors by whether they are local, foreign or not yet classified."""

    LOCAL = "local"
    FOREIGN = "foreign"
    UNKNOWN = "unknown"
