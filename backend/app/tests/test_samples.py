import asyncio

from fastapi.testclient import TestClient

from app.main import app
from app.tests.test_main import _owner_with_verified_listings, _raw_collection
from app.tests.test_saved_and_messages import API, _admin, _people, _start
from scripts import sample_listings


def _search(client, **params):
    return client.get(f"{API}/listings", params=params).json()


def test_samples_are_marked_and_cannot_be_used():
    assert asyncio.run(sample_listings.run("add")) == 5
    assert asyncio.run(sample_listings.run("add")) == 0  # adding again changes nothing
    with TestClient(app) as client:
        admin = _admin(client)
        found = _search(client)
        assert len(found) == 5
        for item in found:
            assert item["is_sample"] is True and item["is_verified"] is False
            assert item["title"].startswith("Sample: ") and "not a real place" in item["description"]
            assert item["address"] == "No real address" and item["pin"] is None
        sample = found[0]["id"]
        assert all(item["image_urls"][0].startswith("/uploads/sample-") for item in found)
        assert client.get(found[0]["image_urls"][0]).status_code == 200

        # A real place comes first whatever the order, even the dearest one sorted by price.
        _, student, (real,) = _people(client, [{"title": "Real place", "rent_per_month": 90000, "area": "Johar Town"}])
        for params in ({}, {"sort": "price_low"}, {"sort": "price_high"}, {"sort": "rating"}, {"sort": "newest"},
                       {"near": "Government College University"}):
            assert _search(client, **params)[0]["id"] == real, params

        body = {"listing_id": sample, "move_in_date": "2099-01-01", "duration_months": 1}
        refusals = [
            client.post(f"{API}/bookings", json=body, headers=student),
            client.put(f"{API}/saved/{sample}", headers=student),
            _start(client, student, "Is this free?", listing_id=sample),
        ]
        assert [(answer.status_code, answer.json()["detail"]) for answer in refusals] == [
            (409, "This is an example, not a real place.")
        ] * 3
        assert client.get(f"{API}/admin/listings/pending", headers=admin).json() == []


def test_samples_hide_once_there_are_enough_real_listings_and_can_be_removed():
    asyncio.run(sample_listings.run("add"))
    with TestClient(app) as client:
        sample = _search(client)[0]["id"]
        token, ids = _owner_with_verified_listings(client, [{"title": f"Real place {n}"} for n in range(3)])
        owner = {"Authorization": f"Bearer {token}"}
        assert sorted(item["id"] for item in _search(client)) == sorted(ids)
        assert client.get(f"{API}/listings/{sample}").status_code == 404

        client.patch(f"{API}/listings/{ids[0]}", json={"is_available": False}, headers=owner)
        assert len(_search(client)) == 7
        assert client.get(f"{API}/listings/{sample}").status_code == 200
    assert asyncio.run(sample_listings.run("remove")) == 5
    assert _raw_collection("listings").count_documents({}) == 3
    assert _raw_collection("images").count_documents({}) == 0
