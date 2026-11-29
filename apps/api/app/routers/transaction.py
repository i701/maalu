import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.dependencies import (
    CurrentUserId,
    SalarySplitServiceDep,
    SubscriptionServiceDep,
    TransactionServiceDep,
)
from app.enums import PaymentMethod, TransactionType
from app.export import XLSX_MEDIA_TYPE
from app.pagination import MAX_LIMIT, PageDep, set_total
from app.schemas import (
    BulkIds,
    BulkResult,
    BulkUpdate,
    CategoryMonths,
    CategoryTotals,
    PlaceTotals,
    PostPlanned,
    TagMatch,
    TransactionCreate,
    TransactionResponse,
    TransactionTotals,
    TransactionUpdate,
)
from app.services import (
    AccountCurrencyMismatchError,
    AccountNotFoundError,
    ExchangeRateRequiredError,
    SubscriptionNotFoundError,
    TransactionNotPlannedError,
    TransactionRuleError,
    VendorNotFoundError,
)

router = APIRouter(prefix="/transactions", tags=["transactions"])

_RATE_REQUIRED = HTTPException(
    status.HTTP_422_UNPROCESSABLE_CONTENT,
    "exchange_rate is required when currency differs from your base currency",
)
_SUBSCRIPTION_NOT_FOUND = HTTPException(
    status.HTTP_422_UNPROCESSABLE_CONTENT, "Subscription not found"
)


def _check_range(low: Decimal | None, high: Decimal | None) -> None:
    if low is not None and high is not None and low > high:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "min_amount can't be greater than max_amount"
        )


def _check_dates(start: date | None, end: date | None) -> None:
    if start is not None and end is not None and start > end:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "date_from can't be after date_to"
        )


_ACCOUNT_NOT_FOUND = HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Account not found")
_VENDOR_NOT_FOUND = HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Vendor not found")


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    data: TransactionCreate,
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    salary: SalarySplitServiceDep,
):
    try:
        created = await service.create(user_id, data)
        await salary.on_posted(user_id, created)  # a salary waits for its split to be approved
        return created
    except VendorNotFoundError:
        raise _VENDOR_NOT_FOUND from None
    except ExchangeRateRequiredError:
        raise _RATE_REQUIRED from None
    except SubscriptionNotFoundError:
        raise _SUBSCRIPTION_NOT_FOUND from None
    except AccountNotFoundError:
        raise _ACCOUNT_NOT_FOUND from None
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    except AccountCurrencyMismatchError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Transactions in this account must be in {exc.currency}",
        ) from None


@router.get("", response_model=list[TransactionResponse])
async def list_transactions(
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    subscriptions: SubscriptionServiceDep,
    response: Response,
    vendor_id: uuid.UUID | None = None,
    subscription_id: uuid.UUID | None = None,
    account_id: uuid.UUID | None = None,
    card_id: uuid.UUID | None = None,
    kind: Annotated[
        Literal["need", "want", "unsorted"] | None,
        Query(description="Only categories sorted as a need, a want, or not sorted yet"),
    ] = None,
    category_id: uuid.UUID | None = None,
    tag_id: Annotated[
        list[uuid.UUID] | None,
        Query(description="Repeat to filter by several tags; see `tag_match`"),
    ] = None,
    tag_match: Annotated[
        TagMatch, Query(description="`any`: has at least one of the tags. `all`: has every one.")
    ] = "any",
    payment_method: PaymentMethod | None = None,
    transaction_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    currency: str | None = None,
    q: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Search category, description, vendor, subscription, accounts",
        ),
    ] = None,
    min_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    max_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    date_from: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    date_to: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    planned: Annotated[
        bool, Query(description="List the planned (upcoming) ones instead, soonest first")
    ] = False,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """One page (default 50) of matching transactions. The total number of matches, ignoring
    `limit`/`offset`, is in the `X-Total-Count` header."""
    if planned:  # the upcoming list includes each subscription's next payment
        await subscriptions.sync(user_id)
    filters = {
        "transaction_type": transaction_type,
        "vendor_id": vendor_id,
        "subscription_id": subscription_id,
        "account_id": account_id,
        "card_id": card_id,
        "sorted_as": kind,
        "category_id": category_id,
        "tag_ids": tag_id,
        "tag_match": tag_match,
        "payment_method": payment_method,
        "currency": currency,
        "q": q,
        "min_amount": min_amount,
        "max_amount": max_amount,
        "date_from": date_from,
        "date_to": date_to,
        "planned": planned,
    }
    _check_range(min_amount, max_amount)
    _check_dates(date_from, date_to)
    set_total(response, await service.count_for_user(user_id, **filters))
    return await service.list_for_user(user_id, **filters, limit=limit, offset=offset)


