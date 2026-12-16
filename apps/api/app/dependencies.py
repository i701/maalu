import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import api_scopes, rate_limit
from app.database import get_db, get_session_factory
from app.models import ApiKey, User, UserSession
from app.services import (
    AccountService,
    ApiKeyService,
    ApprovalService,
    AttachmentService,
    AvailableService,
    BackupService,
    BankConnectionService,
    BankLedgerService,
    BudgetService,
    CardService,
    CategoryService,
    ChangeWatch,
    DashboardService,
    GoalService,
    GroupService,
    HeldForApproval,
    ImportService,
    LinkService,
    NotificationService,
    SalarySplitService,
    SessionService,
    StatsService,
    SubscriptionCandidateService,
    SubscriptionService,
    TagService,
    TemplateService,
    TransactionService,
    TransferLinkService,
    TriedOut,
    UserService,
    VendorService,
)
from app.services.api_key import KEY_PREFIX
from app.services.approval import DRY_RUN_HEADER

# scope="function": the session commits (or rolls back) as soon as the route returns, **before** the
# response is sent. Without it FastAPI runs the code after `yield` once the response has gone, so a
# client that refetches the moment it hears back (the web app does, after every mutation) can read
# the old data, and a failed commit would never reach the client at all.
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]
SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_api_key_service(db: DbSession) -> ApiKeyService:
    return ApiKeyService(db)


def get_approval_service(db: DbSession) -> ApprovalService:
    return ApprovalService(db)


def get_user_service(db: DbSession) -> UserService:
    return UserService(db)


def get_session_service(db: DbSession) -> SessionService:
    return SessionService(db)


def get_transaction_service(db: DbSession) -> TransactionService:
    return TransactionService(db)


def get_salary_split_service(db: DbSession) -> SalarySplitService:
    return SalarySplitService(db)


def get_available_service(db: DbSession) -> AvailableService:
    return AvailableService(db)


def get_dashboard_service(db: DbSession) -> DashboardService:
    return DashboardService(db)


def get_vendor_service(db: DbSession) -> VendorService:
    return VendorService(db)


def get_budget_service(db: DbSession) -> BudgetService:
    return BudgetService(db)


def get_stats_service(db: DbSession) -> StatsService:
    return StatsService(db)


def get_goal_service(db: DbSession) -> GoalService:
    return GoalService(db)


def get_category_service(db: DbSession) -> CategoryService:
    return CategoryService(db)


def get_account_service(db: DbSession) -> AccountService:
    return AccountService(db)


def get_subscription_service(db: DbSession) -> SubscriptionService:
    return SubscriptionService(db)


def get_subscription_candidate_service(db: DbSession) -> SubscriptionCandidateService:
    return SubscriptionCandidateService(db)


def get_card_service(db: DbSession) -> CardService:
    return CardService(db)


def get_tag_service(db: DbSession) -> TagService:
    return TagService(db)


def get_attachment_service(db: DbSession) -> AttachmentService:
    return AttachmentService(db)


def get_group_service(db: DbSession) -> GroupService:
    return GroupService(db)


def get_import_service(db: DbSession) -> ImportService:
    return ImportService(db)


def get_bank_connection_service(db: DbSession) -> BankConnectionService:
    return BankConnectionService(db)


def get_bank_ledger_service(db: DbSession) -> BankLedgerService:
    return BankLedgerService(db)


def get_notification_service(db: DbSession) -> NotificationService:
    return NotificationService(db)


def get_transfer_link_service(db: DbSession) -> TransferLinkService:
    return TransferLinkService(db)


def get_link_service(db: DbSession) -> LinkService:
    return LinkService(db)


def get_backup_service(db: DbSession) -> BackupService:
    return BackupService(db)


def get_template_service(db: DbSession) -> TemplateService:
    return TemplateService(db)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]
SessionServiceDep = Annotated[SessionService, Depends(get_session_service)]
TransactionServiceDep = Annotated[TransactionService, Depends(get_transaction_service)]
VendorServiceDep = Annotated[VendorService, Depends(get_vendor_service)]
BudgetServiceDep = Annotated[BudgetService, Depends(get_budget_service)]
StatsServiceDep = Annotated[StatsService, Depends(get_stats_service)]
AvailableServiceDep = Annotated[AvailableService, Depends(get_available_service)]
DashboardServiceDep = Annotated[DashboardService, Depends(get_dashboard_service)]
GoalServiceDep = Annotated[GoalService, Depends(get_goal_service)]
SalarySplitServiceDep = Annotated[SalarySplitService, Depends(get_salary_split_service)]
CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]
AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]
SubscriptionServiceDep = Annotated[SubscriptionService, Depends(get_subscription_service)]
SubscriptionCandidateServiceDep = Annotated[
    SubscriptionCandidateService, Depends(get_subscription_candidate_service)
]
CardServiceDep = Annotated[CardService, Depends(get_card_service)]
TagServiceDep = Annotated[TagService, Depends(get_tag_service)]
TemplateServiceDep = Annotated[TemplateService, Depends(get_template_service)]
AttachmentServiceDep = Annotated[AttachmentService, Depends(get_attachment_service)]
GroupServiceDep = Annotated[GroupService, Depends(get_group_service)]
ImportServiceDep = Annotated[ImportService, Depends(get_import_service)]
BankConnectionServiceDep = Annotated[BankConnectionService, Depends(get_bank_connection_service)]
BankLedgerServiceDep = Annotated[BankLedgerService, Depends(get_bank_ledger_service)]
NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]
TransferLinkServiceDep = Annotated[TransferLinkService, Depends(get_transfer_link_service)]
LinkServiceDep = Annotated[LinkService, Depends(get_link_service)]
BackupServiceDep = Annotated[BackupService, Depends(get_backup_service)]


