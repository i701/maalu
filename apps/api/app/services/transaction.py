import math
import uuid
from collections import Counter
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_EVEN, Decimal

from sqlalchemy import and_, case, exists, func, literal, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.allocation import allocate_base
from app.budget_period import (
    period_bounds,
    period_label,
    period_start,
    previous_period_start,
)
from app.enums import ADJUSTMENT_LABEL, CardKind, CategoryKind, PaymentMethod, TransactionType
from app.export import EXPORT_LIMIT, build_workbook
from app.models import (
    Account,
    BankEntry,
    Card,
    Category,
    Subscription,
    Tag,
    Transaction,
    TransactionSplit,
    User,
    Vendor,
)
from app.schemas import (
    MAX_SELECT_ALL,
    BulkResult,
    BulkSkipped,
    BulkUpdate,
    CategoryMonthRow,
    CategoryMonths,
    CategoryTotal,
    CategoryTotals,
    PlaceTotal,
    PostPlanned,
    SplitInput,
    TagMatch,
    TransactionCreate,
    TransactionTotals,
    TransactionUpdate,
)
from app.services import notification
from app.services.account import AccountCurrencyMismatchError, AccountNotFoundError
from app.services.budget import start_day_for
from app.services.category import CategoryService, normalize_name
from app.services.errors import BankHeldError, TransactionNotPlannedError, TransactionRuleError
from app.services.group import GroupService
from app.services.money import BASE_AMOUNT_QUANTUM, price_in_base
from app.services.subscription import SubscriptionNotFoundError
from app.services.tag import TagService
from app.services.vendor import VendorNotFoundError, VendorService

# Transfers have no payment method of their own; this fills the required column.
TRANSFER_PAYMENT_METHOD = PaymentMethod.OTHER

# Changing any of these means the money fields have to be recomputed.
SPOT_DEGREES = 0.0009  # places closer than this to a spot's middle (about 100 m) are the same spot
COORDINATE = Decimal("0.000001")

MONEY_KEYS = {
    "type",
    "amount",
    "currency",
    "exchange_rate",
    "account_id",
    "to_account_id",
    "to_amount",
}


def _not_applicable(t: Transaction, data: BulkUpdate) -> str:
    """Why nothing in a bulk update could be applied to this transaction."""
    if t.type is TransactionType.TRANSFER:
        return "A transfer has no category, vendor or payment method"
    if data.category and t.splits and not (data.vendor_name or data.payment_method):
        return "A split transaction takes its category from its items"
    if data.category and t.refund_of_id and not (data.vendor_name or data.payment_method):
        return "A refund takes its category from the purchase"
    if data.category and Decimal(str(getattr(t, "refunded_amount", 0) or 0)) > 0:
        return "A purchase with refunds keeps its category"
    return "Nothing to change"


DEFAULT_MONTHS = 12
MAX_MONTHS = 36


