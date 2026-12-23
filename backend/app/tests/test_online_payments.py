import re
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.core.production import unsafe_settings
from app.main import app
from app.services import safepay
from app.services.online_payments import settle_open_checkouts
from app.tests.test_main import _raw_collection, _register, _request_seat
from app.tests.test_payments import _pay, _titles
from app.tests.test_saved_and_messages import API, _headers, _people


@pytest.fixture
def fake_safepay(monkeypatch):
    """Answers like Safepay's test server, without the internet."""
    server = SimpleNamespace(payments={}, down=False)

    def send(method, path, body):
        if server.down:
            raise safepay.SafepayError("down")
        if path == "/order/payments/v3/":
            tracker = f"track_{len(server.payments) + 1}"
            server.payments[tracker] = {
                "token": tracker, "state": safepay.STARTED,
                "purchase_totals": {"quote_amount": {"currency": body["currency"], "amount": body["amount"]}},
            }
            return {"data": {"tracker": {"token": tracker}}}
        if path == "/client/passport/v1/token":
            return {"data": "short-lived"}
        return {"data": server.payments[path.rsplit("/", 1)[1]]}

    monkeypatch.setattr(safepay, "_send", send)
    monkeypatch.setattr(settings, "SAFEPAY_PUBLIC_KEY", "sec_test")
    monkeypatch.setattr(settings, "SAFEPAY_SECRET_KEY", "test-secret")
    return server


def _approved(client, deposit=20000):
    owner, student, (listing_id,) = _people(client, [{"security_deposit": deposit}])
    booking = _request_seat(client, listing_id, student)
    path = f"{API}/bookings/{booking['id']}/online-deposit"
    assert client.post(path, headers=student).status_code == 409  # not approved yet
    client.patch(f"{API}/bookings/{booking['id']}/status", json={"status": "approved"}, headers=owner)
    return owner, student, booking["id"], path


def _mine(client, student):
    (item,) = client.get(f"{API}/bookings/mine", headers=student).json()
    return item


def test_paying_a_deposit_online(fake_safepay):
    with TestClient(app) as client:
        owner, student, booking_id, path = _approved(client)
        assert _mine(client, student)["can_pay_online"] is True
        url = client.post(path, headers=student).json()["url"]
        assert url.startswith("https://sandbox.api.getsafepay.com/embedded/?") and "test-secret" not in url
        assert "redirect_url=http%3A%2F%2Flocalhost%3A5173%2Fbookings&" in url  # Safepay adds ?tracker= to it
        (tracker,) = re.findall(r"tracker=(track_\d+)", url)
        assert fake_safepay.payments[tracker]["purchase_totals"]["quote_amount"]["amount"] == 2_000_000  # paisa
        client.post(path, headers=student)
        assert len(fake_safepay.payments) == 1  # trying again opens the same payment

        # Coming back isn't proof: only Safepay's answer counts, and only for the full amount.
        check = f"{API}/online-payments/{tracker}/check"
        assert client.post(check, headers=student).json() == {"paid": False}
        assert client.post(check, headers=_headers(_register(client, "student", "Someone Else"))).status_code == 404
        assert client.post(check, headers=owner).status_code == 403
        payment = fake_safepay.payments[tracker]
        payment["state"] = safepay.PAID
        payment["purchase_totals"]["quote_amount"]["amount"] = 100
        assert client.post(check, headers=student).status_code == 502
        assert _mine(client, student)["payments"] == []
        payment["purchase_totals"]["quote_amount"]["amount"] = 2_000_000
        for _ in range(2):
            assert client.post(check, headers=student).json() == {"paid": True}

        item = _mine(client, student)
        assert item["can_pay_online"] is False
        (paid,) = item["payments"]
        assert (paid["kind"], paid["amount"], paid["method"]) == ("deposit", 20000, "online")
        for person in (student, owner):
            assert _titles(client, person).count("Deposit paid online") == 1
        assert client.post(path, headers=student).status_code == 409
        # Nobody can remove or question it, or record one by hand.
        record = f"{API}/bookings/{booking_id}/payments/{paid['id']}"
        assert client.delete(record, headers=owner).status_code == 404
        assert client.put(f"{record}/question", json={"reason": "Not mine"}, headers=student).status_code == 404
        assert _pay(client, booking_id, owner, method="online").status_code == 422


def test_a_payment_is_found_when_the_student_never_comes_back(fake_safepay):
    with TestClient(app) as client:
        owner, student, booking_id, path = _approved(client)
        client.post(path, headers=student)
        fake_safepay.payments["track_1"]["state"] = safepay.PAID
        client.portal.call(settle_open_checkouts)
        assert len(_mine(client, student)["payments"]) == 1
        # It stays recorded after the booking is cancelled, so the money can be returned.
        client.patch(f"{API}/bookings/{booking_id}/status", json={"status": "cancelled"}, headers=owner)
        assert len(_mine(client, student)["payments"]) == 1

        # An earlier try that did go through is noticed before the student pays twice.
        owner, student, _, path = _approved(client)
        client.post(path, headers=student)
        fake_safepay.payments["track_2"]["state"] = safepay.PAID
        assert client.post(path, headers=student).status_code == 409
        assert len(fake_safepay.payments) == 2 and len(_mine(client, student)["payments"]) == 1


def test_when_online_payment_is_refused(fake_safepay, monkeypatch):
    with TestClient(app) as client:
        owner, student, booking_id, path = _approved(client)
        assert client.post(path, headers=_headers(_register(client, "student", "Someone Else"))).status_code == 404
        assert client.post(path, headers=owner).status_code == 403
        fake_safepay.down = True
        assert client.post(path, headers=student).status_code == 502
        assert _raw_collection("online_checkouts").count_documents({}) == 0
        fake_safepay.down = False
        assert _pay(client, booking_id, owner, kind="deposit", amount=20000).status_code == 201
        assert client.post(path, headers=student).status_code == 409
        _, no_deposit, _, free = _approved(client, deposit=0)
        assert client.post(free, headers=no_deposit).status_code == 409

        # Off without keys, and off everywhere but on a developer's computer.
        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        assert client.post(path, headers=student).status_code == 404
        assert _mine(client, student)["can_pay_online"] is False
        monkeypatch.setattr(settings, "ENVIRONMENT", "local")
        monkeypatch.setattr(settings, "SAFEPAY_SECRET_KEY", "")
        assert client.post(path, headers=student).status_code == 404
    for environment in ("staging", "production"):
        live = Settings(_env_file=None, ENVIRONMENT=environment, SAFEPAY_SECRET_KEY="x")
        assert any("test mode" in problem for problem in unsafe_settings(live))
