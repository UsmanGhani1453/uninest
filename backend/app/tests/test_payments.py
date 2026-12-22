from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.tests.test_main import _raw_collection, _register, _request_seat
from app.tests.test_saved_and_messages import API, _admin, _headers, _people

TODAY = datetime.now(timezone(timedelta(hours=5))).date()


def _pay(client, booking_id, headers, **changes):
    body = {"kind": "rent", "amount": 5000, "paid_on": TODAY.isoformat(), "method": "cash", **changes}
    return client.post(f"{API}/bookings/{booking_id}/payments", json=body, headers=headers)


def _titles(client, headers):
    return [item["title"] for item in client.get(f"{API}/notifications", headers=headers).json()["items"]]


def test_recording_questioning_and_removing_payments():
    with TestClient(app) as client:
        admin = _admin(client)
        owner, student, (listing_id,) = _people(client)
        booking = _request_seat(client, listing_id, student)
        rent = int(booking["monthly_rent_snapshot"])
        assert booking["payments"] == []
        assert _pay(client, booking["id"], owner).status_code == 409  # not approved yet
        client.patch(f"{API}/bookings/{booking['id']}/status", json={"status": "approved"}, headers=owner)

        def seen(headers, path="owner"):
            (item,) = client.get(f"{API}/bookings/{path}", headers=headers).json()
            return item

        part = _pay(client, booking["id"], owner, amount=rent - 1, method="jazzcash")
        assert part.status_code == 201
        assert _pay(client, booking["id"], owner, kind="deposit", amount=rent * 2).status_code == 201
        assert seen(admin)["commission_is_due"] is False  # a deposit isn't rent, and the month isn't complete
        rest = _pay(client, booking["id"], owner, amount=1).json()
        assert seen(admin)["commission_is_due"] is True and seen(owner)["commission_is_due"] is True
        mine = seen(student, "mine")
        assert len(mine["payments"]) == 3 and not any("commission" in key for key in mine)
        assert _titles(client, student).count("Payment recorded") == 3

        path = f"{API}/bookings/{booking['id']}/payments/{rest['id']}"
        assert client.put(f"{path}/question", json={"reason": " no "}, headers=student).status_code == 422
        for reason in ("I never paid {this}", "I paid it in January"):
            assert client.put(f"{path}/question", json={"reason": reason}, headers=student).status_code == 204
        assert seen(owner)["payments"][-1]["question"] == "I paid it in January"
        assert seen(admin)["commission_is_due"] is False
        assert _titles(client, owner).count("Payment questioned") == 1
        assert _titles(client, admin).count("Payment questioned") == 1
        assert client.delete(f"{path}/question", headers=student).status_code == 204
        assert seen(admin)["commission_is_due"] is True

        assert client.delete(path, headers=owner).status_code == 204
        assert client.delete(path, headers=owner).status_code == 409
        assert client.put(f"{path}/question", json={"reason": "It was right"}, headers=student).status_code == 409
        assert [item["is_removed"] for item in seen(student, "mine")["payments"]].count(True) == 1
        assert seen(admin)["commission_is_due"] is False
        assert _pay(client, booking["id"], owner, amount=1).status_code == 201  # a removed one can be recorded again

        # A cancelled booking keeps its history but takes no new payments.
        client.patch(f"{API}/bookings/{booking['id']}/status", json={"status": "cancelled"}, headers=owner)
        assert _pay(client, booking["id"], owner, amount=77).status_code == 409
        assert len(seen(student, "mine")["payments"]) == 4


def test_payment_limits_and_who_may_use_them():
    with TestClient(app) as client:
        admin = _admin(client)
        owner, student, (listing_id,) = _people(client)
        booking = _request_seat(client, listing_id, student)
        client.patch(f"{API}/bookings/{booking['id']}/status", json={"status": "approved"}, headers=owner)
        for bad in ({"amount": 0}, {"amount": -5}, {"amount": 10_000_001}, {"kind": "gift"}, {"method": "coins"},
                    {"paid_on": (TODAY + timedelta(days=1)).isoformat()}, {"paid_on": "2006-01-01"}):
            assert _pay(client, booking["id"], owner, **bad).status_code == 422, bad
        with ThreadPoolExecutor(4) as pool:
            codes = sorted(pool.map(lambda _: _pay(client, booking["id"], owner).status_code, range(4)))
        assert codes == [201, 409, 409, 409]
        assert _raw_collection("payments").count_documents({}) == 1

        payment_id = str(_raw_collection("payments").find_one()["_id"])
        path = f"{API}/bookings/{booking['id']}/payments/{payment_id}"
        other_owner = _headers(_register(client, "owner", "Other Owner"))
        other_student = _headers(_register(client, "student", "Other Student"))
        assert _pay(client, booking["id"], other_owner).status_code == 404
        assert client.delete(path, headers=other_owner).status_code == 404
        assert client.put(f"{path}/question", json={"reason": "Not mine"}, headers=other_student).status_code == 404
        for headers in (student, admin):
            assert _pay(client, booking["id"], headers).status_code == 403
            assert client.delete(path, headers=headers).status_code == 403
        assert client.put(f"{path}/question", json={"reason": "Not mine"}, headers=owner).status_code == 403
        assert _pay(client, "nonsense", owner).status_code == 404
        assert client.delete(f"{API}/bookings/{booking['id']}/payments/nonsense", headers=owner).status_code == 404
        assert client.post(f"{API}/bookings/{booking['id']}/payments", json={}).status_code == 401
