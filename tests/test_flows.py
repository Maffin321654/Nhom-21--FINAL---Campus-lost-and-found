#!/usr/bin/env python3
"""Business-flow checks for the three services.

The API checks talk to the running services over HTTP.
The rollback check uses a temporary claims database and a fake Item client,
so it does not need Item Service to be killed.
"""

import os
import sys
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import httpx
import jwt
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
USER = os.getenv("USER_SERVICE_URL", "http://127.0.0.1:8001")
ITEM = os.getenv("ITEM_SERVICE_URL", "http://127.0.0.1:8002")
CLAIM = os.getenv("CLAIM_SERVICE_URL", "http://127.0.0.1:8003")
SECRET = os.getenv("JWT_SECRET", "dev-campus-lost-found-change-me")
SERVICE_KEY = os.getenv("SERVICE_API_KEY", "dev-service-key")

passed = 0
failed = 0


def check(name: str, condition: bool, extra: str = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name} {extra}")


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def detail(response: httpx.Response) -> str:
    try:
        return str(response.json().get("detail"))
    except Exception:
        return response.text


def register_and_login(client: httpx.Client, stamp: str, label: str) -> tuple[dict, str]:
    username = f"{label}_{stamp}"
    email = f"{username}@campus.edu"
    password = "secret123"
    created = client.post(
        f"{USER}/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    assert created.status_code == 201, created.text
    verified = client.post(
        f"{USER}/auth/verify-otp",
        json={"email": email, "otp": created.json()["demo_otp"]},
    )
    assert verified.status_code == 200, verified.text
    logged = client.post(
        f"{USER}/auth/login",
        json={"username": username, "password": password},
    )
    assert logged.status_code == 200, logged.text
    body = logged.json()
    return body["user"], body["access_token"]


def test_rollback() -> None:
    print("\nROLLBACK")
    tmp = Path(tempfile.mkdtemp(prefix="claims-rollback-"))
    os.environ["CLAIM_DB_PATH"] = str(tmp / "claims.db")
    sys.path.insert(0, str(ROOT / "services" / "claim-service"))
    from datetime import datetime

    from app.db.session import Base, SessionLocal, engine
    from app.models.claim import Claim
    from app.schemas.claim import CurrentUser
    from app.services.claim_service import ClaimService

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    now = datetime.utcnow()
    claim = Claim(
        item_id=1,
        claimant_id=2,
        message="I can describe the sticker",
        status="PENDING",
        created_at=now,
        updated_at=now,
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)

    class Boom:
        def get_item(self, item_id: int) -> dict:
            return {"id": item_id, "status": "OPEN", "reporter_id": 7}

        def resolve_item(self, item_id: int) -> dict:
            raise HTTPException(
                status_code=503,
                detail="Item Service is unavailable. Claim was not approved.",
            )

    service = ClaimService(db, authorization="Bearer test")
    service.items = Boom()
    try:
        service.approve(claim.id, CurrentUser(id=7, username="owner", role="USER"))
        check("approve fails when Item Service fails", False, "no exception")
    except HTTPException as exc:
        check("approve fails when Item Service fails", exc.status_code == 503, exc.detail)
    db.expire_all()
    fresh = db.get(Claim, claim.id)
    check("claim stays PENDING after a failed approve", fresh is not None and fresh.status == "PENDING", getattr(fresh, "status", None))
    db.close()


def test_api() -> None:
    print("\nUSER")
    stamp = uuid.uuid4().hex[:8]
    with httpx.Client(timeout=10.0) as client:
        username = f"lan_{stamp}"
        email = f"{username}@campus.edu"
        ok = client.post(
            f"{USER}/auth/register",
            json={"username": username, "email": email, "password": "secret123"},
        )
        check("register success", ok.status_code == 201 and ok.json()["role"] == "USER" and ok.json()["otp_required"] is True, detail(ok))

        blocked = client.post(
            f"{USER}/auth/login",
            json={"username": username, "password": "secret123"},
        )
        check("login before OTP is 403", blocked.status_code == 403, detail(blocked))

        bad_otp = client.post(
            f"{USER}/auth/verify-otp",
            json={"email": email, "otp": "000000"},
        )
        check("wrong OTP is 400", bad_otp.status_code == 400, detail(bad_otp))

        verified = client.post(
            f"{USER}/auth/verify-otp",
            json={"email": email, "otp": ok.json()["demo_otp"]},
        )
        check("verify OTP", verified.status_code == 200 and verified.json()["is_verified"] is True, detail(verified))

        dup_email = client.post(
            f"{USER}/auth/register",
            json={"username": f"other_{stamp}", "email": email, "password": "secret123"},
        )
        check("duplicate email", dup_email.status_code == 409, detail(dup_email))

        dup_name = client.post(
            f"{USER}/auth/register",
            json={"username": username, "email": f"x_{stamp}@campus.edu", "password": "secret123"},
        )
        check("duplicate username", dup_name.status_code == 409, detail(dup_name))

        short = client.post(
            f"{USER}/auth/register",
            json={"username": f"ab_{stamp}", "email": f"ab_{stamp}@campus.edu", "password": "123"},
        )
        check("short password is 422", short.status_code == 422, detail(short))

        good = client.post(
            f"{USER}/auth/login",
            json={"username": username, "password": "secret123"},
        )
        check("login success", good.status_code == 200 and "access_token" in good.json(), detail(good))
        token = good.json()["access_token"]

        by_email = client.post(
            f"{USER}/auth/login",
            json={"username": email, "password": "secret123"},
        )
        check("login by email", by_email.status_code == 200, detail(by_email))

        bad = client.post(
            f"{USER}/auth/login",
            json={"username": username, "password": "wrongpass"},
        )
        check("wrong password is 401", bad.status_code == 401, detail(bad))

        naked = client.post(
            f"{ITEM}/items",
            json={
                "title": "Lost keys",
                "description": "A keyring near the gate",
                "category": "Keys",
                "type": "LOST",
                "location": "Gate",
                "event_date": str(date.today()),
            },
        )
        check("create item without token is 401", naked.status_code == 401, detail(naked))

        me = client.get(f"{USER}/users/me", headers=auth(token))
        check("current user", me.status_code == 200 and me.json()["username"] == username, detail(me))

        print("\nITEM")
        owner, owner_token = register_and_login(client, stamp, "owner")
        other, other_token = register_and_login(client, stamp, "other")

        lost = client.post(
            f"{ITEM}/items",
            headers=auth(owner_token),
            json={
                "title": f"Lost wallet {stamp}",
                "description": "Brown wallet with a student card",
                "category": "Wallet",
                "type": "LOST",
                "location": "Library hall",
                "event_date": str(date.today()),
            },
        )
        check("create LOST item", lost.status_code == 201 and lost.json()["status"] == "OPEN", detail(lost))
        lost_id = lost.json()["id"] if lost.status_code == 201 else 0

        found = client.post(
            f"{ITEM}/items",
            headers=auth(owner_token),
            json={
                "title": f"Found umbrella {stamp}",
                "description": "Blue umbrella by the canteen",
                "category": "Other",
                "type": "FOUND",
                "location": "Canteen",
                "event_date": str(date.today()),
            },
        )
        check("create FOUND item", found.status_code == 201 and found.json()["type"] == "FOUND", detail(found))
        found_id = found.json()["id"] if found.status_code == 201 else 0

        listed = client.get(f"{ITEM}/items", params={"keyword": stamp, "type": "LOST"})
        check(
            "filter by keyword and type",
            listed.status_code == 200 and any(row["id"] == lost_id for row in listed.json()) and all(row["type"] == "LOST" for row in listed.json()),
            detail(listed),
        )

        one = client.get(f"{ITEM}/items/{lost_id}")
        check("get item detail", one.status_code == 200 and one.json()["reporter_id"] == owner["id"], detail(one))

        missing = client.get(f"{ITEM}/items/999999")
        check("missing item is 404", missing.status_code == 404, detail(missing))

        edited = client.put(
            f"{ITEM}/items/{lost_id}",
            headers=auth(owner_token),
            json={"title": f"Lost wallet updated {stamp}"},
        )
        check("owner can update", edited.status_code == 200 and "updated" in edited.json()["title"], detail(edited))

        sneaky = client.put(
            f"{ITEM}/items/{lost_id}",
            headers=auth(other_token),
            json={"title": "I should not change this"},
        )
        check("other user cannot update", sneaky.status_code == 403, detail(sneaky))

        status_ignored = client.put(
            f"{ITEM}/items/{lost_id}",
            headers=auth(owner_token),
            json={"location": "Library hall west"},
        )
        check(
            "normal update cannot resolve an item",
            status_ignored.status_code == 200 and status_ignored.json()["status"] == "OPEN",
            detail(status_ignored),
        )

        extra = client.post(
            f"{ITEM}/items",
            headers=auth(owner_token),
            json={
                "title": f"Temp keys {stamp}",
                "description": "Temporary post for delete",
                "category": "Keys",
                "type": "LOST",
                "location": "Lab",
                "event_date": str(date.today()),
            },
        )
        deleted = client.delete(f"{ITEM}/items/{extra.json()['id']}", headers=auth(owner_token))
        gone = client.get(f"{ITEM}/items/{extra.json()['id']}")
        check("owner can delete", deleted.status_code == 204 and gone.status_code == 404, f"{deleted.status_code} {gone.status_code}")

        forbidden_delete = client.delete(f"{ITEM}/items/{found_id}", headers=auth(other_token))
        check("other user cannot delete", forbidden_delete.status_code == 403, detail(forbidden_delete))

        no_key = client.put(f"{ITEM}/items/{found_id}/resolve")
        check("resolve without service key is 401", no_key.status_code == 401, detail(no_key))

        print("\nCLAIM")
        bad_item = client.post(
            f"{CLAIM}/claims",
            headers=auth(other_token),
            json={"item_id": 999999, "message": "This item does not exist"},
        )
        check("claim with invalid item id is 404", bad_item.status_code == 404, detail(bad_item))

        forged = jwt.encode(
            {"sub": "999999", "username": "ghost", "role": "USER"},
            SECRET,
            algorithm="HS256",
        )
        invalid_user = client.post(
            f"{CLAIM}/claims",
            headers=auth(forged),
            json={"item_id": found_id, "message": "I am not a real user"},
        )
        check("invalid claimant is rejected", invalid_user.status_code == 401, detail(invalid_user))

        claimed = client.post(
            f"{CLAIM}/claims",
            headers=auth(other_token),
            json={"item_id": found_id, "message": "The handle is taped and the color is blue."},
        )
        check("claim an OPEN item", claimed.status_code == 201 and claimed.json()["status"] == "PENDING", detail(claimed))
        claim_id = claimed.json()["id"] if claimed.status_code == 201 else 0

        duplicate = client.post(
            f"{CLAIM}/claims",
            headers=auth(other_token),
            json={"item_id": found_id, "message": "Trying to claim the same item again."},
        )
        check("duplicate active claim is 409", duplicate.status_code == 409, detail(duplicate))

        outsider_approve = client.put(f"{CLAIM}/claims/{claim_id}/approve", headers=auth(other_token))
        check("claimant cannot approve", outsider_approve.status_code == 403, detail(outsider_approve))

        third, third_token = register_and_login(client, stamp, "third")
        second = client.post(
            f"{CLAIM}/claims",
            headers=auth(third_token),
            json={"item_id": found_id, "message": "I saw this umbrella at the canteen table."},
        )
        check("second person can also claim", second.status_code == 201, detail(second))
        second_id = second.json()["id"] if second.status_code == 201 else 0

        rejected = client.put(f"{CLAIM}/claims/{second_id}/reject", headers=auth(owner_token))
        check("owner can reject", rejected.status_code == 200 and rejected.json()["status"] == "REJECTED", detail(rejected))
        still_open = client.get(f"{ITEM}/items/{found_id}")
        check("reject does not resolve the item", still_open.json().get("status") == "OPEN", detail(still_open))

        approve_rejected = client.put(f"{CLAIM}/claims/{second_id}/approve", headers=auth(owner_token))
        check("cannot approve a rejected claim", approve_rejected.status_code == 409, detail(approve_rejected))

        mine = client.get(f"{CLAIM}/claims/my", headers=auth(other_token))
        check("list my claims", mine.status_code == 200 and any(row["id"] == claim_id for row in mine.json()), detail(mine))

        inbox = client.get(f"{CLAIM}/claims/item/{found_id}", headers=auth(owner_token))
        check("owner lists claims of the item", inbox.status_code == 200 and len(inbox.json()) >= 2, detail(inbox))

        hidden = client.get(f"{CLAIM}/claims/item/{found_id}", headers=auth(other_token))
        check("non-owner cannot list item claims", hidden.status_code == 403, detail(hidden))

        print("\nINTEGRATION")
        approved = client.put(f"{CLAIM}/claims/{claim_id}/approve", headers=auth(owner_token))
        check("owner approves claim", approved.status_code == 200 and approved.json()["status"] == "APPROVED", detail(approved))
        resolved = client.get(f"{ITEM}/items/{found_id}")
        check(
            "approved claim resolves the item through REST",
            resolved.status_code == 200 and resolved.json()["status"] == "RESOLVED",
            detail(resolved),
        )

        reject_approved = client.put(f"{CLAIM}/claims/{claim_id}/reject", headers=auth(owner_token))
        check("cannot reject an approved claim", reject_approved.status_code == 409, detail(reject_approved))

        again = client.post(
            f"{CLAIM}/claims",
            headers=auth(third_token),
            json={"item_id": found_id, "message": "Trying to claim a resolved item now."},
        )
        check("cannot claim a RESOLVED item", again.status_code == 409, detail(again))

        # A rejected claimant may try again on a different OPEN item.
        retry_item = client.post(
            f"{ITEM}/items",
            headers=auth(owner_token),
            json={
                "title": f"Found bottle {stamp}",
                "description": "Clear bottle left in class",
                "category": "Other",
                "type": "FOUND",
                "location": "Room B",
                "event_date": str(date.today()),
            },
        )
        retry = client.post(
            f"{CLAIM}/claims",
            headers=auth(third_token),
            json={"item_id": retry_item.json()["id"], "message": "My previous claim was rejected, this is a new item."},
        )
        check("rejected user can claim a different OPEN item", retry.status_code == 201, detail(retry))

        admin = client.post(
            f"{USER}/auth/login",
            json={"username": "admin", "password": os.getenv("ADMIN_PASSWORD", "admin123")},
        )
        check("seeded admin can log in", admin.status_code == 200 and admin.json()["user"]["role"] == "ADMIN", detail(admin))
        if admin.status_code == 200 and retry.status_code == 201:
            admin_token = admin.json()["access_token"]
            admin_reject = client.put(
                f"{CLAIM}/claims/{retry.json()['id']}/reject",
                headers=auth(admin_token),
            )
            check("admin can reject someone else's claim", admin_reject.status_code == 200, detail(admin_reject))

        print("\nDELETE ITEM CLEARS CLAIMS")
        doomed = client.post(
            f"{ITEM}/items",
            headers=auth(owner_token),
            json={
                "title": f"Doomed post {stamp}",
                "description": "This post will be deleted with its claim",
                "category": "Other",
                "type": "LOST",
                "location": "Gate",
                "event_date": str(date.today()),
            },
        )
        doomed_id = doomed.json()["id"]
        doomed_claim = client.post(
            f"{CLAIM}/claims",
            headers=auth(other_token),
            json={"item_id": doomed_id, "message": "I think this old post is mine."},
        )
        removed = client.delete(f"{ITEM}/items/{doomed_id}", headers=auth(owner_token))
        leftover = client.get(f"{CLAIM}/claims/my", headers=auth(other_token))
        still_there = any(row["item_id"] == doomed_id for row in leftover.json()) if leftover.status_code == 200 else True
        replacement = client.post(
            f"{ITEM}/items",
            headers=auth(owner_token),
            json={
                "title": f"Replacement post {stamp}",
                "description": "A new post after the old one was deleted",
                "category": "Other",
                "type": "LOST",
                "location": "Gate",
                "event_date": str(date.today()),
            },
        )
        replacement_id = replacement.json()["id"] if replacement.status_code == 201 else 0
        inherited = client.get(f"{CLAIM}/claims/item/{replacement_id}", headers=auth(owner_token))
        check(
            "deleting an item removes its claims",
            doomed_claim.status_code == 201 and removed.status_code == 204 and not still_there,
            f"claim={doomed_claim.status_code} delete={removed.status_code} leftover={still_there}",
        )
        check(
            "a new item does not inherit claims from a deleted item",
            replacement.status_code == 201 and inherited.status_code == 200 and inherited.json() == [],
            f"new={replacement.status_code} claims={inherited.text[:120]}",
        )


def test_client_unavailable() -> None:
    print("\nITEM CLIENT")
    sys.path.insert(0, str(ROOT / "services" / "claim-service"))
    from app.clients.item_client import ItemServiceClient

    client = ItemServiceClient("http://127.0.0.1:59999", SERVICE_KEY)
    try:
        client.get_item(1)
        check("unreachable Item Service is 503", False, "no exception")
    except HTTPException as exc:
        check("unreachable Item Service is 503", exc.status_code == 503, exc.detail)


def test_concurrency() -> None:
    print("\nCONCURRENCY")
    stamp = uuid.uuid4().hex[:8]
    with httpx.Client(timeout=20.0) as client:
        owner, owner_token = register_and_login(client, stamp, "race_owner")
        first, first_token = register_and_login(client, stamp, "race_a")
        second, second_token = register_and_login(client, stamp, "race_b")
        item = client.post(
            f"{ITEM}/items",
            headers=auth(owner_token),
            json={
                "title": f"Race umbrella {stamp}",
                "description": "One umbrella, two people reach for it",
                "category": "Other",
                "type": "FOUND",
                "location": "Gate",
                "event_date": str(date.today()),
            },
        )
        item_id = item.json()["id"]

        def claim_once(token: str) -> int:
            with httpx.Client(timeout=20.0) as local:
                response = local.post(
                    f"{CLAIM}/claims",
                    headers=auth(token),
                    json={"item_id": item_id, "message": "I can describe the handle color."},
                )
                return response.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            duplicate = list(pool.map(claim_once, [first_token, first_token]))
        check(
            "two claims at once from one user: one wins",
            sorted(duplicate) == [201, 409],
            str(duplicate),
        )

        other = client.post(
            f"{CLAIM}/claims",
            headers=auth(second_token),
            json={"item_id": item_id, "message": "I left it by the gate this morning."},
        )
        check("a second person can still claim", other.status_code == 201, detail(other))
        inbox = client.get(f"{CLAIM}/claims/item/{item_id}", headers=auth(owner_token))
        pending_ids = [row["id"] for row in inbox.json() if row["status"] == "PENDING"]

        def approve_once(claim_id: int) -> int:
            with httpx.Client(timeout=20.0) as local:
                response = local.put(
                    f"{CLAIM}/claims/{claim_id}/approve",
                    headers=auth(owner_token),
                )
                return response.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            decided = list(pool.map(approve_once, pending_ids[:2]))
        resolved = client.get(f"{ITEM}/items/{item_id}")
        approved = client.get(f"{CLAIM}/claims/item/{item_id}", headers=auth(owner_token))
        approved_count = sum(1 for row in approved.json() if row["status"] == "APPROVED")
        check(
            "two approves at once: one wins, item resolves once",
            sorted(decided) == [200, 409]
            and resolved.json().get("status") == "RESOLVED"
            and approved_count == 1,
            f"codes={decided} status={resolved.json().get('status')} approved={approved_count}",
        )


def main() -> int:
    test_client_unavailable()
    test_rollback()
    test_api()
    test_concurrency()
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
