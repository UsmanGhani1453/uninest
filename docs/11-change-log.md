# 11 — Change Log and Scope Evolution

UniNest's requirements may evolve during development. Use this log to record meaningful changes.

## Completed MVP milestones — 2026-10-16

- Confirmed the first MVP scope and selected the existing MongoDB + Beanie implementation as the project database baseline.
- Completed backend authentication, owner listing management, admin verification/rejection, and student booking request workflows, with API integration coverage.
- Replaced the Vite starter screen with public search/details, student, owner, and admin pages connected to the API.
- Added disposable per-test MongoDB databases, a local interactive admin provisioning command, and the [MVP test and demo runbook](./12-test-and-demo.md).
- Fixed the admin review blank-page issue by aligning the pending-listings API response with the fields rendered by the admin dashboard.
- Validation: backend integration tests, frontend production build, and frontend lint pass. Payment processing and reservation conflict prevention remain out of scope.

## New look — 2026-12-28

- The site has a brighter look: sky blue, blue and marigold, with the Ubuntu font from Google Fonts. The colours are at the top of `frontend/src/index.css`.
- The home page opens with a short search (university and highest rent) beside photos of three places. Below the results it explains how booking works, and invites owners to list. Keyword search, area, lowest rent and type moved next to the results, the last three under "Filters".
- The listing page starts with the photos, and the booking box overlaps them. Signed-out visitors also see "Message the owner", which leads to sign-in.
- "List your property" opens the sign-up form with "Property owner" already picked.

## Animations — 2026-12-28

- The site now moves in the style of HAAK Shop. The photo on a card grows into the big one on the listing page, cards and sections rise as they scroll into view, saving a place sends its photo to "Saved", and the header hides while scrolling down.
- Smaller touches: button shine, a wiggling bell for new notifications, shaking error messages, and grey placeholders while places load.
- It uses `frontend/src/motion.ts` and `frontend/src/motion.css`, with no added packages. People whose device asks for less motion get the site without it.

## Online deposits in test mode — 2026-12-23

- On the practice site, a student can pay the deposit of an approved booking on Safepay's test page. No real money moves, and it is off on the live site: staging and production refuse to start with Safepay keys.
- A deposit counts only when Safepay itself says that the full amount was paid. If the student closes the page before coming back, the regular checks find the payment.
- `Save Safepay keys.cmd` checks the keys of a Safepay test account and saves them, encrypted, on this computer.
- Before real payments: a Safepay merchant account, a webhook, refunds, pages for terms, privacy, refunds and complaints, an answer on collecting deposits for owners, and new wording where the site says that no payments are taken online.

## Practice copy — 2026-12-23

- Double-click `Practise UniNest.cmd` for a practice copy on this computer, at http://localhost:5199. It has six realistic listings and an approved booking, so recording and questioning payments can be tried.
- It uses its own database, `uninest_practice`, and refuses any database that isn't on this computer. Docker Desktop must be running.
- The sign-in addresses and password are at the top of `backend/scripts/practice.py`.

## Marked sample listings — 2026-12-23

- Five sample listings can fill the site until there are real ones. Every card and page says "Sample, not a real place", without a Verified badge or an address.
- Nobody can request a seat at a sample, message about it or save it. Real listings always come first in the list, and samples hide themselves once three real listings are public.
- Double-click `Sample listings.cmd` to add them to the live site or remove them. Run `Back up UniNest.cmd` at least once before, because it saves the connection string.

## Payment tracking — 2026-12-23

- Students still pay owners directly; no money goes through UniNest. Owners can now record the deposits and rent they receive for an approved booking.
- The student sees each record, gets a notification in the app, and can say that one is wrong. The owner and admins are then told.
- Owners can remove a mistaken record. It stays visible, marked as removed, but isn't counted.
- The admin page shows total rent and deposits received, questioned payments, and the commission estimate. A booking's commission counts once at least one month's rent has been received.
- The totals rely on what owners record, so a payment an owner leaves out is missing from them.

## Suspend an account — 2026-12-23

- Admins can suspend a student or owner, from a report or from the new Accounts section, and restore them later. A reason is needed; only admins see it.
- A suspended person is signed out at once and can't sign in or reset their password. An owner's listings disappear from the site, including from saved places, and come back when the account is restored.
- Bookings and requests don't change by themselves. The admin is told how many are open and can cancel them under All bookings. Requests involving a suspended person can't be approved.
- Suspending doesn't stop someone from signing up again with another email address.

## Report and block in messages — 2026-12-23

- Either person in a conversation can report it, with a reason. Admins get a notification, not an email, and see it under "Reported conversations" on the admin page.
- Admins can read a conversation only while a report about it is open. The reported person isn't told.
- Either person can block the other, and undo it. While blocked, neither can message the other, and the student can't request a seat at any of that owner's places. Current bookings and requests don't change.
- The blocked person sees only that they can't reply, not why.