ApiKeyServiceDep = Annotated[ApiKeyService, Depends(get_api_key_service)]
ApprovalServiceDep = Annotated[ApprovalService, Depends(get_approval_service)]


@dataclass
class Principal:
    """Who is asking: a person with a signed-in session, or an API key (never both)."""

    user: User
    session: UserSession | None = None
    key: ApiKey | None = None


async def get_principal(
    request: Request,
    token: Annotated[str, Depends(oauth2_scheme)],
    sessions: SessionServiceDep,
    keys: ApiKeyServiceDep,
    db: DbSession,
) -> AsyncIterator[Principal]:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Invalid or expired session",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if token.startswith(KEY_PREFIX):
        found = await keys.authenticate(token, request.client.host if request.client else None)
        if found is None:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                "Invalid, expired or deleted API key",
                headers={"WWW-Authenticate": "Bearer"},
            )
        key, user = found
        rate_limit.check_api_key(key.id)
        path = api_scopes.strip_prefix(request.url.path)
        if not api_scopes.allowed(set(key.scopes), request.method, path):
            need = api_scopes.required_scope(request.method, path)
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"This API key does not have the permission {need}"
                if need
                else "API keys cannot use this route",
            )
        principal = Principal(user=user, key=key)
    else:
        signed_in = await sessions.authenticate(token)
        if signed_in is None:
            raise unauthorized
        principal = Principal(user=signed_in[1], session=signed_in[0])
        path = api_scopes.strip_prefix(request.url.path)
    # A key never changes anything by itself, and a person editing what a key asked for tries
    # their version first (DRY_RUN_HEADER, sent by `PATCH /approvals/{id}`). Either way the change
    # runs inside a savepoint, so a 422 or 409 comes back as usual, and is then undone: a key's is
    # kept for a person to approve, a try answers with what it would do. An error in the route
    # never gets past the yield.
    dry_run = principal.key is None and request.headers.get(DRY_RUN_HEADER) == "1"
    held = api_scopes.is_held(request.method, path)
    # only a change a key could have asked for is tried; anything else (deciding on a request,
    # which commits) would be made for real behind a "tried" answer
    if dry_run and held and not api_scopes.area_of(path):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{DRY_RUN_HEADER} cannot be used here")
    if not ((principal.key is not None or dry_run) and held):
        yield principal
        return
    savepoint = await db.begin_nested()
    watch = ChangeWatch(db)
    yield principal
    preview, creates = watch.preview(), watch.creates()  # before the rows are undone
    watch.stop()
    await savepoint.rollback()
    service = ApprovalService(db)
    query = request.url.query
    full_path = request.url.path + (f"?{query}" if query else "")
    body = await request.body()
    details = await service.describe(
        principal.user.id, request.method, full_path, dict(request.path_params), body
    )
    if principal.key is None:
        raise TriedOut({"details": details, "preview": preview, "creates": creates})
    route = request.scope.get("route")
    approval = await service.hold(
        principal.user.id,
        principal.key,
        method=request.method,
        path=full_path,
        title=(route.summary or route.name.replace("_", " ")).capitalize()
        if route
        else request.method,
        details=details,
        content_type=request.headers.get("content-type"),
        body=body,
        preview=preview,
        creates=creates,
    )
    raise HeldForApproval(approval)


# scope="function": a key's held change is undone and kept when the route returns, before get_db
# commits (see get_principal)
PrincipalDep = Annotated[Principal, Depends(get_principal, scope="function")]


async def get_current_user(principal: PrincipalDep) -> User:
    return principal.user


async def get_current_session(principal: PrincipalDep) -> UserSession:
    """For what only a person signed in may do (sessions, password, two-factor, the keys): an API
    key is refused here whatever permissions it holds."""
    if principal.session is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "This needs a signed-in session, not an API key"
        )
    return principal.session


CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentSession = Annotated[UserSession, Depends(get_current_session)]


async def get_current_user_id(user: CurrentUser) -> uuid.UUID:
    return user.id


CurrentUserId = Annotated[uuid.UUID, Depends(get_current_user_id)]
