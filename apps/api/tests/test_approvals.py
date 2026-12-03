"""An API key never changes anything by itself: its change is held until a person approves it."""

import uuid

import pytest
from app.main import create_app
from app.models import Approval, Notification
from app.services import TransactionService
from app.services import approval as approval_service
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import Signup
from tests.test_imports import make_account, statement

TX = {
    "type": "expense",
    "amount": "12.50",
    "payment_method": "cash",
    "category": "A brand new category",
    "description": "Lunch",
    "transaction_date": "2026-01-02",
}


async def key_for(
    client: AsyncClient, auth, role: str = "assistant", name: str = "Claude"
) -> dict[str, str]:
    res = await client.post("/api/v1/api-keys", json={"name": name, "role": role}, headers=auth)
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['secret']}"}


async def pending(client: AsyncClient, auth) -> list[dict]:
    return (await client.get("/api/v1/approvals", headers=auth)).json()


async def told(client: AsyncClient, auth) -> bool:
    """Whether the bell says an approval is waiting."""
    seen = (await client.get("/api/v1/notifications", headers=auth)).json()
    return any(n["kind"] == "approval_waiting" for n in seen)


async def test_a_keys_change_waits_until_a_person_approves_it(client: AsyncClient, auth):
    key = await key_for(client, auth)
    account = (
        await client.post(
            "/api/v1/accounts", json={"name": "BML", "group": "accounts"}, headers=auth
        )
    ).json()
    asked = await client.post(
        "/api/v1/transactions", json={**TX, "account_id": account["id"]}, headers=key
    )
    assert asked.status_code == 202, asked.text
    held = asked.json()
    assert held["status"] == "pending"
    assert held["title"] == "Create transaction"
    assert held["key_name"] == "Claude"
    assert {"label": "Account", "value": "BML"} in held["details"]
    assert {"label": "Amount", "value": "12.50"} in held["details"]
    # the transaction as approving would make it, and the category it would make along the way
    preview = held["preview"]
    assert (preview["description"], preview["amount"], preview["category"]) == (
        "Lunch",
        "12.5000",
        TX["category"],
    )
    assert preview["account"]["name"] == "BML"
    assert held["creates"] == [{"kind": "category", "name": TX["category"]}]

    # nothing happened: not the transaction, not the category it would have made
    assert (await client.get("/api/v1/transactions", headers=auth)).json() == []
    names = [c["name"] for c in (await client.get("/api/v1/categories", headers=auth)).json()]
    assert TX["category"] not in names
    assert [a["id"] for a in await pending(client, auth)] == [held["id"]]
    assert (await client.get("/api/v1/approvals/count", headers=auth)).json() == {"count": 1}
    assert await told(client, auth)

    done = await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=auth)
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "approved"
    made = (await client.get("/api/v1/transactions", headers=auth)).json()
    assert [(t["description"], t["amount"], t["account"]["name"]) for t in made] == [
        ("Lunch", "12.5000", "BML")
    ]
    assert await pending(client, auth) == []
    assert not await told(client, auth)  # nor emailed: the notice is gone
    again = await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=auth)
    assert again.status_code == 409


async def test_a_change_that_would_fail_tells_the_key_at_once_and_is_not_kept(
    client: AsyncClient, auth
):
    key = await key_for(client, auth)
    res = await client.post(
        "/api/v1/transactions", json={**TX, "payment_method": None}, headers=key
    )
    assert res.status_code == 422
    gone = await client.patch(
        "/api/v1/transactions/00000000-0000-0000-0000-000000000001", json={}, headers=key
    )
    assert gone.status_code == 404
    assert await pending(client, auth) == []


async def test_a_key_can_neither_see_nor_approve_what_it_asked_for(client: AsyncClient, auth):
    key = await key_for(client, auth, role="editor")
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    assert (await client.get("/api/v1/approvals", headers=key)).status_code == 403
    res = await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=key)
    assert res.status_code == 403
    assert (await client.get("/api/v1/transactions", headers=auth)).json() == []


