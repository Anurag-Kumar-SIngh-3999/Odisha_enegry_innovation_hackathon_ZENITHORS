# Smart-meter Analysis API documentation

Interactive OpenAPI documentation is available at `/docs` and ReDoc at `/redoc` while the API is running. Unless noted otherwise, routes use the `/api/v1` prefix.

## Authentication and CSRF

- `POST /api/v1/auth/login` accepts `{ "email": "...", "password": "..." }`, sets an HttpOnly access cookie and a readable CSRF cookie, and returns only the public user profile.
- `POST /api/v1/auth/logout` requires the matching `gridwise_csrf` cookie and `X-CSRF-Token` header, plus an allowed `Origin`; it clears both cookies.
- `GET /api/v1/auth/me` returns the current active user.

All API routes except health checks, login, and logout require an authenticated cookie. Logout still requires a matching CSRF cookie/header and allowed `Origin`. State-changing protected requests require an allowed `Origin` and matching CSRF cookie/header. Authentication failures return HTTP 401; rejected origins or CSRF tokens return HTTP 403. Access tokens use HS256 and expire after 15 minutes by default. The signing secret stays server-side.

## Roles

The backend reads role and active status from the user row on every request; JWT role claims are not authoritative. An authenticated request without a required permission receives HTTP 403.

- `ADMIN`: all platform permissions, user/account management, meter management, dataset imports, model execution, consumer account linking, and field assignments.
- `ANALYST`: utility analytics and meter reads, dataset imports, and analytics execution; no user management or meter writes.
- `OFFICER`: read-only utility aggregates, saved forecasts, recommendations, and aggregate anomaly/segmentation summaries. Officer routes do not return consumer names, bills, or meter-level consumption details.
- `CONSUMER`: own account endpoints only. Meter readings, bills, and recommendations are filtered in SQL using the authenticated user's consumer profile. Consumer IDs supplied as query parameters are not used.
- `FIELD_PERSON`: assigned meters, meter events, inspection tasks, and operational reports. Queries are scoped by the authenticated field profile's meter/task assignments; an unassigned resource returns 404.

The initial administrator is created with `python -m app.cli create-admin`. Public registration is disabled. Admin-created CONSUMER and FIELD_PERSON accounts receive their profile automatically; an administrator must link meters and assign field tasks.

## Health

- `GET /health`
- `GET /api/v1/health`

## Dashboard and meters

- `GET /api/v1/dashboard/summary` returns utility-level database aggregates (ADMIN, ANALYST, OFFICER).
- `GET /api/v1/meters` lists meters with pagination (ADMIN, ANALYST).
- `GET /api/v1/meters/{meter_id}` retrieves a meter (ADMIN, ANALYST).
- `POST /api/v1/meters` creates a meter (ADMIN).
- `PATCH /api/v1/meters/{meter_id}` updates meter metadata or status (ADMIN).
- `GET /api/v1/users` and `GET /api/v1/users/{user_id}` list/read accounts (ADMIN).
- `GET /api/v1/users/{user_id}/meters` and `/bills` read linked resources (ADMIN).
- `POST /api/v1/users` creates an account; `PATCH /api/v1/users/{user_id}` changes role, status, or profile fields (ADMIN).
- `POST /api/v1/users/{user_id}/meters` and `DELETE /api/v1/users/{user_id}/meters/{meter_id}` link/unlink a consumer meter (ADMIN).
- `POST /api/v1/users/{user_id}/field-assignments` and corresponding `DELETE` assign/unassign field meters (ADMIN).
- `POST /api/v1/users/{user_id}/bills` creates a consumer bill record (ADMIN).
- `GET /api/v1/audit-logs` reads the administrator/field audit trail (ADMIN).

## Consumption and peak energy

- `GET /api/v1/consumption` supports `meter_id`, `category`, `date_from`, `date_to`, `page`, and `page_size` (ADMIN, ANALYST, OFFICER). OFFICER responses contain aggregates only; meter-level filtering is forbidden.
- `GET /api/v1/peak-demand` reports peak synchronized interval energy and hourly/feeder totals (ADMIN, ANALYST, OFFICER).
- `GET /api/v1/consumer/dashboard`, `/consumption`, `/meters`, `/bills`, and `/recommendations` expose only the authenticated consumer's linked data.

Energy fields are in kWh. Since readings do not include interval duration, these endpoints do not report kW demand.

## CSV uploads

- `POST /api/v1/uploads/preview` accepts multipart field `file` and returns validation totals, up to 100 row issues, and up to 10 preview rows (ADMIN, ANALYST).
- `POST /api/v1/uploads` accepts multipart `file` and optional boolean `is_synthetic_demo`; valid readings are persisted (ADMIN, ANALYST).
- `GET /api/v1/uploads/history` returns import summaries (ADMIN, ANALYST).

Required CSV columns: `meter_id`, `timestamp`, `energy_kwh`. Optional: `voltage`, `current`, `power_factor`, `feeder_id`, `consumer_category`. Headers are trimmed and lowercased. Invalid readings and duplicates are not imported. A repeated import containing only readings already stored returns HTTP 409. Upload size is limited by `MAX_UPLOAD_SIZE_MB` (10 MB by default).

## AI/ML analytics

- `GET /api/v1/anomalies?threshold=3.5&limit=100` reads saved detail (ADMIN, ANALYST); `GET /api/v1/anomalies/summary` returns utility aggregates (ADMIN, ANALYST, OFFICER). `POST /api/v1/anomalies/run` executes detection (ADMIN, ANALYST).
- `GET /api/v1/segmentation` reads saved meter-level detail (ADMIN, ANALYST); `GET /api/v1/segmentation/summary` returns group averages (ADMIN, ANALYST, OFFICER). `POST /api/v1/segmentation/run` executes segmentation (ADMIN, ANALYST).
- `GET /api/v1/forecast?horizon=7` reads saved forecasts (ADMIN, ANALYST, OFFICER); `POST /api/v1/forecast/run` executes forecasting (ADMIN, ANALYST).

GET routes never execute models. POST run routes calculate from imported readings and save results. Empty input returns HTTP 409 with an instruction to import readings; invalid or insufficient input may return HTTP 422.

## Recommendations

- `GET /api/v1/recommendations` lists global stored recommendations (ADMIN, ANALYST, OFFICER).
- `GET /api/v1/field/meters`, `/meters/{meter_id}`, and `/meters/{meter_id}/events` return assigned field resources only.
- `GET /api/v1/field/tasks` and `PATCH /api/v1/field/tasks/{task_id}` read/update the authenticated field person's assigned inspections; admin task assignment uses `POST /api/v1/field/tasks`.
- `GET`/`POST /api/v1/field/power-failures` and `GET`/`POST /api/v1/field/activity-reports` are scoped to the field user's own work.

Personal complaints are not available because no complaint module exists. Field area assignments are not modeled; assignments currently use meters and tasks.

## Errors and CORS

Errors use FastAPI's standard JSON `detail` response. Configure `FRONTEND_ORIGINS` in the backend environment for the frontend origin; the default is `http://localhost:3000`.
