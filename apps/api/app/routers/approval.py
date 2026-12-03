import json
import uuid
from typing import Annotated, Any
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Body, HTTPException, Query, Request, Response, status

from app.dependencies import ApprovalServiceDep, CurrentSession, CurrentUserId, PrincipalDep
from app.enums import ApprovalStatus
from app.pagination import PageDep, set_total
from app.schemas import ApprovalCount, ApprovalResponse
from app.services import ApprovalDecidedError, ApprovalNotFoundError
from app.services.approval import DRY_RUN_HEADER

router = APIRouter(tags=["approvals"])

_404 = HTTPException(status.HTTP_404_NOT_FOUND, "Approval not found")
_409 = HTTPException(status.HTTP_409_CONFLICT, "It was already approved or rejected")


async def _send(
    request: Request,
    method: str,
    path: str,
    body: bytes | None,
    content_type: str | None,
    *,
    dry_run: bool = False,
) -> httpx.Response:
    """Sends a request through the app itself, as the person making this one (their session)."""
    headers = {"Authorization": request.headers["authorization"]}
    if content_type:
        headers["Content-Type"] = content_type
    if dry_run:
        headers[DRY_RUN_HEADER] = "1"
    transport = httpx.ASGITransport(app=request.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://maalu") as client:
        return await client.request(method, path, content=body, headers=headers)


def _reason(response: httpx.Response) -> str:
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        return response.reason_phrase
    if isinstance(detail, str):
        return detail
    return "; ".join(str(e.get("msg", e)) for e in detail)  # a validation error: what is wrong


@router.get("/approvals", response_model=list[ApprovalResponse])
async def list_approvals(
    user_id: CurrentUserId, service: ApprovalServiceDep, response: Response, page: PageDep
):
    """Changes asked for with an API key, waiting for you to approve them, newest first: all of
    them, or one page with `limit`/`offset`. How many there are is in `X-Total-Count`."""
    set_total(response, await service.count_pending(user_id))
    return await service.list_pending(user_id, limit=page.limit, offset=page.offset)


@router.get("/approvals/mine", response_model=list[ApprovalResponse])
async def list_my_approvals(
    principal: PrincipalDep,
    service: ApprovalServiceDep,
    response: Response,
    page: PageDep,
    state: Annotated[
        ApprovalStatus | None, Query(alias="status", description="Only those in this state")
    ] = None,
):
    """For an API key: the changes it asked for itself, waiting, approved or rejected, newest first,
    so it can tell whether the person has decided. A key sees only its own; a person uses
    `GET /approvals`."""
    if principal.key is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This is for an API key: use /approvals")
    key_id = principal.key.id
    set_total(response, await service.count_for_key(key_id, status=state))
    return await service.list_for_key(key_id, status=state, limit=page.limit, offset=page.offset)


@router.patch(
    "/approvals/mine/{approval_id}",
    response_model=ApprovalResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def change_mine(
    approval_id: uuid.UUID,
    data: Annotated[
        dict[str, Any], Body(description="Only what changes: these fields replace those it sent")
    ],
    request: Request,
    principal: PrincipalDep,
    service: ApprovalServiceDep,
):
    """For an API key: changes a request it made that still waits. It is asked again with the
    fields given in place of those it sent, so it is checked and held like any of the key's
    changes (the answer is the new request), and the old one is set aside as `replaced`: the
    person only ever approves a version they could see. Approving and rejecting stay theirs."""
    if principal.key is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "This is for an API key: a person edits with /approvals/{id}"
        )
    try:
        old = await service.own(principal.key.id, approval_id)
    except ApprovalNotFoundError:
        raise _404 from None
    try:
        sent = json.loads(old.body) if old.body else None
    except ValueError:
        sent = None
    if not isinstance(sent, dict):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Only a request that sent JSON fields can be changed: ask again instead",
        )
    try:
        aside = await service.set_aside(principal.user.id, approval_id)
    except ApprovalDecidedError:
        raise _409 from None
    # what it sends now: the person may have edited it since it was read above
    current = json.loads(aside.body)
    if urlsplit(old.path).path.endswith("/post"):
        # posting a planned one is priced by its rate or by its base amount, never both
        # (`PostPlanned`): the one given replaces the other
        for given, other in (("exchange_rate", "base_amount"), ("base_amount", "exchange_rate")):
            if given in data:
                current.pop(other, None)
    body = json.dumps({**current, **data}).encode()
    try:
        asked = await _send(request, old.method, old.path, body, "application/json")
    except Exception:
        await service.reopen(old)  # the route crashed: the request waits as it was
        raise
    if asked.status_code != status.HTTP_202_ACCEPTED:  # refused: it waits as it was
        await service.reopen(old)
        failed = asked.status_code if not asked.is_success else 500  # a key's change is always held
        raise HTTPException(failed, _reason(asked))
    return await service.get(principal.user.id, uuid.UUID(asked.json()["id"]))


