from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from beanie import PydanticObjectId
from fastapi.testclient import TestClient

from app.main import app
from app.routers import saved
from app.tests.test_main import (
    _email_text, _owner_with_verified_listings, _raw_collection, _register, _request_seat,
)
from scripts import backup

API = "/api/v1"


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _people(client: TestClient, listings: list[dict] | None = None):
    owner, ids = _owner_with_verified_listings(client, listings or [{}])
    return _headers(owner), _headers(_register(client, "student", "Ayesha Khan", "+92 300 1234567")), ids


def _start(client: TestClient, headers: dict, text: str, **target):
    return client.post(f"{API}/conversations", json={"text": text, **target}, headers=headers)


def test_umt_is_a_campus_to_search_near():
    with TestClient(app) as client:
        campuses = {item["short"]: item for item in client.get(f"{API}/areas/universities").json()}
        assert campuses["UMT"]["name"] == "University of Management and Technology"
        _, (listing_id,) = _owner_with_verified_listings(client, [{"area": "Johar Town"}])
        found = client.get(f"{API}/listings", params={"near": campuses["UMT"]["name"], "within_km": 5}).json()
        assert [item["id"] for item in found] == [listing_id]


def test_students_can_save_places_and_see_the_public_ones(monkeypatch):
    with TestClient(app) as client:
        owner, student, (first, second) = _people(client, [{"title": "First place"}, {"title": "Second place"}])

        def ids():
            answer = client.get(f"{API}/saved", headers=student).json()
            return [item["id"] for item in answer["listings"]], answer["unavailable_count"]

        assert ids() == ([], 0)
        for listing_id in (first, second, first):  # saving again changes nothing
            assert client.put(f"{API}/saved/{listing_id}", headers=student).status_code == 204
        assert ids() == ([second, first], 0)
        with ThreadPoolExecutor(4) as pool:
            assert set(pool.map(lambda _: client.put(f"{API}/saved/{first}", headers=student).status_code, range(4))) == {204}
        assert _raw_collection("saved_places").count_documents({}) == 2

        # Hidden places are only counted, and come back when they are available again.
        client.patch(f"{API}/listings/{first}", json={"is_available": False}, headers=owner)
        assert ids() == ([second], 1)
        assert client.put(f"{API}/saved/{first}", headers=student).status_code == 404
        client.patch(f"{API}/listings/{first}", json={"is_available": True}, headers=owner)
        assert ids() == ([second, first], 0)

        monkeypatch.setattr(saved, "MAX_SAVED", 1)
        assert client.delete(f"{API}/saved/{first}", headers=student).status_code == 204
        assert client.put(f"{API}/saved/{second}", headers=student).status_code == 204
        assert client.put(f"{API}/saved/{first}", headers=student).status_code == 409

        # Saved places are each student's own, and go with a deleted listing.
        other = _headers(_register(client, "student", "Other Student"))
        assert client.get(f"{API}/saved", headers=other).json()["listings"] == []
        assert client.delete(f"{API}/listings/{second}", headers=owner).status_code == 204
        assert ids() == ([], 0)
        assert _raw_collection("saved_places").count_documents({}) == 0

        assert client.put(f"{API}/saved/nonsense", headers=student).status_code == 404
        assert client.get(f"{API}/saved", headers=owner).status_code == 403
        assert client.get(f"{API}/saved").status_code == 401


