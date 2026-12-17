import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Response, status

from app.banks import BankAuthError, BankUnavailableError
from app.dependencies import (
    BankConnectionServiceDep,
    BankLedgerServiceDep,
    CurrentUserId,
    SessionFactoryDep,
)
from app.pagination import PageDep, set_total
from app.schemas import (
    BankConnectionCreate,
    BankConnectionResponse,
    BankConnectionUpdate,
    BankFetch,
    BankLedgerRow,
    BankLedgerSummary,
    BankLink,
    BankRowResponse,
    BankUnlink,
    BmlSignInFinish,
    BmlSignInStart,
    ImportPreview,
)
from app.services import (
    AccountNotFoundError,
    BankConnectionNotFoundError,
    BankFetchError,
    TransactionRuleError,
)
from app.services.bank_ledger import read_now_in_background

router = APIRouter(prefix="/bank-connections", tags=["bank-connections"])

_NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, "Bank connection not found")


def _bank_error(exc: Exception) -> HTTPException:
    # never 401: the web app takes a 401 to mean the person's own session ended
    if isinstance(exc, BankUnavailableError):
        return HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc))
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))


@router.get("", response_model=list[BankConnectionResponse])
async def list_bank_connections(
    user_id: CurrentUserId, service: BankConnectionServiceDep, response: Response, page: PageDep
):
    """Your bank connections and the accounts each reaches, matched to your accounts by number.
    All of them unless `limit` is given; the total is in `X-Total-Count`."""
    found = await service.list_for_user(user_id, limit=page.limit, offset=page.offset)
    set_total(response, await service.count_for_user(user_id))
    return await service.present(user_id, found)


@router.post("", response_model=BankConnectionResponse, status_code=status.HTTP_201_CREATED)
async def create_bank_connection(
    data: BankConnectionCreate, user_id: CurrentUserId, service: BankConnectionServiceDep
):
    """Connect a bank with a refresh token made outside Maalu (BML: the device id and the refresh
    token). It is tried at once; BML may replace it, so do not use that token anywhere else."""
    try:
        connection = await service.create(user_id, data)
    except (BankAuthError, BankUnavailableError) as exc:
        raise _bank_error(exc) from None
    return (await service.present(user_id, [connection]))[0]


@router.post("/bml/sign-in", response_model=BmlSignInStart)
async def start_bml_sign_in(user_id: CurrentUserId, service: BankConnectionServiceDep):
    """Start connecting BML through its own sign-in: open `url` in a browser signed in to BML
    Internet Banking (password and code on BML's site, never here). BML then sends the browser to
    its app's address with a code (the page may not load); send that address back to `.../finish`
    with `link` within 15 minutes. Nothing is stored until then."""
    url, link = service.start_sign_in(user_id)
    return BmlSignInStart(url=url, link=link)


