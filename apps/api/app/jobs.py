"""Background jobs, run by a separate worker process (procrastinate, queued in Postgres).

The API never runs these. The worker (`just dev-worker`; the `worker` service in
`docker-compose.prod.yml`) picks up jobs, and fires the periodic ones on their schedule, so a daily
job runs once however many workers there are. To add a job: write a function below with
`@app.task`, add `@app.periodic(cron=...)` above it if it runs on a schedule, or defer it from the
API with `await my_job.defer_async(...)`. Jobs open their own database session
(`SessionLocal`), since there is no request.
"""

import logging

import procrastinate

from app.config import settings
from app.database import SessionLocal
from app.services import (
    AttachmentService,
    BankConnectionService,
    BankLedgerService,
    NotificationService,
    SessionService,
    SnapshotService,
    SubscriptionService,
)
from app.services.email_digest import send_digests
from app.services.exchange_rate import refresh_rates

logger = logging.getLogger("maalu.jobs")


def conninfo(database_url: str) -> str:
    """The URL for psycopg: SQLAlchemy's `postgresql+asyncpg://` without the driver part."""
    return database_url.replace("+asyncpg", "", 1)


app = procrastinate.App(
    connector=procrastinate.PsycopgConnector(conninfo=conninfo(settings.database_url)),
    import_paths=["app.jobs"],
)


async def purge_expired_sessions(session_factory=SessionLocal) -> int:
    """Delete every user's expired sessions, and return how many went."""
    async with session_factory() as session:
        removed = await SessionService(session).purge_expired()
        await session.commit()
    return removed


@app.periodic(cron="17 3 * * *")
@app.task(name="purge_expired_sessions", queueing_lock="purge_expired_sessions")
async def purge_expired_sessions_job(timestamp: int) -> None:
    """Daily, at 03:17: forget sessions that have expired. Sign-in only tidies the signing-in user's
    own, so a device nobody signs in from again would otherwise stay in the table for good."""
    removed = await purge_expired_sessions()
    logger.info("purged %d expired sessions", removed)


async def snapshot_balances(session_factory=SessionLocal) -> None:
    """Rebuild stale snapshots and add the days since each account's last one, for every user."""
    async with session_factory() as session:
        await SnapshotService(session).repair()
        await session.commit()


@app.periodic(cron="10 0 * * *")
@app.task(name="snapshot_balances", queueing_lock="snapshot_balances")
async def snapshot_balances_job(timestamp: int) -> None:
    """Daily, just after midnight UTC: snapshot yesterday for every account, at the exchange rate
    the account has now. Reading the balance chart does the same for one user, so this keeps the
    day's rate honest even if nobody opened the app."""
    await snapshot_balances()
    logger.info("balance snapshots are up to date")


async def purge_orphan_attachments(session_factory=SessionLocal) -> int:
    """Delete stored attachment files with no row (over a day old); returns how many went."""
    async with session_factory() as session:
        return await AttachmentService(session).purge_orphans()


@app.periodic(cron="30 4 * * *")
@app.task(name="purge_orphan_attachments", queueing_lock="purge_orphan_attachments")
async def purge_orphan_attachments_job(timestamp: int) -> None:
    """Daily, at 04:30: remove attachment files nothing points at any more. Deleting a transaction
    for good, an account, or a failed upload leaves the file behind; this is what cleans up after
    all of them, so none of those paths has to touch storage."""
    removed = await purge_orphan_attachments()
    logger.info("removed %d orphan attachment files", removed)


async def plan_subscriptions(session_factory=SessionLocal) -> int:
    """Plan the next payment of every active subscription that has none; returns how many."""
    async with session_factory() as session:
        made = await SubscriptionService(session).sync(None)
        await session.commit()
    return made


@app.periodic(cron="20 0 * * *")
@app.task(name="plan_subscriptions", queueing_lock="plan_subscriptions")
async def plan_subscriptions_job(timestamp: int) -> None:
    """Daily, at 00:20: plan the next payment of each subscription whose date has come within
    reach (a yearly one appears a month ahead). Opening the Upcoming list or the Subscriptions
    page does the same for one user, so this mostly covers the days nobody opened the app."""
    made = await plan_subscriptions()
    logger.info("planned %d subscription payments", made)