def test_student_and_owner_can_message_each_other(sent_emails):
    with TestClient(app) as client:
        owner, student, (listing_id,) = _people(client)

        def unread(headers):
            return client.get(f"{API}/notifications", headers=headers).json()["unread_messages"]

        started = _start(client, student, "  Is the <b>wifi</b> fast?\nThanks ", listing_id=listing_id)
        assert started.status_code == 201, started.text
        conversation = started.json()
        thread = f"{API}/conversations/{conversation['id']}/messages"
        assert conversation["other_name"] == "Regression O."
        assert (unread(owner), unread(student)) == (1, 0)

        (email,) = sent_emails
        assert email["Subject"] == "New message about Regression listing"
        assert "Ayesha K. sent you a message" in _email_text(email)
        assert "/messages" in _email_text(email)
        html = email.get_body(("html",)).get_content()
        assert "&lt;b&gt;wifi" in html and "<b>wifi" not in html

        # More messages before the owner reads don't send more emails, and it stays one conversation.
        again = _start(client, student, "Hello?", listing_id=listing_id)
        assert again.json()["id"] == conversation["id"]
        assert len(sent_emails) == 1

        (listed,) = client.get(f"{API}/conversations", headers=owner).json()
        assert listed["other_name"] == "Ayesha K." and listed["unread_count"] == 2
        assert listed["last_message_text"] == "Hello?" and not listed["last_message_mine"]

        opened = client.get(thread, headers=owner).json()
        assert [(item["text"], item["mine"]) for item in opened["messages"]] == [
            ("Is the <b>wifi</b> fast?\nThanks", False), ("Hello?", False),
        ]
        assert unread(owner) == 0
        # Neither side's email or phone is given away.
        everything = str([opened, listed, conversation, client.get(thread, headers=student).json()])
        assert "@example.com" not in everything and "300 1234567" not in everything

        # The student has the page open just now, so the answer isn't emailed; later ones are.
        assert client.post(thread, json={"text": "Yes, very."}, headers=owner).status_code == 201
        assert unread(student) == 1 and len(sent_emails) == 1
        client.get(thread, headers=student)
        _raw_collection("conversations").update_one(
            {}, {"$set": {"student_seen_at": datetime.now(timezone.utc) - timedelta(minutes=5)}}
        )
        client.post(thread, json={"text": "Come and see it."}, headers=owner)
        assert len(sent_emails) == 2 and "Regression O. sent you" in _email_text(sent_emails[-1])


def test_only_the_two_people_can_use_a_conversation():
    with TestClient(app) as client:
        owner, student, (listing_id,) = _people(client)
        conversation = _start(client, student, "Hello", listing_id=listing_id).json()
        thread = f"{API}/conversations/{conversation['id']}/messages"

        stranger = _headers(_register(client, "student", "Nosy Student"))
        other_owner, _ = _owner_with_verified_listings(client, [{}])
        for headers in (stranger, _headers(other_owner)):
            assert client.get(thread, headers=headers).status_code == 404
            assert client.post(thread, json={"text": "Hi"}, headers=headers).status_code == 404
            assert client.get(f"{API}/conversations", headers=headers).json() == []
        assert client.get(thread).status_code == 401

        assert client.post(thread, json={"text": "   "}, headers=student).status_code == 422
        assert client.post(thread, json={"text": "x" * 2001}, headers=student).status_code == 422
        assert _start(client, student, "Hello").status_code == 422
        assert _start(client, student, "Hello", listing_id="nonsense").status_code == 404
        # Owners can't write to students out of the blue.
        assert _start(client, owner, "Come here!", listing_id=listing_id).status_code == 403

        _raw_collection("users").update_many({"role": "student"}, {"$set": {"is_verified": False}})
        assert client.post(thread, json={"text": "Hi"}, headers=student).status_code == 403


def test_either_side_of_a_booking_can_start_a_conversation():
    with TestClient(app) as client:
        owner, student, (listing_id,) = _people(client)
        booking = _request_seat(client, listing_id, student)
        # A booked place can be hidden from the search, but its people still need to talk.
        client.patch(f"{API}/listings/{listing_id}", json={"is_available": False}, headers=owner)
        assert _start(client, student, "Hi", listing_id=listing_id).status_code == 404
        from_owner = _start(client, owner, "When will you arrive?", booking_id=booking["id"])
        assert from_owner.status_code == 201, from_owner.text
        from_student = _start(client, student, "On Monday.", booking_id=booking["id"])
        assert from_student.json()["id"] == from_owner.json()["id"]

        stranger = _headers(_register(client, "student", "Nosy Student"))
        assert _start(client, stranger, "Hi", booking_id=booking["id"]).status_code == 404

        # Once the listing is gone the messages can be read, not added to.
        client.patch(f"{API}/bookings/{booking['id']}/status", json={"status": "cancelled"}, headers=student)
        assert client.delete(f"{API}/listings/{listing_id}", headers=owner).status_code == 204
        thread = f"{API}/conversations/{from_owner.json()['id']}/messages"
        opened = client.get(thread, headers=student).json()
        assert len(opened["messages"]) == 2 and opened["conversation"]["can_reply"] is False
        assert client.post(thread, json={"text": "Hello?"}, headers=student).status_code == 409


def test_messages_are_limited(monkeypatch):
    with TestClient(app) as client:
        _, student, (listing_id,) = _people(client)
        answers = [_start(client, student, f"Message {n}", listing_id=listing_id).status_code for n in range(61)]
        assert answers == [201] * 60 + [429]


def test_backup_refuses_an_empty_database(monkeypatch, tmp_path):
    monkeypatch.setattr("sys.argv", ["backup", "save"])
    monkeypatch.setattr(backup.save, "__defaults__", (tmp_path,))
    with pytest.raises(SystemExit, match="no records"):
        backup.main()
    assert list(tmp_path.iterdir()) == []


