"""Reading accounts and history straight from a bank, for the import review.

Each bank is a module that talks to the bank's own (unofficial) mobile API and turns what it
answers into the same `StatementRow`s a CSV statement gives, so a fetch goes through the import's
preview and commit like a file does. Only reading is built: nothing here can move money.

Calls to banks are logged under `maalu.banks` (its own handler, at INFO, so they show in the API's
and the worker's output without changing anyone else's logging): one line per call, the start of
the answer when a call fails, and each token refresh. Never a token, a form field or a successful
answer, which hold the sign-in and the user's money.
"""

import logging
import re
import time

import httpx

logger = logging.getLogger("maalu.banks")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

_TOKEN = re.compile(r'("(?:access_token|refresh_token)"\s*:\s*)"[^"]*"')


class BankAuthError(Exception):
    """The bank refused the stored sign-in (the refresh token ran out or was revoked). The user has
    to connect again. The message is safe to show."""


class BankUnavailableError(Exception):
    """The bank could not be reached or answered with something we cannot read. The message is
    safe to show."""


def log_calls(bank: str) -> dict:
    """httpx event hooks that log each call to `bank`, and what it answered when that went wrong."""
    log = logger.getChild(bank)

    async def on_request(request: httpx.Request) -> None:
        request.extensions["maalu_started"] = time.monotonic()

    async def on_response(response: httpx.Response) -> None:
        await response.aread()  # the caller reads the same body afterwards
        request = response.request
        started = request.extensions.get("maalu_started", time.monotonic())
        left = response.headers.get("x-ratelimit-remaining")
        log.info(
            "%s %s -> %s in %.0f ms%s",
            request.method,
            request.url.path,
            response.status_code,
            (time.monotonic() - started) * 1000,
            f", calls left this minute: {left}" if left is not None else "",
        )
        kind = response.headers.get("content-type", "")
        if response.status_code >= 400 or "json" not in kind:
            # blanked before it is cut: cut first, a long token could lose its closing quote and
            # slip past the pattern, most of it in the log
            text = _TOKEN.sub(r'\1"…"', " ".join(response.text.split()))[:600]
            retry = response.headers.get("retry-after")
            log.warning(
                "%s %s answered %s (%s%s): %s",
                request.method,
                request.url.path,
                response.status_code,
                kind or "no content type",
                f", retry after {retry}s" if retry else "",
                text or "(empty)",
            )

    return {"request": [on_request], "response": [on_response]}
