"""Changes asked for with an API key, held for a person to approve (`Approval`).

The hold itself happens in `get_principal` (`dependencies.py`), the one place every key request
passes: a key's write runs inside a savepoint, so the key hears at once whether it would work, and
is then undone and kept here. Approving sends it again as the person who approves (the router does
that, through the app itself), so it meets every check a change made in the app meets."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from pydantic import ValidationError
from sqlalchemy import event, func, inspect, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app import api_scopes
from app.enums import ApprovalStatus
from app.models import (
    Account,
    ApiKey,
    Approval,
    BudgetLine,
    Card,
    Category,
    Goal,
    Subscription,
    Tag,
    Transaction,
    TransactionGroup,
    TransactionSplit,
    TransactionTemplate,
    Vendor,
)
from app.schemas.transaction import TransactionResponse
from app.services.notification import NotificationService, data_changed

# sent by `PATCH /approvals/{id}` with a person's edit: their change is tried and undone, never made
DRY_RUN_HEADER = "X-Maalu-Dry-Run"


class ApprovalNotFoundError(Exception):
    pass


# what a change can make along the way, found or created by name
_CREATED = {Category: "category", Vendor: "vendor", Tag: "tag"}


class ChangeWatch:
    """What a held change makes and changes, seen at every flush while it runs and read before it
    is undone: the one transaction it touches is kept as a preview of what approving gives, and a
    category, vendor or tag it would make along the way is named."""

    def __init__(self, db: AsyncSession) -> None:
        self._session = db.sync_session
        self._made: list[Any] = []
        self._changed: list[Any] = []
        self._listener = self._seen
        event.listen(self._session, "after_flush", self._listener)

    def _seen(self, session, _context) -> None:
        self._made += [row for row in session.new if row not in self._made]
        # a row made, then changed in a later flush, is still the one row it made
        self._changed += [
            r for r in session.dirty if r not in self._changed and r not in self._made
        ]

    def stop(self) -> None:
        event.remove(self._session, "after_flush", self._listener)

    def preview(self) -> dict | None:
        """The transaction as approving would leave it; none when several are touched (a bulk
        change), which the details describe instead."""
        rows = [r for r in (*self._made, *self._changed) if isinstance(r, Transaction)]
        # one whose columns were expired (a bulk statement) would need a load, which can't run here
        if len(rows) != 1 or inspect(rows[0]).expired_attributes:
            return None
        try:
            return TransactionResponse.model_validate(rows[0]).model_dump(mode="json")
        except (SQLAlchemyError, ValidationError):  # something not loaded: the details still say it
            return None

    def creates(self) -> list[dict[str, str]]:
        made = [(_CREATED[type(r)], r.name) for r in self._made if type(r) in _CREATED]
        return [{"kind": kind, "name": name} for kind, name in sorted(made)]


class ApprovalDecidedError(Exception):
    """It was already approved or rejected."""


# ids shown by name, for the person deciding (a path parameter or a field of the body)
_NAMED: dict[str, type] = {
    "account_id": Account,
    "to_account_id": Account,
    "repay_account_id": Account,
    "card_id": Card,
    "category_id": Category,
    "parent_id": Category,
    "vendor_id": Vendor,
    "subscription_id": Subscription,
    "goal_id": Goal,
    "tag_id": Tag,
    "group_id": TransactionGroup,
    "template_id": TransactionTemplate,
    "line_id": BudgetLine,
    "from_line_id": BudgetLine,
    "to_line_id": BudgetLine,
    "transaction_id": Transaction,
    "refund_of_id": Transaction,
    "refund_of_split_id": TransactionSplit,
    "transfer_account_id": Account,
    "expense_id": Transaction,
    "income_id": Transaction,
}

# what a field's ids are depends on the route's area: a bare `ids` list (a bulk change, sorting
# categories) and what a merge goes `into_id`
_BY_AREA = {
    "ids": {"transactions": "transaction_id", "categories": "category_id"},
    "into_id": {"categories": "category_id", "tags": "tag_id", "vendors": "vendor_id"},
}


def _named_as(field: str, area: str | None) -> str:
    """The `_NAMED` field a field reads as: a list of ids (`category_ids`, `ids`) as one of them."""
    if field in _BY_AREA:
        return _BY_AREA[field].get(area or "", field)
    return field.removesuffix("s") if field.endswith("_ids") else field


def _label(field: str) -> str:
    return field.removesuffix("_id").replace("_", " ").capitalize()


def _plain(value: Any) -> str:
    if value is None or value == []:
        return "(cleared)"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, list):
        return ", ".join(_plain(v) for v in value)
    if isinstance(value, dict):
        return ", ".join(f"{_label(k)}: {_plain(v)}" for k, v in value.items())
    return str(value)


class ApprovalService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _name(self, user_id: uuid.UUID, field: str, value: Any) -> str:
        model = _NAMED.get(field)
        try:
            row_id = uuid.UUID(str(value))
        except ValueError:
            return _plain(value)
        query = select(model).where(model.id == row_id)
        if model is TransactionSplit:  # an item is the user's when its transaction is
            query = query.join(Transaction).where(Transaction.user_id == user_id)
        else:
            query = query.where(model.user_id == user_id)
        row = await self.db.scalar(query)
        if row is None:
            return f"(not found: {value})"
        if isinstance(row, Transaction):
            what = row.description or "Transaction"
            # as stored, to the cent at least: 12.5000 as 12.50, 12.3456 as it is
            places = max(2, -row.amount.normalize().as_tuple().exponent)
            amount = f"{row.amount:,.{places}f}"
            return f"{what}, {row.currency} {amount} on {row.transaction_date:%d %b %Y}"
        return row.name

    async def _details(
        self,
        user_id: uuid.UUID,
        area: str | None,
        path_params: dict[str, str],
        body: bytes | None,
        *,
        changing: bool,
        clears: frozenset[str] = frozenset(),
    ) -> list[dict[str, str]]:
        fields: list[tuple[str, Any]] = list(path_params.items())
        try:
            sent = json.loads(body) if body else None
        except ValueError:
            sent = None
        if isinstance(sent, dict):
            # a change's null removes something, worth saying; a new row's null is just nothing
            fields += [
                (k, v) for k, v in sent.items() if changing or k in clears or v not in (None, [])
            ]
        elif sent is not None:
            fields.append(("data", sent))
        lines = []
        for field, value in fields:
            named = _named_as(field, area)
            shown = await self._shown(user_id, area, field, value)
            # a list is labelled by what it holds ("Category"), one id by its own name ("Into")
            lines.append(
                {"label": _label(named if field.endswith("ids") else field), "value": shown}
            )
        return lines

    async def _shown(self, user_id: uuid.UUID, area: str | None, field: str, value: Any) -> str:
        """A sent value for the person deciding, its ids by name, inside a nested row (an item, an
        import row) too."""
        named = _named_as(field, area)
        if named in _NAMED and value is not None:
            values = value if isinstance(value, list) else [value]
            return ", ".join([await self._name(user_id, named, v) for v in values])
        if isinstance(value, dict):
            parts = [
                f"{_label(k)}: {await self._shown(user_id, area, k, v)}" for k, v in value.items()
            ]
            return ", ".join(parts)
        if isinstance(value, list) and value:
            return ", ".join([await self._shown(user_id, area, field, v) for v in value])
        return _plain(value)

    async def describe(
        self,
        user_id: uuid.UUID,
        method: str,
        path: str,
        path_params: dict[str, str],
        body: bytes | None,
    ) -> list[dict[str, str]]:
        """What a request sends, one line a field, with names in place of ids."""
        area = api_scopes.area_of(api_scopes.strip_prefix(urlsplit(path).path))
        return await self._details(
            user_id,
            area if isinstance(area, str) else None,
            path_params,
            body,
            changing=method.upper() in ("PATCH", "PUT"),
            # posting a planned transaction keeps what is left null, but its time: a null clears it
            clears=frozenset({"transaction_time"} if urlsplit(path).path.endswith("/post") else ()),
        )

    async def hold(
        self,
        user_id: uuid.UUID,
        key: ApiKey,
        *,
        method: str,
        path: str,
        title: str,
        details: list[dict[str, str]],
        content_type: str | None,
        body: bytes | None,
        preview: dict | None = None,
        creates: list[dict[str, str]] | None = None,
    ) -> Approval:
        approval = Approval(
            user_id=user_id,
            key=key,
            method=method,
            path=path,
            title=title,
            details=details,
            content_type=content_type,
            body=body or None,
            preview=preview,
            creates=creates or [],
        )
        self.db.add(approval)
        await self._commit(user_id)  # kept: the request goes on to fail with HeldForApproval
        return approval

    async def revise(
        self,
        user_id: uuid.UUID,
        approval_id: uuid.UUID,
        *,
        body: bytes,
        details: list[dict[str, str]],
        preview: dict | None,
        creates: list[dict[str, str]],
    ) -> Approval:
        """Replaces what a waiting request will send with the person's edit, already tried. It
        still waits: only approving makes it."""
        moved = await self.db.execute(
            update(Approval)
            .where(Approval.id == approval_id, *self._pending(user_id))
            .values(
                body=body,
                content_type="application/json",
                details=details,
                preview=preview,
                creates=creates,
            )
            .execution_options(synchronize_session=False)
        )
        approval = await self.get(user_id, approval_id)
        if moved.rowcount == 0:
            raise ApprovalDecidedError
        return approval

    async def get(self, user_id: uuid.UUID, approval_id: uuid.UUID) -> Approval:
        approval = await self.db.scalar(
            select(Approval)
            .where(Approval.id == approval_id, Approval.user_id == user_id)
            .execution_options(populate_existing=True)
        )
        if approval is None:
            raise ApprovalNotFoundError
        return approval

    async def own(self, key_id: uuid.UUID, approval_id: uuid.UUID) -> Approval:
        """One request this key made (a key never reaches another's)."""
        approval = await self.db.scalar(
            select(Approval)
            .where(Approval.id == approval_id, Approval.api_key_id == key_id)
            .execution_options(populate_existing=True)
        )
        if approval is None:
            raise ApprovalNotFoundError
        return approval

    async def set_aside(self, user_id: uuid.UUID, approval_id: uuid.UUID) -> Approval:
        """Marks a waiting request replaced, committed before it is asked again, so it can no
        longer be approved meanwhile (and is refused if it just was)."""
        approval = await self._decide(user_id, approval_id, ApprovalStatus.REPLACED)
        await self._commit(user_id)
        return approval

    async def _commit(self, user_id: uuid.UUID) -> None:
        """Commits, then tells the notifications the data changed. Told before the commit, a look
        starting in between would read the old data and note itself done for minutes."""
        await self.db.commit()
        data_changed(user_id)

    def _pending(self, user_id: uuid.UUID):
        return (Approval.user_id == user_id, Approval.status == ApprovalStatus.PENDING)

    async def list_pending(
        self, user_id: uuid.UUID, *, limit: int | None = None, offset: int = 0
    ) -> list[Approval]:
        stmt = (
            select(Approval)
            .where(*self._pending(user_id))
            .order_by(Approval.created_at.desc(), Approval.id)
            .limit(limit)
            .offset(offset)
        )
        return list((await self.db.scalars(stmt)).all())

    def _asked_by(self, key_id: uuid.UUID, status: ApprovalStatus | None):
        return (Approval.api_key_id == key_id, *([Approval.status == status] if status else []))

    async def list_for_key(
        self,
        key_id: uuid.UUID,
        *,
        status: ApprovalStatus | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Approval]:
        """What one key asked for, decided or not, newest first."""
        stmt = (
            select(Approval)
            .where(*self._asked_by(key_id, status))
            .order_by(Approval.created_at.desc(), Approval.id)
            .limit(limit)
            .offset(offset)
        )
        return list((await self.db.scalars(stmt)).all())

    async def count_for_key(
        self, key_id: uuid.UUID, *, status: ApprovalStatus | None = None
    ) -> int:
        stmt = select(func.count()).select_from(Approval).where(*self._asked_by(key_id, status))
        return await self.db.scalar(stmt) or 0

    async def count_pending(self, user_id: uuid.UUID) -> int:
        stmt = select(func.count()).select_from(Approval).where(*self._pending(user_id))
        return await self.db.scalar(stmt) or 0

    async def _decide(
        self, user_id: uuid.UUID, approval_id: uuid.UUID, to: ApprovalStatus
    ) -> Approval:
        """Moves a pending one to `to`, refusing one already decided, so two clicks (or two
        devices) can never both make it."""
        moved = await self.db.execute(
            update(Approval)
            .where(Approval.id == approval_id, *self._pending(user_id))
            .values(status=to, decided_at=datetime.now(UTC))
            .execution_options(synchronize_session=False)
        )
        approval = await self.db.scalar(
            select(Approval)
            .where(Approval.id == approval_id, Approval.user_id == user_id)
            .execution_options(populate_existing=True)
        )
        if approval is None:
            raise ApprovalNotFoundError
        if moved.rowcount == 0:
            raise ApprovalDecidedError
        await NotificationService(self.db).drop_approval_notices(user_id, [approval_id])
        return approval

    async def claim(self, user_id: uuid.UUID, approval_id: uuid.UUID) -> Approval:
        """Marks it approved and commits before it is sent again, so a second approve that comes in
        meanwhile is refused instead of making it twice."""
        approval = await self._decide(user_id, approval_id, ApprovalStatus.APPROVED)
        await self._commit(user_id)
        return approval

    async def reopen(self, approval: Approval) -> None:
        """Sending it again failed (the data changed since it was asked for): it waits again, so
        the person can put things right and approve, or reject it. Committed here, because the
        request is about to fail with the reason."""
        approval.status = ApprovalStatus.PENDING
        approval.decided_at = None
        await self._commit(approval.user_id)  # its notice was taken away: the next look remakes it

    async def reject(self, user_id: uuid.UUID, approval_id: uuid.UUID) -> Approval:
        approval = await self._decide(user_id, approval_id, ApprovalStatus.REJECTED)
        await self._commit(user_id)
        return approval


class TriedOut(Exception):  # noqa: N818 - not an error: a person's edit was tried and undone
    """Raised once a person's edit has been tried: the API answers with what it would do."""

    def __init__(self, result: dict) -> None:
        self.result = result


class HeldForApproval(Exception):  # noqa: N818 - not an error: the key's change waits
    """Raised once a key's change is held: the API answers 202 with the approval."""

    def __init__(self, approval: Approval) -> None:
        self.approval = approval
