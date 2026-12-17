import uuid

from fastapi import APIRouter, HTTPException, Response, status

from app.banks import BankAuthError, BankUnavailableError
from app.dependencies import BankConnectionServiceDep, CurrentUserId
from app.pagination import PageDep, set_total
from app.schemas import BankConnectionCreate, BankConnectionResponse, BankFetch, ImportPreview
from app.services import (
    AccountNotFoundError,
    BankConnectionNotFoundError,
    BankFetchError,
    TransactionRuleError,
)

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


@router.post("/{connection_id}/accounts", response_model=BankConnectionResponse)
async def list_bank_accounts_again(
    connection_id: uuid.UUID, user_id: CurrentUserId, service: BankConnectionServiceDep
):
    """Ask the bank again which accounts this sign-in reaches: when it could not say while
    connecting, a fetch has no account to match, so the connection would be stuck. 422 when the
    bank refuses the sign-in, 502 when it cannot be reached."""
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
    service: BankConnectionServiceDep,
):
    """Fetch an account's new rows from the bank and say what is in them, like a statement
    preview. Nothing is saved: send the rows you want to `POST /imports`."""
    try:
        return await service.preview(user_id, connection_id, data)
    except BankConnectionNotFoundError:
        raise _NOT_FOUND from None
    except AccountNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found") from None
    except (TransactionRuleError, BankFetchError, BankAuthError, BankUnavailableError) as exc:
        raise _bank_error(exc) from None