async def test_rejecting_drops_it(client: AsyncClient, auth):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    assert await told(client, auth)
    res = await client.post(f"/api/v1/approvals/{held['id']}/reject", headers=auth)
    assert res.json()["status"] == "rejected"
    assert await pending(client, auth) == []
    assert not await told(client, auth)
    late = await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=auth)
    assert late.status_code == 409
    assert (await client.get("/api/v1/transactions", headers=auth)).json() == []


async def test_a_change_that_no_longer_works_keeps_waiting_with_the_reason(
    client: AsyncClient, auth
):
    key = await key_for(client, auth)
    tx = (await client.post("/api/v1/transactions", json=TX, headers=auth)).json()
    asked = await client.patch(
        f"/api/v1/transactions/{tx['id']}", json={"amount": "20"}, headers=key
    )
    held = asked.json()
    assert held["title"] == "Update transaction"
    assert held["preview"]["amount"] == "20.0000"  # the transaction as the change would leave it
    assert held["details"][0] == {
        "label": "Transaction",
        "value": "Lunch, MVR 12.50 on 02 Jan 2026",
    }
    trashed = await client.delete(f"/api/v1/transactions/{tx['id']}", headers=auth)
    assert trashed.status_code in (200, 204), trashed.text
    res = await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=auth)
    assert res.status_code == 404
    assert res.json()["detail"].startswith("It could not be made:")
    assert [a["id"] for a in await pending(client, auth)] == [held["id"]]
    assert await told(client, auth)  # waiting again, so told again


async def test_someone_elses_approval_is_not_found(client: AsyncClient, auth, signup: Signup):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    bob = await signup("bob@example.com")
    assert await pending(client, bob) == []
    res = await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=bob)
    assert res.status_code == 404


async def test_deleting_the_key_drops_what_it_asked_for(client: AsyncClient, auth):
    made = await client.post(
        "/api/v1/api-keys", json={"name": "Claude", "role": "assistant"}, headers=auth
    )
    key = {"Authorization": f"Bearer {made.json()['secret']}"}
    await client.post("/api/v1/transactions", json=TX, headers=key)
    assert await told(client, auth)
    await client.delete(f"/api/v1/api-keys/{made.json()['key']['id']}", headers=auth)
    assert await pending(client, auth) == []
    assert not await told(client, auth)


async def test_a_change_whose_route_crashes_on_approval_keeps_waiting(
    client: AsyncClient, auth, monkeypatch
):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()

    async def crash(*_args, **_kwargs):
        raise RuntimeError("a bug in the route")

    monkeypatch.setattr(TransactionService, "create", crash)
    with pytest.raises(RuntimeError):
        await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=auth)
    assert [a["id"] for a in await pending(client, auth)] == [held["id"]]
    assert (await client.get("/api/v1/transactions", headers=auth)).json() == []


async def test_lists_of_ids_are_shown_by_name(client: AsyncClient, auth):
    key = await key_for(client, auth, role="editor")
    ids = []
    for name in ("Food", "Rent"):
        made = await client.post("/api/v1/categories", json={"name": name}, headers=auth)
        ids.append(made.json()["id"])
    line = {"name": "Living", "category_ids": ids, "amount": "100"}
    held = (await client.post("/api/v1/budget/lines", json=line, headers=key)).json()
    assert {"label": "Category", "value": "Food, Rent"} in held["details"]

    tx = (await client.post("/api/v1/transactions", json=TX, headers=auth)).json()
    asked = await client.post(
        "/api/v1/transactions/bulk/trash", json={"ids": [tx["id"]]}, headers=key
    )
    assert asked.status_code == 202, asked.text
    assert asked.json()["details"] == [
        {"label": "Transaction", "value": "Lunch, MVR 12.50 on 02 Jan 2026"}
    ]


