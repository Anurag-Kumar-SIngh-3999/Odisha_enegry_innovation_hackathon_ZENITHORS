# Smart-meter Analysis architecture

The Next.js App Router frontend calls FastAPI through typed service modules. FastAPI uses SQLAlchemy for persistence and Alembic for schema migrations. Analytics services read stored meter readings and call the sibling `ai_engine` Python package.

```text
Browser -> Next.js role-aware pages and navigation
Login -> FastAPI credential verification -> Argon2 check -> short-lived JWT cookie + CSRF cookie
Next.js typed services -> credentialed FastAPI requests -> auth/permission dependencies -> SQL database
CSV upload -> size/type checks -> Pandas validation -> meter/readings/import-history tables
Stored readings -> analytics service -> AI engine -> persisted anomaly/segment/forecast results
```

## Authentication and authorization

- Login, logout, and current-user verification are served by `/api/v1/auth`.
- Access JWTs are short-lived and stored in HttpOnly cookies. Passwords are hashed with Argon2; JWT signing secrets remain backend-only.
- Mutating requests require an allowed `Origin` and a matching CSRF cookie/header. CORS allows configured frontend origins with credentials.
- The backend reads the active user and role from the database for each request; JWT role claims are not authoritative.
- The five roles are `ADMIN`, `ANALYST`, `OFFICER`, `CONSUMER`, and `FIELD_PERSON`. Centralized permission dependencies protect API operations.
- Consumer records are queried using the authenticated user's consumer profile. Field resources are queried using the field profile's explicit meter/task assignments. Frontend route guards and navigation complement, but do not replace, backend authorization.

## Data and analytics

- `backend/app/api/v1/` contains the versioned API routers; `backend/app/services/` contains database-backed application services.
- `backend/app/models/` defines SQLAlchemy models. Alembic revisions live in `backend/migrations/versions/`; startup does not call `create_all()` or modify schemas.
- CSV readings are validated before import. The uploaded file itself is not retained by the current upload endpoint; reading rows and import summaries are saved to the configured database.
- Anomaly detection, segmentation, and forecasting run only through explicit authorized `/run` endpoints. GET endpoints return stored results; they do not execute models implicitly.
- Recommendation records can be read from the database; recommendation generation is not implemented.

## Configuration and operation

PostgreSQL is the intended deployment database. SQLite is supported for local development and automated tests. The backend reads configuration from environment variables and `backend/.env`; frontend API configuration is in `frontend/.env.local`. See the [root setup guide](../README.md), [API reference](api_documentation.md), and [database schema](database_schema.md).

Automated backend and AI-engine tests use isolated SQLite databases. Validate migrations and database-specific behavior against PostgreSQL before production deployment.
