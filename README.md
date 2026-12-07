# S.A.V.E. — Save Ampere for Valued Electricity

A Django web app that helps households track appliance electricity usage and cost, see where their power bill comes from, and cut consumption.

**Course:** CSIT327 – Information Management 2 · **Section:** G07 · **School:** CIT-U
**Developer:** Josh Boniao

| | |
|---|---|
| **Deployment Link** | https://save-electricity-ht9c.onrender.com |
| **GitHub Repository** | https://github.com/JoshBoniao/S.A.V.E.-Boniao-Josh-G07 |
| **Docs** | [`docs/`](docs/) (PD2 report, PD3 report, Final SRS) |

---

## Features

- **Appliance management** – register appliances with category, wattage and notes; edit and delete safely.
- **Usage logging** – record hours used per appliance per day. Energy (kWh) and cost are computed automatically from the electricity rate in force on that date.
- **Electricity rates** – household administrators set the per-kWh rate with an effective date; past records keep the rate they were saved with.
- **Dashboard** – today / this month / this year totals, projected monthly bill, daily and monthly charts, breakdown by category and appliance, and insights.
- **Reports** – usage and cost summaries.
- **Role-based access** – *Household User* and *Household Admin*; admins can manage rates and user roles.
- **Hardened for production** – input validation, ownership checks (other users' records return 404), role checks (403), custom 403/404/500 pages, database constraints, CSRF, secure cookies, HTTPS-only mode.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Django 6, Python 3.14 |
| Database | PostgreSQL (Supabase) via `dj-database-url` |
| Static files | WhiteNoise |
| Server | Gunicorn |
| Hosting | Render (web service) |

---

## Test accounts

> These are **test-only** credentials created by the `seed_test_accounts` command for grading. They are not real accounts.

| Role | Username | Password |
|---|---|---|
| Household Admin | `save_admin` | `SaveAdmin#2026` |
| Household User | `save_user` | `SaveUser#2026` |

Sample data (5 appliances and 30 days of usage for `save_user`, plus a default rate of ₱12.00/kWh effective 2026-01-01) is loaded by `seed_demo_data`.

---

## Run locally

```bash
# 1. Clone
git clone https://github.com/JoshBoniao/S.A.V.E.-Boniao-Josh-G07.git
cd S.A.V.E.-Boniao-Josh-G07

# 2. Virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Dependencies
pip install -r requirements.txt

# 4. Environment variables
copy .env.example .env         # Windows  (cp .env.example .env on macOS / Linux)
# then edit .env with your own values (see table below)

# 5. Database + sample data
python manage.py migrate
python manage.py seed_test_accounts
python manage.py seed_demo_data

# 6. Start the server
python manage.py runserver
```

Open http://127.0.0.1:8000/ and sign in with a test account above.

For local development set `DEBUG=True` in `.env` so static files are served by `runserver`.

### Environment variables

Never commit `.env`. It is listed in `.gitignore`; `.env.example` holds placeholders only.

| Variable | Purpose | Example |
|---|---|---|
| `SECRET_KEY` | Django secret key (required when `DEBUG=False`) | long random string |
| `DEBUG` | `True` locally, `False` in production | `False` |
| `DATABASE_URL` | PostgreSQL connection string (Supabase session pooler) | `postgresql://user:password@host:5432/postgres?sslmode=require` |
| `ALLOWED_HOSTS` | Comma-separated hostnames | `save-electricity-ht9c.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated origins, including `https://` | `https://save-electricity-ht9c.onrender.com` |

Generate a secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

---

## Run the tests

```bash
python manage.py test
```

The suite (53 tests) covers valid and invalid input, login-required and ownership rules, role permissions, safe deletes, error pages, database integrity constraints and security settings. The test database is created on the configured PostgreSQL server, so a full run takes a few minutes.

---

## Deployment steps (Render + Supabase)

### 1. Database – Supabase
1. Create a Supabase project and copy the **Session pooler** connection string.
2. Append `?sslmode=require` and use it as `DATABASE_URL`.

### 2. Web service – Render
1. In Render choose **New → Web Service** and connect this GitHub repository.
2. Set the branch to **`main`**.
3. Use these settings:

| Setting | Value |
|---|---|
| Runtime | Python 3 (version pinned by `.python-version` = `3.14`) |
| Build Command | `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate --noinput && python manage.py seed_test_accounts && python manage.py seed_demo_data` |
| Start Command | `gunicorn save.wsgi:application` |

4. Under **Environment**, add `SECRET_KEY`, `DEBUG=False`, `DATABASE_URL`, `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` (values in the table above, using your own Render hostname).
5. Deploy. Migrations and test accounts run automatically during the build.

### 3. Verify
- The site loads over **HTTPS** with styling.
- You can sign in as `save_admin` and `save_user`.
- Visiting a missing page shows the custom 404 page (no debug output).

> Render's free tier sleeps after inactivity, so the first request may take about a minute to wake the service.

---

## Project structure

```
save/            Project settings, URLs, WSGI
accounts/        Custom user model, roles, login/registration, user management, seed commands
tracker/         Appliances, categories, rates, usage records, forms, views, tests
dashboard/       Dashboard view and statistics service
templates/       HTML templates (including 403 / 404 / 500 pages)
static/          CSS and assets
docs/            PD2, PD3 and Final SRS documents
```

## Git workflow

- `main` – production branch, deployed to Render; no direct commits.
- `develop` – integration branch.
- Work branches (`feature/…`, `fix/…`, `deploy/…`, `docs/…`) are merged into `develop` through pull requests, then `develop` is merged into `main` through a pull request. Merged branches are kept.

## License

Academic project for CSIT327 – Information Management 2, CIT-U.
