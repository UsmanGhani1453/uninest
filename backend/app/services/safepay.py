"""Talks to Safepay's test server. Only pretend money can move: the real server is never used."""

import asyncio
import json
import urllib.error
import urllib.request
from urllib.parse import quote, urlencode

from app.core.config import settings

SANDBOX = "https://sandbox.api.getsafepay.com"
STARTED = "TRACKER_STARTED"
PAID = "TRACKER_ENDED"


class SafepayError(Exception):
    """Safepay couldn't be reached, or its answer made no sense."""


def is_on() -> bool:
    return settings.ENVIRONMENT == "local" and bool(settings.SAFEPAY_PUBLIC_KEY and settings.SAFEPAY_SECRET_KEY)


def _send(method: str, path: str, body: dict | None) -> dict:
    request = urllib.request.Request(
        SANDBOX + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "payment-client/1.0",
            "X-SFPY-MERCHANT-SECRET": settings.SAFEPAY_SECRET_KEY,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        raise SafepayError(f"Safepay answered {error.code}") from error
    except (OSError, ValueError) as error:
        raise SafepayError(f"Safepay could not be reached ({type(error).__name__})") from error


async def _call(method: str, path: str, body: dict | None = None):
    answer = await asyncio.to_thread(_send, method, path, body)
    if not isinstance(answer, dict) or not answer.get("data"):
        raise SafepayError("Safepay's answer had no data")
    return answer["data"]


async def create_tracker(rupees: int, booking_id: str) -> str:
    data = await _call("POST", "/order/payments/v3/", {
        "merchant_api_key": settings.SAFEPAY_PUBLIC_KEY,
        "intent": "CYBERSOURCE",
        "mode": "payment",
        "currency": "PKR",
        "amount": rupees * 100,  # in paisa
        "metadata": {"source": "hosted", "order_id": booking_id},
    })
    try:
        return str(data["tracker"]["token"])
    except (KeyError, TypeError) as error:
        raise SafepayError("Safepay's answer had no tracker") from error


async def tracker_state(tracker: str, rupees: int) -> str:
    """The payment's state, after making sure that it is for the right amount."""
    data = await _call("GET", f"/reporter/api/v1/payments/{quote(tracker, safe='')}")
    try:
        total = data["purchase_totals"]["quote_amount"]
        matches = data["token"] == tracker and total["currency"] == "PKR" and int(total["amount"]) == rupees * 100
        state = str(data["state"])
    except (KeyError, TypeError, ValueError) as error:
        raise SafepayError("Safepay's answer had no amount or state") from error
    if not matches:
        raise SafepayError("Safepay reports a different payment or amount")
    return state


async def checkout_url(tracker: str) -> str:
    """Safepay's own payment page. The address works for an hour."""
    token = await _call("POST", "/client/passport/v1/token", {})
    back = f"{settings.frontend_url}/bookings"
    return f"{SANDBOX}/embedded/?" + urlencode({
        "environment": "sandbox", "tracker": tracker, "tbt": token, "source": "hosted",
        # Safepay adds "?tracker=..." to this as it is, so it can't hold a question mark of its own.
        "redirect_url": back, "cancel_url": f"{back}?payment=cancelled",
    }, quote_via=quote)
