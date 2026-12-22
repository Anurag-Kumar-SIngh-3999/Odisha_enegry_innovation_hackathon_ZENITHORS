# Smart-meter Analysis database schema

SQLAlchemy models are defined in `backend/app/models/entities.py`. PostgreSQL is the configured deployment database; SQLite is supported for local development and automated tests.

## Tables

- `feeders`: unique feeder code, optional name/location, related meters.
- `meters`: unique meter ID, optional feeder/category/location, status and installation metadata.
- `consumer_profiles`: one-to-one profile for a consumer account. `meters.consumer_id` links existing meters to the current consumer; `consumer_meter_assignments` retains effective ownership periods so reassigned meters' historical readings do not cross account boundaries.
- `consumer_bills`: consumer-owned billing periods, amounts, due dates, and status.
- `field_staff_profiles`: one-to-one profile for a field-person account.
- `field_meter_assignments`: many-to-many field-person/meter assignments with the assigning administrator.
- `inspection_tasks`: a task assigned to a field profile and an already assigned meter.
- `meter_events`: operational events associated with a meter.
- `power_failure_reports` and `field_activity_reports`: field-submitted operational reports, scoped to the submitting profile.
- `audit_logs`: administrator and field activity event records. No passwords or token material are stored in the audit details.
- `meter_readings`: meter ID, timestamp, kWh energy, optional electrical measurements, feeder/category labels, and a synthetic-demo flag. A meter/timestamp composite index supports reading queries.
- `anomaly_results`: meter/time, anomaly category, severity, Z-Score, observed/expected energy, explanation and review status.
- `consumer_segments`: meter, cluster, human-readable segment label, profile summary and persisted feature aggregates.
- `forecast_results`: optional meter, horizon, actual/predicted kWh/time, future-point flag and evaluation metrics.
- `recommendations`: saved recommendation text, priority, evidence, next action, status and creation time; optional consumer link supports personal recommendations.
- `dataset_imports`: filename, source row count, imported/invalid counts, status and creation time.
- `users`: unique email, full name, Argon2 password hash, `ADMIN`/`ANALYST`/`OFFICER`/`CONSUMER`/`FIELD_PERSON` role, active status, and creation/update timestamps.

## Migrations and startup

The initial Alembic revision is `cd9498e48bda`; revision `20261220_users` adds the users table and email index; revision `20270110_expand_rbac` widens the role column/constraint and adds scoped consumer/field records. The migration is additive and preserves existing role assignments, users, meters, and readings. It refuses to downgrade while CONSUMER or FIELD_PERSON accounts exist. From the backend directory, set `AUTH_SECRET_KEY` in `.env`, then run:

```powershell
python -m alembic upgrade head
```

The application does not call `create_all()` at startup. Existing migration records and tables are retained; all schema changes use Alembic. The initial legacy revision now explicitly defines its original tables so fresh installs do not accidentally create future-version tables before their additive migrations.

Readings do not currently record interval duration. kWh can be summed and compared, but cannot be reliably converted to kW demand without that duration.
