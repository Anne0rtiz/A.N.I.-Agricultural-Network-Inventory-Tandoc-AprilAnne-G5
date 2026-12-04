# A.N.I. (Agricultural Network & Inventory)

IT317 – G5 · IM2 Project
Stack: Django (templates) + PostgreSQL / Supabase · deployed on Render.

## Deployment

| | |
|---|---|
| **Live site** | **https://ani-tandoc.onrender.com** |
| Repository | https://github.com/Anne0rtiz/A.N.I.-Agricultural-Network-Inventory-Tandoc-AprilAnne-G5 |
| Final SRS | [`docs/A.N.I.-Agricultural-Network-Inventory-Tandoc-AprilAnne-G5-SRS.pdf`](docs/A.N.I.-Agricultural-Network-Inventory-Tandoc-AprilAnne-G5-SRS.pdf) |

> Free hosting sleeps after ~15 minutes without visitors. The first page load after that can take up
> to a minute; after that it is fast.

### Test accounts (test passwords only)

| Role | Username | Password |
|---|---|---|
| Cooperative Admin | `demo_admin` | `AniDemo#2026` |
| Farmer | `demo_farmer1` | `AniDemo#2026` |
| Farmer | `demo_farmer2` | `AniDemo#2026` |

The demo cooperative already has 5 machines, crop drop-offs, returned rentals, one rental still out
(Knapsack Sprayer, so *Log return* can be tried) and pending / approved / rejected reservations.
These are created by `python manage.py seed_demo`, which runs on every deploy and never duplicates data.

## Roles

| Role | How they sign up | Lands on |
|---|---|---|
| **Cooperative Admin** | Registers and enters a cooperative name; the cooperative gets an 8-character **join code** | `/dashboard/admin/` |
| **Farmer** | Registers with the cooperative's join code | `/dashboard/farmer/` |

## Core feature: QR-Based Proxy Logging (Equipment Rentals & Crop Drop-offs)

Smallholder farmers don't need smartphones: each farmer gets a printed **QR ID card** (the QR holds
their Farmer ID, e.g. `ANI-00012`). At the cooperative hub the **Cooperative Admin scans the card** and
logs a **crop drop-off** or an **equipment rental** on the farmer's behalf. Everything is stored in
PostgreSQL/Supabase and rolls up into yield totals and a searchable transaction log.

**Flow**

1. Admin adds the cooperative's machines (*Machinery*) and prints farmer cards (*QR ID Cards*).
2. At the hub the farmer shows the card; the admin opens *QR Logging* and **scans** it (phone camera,
   handheld USB scanner, or type the ID) → the farmer's workspace opens.
3. **Crop drop-off:** crop type, weight (kg), grade, notes → saved, yield totals update.
4. **Equipment rental:** machine + expected hours → the system checks the schedule (machine not already
   out, not reserved by someone else) → rental starts. *Log return* closes it.
5. *Transaction Log*: search/filter all rentals and drop-offs, edit or delete mistaken entries.
6. Farmers can log in to see *My Contributions*, *My QR ID* and *My Reservations*.

**Advance booking (supporting module).** Farmers can also pre-book machinery (*Browse Machinery* →
*Reserve*). The admin approves or rejects; approved bookings are respected when a walk-in rental is
logged, and the booking is marked *Completed* when the equipment is returned.

**Data model (ERD)**

```
Cooperative 1───* User (role: admin | farmer, farmer_code)
Cooperative 1───* Machine
User(farmer) 1──* CropDeposit        (logged_by → User admin)
User(farmer) 1──* EquipmentRental *──1 Machine        (reservation → Reservation, optional)
User(farmer) 1──* Reservation     *──1 Machine        (reviewed_by → User admin)
```

**CRUD**

| Entity | Create | Read | Update | Delete |
|---|---|---|---|---|
| Crop drop-off | Admin (farmer workspace) | Admin (log, dashboard), Farmer (own) | Admin (Transaction Log → Edit) | Admin |
| Equipment rental | Admin (farmer workspace) | Admin, Farmer (own) | Admin (Log return) | Admin |
| Machine | Admin | Admin, Farmer (catalog) | Admin | Admin (blocked if it has history) |
| Reservation | Farmer | Farmer (own), Admin (own cooperative) | Farmer (while pending); Admin (approve / reject / complete) | Farmer (own, once closed) |

**Validation / business rules**

- Farmer ID must belong to a farmer in the admin's own cooperative (scan / typed ID).
- Crop drop-off: crop type required; weight > 0 and ≤ 50,000 kg.
- Rental: only available machines of the cooperative; 0.5–12 expected hours; a machine that is still out
  can't be rented again; blocked if another farmer holds an approved reservation overlapping the window.
- Reservation: no past dates, ≤ 60 days ahead, 5 AM–8 PM, end after start, ≤ 10 h, no overlap with approved
  bookings, rejection needs a reason.
- Clear success / error messages on every action; destructive actions are POST-only + CSRF-protected.

**Access control.** All pages require login. Admin pages are admin-only (403 otherwise); admins only see
their own cooperative's data (404 otherwise); farmers only see their own records.

### Feature URLs

| URL | Access |
|---|---|
| `/proxy/scan/`, `/proxy/farmer/<ID>/`, `/proxy/transactions/` | Admin |
| `/proxy/cards/`, `/proxy/cards/<ID>/` (printable QR card) | Admin |
| `/proxy/my/qr/`, `/proxy/my/contributions/` | Farmer |
| `/machinery/machines/…`, `/machinery/manage/reservations/…` | Admin |
| `/machinery/catalog/`, `/machinery/reservations/…` | Farmer |

