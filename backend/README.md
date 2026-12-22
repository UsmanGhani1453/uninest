# UniNest API (local development)

## Requirements
- Python 3.11 or newer
- Docker Desktop running
- MongoDB replica set and Mailpit from the project root's `docker-compose.yml`

## Setup in Windows CMD
```cmd
cd C:\uninest\backend
py -3.13 -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
copy .env.example .env
```
If you already have `backend\.env`, do not overwrite it; update its values instead.

`requirements-dev.txt` installs the app plus the test tools. A server that only runs the API needs `requirements.txt`.

Run from `C:\uninest\backend`:
```cmd
uvicorn app.main:app --reload
```

Open:
- API docs: http://127.0.0.1:8000/docs (click **Authorize** and enter your email as the username to try protected endpoints)
- Health: http://127.0.0.1:8000/health
- Mailpit: http://localhost:8025

## Important
- Registration accepts `student` and `owner`. Admin role must be provisioned manually; public registration cannot create admins.
- Listings are hidden from normal search until an admin verifies them.
- Owners configure the listing's rooms and seat counts; monthly rent and deposit are per seat.
- Owners assign the first available seat when approving a request. Pending requests do not hold seats, and overlapping approved stays cannot use the same seat.
- Requests not answered within `BOOKING_REQUEST_DAYS` (7) close by themselves. The running API checks at startup and every 10 minutes; no separate job is needed.
- Booking requests, decisions, and cancellations create persistent in-app notifications for the relevant student, owner, and admins. Users can review their latest notifications and mark them read.
- Booking commission is snapshotted at 20% of one month's seat rent; no real payment is processed.
- OTP, production email, real payments, map/geospatial search, and full moderation workflows are not implemented yet.
- Password reset and booking request emails go to Mailpit by default. For real delivery, set `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_FROM` and `FRONTEND_URL` in `.env`.
- Before deployment, use a strong random `JWT_SECRET`, restrict CORS, add rate limits and email verification, and configure real payment/email providers.
