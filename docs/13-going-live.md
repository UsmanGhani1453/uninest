# Going live for free

This puts UniNest online with free plans: **Vercel** (website and API), **MongoDB Atlas** (database and photos) and **Brevo** (email). It suits a demo or a small unpaid trial: Vercel's free plan is for non-commercial use only. Limits are listed at the end.

Type passwords only into the services' own websites or your own terminal. Never put them in a file in this project or in a chat.

## 1. Database: MongoDB Atlas

1. Create an account at https://www.mongodb.com/atlas and create a **Free** cluster. Choose Mumbai, where the API runs too. Decline the sample dataset; it uses up the free space.
2. Under **Database Access**, add a user with a generated password and the "Read and write to any database" role. Make the password long and random, because it is what protects the database. Use only letters and numbers; other characters need special encoding.
3. Under **Network Access**, add `0.0.0.0/0`. Vercel's free plan has no fixed addresses, so the database has to accept connections from anywhere; only the password keeps others out.
4. Choose **Connect > Drivers** and copy the connection string. Replace `<db_password>` with the user's password.

## 2. Email: Brevo

1. Create an account at https://www.brevo.com.
2. Under **Senders**, add the email address UniNest should send from and enter the code Brevo sends to it.
3. On the **SMTP** page, note the SMTP login and create an **SMTP key** (not an API key).

Without your own domain, some emails will land in spam.

## 3. API: Vercel

1. Create an account at https://vercel.com/signup with GitHub, on the free **Hobby** plan.
2. Make two different secrets by running this twice, and save both in your password manager:

   ```powershell
   C:\uninest\backend\venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Choose **Add New > Project** and import the repository. Set:
   - **Project Name**: `uninest-lahore-api`
   - **Root Directory**: `backend`
   - **Framework Preset**: FastAPI
4. Under **Environment Variables**, paste this block into the first name field:

   ```text
   ENVIRONMENT=production
   SERVERLESS=true
   DATABASE_NAME=uninest
   CLIENT_IP_HEADER=X-Vercel-Forwarded-For
   FRONTEND_ORIGINS=https://uninest-lahore.vercel.app
   SMTP_HOST=smtp-relay.brevo.com
   SMTP_PORT=587
   SMTP_SECURITY=starttls
   ```

   Then add these yourself:

   | Name | Value |
   |---|---|
   | `MONGODB_URL` | The connection string from step 1 |
   | `JWT_SECRET` | The first secret |
   | `CRON_SECRET` | The second secret |
   | `SMTP_USERNAME` | The Brevo SMTP login |
   | `SMTP_PASSWORD` | The Brevo SMTP key |
   | `EMAIL_FROM` | `UniNest <the address you verified>` |

5. Choose **Deploy**, then open `https://uninest-lahore-api.vercel.app/health`. It should say `ok`.

If it doesn't, open the project's **Logs**. "UniNest can't start with these settings" is followed by what to fix. After changing a variable, redeploy: a new value only applies to new deployments.

`backend/vercel.json` runs the API in Mumbai and starts the regular booking checks every hour. The project's **Schedules** page shows each run.

## 4. Website: Vercel

1. Import the same repository again as a second project. Set:
   - **Project Name**: `uninest-lahore`
   - **Root Directory**: `frontend`
   - **Framework Preset**: Vite
2. Add one variable, `VITE_API_BASE_URL`, with the value `https://uninest-lahore-api.vercel.app/api/v1`.
3. Choose **Deploy**, and check the address on the project's page. If a name was taken, the address differs. In that case, correct `FRONTEND_ORIGINS` on the API or `VITE_API_BASE_URL` on the website, and redeploy the one you changed.

## 5. Create the first admin

Run this on your computer, from `C:\uninest\backend`. Paste the connection string when asked.

```powershell
$env:MONGODB_URL = Read-Host "Atlas connection string"
.\venv\Scripts\python.exe -m scripts.create_admin
Remove-Item Env:MONGODB_URL
```

Don't run `scripts.seed_demo` on the live database: its listings are fictional.

## 6. Check it

1. Create a student account on the live site and confirm its email.
2. Create an owner account, confirm it, add a listing with a photo and approve it as the admin.
3. Request a place as the student, and check that both emails arrive.

## Sample listings

To show owners and students how the site looks before there are real places, double-click **Sample listings** in `C:\uninest` and choose 1. Choose 2 to remove them. They are clearly marked, can't be requested, and hide themselves once three real listings are public. Never run `scripts.seed_demo` on the live database: its listings look real.

## Backups

The free database has **no automatic backups**. Save a copy regularly, for example weekly and before big changes: double-click **Back up UniNest** in `C:\uninest`.

The first time, it asks for the Atlas connection string and the database password. After a backup that worked, it remembers them, encrypted so that only your Windows account on this computer can read them. If you change the password later, it offers to ask again.

The file goes in `backend\backups`, which Git ignores. It holds people's names, emails and phone numbers, so keep it private.

To put a copy back, run this from `C:\uninest\backend`. It uses a new, empty database:

```powershell
$env:MONGODB_URL = Read-Host "Atlas connection string"
$env:DATABASE_NAME = "uninest_restored"
.\venv\Scripts\python.exe -m scripts.backup restore backups\<file>.zip
Remove-Item Env:MONGODB_URL, Env:DATABASE_NAME
```

It refuses to write into a database that already has records. To use the restored copy, change `DATABASE_NAME` on Vercel and redeploy.

## Updates

Pushing to `main` updates the live site. Run the tests first.

## What the free plans limit

- Vercel's free plan is for **non-commercial use only**. Before UniNest earns commission, move to a paid plan or another host.
- Vercel includes about 1 million API calls, 4 hours of processor time and 100 GB of traffic a month. Going over pauses the feature instead of charging.
- Atlas holds 512 MB and Brevo sends 300 emails a day.
- Photos share the 512 MB. They are shrunk before upload, so there is room for roughly 1,000.
- Old requests are closed and reminders sent once an hour. The scheduler that does this is a beta feature of Vercel's.

To grow, upgrade the Vercel plan, and the Atlas cluster to Flex, which includes daily backups. The app itself doesn't need to change.