@router.get("/export", response_class=Response, responses={200: {"content": {XLSX_MEDIA_TYPE: {}}}})
async def export_transactions(
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    vendor_id: uuid.UUID | None = None,
    subscription_id: uuid.UUID | None = None,
    account_id: uuid.UUID | None = None,
    card_id: uuid.UUID | None = None,
    kind: Annotated[
        Literal["need", "want", "unsorted"] | None,
        Query(description="Only categories sorted as a need, a want, or not sorted yet"),
    ] = None,
    category_id: uuid.UUID | None = None,
    tag_id: Annotated[
        list[uuid.UUID] | None,
        Query(description="Repeat to filter by several tags; see `tag_match`"),
    ] = None,
    tag_match: Annotated[
        TagMatch, Query(description="`any`: has at least one of the tags. `all`: has every one.")
    ] = "any",
    payment_method: PaymentMethod | None = None,
    transaction_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    currency: str | None = None,
    q: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Search category, description, vendor, subscription, accounts",
        ),
    ] = None,
    min_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    max_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    date_from: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    date_to: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
):
    """Download the transactions matching the same filters as the list as an Excel (.xlsx) file.
    Not paginated: you get every match (up to 50,000), oldest first."""
    _check_range(min_amount, max_amount)
    _check_dates(date_from, date_to)
    try:
        content = await service.export_xlsx(
            user_id,
            transaction_type=transaction_type,
            vendor_id=vendor_id,
            subscription_id=subscription_id,
            account_id=account_id,
            card_id=card_id,
            sorted_as=kind,
            category_id=category_id,
            tag_ids=tag_id,
            tag_match=tag_match,
            payment_method=payment_method,
            currency=currency,
            q=q,
            min_amount=min_amount,
            max_amount=max_amount,
            date_from=date_from,
            date_to=date_to,
        )
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    filename = f"maalu-transactions-{date.today().isoformat()}.xlsx"
    return Response(
        content,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# Declared before "/{transaction_id}" so "summary" isn't parsed as an id.
@router.get("/summary", response_model=TransactionTotals)
async def transaction_totals(
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    vendor_id: uuid.UUID | None = None,
    subscription_id: uuid.UUID | None = None,
    account_id: uuid.UUID | None = None,
    card_id: uuid.UUID | None = None,
    kind: Annotated[
        Literal["need", "want", "unsorted"] | None,
        Query(description="Only categories sorted as a need, a want, or not sorted yet"),
    ] = None,
    category_id: uuid.UUID | None = None,
    tag_id: Annotated[
        list[uuid.UUID] | None,
        Query(description="Repeat to filter by several tags; see `tag_match`"),
    ] = None,
    tag_match: Annotated[
        TagMatch, Query(description="`any`: has at least one of the tags. `all`: has every one.")
    ] = "any",
    payment_method: PaymentMethod | None = None,
    transaction_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    currency: str | None = None,
    q: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Search category, description, vendor, subscription, accounts",
        ),
    ] = None,
    min_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    max_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    date_from: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    date_to: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
):
    """Total income and expense (in your base currency) of the transactions matching the same
    filters as the list. Transfers are not counted."""
    _check_range(min_amount, max_amount)
    _check_dates(date_from, date_to)
    return await service.totals_for_user(
        user_id,
        transaction_type=transaction_type,
        vendor_id=vendor_id,
        subscription_id=subscription_id,
        account_id=account_id,
        card_id=card_id,
        sorted_as=kind,
        category_id=category_id,
        tag_ids=tag_id,
        tag_match=tag_match,
        payment_method=payment_method,
        currency=currency,
        q=q,
        min_amount=min_amount,
        max_amount=max_amount,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/categories", response_model=CategoryTotals)
async def category_totals(
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    vendor_id: uuid.UUID | None = None,
    subscription_id: uuid.UUID | None = None,
    account_id: uuid.UUID | None = None,
    card_id: uuid.UUID | None = None,
    kind: Annotated[
        Literal["need", "want", "unsorted"] | None,
        Query(description="Only categories sorted as a need, a want, or not sorted yet"),
    ] = None,
    category_id: uuid.UUID | None = None,
    tag_id: Annotated[
        list[uuid.UUID] | None,
        Query(description="Repeat to filter by several tags; see `tag_match`"),
    ] = None,
    tag_match: Annotated[
        TagMatch, Query(description="`any`: has at least one of the tags. `all`: has every one.")
    ] = "any",
    payment_method: PaymentMethod | None = None,
    transaction_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    currency: str | None = None,
    q: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Search category, description, vendor, subscription, accounts",
        ),
    ] = None,
    min_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    max_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    date_from: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    date_to: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
):
    """Income and expense per category (in your base currency) of the transactions matching the
    same filters as the list. A split transaction counts toward each of its items' categories.
    Transfers are not counted."""
    _check_range(min_amount, max_amount)
    _check_dates(date_from, date_to)
    return await service.category_totals_for_user(
        user_id,
        transaction_type=transaction_type,
        vendor_id=vendor_id,
        subscription_id=subscription_id,
        account_id=account_id,
        card_id=card_id,
        sorted_as=kind,
        category_id=category_id,
        tag_ids=tag_id,
        tag_match=tag_match,
        payment_method=payment_method,
        currency=currency,
        q=q,
        min_amount=min_amount,
        max_amount=max_amount,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/categories/monthly", response_model=CategoryMonths)
async def category_months(
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    account_id: uuid.UUID | None = None,
    date_from: Annotated[
        date | None,
        Query(description="Inclusive, YYYY-MM-DD. Default: 11 months before the end of the range"),
    ] = None,
    date_to: Annotated[
        date | None, Query(description="Inclusive, YYYY-MM-DD. Default: the end of this month")
    ] = None,
    periods: Annotated[
        bool,
        Query(
            description="Group by your budget period instead of the calendar month; the dates "
            "are widened to whole periods"
        ),
    ] = False,
):
    """Income and expense per category for each calendar month in a range (at most 36 months), in
    your base currency: the category totals split by month, for a category-by-month table."""
    _check_dates(date_from, date_to)
    try:
        return await service.category_months_for_user(
            user_id,
            account_id=account_id,
            date_from=date_from,
            date_to=date_to,
            periods=periods,
        )
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


# Declared before "/{transaction_id}" so "ids" isn't parsed as an id.
@router.get("/ids", response_model=list[uuid.UUID])
async def matching_transaction_ids(
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    subscriptions: SubscriptionServiceDep,
    vendor_id: uuid.UUID | None = None,
    subscription_id: uuid.UUID | None = None,
    account_id: uuid.UUID | None = None,
    card_id: uuid.UUID | None = None,
    kind: Annotated[
        Literal["need", "want", "unsorted"] | None,
        Query(description="Only categories sorted as a need, a want, or not sorted yet"),
    ] = None,
    category_id: uuid.UUID | None = None,
    tag_id: Annotated[
        list[uuid.UUID] | None,
        Query(description="Repeat to filter by several tags; see `tag_match`"),
    ] = None,
    tag_match: Annotated[
        TagMatch, Query(description="`any`: has at least one of the tags. `all`: has every one.")
    ] = "any",
    payment_method: PaymentMethod | None = None,
    transaction_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    currency: str | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    min_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    max_amount: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=19, decimal_places=4, description="Base currency, inclusive"),
    ] = None,
    date_from: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    date_to: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    planned: Annotated[bool, Query(description="The planned (upcoming) ones instead")] = False,
):
    """The ids of every transaction matching the same filters as the list, across all pages, for
    "select everything that matches" before a bulk action. At most 5,000: past that you get a 422
    asking to narrow the filters."""
    if planned:
        await subscriptions.sync(user_id)
    _check_range(min_amount, max_amount)
    _check_dates(date_from, date_to)
    try:
        ids = await service.ids_for_user(
            user_id,
            transaction_type=transaction_type,
            vendor_id=vendor_id,
            subscription_id=subscription_id,
            account_id=account_id,
            card_id=card_id,
            sorted_as=kind,
            category_id=category_id,
            tag_ids=tag_id,
            tag_match=tag_match,
            payment_method=payment_method,
            currency=currency,
            q=q,
            min_amount=min_amount,
            max_amount=max_amount,
            date_from=date_from,
            date_to=date_to,
            planned=planned,
        )
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return ids