async def test_a_notice_a_racing_look_made_after_the_decision_goes_at_the_next_look(
    client: AsyncClient, auth
):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    await client.post(f"/api/v1/approvals/{held['id']}/reject", headers=auth)
    async with client.session_factory() as db:  # what a look that read it as pending would add
        owner = await db.scalar(
            select(Approval.user_id).where(Approval.id == uuid.UUID(held["id"]))
        )
        db.add(
            Notification(
                user_id=owner,
                kind="approval_waiting",
                title="x",
                dedupe_key=f"approval:{held['id']}",
            )
        )
        await db.commit()
    assert not await told(client, auth)


async def test_the_notifications_hear_of_a_change_only_once_it_is_committed(
    client: AsyncClient, auth, monkeypatch
):
    """Told before the commit, a look starting in between reads the old data and notes itself
    done, so the next reads skip looking for minutes."""
    order: list[str] = []
    commit = AsyncSession.commit

    async def counted_commit(self):
        order.append("commit")
        await commit(self)

    monkeypatch.setattr(AsyncSession, "commit", counted_commit)
    monkeypatch.setattr(approval_service, "data_changed", lambda _user_id: order.append("told"))
    key = await key_for(client, auth)
    steps = [
        ("hold", "/api/v1/transactions", key),
        ("approve", "/api/v1/approvals/{id}/approve", auth),
        ("hold", "/api/v1/transactions", key),
        ("reject", "/api/v1/approvals/{id}/reject", auth),
    ]
    held = None
    for name, path, headers in steps:
        order.clear()
        if name == "hold":
            held = (await client.post(path, json=TX, headers=headers)).json()
        else:
            await client.post(path.format(id=held["id"]), headers=headers)
        assert "told" in order, name
        assert "commit" in order[: order.index("told")], (name, order)


async def test_an_import_preview_changes_nothing_so_it_is_answered_at_once(
    client: AsyncClient, auth
):
    key = await key_for(client, auth, role="editor")
    account = await make_account(client, auth)
    res = await client.post(
        "/api/v1/imports/preview",
        params={"account_id": account["id"]},
        content=statement(),
        headers=key,
    )
    assert res.status_code == 200, res.text
    assert res.json()["rows"]
    assert await pending(client, auth) == []


async def test_a_refund_and_a_merge_name_what_they_point_at(client: AsyncClient, auth):
    key = await key_for(client, auth, role="editor")
    tx = (await client.post("/api/v1/transactions", json=TX, headers=auth)).json()
    refund = {
        "type": "income",
        "amount": "5",
        "transaction_date": "2026-01-03",
        "refund_of_id": tx["id"],
    }
    held = await client.post("/api/v1/transactions", json=refund, headers=key)
    assert held.status_code == 202, held.text
    assert {"label": "Refund of", "value": "Lunch, MVR 12.50 on 02 Jan 2026"} in held.json()[
        "details"
    ]

    ids = {}
    for name in ("Food", "Snacks"):
        made = await client.post("/api/v1/categories", json={"name": name}, headers=auth)
        ids[name] = made.json()["id"]
    merge = await client.post(
        f"/api/v1/categories/{ids['Snacks']}/merge", json={"into_id": ids["Food"]}, headers=key
    )
    assert merge.status_code == 202, merge.text
    assert merge.json()["details"] == [
        {"label": "Category", "value": "Snacks"},
        {"label": "Into", "value": "Food"},
    ]


async def test_an_item_a_refund_points_at_is_named(client: AsyncClient, auth):
    items = [
        {"name": "Eggs", "category": "Food", "amount": "10"},
        {"name": "Headphones", "category": "Gadgets", "amount": "40"},
    ]
    purchase = {**TX, "amount": "50", "splits": items}
    purchase.pop("category")
    bought = (await client.post("/api/v1/transactions", json=purchase, headers=auth)).json()
    phones = bought["splits"][1]["id"]
    line = {"name": "x", "category": "x", "amount": "40", "refund_of_split_id": phones}
    refund = {"type": "income", "amount": "40", "transaction_date": "2026-01-03"}
    key = await key_for(client, auth)
    held = await client.post(
        "/api/v1/transactions",
        json={**refund, "refund_of_id": bought["id"], "splits": [line]},
        headers=key,
    )
    assert held.status_code == 202, held.text
    [splits] = [d["value"] for d in held.json()["details"] if d["label"] == "Splits"]
    assert "Refund of split: Headphones" in splits
    assert phones not in splits