def _admin(client: TestClient) -> dict:
    token = _register(client, "student", "Site Admin")
    user_id = client.get(f"{API}/auth/me", headers=_headers(token)).json()["id"]
    _raw_collection("users").update_one({"_id": PydanticObjectId(user_id)}, {"$set": {"role": "admin"}})
    return _headers(token)


def test_blocking_stops_messages_and_new_requests_both_ways():
    with TestClient(app) as client:
        owner, student, (first, second) = _people(client, [{"title": "First place"}, {"title": "Second place"}])
        conversation = _start(client, student, "Hello", listing_id=first).json()
        path = f"{API}/conversations/{conversation['id']}"
        assert conversation["blocked"] is False and conversation["can_reply"] is True

        for _ in range(2):  # blocking again changes nothing
            assert client.put(f"{path}/block", headers=owner).status_code == 204
        (seen_by_owner,) = client.get(f"{API}/conversations", headers=owner).json()
        (seen_by_student,) = client.get(f"{API}/conversations", headers=student).json()
        assert (seen_by_owner["blocked"], seen_by_owner["can_reply"]) == (True, False)
        # The blocked person isn't told that it was a block.
        assert (seen_by_student["blocked"], seen_by_student["can_reply"]) == (False, False)
        for headers in (owner, student):
            assert client.post(f"{path}/messages", json={"text": "Hi"}, headers=headers).status_code == 409
        # Nor can they get around it through another of the owner's places, or a request's message.
        assert _start(client, student, "Hi", listing_id=second).status_code == 403
        request = {"listing_id": second, "move_in_date": "2099-01-01", "duration_months": 1, "student_message": "Hi"}
        assert client.post(f"{API}/bookings", json=request, headers=student).status_code == 403

        # Only the one who blocked can undo it.
        assert client.delete(f"{path}/block", headers=student).status_code == 204
        assert client.post(f"{path}/messages", json={"text": "Hi"}, headers=student).status_code == 409
        assert client.delete(f"{path}/block", headers=owner).status_code == 204
        assert client.post(f"{path}/messages", json={"text": "Hi"}, headers=student).status_code == 201
        assert client.post(f"{API}/bookings", json=request, headers=student).status_code == 201

        stranger = _headers(_register(client, "student", "Nosy Student"))
        assert client.put(f"{path}/block", headers=stranger).status_code == 404


def test_admins_can_read_a_conversation_only_while_it_is_reported():
    with TestClient(app) as client:
        admin = _admin(client)
        owner, student, (listing_id,) = _people(client)
        conversation = _start(client, student, "Send me money first", listing_id=listing_id).json()
        path = f"{API}/conversations/{conversation['id']}"
        assert client.get(f"{path}/messages", headers=admin).status_code == 403
        assert client.get(f"{API}/admin/reports", headers=admin).json() == []

        report = {"reason": "scam", "details": "  Asked for money "}
        assert client.post(f"{path}/report", json={"reason": "bored"}, headers=owner).status_code == 422
        assert client.post(f"{path}/report", json=report, headers=owner).status_code == 204
        assert client.post(f"{path}/report", json=report, headers=owner).status_code == 409
        stranger = _headers(_register(client, "student", "Nosy Student"))
        assert client.post(f"{path}/report", json=report, headers=stranger).status_code == 404

        notified = client.get(f"{API}/notifications", headers=admin).json()
        assert [item["event_type"] for item in notified["items"]] == ["conversation_reported"]
        assert client.get(f"{API}/notifications", headers=student).json()["items"] == []

        (listed,) = client.get(f"{API}/admin/reports", headers=admin).json()
        assert (listed["reason"], listed["details"]) == ("scam", "Asked for money")
        assert listed["reporter"]["name"] == "Regression Owner" and listed["reported"]["name"] == "Ayesha Khan"
        messages = f"{API}/admin/reports/{listed['id']}/messages"
        (message,) = client.get(messages, headers=admin).json()
        assert message["text"] == "Send me money first" and message["from_reported"] is True
        for headers in (owner, student):
            assert client.get(f"{API}/admin/reports", headers=headers).status_code == 403
            assert client.get(messages, headers=headers).status_code == 403

        handled = f"{API}/admin/reports/{listed['id']}/handled"
        assert client.patch(handled, headers=owner).status_code == 403
        assert client.patch(handled, headers=admin).status_code == 204
        assert client.get(f"{API}/admin/reports", headers=admin).json() == []
        assert client.get(messages, headers=admin).status_code == 404
        # A new problem can be reported again.
        assert client.post(f"{path}/report", json=report, headers=owner).status_code == 204


