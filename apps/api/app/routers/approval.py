import uuid

import httpx
from fastapi import APIRouter, HTTPException, Request, Response, status

from app.dependencies import ApprovalServiceDep, CurrentSession, CurrentUserId
from app.pagination import PageDep, set_total
from app.schemas import ApprovalCount, ApprovalResponse
from app.services import ApprovalDecidedError, ApprovalNotFoundError

router = APIRouter(tags=["approvals"])

_404 = HTTPException(status.HTTP_404_NOT_FOUND, "Approval not found")
_409 = HTTPException(status.HTTP_409_CONFLICT, "It was already approved or rejected")


@router.get("/approvals", response_model=list[ApprovalResponse])
async def list_approvals(
    user_id: CurrentUserId, service: ApprovalServiceDep, response: Response, page: PageDep
):
    """Changes asked for with an API key, waiting for you to approve them, newest first: all of
    them, or one page with `limit`/`offset`. How many there are is in `X-Total-Count`."""
    set_total(response, await service.count_pending(user_id))
    return await service.list_pending(user_id, limit=page.limit, offset=page.offset)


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
    headers = {"Authorization": request.headers["authorization"]}
    if approval.content_type:
        headers["Content-Type"] = approval.content_type
    transport = httpx.ASGITransport(app=request.app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://maalu") as client:
            made = await client.request(
                approval.method, approval.path, content=approval.body, headers=headers
            )
    except Exception:
        await service.reopen(approval)  # the route crashed and made nothing: it waits again
        raise
    if not made.is_success:
        await service.reopen(approval)
        try:
            detail = made.json()["detail"]
        except (ValueError, KeyError, TypeError):
            detail = made.reason_phrase
        if not isinstance(detail, str):  # a validation error: a list of what is wrong
            detail = "; ".join(str(e.get("msg", e)) for e in detail)
        raise HTTPException(made.status_code, f"It could not be made: {detail}")
    return approval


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
