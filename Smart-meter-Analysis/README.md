# Smart-meter Analysis (GRIDWISE)

GRIDWISE is a smart-meter analytics dashboard with a Next.js frontend, FastAPI service, SQL database, CSV reading import, and Python analytics engine. The current implementation supports consumption summaries, peak interval energy, Z-Score observations, K-Means consumer segmentation, and chronological Ridge / seasonal-naive forecasting.

Analytical anomalies are not proof of theft or tampering and require field verification. Mark synthetic CSV readings as demonstration data when importing them.

## Stack and layout

- Frontend: Next.js App Router, TypeScript, Tailwind CSS, Recharts, Lucide React
- Backend: FastAPI, Pydantic, SQLAlchemy, Alembic
- Database: PostgreSQL (SQLite supported for local development and tests)
- Analytics: Pandas, scikit-learn, NumPy

```text
frontend/       Next.js application and API client
backend/        FastAPI routes, database models, migrations and API tests
ai_engine/      preprocessing, anomaly detection, segmentation, forecasting
scripts/        database seed utility
docs/           API and database documentation
```

## Documentation

- [API documentation](docs/api_documentation.md): endpoints, authentication, and role permissions.
- [Architecture](docs/architecture.md): application components and request/data flows.
- [Database schema](docs/database_schema.md): tables, relationships, and migration history.
- [User guide](docs/user_guide.md): sign-in, data imports, role accounts, and application workflows.
- [AI engine guide](ai_engine/README.md): analytics modules and tests.
- [Dataset guide](datasets/README.md): dataset folders and CSV format.
- [Frontend guide](frontend/README.md): frontend setup, configuration, and checks.

## Local setup (Windows PowerShell)

Run the commands below from the project root unless a step says otherwise.

### 1. Configure and run the backend

```powershell
Set-Location .\backend
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set `AUTH_SECRET_KEY` in `backend\.env` to a new random value generated with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep the generated value private and do not put it in frontend configuration. Set `DATABASE_URL` to your PostgreSQL connection. For a local SQLite database instead, set it for the current terminal:

```powershell
$env:DATABASE_URL = "sqlite:///./gridwise_dev.db"
```

The AI engine is a sibling of `backend`, so add the project root to Python's import path before starting the API:

```powershell
$env:PYTHONPATH = (Resolve-Path ..).Path
```

Create/update the schema and start FastAPI:

```powershell
python -m alembic upgrade head
python -m app.cli create-admin
$env:PYTHONPATH = (Resolve-Path ..).Path
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The administrator setup command interactively prompts for a name, email, and password (password input is not echoed). Create the initial admin after applying migrations. There is no public registration. The API is documented at <http://localhost:8000/docs>; health check: <http://localhost:8000/health>. Sign in at <http://localhost:3000/login>.

### 2. Run the frontend in a second terminal

```powershell
Set-Location .\frontend
npm ci
if (-not (Test-Path .env.local)) { Copy-Item .env.local.example .env.local }
npm run dev
```

Open <http://localhost:3000>. `NEXT_PUBLIC_API_URL` in `frontend\.env.local` should point to the running backend (default `http://localhost:8000`).

### PostgreSQL with Docker

If Docker Desktop is installed, the included development database can be started with:

```powershell
docker compose up -d postgres
```

The compose credentials are development defaults; change them before using a shared or production environment.

## Demo data

`datasets/sample/demo_readings_synthetic.csv` holds 45 days of **synthetic** hourly readings for 12 meters, with known injected anomalies listed in `demo_anomaly_labels.csv`. Mark it as demonstration data when importing. To regenerate it and score the detector:

```powershell
python scripts\generate_demo_data.py
```

## Time zone

Timestamps with an offset are converted to `SITE_TIMEZONE` (default `Asia/Kolkata`) and stored as local time; timestamps without one are treated as local. Readings imported before this change with an offset are stored in UTC and should be cleared and re-imported.

## Importing readings

