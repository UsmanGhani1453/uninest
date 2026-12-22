import time
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import jwt
from beanie import PydanticObjectId
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.core.config import settings
from app.core.security import create_access_token
from app.core.dependencies import get_current_user, get_optional_user
from app.main import app
from app.models.user import User
from app.services.booking_expiry import close_unanswered_requests, remind_owners


def test_health():
    # The application lifespan requires a running MongoDB replica set.
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_register_and_login_student():
    with TestClient(app) as client:
        unique_email = f"student.{uuid4()}@example.com"
        response = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Student Auth Test",
                "email": unique_email,
                "password": "SecurePass123!",
                "role": "student",
            },
        )
        assert response.status_code == 201, response.text
        data = response.json()
        assert data["user"]["email"] == unique_email.lower()
        assert data["user"]["role"] == "student"
        assert "access_token" in data

        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": unique_email, "password": "SecurePass123!"},
        )
        assert login_response.status_code == 200, login_response.text
        assert login_response.json()["user"]["email"] == unique_email.lower()


def test_register_rejects_admin_role():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Invalid Admin",
                "email": f"admin.{uuid4()}@example.com",
                "password": "SecurePass123!",
                "role": "admin",
            },
        )
        assert response.status_code == 422


def test_owner_can_create_unverified_listing_and_public_search_hides_it_until_verified():
    with TestClient(app) as client:
        owner_email = f"owner.{uuid4()}@example.com"
        register = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Owner Listing Test",
                "email": owner_email,
                "password": "SecurePass123!",
                "role": "owner",
            },
        )
        assert register.status_code == 201, register.text
        token = _confirm(register.json()["access_token"])

        create_response = client.post(
            "/api/v1/listings",
            json={
                "title": "Room near GCU Lahore",
                "description": "A clean room for students near the university with wifi and study support.",
                "accommodation_type": "room",
                "rent_per_month": 16000,
                "security_deposit": 20000,
                "address": "123 Gulberg Road, Lahore",
                "area": "Gulberg",
                "city": "Lahore",
                "university_names": ["GCU", "University of Central Punjab"],
                "amenities": ["wifi", "laundry"],
                "image_urls": ["https://example.com/room.jpg"],
                "rooms": [{"name": "Room 1", "seat_count": 2}],
                "bathrooms": 1,
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert create_response.status_code == 201, create_response.text
        listing_id = create_response.json()["id"]

        public_results = client.get("/api/v1/listings")
        assert public_results.status_code == 200
        assert all(item["id"] != listing_id for item in public_results.json())
        assert client.get(f"/api/v1/listings/{listing_id}").status_code == 404
        assert client.get(
            "/api/v1/admin/listings/pending",
            headers={"Authorization": f"Bearer {token}"},
        ).status_code == 403

        forged_verification = client.patch(
            f"/api/v1/listings/{listing_id}",
            json={"is_verified": True},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert forged_verification.status_code == 422

        admin = User(
            id=PydanticObjectId(),
            full_name="Test Admin",
            email=f"admin.{uuid4()}@example.com",
            password_hash="unused",
            role="admin",
        )
        app.dependency_overrides[get_current_user] = lambda: admin
        try:
            pending = client.get("/api/v1/admin/listings/pending")
            assert pending.status_code == 200, pending.text
            pending_listing = next(item for item in pending.json() if item["id"] == listing_id)
            assert pending_listing["description"].startswith("A clean room for students")
            assert pending_listing["university_names"] == ["GCU", "University of Central Punjab"]
            assert pending_listing["amenities"] == ["wifi", "laundry"]

            verify_response = client.patch(f"/api/v1/admin/listings/{listing_id}/verify")
            assert verify_response.status_code == 200, verify_response.text
            assert verify_response.json()["is_verified"] is True
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        verified_results = client.get("/api/v1/listings")
        assert verified_results.status_code == 200
        ids = [item["id"] for item in verified_results.json()]
        assert listing_id in ids

        filtered_results = client.get(
            "/api/v1/listings",
            params={
                "area": "Gulberg",
                "university": "GCU",
                "accommodation_type": "room",
                "min_rent": 15000,
                "max_rent": 17000,
            },
        )
        assert filtered_results.status_code == 200
        assert any(item["id"] == listing_id for item in filtered_results.json())

        owner_results = client.get(
            "/api/v1/listings/mine",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert owner_results.status_code == 200
        assert any(item["id"] == listing_id for item in owner_results.json())

        edit = client.patch(
            f"/api/v1/listings/{listing_id}",
            json={"description": "Updated description pending a fresh admin review for this listing."},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert edit.status_code == 200, edit.text
        assert edit.json()["is_verified"] is False
        assert all(
            item["id"] != listing_id
            for item in client.get("/api/v1/listings").json()
        )


def test_admin_rejection_hides_listing_and_owner_edit_resubmits_for_review():
    with TestClient(app) as client:
        owner_email = f"reject.owner.{uuid4()}@example.com"
        register = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Owner Rejection Test",
                "email": owner_email,
                "password": "SecurePass123!",
                "role": "owner",
            },
        )
        assert register.status_code == 201, register.text
        owner_token = _confirm(register.json()["access_token"])
        create = client.post(
            "/api/v1/listings",
            json={
                "title": "Student Apartment near UOL",
                "description": "Apartment listing submitted for the admin rejection workflow test.",
                "accommodation_type": "apartment",
                "rent_per_month": 25000,
                "address": "45 Raiwind Road, Lahore",
                "area": "Johar Town",
                "rooms": [{"name": "Apartment", "seat_count": 1}],
            },
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert create.status_code == 201, create.text
        listing_id = create.json()["id"]

        admin = User(
            id=PydanticObjectId(),
            full_name="Test Admin",
            email=f"reject.admin.{uuid4()}@example.com",
            password_hash="unused",
            role="admin",
        )
        app.dependency_overrides[get_current_user] = lambda: admin
        try:
            response = client.patch(
                f"/api/v1/admin/listings/{listing_id}/reject",
                json={"reason": "Please provide clearer property photos."},
            )
            assert response.status_code == 200, response.text
            assert response.json()["is_rejected"] is True
            assert response.json()["verification_note"] == "Please provide clearer property photos."
            pending = client.get("/api/v1/admin/listings/pending")
            assert all(item["id"] != listing_id for item in pending.json())
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert client.get(f"/api/v1/listings/{listing_id}").status_code == 404
        update = client.patch(
            f"/api/v1/listings/{listing_id}",
            json={"image_urls": ["https://example.com/updated.jpg"]},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert update.status_code == 200, update.text
        assert update.json()["is_rejected"] is False
        assert update.json()["is_verified"] is False
        assert update.json()["verification_note"] is None


def _confirm(token: str) -> str:
    """Mark the account's email address as confirmed, as opening the emailed link does."""
    user_id = jwt.decode(token, options={"verify_signature": False})["sub"]
    changed = _raw_collection("users").update_one({"_id": PydanticObjectId(user_id)}, {"$set": {"is_verified": True}})
    assert changed.modified_count == 1
    return token


def _photo_exists(url: str) -> bool:
    return _raw_collection("images").count_documents({"_id": url.removeprefix("/uploads/")}) == 1


def _register(client: TestClient, role: str, full_name: str, phone: str | None = None) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": f"{role}.{uuid4()}@example.com",
            "password": "SecurePass123!",
            "role": role,
            "phone": phone,
        },
    )
    assert response.status_code == 201, response.text
    return _confirm(response.json()["access_token"])


def test_booking_request_snapshot_permissions_and_status_transitions():
    with TestClient(app) as client:
        owner_register = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Booking Flow Owner",
                "email": f"booking.owner.{uuid4()}@example.com",
                "password": "SecurePass123!",
                "role": "owner",
            },
        )
        student_register = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Booking Flow Student",
                "email": f"booking.student.{uuid4()}@example.com",
                "password": "SecurePass123!",
                "role": "student",
            },
        )
        assert owner_register.status_code == 201, owner_register.text
        assert student_register.status_code == 201, student_register.text
        owner_token = _confirm(owner_register.json()["access_token"])
        student_token = _confirm(student_register.json()["access_token"])
        # A student may hold only one pending request per listing, so seat contention uses several students.
        student_b_token, student_c_token, student_d_token = (
            _register(client, "student", f"Booking Student {label}") for label in "BCD"
        )

        listing_response = client.post(
            "/api/v1/listings",
            json={
                "title": "Booking Test Hostel Room",
                "description": "A clean room for students included for booking workflow testing.",
                "accommodation_type": "room",
                "rent_per_month": 25000,
                "security_deposit": 10000,
                "address": "16 Main Boulevard, Lahore",
                "area": "Gulberg",
                "rooms": [
                    {"name": "Room 1", "seat_count": 1},
                    {"name": "Room 2", "seat_count": 1},
                ],
            },
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert listing_response.status_code == 201, listing_response.text
        listing_id = listing_response.json()["id"]
        assert listing_response.json()["capacity"] == 2
        assert [room["seat_count"] for room in listing_response.json()["rooms"]] == [1, 1]
        booking_payload = {
            "listing_id": listing_id,
            "move_in_date": (date.today() + timedelta(days=30)).isoformat(),
            "duration_months": 6,
            "student_message": "I would like to request this room.",
        }

        not_yet_verified = client.post(
            "/api/v1/bookings",
            json=booking_payload,
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert not_yet_verified.status_code == 404

        admin = User(
            id=PydanticObjectId(),
            full_name="Booking Flow Admin",
            email=f"booking.admin.{uuid4()}@example.com",
            password_hash="unused",
            role="admin",
        )
        app.dependency_overrides[get_current_user] = lambda: admin
        try:
            verify = client.patch(f"/api/v1/admin/listings/{listing_id}/verify")
            assert verify.status_code == 200, verify.text
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        first_booking = client.post(
            "/api/v1/bookings",
            json=booking_payload,
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert first_booking.status_code == 201, first_booking.text
        first_data = first_booking.json()
        assert first_data["status"] == "pending"
        assert first_data["monthly_rent_snapshot"] == 25000
        assert first_data["security_deposit_snapshot"] == 10000
        assert not [key for key in first_data if "commission" in key]  # students don't see it

        owner_notifications = client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert owner_notifications.status_code == 200, owner_notifications.text
        # The listing's approval, then this request (newest first).
        assert owner_notifications.json()["unread_count"] == 2
        assert owner_notifications.json()["items"][1]["event_type"] == "listing_approved"
        request_notification = owner_notifications.json()["items"][0]
        assert request_notification["event_type"] == "booking_requested"
        assert request_notification["booking_id"] == first_data["id"]

        student_notifications = client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert student_notifications.status_code == 200
        assert student_notifications.json() == {"items": [], "unread_count": 0, "unread_messages": 0}

        another_user_cannot_read_notification = client.patch(
            f"/api/v1/notifications/{request_notification['id']}/read",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert another_user_cannot_read_notification.status_code == 404

        mark_read = client.patch(
            f"/api/v1/notifications/{request_notification['id']}/read",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert mark_read.status_code == 200, mark_read.text
        assert mark_read.json()["is_read"] is True
        assert mark_read.json()["read_at"]

        owner_notification_state = client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert owner_notification_state.json()["unread_count"] == 1

        duplicate_request = client.post(
            "/api/v1/bookings",
            json=booking_payload,
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert duplicate_request.status_code == 409
        assert "already have a pending request" in duplicate_request.json()["detail"]

        second_booking = client.post(
            "/api/v1/bookings",
            json=booking_payload,
            headers={"Authorization": f"Bearer {student_b_token}"},
        )
        assert second_booking.status_code == 201, second_booking.text
        second_id = second_booking.json()["id"]
        third_booking = client.post(
            "/api/v1/bookings",
            json=booking_payload,
            headers={"Authorization": f"Bearer {student_c_token}"},
        )
        fourth_booking = client.post(
            "/api/v1/bookings",
            json=booking_payload,
            headers={"Authorization": f"Bearer {student_d_token}"},
        )
        assert third_booking.status_code == 201, third_booking.text
        assert fourth_booking.status_code == 201, fourth_booking.text

        student_bookings = client.get(
            "/api/v1/bookings/mine",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert student_bookings.status_code == 200
        own_requests = [x for x in student_bookings.json() if x["listing_id"] == listing_id]
        assert len(own_requests) == 1
        assert own_requests[0]["listing_title"] == "Booking Test Hostel Room"
        assert "student_email" not in own_requests[0]

        owner_bookings = client.get(
            "/api/v1/bookings/owner",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert owner_bookings.status_code == 200
        owner_view = next(x for x in owner_bookings.json() if x["id"] == first_data["id"])
        assert owner_view["commission_rate_snapshot"] == settings.BOOKING_COMMISSION_RATE
        assert owner_view["commission_amount_snapshot"] == round(25000 * settings.BOOKING_COMMISSION_RATE, 2)
        assert owner_view["listing_title"] == "Booking Test Hostel Room"
        assert owner_view["student_name"] == "Booking Flow Student"
        assert owner_view["student_email"].startswith("booking.student.")

        student_cannot_approve = client.patch(
            f"/api/v1/bookings/{first_data['id']}/status",
            json={"status": "approved"},
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert student_cannot_approve.status_code == 403

        approve = client.patch(
            f"/api/v1/bookings/{first_data['id']}/status",
            json={"status": "approved"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert approve.status_code == 200, approve.text
        assert approve.json()["status"] == "approved"
        assert approve.json()["room_name"] == "Room 1"
        assert approve.json()["seat_number"] == 1

        approval_notifications = client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert approval_notifications.status_code == 200
        assert approval_notifications.json()["unread_count"] == 1
        assert approval_notifications.json()["items"][0]["event_type"] == "booking_approved"
        assert approval_notifications.json()["items"][0]["booking_id"] == first_data["id"]

        cannot_reapprove = client.patch(
            f"/api/v1/bookings/{first_data['id']}/status",
            json={"status": "rejected"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert cannot_reapprove.status_code == 409

        student_cancel = client.patch(
            f"/api/v1/bookings/{second_id}/status",
            json={"status": "cancelled"},
            headers={"Authorization": f"Bearer {student_b_token}"},
        )
        assert student_cancel.status_code == 200, student_cancel.text
        assert student_cancel.json()["status"] == "cancelled"

        cancellation_notifications = client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert cancellation_notifications.status_code == 200
        assert cancellation_notifications.json()["items"][0]["event_type"] == "booking_cancelled"
        assert cancellation_notifications.json()["items"][0]["booking_id"] == second_id
        assert cancellation_notifications.json()["unread_count"] >= 1

        mark_all_read = client.patch(
            "/api/v1/notifications/read-all",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert mark_all_read.status_code == 200, mark_all_read.text
        assert mark_all_read.json()["updated_count"] == cancellation_notifications.json()["unread_count"]
        read_all_state = client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert read_all_state.json()["unread_count"] == 0

        second_approve = client.patch(
            f"/api/v1/bookings/{third_booking.json()['id']}/status",
            json={"status": "approved"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert second_approve.status_code == 200, second_approve.text
        assert second_approve.json()["room_name"] == "Room 2"
        assert second_approve.json()["seat_number"] == 1

        cannot_remove_occupied_room = client.patch(
            f"/api/v1/listings/{listing_id}",
            json={"rooms": [listing_response.json()["rooms"][1]]},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert cannot_remove_occupied_room.status_code == 409

        seat_taken_during_review = client.patch(
            f"/api/v1/bookings/{fourth_booking.json()['id']}/status",
            json={"status": "approved"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert seat_taken_during_review.status_code == 200
        assert seat_taken_during_review.json()["status"] == "rejected"
        assert "No seats remain available" in seat_taken_during_review.json()["resolution_note"]

        rejection_notifications = client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {student_d_token}"},
        )
        assert rejection_notifications.status_code == 200
        assert any(
            item["event_type"] == "booking_rejected"
            and item["booking_id"] == fourth_booking.json()["id"]
            for item in rejection_notifications.json()["items"]
        )

        overlapping_own_booking = client.post(
            "/api/v1/bookings",
            json=booking_payload,
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert overlapping_own_booking.status_code == 409
        assert "approved booking here" in overlapping_own_booking.json()["detail"]

        no_seats = client.post(
            "/api/v1/bookings",
            json=booking_payload,
            headers={"Authorization": f"Bearer {student_b_token}"},
        )
        assert no_seats.status_code == 409
        assert "No seats are available" in no_seats.json()["detail"]

        later_booking = client.post(
            "/api/v1/bookings",
            json={
                **booking_payload,
                "move_in_date": (date.today() + timedelta(days=240)).isoformat(),
            },
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert later_booking.status_code == 201, later_booking.text
        later_approval = client.patch(
            f"/api/v1/bookings/{later_booking.json()['id']}/status",
            json={"status": "approved"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert later_approval.status_code == 200, later_approval.text
        assert later_approval.json()["room_name"] == "Room 1"
        assert later_approval.json()["seat_number"] == 1

        student_cancel_approved = client.patch(
            f"/api/v1/bookings/{later_booking.json()['id']}/status",
            json={"status": "cancelled"},
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert student_cancel_approved.status_code == 200, student_cancel_approved.text
        assert student_cancel_approved.json()["status"] == "cancelled"
        assert student_cancel_approved.json()["cancelled_at"]
        assert student_cancel_approved.json()["cancelled_by"]

        replacement_booking = client.post(
            "/api/v1/bookings",
            json={
                **booking_payload,
                "move_in_date": (date.today() + timedelta(days=240)).isoformat(),
            },
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert replacement_booking.status_code == 201, replacement_booking.text
        replacement_approval = client.patch(
            f"/api/v1/bookings/{replacement_booking.json()['id']}/status",
            json={"status": "approved"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert replacement_approval.status_code == 200, replacement_approval.text
        assert replacement_approval.json()["room_name"] == "Room 1"
        assert replacement_approval.json()["seat_number"] == 1

        for approved_booking_id in (first_data["id"], third_booking.json()["id"]):
            owner_cancel = client.patch(
                f"/api/v1/bookings/{approved_booking_id}/status",
                json={"status": "cancelled"},
                headers={"Authorization": f"Bearer {owner_token}"},
            )
            assert owner_cancel.status_code == 200, owner_cancel.text

        move_in_today_booking = client.post(
            "/api/v1/bookings",
            json={
                **booking_payload,
                "move_in_date": date.today().isoformat(),
                "duration_months": 1,
            },
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert move_in_today_booking.status_code == 201, move_in_today_booking.text
        move_in_today_approval = client.patch(
            f"/api/v1/bookings/{move_in_today_booking.json()['id']}/status",
            json={"status": "approved"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert move_in_today_approval.status_code == 200, move_in_today_approval.text

        student_cancel_after_move_in = client.patch(
            f"/api/v1/bookings/{move_in_today_booking.json()['id']}/status",
            json={"status": "cancelled"},
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert student_cancel_after_move_in.status_code == 403
        owner_cancel_after_move_in = client.patch(
            f"/api/v1/bookings/{move_in_today_booking.json()['id']}/status",
            json={"status": "cancelled"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert owner_cancel_after_move_in.status_code == 200, owner_cancel_after_move_in.text
        assert owner_cancel_after_move_in.json()["status"] == "cancelled"

        admin_cancel_booking = client.post(
            "/api/v1/bookings",
            json={
                **booking_payload,
                "move_in_date": date.today().isoformat(),
                "duration_months": 1,
            },
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert admin_cancel_booking.status_code == 201, admin_cancel_booking.text
        admin_cancel_approval = client.patch(
            f"/api/v1/bookings/{admin_cancel_booking.json()['id']}/status",
            json={"status": "approved"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert admin_cancel_approval.status_code == 200, admin_cancel_approval.text
        app.dependency_overrides[get_current_user] = lambda: admin
        try:
            admin_cancel = client.patch(
                f"/api/v1/bookings/{admin_cancel_booking.json()['id']}/status",
                json={"status": "cancelled"},
            )
            assert admin_cancel.status_code == 200, admin_cancel.text
            assert admin_cancel.json()["status"] == "cancelled"
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        past_booking = client.post(
            "/api/v1/bookings",
            json={
                **booking_payload,
                "move_in_date": (date.today() - timedelta(days=1)).isoformat(),
            },
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert past_booking.status_code == 422


def _owner_with_verified_listings(client: TestClient, listings: list[dict]) -> tuple[str, list[str]]:
    register = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Regression Owner",
            "email": f"owner.{uuid4()}@example.com",
            "password": "SecurePass123!",
            "role": "owner",
        },
    )
    assert register.status_code == 201, register.text
    token = _confirm(register.json()["access_token"])
    ids = []
    for overrides in listings:
        body = {
            "title": "Regression listing",
            "description": "A listing used by regression tests for search and edits.",
            "accommodation_type": "room",
            "rent_per_month": 12000,
            "address": "1 Test Road, Lahore",
            "area": "Testarea",
            "rooms": [{"name": "Room 1", "seat_count": 1}],
            **overrides,
        }
        created = client.post(
            "/api/v1/listings", json=body, headers={"Authorization": f"Bearer {token}"}
        )
        assert created.status_code == 201, created.text
        ids.append(created.json()["id"])

    admin = User(
        id=PydanticObjectId(),
        full_name="Test Admin",
        email=f"admin.{uuid4()}@example.com",
        password_hash="unused",
        role="admin",
    )
    app.dependency_overrides[get_current_user] = lambda: admin
    try:
        for listing_id in ids:
            verified = client.patch(f"/api/v1/admin/listings/{listing_id}/verify")
            assert verified.status_code == 200, verified.text
    finally:
        app.dependency_overrides.pop(get_current_user, None)
    return token, ids


def test_text_search_filters_before_pagination():
    with TestClient(app) as client:
        marker = uuid4().hex[:10]
        # The match is created first, so it is the oldest; five newer listings would fill page 1.
        _, ids = _owner_with_verified_listings(
            client,
            [{"title": f"Quiet room {marker}", "university_names": [f"Uni {marker}"]}]
            + [{} for _ in range(5)],
        )
        match_id = ids[0]

        by_keyword = client.get("/api/v1/listings", params={"q": marker.upper(), "limit": 1})
        assert by_keyword.status_code == 200, by_keyword.text
        assert [item["id"] for item in by_keyword.json()] == [match_id]

        by_university = client.get("/api/v1/listings", params={"university": f"uni {marker}", "limit": 1})
        assert [item["id"] for item in by_university.json()] == [match_id]

        regex_chars = client.get("/api/v1/listings", params={"q": ".*"})
        assert regex_chars.status_code == 200
        assert regex_chars.json() == []


def test_invalid_accommodation_type_is_a_validation_error():
    with TestClient(app) as client:
        token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        headers = {"Authorization": f"Bearer {token}"}
        created = client.post(
            "/api/v1/listings",
            json={
                "title": "Castle near campus",
                "description": "Not a supported accommodation type at all.",
                "accommodation_type": "castle",
                "rent_per_month": 12000,
                "address": "1 Test Road, Lahore",
                "area": "Testarea",
                "rooms": [{"name": "Room 1", "seat_count": 1}],
            },
            headers=headers,
        )
        assert created.status_code == 422, created.text
        updated = client.patch(
            f"/api/v1/listings/{listing_id}", json={"accommodation_type": "castle"}, headers=headers
        )
        assert updated.status_code == 422, updated.text


def test_saving_unchanged_listing_keeps_it_verified():
    with TestClient(app) as client:
        token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        headers = {"Authorization": f"Bearer {token}"}
        current = client.get(f"/api/v1/listings/{listing_id}").json()
        resend = {
            key: current[key]
            for key in (
                "title", "description", "accommodation_type", "rent_per_month",
                "security_deposit", "address", "area", "city", "university_names",
                "amenities", "image_urls", "bathrooms", "rooms",
            )
        }
        unchanged = client.patch(f"/api/v1/listings/{listing_id}", json=resend, headers=headers)
        assert unchanged.status_code == 200, unchanged.text
        assert unchanged.json()["is_verified"] is True

        changed = client.patch(
            f"/api/v1/listings/{listing_id}", json={**resend, "rent_per_month": 13000}, headers=headers
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["is_verified"] is False


def test_stored_timestamps_are_returned_with_utc_offset():
    with TestClient(app) as client:
        token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        listing = client.get(f"/api/v1/listings/{listing_id}").json()
        assert listing["reviewed_at"].endswith("+00:00"), listing["reviewed_at"]


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_upload_checks_file_content_not_declared_type():
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {_register(client, 'owner', 'Upload Owner')}"}
        disguised = client.post(
            "/api/v1/listings/images",
            files={"file": ("photo.png", b"<html><script>alert(1)</script></html>", "image/png")},
            headers=headers,
        )
        assert disguised.status_code == 415, disguised.text

        real_png = client.post(
            "/api/v1/listings/images",
            files={"file": ("photo.bin", PNG_BYTES, "application/octet-stream")},
            headers=headers,
        )
        assert real_png.status_code == 201, real_png.text
        url = real_png.json()["url"]
        assert url.startswith("/uploads/") and url.endswith(".png")
        shown = client.get(url)
        assert shown.content == PNG_BYTES and shown.headers["content-type"] == "image/png"
        assert "immutable" in shown.headers["cache-control"] and shown.headers["x-content-type-options"] == "nosniff"
        assert client.head(url).status_code == 200
        assert client.get(f"/uploads/{uuid4().hex}.png").status_code == 404
        too_big = client.post(
            "/api/v1/listings/images",
            files={"file": ("photo.png", PNG_BYTES + b"\x00" * 2 * 1024 * 1024, "image/png")},
            headers=headers,
        )
        assert too_big.status_code == 413


def test_listing_image_urls_must_be_uploads_or_web_links():
    with TestClient(app) as client:
        token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        headers = {"Authorization": f"Bearer {token}"}
        for bad_url in ("javascript:alert(1)", "/uploads/../../app/main.py", "data:image/png;base64,AAAA"):
            response = client.patch(
                f"/api/v1/listings/{listing_id}", json={"image_urls": [bad_url]}, headers=headers
            )
            assert response.status_code == 422, (bad_url, response.text)
        ok = client.patch(
            f"/api/v1/listings/{listing_id}",
            json={"image_urls": ["https://example.com/a.jpg", f"/uploads/{uuid4().hex}.webp", "/uploads/demo-room.jpg"]},
            headers=headers,
        )
        assert ok.status_code == 200, ok.text


def test_delete_listing_is_blocked_by_open_bookings_and_cleans_up():
    with TestClient(app) as client:
        uploader = {"Authorization": f"Bearer {_register(client, 'owner', 'Photo Owner')}"}
        image_url = client.post(
            "/api/v1/listings/images",
            files={"file": ("photo.png", PNG_BYTES, "image/png")},
            headers=uploader,
        ).json()["url"]
        assert _photo_exists(image_url)

        owner_token, (listing_id,) = _owner_with_verified_listings(client, [{"image_urls": [image_url]}])
        owner = {"Authorization": f"Bearer {owner_token}"}
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Review Student')}"}

        early = client.post(
            "/api/v1/bookings",
            json={
                "listing_id": listing_id,
                "move_in_date": (date.today() + timedelta(days=60)).isoformat(),
                "duration_months": 1,
            },
            headers=student,
        )
        assert early.status_code == 201, early.text
        blocked = client.delete(f"/api/v1/listings/{listing_id}", headers=owner)
        assert blocked.status_code == 409, blocked.text

        early_approval = client.patch(
            f"/api/v1/bookings/{early.json()['id']}/status", json={"status": "approved"}, headers=owner
        )
        assert early_approval.json()["status"] == "approved"
        too_early = client.post(
            "/api/v1/reviews",
            json={"booking_id": early.json()["id"], "rating": 5, "comment": "Not moved in yet"},
            headers=student,
        )
        assert too_early.status_code == 403, too_early.text

        current = client.post(
            "/api/v1/bookings",
            json={"listing_id": listing_id, "move_in_date": date.today().isoformat(), "duration_months": 1},
            headers=student,
        )
        assert current.status_code == 201, current.text
        client.patch(f"/api/v1/bookings/{current.json()['id']}/status", json={"status": "approved"}, headers=owner)
        review = {"booking_id": current.json()["id"], "rating": 4, "comment": "Quiet and clean"}
        assert client.post("/api/v1/reviews", json=review, headers=student).status_code == 201
        assert client.post("/api/v1/reviews", json=review, headers=student).status_code == 409
        assert len(client.get(f"/api/v1/reviews/listing/{listing_id}").json()) == 1

        for booking_id in (early.json()["id"], current.json()["id"]):
            cancelled = client.patch(
                f"/api/v1/bookings/{booking_id}/status", json={"status": "cancelled"}, headers=owner
            )
            assert cancelled.status_code == 200, cancelled.text

        deleted = client.delete(f"/api/v1/listings/{listing_id}", headers=owner)
        assert deleted.status_code == 204, deleted.text
        assert client.get(f"/api/v1/reviews/listing/{listing_id}").json() == []
        assert not _photo_exists(image_url)
        history = client.get("/api/v1/bookings/mine", headers=student).json()
        assert {item["listing_title"] for item in history} == {None}


def test_duplicate_signup_race_returns_conflict(monkeypatch):
    with TestClient(app) as client:
        email = f"race.{uuid4()}@example.com"
        body = {"full_name": "Race Student", "email": email, "password": "SecurePass123!"}
        assert client.post("/api/v1/auth/register", json=body).status_code == 201

        async def no_existing_user(*args, **kwargs):
            return None

        # Simulate a second request that checked for the email before the first one saved it.
        monkeypatch.setattr(User, "find_one", no_existing_user)
        second = client.post("/api/v1/auth/register", json=body)
        assert second.status_code == 409, second.text


def test_docs_token_endpoint_accepts_form_login():
    with TestClient(app) as client:
        email = f"swagger.{uuid4()}@example.com"
        client.post(
            "/api/v1/auth/register",
            json={"full_name": "Swagger User", "email": email, "password": "SecurePass123!"},
        )
        wrong = client.post("/api/v1/auth/token", data={"username": email, "password": "WrongPass123!"})
        assert wrong.status_code == 401

        # Swagger's Authorize dialog sends a form with "username" and "password".
        response = client.post("/api/v1/auth/token", data={"username": email.upper(), "password": "SecurePass123!"})
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        assert response.json()["token_type"] == "bearer"
        assert set(jwt.decode(token, options={"verify_signature": False})) == {"sub", "ver", "exp"}

        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200 and me.json()["email"] == email

        scheme = client.get("/openapi.json").json()["components"]["securitySchemes"]
        assert scheme["OAuth2PasswordBearer"]["flows"]["password"]["tokenUrl"] == "/api/v1/auth/token"


def test_listing_gets_approximate_location_and_nearby_places_from_its_area():
    with TestClient(app) as client:
        _, ids = _owner_with_verified_listings(client, [{"area": "  model town, Lahore "}, {"area": "Nowhere Special"}])
        placed = client.get(f"/api/v1/listings/{ids[0]}").json()
        assert placed["location"]["approximate"] is True
        assert 31.4 < placed["location"]["lat"] < 31.6 and 74.2 < placed["location"]["lng"] < 74.4
        assert placed["nearby"]["park"]["m"] >= 0
        assert set(placed["nearby"]) <= {"metro", "park", "hospital", "shopping", "university"}

        unplaced = client.get(f"/api/v1/listings/{ids[1]}").json()
        assert unplaced["location"] is None
        assert unplaced["nearby"] == {}

        areas = client.get("/api/v1/areas")
        assert areas.status_code == 200
        assert "Model Town" in [area["name"] for area in areas.json()["areas"]]
        assert "OpenStreetMap" in areas.json()["attribution"]


def test_listing_edit_refuses_empty_values_and_keeps_the_listing_readable():
    with TestClient(app) as client:
        token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        owner = {"Authorization": f"Bearer {token}"}
        emptied = client.patch(f"/api/v1/listings/{listing_id}", json={"title": None}, headers=owner)
        assert emptied.status_code == 422, emptied.text
        assert "title" in emptied.text
        mine = client.get("/api/v1/listings/mine", headers=owner)
        assert mine.status_code == 200
        assert mine.json()[0]["title"] == "Regression listing"


def test_area_search_ignores_case_and_matches_part_of_the_name():
    with TestClient(app) as client:
        area = f"Probe Town {uuid4().hex[:8]}"
        _, (listing_id,) = _owner_with_verified_listings(client, [{"area": area}])
        for query in (area, area.lower(), area[:-3].upper()):
            found = client.get("/api/v1/listings", params={"area": f"  {query} "})
            assert [item["id"] for item in found.json()] == [listing_id], query
        assert client.get("/api/v1/listings", params={"area": ".*"}).json() == []


def test_signup_name_is_trimmed_before_its_length_is_checked():
    with TestClient(app) as client:
        too_short = client.post(
            "/api/v1/auth/register",
            json={"full_name": "  x  ", "email": f"short.{uuid4()}@example.com", "password": "SecurePass123!"},
        )
        assert too_short.status_code == 422, too_short.text
        trimmed = client.post(
            "/api/v1/auth/register",
            json={"full_name": "  Ayesha Khan ", "email": f"trim.{uuid4()}@example.com", "password": "SecurePass123!"},
        )
        assert trimmed.status_code == 201, trimmed.text
        assert trimmed.json()["user"]["full_name"] == "Ayesha Khan"


def test_photo_removed_in_an_edit_is_deleted_from_uploads():
    with TestClient(app) as client:
        uploader = {"Authorization": f"Bearer {_register(client, 'owner', 'Photo Owner')}"}
        kept, removed = (
            client.post(
                "/api/v1/listings/images",
                files={"file": ("photo.png", PNG_BYTES, "image/png")},
                headers=uploader,
            ).json()["url"]
            for _ in range(2)
        )
        token, (listing_id,) = _owner_with_verified_listings(client, [{"image_urls": [kept, removed]}])
        edited = client.patch(
            f"/api/v1/listings/{listing_id}",
            json={"image_urls": [kept]},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert edited.status_code == 200, edited.text
        assert _photo_exists(kept)
        assert not _photo_exists(removed)


def test_reviews_show_ratings_names_and_reviewed_bookings():
    with TestClient(app) as client:
        two_seats = {"rooms": [{"name": "Room 1", "seat_count": 2}]}
        owner_token, (listing_id, other_id) = _owner_with_verified_listings(client, [two_seats, {}])
        owner = {"Authorization": f"Bearer {owner_token}"}
        ratings = {}
        for name, stars in (("Ayesha Noor Khan", 5), ("Bilal", 4)):
            student = {"Authorization": f"Bearer {_register(client, 'student', name)}"}
            booking = client.post(
                "/api/v1/bookings",
                json={"listing_id": listing_id, "move_in_date": date.today().isoformat(), "duration_months": 1},
                headers=student,
            ).json()
            client.patch(f"/api/v1/bookings/{booking['id']}/status", json={"status": "approved"}, headers=owner)
            assert client.get("/api/v1/bookings/mine", headers=student).json()[0]["has_review"] is False
            posted = client.post(
                "/api/v1/reviews",
                json={"booking_id": booking["id"], "rating": stars, "comment": "  Clean and close to campus  "},
                headers=student,
            )
            assert posted.status_code == 201, posted.text
            assert posted.json()["comment"] == "Clean and close to campus"
            assert client.get("/api/v1/bookings/mine", headers=student).json()[0]["has_review"] is True
            ratings[name] = stars

        reviews = client.get(f"/api/v1/reviews/listing/{listing_id}").json()
        assert {review["reviewer_name"] for review in reviews} == {"Ayesha K.", "Bilal"}
        assert all("student_id" not in review for review in reviews)

        listing = client.get(f"/api/v1/listings/{listing_id}").json()
        assert (listing["rating"], listing["review_count"]) == (4.5, 2)
        unreviewed = client.get(f"/api/v1/listings/{other_id}").json()
        assert (unreviewed["rating"], unreviewed["review_count"]) == (None, 0)
        in_search = {item["id"]: item for item in client.get("/api/v1/listings", params={"limit": 100}).json()}
        assert in_search[listing_id]["review_count"] == 2
        owners_view = client.get("/api/v1/bookings/owner", headers=owner).json()
        assert all(item["has_review"] for item in owners_view)


def test_near_university_search_sorts_by_distance_and_skips_unmapped_areas():
    with TestClient(app) as client:
        marker = uuid4().hex[:10]
        _, (far, close, unmapped, middle) = _owner_with_verified_listings(client, [
            {"title": f"Far {marker}", "area": "DHA"},
            {"title": f"Close {marker}", "area": "Anarkali"},
            {"title": f"Unmapped {marker}", "area": "Nowhere Special"},
            {"title": f"Middle {marker}", "area": "Gulberg"},
        ])
        campus = "university of the punjab, old campus"
        found = client.get("/api/v1/listings", params={"q": marker, "near": campus, "limit": 100})
        assert found.status_code == 200, found.text
        assert [item["id"] for item in found.json()] == [close, middle, far]
        distances = [item["distance_m"] for item in found.json()]
        assert distances == sorted(distances) and distances[0] < 1000

        nearby_only = client.get("/api/v1/listings", params={"q": marker, "near": campus, "within_km": 8})
        assert [item["id"] for item in nearby_only.json()] == [close, middle]
        paged = client.get("/api/v1/listings", params={"q": marker, "near": campus, "skip": 1, "limit": 1})
        assert [item["id"] for item in paged.json()] == [middle]

        plain = client.get("/api/v1/listings", params={"q": marker, "limit": 100}).json()
        assert unmapped in [item["id"] for item in plain]
        assert all(item["distance_m"] is None for item in plain)

        unknown = client.get("/api/v1/listings", params={"near": "Hogwarts"})
        assert unknown.status_code == 422
        campuses = {u["name"]: u for u in client.get("/api/v1/areas/universities").json()}
        assert campuses["Lahore University of Management Sciences"]["short"] == "LUMS"
        assert 31.4 < campuses["Lahore University of Management Sciences"]["lat"] < 31.5


def test_owner_pin_sets_exact_location_nearby_places_and_university_distance():
    with TestClient(app) as client:
        marker = uuid4().hex[:10]
        # A pin right by LUMS on a listing whose area UniNest can't map.
        lums_gate = {"lat": 31.4705, "lng": 74.4095}
        token, (pinned, area_only) = _owner_with_verified_listings(client, [
            {"title": f"Pinned {marker}", "area": "Nowhere Special", "pin": lums_gate},
            {"title": f"Area only {marker}", "area": "Gulberg"},
        ])
        owner = {"Authorization": f"Bearer {token}"}

        listing = client.get(f"/api/v1/listings/{pinned}").json()
        assert listing["location"] == {**lums_gate, "approximate": False}
        assert listing["pin"] == lums_gate
        assert listing["nearby"]["university"]["name"] == "Lahore University of Management Sciences"
        assert listing["nearby"]["university"]["m"] < 300
        assert client.get(f"/api/v1/listings/{area_only}").json()["location"]["approximate"] is True

        near = client.get("/api/v1/listings", params={"q": marker, "near": "Lahore University of Management Sciences"}).json()
        assert [item["id"] for item in near] == [pinned, area_only]

        outside = client.patch(f"/api/v1/listings/{pinned}", json={"pin": {"lat": 24.86, "lng": 67.0}}, headers=owner)
        assert outside.status_code == 422
        removed = client.patch(f"/api/v1/listings/{pinned}", json={"pin": None}, headers=owner)
        assert removed.status_code == 200, removed.text
        assert removed.json()["pin"] is None and removed.json()["location"] is None
        assert removed.json()["is_verified"] is False  # a moved or removed pin is checked again


def test_owner_and_admin_can_preview_an_unpublished_listing():
    with TestClient(app) as client:
        owner_token = _register(client, "owner", "Preview Owner")
        owner = {"Authorization": f"Bearer {owner_token}"}
        created = client.post("/api/v1/listings", json={
            "title": "Preview me first",
            "description": "A listing that is still waiting for admin review.",
            "accommodation_type": "room",
            "rent_per_month": 15000,
            "address": "1 Test Road, Lahore",
            "area": "Gulberg",
            "rooms": [{"name": "Room 1", "seat_count": 1}],
        }, headers=owner)
        listing_id = created.json()["id"]
        path = f"/api/v1/listings/{listing_id}"

        assert client.get(path).status_code == 404
        assert client.get(path, headers={"Authorization": "Bearer not-a-real-token"}).status_code == 404
        other_owner = {"Authorization": f"Bearer {_register(client, 'owner', 'Other Owner')}"}
        assert client.get(path, headers=other_owner).status_code == 404
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Curious Student')}"}
        assert client.get(path, headers=student).status_code == 404

        preview = client.get(path, headers=owner)
        assert preview.status_code == 200, preview.text
        assert preview.json()["is_verified"] is False
        assert preview.json()["location"] is not None

        admin = User(
            id=PydanticObjectId(), full_name="Test Admin", email=f"admin.{uuid4()}@example.com",
            password_hash="unused", role="admin",
        )
        app.dependency_overrides[get_optional_user] = lambda: admin
        try:
            assert client.get(path).status_code == 200
        finally:
            app.dependency_overrides.pop(get_optional_user, None)

        # Booking still needs a published listing, even for someone who can preview it.
        booking = client.post(
            "/api/v1/bookings",
            json={"listing_id": listing_id, "move_in_date": date.today().isoformat(), "duration_months": 1},
            headers=student,
        )
        assert booking.status_code == 404


def test_owner_contact_is_shared_with_the_student_only_while_approved():
    with TestClient(app) as client:
        owner_token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        owner = {"Authorization": f"Bearer {owner_token}"}
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Contact Student')}"}
        created = client.post(
            "/api/v1/bookings",
            json={
                "listing_id": listing_id,
                "move_in_date": (date.today() + timedelta(days=30)).isoformat(),
                "duration_months": 1,
            },
            headers=student,
        ).json()
        path = f"/api/v1/bookings/{created['id']}/status"

        def mine():
            return client.get("/api/v1/bookings/mine", headers=student).json()[0]

        assert "owner_email" not in created and "owner_email" not in mine()
        approved = client.patch(path, json={"status": "approved"}, headers=owner)
        assert "owner_email" not in approved.json()  # the owner's own view has the student's details
        assert mine()["owner_name"] == "Regression Owner"
        assert mine()["owner_email"].startswith("owner.")
        cancelled = client.patch(path, json={"status": "cancelled"}, headers=student)
        assert cancelled.status_code == 200 and "owner_email" not in cancelled.json()
        assert "owner_email" not in mine()


def test_owner_is_notified_of_listing_review_decisions():
    with TestClient(app) as client:
        owner_token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        owner = {"Authorization": f"Bearer {owner_token}"}
        admin = User(
            id=PydanticObjectId(), full_name="Test Admin", email=f"admin.{uuid4()}@example.com",
            password_hash="unused", role="admin",
        )

        def notifications():
            return client.get("/api/v1/notifications", headers=owner).json()["items"]

        assert [item["event_type"] for item in notifications()] == ["listing_approved"]
        app.dependency_overrides[get_current_user] = lambda: admin
        try:
            client.patch(f"/api/v1/admin/listings/{listing_id}/verify")  # already public: no news
            rejected = client.patch(
                f"/api/v1/admin/listings/{listing_id}/reject", json={"reason": "Add clearer photos"}
            )
            assert rejected.status_code == 200, rejected.text
        finally:
            app.dependency_overrides.pop(get_current_user, None)
        items = notifications()
        assert sorted(item["event_type"] for item in items) == ["listing_approved", "listing_rejected"]
        assert any("Add clearer photos" in item["message"] for item in items)
        assert all(item["booking_id"] is None for item in items)


def test_signup_phone_is_checked_and_optional():
    with TestClient(app) as client:
        def signup(phone):
            return client.post("/api/v1/auth/register", json={
                "full_name": "Phone Person", "email": f"phone.{uuid4()}@example.com",
                "password": "SecurePass123!", "phone": phone,
            })

        assert signup(" 0300 1234567 ").json()["user"]["phone"] == "0300 1234567"
        assert signup("+92 300-1234567").status_code == 201
        assert signup("  ").json()["user"]["phone"] is None
        for bad in ("call me", "123", "1" * 20):
            assert signup(bad).status_code == 422, bad


def test_profile_name_and_phone_can_be_changed():
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {_register(client, 'owner', 'Old Name')}"}
        url = "/api/v1/auth/me"
        assert client.put(url, json={"full_name": "New Name", "phone": None}).status_code == 401
        saved = client.put(url, json={"full_name": " New Name ", "phone": " 0300 1234567 "}, headers=headers)
        assert saved.status_code == 200, saved.text
        assert (saved.json()["full_name"], saved.json()["phone"]) == ("New Name", "0300 1234567")
        # Role and email can't be changed this way, and bad values change nothing.
        client.put(
            url,
            json={"full_name": "New Name", "phone": "0300 1234567", "role": "admin", "email": "x@example.com"},
            headers=headers,
        )
        for bad in ({"full_name": "  ", "phone": None}, {"full_name": "Fine Name", "phone": "call me"}, {"phone": None}):
            assert client.put(url, json=bad, headers=headers).status_code == 422, bad
        assert client.get(url, headers=headers).json() == saved.json()
        assert client.put(url, json={"full_name": "New Name", "phone": ""}, headers=headers).json()["phone"] is None


def test_password_change_needs_the_current_password():
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {_register(client, 'student', 'Password Person')}"}
        email = client.get("/api/v1/auth/me", headers=headers).json()["email"]

        def change(current, new):
            return client.post(
                "/api/v1/auth/me/password",
                json={"current_password": current, "new_password": new},
                headers=headers,
            )

        def login(password):
            return client.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code

        assert change("WrongPass123!", "BrandNewPass1!").status_code == 400
        assert change("SecurePass123!", "SecurePass123!").status_code == 400
        assert change("SecurePass123!", "short").status_code == 422
        assert login("SecurePass123!") == 200
        changed = change("SecurePass123!", "BrandNewPass1!")
        assert changed.status_code == 200, changed.text
        # Every earlier sign-in ends; the device that made the change gets a new one.
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
        fresh = {"Authorization": f"Bearer {changed.json()['access_token']}"}
        assert client.get("/api/v1/auth/me", headers=fresh).status_code == 200
        assert (login("SecurePass123!"), login("BrandNewPass1!")) == (401, 200)


def test_profile_picture_upload_replace_and_remove():
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {_register(client, 'student', 'Picture Person')}"}
        url = "/api/v1/auth/me/avatar"

        def upload(content=PNG_BYTES):
            return client.put(url, files={"file": ("me.png", content, "image/png")}, headers=headers)

        assert client.get("/api/v1/auth/me", headers=headers).json()["avatar_url"] is None
        first = upload().json()["avatar_url"]
        assert _photo_exists(first)
        assert upload(b"<html></html>").status_code == 415
        assert client.get("/api/v1/auth/me", headers=headers).json()["avatar_url"] == first

        second = upload().json()["avatar_url"]
        assert not _photo_exists(first)

        # An owner putting the picture on a listing and taking it off again must not delete it.
        owner_token, (listing_id,) = _owner_with_verified_listings(client, [{"image_urls": [second]}])
        edited = client.patch(
            f"/api/v1/listings/{listing_id}",
            json={"image_urls": []},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert edited.status_code == 200, edited.text
        assert _photo_exists(second)

        assert client.delete(url, headers=headers).json()["avatar_url"] is None
        assert _raw_collection("images").count_documents({}) == 0
        assert client.delete(url, headers=headers).status_code == 200


def test_booking_contacts_include_profile_pictures():
    with TestClient(app) as client:
        owner_token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        owner = {"Authorization": f"Bearer {owner_token}"}
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Picture Student')}"}
        owner_avatar, student_avatar = (
            client.put(
                "/api/v1/auth/me/avatar", files={"file": ("me.png", PNG_BYTES, "image/png")}, headers=headers
            ).json()["avatar_url"]
            for headers in (owner, student)
        )
        booking = client.post(
            "/api/v1/bookings",
            json={
                "listing_id": listing_id,
                "move_in_date": (date.today() + timedelta(days=30)).isoformat(),
                "duration_months": 1,
            },
            headers=student,
        ).json()
        assert "owner_avatar_url" not in client.get("/api/v1/bookings/mine", headers=student).json()[0]
        approved = client.patch(
            f"/api/v1/bookings/{booking['id']}/status", json={"status": "approved"}, headers=owner
        ).json()
        assert approved["student_avatar_url"] == student_avatar
        mine = client.get("/api/v1/bookings/mine", headers=student).json()[0]
        assert mine["owner_avatar_url"] == owner_avatar
        assert "student_avatar_url" not in mine


def _catch_emails(monkeypatch) -> list:
    sent = []

    def deliver(message) -> None:
        if message["Subject"] != "Confirm your UniNest email address":
            sent.append(message)

    monkeypatch.setattr("app.services.email._deliver", deliver)
    return sent


def _reset_token(message) -> str:
    text = message.get_body(("plain",)).get_content()
    assert f"{settings.frontend_url}/reset-password#token=" in text
    return text.split("#token=")[1].split()[0]


def _raw_collection(name: str):
    return MongoClient(settings.MONGODB_URL)[settings.DATABASE_NAME][name]


def test_password_reset_by_email(monkeypatch):
    sent = _catch_emails(monkeypatch)
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {_register(client, 'student', 'Forgetful Person')}"}
        email = client.get("/api/v1/auth/me", headers=headers).json()["email"]

        def login(password):
            return client.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code

        def reset(token, password="BrandNewPass1!"):
            return client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": password})

        unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
        assert unknown.status_code == 202 and sent == []
        known = client.post("/api/v1/auth/forgot-password", json={"email": email.upper()})
        assert (known.status_code, known.json()) == (202, unknown.json())
        assert [message["To"] for message in sent] == [email]
        token = _reset_token(sent[0])
        # The database holds only a hash, so reading it doesn't give anyone a working link.
        assert token not in str(_raw_collection("password_resets").find_one())

        assert reset("made-up-token").status_code == 400
        assert reset(token, "short").status_code == 422  # and the link still works afterwards
        assert login("SecurePass123!") == 200
        assert reset(token).status_code == 204
        assert (login("SecurePass123!"), login("BrandNewPass1!")) == (401, 200)
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
        assert reset(token, "AnotherPass1!").status_code == 400
        assert login("BrandNewPass1!") == 200


def test_password_reset_links_are_limited_and_expire(monkeypatch):
    sent = _catch_emails(monkeypatch)
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {_register(client, 'owner', 'Impatient Person')}"}
        email = client.get("/api/v1/auth/me", headers=headers).json()["email"]
        links = _raw_collection("password_resets")

        def ask():
            assert client.post("/api/v1/auth/forgot-password", json={"email": email}).status_code == 202

        def age(minutes):
            links.update_many({}, {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(minutes=minutes)}})

        def reset(token):
            return client.post(
                "/api/v1/auth/reset-password", json={"token": token, "new_password": "BrandNewPass1!"}
            ).status_code

        for expected in (1, 1):  # asking twice within a minute sends one email
            ask()
            assert len(sent) == expected
        for expected in (2, 3, 4, 5, 5):  # and no more than five an hour
            age(5)
            ask()
            assert len(sent) == expected
        age(61)
        assert reset(_reset_token(sent[-1])) == 400
        age(59)
        assert reset(_reset_token(sent[0])) == 204  # an earlier email's link works too
        assert reset(_reset_token(sent[1])) == 400  # but using one cancels the rest

        def refuse(_message):
            raise ConnectionRefusedError

        monkeypatch.setattr("app.services.email._deliver", refuse)
        ask()
        assert links.count_documents({}) == 0

        disabled = _raw_collection("users").update_one({"email": email}, {"$set": {"is_active": False}})
        assert disabled.modified_count == 1
        sent = _catch_emails(monkeypatch)
        ask()
        assert sent == []


def test_tokens_from_before_password_versions_still_work():
    with TestClient(app) as client:
        token = _register(client, "student", "Existing Person")
        claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        assert claims.pop("ver") == 0
        old_token = jwt.encode(claims, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
        _raw_collection("users").update_many({}, {"$unset": {"token_version": ""}})
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 200
        ahead = create_access_token(claims["sub"], 1)
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {ahead}"}).status_code == 401


def _add_reviews(listing_id: str, *ratings: int) -> None:
    now = datetime.now(timezone.utc)
    _raw_collection("reviews").insert_many([
        {
            "listing_id": listing_id, "student_id": uuid4().hex, "booking_id": uuid4().hex,
            "rating": rating, "comment": "Fine", "created_at": now,
        }
        for rating in ratings
    ])


def test_search_sorts_by_price_and_rating_with_stable_pages():
    with TestClient(app) as client:
        _, (mid, cheap, dear, mid_newer) = _owner_with_verified_listings(client, [
            {"rent_per_month": 20000, "area": "Gulberg"}, {"rent_per_month": 10000, "area": "DHA"},
            {"rent_per_month": 30000, "area": "Anarkali"}, {"rent_per_month": 20000, "area": "Nowhere Special"},
        ])

        def search(**params):
            response = client.get("/api/v1/listings", params=params)
            assert response.status_code == 200, response.text
            return [item["id"] for item in response.json()]

        assert search() == search(sort="newest") == [mid_newer, dear, cheap, mid]
        assert search(sort="price_low") == [cheap, mid_newer, mid, dear]
        assert search(sort="price_high") == [dear, mid_newer, mid, cheap]

        _add_reviews(cheap, 4, 4)
        _add_reviews(mid, 4)
        _add_reviews(dear, 5, 4)
        by_rating = [dear, cheap, mid, mid_newer]
        assert search(sort="rating") == by_rating
        assert [search(sort="rating", skip=n, limit=1)[0] for n in range(4)] == by_rating
        assert search(min_rating=4) == [dear, cheap, mid]
        assert search(min_rating=4.5) == [dear]

        # With a campus, sorting by something else still gives distances and leaves out unmapped areas.
        near = {"near": "University of the Punjab, Old Campus"}
        assert search(**near) == [dear, mid, cheap]
        assert search(**near, sort="price_low") == [cheap, mid, dear]
        assert search(**near, sort="newest") == [dear, cheap, mid]
        assert search(**near, sort="rating", min_rating=4, within_km=8) == [dear, mid]
        items = client.get("/api/v1/listings", params={**near, "sort": "price_low"}).json()
        assert all(item["distance_m"] > 0 for item in items)

        for bad in ({"sort": "cheapest"}, {"min_rating": 6}, {"room": "double"}, {"amenities": "pool"}):
            assert client.get("/api/v1/listings", params=bad).status_code == 422, bad


def test_search_filters_by_room_and_amenities_however_owners_type_them():
    with TestClient(app) as client:
        _, (single, shared, both, bare) = _owner_with_verified_listings(client, [
            {"amenities": ["Fast wi-fi", "A.C.", "Semi furnished"]},
            {"amenities": ["Internet", "Mess", "UPS backup"], "rooms": [{"name": "Dorm", "seat_count": 4}]},
            {
                "amenities": ["WiFi", "AC", "Attached washroom", "CCTV"],
                "rooms": [{"name": "One", "seat_count": 1}, {"name": "Two", "seat_count": 2}],
            },
            {"amenities": ["No wifi", "un-furnished", "Unfurnished", "Vacuum", "Groups welcome"]},
        ])

        def search(**params):
            response = client.get("/api/v1/listings", params=params)
            assert response.status_code == 200, response.text
            return {item["id"] for item in response.json()}

        assert search(room="single") == {single, both, bare}
        assert search(room="shared") == {shared, both}
        assert search(amenities="wifi") == {single, shared, both}
        assert search(amenities="air_conditioning") == {single, both}
        assert search(amenities="furnished") == {single}
        assert search(amenities="meals") == search(amenities="power_backup") == {shared}
        assert search(amenities="attached_bath") == search(amenities="security") == {both}
        assert search(amenities=["wifi", "air_conditioning"], room="shared") == {both}
        assert search(amenities="parking") == set()


def _request_seat(client: TestClient, listing_id: str, headers: dict) -> dict:
    response = client.post(
        "/api/v1/bookings",
        json={
            "listing_id": listing_id,
            "move_in_date": (date.today() + timedelta(days=30)).isoformat(),
            "duration_months": 1,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _age_booking(booking_id: str, **age) -> None:
    created_at = datetime.now(timezone.utc) - timedelta(**age)
    _raw_collection("bookings").update_one(
        {"_id": PydanticObjectId(booking_id)}, {"$set": {"created_at": created_at}}
    )


def test_unanswered_requests_close_after_seven_days():
    with TestClient(app) as client:
        owner_token, (old_id, new_id, approved_id) = _owner_with_verified_listings(client, [
            {"title": "Ignored place"}, {"title": "Recent place"}, {"title": "Approved place"},
        ])
        owner = {"Authorization": f"Bearer {owner_token}"}
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Waiting Student')}"}

        def close():
            return client.portal.call(close_unanswered_requests, app.state.mongo_client)

        def news(headers):
            items = client.get("/api/v1/notifications", headers=headers).json()["items"]
            return [item["message"] for item in items if item["event_type"] == "booking_expired"]

        old, recent, approved = (_request_seat(client, item, student) for item in (old_id, new_id, approved_id))
        wait = datetime.fromisoformat(old["expires_at"]) - datetime.fromisoformat(old["created_at"])
        assert wait == timedelta(days=7)
        status_path = "/api/v1/bookings/{}/status"
        client.patch(status_path.format(approved["id"]), json={"status": "approved"}, headers=owner)
        assert close() == 0

        _age_booking(old["id"], days=7, minutes=1)
        _age_booking(recent["id"], days=6, hours=23)
        _age_booking(approved["id"], days=30)
        assert close() == 1
        assert close() == 0  # and nobody is told twice

        mine = {item["id"]: item for item in client.get("/api/v1/bookings/mine", headers=student).json()}
        assert {key: item["status"] for key, item in mine.items()} == {
            old["id"]: "expired", recent["id"]: "pending", approved["id"]: "approved",
        }
        assert mine[old["id"]]["resolution_note"] == "Closed because the owner didn't answer within 7 days."
        assert mine[old["id"]]["expires_at"] is None and "owner_email" not in mine[old["id"]]
        for headers in (student, owner):
            (message,) = news(headers)
            assert "Ignored place" in message and "7 days" in message

        for headers, status in ((owner, "approved"), (owner, "rejected"), (student, "cancelled")):
            late = client.patch(status_path.format(old["id"]), json={"status": status}, headers=headers)
            assert late.status_code == 409 and "answered in time" in late.json()["detail"]
        assert _request_seat(client, old_id, student)["status"] == "pending"  # can ask again


def test_overdue_requests_close_when_the_app_starts():
    with TestClient(app) as client:
        _, (listing_id,) = _owner_with_verified_listings(client, [{}])
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Waiting Student')}"}
        booking = _request_seat(client, listing_id, student)
        _age_booking(booking["id"], days=8)
    with TestClient(app) as client:
        for _ in range(50):
            status = client.get("/api/v1/bookings/mine", headers=student).json()[0]["status"]
            if status == "expired":
                break
            time.sleep(0.1)
        assert status == "expired"


def _email_text(message) -> str:
    return message.get_body(("plain",)).get_content()


def test_owner_is_emailed_about_a_new_request(sent_emails, monkeypatch):
    with TestClient(app) as client:
        owner_token, (listing_id, other_id) = _owner_with_verified_listings(
            client, [{"title": "Room <1>\nnear GCU"}, {}]
        )
        owner = {"Authorization": f"Bearer {owner_token}"}
        owner_email = client.get("/api/v1/auth/me", headers=owner).json()["email"]
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Sana {place} Khan')}"}
        assert sent_emails == []
        booking = client.post(
            "/api/v1/bookings",
            json={
                "listing_id": listing_id,
                "move_in_date": f"{date.today().year + 1}-02-03",
                "duration_months": 3,
                "student_message": "Is <b>WiFi</b> included?",
            },
            headers=student,
        ).json()
        (email,) = sent_emails
        assert (email["To"], email["Subject"]) == (owner_email, "New booking request for Room <1> near GCU")
        text, html = _email_text(email), email.get_body(("html",)).get_content()
        assert "Sana {place} Khan would like a seat" in text
        assert f"3 February {date.today().year + 1}" in text and "3 months" in text
        assert "Is <b>WiFi</b> included?" in text and f"{settings.frontend_url}/owner" in text
        assert "&lt;b&gt;WiFi" in html and "<b>WiFi" not in html and "Room &lt;1&gt;" in html

        # Cancelling and asking again the same day doesn't send another; a different listing does.
        client.patch(f"/api/v1/bookings/{booking['id']}/status", json={"status": "cancelled"}, headers=student)
        _request_seat(client, listing_id, student)
        assert len(sent_emails) == 1

        def refuse(_message):
            raise ConnectionRefusedError

        monkeypatch.setattr("app.services.email._deliver", refuse)
        assert _request_seat(client, other_id, student)["status"] == "pending"  # saved even if email is down


def test_owner_is_reminded_once_a_day_before_a_request_closes(sent_emails, monkeypatch):
    with TestClient(app) as client:
        owner_token, listing_ids = _owner_with_verified_listings(
            client, [{"title": f"{name} place"} for name in ("Early", "Due", "Answered", "Overdue")]
        )
        owner = {"Authorization": f"Bearer {owner_token}"}
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Waiting Student')}"}
        early, due, answered, overdue = (_request_seat(client, item, student)["id"] for item in listing_ids)
        assert len(sent_emails) == 4
        client.patch(f"/api/v1/bookings/{answered}/status", json={"status": "rejected"}, headers=owner)
        _age_booking(early, days=5, hours=23)
        _age_booking(due, days=6, hours=1)
        _age_booking(answered, days=6, hours=1)
        _age_booking(overdue, days=7, hours=1)
        closes_at = {
            item["id"]: item["expires_at"] for item in client.get("/api/v1/bookings/mine", headers=student).json()
        }[due]
        sent_emails.clear()

        def refuse(_message):
            raise ConnectionRefusedError

        with monkeypatch.context() as patch:
            patch.setattr("app.services.email._deliver", refuse)
            assert client.portal.call(remind_owners) == 0
        assert client.portal.call(remind_owners) == 1  # a failed one is tried again
        assert client.portal.call(remind_owners) == 0
        (email,) = sent_emails
        assert email["Subject"] == "Closing soon: booking request for Due place"
        lahore = datetime.fromisoformat(closes_at) + timedelta(hours=5)
        hour, half = lahore.hour % 12 or 12, "am" if lahore.hour < 12 else "pm"
        assert f"answer by {lahore.day} {lahore:%B} at {hour}:{lahore:%M} {half}." in _email_text(email)


def test_listing_can_be_deleted_once_its_stays_are_over():
    with TestClient(app) as client:
        owner_token, (listing_id,) = _owner_with_verified_listings(client, [{}])
        owner = {"Authorization": f"Bearer {owner_token}"}
        other_owner = {"Authorization": f"Bearer {_register(client, 'owner', 'Other Owner')}"}
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Past Student')}"}
        path = f"/api/v1/listings/{listing_id}"
        booking = _request_seat(client, listing_id, student)
        assert client.delete(path, headers=owner).status_code == 409  # waiting for an answer
        approved = client.patch(f"/api/v1/bookings/{booking['id']}/status", json={"status": "approved"}, headers=owner)
        assert approved.json()["status"] == "approved"
        mine = client.get("/api/v1/bookings/mine", headers=student).json()[0]
        assert not [key for key in mine if "commission" in key]

        def move_in(day: date) -> None:
            _raw_collection("bookings").update_one(
                {"_id": PydanticObjectId(booking["id"])},
                {"$set": {"move_in_date": datetime(day.year, day.month, day.day)}},
            )

        assert client.delete(path, headers=owner).status_code == 409  # not moved in yet
        move_in(date.today() - timedelta(days=5))
        blocked = client.delete(path, headers=owner)
        assert blocked.status_code == 409 and "mark the listing unavailable" in blocked.json()["detail"]
        move_in(date.today() - timedelta(days=40))
        _add_reviews(listing_id, 5)
        assert client.delete(path, headers=other_owner).status_code == 404
        assert client.delete(path, headers=owner).status_code == 204
        assert client.delete(path, headers=owner).status_code == 404
        assert _raw_collection("reviews").count_documents({}) == 0
        history = client.get("/api/v1/bookings/mine", headers=student).json()
        assert [(item["status"], item["listing_title"]) for item in history] == [("approved", None)]


def test_student_is_emailed_when_someone_else_settles_their_booking(sent_emails, monkeypatch):
    with TestClient(app) as client:
        owner_token, (listing_id, small_id, ignored_id) = _owner_with_verified_listings(
            client, [{"title": "Nice place"}, {"title": "Full place"}, {"title": "Ignored place"}]
        )
        owner = {"Authorization": f"Bearer {owner_token}"}
        client.put(
            "/api/v1/auth/me", json={"full_name": "Bilal Owner", "phone": "0300 7654321"}, headers=owner
        )
        owner_email = client.get("/api/v1/auth/me", headers=owner).json()["email"]
        student = {"Authorization": f"Bearer {_register(client, 'student', 'Sana Student')}"}
        rival = {"Authorization": f"Bearer {_register(client, 'student', 'Rival Student')}"}
        student_email = client.get("/api/v1/auth/me", headers=student).json()["email"]

        def settle(booking, status, headers=owner):
            """Change a status and return the emails it caused."""
            sent_emails.clear()
            response = client.patch(
                f"/api/v1/bookings/{booking['id']}/status", json={"status": status}, headers=headers
            )
            assert response.status_code == 200, response.text
            return list(sent_emails)

        # Approved: where to go and who to contact.
        booking = _request_seat(client, listing_id, student)
        (email,) = settle(booking, "approved")
        text = _email_text(email)
        assert (email["To"], email["Subject"]) == (student_email, "Booking approved: Nice place")
        for expected in ("Room 1, seat 1", "1 Test Road, Lahore", "Bilal Owner", owner_email, "0300 7654321"):
            assert expected in text
        assert f"{settings.frontend_url}/bookings" in text and "ommission" not in text

        (email,) = settle(booking, "cancelled")
        assert email["Subject"] == "Booking cancelled: Nice place"
        assert "The owner cancelled your booking" in _email_text(email)
        assert owner_email not in _email_text(email)

        # Declined by the owner, or because the last seat went to someone else.
        (email,) = settle(_request_seat(client, listing_id, student), "rejected")
        assert email["Subject"] == "Booking request declined: Nice place" and owner_email not in _email_text(email)
        waiting, winner = _request_seat(client, small_id, student), _request_seat(client, small_id, rival)
        settle(winner, "approved")
        (email,) = settle(waiting, "approved")
        assert email["Subject"] == "Booking request declined: Full place"
        assert "No seats remain available" in _email_text(email)

        # Nothing for their own cancellation.
        assert settle(_request_seat(client, listing_id, student), "cancelled", headers=student) == []

        ignored = _request_seat(client, ignored_id, student)
        _age_booking(ignored["id"], days=8)
        sent_emails.clear()
        assert client.portal.call(close_unanswered_requests, app.state.mongo_client) == 1
        (email,) = sent_emails
        assert (email["To"], email["Subject"]) == (student_email, "Booking request closed: Ignored place")

        def refuse(_message):
            raise ConnectionRefusedError

        last = _request_seat(client, listing_id, student)
        monkeypatch.setattr("app.services.email._deliver", refuse)
        assert settle(last, "approved") == []  # still approved while email is down
