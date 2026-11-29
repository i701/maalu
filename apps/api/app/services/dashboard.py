import uuid
from datetime import date, timedelta
from decimal import ROUND_FLOOR, Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.budget_period import period_bounds
from app.schemas.dashboard import (
    DashboardSummary,
    IncomeRule,
    KindShare,
    RuleRow,
    UnsortedSpending,
)
from app.schemas.transaction import CategoryTotal
from app.services.budget import start_day_for
from app.services.transaction import TransactionService

# The web draws these from its own copy (apps/web/src/lib/budget-rule.ts): change both.
RULE_TARGETS = {"need": 50, "want": 30, "save": 20}
KINDS = ("need", "want", "unsorted")


def _percent(part: Decimal, whole: Decimal) -> float:
    """To one decimal, a half going up (as the web's Math.round does)."""
    tenths = (part * 1000 / whole + Decimal("0.5")).to_integral_value(ROUND_FLOOR)
    return float(tenths / 10)


def _sum(rows: list[CategoryTotal]) -> Decimal:
    return sum((r.total for r in rows), Decimal(0))


def kind_shares(spending: list[CategoryTotal]) -> list[KindShare]:
    mine = {k: [c for c in spending if (c.kind or "unsorted") == k] for k in KINDS}
    totals = {k: _sum(rows) for k, rows in mine.items()}
    whole = sum((max(t, Decimal(0)) for t in totals.values()), Decimal(0))
    if not whole:
        return []
    return [
        KindShare(
            kind=k,
            total=totals[k],
            share_percent=_percent(max(totals[k], Decimal(0)), whole),
            categories=len(mine[k]),
        )
        for k in KINDS
    ]


def income_rule(categories: list[CategoryTotal]) -> IncomeRule | None:
    income = _sum([c for c in categories if c.type == "income"])
    if income <= 0:
        return None
    spending = [c for c in categories if c.type == "expense"]
    by_kind = {k: _sum([c for c in spending if c.kind == k]) for k in ("need", "want", None)}
    amounts = {"need": by_kind["need"], "want": by_kind["want"], "save": income - _sum(spending)}
    rows = []
    for key, amount in amounts.items():
        percent = _percent(amount, income)
        target = RULE_TARGETS[key]
        # judged on the exact amounts: 50.04% shows as 50.0 but is over
        if key == "save":
            status = "on" if amount * 100 >= income * target else "below"
        else:
            status = "on" if amount * 100 <= income * target else "over"
        rows.append(
            RuleRow(
                key=key,
                amount=amount,
                percent_of_income=percent,
                target_percent=target,
                status=status,
            )
        )
    unsorted = by_kind[None]
    return IncomeRule(
        income=income,
        rows=rows,
        unsorted=UnsortedSpending(amount=unsorted, percent_of_income=_percent(unsorted, income))
        if unsorted > 0
        else None,
    )


class DashboardService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.transactions = TransactionService(db)

    async def summary(self, user_id: uuid.UUID, on: date) -> DashboardSummary:
        """The budget period containing `on` (a calendar month with start day 1), against the one
        before."""
        day = await start_day_for(self.db, user_id)
        start, end = period_bounds(on, day)
        before_start, before_end = period_bounds(start - timedelta(days=1), day)
        now = await self.transactions.totals_for_user(user_id, date_from=start, date_to=end)
        before = await self.transactions.totals_for_user(
            user_id, date_from=before_start, date_to=before_end
        )
        totals = await self.transactions.category_totals_for_user(
            user_id, date_from=start, date_to=end
        )
        change = None
        if before.expense > 0:
            change = _percent(now.expense - before.expense, before.expense)
        return DashboardSummary(
            currency=now.currency,
            date_from=start,
            date_to=end,
            income=now.income,
            spending=now.expense,
            kept=now.income - now.expense,
            previous_income=before.income,
            previous_spending=before.expense,
            spending_change_percent=change,
            needs_and_wants=kind_shares([c for c in totals.categories if c.type == "expense"]),
            rule=income_rule(totals.categories),
        )