Open **Data management**, choose a CSV, preview validation, then import the valid rows. Required columns are `meter_id`, `timestamp`, and `energy_kwh`. Optional columns are `voltage`, `current`, `power_factor`, `feeder_id`, and `consumer_category`. Headers are case- and whitespace-normalized. Timestamps must be parseable, energy must be non-negative, and duplicate meter/timestamp readings are skipped. The default upload limit is 10 MB (`MAX_UPLOAD_SIZE_MB`).

Dashboard and analytics pages query stored readings. Analytics GET routes only return stored results; POST `/run` routes execute models and return HTTP 409 when no readings are available. GET routes never execute models implicitly.

## API overview

- `GET /api/v1/dashboard/summary`
- `GET /api/v1/meters`, `GET /api/v1/meters/{meter_id}`, `POST /api/v1/meters`
- `GET /api/v1/consumption`
- `GET /api/v1/peak-demand`
- `POST /api/v1/uploads/preview`, `POST /api/v1/uploads`, `GET /api/v1/uploads/history`
- `GET` and `POST .../run` for `/api/v1/anomalies`, `/api/v1/segmentation`, and `/api/v1/forecast`
- `GET /api/v1/recommendations` lists saved recommendations

Authentication:

- `POST /api/v1/auth/login` verifies credentials and sets HttpOnly access and CSRF cookies.
- `POST /api/v1/auth/logout` validates request origin/CSRF and clears cookies.
- `GET /api/v1/auth/me` returns the authenticated user profile.
- All API routes except health checks and login require authentication; logout requires valid origin and CSRF checks.

See [API documentation](docs/api_documentation.md) for request parameters and response behavior.

## Role-based access

The API reloads each active user's role from the database for every request. Roles and access are centralized in FastAPI dependencies:

- **ADMIN**: user and account administration, all analytics, meter management, data imports, and field assignments.
- **ANALYST**: utility analytics, model execution, meter read access, and dataset imports; no user or meter management.
- **OFFICER**: read-only utility aggregates, saved forecast results, recommendations, and anonymized anomaly/segmentation summaries; no imports or model execution.
- **CONSUMER**: personal consumption, linked meters, bills, and account-specific recommendations only.
- **FIELD_PERSON**: assigned meters, their events and inspections, and field reports only.

Admin-created consumer accounts receive a consumer profile; meters are linked by an administrator. Field users receive a profile and must be assigned meters before receiving field tasks. Consumer and field APIs scope database queries by the authenticated profile/assignment, not caller-provided identity parameters. The current schema has no complaints or area entity; complaints are not exposed, and field assignments are meter/task based.

## Testing

Run backend and AI-engine tests from the project root (the test database is isolated):

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests ai_engine\tests -q
```

Run frontend checks:

```powershell
cd frontend
npm run test
npm run lint
npm run build
```

## Known limitations

- Authentication uses short-lived signed access cookies, Argon2 hashes, origin validation, and CSRF tokens. There is no refresh-token or server-side revocation flow; a copied access token remains usable until its short expiry.
- Login rate limiting, password reset, and MFA are not implemented. The first administrator is created with the protected CLI; subsequent accounts are managed by an authenticated ADMIN.
- Production deployment must use HTTPS, a strong unique `AUTH_SECRET_KEY`, `APP_ENV=production`, and the correct `FRONTEND_ORIGINS`. For cross-site frontend/API deployment, configure `AUTH_COOKIE_SAMESITE=none` and keep Secure cookies enabled.
- Recommendation listing is database-backed, but recommendation generation is not implemented.
- The settings page is a display-only preview and has no settings API.
- Consumer billing records and personalized recommendations require administrator-supplied data; the application does not calculate bills or generate recommendations.
- Audit events are persisted for privileged account, meter, dataset, and assignment changes and field updates. No tamper-evident external audit sink is configured.
- Meter readings store kWh but not interval duration, so reliable kW demand cannot be calculated.
- PostgreSQL is the configured production database; local automated integration tests use SQLite. Validate migrations and query behavior against the target PostgreSQL deployment before production.
- Schema changes are applied through Alembic. Application startup does not create or alter tables.
