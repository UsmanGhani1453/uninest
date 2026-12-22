"""Checks for running on a public server: photos, confirmed emails, attempt limits, settings and backups."""

import asyncio
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

from app.core.config import Settings, settings
from app.core.production import unsafe_settings
from app.main import app
from app.services import attempts, password_reset
from app.services.uploads import delete_abandoned_uploads
from app.tests.test_main import (
    PNG_BYTES,
    _age_booking,
    _owner_with_verified_listings,
    _photo_exists,
    _raw_collection,
    _register,
    _request_seat,
)
from scripts import backup

PASSWORD = "SecurePass123!"


def _sign_up(client: TestClient, role: str = "student") -> tuple[str, dict]:
    """Create an account without confirming its email address."""
    email = f"{role}.{uuid4()}@example.com"
    response = client.post(
        "/api/v1/auth/register", json={"full_name": "New Person", "email": email, "password": PASSWORD, "role": role}
    )
    assert response.status_code == 201, response.text
    assert response.json()["user"]["is_verified"] is False
    return email, {"Authorization": f"Bearer {response.json()['access_token']}"}


def _link_token(message) -> str:
    text = message.get_body(("plain",)).get_content()
    assert f"{settings.frontend_url}/confirm-email#token=" in text
    return text.split("#token=")[1].split()[0]


def _upload(client: TestClient, headers: dict):
    return client.post(
        "/api/v1/listings/images", files={"file": ("photo.png", PNG_BYTES, "image/png")}, headers=headers
    )


LISTING = {
    "title": "Room to publish",
    "description": "A clean room for students near the university.",
    "accommodation_type": "room",
    "rent_per_month": 12000,
    "address": "1 Test Road, Lahore",
    "area": "Gulberg",
    "rooms": [{"name": "Room 1", "seat_count": 1}],
}


def test_email_must_be_confirmed_before_booking_or_listing(confirmation_emails):
    with TestClient(app) as client:
        _, (listing_id,) = _owner_with_verified_listings(client, [{}])
        confirmation_emails.clear()
        student_email, student = _sign_up(client)
        _, owner = _sign_up(client, "owner")
        booking = {
            "listing_id": listing_id,
            "move_in_date": (datetime.now() + timedelta(days=30)).date().isoformat(),
            "duration_months": 1,
        }

        refused = client.post("/api/v1/bookings", json=booking, headers=student)
        assert refused.status_code == 403 and student_email in refused.json()["detail"]
        assert client.post("/api/v1/listings", json=LISTING, headers=owner).status_code == 403
        assert _upload(client, owner).status_code == 403

        assert confirmation_emails[0]["To"] == student_email
        tokens = [_link_token(message) for message in confirmation_emails]
        assert tokens[0] not in str(list(_raw_collection("email_confirmations").find()))

        def confirm(token):
            return client.post("/api/v1/auth/confirm-email", json={"token": token}).status_code

        assert confirm("made-up-token") == 400
        # Opening a link twice is fine, and it confirms only its own account.
        assert [confirm(tokens[0]), confirm(tokens[0])] == [204, 204]
        assert client.get("/api/v1/auth/me", headers=student).json()["is_verified"] is True
        assert client.get("/api/v1/auth/me", headers=owner).json()["is_verified"] is False
        assert client.post("/api/v1/bookings", json=booking, headers=student).status_code == 201
        assert confirm(tokens[1]) == 204
        assert _upload(client, owner).status_code == 201
        assert client.post("/api/v1/listings", json=LISTING, headers=owner).status_code == 201


def test_confirmation_links_expire_and_can_be_sent_again(confirmation_emails, monkeypatch):
    with TestClient(app) as client:
        _, headers = _sign_up(client)
        links = _raw_collection("email_confirmations")

        def again():
            return client.post("/api/v1/auth/me/confirmation-email", headers=headers).status_code

        def age(**ago):
            links.update_many({}, {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(**ago)}})

        def confirm(message):
            return client.post("/api/v1/auth/confirm-email", json={"token": _link_token(message)}).status_code

        assert again() == 429  # one was sent moments ago
        age(hours=25)
        assert confirm(confirmation_emails[0]) == 400

        def refuse(_message):
            raise ConnectionRefusedError

        with monkeypatch.context() as patch:
            patch.setattr("app.services.email._deliver", refuse)
            assert again() == 503
            _sign_up(client)  # signing up still works while email is down
        assert again() == 204  # the failed one doesn't count
        assert confirm(confirmation_emails[-1]) == 204
        assert again() == 204 and len(confirmation_emails) == 2  # nothing more to confirm
        assert client.post("/api/v1/auth/me/confirmation-email").status_code == 401