@router.post(
    "/bml/sign-in/finish",
    response_model=BankConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def finish_bml_sign_in(
    data: BmlSignInFinish, user_id: CurrentUserId, service: BankConnectionServiceDep
):
    """Finish connecting BML: the code in the address BML's sign-in ended on is swapped for tokens
    and the connection made, as with a device id and refresh token. 422 when the sign-in ran out
    or BML refuses the code (it works once, for a few minutes)."""
    try:
        connection = await service.finish_sign_in(user_id, data)
    except (BankAuthError, BankUnavailableError) as exc:
        raise _bank_error(exc) from None
    return (await service.present(user_id, [connection]))[0]


@router.patch("/{connection_id}", response_model=BankConnectionResponse)
async def update_bank_connection(
    connection_id: uuid.UUID,
    data: BankConnectionUpdate,
    user_id: CurrentUserId,
    service: BankConnectionServiceDep,
):
    """Change how far back the ledger reads the bank. An earlier day is read on the next read."""
    try:
        connection = await service.set_read_from(user_id, connection_id, data.read_from)
    except BankConnectionNotFoundError:
        raise _NOT_FOUND from None
    return (await service.present(user_id, [connection]))[0]


@router.post(
    "/{connection_id}/read",
    response_model=BankConnectionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def read_bank(
    connection_id: uuid.UUID,
    user_id: CurrentUserId,
    service: BankConnectionServiceDep,
    background: BackgroundTasks,
    sessions: SessionFactoryDep,
):
    """Read the bank into the ledger now, as the worker does every 3 hours. Answers at once (202)
    and reads after the response: a first read of a year takes minutes. The read is done when the
    connection's `last_fetched_at` changes; a failure shows as its `last_error` or `status`."""
    try:
        connection = await service.get(user_id, connection_id)
    except BankConnectionNotFoundError:
        raise _NOT_FOUND from None
    background.add_task(read_now_in_background, connection.id, sessions)
    return (await service.present(user_id, [connection]))[0]


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bank_connection(
    connection_id: uuid.UUID, user_id: CurrentUserId, service: BankConnectionServiceDep
):
    """Forget the connection and its stored sign-in. What was imported stays."""
    try:
        await service.delete(user_id, connection_id)
    except BankConnectionNotFoundError:
        raise _NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{connection_id}/link", response_model=BankConnectionResponse)
async def link_bank_account(
    connection_id: uuid.UUID,
    data: BankLink,
    user_id: CurrentUserId,
    service: BankConnectionServiceDep,
    ledger: BankLedgerServiceDep,
):
    """Link a bank account to a Maalu account (same currency): from `since` on, its rows become
    the account's transactions by themselves after each read, with the vendor and category the
    review would suggest, a planned transaction settled by its row, and a transfer between two
    linked accounts made one transfer. Rows already read from that day are imported at once;
    earlier ones wait for review. Linking again moves the day."""
    try:
        connection = await service.link(user_id, connection_id, data)
        await ledger.import_linked(connection)
    except BankConnectionNotFoundError:
        raise _NOT_FOUND from None
    except AccountNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found") from None
    except (TransactionRuleError, BankFetchError) as exc:
        raise _bank_error(exc) from None
    return (await service.present(user_id, [connection]))[0]


@router.post("/{connection_id}/unlink", response_model=BankConnectionResponse)
async def unlink_bank_account(
    connection_id: uuid.UUID,
    data: BankUnlink,
    user_id: CurrentUserId,
    service: BankConnectionServiceDep,
):
    """End a bank account's link. Its transactions and the ledger stay; new rows wait for review."""
    try:
        connection = await service.unlink(user_id, connection_id, data.number)
    except BankConnectionNotFoundError:
        raise _NOT_FOUND from None
    except BankFetchError as exc:
        raise _bank_error(exc) from None
    return (await service.present(user_id, [connection]))[0]


@router.post("/{connection_id}/accounts", response_model=BankConnectionResponse)
async def list_bank_accounts_again(
    connection_id: uuid.UUID, user_id: CurrentUserId, service: BankConnectionServiceDep
):
    """Ask the bank again which accounts this sign-in reaches, without reading their history (a
    read does both). 422 when the bank refuses the sign-in, 502 when it cannot be reached."""
    try:
        connection = await service.list_accounts(user_id, connection_id)
    except BankConnectionNotFoundError:
        raise _NOT_FOUND from None
    except (BankAuthError, BankUnavailableError) as exc:
        raise _bank_error(exc) from None
    return (await service.present(user_id, [connection]))[0]


@router.post("/{connection_id}/preview", response_model=ImportPreview)
async def preview_bank_rows(
    connection_id: uuid.UUID,
    data: BankFetch,
    user_id: CurrentUserId,
    ledger: BankLedgerServiceDep,
):
    """An account's rows read from the bank and waiting for review, like a statement preview (at
    most 2,000, the oldest; the rest wait for the next review). Reads the ledger only. Nothing is
    saved: send the rows back to `POST /imports`. One imported is matched in the ledger; one sent
    with `skip: true` is left out (ignored, not offered again); one not sent at all keeps waiting.
    422 when the account is in another currency than the bank's."""
    try:
        return await ledger.preview(user_id, connection_id, data)
    except BankConnectionNotFoundError:
        raise _NOT_FOUND from None
    except AccountNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found") from None
    except (TransactionRuleError, BankFetchError) as exc:
        raise _bank_error(exc) from None


@router.get("/transactions/{transaction_id}", response_model=BankRowResponse | None)
async def bank_row_of_transaction(
    transaction_id: uuid.UUID, user_id: CurrentUserId, ledger: BankLedgerServiceDep
):
    """What the bank sent for a transaction imported from it (its ledger row), or null when no
    bank row backs it. Here, not under /transactions, so an API key never reads it."""
    return await ledger.row_for(user_id, transaction_id)


@router.post("/transactions/{transaction_id}/leave-out", status_code=status.HTTP_204_NO_CONTENT)
async def leave_out_bank_row(
    transaction_id: uuid.UUID, user_id: CurrentUserId, ledger: BankLedgerServiceDep
):
    """Leave out a transaction that came from the bank (a linked account's can't be deleted): it
    goes to the trash and its bank row is ignored, so it is not imported again. Restoring it from
    the trash brings it back."""
    try:
        found = await ledger.leave_out(user_id, transaction_id)
    except TransactionRuleError as exc:
        raise _bank_error(exc) from None
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


_NO_BANK_ACCOUNT = HTTPException(
    status.HTTP_404_NOT_FOUND, "No bank account this sign-in reaches is this account"
)


@router.get("/accounts/{account_id}/summary", response_model=BankLedgerSummary)
async def bank_ledger_summary(
    account_id: uuid.UUID, user_id: CurrentUserId, ledger: BankLedgerServiceDep
):
    """The account's bank beside Maalu: what the bank says it holds, what Maalu says, and what of
    the bank's rows is not in Maalu yet. 404 when no bank account is this account (linked, or
    with its number)."""
    found = await ledger.summary(user_id, account_id)
    if found is None:
        raise _NO_BANK_ACCOUNT
    return found


@router.post("/accounts/{account_id}/unlink", status_code=status.HTTP_204_NO_CONTENT)
async def unlink_account(
    account_id: uuid.UUID, user_id: CurrentUserId, service: BankConnectionServiceDep
):
    """End an account's link from the account itself: it needs no bank connection, so an account
    whose connection was removed (or that came back from a backup, which keeps no sign-in) is
    not left locked. Its transactions and the ledger stay; new rows wait for review."""
    if not await service.unlink_account(user_id, account_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/accounts/{account_id}/rows", response_model=list[BankLedgerRow])
async def bank_ledger_rows(
    account_id: uuid.UUID,
    user_id: CurrentUserId,
    ledger: BankLedgerServiceDep,
    response: Response,
    page: PageDep,
    show: Annotated[
        Literal["waiting", "left_out", "not_settled"] | None,
        Query(description="Only the rows waiting, left out, or not settled by the bank yet"),
    ] = None,
):
    """The rows the bank reported for the account, newest first (the ledger)."""
    found = await ledger.rows(user_id, account_id, show=show, limit=page.limit, offset=page.offset)
    if found is None:
        raise _NO_BANK_ACCOUNT
    rows, total = found
    set_total(response, total)
    return rows


@router.post("/entries/{entry_id}/leave-out", status_code=status.HTTP_204_NO_CONTENT)
async def leave_out_bank_entry(
    entry_id: uuid.UUID, user_id: CurrentUserId, ledger: BankLedgerServiceDep
):
    """Leave a waiting row out on purpose: it stops waiting and is never imported."""
    try:
        found = await ledger.leave_out_row(user_id, entry_id)
    except TransactionRuleError as exc:
        raise _bank_error(exc) from None
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Row not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/entries/{entry_id}/bring-back", status_code=status.HTTP_204_NO_CONTENT)
async def bring_back_bank_entry(
    entry_id: uuid.UUID, user_id: CurrentUserId, ledger: BankLedgerServiceDep
):
    """Undo leaving a row out: its transaction comes back from the trash, or it waits for review
    again (a linked account imports it at once)."""
    try:
        found = await ledger.bring_back(user_id, entry_id)
    except TransactionRuleError as exc:
        raise _bank_error(exc) from None
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Row not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
