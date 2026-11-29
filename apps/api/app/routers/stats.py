from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.dependencies import (
    AvailableServiceDep,
    CurrentUserId,
    DashboardServiceDep,
    StatsServiceDep,
)
from app.schemas.available import AvailableToSpend
from app.schemas.dashboard import DashboardSummary
from app.schemas.stats import BalanceTrendResponse, MonthlyResponse, NetWorthDrivers
from app.services import StatsRangeError

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/monthly", response_model=MonthlyResponse)
async def monthly(
    user_id: CurrentUserId,
    service: StatsServiceDep,
    months: Annotated[int, Query(ge=1, le=24, description="How many months to return")] = 6,
    to: Annotated[date | None, Query(description="Last month ends here; default today")] = None,
    periods: Annotated[
        bool, Query(description="Group by your budget period instead of the calendar month")
    ] = False,
):
    """Income and expense per calendar month (or budget period), ending with the one `to` is in."""
    return await service.monthly(user_id, months, to or date.today(), periods=periods)


@router.get("/balance-trend", response_model=BalanceTrendResponse)
async def balance_trend(
    user_id: CurrentUserId,
    service: StatsServiceDep,
    start: Annotated[date, Query(alias="from", description="First day, YYYY-MM-DD")],
    to: Annotated[date, Query(description="Last day, inclusive")],
):
    """What your accounts were worth at the end of each day, in your base currency."""
    try:
        return await service.balance_trend(user_id, start, to)
    except StatsRangeError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None


@router.get("/net-worth-drivers", response_model=NetWorthDrivers)
async def net_worth_drivers(
    user_id: CurrentUserId,
    service: StatsServiceDep,
    start: Annotated[date, Query(alias="from", description="First day, YYYY-MM-DD")],
    to: Annotated[date, Query(description="Last day, inclusive")],
):
    """How net worth moved from the end of the day before `from` to the end of `to`, and what moved
    it: income, spending, balance adjustments, transfers across the edge of net worth, and exchange
    rates, plus each account's own change."""
    try:
        return await service.net_worth_drivers(user_id, start, to)
    except StatsRangeError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None


@router.get("/available-to-spend", response_model=AvailableToSpend)
async def available_to_spend(user_id: CurrentUserId, service: AvailableServiceDep):
    """What you can spend until the end of the budget period: what your everyday accounts hold,
    less the bills still to pay (planned expenses, overdue ones included) and less what is set aside
    for goals you track by hand."""
    return await service.available_to_spend(user_id)


@router.get("/dashboard-summary", response_model=DashboardSummary)
async def dashboard_summary(
    user_id: CurrentUserId,
    service: DashboardServiceDep,
    on: Annotated[date | None, Query(description="Any day in the period; default today")] = None,
):
    """A budget period's income, spending and what was kept, how spending moved from the period
    before, its needs and wants, and the 50/30/20 rule."""
    return await service.summary(user_id, on or date.today())