def test_password_reset_confirms_the_email(sent_emails):
    with TestClient(app) as client:
        email, _ = _sign_up(client)
        client.post("/api/v1/auth/forgot-password", json={"email": email})
        text = sent_emails[0].get_body(("plain",)).get_content()
        token = text.split("#token=")[1].split()[0]
        client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "BrandNewPass1!"})
        signed_in = client.post("/api/v1/auth/login", json={"email": email, "password": "BrandNewPass1!"})
        assert signed_in.json()["user"]["is_verified"] is True


def test_repeated_wrong_passwords_are_refused(monkeypatch):
    monkeypatch.setattr(settings, "CLIENT_IP_HEADER", "CF-Connecting-IP")
    clock = SimpleNamespace(now=1_800_000_000.0)
    monkeypatch.setattr(attempts, "time", SimpleNamespace(time=lambda: clock.now))
    with TestClient(app) as client:
        email, headers = _sign_up(client)

        def login(password, address="203.0.113.1", account=email):
            return client.post(
                "/api/v1/auth/login",
                json={"email": account, "password": password},
                headers={"CF-Connecting-IP": address, "X-Forwarded-For": str(uuid4())},
            )

        assert [login(PASSWORD).status_code for _ in range(12)] == [200] * 12  # right ones don't count
        assert [login("WrongPass123!").status_code for _ in range(10)] == [401] * 10
        refused = login(PASSWORD)
        assert refused.status_code == 429 and "Try again in" in refused.json()["detail"]
        assert int(refused.headers["retry-after"]) > 0
        # The docs' sign-in form can't be used to get around it.
        form = client.post(
            "/api/v1/auth/token", data={"username": email.upper(), "password": PASSWORD},
            headers={"CF-Connecting-IP": "203.0.113.1"},
        )
        assert form.status_code == 429
        # Other people, and this person elsewhere, are unaffected.
        assert login("WrongPass123!", account="someone@example.com").status_code == 401
        assert login(PASSWORD, address="203.0.113.2").status_code == 200
        assert email not in str(list(_raw_collection("attempt_counts").find()))
        clock.now += 15 * 60
        assert login(PASSWORD).status_code == 200

        def change(current):
            return client.post(
                "/api/v1/auth/me/password",
                json={"current_password": current, "new_password": "BrandNewPass1!"},
                headers=headers,
            ).status_code

        assert [change("WrongPass123!") for _ in range(10)] == [400] * 10
        assert change(PASSWORD) == 429


def test_addresses_are_grouped_and_first_tries_can_collide(monkeypatch):
    def address(value, header=""):
        monkeypatch.setattr(settings, "CLIENT_IP_HEADER", header)
        return attempts.client_address(
            SimpleNamespace(headers={"CF-Connecting-IP": value}, client=SimpleNamespace(host="198.51.100.7"))
        )

    assert address("203.0.113.1") == "198.51.100.7"  # the header is ignored unless it's trusted
    assert address("203.0.113.1", "CF-Connecting-IP") == "203.0.113.1"
    assert address("", "CF-Connecting-IP") == "198.51.100.7"
    first, second = (address(f"2001:db8:1:2::{end}", "CF-Connecting-IP") for end in (1, 2))
    assert first == second == "2001:db8:1:2::/64"

    with TestClient(app) as client:
        limit = attempts.Limit("test", "someone", 5, 60)

        async def many_at_once():
            tries = (attempts.count_attempt(limit) for _ in range(20))
            return await asyncio.gather(*tries, return_exceptions=True)

        results = client.portal.call(many_at_once)
        assert not any(isinstance(result, DuplicateKeyError) for result in results)
        assert sum(isinstance(result, list) for result in results) <= 5