def test_suspending_an_owner_hides_everything_until_restored(sent_emails):
    with TestClient(app) as client:
        admin = _admin(client)
        owner, student, (first, second) = _people(client, [{"title": "First place"}, {"title": "Second place"}])
        me = client.get(f"{API}/auth/me", headers=owner).json()
        waiting = _request_seat(client, first, student)
        client.put(f"{API}/saved/{second}", headers=student)
        conversation = _start(client, student, "Hello", listing_id=first).json()
        path = f"{API}/admin/accounts/{me['id']}/suspension"

        def seen():
            return (
                len(client.get(f"{API}/listings").json()),
                client.get(f"{API}/listings/{second}").status_code,
                len(client.get(f"{API}/saved", headers=student).json()["listings"]),
                client.get(f"{API}/conversations", headers=student).json()[0]["can_reply"],
            )

        def sign_in():
            return client.post(f"{API}/auth/login", json={"email": me["email"], "password": "SecurePass123!"})

        assert seen() == (2, 200, 1, True)
        for headers in (owner, student):
            assert client.put(path, json={"reason": "Asked for money"}, headers=headers).status_code == 403
            assert client.get(f"{API}/admin/accounts", headers=headers).status_code == 403
        assert client.put(path, json={"reason": "  x  "}, headers=admin).status_code == 422
        assert client.put(path, json={"reason": "Asked for money"}, headers=admin).json() == {"open_bookings": 1}

        assert seen() == (0, 404, 0, False)
        assert client.get(f"{API}/auth/me", headers=owner).status_code == 401
        assert sign_in().status_code == 403 and "suspended" in sign_in().json()["detail"]
        assert client.get(f"{API}/listings/{second}", headers=admin).status_code == 200
        body = {"listing_id": second, "move_in_date": "2099-01-01", "duration_months": 1}
        assert client.post(f"{API}/bookings", json=body, headers=student).status_code == 404
        assert client.put(f"{API}/saved/{first}", headers=student).status_code == 404
        thread = f"{API}/conversations/{conversation['id']}/messages"
        assert client.post(thread, json={"text": "Hello?"}, headers=student).status_code == 409
        status = f"{API}/bookings/{waiting['id']}/status"
        assert client.patch(status, json={"status": "approved"}, headers=admin).status_code == 409
        before = len(sent_emails)
        client.post(f"{API}/auth/forgot-password", json={"email": me["email"]})
        assert len(sent_emails) == before

        (listed,) = client.get(f"{API}/admin/accounts", headers=admin).json()
        assert listed["id"] == me["id"] and listed["suspension_reason"] == "Asked for money"

        assert client.delete(path, headers=admin).status_code == 204
        assert client.get(f"{API}/admin/accounts", headers=admin).json() == []
        assert seen() == (2, 200, 1, True)
        assert client.get(f"{API}/auth/me", headers=owner).status_code == 401  # the old sign-in stays ended
        assert sign_in().status_code == 200


def test_suspended_students_and_finding_accounts():
    with TestClient(app) as client:
        admin = _admin(client)
        owner, student, (listing_id,) = _people(client)
        waiting = _request_seat(client, listing_id, student)
        found = client.get(f"{API}/admin/accounts", params={"q": "ayesha k"}, headers=admin).json()
        assert [(item["name"], item["role"], item["is_suspended"]) for item in found] == [("Ayesha Khan", "student", False)]
        assert client.get(f"{API}/admin/accounts", params={"q": ".*"}, headers=admin).json() == []
        path = f"{API}/admin/accounts/{found[0]['id']}/suspension"
        assert client.put(path, json={"reason": "Fake account"}, headers=admin).status_code == 200
        status = f"{API}/bookings/{waiting['id']}/status"
        assert client.patch(status, json={"status": "approved"}, headers=owner).status_code == 409
        assert client.patch(status, json={"status": "rejected"}, headers=owner).status_code == 200

        (own,) = client.get(f"{API}/admin/accounts", params={"q": "Site Admin"}, headers=admin).json()
        for action in (client.delete(f"{API}/admin/accounts/{own['id']}/suspension", headers=admin),
                       client.put(f"{API}/admin/accounts/{own['id']}/suspension", json={"reason": "Oops oops"}, headers=admin)):
            assert action.status_code == 403
        assert client.delete(f"{API}/admin/accounts/nonsense/suspension", headers=admin).status_code == 404