## Saved places, messages, UMT and easier backups — 2026-12-23

- Students can save places with the heart and compare them on the new Saved page. Up to 100; ones that aren't public are only counted until they are available again.
- Students can message an owner from a listing, and both sides of a booking can message each other. Each sees the other's first name and last initial, never their email or phone number.
- A new message sends an email only when the earlier ones have been read and the person isn't reading the conversation at that moment. Limits: 60 messages an hour and 15 new conversations a day per account.
- When a listing is deleted, its conversations can still be read but not continued.
- UMT is in "Near my university". Superior University's main campus isn't on OpenStreetMap yet, so it's still missing.
- Double-clicking `Back up UniNest.cmd` saves a copy of the live database. It asks for the connection string once and keeps it encrypted for that Windows account.
- `python -m scripts.backup save` now refuses to save an empty database, which usually means the wrong one.

## Ready for free hosting — 2026-12-22

- Added setup files and a step-by-step guide (`docs/13-going-live.md`) for running UniNest on the free plans of Vercel, MongoDB Atlas and Brevo. Render was planned first, but it asks for a payment card.
- On hosts that pause the app between requests, emails are sent before the reply and the host's scheduler starts the regular booking checks every hour. Elsewhere nothing changes.
- New accounts must confirm their email address before booking or listing. Accounts created earlier must too: sign in and choose "Send a new link".
- After 10 wrong passwords for an account from one address, sign-in is refused for up to 15 minutes. Sign-ups, reset emails and uploads are limited as well.
- Outside local use, the API refuses to start with unsafe settings, such as the example secret key.
- New photos are kept in the database and shrunk before upload, so owners can choose photos up to 25 MB. Photos never saved to a listing are deleted after two days.
- `python -m scripts.backup` saves the database to a file, or restores one into an empty database.
- The site says so when the server takes longer than usual to answer.
- Fixed: editing a sample listing failed because its photo names were refused.

## Emails to students about their bookings — 2026-12-22

- Students get an email when their request is approved, declined or closed unanswered, and when the owner or an admin cancels their booking. Cancelling it themselves sends nothing.
- The approval email has the room and seat, the address, and the owner's name, email and phone. The other emails never include the owner's contact details.
- Opening a link to My bookings, the dashboard or the profile page while signed out now leads there after signing in.
- If email is down, the change is still saved and still shows in the app; the email isn't sent again later.

## Delete a listing, and commission hidden from students — 2026-12-22

- Owners can delete a listing from their dashboard, after confirming. It's refused while a request is unanswered or a stay is current or upcoming.
- Finished stays no longer block deleting a listing. Before, any approved booking did, for good, because bookings stay "approved" after the stay ends.
- Students no longer see the commission estimate, in the app or in the API's answers. Owners and admins still do.

## Emails to owners about booking requests — 2026-12-22

- Owners get an email when a student requests a seat (dates, message, deadline and a link to the dashboard), and one reminder a day before an unanswered request closes. Times in emails are Lahore time.
- Asking again for the same listing within a day doesn't send another email. If email is down, the request is still saved; a reminder that couldn't be sent is tried again at the next check.
- No reminder is sent if `BOOKING_REQUEST_DAYS` is 1.
- Emails use the same settings as password resets, so they go to Mailpit by default. Tests never send real email.

## Unanswered booking requests close — 2026-12-22

- A booking request the owner hasn't answered after 7 days closes by itself, with the new status `expired`. The student and owner each get a notification, and the student can ask again.
- Pending requests show when they close, to both sides. Approved bookings are never closed this way.
- The API checks at startup and every 10 minutes while it runs. Running several copies is safe: each request is closed, and its notifications sent, only once. Change the limit with `BOOKING_REQUEST_DAYS`.

## Sorting and filters — 2026-12-22

- Search results can be sorted by newest, price (either way) or rating, and by distance when a university is chosen. Places without reviews come last when sorting by rating.
- A Filters panel narrows results by single or shared room, student rating and ten amenities. Changes apply straight away.
- Owners type amenities freely, so filters match meaning rather than spelling: "wi-fi" and "Internet" both count as WiFi, and "No parking" doesn't count as parking. The patterns are in `backend/app/services/amenities.py`.
- API: `GET /listings` accepts `sort`, `room`, `min_rating` and repeated `amenities`.

## Password reset by email — 2026-12-22

- "Forgot your password?" on the sign-in and profile pages emails a link to choose a new password. A link works once, for one hour; at most one email a minute and five an hour go to an account.
- The page and API answer the same way whether or not an account uses the email. Only a hash of each link's token is stored.
- Changing or resetting a password now ends every existing sign-in to the account; the device that changed it on the profile page stays signed in. Sign-ins from before this release keep working.
- Email settings: `SMTP_*`, `EMAIL_FROM` and `FRONTEND_URL` in `backend/.env.example`. The defaults deliver to Mailpit.
- API: `POST /auth/forgot-password` and `POST /auth/reset-password`; `POST /auth/me/password` now returns a new token.

