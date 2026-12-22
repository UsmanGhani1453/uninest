# Going live for free

This puts UniNest online with free plans: **Render** (website and API), **MongoDB Atlas** (database and photos) and **Brevo** (email). It suits a demo or a small trial. Limits are listed at the end.

Type passwords only into the services' own websites or your own terminal. Never put them in a file in this project or in a chat.

## 1. Database: MongoDB Atlas

1. Create an account at https://www.mongodb.com/atlas and create a **Free** cluster. Choose Singapore if it's offered, otherwise the closest region.
2. Under **Database Access**, add a user with a generated password and the "Read and write to any database" role. Use only letters and numbers in the password; other characters need special encoding.
3. Under **Network Access**, add `0.0.0.0/0` for now. Step 5 narrows this down.
4. Choose **Connect > Drivers** and copy the connection string. Replace `<db_password>` with the user's password.

## 2. Email: Brevo

1. Create an account at https://www.brevo.com.
2. Under **Senders**, add the email address UniNest should send from and enter the code Brevo sends to it.
3. On the **SMTP** page, note the SMTP login and create an **SMTP key** (not an API key).

Without your own domain, some emails will land in spam.

## 3. Website and API: Render

1. Create an account at https://render.com and connect the GitHub repository.
2. Choose **New > Blueprint** and pick the repository. Render reads `render.yaml`.
3. Fill in the values it asks for:

   | Name | Value |
   |---|---|
   | `MONGODB_URL` | The connection string from step 1 |
   | `FRONTEND_ORIGINS` | `https://uninest-lahore.onrender.com` |
   | `SMTP_USERNAME` | The Brevo SMTP login |
   | `SMTP_PASSWORD` | The Brevo SMTP key |
   | `EMAIL_FROM` | `UniNest <the address you verified>` |
   | `VITE_API_BASE_URL` | `https://uninest-lahore-api.onrender.com/api/v1` |

4. When both services exist, check their real addresses at the top of their pages. If a name was taken, Render adds letters to it. In that case:
   - On the API, correct `FRONTEND_ORIGINS` under **Environment**.
   - On the website, correct `VITE_API_BASE_URL`, then choose **Manual Deploy**. The website only picks up a new value when it's built again.

If the API doesn't start, open its **Logs**. "UniNest can't start with these settings" is followed by what to fix.

## 4. Create the first admin

Run this on your computer, from `C:\uninest\backend`. Paste the connection string when asked.

```powershell
$env:MONGODB_URL = Read-Host "Atlas connection string"
.\venv\Scripts\python.exe -m scripts.create_admin
Remove-Item Env:MONGODB_URL
```

Don't run `scripts.seed_demo` on the live database: its listings are fictional.

## 5. Check it, then close the database to others

1. Create a student account on the live site and confirm its email.
2. Create an owner account, confirm it, add a listing with a photo and approve it as the admin.
3. Request a place as the student, and check that both emails arrive.
4. On the API's Render page, open **Connect > Outbound** and copy the IP ranges. In Atlas's **Network Access**, add each range and your own address, then delete `0.0.0.0/0`. Sign in to the site again to check that it still works.

## Backups

The free database has **no automatic backups**. Save a copy regularly, for example weekly and before big changes:

```powershell
$env:MONGODB_URL = Read-Host "Atlas connection string"
.\venv\Scripts\python.exe -m scripts.backup save
Remove-Item Env:MONGODB_URL
```

The file goes in `backend\backups`, which Git ignores. It holds people's names, emails and phone numbers, so keep it private.

To put a copy back, set `MONGODB_URL` the same way and set `DATABASE_NAME` to a new, empty database:

```powershell
$env:DATABASE_NAME = "uninest_restored"
.\venv\Scripts\python.exe -m scripts.backup restore backups\<file>.zip
```

It refuses to write into a database that already has records. To use the restored copy, change `DATABASE_NAME` on Render.

## Updates

Pushing to `main` updates the live site. Run the tests first.

## What the free plans limit

- The API sleeps after 15 minutes without visitors. The next visitor waits about a minute and sees a message about it.
- Closing old requests and sending reminders happen only while the API is awake. It catches up when it wakes, but a reminder is missed if it sleeps through the whole last day.
- Render includes 5 GB of traffic a month, Atlas holds 512 MB and Brevo sends 300 emails a day.
- Photos share the 512 MB. They are shrunk before upload, so there is room for roughly 1,000.

To grow, change `plan` in `render.yaml` and upgrade the Atlas cluster to Flex, which includes daily backups. The app itself doesn't need to change.