async def test_a_key_changes_what_it_asked_for_by_asking_again(client: AsyncClient, auth):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    res = await client.patch(
        f"/api/v1/approvals/mine/{held['id']}", json={"amount": "20"}, headers=key
    )
    assert res.status_code == 202, res.text
    new = res.json()
    assert (new["status"], new["preview"]["amount"]) == ("pending", "20.0000")
    assert new["preview"]["description"] == "Lunch"  # what was not given stays as it was sent
    assert new["id"] != held["id"]
    # the person sees only the new one, and the old can no longer be approved
    assert [a["id"] for a in await pending(client, auth)] == [new["id"]]
    late = await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=auth)
    assert late.status_code == 409
    mine = (await client.get("/api/v1/approvals/mine", headers=key)).json()
    assert {a["id"]: a["status"] for a in mine} == {new["id"]: "pending", held["id"]: "replaced"}
    assert (await client.get("/api/v1/transactions", headers=auth)).json() == []


async def test_a_change_that_would_fail_leaves_the_request_as_it_was(client: AsyncClient, auth):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    res = await client.patch(
        f"/api/v1/approvals/mine/{held['id']}", json={"amount": "-5"}, headers=key
    )
    assert res.status_code == 422, res.text
    assert [(a["id"], a["status"]) for a in await pending(client, auth)] == [
        (held["id"], "pending")
    ]


async def test_only_the_key_that_asked_changes_it_and_only_while_it_waits(
    client: AsyncClient, auth
):
    key = await key_for(client, auth)
    other = await key_for(client, auth, name="Script")
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    path = f"/api/v1/approvals/mine/{held['id']}"
    assert (await client.patch(path, json={"amount": "20"}, headers=other)).status_code == 404
    # a person edits on the Pending screen (PATCH /approvals/{id}), never through this
    assert (await client.patch(path, json={"amount": "20"}, headers=auth)).status_code == 403
    await client.post(f"/api/v1/approvals/{held['id']}/reject", headers=auth)
    assert (await client.patch(path, json={"amount": "20"}, headers=key)).status_code == 409


async def test_a_change_from_rate_to_base_amount_on_posting_replaces_the_rate(
    client: AsyncClient, auth
):
    bill = {
        **TX,
        "currency": "USD",
        "exchange_rate": "15.42",
        "transaction_date": "2099-01-02",
        "planned": True,
    }
    made = (await client.post("/api/v1/transactions", json=bill, headers=auth)).json()
    key = await key_for(client, auth)
    post = f"/api/v1/transactions/{made['id']}/post"
    held = (await client.post(post, json={"exchange_rate": "15.5"}, headers=key)).json()
    res = await client.patch(
        f"/api/v1/approvals/mine/{held['id']}", json={"base_amount": "200"}, headers=key
    )
    assert res.status_code == 202, res.text
    assert res.json()["preview"]["base_amount"] == "200.0000"


async def test_the_list_pages_like_every_other_list(client: AsyncClient, auth):
    key = await key_for(client, auth)
    for _ in range(3):
        await client.post("/api/v1/transactions", json=TX, headers=key)
    everything = await client.get("/api/v1/approvals", headers=auth)
    assert len(everything.json()) == 3
    assert everything.headers["X-Total-Count"] == "3"
    page = await client.get("/api/v1/approvals?limit=1&offset=1", headers=auth)
    assert [a["id"] for a in page.json()] == [everything.json()[1]["id"]]
    assert page.headers["X-Total-Count"] == "3"