@router.get("/approvals/count", response_model=ApprovalCount)
async def count_approvals(user_id: CurrentUserId, service: ApprovalServiceDep):
    """How many are waiting (for the badge in the sidebar)."""
    return ApprovalCount(count=await service.count_pending(user_id))


@router.post("/approvals/{approval_id}/approve", response_model=ApprovalResponse)
async def approve(
    approval_id: uuid.UUID,
    request: Request,
    _: CurrentSession,
    user_id: CurrentUserId,
    service: ApprovalServiceDep,
):
    """Makes the change, as you: it is sent again through the API with your session, so it meets
    every check a change made in the app meets. If it no longer works (the data changed since), it
    keeps waiting and the reason comes back."""
    try:
        approval = await service.claim(user_id, approval_id)
    except ApprovalNotFoundError:
        raise _404 from None
    except ApprovalDecidedError:
        raise _409 from None
    try:
        made = await _send(
            request, approval.method, approval.path, approval.body, approval.content_type
        )
    except Exception:
        await service.reopen(approval)  # the route crashed and made nothing: it waits again
        raise
    if not made.is_success:
        await service.reopen(approval)
        raise HTTPException(made.status_code, f"It could not be made: {_reason(made)}")
    return approval


@router.patch("/approvals/{approval_id}", response_model=ApprovalResponse)
async def revise(
    approval_id: uuid.UUID,
    data: Annotated[dict[str, Any], Body(description="What it should send instead (JSON)")],
    request: Request,
    _: CurrentSession,
    user_id: CurrentUserId,
    service: ApprovalServiceDep,
):
    """Changes what a waiting request will send (the web's Edit). Your version is tried as you
    and undone, so a mistake comes back at once, and kept with its new details and preview. It
    still waits: nothing is made until it is approved."""
    try:
        approval = await service.get(user_id, approval_id)
    except ApprovalNotFoundError:
        raise _404 from None
    body = json.dumps(data).encode()
    tried = await _send(
        request, approval.method, approval.path, body, "application/json", dry_run=True
    )
    if not tried.is_success:
        raise HTTPException(tried.status_code, _reason(tried))
    if tried.headers.get(DRY_RUN_HEADER) != "done":  # it was not only tried: never keep that
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Your edit could not be tried")
    try:
        return await service.revise(user_id, approval_id, body=body, **tried.json())
    except ApprovalDecidedError:
        raise _409 from None


@router.post("/approvals/{approval_id}/reject", response_model=ApprovalResponse)
async def reject(
    approval_id: uuid.UUID, _: CurrentSession, user_id: CurrentUserId, service: ApprovalServiceDep
):
    """Drops it: nothing is changed."""
    try:
        return await service.reject(user_id, approval_id)
    except ApprovalNotFoundError:
        raise _404 from None
    except ApprovalDecidedError:
        raise _409 from None