## Profile page and pictures — 2026-12-22

- Everyone signed in has a profile page at `/profile`, opened from their name in the header: change name and phone number, change password, and add, change or remove a profile picture. Email and role can't be changed there.
- Pictures are cropped to a centred square and shrunk to 512 px in the browser, which also drops location data saved by phones. Owners see the student's picture with booking requests; students see the owner's once their booking is approved. Public reviews don't show pictures.
- API: `PUT /auth/me`, `POST /auth/me/password`, `PUT` and `DELETE /auth/me/avatar`. A replaced or removed picture's file is deleted unless a listing or another profile uses it.
- Success and error messages on every page now stay in view below the header while scrolling.

## Photo gallery, owner contact, phone numbers and listing news — 2026-12-22

- Listing pages show up to five photos and open all of them in a full-screen viewer (arrow keys, Escape); phones show one photo and a button for the rest.
- Students see the owner's name, email and phone in My bookings while their booking is approved, and not before.
- Sign-up asks for a phone number: required in the form for owners, optional for students. The API checks its format but still accepts accounts without one.
- Owners are notified when an admin approves their listing or asks for changes. Notifications about a listing have no `booking_id`.

## Owners can preview their listing — 2026-12-21

- Owners can open their own listing's page while it's under review, has changes requested or is marked unavailable, from a new Preview button on their dashboard. Admins can preview any listing from the review page.
- A banner explains why students can't see the listing yet, including the admin's note when changes were requested; booking stays closed in a preview.
- API: `GET /listings/{id}` accepts an optional sign-in; other visitors still get 404 for unpublished listings.

## Owners can pin their building — 2026-12-21

- The listing form has an optional "Pin your building" map: click to drop a pin, drag to adjust, or use the device's current location. Pins must be inside Lahore.
- A pinned listing appears at its pin on every map (no "approximate" circle), and its nearby places and university distances are measured from the pin. Unpinned listings still use the centre of their area.
- Adding, moving or removing a pin sends a verified listing back for admin review; admins get a link to check the pin on OpenStreetMap.
- API: listings accept and return `pin` (`null` removes it); `GET /areas` now returns each area's centre.

## Near my university search — 2026-12-21

- The home page has a "Near my university" picker with 26 main Lahore campuses and an optional distance limit (2, 5 or 10 km). Results come nearest first, cards show the distance, and the map pins the campus.
- Distances are straight-line from the campus to the centre of each listing's area; listings in areas that can't be mapped are left out of these results.
- Listing pages' "nearest university" now uses the same campus list instead of every OpenStreetMap university entry.
- API: `GET /listings` accepts `near` and `within_km` and returns `distance_m`; new `GET /areas/universities`.

## Reviews on listing pages — 2026-12-21

- Listing cards, the map card and listing pages show the average star rating and review count ("New" before the first review).
- Listing pages have a reviews section; reviewers are shown by first name and last initial only.
- Students see "Leave a review" on approved bookings once they have moved in, and one review per booking is allowed (already enforced by the API).
- API: listing responses gain `rating` and `review_count`, bookings gain `has_review`, and `GET /reviews/listing/{id}` returns `reviewer_name`.

## Listing map and nearby places — 2026-12-21

- Listings now get an approximate map location from their area. The map point is the area's centre from OpenStreetMap, not the building itself, and no database change was needed.
- The home page has a List / Map switch with price pins; listing pages show "Where you'll be", with the nearest university, station, park, hospital and shops.
- Owners get area suggestions while typing, plus a hint when an area can't be shown on the map.
- New `GET /api/v1/areas` endpoint. Data sources and the OpenStreetMap (ODbL) credit are in `backend/data/osm/README.md`; the idea and the place list come from GharMap by Abdullah Ibn Talha (MIT).

## Change entry template
- Change ID:
- Date:
- Requested change:
- Reason / user problem:
- Type: new feature / changed requirement / bug fix / deferred feature
- Priority: P0 / P1 / P2 / future
- Impacted user roles:
- Impacted requirements and user stories:
- UI impact:
- API impact:
- Database/migration impact:
- Security/privacy impact:
- Testing required:
- Estimate / risk:
- Decision: accept / defer / reject
- Decision rationale:
- Status:

## Change rules
1. Keep the original presentation as the initial business concept, not a frozen feature list.
2. Record new ideas in the backlog before implementing them.
3. Review how a change affects frontend, backend, database, permissions, tests, and deployment.
4. If a database schema changes, create and test a migration.
5. Update requirements and acceptance criteria when behavior changes.
6. Do not silently change commission, payment, verification, or cancellation rules.
7. Keep completed work and decisions traceable; mark superseded decisions rather than deleting their history.