async def test_a_bulk_change_has_no_single_preview(client: AsyncClient, auth):
    key = await key_for(client, auth)
    ids = [
        (await client.post("/api/v1/transactions", json=TX, headers=auth)).json()["id"]
        for _ in range(2)
    ]
    held = await client.post("/api/v1/transactions/bulk/trash", json={"ids": ids}, headers=key)
    assert held.status_code == 202, held.text
    assert held.json()["preview"] is None
    assert held.json()["creates"] == []


async def test_a_key_lists_what_it_asked_for_and_nothing_else(client: AsyncClient, auth):
    claude = await key_for(client, auth)
    other = await key_for(client, auth)
    first = (await client.post("/api/v1/transactions", json=TX, headers=claude)).json()
    second = (await client.post("/api/v1/transactions", json=TX, headers=claude)).json()
    await client.post("/api/v1/transactions", json=TX, headers=other)
    await client.post(f"/api/v1/approvals/{first['id']}/reject", headers=auth)

    mine = await client.get("/api/v1/approvals/mine", headers=claude)
    assert mine.status_code == 200, mine.text
    assert [(a["id"], a["status"]) for a in mine.json()] == [
        (second["id"], "pending"),
        (first["id"], "rejected"),
    ]
    assert mine.headers["X-Total-Count"] == "2"
    waiting = await client.get("/api/v1/approvals/mine?status=pending", headers=claude)
    assert [a["id"] for a in waiting.json()] == [second["id"]]
    # a viewer key may look too (it has none), a person is pointed at /approvals
    viewer = await key_for(client, auth, role="viewer")
    assert (await client.get("/api/v1/approvals/mine", headers=viewer)).json() == []
    assert (await client.get("/api/v1/approvals/mine", headers=auth)).status_code == 403


async def test_an_edit_is_tried_kept_and_still_waits_until_approved(client: AsyncClient, auth):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    edited = {**TX, "amount": "15", "description": "Lunch for two", "category": "Food"}
    res = await client.patch(f"/api/v1/approvals/{held['id']}", json=edited, headers=auth)
    assert res.status_code == 200, res.text
    after = res.json()
    assert after["status"] == "pending"
    assert (after["preview"]["amount"], after["preview"]["description"]) == (
        "15.0000",
        "Lunch for two",
    )
    assert after["creates"] == [{"kind": "category", "name": "Food"}]
    assert {"label": "Amount", "value": "15"} in after["details"]
    # trying it made nothing
    assert (await client.get("/api/v1/transactions", headers=auth)).json() == []
    names = [c["name"] for c in (await client.get("/api/v1/categories", headers=auth)).json()]
    assert "Food" not in names

    await client.post(f"/api/v1/approvals/{held['id']}/approve", headers=auth)
    made = (await client.get("/api/v1/transactions", headers=auth)).json()
    assert [(t["description"], t["amount"], t["category"]) for t in made] == [
        ("Lunch for two", "15.0000", "Food")
    ]


async def test_an_edit_that_would_fail_is_refused_and_the_request_kept(client: AsyncClient, auth):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    bad = {**TX, "payment_method": None}
    res = await client.patch(f"/api/v1/approvals/{held['id']}", json=bad, headers=auth)
    assert res.status_code == 422
    assert (await pending(client, auth))[0]["details"] == held["details"]
    await client.post(f"/api/v1/approvals/{held['id']}/reject", headers=auth)
    late = await client.patch(f"/api/v1/approvals/{held['id']}", json=TX, headers=auth)
    assert late.status_code == 409


