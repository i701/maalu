"""Get the device id and refresh token Maalu needs for BML, from the BML sign-in in your browser.

    just bml-link        (or: cd apps/api && uv run python -m app.banks.bml_link)

1. Sign in to BML Internet Banking in your browser, on BML's own site (password and code there).
2. Run this. It prints a link: open it in that same browser.
3. BML sends the browser on to app.bankofmaldives.com.mv/oauth/mobile-callback?code=... (that page
   may not load; that is fine). Copy the whole address from the address bar and paste it here.
4. It swaps the code for tokens and prints the device id and refresh token to paste into Maalu,
   and the accounts BML lists, with their numbers.

It runs BML's app's own PKCE exchange (`bml.start_sign_in`, `bml.exchange_code`), the same one
Maalu's Connect BML dialog runs on the server; this is for a server with no browser at hand.
Nothing is saved and your password never passes through here. The code works once and only for
a few minutes.
"""

import asyncio
import sys

from app.banks import BankAuthError, BankUnavailableError, bml


def main() -> int:
    sign_in = bml.start_sign_in()
    print("\nSigned in to BML Internet Banking in your browser? Open this link in that browser:\n")
    print(f"{sign_in.url}\n")
    try:
        pasted = input("Paste the address it ends on (app.bankofmaldives.com.mv/...?code=...): ")
    except EOFError:
        return 1
    try:
        code = bml.code_from(pasted, sign_in.state)
    except BankAuthError as exc:
        print(exc)
        return 1
    if not code:
        print("No code there.")
        return 1
    return asyncio.run(_exchange(sign_in, code))


async def _exchange(sign_in: bml.SignIn, code: str) -> int:
    async with bml.client() as http:
        try:
            tokens = await bml.exchange_code(http, sign_in.device_id, sign_in.verifier, code)
        except (BankAuthError, BankUnavailableError) as exc:
            print(f"\n{exc}")
            return 1
        try:
            found = await bml.accounts(http, tokens.access_token)
        except (BankAuthError, BankUnavailableError) as exc:
            found = []
            print(f"\n(Got the token, but listing the accounts failed: {exc})")

    print("\nYour accounts at BML (give each Maalu account the number shown here):")
    for a in found:
        print(f"  {a.number:<20} {a.kind:<5} {a.currency}  {a.name}")
    print("\nPaste these two into Maalu > Settings > Bank connections > Connect BML:\n")
    print(f"  Device id:      {sign_in.device_id}")
    print(f"  Refresh token:  {tokens.refresh_token}\n")
    print("Use this refresh token only in Maalu: BML replaces it when it is used.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