async def generate_notifications(session_factory=SessionLocal) -> tuple[int, int]:
    """Look for new notifications for every user, and sweep old ones; returns (made, swept)."""
    async with session_factory() as session:
        service = NotificationService(session)
        made = await service.sync(None)
        swept = await service.purge_old()
        await session.commit()
    return made, swept


@app.periodic(cron="0 4 * * *")
@app.task(name="generate_notifications", queueing_lock="generate_notifications")
async def generate_notifications_job(timestamp: int) -> None:
    """Daily, at 04:00 UTC (09:00 in the Maldives): find payments coming due, budget limits reached
    and goals met, so they wait in the bell when you open the app. Opening the app looks too (for
    you, every few minutes), so this mostly covers the days nobody opened it."""
    made, swept = await generate_notifications()
    logger.info("made %d notifications, swept %d old ones", made, swept)


async def refresh_exchange_rates(session_factory=SessionLocal) -> tuple[int, int]:
    """Look up the latest rate of every foreign currency in use, keep it for the history, and update
    the accounts that follow the market; returns (pairs looked up, accounts updated)."""
    async with session_factory() as session:
        result = await refresh_rates(session)
        await session.commit()
    return result


@app.periodic(cron="30 16 * * *")
@app.task(name="refresh_exchange_rates", queueing_lock="refresh_exchange_rates")
async def refresh_exchange_rates_job(timestamp: int) -> None:
    """Daily, at 16:30 UTC (after the day's rates are published): keep each foreign currency's
    latest rate, and set the rate of accounts that follow the market. The balance snapshots of
    the next midnight then pick the new rate up."""
    pairs, updated = await refresh_exchange_rates()
    logger.info("looked up %d rates, updated %d accounts", pairs, updated)


async def keep_bank_connections_fresh(session_factory=SessionLocal) -> int:
    """Refresh the tokens of every bank connection last refreshed `KEEP_FRESH_EVERY` (12 hours)
    ago or more; returns how many were refreshed."""
    async with session_factory() as session:
        refreshed = await BankConnectionService(session).keep_fresh()
        await session.commit()
    return refreshed


@app.periodic(cron="35 * * * *")
@app.task(
    name="keep_bank_connections_fresh",
    queueing_lock="keep_bank_connections_fresh",
    lock="bank-read",  # never at the same time as a read: they would share the refresh token
)
async def keep_bank_connections_fresh_job(timestamp: int) -> None:
    """Hourly, at minute 35: renew each bank connection's refresh token twice a day, so it does
    not run out between fetches. Each refresh is logged under `maalu.banks`."""
    refreshed = await keep_bank_connections_fresh()
    if refreshed:
        logger.info("refreshed %d bank connections", refreshed)


async def read_bank_ledgers(session_factory=SessionLocal) -> int:
    """Read every working bank connection into the bank ledger, then look for the notifications
    that brings (rows waiting for review, a bank wanting its sign-in again); returns how many
    connections were read."""
    async with session_factory() as session:
        read = await BankLedgerService(session).read_all()
        await session.commit()
        await NotificationService(session).sync()
        await session.commit()
    return read


@app.periodic(cron="50 */3 * * *")
@app.task(name="read_bank_ledgers", queueing_lock="read_bank_ledgers", lock="bank-read")
async def read_bank_ledgers_job(timestamp: int) -> None:
    """Every 3 hours, at minute 50: read each bank connection's accounts into the ledger (new rows,
    two weeks looked at again, the holds). Each call to the bank is logged under `maalu.banks`."""
    read = await read_bank_ledgers()
    if read:
        logger.info("read %d bank connections", read)


async def email_notifications(session_factory=SessionLocal) -> int:
    """Email each user who asked for it their new notifications, as one digest; returns how many
    emails went out. Does nothing when the server has no SMTP settings."""
    async with session_factory() as session:
        sent = await send_digests(session)
        await session.commit()
    return sent


@app.periodic(cron="*/10 * * * *")
@app.task(name="email_notifications", queueing_lock="email_notifications")
async def email_notifications_job(timestamp: int) -> None:
    """Every ten minutes: send the notifications that have appeared since the last digest to the
    people who switched email on. Notifications are looked for when the app is opened and daily at
    04:00; this only delivers what is already there."""
    sent = await email_notifications()
    if sent:
        logger.info("sent %d notification emails", sent)
