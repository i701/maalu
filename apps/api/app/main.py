from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import api_scopes
from app.config import settings
from app.rate_limit import RateLimitedError
from app.routers import (
    account,
    api_key,
    approval,
    attachment,
    auth,
    backup,
    bank_connection,
    budget,
    card,
    category,
    currency,
    email,
    goal,
    group,
    imports,
    meta,
    notification,
    place,
    salary,
    stats,
    subscription,
    tag,
    template,
    transaction,
    transfer_link,
    vendor,
)
from app.schemas import ApprovalResponse
from app.services import HeldForApproval, TriedOut
from app.services.approval import DRY_RUN_HEADER


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, debug=settings.debug)

    @app.exception_handler(RateLimitedError)
    async def rate_limited(_: Request, exc: RateLimitedError) -> JSONResponse:
        return JSONResponse(
            {"detail": exc.message},
            status_code=429,
            headers={"Retry-After": str(exc.retry_after)},
        )

    @app.exception_handler(HeldForApproval)
    async def held(_: Request, exc: HeldForApproval) -> JSONResponse:
        data = ApprovalResponse.model_validate(exc.approval).model_dump(mode="json")
        return JSONResponse(data, status_code=202)

    @app.exception_handler(TriedOut)
    async def tried(_: Request, exc: TriedOut) -> JSONResponse:
        # the header says it was only tried: `PATCH /approvals/{id}` refuses an answer without it
        return JSONResponse(exc.result, headers={DRY_RUN_HEADER: "done"})

    @app.get("/health", tags=["meta"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(meta.router, prefix="/api/v1")
    app.include_router(api_key.router, prefix="/api/v1")
    app.include_router(api_key.whoami_router, prefix="/api/v1")
    app.include_router(approval.router, prefix="/api/v1")
    # before the transactions router: its fixed paths must not be read as a transaction id
    app.include_router(transfer_link.router, prefix="/api/v1")
    app.include_router(transaction.router, prefix="/api/v1")
    app.include_router(account.router, prefix="/api/v1")
    app.include_router(stats.router, prefix="/api/v1")
    app.include_router(goal.router, prefix="/api/v1")
    app.include_router(salary.router, prefix="/api/v1")
    app.include_router(budget.router, prefix="/api/v1")
    app.include_router(category.router, prefix="/api/v1")
    app.include_router(card.router, prefix="/api/v1")
    app.include_router(email.router, prefix="/api/v1")
    app.include_router(tag.router, prefix="/api/v1")
    app.include_router(template.router, prefix="/api/v1")
    app.include_router(vendor.router, prefix="/api/v1")
    app.include_router(subscription.router, prefix="/api/v1")
    app.include_router(currency.router, prefix="/api/v1")
    app.include_router(backup.router, prefix="/api/v1")
    app.include_router(attachment.router, prefix="/api/v1")
    app.include_router(group.router, prefix="/api/v1")
    app.include_router(imports.router, prefix="/api/v1")
    app.include_router(bank_connection.router, prefix="/api/v1")
    app.include_router(notification.router, prefix="/api/v1")
    app.include_router(place.router, prefix="/api/v1")
    _declare_held(app)
    return app


def _declare_held(app: FastAPI) -> None:
    """Says in the schema what a key gets instead of the usual answer on every route that holds
    its change (`get_principal`), so a client made from the schema expects the 202."""
    held = {
        "description": "Made with an API key: held until a person approves it in Maalu",
        "content": {
            "application/json": {"schema": {"$ref": "#/components/schemas/ApprovalResponse"}}
        },
    }
    plain = app.openapi

    def openapi() -> dict[str, Any]:
        schema = plain()  # built once and kept by FastAPI; marking it again changes nothing
        for path, operations in schema["paths"].items():
            short = api_scopes.strip_prefix(path)
            for method, operation in operations.items():
                if api_scopes.area_of(short) and api_scopes.is_held(method, short):
                    operation["responses"].setdefault("202", held)
        return schema

    app.openapi = openapi
