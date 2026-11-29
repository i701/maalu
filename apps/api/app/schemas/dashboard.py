from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class KindShare(BaseModel):
    kind: Literal["need", "want", "unsorted"]
    total: Decimal = Field(description="Spending in your base currency, refunds taken off")
    share_percent: float = Field(description="Of the spending; a kind at or below zero has none")
    categories: int = Field(description="How many categories it covers")


class RuleRow(BaseModel):
    key: Literal["need", "want", "save"]
    amount: Decimal = Field(description="`save` is income less all spending, so can be negative")
    percent_of_income: float
    target_percent: int
    status: Literal["on", "over", "below"] = Field(
        description="`on`: within the target; `over`: spent past it; `below`: kept less than it"
    )


class UnsortedSpending(BaseModel):
    amount: Decimal
    percent_of_income: float


class IncomeRule(BaseModel):
    """The 50/30/20 rule: at most 50% of income on needs, 30% on wants, at least 20% kept."""

    income: Decimal
    rows: list[RuleRow]
    unsorted: UnsortedSpending | None = Field(
        description="Spending not sorted into need or want: lowers what was kept, is not judged"
    )


class DashboardSummary(BaseModel):
    """The dashboard's figures for one budget period (a calendar month with start day 1), in your
    base currency. Transfers, balance adjustments, planned transactions and excluded accounts are
    not counted."""

    currency: str
    date_from: date
    date_to: date
    income: Decimal
    spending: Decimal = Field(description="Less what refunds gave back")
    kept: Decimal = Field(description="income - spending; negative means overspent")
    previous_income: Decimal = Field(description="The whole period before")
    previous_spending: Decimal = Field(description="The whole period before")
    spending_change_percent: float | None = Field(
        description="Spending against the period before; null when that was not above zero. A "
        "period still running is compared with a whole one."
    )
    needs_and_wants: list[KindShare] = Field(description="Empty when nothing was spent")
    rule: IncomeRule | None = Field(description="Null when there was no income to compare with")