async def test_a_key_cannot_edit_and_a_try_never_makes_anything(client: AsyncClient, auth):
    key = await key_for(client, auth, role="editor")
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    res = await client.patch(f"/api/v1/approvals/{held['id']}", json=TX, headers=key)
    assert res.status_code == 403
    # a person sending the header themselves only gets the try back
    tried = await client.post(
        "/api/v1/transactions", json=TX, headers={**auth, "X-Maalu-Dry-Run": "1"}
    )
    assert tried.status_code == 200, tried.text
    assert tried.headers["X-Maalu-Dry-Run"] == "done"
    assert tried.json()["preview"]["description"] == "Lunch"
    assert (await client.get("/api/v1/transactions", headers=auth)).json() == []


async def test_a_transaction_is_named_with_its_exact_amount(client: AsyncClient, auth):
    made = await client.post("/api/v1/transactions", json={**TX, "amount": "12.3456"}, headers=auth)
    key = await key_for(client, auth)
    held = await client.patch(
        f"/api/v1/transactions/{made.json()['id']}", json={"description": "Dinner"}, headers=key
    )
    assert {"label": "Transaction", "value": "Lunch, MVR 12.3456 on 02 Jan 2026"} in held.json()[
        "details"
    ]


async def test_posting_a_planned_one_says_its_time_is_cleared(client: AsyncClient, auth):
    planned = {**TX, "transaction_date": "2099-01-02", "transaction_time": "09:00", "planned": True}
    made = (await client.post("/api/v1/transactions", json=planned, headers=auth)).json()
    key = await key_for(client, auth)
    held = await client.post(
        f"/api/v1/transactions/{made['id']}/post",
        json={"transaction_time": None, "amount": None},
        headers=key,
    )
    assert held.status_code == 202, held.text
    # the time is cleared; a null amount only keeps the planned one, so it is not mentioned
    details = held.json()["details"]
    assert {"label": "Transaction time", "value": "(cleared)"} in details
    assert not any(d["label"] == "Amount" for d in details)


def test_the_schema_says_which_changes_a_key_gets_held():
    paths = create_app().openapi()["paths"]
    assert "202" in paths["/api/v1/transactions"]["post"]["responses"]
    assert "202" in paths["/api/v1/transactions/{transaction_id}"]["patch"]["responses"]
    # what a key may never do, or what changes nothing, is never held
    assert "202" not in paths["/api/v1/approvals/{approval_id}/approve"]["post"]["responses"]
    assert "202" not in paths["/api/v1/imports/preview"]["post"]["responses"]


async def test_a_decision_cannot_be_only_tried(client: AsyncClient, auth):
    key = await key_for(client, auth)
    held = (await client.post("/api/v1/transactions", json=TX, headers=key)).json()
    trying = {**auth, "X-Maalu-Dry-Run": "1"}
    for method, path in [
        ("POST", f"/api/v1/approvals/{held['id']}/approve"),
        ("POST", f"/api/v1/approvals/{held['id']}/reject"),
        ("PATCH", f"/api/v1/approvals/{held['id']}"),
    ]:
        res = await client.request(method, path, json=TX, headers=trying)
        assert res.status_code == 400, (path, res.text)
    # nothing was decided, nothing made
    assert [a["status"] for a in await pending(client, auth)] == ["pending"]
    assert (await client.get("/api/v1/transactions", headers=auth)).json() == []


async def test_a_new_rows_empty_fields_are_left_out_and_a_changes_say_cleared(
    client: AsyncClient, auth
):
    key = await key_for(client, auth)
    sent = {**TX, "transaction_time": None, "tags": []}
    held = (await client.post("/api/v1/transactions", json=sent, headers=key)).json()
    labels = [d["label"] for d in held["details"]]
    assert "Transaction time" not in labels
    assert "Tags" not in labels
    tx = (await client.post("/api/v1/transactions", json=TX, headers=auth)).json()
    change = {"transaction_time": None, "tags": []}
    asked = (
        await client.patch(f"/api/v1/transactions/{tx['id']}", json=change, headers=key)
    ).json()
    assert {"label": "Transaction time", "value": "(cleared)"} in asked["details"]
    assert {"label": "Tags", "value": "(cleared)"} in asked["details"]