# The bulk routes are declared before "/{transaction_id}" so "bulk" isn't parsed as an id.
@router.patch("/bulk", response_model=BulkResult)
async def bulk_update_transactions(
    data: BulkUpdate, user_id: CurrentUserId, service: TransactionServiceDep
):
    """Change the same things on up to 500 transactions. Where a field does not apply (a category
    on a transfer), that transaction is left alone and listed in `skipped`."""
    return await service.bulk_update(user_id, data)


@router.post("/bulk/trash", response_model=BulkResult)
async def bulk_trash_transactions(
    data: BulkIds, user_id: CurrentUserId, service: TransactionServiceDep
):
    """Move up to 500 transactions to the trash."""
    return await service.bulk_trash(user_id, data.ids)


@router.post("/bulk/restore", response_model=BulkResult)
async def bulk_restore_transactions(
    data: BulkIds, user_id: CurrentUserId, service: TransactionServiceDep
):
    """Bring transactions back from the trash."""
    return await service.bulk_restore(user_id, data.ids)


@router.post("/bulk/purge", response_model=BulkResult)
async def bulk_purge_transactions(
    data: BulkIds, user_id: CurrentUserId, service: TransactionServiceDep
):
    """Delete transactions for good. Only ones already in the trash."""
    return await service.bulk_purge(user_id, data.ids)


