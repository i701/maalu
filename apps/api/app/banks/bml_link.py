"""Get the device id and refresh token Maalu needs for BML, from the BML sign-in in your browser.

    just bml-link        (or: cd apps/api && uv run python -m app.banks.bml_link)

1. Sign in to BML Internet Banking in your browser, on BML's own site (password and code there).
2. Run this. It prints a link: open it in that same browser.
3. BML sends the browser on to app.bankofmaldives.com.mv/oauth/mobile-callback?code=... (that page
   may not load; that is fine). Copy the whole address from the address bar and paste it here.
4. It swaps the code for tokens and prints the device id and refresh token to paste into Maalu,
   and the accounts BML lists, with their numbers.

It runs BML's app's own PKCE exchange, the same one `bml.refresh` continues from. Nothing is saved
and your password never passes through here. The code works once and only for a few minutes.
"""

import asyncio
import base64
import hashlib
import secrets
import sys
from urllib.parse import parse_qs, urlencode, urlparse

from app.banks import BankAuthError, BankUnavailableError, bml

REDIRECT_URI = "https://app.bankofmaldives.com.mv/oauth/mobile-callback"


def _url64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _code_from(pasted: str) -> str:
    """The `code` from the callback address, or the text itself when only the code was pasted."""
    pasted = pasted.strip()
    found = parse_qs(urlparse(pasted).query).get("code")
    return found[0] if found else pasted


def main() -> int:
    device_id = secrets.token_hex(8)
    verifier = _url64(secrets.token_bytes(72))
    challenge = _url64(hashlib.sha256(verifier.encode()).digest())
    query = {
        "redirect_uri": REDIRECT_URI,
        "client_id": bml.CLIENT_ID,
        "response_type": "code",
        "state": _url64(secrets.token_bytes(16)),
        "nonce": _url64(secrets.token_bytes(12)),
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "Device-ID": device_id,
        "User-Agent": bml.APP_USER_AGENT,
        "x-app-version": bml.APP_VERSION,
    }
    print("\nSigned in to BML Internet Banking in your browser? Open this link in that browser:\n")
    print(f"{bml.BASE_URL}/oauth/authorize?{urlencode(query)}\n")
    try:
        pasted = input("Paste the address it ends on (app.bankofmaldives.com.mv/...?code=...): ")
    except EOFError:
        return 1
    code = _code_from(pasted)
    if not code:
        print("No code there.")
        return 1
    return asyncio.run(_exchange(device_id, verifier, code))


async def _exchange(device_id: str, verifier: str, code: str) -> int:
    async with bml.client() as http:
        response = await http.post(
            "/oauth/token",
            data={
                "Device-ID": device_id,
                "code": code,
                "grant_type": "authorization_code",
                "User-Agent": bml.APP_USER_AGENT,
                "redirect_uri": REDIRECT_URI,
                "code_verifier": verifier,
                "client_id": bml.CLIENT_ID,
                "x-app-version": bml.APP_VERSION,
            },
            headers={"User-Agent": bml.WEB_USER_AGENT},
        )
        try:
            tokens = response.json()
        except ValueError:
            tokens = {}
        if not tokens.get("refresh_token"):
            print(f"\nBML did not give a token (HTTP {response.status_code}):")
            print(response.text[:300])
            print("The code works once and for a few minutes: run this again for a new link.")
            return 1
        try:
            found = await bml.accounts(http, tokens["access_token"])
        except (BankAuthError, BankUnavailableError) as exc:
            found = []
            print(f"\n(Got the token, but listing the accounts failed: {exc})")

    print("\nYour accounts at BML (give each Maalu account the number shown here):")
    for a in found:
        print(f"  {a.number:<20} {a.kind:<5} {a.currency}  {a.name}")
    print("\nPaste these two into Maalu > Settings > Bank connections > Connect BML:\n")
    print(f"  Device id:      {device_id}")
    print(f"  Refresh token:  {tokens['refresh_token']}\n")
    print("Use this refresh token only in Maalu: BML replaces it when it is used.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
