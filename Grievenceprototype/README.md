# Odisha Energy Grievance Intelligence

A readable, modular prototype for registering and tracking electricity complaints. The web app is responsive and installable on mobile; it uses the same Django Ninja API as the desktop portal. PostgreSQL is the intended database. The default local configuration uses SQLite so the first run is simple.

> **Prototype notice:** This is a hackathon starting point, not an official Odisha government service. Office suggestions and historical timing are advisory; officers must confirm routing. Review response-time policies with the relevant DISCOM before production use.

## What is included

- Complaint intake with location, contact details, preferred category, and optional photo/document upload.
- Complaint tracking by signed-in consumer and an auditable event timeline.
- Role-aware consumer, officer, and administrator access. Officers can assign complaints and update their status.
- A dashboard with resolved-complaint counts, trends, response time, and deadline-risk indicators. It uses persisted complaint records, not fabricated demo statistics.
- Dataset-informed office-type suggestions, historical resolution-time medians, response targets where the reference rule and area match, and overdue-first office queues.
- A conservative outage-cluster hint for similar open outage reports in the same locality within 24 hours. Cases are never merged automatically.
- Officer assessment overrides for category, urgency, and safety-critical status; changes are recorded with their prior and updated values.
- A replaceable NLP provider interface, with confidence, model version, safety flags, routing, and resolution-time outputs.
- A mobile-friendly Progressive Web App (PWA) installable from a supported browser.
- PostgreSQL configuration through environment variables and a Docker Compose database service.

## Project layout

```text
backend/
  config/                 Django settings, root URLs, ASGI and WSGI
  apps/complaints/
    api.py                Django Ninja routes and authorization checks
    models.py             Complaint, attachment and append-only event records
    schemas.py            Validated API request/response shapes
    services/nlp.py       TF-IDF/logistic intent classifier and provider contract
    services/dataset_intelligence.py
                          Private historical office/time profile lookup
    management/commands/build_dataset_intelligence.py
                          Build and validate the profile from Statement 6
    tests/                API, access-control and audit tests
  manage.py
  requirements-dataset.txt
                          Optional Parquet tooling for profile generation
  requirements.txt
frontend/
  public/                 PWA manifest, service worker and app icon
  src/
    api.js                API client and token storage
    App.jsx               Portal, dashboard, intake, tracking and officer views
    main.jsx              React entry point
    styles.css            Light theme and responsive layout
docker-compose.yml        Local PostgreSQL service
.env.example              Development environment variables
```

## Run locally

See the step-by-step Windows instructions in [README-RUNNING.md](./README-RUNNING.md), including first-time setup, starting both servers, opening the app on your laptop, connecting a phone over the same Wi-Fi, and the optional PostgreSQL setup. For an explanation of the complete request, NLP, officer, database, and dashboard flow, read [README-HOW-IT-WORKS.md](./README-HOW-IT-WORKS.md).

## Main API routes

| Method | Route | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | Public | Create a consumer account |
| POST | `/api/auth/token` | Public | Obtain a JWT access token |
| GET | `/api/auth/me` | Signed in | Read current account and role |
| GET | `/api/analytics/summary` | Public, aggregated | Home-page metrics and monthly series |
| POST | `/api/complaints` | Consumer | Create a complaint |
| GET | `/api/complaints` | Signed in | List own cases, or all cases for officers |
| GET | `/api/complaints/offices` | Officer/admin | List offices for the queue filter |
| GET | `/api/complaints/{id}` | Owner/officer | View a case and event history |
| POST | `/api/complaints/{id}/attachments` | Owner/officer | Upload an image or PDF (10 MB max) |
| POST | `/api/complaints/{id}/status` | Officer/admin | Record a status update and audit event |
| POST | `/api/complaints/{id}/assign` | Officer/admin | Assign a responsible office and audit event |
| POST | `/api/complaints/{id}/override` | Officer/admin | Record a corrected category, urgency, or safety assessment |