## Standard features (Phase 1)

Registration (role + join code), login / logout, role-based dashboards, profile view/edit with photo.
See `accounts/`. Account URLs: `/register/`, `/login/`, `/logout/` (POST), `/dashboard/`,
`/dashboard/admin/`, `/dashboard/farmer/`, `/profile/`, `/profile/edit/`.

## Setup

```bash
git clone <repo-url> && cd <repo>
python -m venv venv
venv\Scripts\activate            # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt     # includes segno, used to draw the QR codes
```

Create `.env` in the project root (never commit it):

```
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=True        # defaults to False when omitted; keep False in production
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=            # optional: one connection string instead of the DB_* values below
DB_NAME=postgres
DB_USER=<supabase user>
DB_PASSWORD=<supabase password>
DB_HOST=<supabase host>
DB_PORT=5432
DB_SSLMODE=require
```

Then:

```bash
python manage.py migrate
python manage.py seed_demo          # optional: demo cooperative, accounts and machines
python manage.py runserver
```

Open http://127.0.0.1:8000/.

The demo / test accounts are listed under [Deployment](#test-accounts-test-passwords-only) above.

### Tests

```bash
python manage.py test --settings=config.settings_test    # runs on in-memory SQLite, no DB needed
python manage.py test                                    # same suite against your PostgreSQL/Supabase DB
python manage.py test proxylog --settings=config.settings_test   # only the core feature (QR proxy logging)
```

Core-feature tests live in `proxylog/tests/` (`test_proxylog.py`, `test_hardening.py`, `test_seed_demo.py`) and `machinery/tests/`; deployment tests in `accounts/tests/test_deployment.py`.
See `.env.example` for the required environment variables.

## Deployment steps (Render + Supabase)

What was done to put A.N.I. online. Production settings live in `config/settings.py`; nothing secret
is in the code.

**1. Production settings (branch `deploy/production-settings`)**

- `DEBUG` is off unless `DJANGO_DEBUG=True`; the app refuses to start without `DJANGO_SECRET_KEY`.
- Database from `DATABASE_URL` (Supabase connection string) or the `DB_*` variables.
- Render's domain (`RENDER_EXTERNAL_HOSTNAME`) is added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`
  automatically; extra domains can go in `DJANGO_ALLOWED_HOSTS` / `DJANGO_CSRF_TRUSTED_ORIGINS`.
- WhiteNoise serves static files collected by `collectstatic`; gunicorn runs the app.
- HTTPS only: `SECURE_PROXY_SSL_HEADER`, SSL redirect, HSTS, secure cookies.
  `python manage.py check --deploy` reports no issues.
- Profile photos are saved in PostgreSQL (`accounts/storage.py`, table `accounts_storedfile`) because
  Render's free disk is wiped on every deploy, and are served at `/media/...` to logged-in users.
- `build.sh` = install requirements → `collectstatic` → `migrate` → `seed_demo`.

**2. Database (Supabase)**

1. Supabase → the project → **Connect** → copy the **Session pooler** connection string
   (`postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres`).
   Use the pooler, not the *Direct connection*: Render's free plan has no IPv6, and the direct host is IPv6-only.
2. Replace `[YOUR-PASSWORD]` with the database password. If the password has `@ # / : ?` in it,
   URL-encode those characters (e.g. `@` → `%40`).

**3. Web service (Render)**

1. Render → **New → Web Service** → connect the GitHub repository, branch **`main`**.
2. Settings:
   - Language: **Python 3** · Instance type: **Free**
   - Build command: `bash build.sh`
   - Start command: `gunicorn config.wsgi:application`
3. **Environment** variables:

   | Key | Value |
   |---|---|
   | `DJANGO_SECRET_KEY` | a long random string (Render → *Generate*) |
   | `DJANGO_DEBUG` | `False` |
   | `DATABASE_URL` | the Supabase session-pooler string from step 2 |

4. **Create Web Service**. The build log should end with `Demo data ready` and `Build successful`,
   then `Your service is live`. (Alternatively, **New → Blueprint** uses `render.yaml` and asks only
   for `DATABASE_URL`.)
5. Every merge into `main` redeploys automatically; migrations run on each build.

**4. Checks done on the live site (private window)**

- `https://ani-tandoc.onrender.com` opens over HTTPS with no Render login.
- Log in as `demo_admin`: QR Logging → type a Farmer ID → log a drop-off and a rental; log the
  Sprayer's return; Transaction Log; approve a reservation. CSS loads.
- Log in as `demo_farmer1`: My Contributions, My QR ID, make a reservation, upload a profile photo.
- `/does-not-exist/` shows the custom 404 page; a farmer opening `/proxy/scan/` gets the 403 page.

## Git workflow

`main` (stable) ← `develop` (integration) ← work branches, merged through Pull Requests.
PD2: feature/machinery-management, feature/machinery-reservation, feature/qr-proxy-logging.
PD3: `fix/iss-03-rental-race`, `hardening/error-pages-and-settings`, `test/core-feature-tests`.
PD4: `deploy/production-settings`, `deploy/sample-data`, `deploy/readme-and-srs`.
Render deploys from `main`.
