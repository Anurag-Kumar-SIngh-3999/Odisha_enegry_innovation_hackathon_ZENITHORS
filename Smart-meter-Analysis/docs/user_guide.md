# Smart-meter Analysis user guide

## Start the application locally

Follow the Windows PowerShell setup in the [root README](../README.md). In summary:

1. Configure `backend/.env` with a private `AUTH_SECRET_KEY` and the intended `DATABASE_URL`.
2. From `backend`, apply schema migrations with `.\.venv\Scripts\python.exe -m alembic upgrade head`.
3. Create the first administrator with `.\.venv\Scripts\python.exe -m app.cli create-admin` if the database has no admin account. The command prompts for credentials; public registration is disabled.
4. Start FastAPI from `backend`. Set `$env:PYTHONPATH = (Resolve-Path ..).Path` first so Python can import the sibling `ai_engine` package.
5. In a second terminal, start Next.js from `frontend` with `npm run dev`. Configure `NEXT_PUBLIC_API_URL` in `frontend/.env.local` if the API is not at `http://localhost:8000`.

Check `http://localhost:8000/health`, then open `http://localhost:3000/login`.

## Roles and accounts

Only an authenticated ADMIN can create accounts or change roles/status. Open **User management** to create an account with one of the five roles:

- **ADMIN** manages accounts, meters, imports, assignments, analytics, and administrative pages.
- **ANALYST** views utility analytics, imports CSV datasets, and runs authorized analytics.
- **OFFICER** views utility dashboards and aggregate reports; cannot import data or run models.
- **CONSUMER** sees their own linked consumption, meters, bills, and personal recommendations only.
- **FIELD_PERSON** sees assigned operational meters, events, inspection tasks, and field reports only.

After creating a CONSUMER account, an administrator must link the correct existing meter(s). For FIELD_PERSON accounts, assign meters and then inspection tasks. Do not reuse real credentials for demo accounts. Use a separate private/incognito browser profile to test another user's login.

## Import readings

ADMIN and ANALYST users can open **Data management** and select a CSV file.

1. Select the synthetic-demo checkbox only for generated/test data.
2. Click **Preview & validate** and review invalid/duplicate row messages.
3. Click **Import valid rows**. Import history displays saved import summaries.

Required headers are `meter_id`, `timestamp`, and `energy_kwh`. Optional headers are `voltage`, `current`, `power_factor`, `feeder_id`, and `consumer_category`. Headers are trimmed and case-normalized. Timestamps must parse, energy must be non-negative, and duplicate meter/timestamp readings are skipped. The default upload size limit is 10 MB. The uploaded CSV file itself is not saved by the API.

## Review analytics

- **Dashboard** summarizes stored meters and readings for ADMIN, ANALYST, and OFFICER.
- **Consumption** supports utility filters for authorized staff; consumers see only readings associated with their own meter assignments.
- **Peak demand** reports energy in kWh. Interval duration is required before kW demand can be calculated.
- **Anomalies**, **segmentation**, and **forecasting** use imported readings. ADMIN and ANALYST can run the models; authorized roles can view results or aggregate reports. Anomalies are statistical observations, not proof of wrongdoing.
- **Recommendations** displays saved recommendations. Generation is not implemented; consumer recommendations are filtered to the signed-in consumer.
- **Field operations** pages expose assigned work to FIELD_PERSON users. The backend also enforces assignment scope for direct API requests.
- **Settings** is a read-only preview.

When no readings are stored, model-run endpoints report that readings must be imported first. A backend connection failure is shown as an error rather than replaced with demo data. For endpoint-level details and role restrictions, see the [API documentation](api_documentation.md).