def _shift_months(on: date, months: int) -> date:
    index = on.year * 12 + (on.month - 1) + months
    return date(index // 12, index % 12 + 1, 1)


def _months_between(first: date, last: date) -> list[str]:
    """Every calendar month from the one `first` is in to the one `last` is in, as "YYYY-MM"."""
    months, current = [], first.replace(day=1)
    while current <= last:
        months.append(f"{current.year:04d}-{current.month:02d}")
        current = _shift_months(current, 1)
    return months


def _bank_refusal(t: Transaction, facts: frozenset[tuple], what: str) -> BankHeldError:
    """The refusal of a change to a bank's facts, naming the linked account it is about."""
    ids = {fact[0] for fact in facts}
    account = next((a for a in (t.account, t.to_account) if a is not None and a.id in ids), None)
    if account is None:
        return BankHeldError(f"This comes from your bank: {what}")
    bank = (account.linked_bank or "the bank").upper()
    return BankHeldError(f'"{account.name}" takes its transactions from {bank}: {what}')


class TransactionService:
    """Business logic for transactions. Knows nothing about HTTP."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.vendors = VendorService(db)
        self.categories = CategoryService(db)
        self.tags = TagService(db)

    async def _resolve_vendor(
        self, user_id: uuid.UUID, vendor_id: uuid.UUID | None, vendor_name: str | None
    ) -> Vendor | None:
        if vendor_id is not None:
            vendor = await self.vendors.get(user_id, vendor_id)
            if vendor is None:
                raise VendorNotFoundError
            return vendor
        if vendor_name is not None:
            return await self.vendors.get_or_create(user_id, vendor_name)
        return None

    async def _resolve_subscription(
        self, user_id: uuid.UUID, subscription_id: uuid.UUID | None
    ) -> Subscription | None:
        if subscription_id is None:
            return None
        stmt = select(Subscription).where(
            Subscription.id == subscription_id, Subscription.user_id == user_id
        )
        subscription = await self.db.scalar(stmt)
        if subscription is None:
            raise SubscriptionNotFoundError
        return subscription

    async def _resolve_account(
        self,
        user_id: uuid.UUID,
        account_id: uuid.UUID | None,
        *,
        keep_archived: bool = False,
    ) -> Account | None:
        """`keep_archived` lets a transaction stay in an account that was archived after it."""
        if account_id is None:
            return None
        stmt = select(Account).where(Account.id == account_id, Account.user_id == user_id)
        account = await self.db.scalar(stmt)
        if account is None:
            raise AccountNotFoundError
        if account.archived_at is not None and not keep_archived:
            raise TransactionRuleError(f'"{account.name}" is archived. Unarchive it to use it')
        return account

    async def _resolve_card(self, user_id: uuid.UUID, card_id: uuid.UUID | None) -> Card | None:
        if card_id is None:
            return None
        card = await self.db.scalar(select(Card).where(Card.id == card_id, Card.user_id == user_id))
        if card is None:
            raise TransactionRuleError("Card not found")
        return card

    @staticmethod
    def _card_method(card: Card) -> PaymentMethod:
        """How a purchase with this card is paid, unless the user says otherwise."""
        return (
            PaymentMethod.CREDIT_CARD if card.kind is CardKind.CREDIT else PaymentMethod.DEBIT_CARD
        )

    async def base_currency(self, user_id: uuid.UUID) -> str:
        return await self._base_currency(user_id)

    async def _base_currency(self, user_id: uuid.UUID) -> str:
        user = await self.db.get(User, user_id)
        assert user is not None
        return user.base_currency

    @staticmethod
    def _money_fields(
        *,
        transaction_type: TransactionType,
        amount: Decimal,
        currency: str | None,
        exchange_rate: Decimal | None,
        account: Account | None,
        to_account: Account | None,
        to_amount: Decimal | None,
        base: str,
    ) -> dict:
        """Work out currency, rate, base amount (and to_amount for transfers) for a transaction.

        - income/expense: with an account, the account's currency is used (a different one is
          rejected); the rate is entered manually when the currency isn't the base currency.
        - transfer: the amount leaves the source account in its currency and is valued with that
          account's own rate, so the user never types a rate. Between two accounts in different
          currencies they say how much arrived (`to_amount`) instead.
        """
        if transaction_type is TransactionType.TRANSFER:
            if account is None or to_account is None:
                raise TransactionRuleError("A transfer needs a from-account and a to-account")
            if account.id == to_account.id:
                raise TransactionRuleError("Choose two different accounts")
            if to_account.currency == account.currency:
                received = amount
            elif to_amount is None:
                raise TransactionRuleError(
                    f"Enter the amount received in {to_account.currency} "
                    f"(the accounts use different currencies)"
                )
            else:
                received = to_amount
            return {
                "currency": account.currency,
                "exchange_rate": account.exchange_rate,
                "base_amount": (amount * account.exchange_rate).quantize(BASE_AMOUNT_QUANTUM),
                "to_amount": received,
            }

        if account is not None:
            if currency and currency != account.currency:
                raise AccountCurrencyMismatchError(account.currency)
            currency = account.currency  # a transaction in an account uses its currency
        currency = currency or base
        rate, base_amount = price_in_base(amount, currency, exchange_rate, base)
        return {
            "currency": currency,
            "exchange_rate": rate,
            "base_amount": base_amount,
            "to_amount": None,
        }

    async def _build_splits(
        self, user_id: uuid.UUID, splits: list[SplitInput]
    ) -> list[TransactionSplit]:
        resolved: dict[str, Category] = {}
        lines = []
        for position, s in enumerate(splits):
            if s.category not in resolved:
                resolved[s.category] = await self.categories.get_or_create(user_id, s.category)
            lines.append(
                TransactionSplit(
                    position=position,
                    name=s.name,
                    quantity=s.quantity,
                    category_ref=resolved[s.category],
                    amount=s.amount,
                    tax_amount=s.tax_amount,
                )
            )
        return lines

    # --- Refunds ------------------------------------------------------------------------------

    async def _refund_original(self, user_id: uuid.UUID, original_id: uuid.UUID) -> Transaction:
        """The purchase a refund is for: one of your posted, live expenses."""
        stmt = select(Transaction).where(
            Transaction.id == original_id,
            Transaction.user_id == user_id,
            Transaction.live(),
            Transaction.planned.is_(False),
            Transaction.adjustment.is_(False),
            Transaction.type == TransactionType.EXPENSE,
        )
        original = await self.db.scalar(stmt)
        if original is None:
            raise TransactionRuleError(
                "That purchase can't be refunded: it is not one of your expenses"
            )
        return original

    @staticmethod
    def _refund_parts(
        original: Transaction, inputs: list[SplitInput] | None
    ) -> tuple[Category | None, list[TransactionSplit]]:
        """A refund's category, or its item lines. A purchase without items is refunded in its own
        category; one with items is refunded item by item, each line taking that item's name and
        category, so the money is taken off the right categories."""
        if not original.splits:
            if inputs:
                raise TransactionRuleError("This purchase has no items to refund one by one")
            return original.category_ref, []
        if not inputs:
            raise TransactionRuleError("Choose which items are being refunded")
        by_id = {s.id: s for s in original.splits}
        lines = []
        for position, s in enumerate(inputs):
            item = by_id.get(s.refund_of_split_id) if s.refund_of_split_id else None
            if item is None:
                raise TransactionRuleError("Name the item of the purchase that each line refunds")
            lines.append(
                TransactionSplit(
                    position=position,
                    name=item.name,
                    quantity=s.quantity,
                    category_ref=item.category_ref,
                    amount=s.amount,
                    tax_amount=s.tax_amount,
                    refund_of_split_id=item.id,
                )
            )
        return None, lines

    async def _refunded(self, original_id: uuid.UUID, exclude: uuid.UUID | None) -> Decimal:
        """What the live refunds of a purchase gave back, leaving out the refund `exclude`."""
        stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.refund_of_id == original_id, Transaction.deleted_at.is_(None)
        )
        if exclude is not None:
            stmt = stmt.where(Transaction.id != exclude)
        return Decimal(str(await self.db.scalar(stmt) or 0))

    async def _refunded_on_item(self, item_id: uuid.UUID, exclude: uuid.UUID | None) -> Decimal:
        stmt = (
            select(func.coalesce(func.sum(TransactionSplit.amount), 0))
            .join(Transaction, Transaction.id == TransactionSplit.transaction_id)
            .where(TransactionSplit.refund_of_split_id == item_id, Transaction.deleted_at.is_(None))
        )
        if exclude is not None:
            stmt = stmt.where(Transaction.id != exclude)
        return Decimal(str(await self.db.scalar(stmt) or 0))

    async def _check_refund(
        self,
        original: Transaction,
        *,
        amount: Decimal,
        currency: str,
        lines: list[TransactionSplit],
        exclude: uuid.UUID | None = None,
    ) -> None:
        """A refund can give back no more than is left of the purchase (or of each item), in the
        purchase's currency. `exclude` is the refund being changed, so it does not count twice."""
        if currency != original.currency:
            raise TransactionRuleError(
                f"A refund must be in the currency of the purchase ({original.currency})"
            )
        if original.splits:
            seen: set[uuid.UUID] = set()
            for line in lines:
                item_id = line.refund_of_split_id
                if item_id in seen:
                    raise TransactionRuleError("An item can be refunded only once in one refund")
                seen.add(item_id)
                item = next(s for s in original.splits if s.id == item_id)
                left = item.amount - await self._refunded_on_item(item_id, exclude)
                if line.amount > left:
                    raise TransactionRuleError(
                        f'Only {left:,.2f} of "{item.name}" is left to refund'
                    )
            return
        left = original.amount - await self._refunded(original.id, exclude)
        if amount > left:
            raise TransactionRuleError(f"Only {left:,.2f} of this purchase is left to refund")

    async def _link_refund(
        self,
        transaction: Transaction,
        original_id: uuid.UUID,
        new_type: TransactionType,
        changes: dict,
        data: TransactionUpdate,
    ) -> Transaction:
        """Turn existing income into a refund of a purchase. It keeps its own date, amount, account,
        rate and notes; it takes the purchase's category (a purchase with items is refunded item
        by item, so `splits` must name the items and add up to the amount). The money then counts
        as spending taken back, not as income. The room left in the purchase and the currency are
        checked with the other refund rules at the end of `update`."""
        if transaction.type is not TransactionType.INCOME or new_type is not TransactionType.INCOME:
            raise TransactionRuleError("Only income can be a refund")
        if transaction.adjustment:
            raise TransactionRuleError("A balance adjustment can't be a refund")
        if transaction.category_is_salary:
            raise TransactionRuleError("Salary can't be linked to a purchase: it is not a refund")
        if original_id == transaction.id:
            raise TransactionRuleError("A transaction can't be a refund of itself")
        original = await self._refund_original(transaction.user_id, original_id)
        name = changes.pop("category", None)
        if (
            name is not None
            and not original.splits
            and normalize_name(name) != normalize_name(original.category)
        ):
            raise TransactionRuleError("A refund takes its category from the purchase")
        changes.pop("splits", None)  # replaced below by the purchase's items, or by none
        category_ref, lines = self._refund_parts(original, data.splits)
        transaction.splits = lines
        if category_ref is not None:
            transaction.category_ref = category_ref
        transaction.refund_of = original
        return original

    async def refund_candidates(
        self,
        user_id: uuid.UUID,
        income: Transaction,
        *,
        q: str | None = None,
        limit: int = 20,
    ) -> list[Transaction]:
        """Purchases this income could be a refund of: your posted expenses in the income's
        currency, on or before its date, with at least that much left to refund. The most likely
        first: the same amount, then the same vendor, then the most recent."""
        left = Transaction.amount - Transaction.refunded_amount
        conditions = [
            Transaction.user_id == user_id,
            Transaction.live(),
            Transaction.planned.is_(False),
            Transaction.adjustment.is_(False),
            Transaction.type == TransactionType.EXPENSE,
            Transaction.currency == income.currency,
            Transaction.transaction_date <= income.transaction_date,
            Transaction.id != income.id,
            left >= income.amount,
        ]
        if q and q.strip():
            term = q.strip()
            conditions.append(
                or_(
                    Transaction.description.icontains(term, autoescape=True),
                    Transaction.vendor.has(Vendor.name.icontains(term, autoescape=True)),
                    Transaction.category_ref.has(Category.name.icontains(term, autoescape=True)),
                )
            )
        same_vendor = (
            case((Transaction.vendor_id == income.vendor_id, 0), else_=1)
            if income.vendor_id
            else literal(1)
        )
        stmt = (
            select(Transaction)
            .where(*conditions)
            .order_by(
                case((Transaction.amount == income.amount, 0), else_=1),
                same_vendor,
                Transaction.transaction_date.desc(),
                Transaction.created_at.desc(),
            )
            .limit(limit)
        )
        return list((await self.db.scalars(stmt)).all())

    @staticmethod
    def _same_lines(existing: list[TransactionSplit], new: list[SplitInput] | None) -> bool:
        """Whether a purchase's items are being sent back unchanged."""
        if not new or len(new) != len(existing):
            return False
        return all(
            (e.name, e.quantity, e.category, e.amount, e.tax_amount)
            == (n.name, n.quantity, n.category, n.amount, n.tax_amount)
            for e, n in zip(existing, new, strict=True)
        )

    @staticmethod
    def _has_refunds(transaction: Transaction) -> bool:
        """Whether live refunds give back part of this purchase (loaded with the row)."""
        return Decimal(str(getattr(transaction, "refunded_amount", 0) or 0)) > 0

    @staticmethod
    def _check_location(transaction: Transaction) -> None:
        """Both coordinates or neither, and a name only with them. A blank name is no name."""
        if (transaction.latitude is None) != (transaction.longitude is None):
            raise TransactionRuleError("Give both a latitude and a longitude, or neither")
        if transaction.place is not None and not transaction.place.strip():
            transaction.place = None
        if transaction.place and transaction.latitude is None:
            raise TransactionRuleError("A place needs its coordinates")

    @staticmethod
    def _check_salary(transaction: Transaction) -> None:
        """The default Salary category is for income only: pay is never spending or a transfer."""
        if transaction.type is TransactionType.INCOME:
            return
        categories = [transaction.category_ref, *(s.category_ref for s in transaction.splits)]
        if any(c is not None and c.is_salary for c in categories):
            raise TransactionRuleError("The Salary category is only for income")

    @staticmethod
    def _check_splits(transaction: Transaction) -> None:
        """If the transaction is split, its lines must add up to the amount, and its own category
        follows the biggest line so category filters and the list keep working."""
        if not transaction.splits:
            return
        total = sum((s.amount for s in transaction.splits), Decimal(0))
        if total != transaction.amount:
            raise TransactionRuleError(
                f"The items add up to {total:,} but the total is {transaction.amount:,}"
            )
        transaction.category_ref = max(transaction.splits, key=lambda s: s.amount).category_ref

    async def create_adjustment(
        self,
        user_id: uuid.UUID,
        account: Account,
        *,
        new_balance: Decimal | None,
        amount: Decimal | None,
        day: date,
        note: str | None,
    ) -> Transaction:
        """Make `account` match its bank: record the difference as an income (the balance was too
        low) or an expense (too high) that moves the balance but is not income or spending in any
        report. With `new_balance` the difference is worked out from the balance now; with `amount`
        it is the amount (negative takes money away)."""
        if account.archived_at is not None:
            raise TransactionRuleError(f'"{account.name}" is archived. Unarchive it to use it')
        if new_balance is not None:
            from app.services.account import AccountService

            current = (await AccountService(self.db).present([account]))[0].balance
            difference = new_balance - current
        else:
            assert amount is not None
            difference = amount
        if difference == 0:
            raise TransactionRuleError("The balance already matches: there is nothing to adjust")
        if account.bank_holds(day):
            bank = (account.linked_bank or "the bank").upper()
            raise BankHeldError(
                f'"{account.name}" takes its transactions from {bank}: its balance is the '
                f"bank's, so there is nothing to adjust from {day:%-d %b %Y}"
            )
        kind = TransactionType.INCOME if difference > 0 else TransactionType.EXPENSE
        size = abs(difference)
        money = self._money_fields(
            transaction_type=kind,
            amount=size,
            currency=account.currency,
            exchange_rate=account.exchange_rate,
            account=account,
            to_account=None,
            to_amount=None,
            base=await self._base_currency(user_id),
        )
        transaction = Transaction(
            user_id=user_id,
            type=kind,
            amount=size,
            category_ref=None,  # a correction is not spending: no category to sort or pick
            payment_method=PaymentMethod.OTHER,
            description=note or ADJUSTMENT_LABEL,
            transaction_date=day,
            account=account,
            adjustment=True,
            **money,
        )
        self.db.add(transaction)
        await self.db.flush()
        await self.db.refresh(transaction)
        return transaction

    async def create(
        self, user_id: uuid.UUID, data: TransactionCreate, *, by_bank: bool = False
    ) -> Transaction:
        """`by_bank`: a row the bank reported (an import from the ledger), which may add to a
        linked account; by hand only a planned one can (its bank row settles it)."""
        notification.data_changed(user_id)  # new data: look for news at the next read
        base = await self._base_currency(user_id)
        card = await self._resolve_card(user_id, data.card_id)
        account_id = data.account_id
        if card is not None:  # a card spends from its account
            if account_id is not None and account_id != card.account_id:
                raise TransactionRuleError(f'"{card.name}" belongs to another account')
            account_id = card.account_id
        account = await self._resolve_account(user_id, account_id)
        to_account = await self._resolve_account(user_id, data.to_account_id)
        original = (
            await self._refund_original(user_id, data.refund_of_id) if data.refund_of_id else None
        )
        currency, rate = data.currency, data.exchange_rate
        if original is not None:  # a refund is in the purchase's currency, at its rate by default
            currency = currency or original.currency
            if rate is None and currency == original.currency:
                rate = original.exchange_rate
        money = self._money_fields(
            transaction_type=data.type,
            amount=data.amount,
            currency=currency,
            exchange_rate=rate,
            account=account,
            to_account=to_account,
            to_amount=data.to_amount,
            base=base,
        )
        is_transfer = data.type is TransactionType.TRANSFER
        if original is not None:
            category_ref, refund_lines = self._refund_parts(original, data.splits)
            await self._check_refund(
                original, amount=data.amount, currency=money["currency"], lines=refund_lines
            )
        else:
            category_ref = (
                await self.categories.get_or_create(user_id, data.category)
                if data.category and not is_transfer and not data.splits
                else None
            )
            refund_lines = []
        transaction = Transaction(
            user_id=user_id,
            type=data.type,
            amount=data.amount,
            # a split transaction without its own category takes the biggest item's (_check_splits)
            category_ref=category_ref,
            splits=refund_lines
            or (await self._build_splits(user_id, data.splits) if data.splits else []),
            refund_of=original,
            payment_method=TRANSFER_PAYMENT_METHOD
            if is_transfer
            else (
                data.payment_method
                or (self._card_method(card) if card else None)
                or (original.payment_method if original else None)
            ),
            description=data.description,
            transaction_date=data.transaction_date,
            transaction_time=data.transaction_time,
            latitude=data.latitude,
            longitude=data.longitude,
            place=data.place or None,
            planned=data.planned,
            account=account,
            card=card,
            to_account=to_account,
            vendor=await self._resolve_vendor(user_id, data.vendor_id, data.vendor_name)
            or (
                original.vendor
                if original and not data.vendor_id and not data.vendor_name
                else None
            ),
            subscription=await self._resolve_subscription(user_id, data.subscription_id),
            tags=await self.tags.resolve_many(user_id, data.tags or []),
            **money,
        )
        self._check_splits(transaction)
        self._check_salary(transaction)
        if not by_bank and (facts := transaction.bank_facts()):
            raise _bank_refusal(
                transaction, facts, "add it as planned, and its row from the bank settles it"
            )
        self.db.add(transaction)
        await self.db.flush()
        await self.db.refresh(transaction)
        return transaction

    async def places(
        self,
        user_id: uuid.UUID,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[PlaceTotal]:
        """Where the spending went: expenses (with refunds taken off) that were marked on the map,
        grouped by spot (points within about 100 m of each other), biggest first."""
        stmt = select(
            Transaction.latitude,
            Transaction.longitude,
            Transaction.place,
            Transaction.transaction_date,
            Transaction.spending_base(),
        ).where(
            Transaction.user_id == user_id,
            Transaction.reported(),
            Transaction.spending(),
            Transaction.latitude.is_not(None),
            Transaction.longitude.is_not(None),
        )
        if date_from is not None:
            stmt = stmt.where(Transaction.transaction_date >= date_from)
        if date_to is not None:
            stmt = stmt.where(Transaction.transaction_date <= date_to)
        points = sorted((await self.db.execute(stmt)).all(), key=lambda r: (r[0], r[1], r[3]))
        # Group points that are within about 100 m of a spot's middle (not a fixed grid, which would
        # split a spot that straddles a cell edge). The middle is the running average.
        spots: list[dict] = []
        for lat, lng, place, day, spent in points:
            for spot in spots:
                dy = float(lat) - spot["lat"]
                dx = (float(lng) - spot["lng"]) * math.cos(math.radians(spot["lat"]))
                if math.hypot(dx, dy) <= SPOT_DEGREES:
                    spot["rows"].append((lat, lng, place, day, spent))
                    n = len(spot["rows"])
                    spot["lat"] += (float(lat) - spot["lat"]) / n
                    spot["lng"] += (float(lng) - spot["lng"]) / n
                    break
            else:
                spots.append(
                    {"lat": float(lat), "lng": float(lng), "rows": [(lat, lng, place, day, spent)]}
                )
        out = []
        for spot in spots:
            rows = spot["rows"]
            names = Counter(r[2] for r in rows if r[2])
            out.append(
                PlaceTotal(
                    latitude=(sum((r[0] for r in rows), Decimal(0)) / len(rows)).quantize(
                        COORDINATE
                    ),
                    longitude=(sum((r[1] for r in rows), Decimal(0)) / len(rows)).quantize(
                        COORDINATE
                    ),
                    place=names.most_common(1)[0][0] if names else None,
                    count=len(rows),
                    spent=sum((r[4] for r in rows), Decimal(0)),
                    last_date=max(r[3] for r in rows),
                )
            )
        return sorted(out, key=lambda p: (-p.spent, -p.count))

    async def _family(
        self, user_id: uuid.UUID, category_id: uuid.UUID | None, sorted_as: str | None = None
    ) -> list[uuid.UUID] | None:
        """The category, and its sub-categories when it is a parent: what a filter on it covers.
        With `sorted_as` (need, want or unsorted) only the categories of that kind (an empty list
        when there are none, which matches nothing); with both, the ones that are in both."""
        ids = None if category_id is None else await self.categories.family(user_id, category_id)
        if sorted_as:
            of_kind = await self.categories.ids_of_kind(user_id, sorted_as)
            ids = of_kind if ids is None else [i for i in ids if i in of_kind]
        return ids

    async def _build_conditions(self, user_id: uuid.UUID, **filters) -> list:
        """`_conditions` for the same filters, with a category filter widened to its family."""
        category_id = filters.pop("category_id", None)
        sorted_as = filters.pop("sorted_as", None)
        return self._conditions(
            user_id, category_ids=await self._family(user_id, category_id, sorted_as), **filters
        )

    @staticmethod
    def _conditions(
        user_id: uuid.UUID,
        *,
        transaction_type: TransactionType | None,
        vendor_id: uuid.UUID | None,
        subscription_id: uuid.UUID | None,
        account_id: uuid.UUID | None,
        category_ids: list[uuid.UUID] | None,
        card_id: uuid.UUID | None = None,
        tag_ids: list[uuid.UUID] | None = None,
        tag_match: TagMatch = "any",
        payment_method: PaymentMethod | None,
        currency: str | None,
        q: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        trashed: bool = False,
        planned: bool = False,
    ) -> list:
        """Filters shared by the list, the count and the totals, so they always agree.

        `q` is a case-insensitive "contains" over category, description, vendor, subscription and
        account names (a transfer matches either of its accounts). `%`, `_` and `\\` in it are
        matched literally, not as wildcards. The amount range compares `base_amount` (your base
        currency), so transactions in different currencies are comparable. Dates are inclusive.
        """
        conditions = [
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_not(None) if trashed else Transaction.deleted_at.is_(None),
        ]
        if not trashed:
            # The list and everything computed from it shows posted transactions; planned ones are
            # their own list ("upcoming") and never counted.
            conditions.append(Transaction.planned.is_(planned))
        if min_amount is not None:
            conditions.append(Transaction.base_amount >= min_amount)
        if max_amount is not None:
            conditions.append(Transaction.base_amount <= max_amount)
        if date_from is not None:
            conditions.append(Transaction.transaction_date >= date_from)
        if date_to is not None:
            conditions.append(Transaction.transaction_date <= date_to)
        if q and q.strip():
            term = q.strip()
            # an adjustment has no category row to match, but its `category` reads as the label
            matches = (
                [Transaction.adjustment.is_(True)]
                if term.lower() in ADJUSTMENT_LABEL.lower()
                else []
            )
            conditions.append(
                or_(
                    *matches,
                    Transaction.category_ref.has(Category.name.icontains(term, autoescape=True)),
                    Transaction.splits.any(
                        or_(
                            TransactionSplit.name.icontains(term, autoescape=True),
                            TransactionSplit.category_ref.has(
                                Category.name.icontains(term, autoescape=True)
                            ),
                        )
                    ),
                    Transaction.description.icontains(term, autoescape=True),
                    Transaction.vendor.has(Vendor.name.icontains(term, autoescape=True)),
                    Transaction.subscription.has(
                        Subscription.name.icontains(term, autoescape=True)
                    ),
                    Transaction.account.has(Account.name.icontains(term, autoescape=True)),
                    Transaction.to_account.has(Account.name.icontains(term, autoescape=True)),
                    Transaction.tags.any(Tag.name.icontains(term, autoescape=True)),
                )
            )
        if transaction_type is not None:
            conditions.append(Transaction.type == transaction_type)
        if vendor_id is not None:
            conditions.append(Transaction.vendor_id == vendor_id)
        if subscription_id is not None:
            conditions.append(Transaction.subscription_id == subscription_id)
        if account_id is not None:  # a transfer belongs to both of its accounts
            conditions.append(
                or_(Transaction.account_id == account_id, Transaction.to_account_id == account_id)
            )
        if card_id is not None:
            conditions.append(Transaction.card_id == card_id)
        if (
            category_ids is not None
        ):  # the transaction's own category, or any of its items' (a parent's family)
            conditions.append(
                or_(
                    Transaction.category_id.in_(category_ids),
                    Transaction.splits.any(TransactionSplit.category_id.in_(category_ids)),
                )
            )
        if tag_ids:
            if tag_match == "all":  # every one of the tags
                conditions.extend(Transaction.tags.any(Tag.id == tag_id) for tag_id in tag_ids)
            else:  # any one of them
                conditions.append(Transaction.tags.any(Tag.id.in_(tag_ids)))
        if currency is not None:
            conditions.append(Transaction.currency == currency.upper())
        if payment_method is not None:
            conditions.append(Transaction.payment_method == payment_method)
        return conditions

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        transaction_type: TransactionType | None = None,
        vendor_id: uuid.UUID | None = None,
        subscription_id: uuid.UUID | None = None,
        account_id: uuid.UUID | None = None,
        card_id: uuid.UUID | None = None,
        sorted_as: str | None = None,
        category_id: uuid.UUID | None = None,
        tag_ids: list[uuid.UUID] | None = None,
        tag_match: TagMatch = "any",
        payment_method: PaymentMethod | None = None,
        currency: str | None = None,
        q: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        planned: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Transaction]:
        conditions = await self._build_conditions(
            user_id,
            transaction_type=transaction_type,
            vendor_id=vendor_id,
            subscription_id=subscription_id,
            account_id=account_id,
            card_id=card_id,
            sorted_as=sorted_as,
            category_id=category_id,
            tag_ids=tag_ids,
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
        # Upcoming ones read soonest first; the rest newest first.
        order = (
            (
                Transaction.transaction_date,
                Transaction.transaction_time.asc().nulls_last(),
                Transaction.created_at,
            )
            if planned
            else (
                Transaction.transaction_date.desc(),
                Transaction.transaction_time.desc().nulls_last(),
                Transaction.created_at.desc(),
            )
        )
        stmt = select(Transaction).where(*conditions).order_by(*order).limit(limit).offset(offset)
        return list((await self.db.scalars(stmt)).all())

    async def ids_for_user(self, user_id: uuid.UUID, **filters) -> list[uuid.UUID]:
        """The ids of every transaction the same filters as the list match (not just one page), for
        "select everything that matches". Raises TransactionRuleError past MAX_SELECT_ALL instead of
        handing back a part of them."""
        conditions = await self._build_conditions(user_id, **filters)
        matches = (await self.db.scalar(select(func.count(Transaction.id)).where(*conditions))) or 0
        self._check_select_all(matches)
        return list((await self.db.scalars(select(Transaction.id).where(*conditions))).all())

    @staticmethod
    def _check_select_all(matches: int) -> None:
        if matches > MAX_SELECT_ALL:
            raise TransactionRuleError(
                f"{matches:,} transactions match; you can select up to {MAX_SELECT_ALL:,} at once. "
                "Narrow the filters and try again."
            )

    async def count_for_user(
        self,
        user_id: uuid.UUID,
        *,
        transaction_type: TransactionType | None = None,
        vendor_id: uuid.UUID | None = None,
        subscription_id: uuid.UUID | None = None,
        account_id: uuid.UUID | None = None,
        card_id: uuid.UUID | None = None,
        sorted_as: str | None = None,
        category_id: uuid.UUID | None = None,
        tag_ids: list[uuid.UUID] | None = None,
        tag_match: TagMatch = "any",
        payment_method: PaymentMethod | None = None,
        currency: str | None = None,
        q: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        planned: bool = False,
    ) -> int:
        conditions = await self._build_conditions(
            user_id,
            transaction_type=transaction_type,
            vendor_id=vendor_id,
            subscription_id=subscription_id,
            account_id=account_id,
            card_id=card_id,
            sorted_as=sorted_as,
            category_id=category_id,
            tag_ids=tag_ids,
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
        return (await self.db.scalar(select(func.count(Transaction.id)).where(*conditions))) or 0

    async def totals_for_user(
        self,
        user_id: uuid.UUID,
        *,
        transaction_type: TransactionType | None = None,
        vendor_id: uuid.UUID | None = None,
        subscription_id: uuid.UUID | None = None,
        account_id: uuid.UUID | None = None,
        card_id: uuid.UUID | None = None,
        sorted_as: str | None = None,
        category_id: uuid.UUID | None = None,
        tag_ids: list[uuid.UUID] | None = None,
        tag_match: TagMatch = "any",
        payment_method: PaymentMethod | None = None,
        currency: str | None = None,
        q: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> TransactionTotals:
        """Income and expense totals (base currency) for the rows the same filters would list."""
        conditions = await self._build_conditions(
            user_id,
            transaction_type=transaction_type,
            vendor_id=vendor_id,
            subscription_id=subscription_id,
            account_id=account_id,
            card_id=card_id,
            sorted_as=sorted_as,
            category_id=category_id,
            tag_ids=tag_ids,
            tag_match=tag_match,
            payment_method=payment_method,
            currency=currency,
            q=q,
            min_amount=min_amount,
            max_amount=max_amount,
            date_from=date_from,
            date_to=date_to,
        )
        # reports leave out balance adjustments and excluded accounts (unless you filter to one)
        conditions = [*conditions, Transaction.reported(include_excluded_accounts=bool(account_id))]
        ids = await self._family(user_id, category_id, sorted_as)
        money = Transaction.type.in_([TransactionType.INCOME, TransactionType.EXPENSE])
        stmt = (
            select(Transaction.type, Transaction.is_refund(), func.sum(Transaction.base_amount))
            .where(*conditions, money)
            .group_by(Transaction.type, Transaction.is_refund())
        )
        if ids is not None:
            # Only the part of a split transaction that is in this category counts, not all of it.
            stmt = stmt.where(~Transaction.splits.any())
        income = expense = refunded = Decimal(0)

        def put(kind: TransactionType, is_refund: bool, amount: Decimal) -> None:
            """A refund is money back for spending: it takes away from expense, not adds to
            income."""
            nonlocal income, expense, refunded
            if is_refund:
                refunded += amount
                expense -= amount
            elif kind is TransactionType.INCOME:
                income += amount
            else:
                expense += amount

        for kind, is_refund, total in (await self.db.execute(stmt)).all():
            put(kind, bool(is_refund), Decimal(str(total or 0)))
        if ids is not None:
            for t, _category, share in await self._split_shares(conditions, money, ids):
                put(t.type, t.refund_of_id is not None, share)
        return TransactionTotals(
            income=income,
            expense=expense,
            refunded=refunded,
            currency=await self._base_currency(user_id),
        )

    async def _split_shares(
        self, conditions: list, money, category_ids: list[uuid.UUID] | None
    ) -> list[tuple[Transaction, Category, Decimal]]:
        """(transaction, category, base-currency share) of every item of the matching split
        transactions, or only of the items in `category_ids` when given."""
        stmt = select(Transaction).where(*conditions, money, Transaction.splits.any())
        out = []
        for t in (await self.db.scalars(stmt)).all():
            shares = allocate_base(t.base_amount, t.amount, [s.amount for s in t.splits])
            for line, share in zip(t.splits, shares, strict=True):
                if category_ids is None or line.category_id in category_ids:
                    out.append((t, line.category_ref, share))
        return out

    async def category_totals_for_user(
        self,
        user_id: uuid.UUID,
        *,
        transaction_type: TransactionType | None = None,
        vendor_id: uuid.UUID | None = None,
        subscription_id: uuid.UUID | None = None,
        account_id: uuid.UUID | None = None,
        card_id: uuid.UUID | None = None,
        sorted_as: str | None = None,
        category_id: uuid.UUID | None = None,
        tag_ids: list[uuid.UUID] | None = None,
        tag_match: TagMatch = "any",
        payment_method: PaymentMethod | None = None,
        currency: str | None = None,
        q: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> CategoryTotals:
        """Income and expense per category (base currency) for the rows the same filters would list.

        Plain transactions count under their own category. A split transaction counts under each
        of its lines' categories, with its base amount shared out in proportion to the lines. A
        refund is money back for spending: it counts under the same categories as an expense, taking
        away what it gives back, and is not income.
        """
        conditions = await self._build_conditions(
            user_id,
            transaction_type=transaction_type,
            vendor_id=vendor_id,
            subscription_id=subscription_id,
            account_id=account_id,
            card_id=card_id,
            sorted_as=sorted_as,
            category_id=category_id,
            tag_ids=tag_ids,
            tag_match=tag_match,
            payment_method=payment_method,
            currency=currency,
            q=q,
            min_amount=min_amount,
            max_amount=max_amount,
            date_from=date_from,
            date_to=date_to,
        )
        conditions = [*conditions, Transaction.reported(include_excluded_accounts=bool(account_id))]
        buckets = await self._category_buckets(
            conditions, await self._family(user_id, category_id, sorted_as), monthly=False
        )
        parents = await self._parent_names([c for c, _total, _count in buckets.values()])
        rows = [
            CategoryTotal(
                type=kind.value,
                category_id=category.id,
                category=category.name,
                color=category.color,
                kind=category.kind or parents.get(category.parent_id, (None, None, None))[2],
                parent_id=category.parent_id,
                parent=parents.get(category.parent_id, (None, None, None))[0],
                parent_color=parents.get(category.parent_id, (None, None, None))[1],
                total=total,
                count=count,
            )
            for (kind, _, _), (category, total, count) in buckets.items()
        ]
        rows.sort(key=lambda r: (r.type, -r.total, r.category))
        return CategoryTotals(currency=await self._base_currency(user_id), categories=rows)

    async def _parent_names(
        self, categories: list[Category]
    ) -> dict[uuid.UUID | None, tuple[str | None, str | None, CategoryKind | None]]:
        """Name, colour and kind of the parents of some categories, by the parent's id."""
        parent_ids = {c.parent_id for c in categories if c.parent_id}
        if not parent_ids:
            return {}
        found = await self.db.execute(
            select(Category.id, Category.name, Category.color, Category.kind).where(
                Category.id.in_(parent_ids)
            )
        )
        return {pid: (name, color, kind) for pid, name, color, kind in found.all()}

    async def _category_buckets(
        self,
        conditions: list,
        ids: set[uuid.UUID] | None,
        *,
        monthly: bool,
        start_day: int = 1,
    ) -> dict[tuple[TransactionType, uuid.UUID, str | None], list]:
        """What each category came to, per kind, as `[category, total, count]`. Plain transactions
        count under their own category; a split transaction counts under each of its items'
        categories with its base amount shared out in proportion to the items; a refund takes away
        from spending instead of adding income. With `monthly` the key also carries the month
        ("2026-11") the money fell in, otherwise `None`."""
        money = Transaction.type.in_([TransactionType.INCOME, TransactionType.EXPENSE])
        totals: dict[tuple[TransactionType, uuid.UUID, str | None], list] = {}

        def add(
            kind: TransactionType, category: Category, amount: Decimal, count: int, on: date
        ) -> None:
            bucket = period_label(on, start_day) if monthly else None
            entry = totals.setdefault((kind, category.id, bucket), [category, Decimal(0), 0])
            entry[1] += amount
            entry[2] += count

        columns = [
            Transaction.type,
            Transaction.is_refund(),
            Category,
            func.sum(Transaction.base_amount),
            func.count(Transaction.id),
        ]
        grouping = [Transaction.type, Transaction.is_refund(), Category.id]
        if monthly:
            # a period that starts mid-month needs the day; a calendar month does not
            when_by = (
                [
                    func.extract("year", Transaction.transaction_date),
                    func.extract("month", Transaction.transaction_date),
                ]
                if start_day == 1
                else [Transaction.transaction_date]
            )
            columns += when_by
            grouping += when_by
        plain = (
            select(*columns)
            .join(Category, Category.id == Transaction.category_id)
            .where(*conditions, money, ~Transaction.splits.any())
            .group_by(*grouping)
        )
        for kind, is_refund, category, total, count, *when in (await self.db.execute(plain)).all():
            if len(when) == 2:
                on = date(int(when[0]), int(when[1]), 1)
            else:
                on = when[0] if when else date.min
            amount = Decimal(str(total or 0))
            if is_refund:
                add(TransactionType.EXPENSE, category, -amount, count, on)
            else:
                add(kind, category, amount, count, on)

        # A split transaction counts once toward each category its items are in.
        touched: dict[tuple[TransactionType, uuid.UUID, uuid.UUID], bool] = {}
        split_stmt = select(Transaction).where(*conditions, money, Transaction.splits.any())
        for t in (await self.db.scalars(split_stmt)).all():
            shares = allocate_base(t.base_amount, t.amount, [s.amount for s in t.splits])
            kind = TransactionType.EXPENSE if t.refund_of_id else t.type
            for line, share in zip(t.splits, shares, strict=True):
                if ids is not None and line.category_id not in ids:
                    continue
                first = (kind, t.id, line.category_id) not in touched
                touched[(kind, t.id, line.category_id)] = True
                add(
                    kind,
                    line.category_ref,
                    share * t.spending_sign,
                    1 if first else 0,
                    t.transaction_date,
                )
        return totals

    async def category_months_for_user(
        self,
        user_id: uuid.UUID,
        *,
        account_id: uuid.UUID | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        periods: bool = False,
    ) -> CategoryMonths:
        """Income and expense per category for each calendar month (base currency), the same
        numbers as `category_totals_for_user` split by month: transfers and balance adjustments are
        left out, a split transaction counts under its items' categories, a refund takes away from
        spending. With no dates it is the last 12 months, this one included. Every month in the
        range is listed even when nothing happened in it, so each category's `amounts` lines up
        with `months`."""
        day = await start_day_for(self.db, user_id) if periods else 1
        date_to = date_to or period_bounds(date.today(), day)[1]
        if date_from is None:
            date_from = period_start(date_to, day)
            for _ in range(DEFAULT_MONTHS - 1):
                date_from = previous_period_start(date_from, day)
        asked = len(_months_between(date_from, date_to))
        if periods:  # whole periods, so the first and last columns are not partial
            date_to = period_bounds(date_to, day)[1]
            date_from = period_start(date_from, day)
        first, last = (
            date.fromisoformat(f"{period_label(d, day)}-01") for d in (date_from, date_to)
        )
        months = _months_between(first, last)
        # widening to whole periods can add one: 36 months asked for, or 36 periods, both pass
        if min(asked, len(months)) > MAX_MONTHS:
            raise TransactionRuleError(f"Choose at most {MAX_MONTHS} months")
        conditions = await self._build_conditions(
            user_id,
            transaction_type=None,
            vendor_id=None,
            subscription_id=None,
            payment_method=None,
            currency=None,
            account_id=account_id,
            date_from=date_from,
            date_to=date_to,
        )
        conditions = [*conditions, Transaction.reported(include_excluded_accounts=bool(account_id))]
        buckets = await self._category_buckets(conditions, None, monthly=True, start_day=day)

        position = {m: i for i, m in enumerate(months)}
        grid: dict[tuple[TransactionType, uuid.UUID], tuple[Category, list[Decimal]]] = {}
        for (kind, category_id, month), (category, amount, _count) in buckets.items():
            _, amounts = grid.setdefault(
                (kind, category_id), (category, [Decimal(0)] * len(months))
            )
            if month in position:
                amounts[position[month]] += amount
        parents = await self._parent_names([c for c, _ in grid.values()])
        rows = [
            CategoryMonthRow(
                type=kind.value,
                category_id=category.id,
                category=category.name,
                color=category.color,
                kind=category.kind or parents.get(category.parent_id, (None, None, None))[2],
                parent_id=category.parent_id,
                parent=parents.get(category.parent_id, (None, None, None))[0],
                parent_color=parents.get(category.parent_id, (None, None, None))[1],
                amounts=[a.quantize(BASE_AMOUNT_QUANTUM) for a in amounts],
                total=sum(amounts, Decimal(0)).quantize(BASE_AMOUNT_QUANTUM),
            )
            for (kind, _), (category, amounts) in grid.items()
        ]
        rows.sort(key=lambda r: (r.type, -r.total, r.category))
        return CategoryMonths(
            currency=await self._base_currency(user_id), months=months, categories=rows
        )

    async def export_xlsx(
        self,
        user_id: uuid.UUID,
        *,
        transaction_type: TransactionType | None = None,
        vendor_id: uuid.UUID | None = None,
        subscription_id: uuid.UUID | None = None,
        account_id: uuid.UUID | None = None,
        card_id: uuid.UUID | None = None,
        sorted_as: str | None = None,
        category_id: uuid.UUID | None = None,
        tag_ids: list[uuid.UUID] | None = None,
        tag_match: TagMatch = "any",
        payment_method: PaymentMethod | None = None,
        currency: str | None = None,
        q: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> bytes:
        """An Excel file of every transaction matching the filters, oldest first.

        Raises TransactionRuleError instead of silently truncating when there are too many rows.
        """
        filters = {
            "transaction_type": transaction_type,
            "vendor_id": vendor_id,
            "subscription_id": subscription_id,
            "account_id": account_id,
            "card_id": card_id,
            "sorted_as": sorted_as,
            "category_id": category_id,
            "tag_ids": tag_ids,
            "tag_match": tag_match,
            "payment_method": payment_method,
            "currency": currency,
            "q": q,
            "min_amount": min_amount,
            "max_amount": max_amount,
            "date_from": date_from,
            "date_to": date_to,
        }
        conditions = await self._build_conditions(user_id, **filters)
        ids = await self._family(user_id, category_id, sorted_as)
        matches = (await self.db.scalar(select(func.count(Transaction.id)).where(*conditions))) or 0
        if matches > EXPORT_LIMIT:
            raise TransactionRuleError(
                f"{matches:,} transactions match; exports are limited to {EXPORT_LIMIT:,}. "
                "Narrow the filters and try again."
            )
        stmt = (
            select(Transaction)
            .where(*conditions)
            .order_by(
                Transaction.transaction_date,
                Transaction.transaction_time.asc().nulls_last(),
                Transaction.created_at,
            )
        )
        rows = list((await self.db.scalars(stmt)).all())
        return build_workbook(
            rows,
            base_currency=await self._base_currency(user_id),
            filter_labels=await self._filter_labels(user_id, **filters),
            generated_on=date.today(),
            category_ids=ids,
        )

    async def _filter_labels(
        self,
        user_id: uuid.UUID,
        *,
        transaction_type: TransactionType | None,
        vendor_id: uuid.UUID | None,
        subscription_id: uuid.UUID | None,
        account_id: uuid.UUID | None,
        card_id: uuid.UUID | None = None,
        sorted_as: str | None = None,
        category_id: uuid.UUID | None,
        tag_ids: list[uuid.UUID] | None = None,
        tag_match: TagMatch = "any",
        payment_method: PaymentMethod | None,
        currency: str | None,
        q: str | None,
        min_amount: Decimal | None,
        max_amount: Decimal | None,
        date_from: date | None,
        date_to: date | None,
    ) -> list[str]:
        """Human-readable description of the active filters, for the Summary sheet."""
        labels: list[str] = []
        if q and q.strip():
            labels.append(f"Search: {q.strip()}")
        if transaction_type is not None:
            labels.append(f"Type: {transaction_type.value}")
        if payment_method is not None:
            labels.append(f"Payment method: {payment_method.value.replace('_', ' ')}")
        if currency:
            labels.append(f"Currency: {currency.upper()}")
        if vendor_id is not None:
            vendor = await self.vendors.get(user_id, vendor_id)
            labels.append(f"Vendor: {vendor.name if vendor else 'unknown'}")
        if account_id is not None:
            account = await self._resolve_account_or_none(user_id, account_id)
            labels.append(f"Account: {account.name if account else 'unknown'}")
        if card_id is not None:
            card = await self._resolve_card(user_id, card_id)
            labels.append(f"Card: {card.name if card else 'unknown'}")
        if sorted_as:
            labels.append(f"Needs and wants: {sorted_as}")
        if category_id is not None:
            category = await self.categories.get(user_id, category_id)
            labels.append(f"Category: {category.name if category else 'unknown'}")
        if tag_ids:
            names = []
            for tag_id in tag_ids:
                tag = await self.tags.get(user_id, tag_id)
                names.append(tag.name if tag else "unknown")
            labels.append(f"Tag: {(' and ' if tag_match == 'all' else ' or ').join(names)}")
        if subscription_id is not None:
            labels.append("Subscription: selected")
        if min_amount is not None or max_amount is not None:
            low = f"{min_amount:,}" if min_amount is not None else "any"
            high = f"{max_amount:,}" if max_amount is not None else "any"
            labels.append(f"Amount: {low} to {high}")
        if date_from is not None or date_to is not None:
            start = date_from.isoformat() if date_from else "start"
            end = date_to.isoformat() if date_to else "today"
            labels.append(f"Dates: {start} to {end}")
        return labels

    async def _resolve_account_or_none(
        self, user_id: uuid.UUID, account_id: uuid.UUID
    ) -> Account | None:
        stmt = select(Account).where(Account.id == account_id, Account.user_id == user_id)
        return await self.db.scalar(stmt)

    async def get(self, user_id: uuid.UUID, transaction_id: uuid.UUID) -> Transaction | None:
        stmt = select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        )
        return await self.db.scalar(stmt)

    async def get_trashed(
        self, user_id: uuid.UUID, transaction_id: uuid.UUID
    ) -> Transaction | None:
        stmt = select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_not(None),
        )
        return await self.db.scalar(stmt)

    async def list_trashed(
        self, user_id: uuid.UUID, *, limit: int | None = None, offset: int = 0
    ) -> list[Transaction]:
        """The trash, most recently deleted first."""
        stmt = (
            select(Transaction)
            .where(*self._trash_conditions(user_id))
            .order_by(Transaction.deleted_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list((await self.db.scalars(stmt)).all())

    async def trashed_ids(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        """The ids of everything in the trash, for "select all"."""
        self._check_select_all(await self.count_trashed(user_id))
        stmt = select(Transaction.id).where(*self._trash_conditions(user_id))
        return list((await self.db.scalars(stmt)).all())

    async def count_trashed(self, user_id: uuid.UUID) -> int:
        stmt = select(func.count(Transaction.id)).where(*self._trash_conditions(user_id))
        return (await self.db.scalar(stmt)) or 0

    @staticmethod
    def _trash_conditions(user_id: uuid.UUID) -> list:
        return [Transaction.user_id == user_id, Transaction.deleted_at.is_not(None)]

    def _guard_refunded_purchase(
        self, transaction: Transaction, changes: dict, data: TransactionUpdate
    ) -> None:
        """A purchase that has refunds keeps its amount, currency, category and items: the refunds
        were measured against them. Everything else (date, vendor, account, tags, notes) can
        change. Sending the same values back, as the edit form does, is not a change."""
        current = transaction
        new_category = changes.get("category")
        changed = (
            changes.get("type", current.type) is not current.type
            or ("amount" in changes and changes["amount"] != current.amount)
            or ("currency" in changes and changes["currency"].upper() != current.currency)
            or changes.get("planned") is True
            or (
                new_category is not None
                and not current.splits
                and normalize_name(new_category) != normalize_name(current.category)
            )
        )
        if "splits" in changes:
            if current.splits and self._same_lines(current.splits, data.splits):
                changes.pop("splits")  # unchanged: keep the rows the refunds point at
            else:
                changed = changed or bool(current.splits or data.splits)
        if changed:
            raise TransactionRuleError(
                "This purchase has refunds. Move them to the trash first to change its amount, "
                "category or items"
            )

    async def update(
        self, transaction: Transaction, data: TransactionUpdate, *, by_bank: bool = False
    ) -> Transaction:
        """`by_bank`: a change the bank made (a planned one settled by its row), which may change
        what a linked account's bank says; by hand only what is yours can change."""
        notification.data_changed(transaction.user_id)
        if transaction.adjustment:
            raise TransactionRuleError(
                "A balance adjustment can't be edited. Delete it and make a new one"
            )
        facts_before = transaction.bank_facts()
        # the time is locked only when the bank gave it: one added by hand to a row the bank gave
        # none (a purchase) is the user's to change or clear
        time_before = (
            transaction.transaction_time
            if facts_before and await self._bank_gave_time(transaction.id)
            else None
        )
        changes = data.model_dump(exclude_unset=True)
        sent_time = changes.get("transaction_time")
        if (  # a form shows minutes: the bank's seconds stay
            facts_before
            and time_before is not None
            and sent_time is not None
            and sent_time.replace(second=0, microsecond=0) == time_before.replace(second=0)
        ):
            del changes["transaction_time"]
        user_id = transaction.user_id
        old_type = transaction.type
        new_type = changes.get("type", old_type)
        is_transfer = new_type is TransactionType.TRANSFER
        left_group: uuid.UUID | None = None
        if transaction.type is TransactionType.EXPENSE and self._has_refunds(transaction):
            self._guard_refunded_purchase(transaction, changes, data)

        original = transaction.refund_of  # set when this is a refund
        if original is not None:
            if new_type is not TransactionType.INCOME:
                raise TransactionRuleError("A refund is income. Unlink it from the purchase first")
            if "refund_of_id" in changes:
                if changes.pop("refund_of_id") is not None:
                    raise TransactionRuleError("A refund can't be moved to another purchase")
                # unlink: it becomes plain income, keeping its category and lines as they are
                transaction.refund_of = None
                for line in transaction.splits:
                    line.refund_of_split_id = None
                original = None
            else:
                name = changes.pop("category", None)
                if name is not None and normalize_name(name) != normalize_name(
                    transaction.category
                ):
                    raise TransactionRuleError("A refund takes its category from the purchase")
                if "splits" in changes:
                    changes.pop("splits")
                    category_ref, lines = self._refund_parts(original, data.splits)
                    transaction.splits = lines
                    if category_ref is not None:
                        transaction.category_ref = category_ref
        elif "refund_of_id" in changes:
            target = changes.pop("refund_of_id")
            if target is not None:  # link this income to a purchase, making it a refund of it
                original = await self._link_refund(transaction, target, new_type, changes, data)

        # Links. An explicit null unlinks.
        if "tags" in changes:
            transaction.tags = await self.tags.resolve_many(user_id, changes.pop("tags") or [])
        if "vendor_id" in changes or "vendor_name" in changes:
            transaction.vendor = await self._resolve_vendor(
                user_id, changes.pop("vendor_id", None), changes.pop("vendor_name", None)
            )
        if "subscription_id" in changes:
            transaction.subscription = await self._resolve_subscription(
                user_id, changes.pop("subscription_id")
            )
            if transaction.subscription and new_type is not TransactionType.EXPENSE:
                raise TransactionRuleError("Only expenses can belong to a subscription")
        card = transaction.card
        card_touched = False
        if "card_id" in changes:
            card = await self._resolve_card(user_id, changes.pop("card_id"))
            card_touched = True
            if card is not None:
                if is_transfer:
                    raise TransactionRuleError("A transfer is not paid with a card")
                if new_type is not TransactionType.EXPENSE:
                    raise TransactionRuleError("Only an expense is paid with a card")
                if changes.get("account_id", card.account_id) != card.account_id:
                    raise TransactionRuleError(f'"{card.name}" belongs to another account')
                changes["account_id"] = card.account_id  # a card spends from its account
                if "payment_method" not in changes:
                    changes["payment_method"] = self._card_method(card)
        account = transaction.account
        if "account_id" in changes:
            new_id = changes.pop("account_id")
            account = await self._resolve_account(
                user_id, new_id, keep_archived=new_id == transaction.account_id
            )
        to_account = transaction.to_account
        if "to_account_id" in changes:
            new_id = changes.pop("to_account_id")
            to_account = await self._resolve_account(
                user_id, new_id, keep_archived=new_id == transaction.to_account_id
            )
        if not is_transfer:
            to_account = None  # only transfers have a destination
        if new_type is not TransactionType.EXPENSE:
            card = None  # only an expense is paid with a card: turning one into income drops it
        elif card is not None and (account is None or account.id != card.account_id):
            raise TransactionRuleError(f'"{card.name}" belongs to another account')

        # Money fields: recompute whenever something that feeds them changed.
        if (data.model_fields_set | ({"account_id"} if card_touched else set())) & MONEY_KEYS:
            currency = changes.get("currency", transaction.currency)
            rate = changes.get("exchange_rate")
            # A stored rate only carries over while the currency stays the same: switching to
            # another foreign currency needs a new rate.
            if rate is None and currency == transaction.currency:
                rate = transaction.exchange_rate
            money = self._money_fields(
                transaction_type=new_type,
                amount=changes.get("amount", transaction.amount),
                currency=currency,
                exchange_rate=rate,
                account=account,
                to_account=to_account,
                to_amount=changes.get("to_amount", transaction.to_amount),
                base=await self._base_currency(user_id),
            )
            for field, value in money.items():
                setattr(transaction, field, value)
            for key in ("currency", "exchange_rate", "to_amount"):
                changes.pop(key, None)
        transaction.account = account
        transaction.card = card
        transaction.to_account = to_account

        # Replacing the lines (explicit null removes the split).
        if "splits" in changes:
            new_splits = changes.pop("splits")
            transaction.splits = (
                await self._build_splits(user_id, data.splits) if new_splits else []
            )

        # Type-specific housekeeping when the kind of transaction changes.
        if is_transfer:
            # a transfer can't be in a group
            left_group = transaction.group_id
            transaction.group_id = None
            transaction.group = None
            transaction.splits = []
            transaction.vendor = None
            transaction.subscription = None
            changes.pop("category", None)
            changes.pop("payment_method", None)
            transaction.category_ref = None
            transaction.payment_method = TRANSFER_PAYMENT_METHOD
        elif old_type is TransactionType.TRANSFER:
            if "category" not in changes and not data.splits:
                raise TransactionRuleError("Choose a category for this transaction")
            if "payment_method" not in changes:
                raise TransactionRuleError("Choose a payment method for this transaction")
        elif new_type is not TransactionType.EXPENSE:
            transaction.subscription = None  # income can't be a subscription payment

        name = changes.pop("category", None)
        if name is not None and not transaction.splits:  # a split one follows its biggest item
            transaction.category_ref = await self.categories.get_or_create(user_id, name)
        for field, value in changes.items():
            setattr(transaction, field, value)
        if not by_bank:
            self._check_bank_facts(transaction, facts_before, time_before)
        self._check_splits(transaction)
        self._check_salary(transaction)
        self._check_location(transaction)
        if original is not None:
            await self._check_refund(
                original,
                amount=transaction.amount,
                currency=transaction.currency,
                lines=list(transaction.splits),
                exclude=transaction.id,
            )
        await self.db.flush()
        if left_group is not None:  # it was turned into a transfer: the group may be too small now
            await GroupService(self.db).dissolve_undersized(user_id, {left_group})
        await self.db.refresh(transaction)
        return transaction

    async def _bank_gave_time(self, transaction_id: uuid.UUID) -> bool:
        """Whether a bank ledger row behind the transaction has a time (`Transaction.bank_time`,
        asked here rather than read, as the transaction may not have it loaded)."""
        return bool(
            await self.db.scalar(
                select(
                    exists().where(
                        BankEntry.transaction_id == transaction_id,
                        BankEntry.happened_at.is_not(None),
                    )
                )
            )
        )

    @staticmethod
    def _check_bank_facts(t: Transaction, before: frozenset[tuple], time_before) -> None:
        """Refuse a change by hand to what a linked account's bank says: the amount, day, account
        or direction there, or a time the bank gave (`time_before`, None when it gave none: a
        purchase's, yours to add, change or clear)."""
        after = t.bank_facts()
        if after != before:
            changed = before or after
            what = (
                "its amount, day and account are the bank's"
                if before and after
                else "add it as planned, and its row from the bank settles it"
                if after
                else "leave it out instead"
            )
            raise _bank_refusal(t, changed, what)
        if after and time_before is not None and t.transaction_time != time_before:
            raise _bank_refusal(t, after, "its time is the bank's")

    async def trash(self, transaction: Transaction, *, by_bank: bool = False) -> None:
        """Move to the trash: hidden and uncounted, but recoverable. A purchase that has refunds
        stays until its refunds are in the trash too. A linked account's bank row only goes by
        `by_bank` (leaving it out, undoing an import)."""
        if not by_bank and (facts := transaction.bank_facts()):
            raise _bank_refusal(transaction, facts, "leave it out instead")
        if transaction.type is TransactionType.EXPENSE and self._has_refunds(transaction):
            raise TransactionRuleError("This purchase has refunds. Move them to the trash first")
        transaction.deleted_at = datetime.now(UTC)
        notification.data_changed(transaction.user_id)
        await self.db.flush()

    async def post(
        self, transaction: Transaction, data: PostPlanned, *, by_bank: bool = False
    ) -> Transaction:
        """Turn a planned transaction into a real one, from now on counted. The date and amount
        can be corrected on the way (a bill is rarely exactly what was planned). On a linked
        account only its bank row posts it (`by_bank`)."""
        if not transaction.planned:
            raise TransactionNotPlannedError
        changes: dict = {"planned": False}
        if data.transaction_date is not None:
            changes["transaction_date"] = data.transaction_date
        if "transaction_time" in data.model_fields_set:  # an explicit null clears the time
            changes["transaction_time"] = data.transaction_time
        if data.amount is not None:
            changes["amount"] = data.amount
        if data.exchange_rate is not None or data.base_amount is not None:
            # a bill in another currency: the real rate, or what it really cost in the base currency
            if transaction.currency == await self._base_currency(transaction.user_id):
                raise TransactionRuleError(
                    "This is in your base currency, so there is no exchange rate to set"
                )
            if data.base_amount is not None:
                paid = changes.get("amount", transaction.amount)
                changes["exchange_rate"] = (data.base_amount / paid).quantize(
                    Decimal("0.00000001"), ROUND_HALF_EVEN
                )
            else:
                changes["exchange_rate"] = data.exchange_rate
        return await self.update(transaction, TransactionUpdate(**changes), by_bank=by_bank)

    async def restore(self, transaction: Transaction) -> Transaction:
        """Bring back from the trash. On a linked account only what came from the bank (it has an
        `import_ref`: one left out, or an undone import) comes back; anything else would be added
        by hand."""
        if transaction.import_ref is None and (facts := transaction.bank_facts(as_live=True)):
            raise _bank_refusal(
                transaction, facts, "add it as planned, and its row from the bank settles it"
            )
        original = transaction.refund_of
        if original is not None:  # a refund needs its purchase, and room left in it
            if original.deleted_at is not None or original.planned:
                raise TransactionRuleError("Restore the purchase this refund is for first")
            await self._check_refund(
                original,
                amount=transaction.amount,
                currency=transaction.currency,
                lines=list(transaction.splits),
                exclude=transaction.id,
            )
        transaction.deleted_at = None
        if transaction.import_ref is not None:
            # its bank rows are its again at once, not at the next read: one left out (still tied
            # to it), or one an undone import sent back to waiting
            await self.db.execute(
                update(BankEntry)
                .where(
                    BankEntry.user_id == transaction.user_id,
                    BankEntry.kind == "booked",
                    or_(
                        BankEntry.transaction_id == transaction.id,
                        and_(
                            BankEntry.status == "new",
                            BankEntry.transaction_id.is_(None),
                            BankEntry.external_id == transaction.import_ref,
                        ),
                    ),
                )
                .values(status="matched", transaction_id=transaction.id)
            )
        await self.db.flush()
        await self.db.refresh(transaction)  # reloads what the row's own values feed (refunded)
        return transaction

    async def _bulk_rows(
        self, user_id: uuid.UUID, ids: list[uuid.UUID], *, trashed: bool
    ) -> tuple[list[Transaction], list[BulkSkipped]]:
        """The transactions with these ids that are live (or in the trash), and a "not found"
        entry for each id that is neither yours nor in that state."""
        wanted = list(dict.fromkeys(ids))  # without repeats, in order
        stmt = select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.id.in_(wanted),
            Transaction.deleted_at.is_not(None) if trashed else Transaction.deleted_at.is_(None),
        )
        rows = {t.id: t for t in (await self.db.scalars(stmt)).all()}
        missing = [
            BulkSkipped(id=i, reason="Not found" + (" in the trash" if trashed else ""))
            for i in wanted
            if i not in rows
        ]
        return [rows[i] for i in wanted if i in rows], missing

    async def bulk_trash(
        self, user_id: uuid.UUID, ids: list[uuid.UUID], *, by_bank: bool = False
    ) -> BulkResult:
        """`by_bank`: undoing an import, which may take a linked account's bank rows away."""
        rows, skipped = await self._bulk_rows(user_id, ids, trashed=False)
        if not by_bank:
            held = [t for t in rows if t.bank_held]
            for t in held:
                skipped.append(
                    BulkSkipped(
                        id=t.id,
                        reason=str(_bank_refusal(t, t.bank_facts(), "leave it out instead")),
                    )
                )
            rows = [t for t in rows if not t.bank_held]
        now = datetime.now(UTC)
        # Refunds first, so a purchase can go in the same batch as its refunds.
        refunds = [t for t in rows if t.refund_of_id is not None]
        for t in refunds:
            t.deleted_at = now
        await self.db.flush()
        moved = len(refunds)
        for t in rows:
            if t.refund_of_id is not None:
                continue
            still = await self.db.scalar(
                select(func.count(Transaction.id)).where(
                    Transaction.refund_of_id == t.id, Transaction.deleted_at.is_(None)
                )
            )
            if t.type is TransactionType.EXPENSE and still:
                skipped.append(
                    BulkSkipped(
                        id=t.id, reason="This purchase has refunds. Move them to the trash first"
                    )
                )
                continue
            t.deleted_at = now
            moved += 1
        await self.db.flush()
        return BulkResult(updated=moved, skipped=skipped)

    async def bulk_restore(self, user_id: uuid.UUID, ids: list[uuid.UUID]) -> BulkResult:
        rows, skipped = await self._bulk_rows(user_id, ids, trashed=True)
        restored = 0
        # Purchases first, so a refund can come back in the same batch as its purchase.
        for t in sorted(rows, key=lambda t: t.refund_of_id is not None):
            try:
                await self.restore(t)
            except TransactionRuleError as exc:
                skipped.append(BulkSkipped(id=t.id, reason=str(exc)))
            else:
                restored += 1
        return BulkResult(updated=restored, skipped=skipped)

    async def bulk_purge(self, user_id: uuid.UUID, ids: list[uuid.UUID]) -> BulkResult:
        """Delete for good: only what is already in the trash."""
        rows, skipped = await self._bulk_rows(user_id, ids, trashed=True)
        groups = {t.group_id for t in rows}
        for t in rows:
            await self.db.delete(t)
        await self.db.flush()
        await GroupService(self.db).dissolve_undersized(user_id, groups)
        return BulkResult(updated=len(rows), skipped=skipped)

    async def bulk_update(self, user_id: uuid.UUID, data: BulkUpdate) -> BulkResult:
        rows, skipped = await self._bulk_rows(user_id, data.ids, trashed=False)
        category = (
            await self.categories.get_or_create(user_id, data.category) if data.category else None
        )
        vendor = (
            await self.vendors.get_or_create(user_id, data.vendor_name)
            if data.vendor_name
            else None
        )
        to_add = await self.tags.resolve_many(user_id, data.add_tags)
        to_remove = {normalize_name(n) for n in data.remove_tags}

        updated = 0
        for t in rows:
            if t.adjustment:
                skipped.append(BulkSkipped(id=t.id, reason="A balance adjustment can't be changed"))
                continue
            applied = False
            transfer = t.type is TransactionType.TRANSFER
            if not transfer:
                # a refund takes its category from the purchase; so does one with refunds
                keeps_category = t.refund_of_id is not None or self._has_refunds(t)
                if (
                    category is not None
                    and category.is_salary
                    and t.type is not TransactionType.INCOME
                ):
                    skipped.append(BulkSkipped(id=t.id, reason="Salary is only for income"))
                    continue
                if category is not None and not t.splits and not keeps_category:
                    t.category_ref = category
                    applied = True
                if vendor is not None:
                    t.vendor = vendor
                    applied = True
                if data.payment_method is not None:
                    t.payment_method = data.payment_method
                    applied = True
            if to_add or to_remove:
                kept = [x for x in t.tags if x.normalized_name not in to_remove]
                have = {x.id for x in kept}
                t.tags = [*kept, *(x for x in to_add if x.id not in have)]
                applied = True
            if applied:
                updated += 1
            else:
                skipped.append(BulkSkipped(id=t.id, reason=_not_applicable(t, data)))
        await self.db.flush()
        return BulkResult(updated=updated, skipped=skipped)

    async def delete(self, transaction: Transaction) -> None:
        """Delete for good (used from the trash)."""
        group_id = transaction.group_id
        await self.db.delete(transaction)
        await self.db.flush()
        await GroupService(self.db).dissolve_undersized(transaction.user_id, {group_id})
