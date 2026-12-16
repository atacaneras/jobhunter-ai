# JobHunter AI

A generic, multi-user job discovery and application assistant. Users configure their own CV, skills, target roles, locations, work modes and preferences.

## Stack

- Backend: Python 3.12, FastAPI
- Frontend: React, TypeScript, Vite
- Data: PostgreSQL
- Background jobs: Celery + Redis
- Local development: Docker Compose

## Run locally

1. Copy `.env.example` to `.env`.
2. Run `docker compose up --build`.
3. Open the frontend at http://localhost:5173.
4. Open the API docs at http://localhost:8000/docs.

Stop with `docker compose down`. To also delete the local database volume, use `docker compose down -v`.

## Tests

Backend tests use a dedicated PostgreSQL database whose name ends in `_test` (created automatically if missing):

```bash
docker compose exec -T \
  -e TEST_DATABASE_URL=postgresql+psycopg://jobhunter:jobhunter_dev@db:5432/jobhunter_test \
  backend pytest -q
```

CI (`.github/workflows/ci.yml`) runs these tests, applies migrations on a fresh database with `alembic check`, and builds the frontend.

## Job sources

Enabled adapters (`backend/app/services/job_sources/`):

- **Arbeitnow** - full-sync capable; paginated API.
- **RemoteOK** - latest listings; links back to the RemoteOK posting (API terms).
- **Himalayas** - paginated listings (20 per page).
- **Jobicy** - cursor-paginated listings (20 per page).
- **We Work Remotely** - RSS feed (all categories).
- **Remotive** - remote listings (latest 100).
- **Working Nomads** - exposed jobs feed.

RemoteOK, Himalayas, Jobicy, We Work Remotely, Remotive and Working Nomads are treated as living snapshots: a full sync refreshes their latest listings but does not deactivate previously collected jobs. New adapters only need to implement `JobSource.search` and be registered in `get_sources()`; they appear in the admin panel automatically.

## Application tracking

Every job card offers **Kaydet** (saved) and **Başvurdum** (applied). Tracked jobs appear in the **Başvurularım** tab where the user can:

- change status (`saved`, `applied`, `interview`, `offer`, `rejected`, `withdrawn`)
- keep notes and a follow-up date
- see the status timeline and open the original posting

Applications store a snapshot of the job (title, company, URL, source), so the history survives job removal. The external application flow is unchanged; tracking is opt-in and manual.

API endpoints:

- `GET /api/applications` – current user's applications with events
- `POST /api/applications` – track a job (`job_id`, optional `status`/`notes`)
- `PATCH /api/applications/{id}` – update status, notes, follow-up date
- `DELETE /api/applications/{id}` – remove a tracked application

## Database migrations

Alembic lives in `backend/alembic/`. Existing databases created before Alembic must be stamped once:

```bash
docker compose exec -T backend alembic stamp head
```

Fresh databases:

```bash
docker compose exec -T backend alembic upgrade head
```

After changing a model, generate and apply a migration:

```bash
docker compose exec -T backend alembic revision --autogenerate -m "describe change"
docker compose exec -T backend alembic upgrade head
```

## Admin panel

Admin users (`users.is_admin = true`) get an **Admin** tab in the frontend. It shows, for every job source:

- Last scan attempt and last successful full scan
- Current status (success / failed / running) and the last error
- Jobs returned by the last scan, plus active/total job counts
- Consecutive failure count
- Scan history (last scans with job counts, duration and error messages)

The panel can also trigger a normal or full scan and shows the task status while it runs.

Admin API endpoints (all require an admin bearer token):

- `GET /api/admin/sources` – source status summary with recent scan events
- `GET /api/admin/sources/{source}/events?limit=50` – full scan history for a source
- `POST /api/jobs/collect?full_sync=false` – queue a collection task
- `GET /api/jobs/collect/{task_id}` – task status/result

Scan attempts are recorded in the `source_sync_events` table by the collector.

## Project principles

- Support any profession; never hard-code a single role or technology.
- Use source adapters and respect each job site's terms, APIs and access controls.
- Keep application submission approval-based by default.
- Never claim an application was submitted unless the source confirms success.
- Keep AI providers replaceable; do not bind the product to one vendor.

## Repository layout

- `backend/app/api/`: FastAPI routes (`admin.py`, `auth.py`, `jobs.py`, ...)
- `backend/app/models/`: SQLAlchemy models (`source_sync.py`, `source_sync_event.py`, ...)
- `backend/app/services/`: job collection, matching and CV analysis
- `frontend/src/App.tsx`: app shell, session handling and tab routing
- `frontend/src/components/`: `AuthScreen`, `ProfileTab`, `ResumeManager`, `CareerHistory`, `JobsTab`, `ApplicationsTab`, `AdminPanel`
- `frontend/src/types.ts`: shared frontend types and profile form helpers
- `docker-compose.yml`: local stack (db, redis, api, worker, beat, frontend)

## Prod'a cikis

`ash
cp .env.production.example .env  # DOMAIN, SECRET_KEY ve POSTGRES_PASSWORD doldur
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
` 

- Caddy otomatik HTTPS (Lets Encrypt) saglar; /api backend'e, geri kalan frontend'e gider.
- Gunluk yedek: scripts/backup.sh (cron ornegi betigin icinde).
- Sentry: SENTRY_DSN (backend) ve VITE_SENTRY_DSN (frontend) tanimliysa aktif.
- E-posta (alan adi gerekmez): `BREVO_API_KEY` (Brevo, gunde 300 ucretsiz; tek gonderici e-postani dogrulaman yeterli). Alternatif: `RESEND_API_KEY` (alan adi dogrulamasi gerekir) veya SMTP. Hicbiri yoksa dogrulama/sifre sifirlama kodlari dev-token modunda doner.
- Saglik: GET /api/health veritabani + Redis durumunu doner.
