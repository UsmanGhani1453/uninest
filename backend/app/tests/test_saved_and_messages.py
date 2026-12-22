from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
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
        assert "@example.com" not in everything and "300" not in everything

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