def test_photos_never_saved_to_a_listing_are_cleared_out(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {_register(client, 'owner', 'Photo Owner')}"}
        listed, abandoned = (_upload(client, headers).json()["url"] for _ in range(2))
        avatar = client.put(
            "/api/v1/auth/me/avatar", files={"file": ("me.png", PNG_BYTES, "image/png")}, headers=headers
        ).json()["avatar_url"]
        created = client.post("/api/v1/listings", json={**LISTING, "image_urls": [listed]}, headers=headers)
        assert created.status_code == 201, created.text
        _raw_collection("images").update_many(
            {}, {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(days=3)}}
        )
        recent = _upload(client, headers).json()["url"]
        assert client.portal.call(delete_abandoned_uploads) == 1
        assert [_photo_exists(url) for url in (listed, avatar, recent, abandoned)] == [True, True, True, False]

        # Photos from before they were kept in the database still show, and still get deleted.
        old = f"{uuid4().hex}.png"
        (tmp_path / old).write_bytes(PNG_BYTES)
        assert client.get(f"/uploads/{old}").content == PNG_BYTES
        for unsafe in ("/uploads/..%2Fsecret.png", "/uploads/..%5Csecret.png", "/uploads/.env"):
            assert client.get(unsafe).status_code == 404
        path = f"/api/v1/listings/{created.json()['id']}"
        client.patch(path, json={"image_urls": [f"/uploads/{old}"]}, headers=headers)
        client.patch(path, json={"image_urls": []}, headers=headers)
        assert not (tmp_path / old).exists() and not _photo_exists(listed)


SAFE = {
    "ENVIRONMENT": "production",
    "JWT_SECRET": "k" * 44,
    "MONGODB_URL": "mongodb+srv://app:pass@cluster0.abc.mongodb.net/",
    "FRONTEND_ORIGINS": "https://uninest-lahore.vercel.app/",
    "FRONTEND_URL": "",
    "SMTP_SECURITY": "starttls",
    "SMTP_USERNAME": "user",
    "SMTP_PASSWORD": "a-secret-value",
    "EMAIL_FROM": "UniNest <someone@example.com>",
}


@pytest.mark.parametrize("change, expected", [
    ({"JWT_SECRET": "replace-this-with-a-long-random-secret-before-deployment"}, "JWT_SECRET"),
    ({"JWT_SECRET": "short"}, "JWT_SECRET"),
    ({"MONGODB_URL": "mongodb://localhost:27017/"}, "MONGODB_URL"),
    ({"MONGODB_URL": "mongodb+srv://app:<db_password>@cluster0.abc.mongodb.net/"}, "MONGODB_URL"),
    ({"FRONTEND_ORIGINS": "http://uninest-lahore.vercel.app"}, "FRONTEND_ORIGINS"),
    ({"FRONTEND_ORIGINS": "*"}, "FRONTEND_ORIGINS"),
    ({"FRONTEND_ORIGINS": ""}, "FRONTEND_ORIGINS"),
    ({"FRONTEND_URL": "http://uninest-lahore.vercel.app"}, "FRONTEND_URL"),
    ({"SMTP_SECURITY": "none"}, "SMTP_SECURITY"),
    ({"SMTP_PASSWORD": ""}, "SMTP_PASSWORD"),
    ({"EMAIL_FROM": "UniNest <no-reply@uninest.example>"}, "EMAIL_FROM"),
    ({"SERVERLESS": True}, "CRON_SECRET"),
    ({"SERVERLESS": True, "CRON_SECRET": "too-short"}, "CRON_SECRET"),
])
def test_unsafe_production_settings_are_refused(change, expected):
    (problem,) = unsafe_settings(Settings(_env_file=None, **{**SAFE, **change}))
    assert expected in problem and "a-secret-value" not in problem


def test_safe_and_local_settings_are_accepted(monkeypatch):
    live = Settings(_env_file=None, **SAFE)
    assert unsafe_settings(live) == [] and live.frontend_origins_list == ["https://uninest-lahore.vercel.app"]
    assert unsafe_settings(Settings(_env_file=None, ENVIRONMENT="local")) == []
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "JWT_SECRET", "short")
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        with TestClient(app):
            pass