Send authenticated requests with `Authorization: Bearer <access-token>`. Access tokens expire; request a fresh token by signing in again. This prototype does not yet include refresh tokens, password-reset email, SMS OTP, or a full production identity-verification flow.

## AI / NLP integration handoff

The AI team should implement the `NLPProvider` interface in `backend/apps/complaints/services/nlp.py` and configure `NLP_PROVIDER` as the dotted Python path to its provider class. The provider receives normalized complaint text and location/category context, and returns a `ClassificationResult` containing:

- category and subcategory;
- confidence (0–1) and model version;
- safety-critical indicator and urgency;
- suggested responsible office;
- optional predicted resolution time in hours.

The default provider uses a small TF-IDF/KNN model built from example complaint phrases in `backend/apps/complaints/services/nlp.py`. It predicts category and subcategory, flags recognized electrical hazards for critical review, and keeps officer review enabled. Its score is uncalibrated; unmatched text remains unclassified.

The separate dataset profile uses completed Statement 6 train and validation records for historical resolution medians, common resolving-office types, area/segment lookup, and response-rule references. Cancelled and in-progress records are excluded. The complaint text classifier itself is not trained on this archive: it contains no complaint descriptions. The profile builder evaluates train-only estimates on completed validation records, then writes aggregate profile statistics from completed train and validation records. It does not read the held-out test targets. Office labels in the data are broad groups, not named local offices; locality-specific suggestions are only made for exact section-name matches. The app never auto-assigns a complaint.

On the completed records in the supplied validation split, the train-only historical-median estimate had a 105.84-hour MAE and an 18.73-hour median absolute error across 90,969 timed records; long-tail delays make the mean error large. The historical office-type match was 100% across 90,980 routed records by repeated subtype, reflecting the dataset's consistent subtype-to-office labels—not proof of real-world routing accuracy. Displayed resolution times are historical medians, not promises. Voltage rules (15 days if no network expansion, or 120/180 days depending on voltage level), burnt-meter replacement rules (30 working days or 15 days depending on cause/payment), and major-breakdown targets (24/48 hours) depend on details the intake form does not capture, so the app does not automatically apply them. The configured response window is used instead unless a supported issue and section match an unambiguous rule.

Officer queues can be filtered by assigned or suggested office. Within an office, the API ranks safety-critical cases first, then overdue cases, high-priority cases, and cases nearing their response target. The configured response deadline is used where the dataset rule and area segment match; otherwise `GRIEVANCE_RESPONSE_HOURS` is the fallback.

The archive and generated profile are excluded by `.gitignore` because Statement 6 is restricted to the hackathon. Generate the private profile by following [README-RUNNING.md](./README-RUNNING.md); do not publish the archive or generated profile. Keep consumer identifiers and contact data out of model payloads.

## Data and privacy notes

- Complaint records and their event history are stored in the database. Events capture submissions, routing, status changes, officer notes, and model decisions; event records cannot be added or deleted through Django Admin. Avoid placing unnecessary personal information in event notes.
- Attachments are stored in `MEDIA_ROOT` in development. Production should use private object storage, malware scanning, access-controlled downloads, retention rules, backups, and encryption.
- Configure a unique, secret `DJANGO_SECRET_KEY`, `JWT_SECRET`, secure HTTPS, allowed hosts, CORS origins, database credentials, and debug mode before deployment. Never commit `.env`.
- The public dashboard returns aggregate counts only. No consumer names, addresses, or complaint text are exposed there.
- Configure the applicable official SLA and retention policy with the responsible utility; the sample response window is configurable and is not a legal commitment.

## Reference patterns

The interaction flow takes inspiration from public information on India's official grievance services: [CPGRAMS](https://pgportal.gov.in/) describes registration, unique-ID tracking, role-based handling and appeal/feedback; the [National Consumer Helpline](https://consumerhelpline.gov.in/) describes registration, tracking, document upload, and web/mobile channels. These are references for general service patterns, not integrations or endorsements.

## Validation

Backend tests:

```powershell
cd backend
python manage.py test
```

Frontend production build:

```powershell
cd frontend
npm run build
```