# Declared before "/{transaction_id}" so "trash" isn't parsed as an id.
@router.get("/trash/ids", response_model=list[uuid.UUID])
async def trash_ids(user_id: CurrentUserId, service: TransactionServiceDep):
    """The ids of everything in the trash (up to 5,000), for "select all"."""
    try:
        return await service.trashed_ids(user_id)
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None


@router.get("/trash", response_model=list[TransactionResponse])
async def list_trash(
    user_id: CurrentUserId, service: TransactionServiceDep, response: Response, page: PageDep
):
    """Deleted transactions, most recently deleted first. They count toward nothing."""
    set_total(response, await service.count_trashed(user_id))
    return await service.list_trashed(user_id, limit=page.limit, offset=page.offset)


@router.get("/places", response_model=PlaceTotals)
async def spending_places(
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    date_from: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
    date_to: Annotated[date | None, Query(description="Inclusive, YYYY-MM-DD")] = None,
):
    """Where your spending went, for the map: expenses you marked with a location, grouped by spot
    (about 100 m), biggest first, in your base currency with refunds taken off."""
    _check_dates(date_from, date_to)
    return PlaceTotals(
        currency=await service.base_currency(user_id),
        places=await service.places(user_id, date_from=date_from, date_to=date_to),
    )


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: uuid.UUID, user_id: CurrentUserId, service: TransactionServiceDep
):
    transaction = await service.get(user_id, transaction_id)
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return transaction


@router.patch("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(
    transaction_id: uuid.UUID,
    data: TransactionUpdate,
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    salary: SalarySplitServiceDep,
):
    transaction = await service.get(user_id, transaction_id)
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    try:
        updated = await service.update(transaction, data)
        await salary.on_posted(user_id, updated)  # e.g. a planned salary that is now posted
        return updated
    except VendorNotFoundError:
        raise _VENDOR_NOT_FOUND from None
    except ExchangeRateRequiredError:
        raise _RATE_REQUIRED from None
    except SubscriptionNotFoundError:
        raise _SUBSCRIPTION_NOT_FOUND from None
    except AccountNotFoundError:
        raise _ACCOUNT_NOT_FOUND from None
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    except AccountCurrencyMismatchError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Transactions in this account must be in {exc.currency}",
        ) from None


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    transaction_id: uuid.UUID, user_id: CurrentUserId, service: TransactionServiceDep
):
    """Move to the trash. It can be restored until it is deleted for good."""
    transaction = await service.get(user_id, transaction_id)
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    try:
        await service.trash(transaction)
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{transaction_id}/refund-candidates", response_model=list[TransactionResponse])
async def refund_candidates(
    transaction_id: uuid.UUID,
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    q: Annotated[
        str | None, Query(max_length=100, description="Search description, vendor, category")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    """Purchases this income could be linked to as a refund: posted expenses in its currency, on or
    before its date, with at least that much left to refund. Most likely first (same amount, then
    same vendor, then most recent). Link one with `PATCH` and `refund_of_id`."""
    income = await service.get(user_id, transaction_id)
    if income is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    if (
        income.type is not TransactionType.INCOME
        or income.refund_of_id is not None
        or income.adjustment
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Only plain income can be linked to a purchase"
        )
    if income.category_is_salary:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Salary can't be linked to a purchase: it is not a refund",
        )
    return await service.refund_candidates(user_id, income, q=q, limit=limit)


@router.post("/{transaction_id}/post", response_model=TransactionResponse)
async def post_planned_transaction(
    transaction_id: uuid.UUID,
    user_id: CurrentUserId,
    service: TransactionServiceDep,
    salary: SalarySplitServiceDep,
    data: PostPlanned | None = None,
):
    """Mark a planned transaction as paid: from now on it counts. Send the actual date or amount if
    they differ from the plan."""
    transaction = await service.get(user_id, transaction_id)
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    try:
        posted = await service.post(transaction, data or PostPlanned())
        await salary.on_posted(user_id, posted)  # a salary received waits for its split
        return posted
    except TransactionNotPlannedError:
        raise HTTPException(status.HTTP_409_CONFLICT, "This transaction is not planned") from None
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None


@router.post("/{transaction_id}/restore", response_model=TransactionResponse)
async def restore_transaction(
    transaction_id: uuid.UUID, user_id: CurrentUserId, service: TransactionServiceDep
):
    transaction = await service.get_trashed(user_id, transaction_id)
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found in the trash")
    try:
        return await service.restore(transaction)
    except TransactionRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None


@router.delete("/{transaction_id}/permanent", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction_permanently(
    transaction_id: uuid.UUID, user_id: CurrentUserId, service: TransactionServiceDep
):
    """Delete for good. Only a transaction already in the trash can be."""
    transaction = await service.get_trashed(user_id, transaction_id)
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found in the trash")
    await service.delete(transaction)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