@pytest.fixture
def serverless(monkeypatch):
    """Behave as on a host that pauses the app after each reply, where nothing may be left for later."""
    def refuse(*_args, **_kwargs):
        raise AssertionError("This would be left unfinished after the reply")

    monkeypatch.setattr(settings, "SERVERLESS", True)
    monkeypatch.setattr(settings, "CRON_SECRET", "c" * 32)
    monkeypatch.setattr(password_reset, "QUIET_SECONDS", 1)
    monkeypatch.setattr("fastapi.BackgroundTasks.add_task", refuse)
    monkeypatch.setattr("app.main.follow_up_requests", refuse)


def test_vercel_is_recognised(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    assert Settings(_env_file=None).SERVERLESS is True
    monkeypatch.delenv("VERCEL")
    assert Settings(_env_file=None).SERVERLESS is False


def test_serverless_sends_emails_before_replying(serverless, sent_emails, confirmation_emails, monkeypatch):
    with TestClient(app) as client:
        owner_token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Quick Student')}"}
        assert len(confirmation_emails) >= 2
        sent_emails.clear()
        booking = _request_seat(client, listing_id, student)
        answer = client.patch(
            f"/api/v1/bookings/{booking['id']}/status", json={"status": "approved"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert answer.status_code == 200, answer.text
        assert [message["Subject"].split(":")[0].split(" for ")[0] for message in sent_emails] == [
            "New booking request", "Booking approved",
        ]

        sent_emails.clear()
        email = client.get("/api/v1/auth/me", headers=student).json()["email"]

        def forgot(address):
            started = time.monotonic()
            response = client.post("/api/v1/auth/forgot-password", json={"email": address})
            assert response.status_code == 202
            return time.monotonic() - started

        # Neither the answer nor the time it takes shows whether the account exists.
        assert abs(forgot(email) - forgot("nobody@example.com")) < 0.5
        assert [message["To"] for message in sent_emails] == [email]

        async def fail(_email):
            raise RuntimeError("database trouble")

        monkeypatch.setattr(password_reset, "send_reset_link", fail)
        assert forgot(email) >= 0.9


def test_only_the_scheduler_can_start_the_regular_checks(serverless, sent_emails, monkeypatch):
    config = json.loads((Path(__file__).parents[2] / "vercel.json").read_text(encoding="utf-8"))
    path = config["schedules"]["regular-checks"]["path"]
    with TestClient(app) as client:
        _, (listing_id,) = _owner_with_verified_listings(client, [{}])
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Waiting Student')}"}
        booking = _request_seat(client, listing_id, student)
        _age_booking(booking["id"], days=8)

        def status():
            return client.get("/api/v1/bookings/mine", headers=student).json()[0]["status"]

        for headers in ({}, student, {"Authorization": "Bearer "}, {"Authorization": "Bearer wrong"}):
            assert client.get(path, headers=headers).status_code == 401
        assert status() == "pending"
        assert client.get(path, headers={"Authorization": f"Bearer {settings.CRON_SECRET}"}).status_code == 200
        assert status() == "expired"
        assert "closed" in sent_emails[-1]["Subject"]

        monkeypatch.setattr(settings, "CRON_SECRET", "")
        assert client.get(path, headers={"Authorization": "Bearer "}).status_code == 401


def test_backup_can_be_restored_but_never_over_existing_records(tmp_path):
    client = MongoClient(settings.MONGODB_URL)
    copy_name = f"{settings.DATABASE_NAME}_copy"
    try:
        with TestClient(app) as api:
            token, _ = _owner_with_verified_listings(api, [{}])
            photo = _upload(api, {"Authorization": f"Bearer {token}"}).json()["url"]
        original, copy = client[settings.DATABASE_NAME], client[copy_name]
        original.many.insert_many({"_id": number} for number in range(250))  # more than one batch
        path, counts = backup.save(original, tmp_path)
        assert (counts["users"], counts["listings"], counts["images"]) == (1, 1, 1)
        assert not backup.TEMPORARY & set(counts)
        assert [item.name for item in tmp_path.iterdir()] == [path.name]

        assert backup.restore(copy, path) == counts
        for name in counts:
            assert list(copy[name].find().sort("_id")) == list(original[name].find().sort("_id"))
        assert bytes(copy.images.find_one({"_id": photo.removeprefix("/uploads/")})["content"]) == PNG_BYTES
        with pytest.raises(ValueError, match="nothing was restored"):
            backup.restore(copy, path)
    finally:
        client.drop_database(copy_name)
        client.close()
