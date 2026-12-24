# UniNest

A website that helps university students in Lahore find and book hostels and apartments. An admin checks each listing before it appears in search.

**Live site:** https://uninest-lahore.vercel.app

![UniNest home page](docs/images/home.png)

## What it does

**Students** can:
- search by area, university, rent, room type, amenities and rating, or by distance from a campus
- see results as a list or on a map
- request a booking, save places, message owners and leave reviews

**Owners** can:
- list a property with its rooms, seats and monthly rent per seat
- approve or reject booking requests
- record payments made to them directly

**Admins** can:
- verify or reject new listings
- handle reports and suspend accounts

UniNest is an MVP. The live site includes sample listings, marked "Sample, not a real place". Online deposits use Safepay's test mode, so no real money moves.

## How booking works

Hostels often rent by the bed, so UniNest books **seats**, not whole properties.

1. A student sends a request with a move-in date and length of stay. This doesn't hold a seat.
2. When the owner approves it, the API looks for the first seat that is free for those dates.
3. The check and the approval run in one MongoDB transaction that also updates the listing. Two approvals at the same moment can't take the same seat.
4. Requests that go unanswered for 7 days close by themselves.

The code is in [`backend/app/routers/bookings.py`](backend/app/routers/bookings.py).

## Built with

| Part | Tools |
| --- | --- |
| API | Python, FastAPI, Beanie, Pydantic |
| Database | MongoDB (replica set, for transactions) |
| Sign-in | JWT, Argon2 password hashing |
| Website | React, TypeScript, Vite, MapLibre |
| Tests | pytest |
| Local services | Docker Compose, Mailpit |
| Hosting | Vercel |

## Run it on your computer

You need [Python](https://www.python.org/downloads/) 3.11 or newer, [Node.js](https://nodejs.org/) 22.12 or newer and [Docker Desktop](https://www.docker.com/products/docker-desktop/). The commands are for Windows PowerShell.

**1. Get the code, then start MongoDB and Mailpit**

```powershell
git clone https://github.com/UsmanGhani1453/uninest.git
cd uninest
docker compose up -d
```

**2. Start the API**

```powershell
cd backend
py -m venv venv
venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
uvicorn app.main:app --reload
```

**3. Start the website** in a second terminal, from the `uninest` folder

```powershell
cd frontend
npm install
npm run dev
```

| Open | Address |
| --- | --- |
| Website | http://localhost:5173 |
| API documentation | http://127.0.0.1:8000/docs |
| Emails sent by the app | http://localhost:8025 |

**4. Add an admin and sample listings** (optional), from `backend` with the virtual environment active

```powershell
python -m scripts.create_admin
python -m scripts.seed_demo
```

## Run the tests

The tests need MongoDB running. Each one uses its own temporary database.

```powershell
cd backend
python -m pytest -q
```

## Folders

```text
backend/    FastAPI app, tests and scripts
frontend/   React website
docker/     MongoDB setup
docs/       Requirements, architecture, testing and deployment notes
```

More detail: [backend](backend/README.md), [frontend](frontend/README.md), [architecture](docs/06-technical-architecture.md), [test and demo guide](docs/12-test-and-demo.md), [going live](docs/13-going-live.md).

## Credits

- Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, under the ODbL.
- The map idea and place list come from GharMap by Abdullah Ibn Talha (MIT). See [`backend/data/osm/README.md`](backend/data/osm/README.md).
- Sample listing photos are from Unsplash. See [`backend/demo/CREDITS.md`](backend/demo/CREDITS.md).

## Author

Muhammad Usman Ghani: [LinkedIn](https://www.linkedin.com/in/muhammadusmanghani0), [GitHub](https://github.com/UsmanGhani1453)
