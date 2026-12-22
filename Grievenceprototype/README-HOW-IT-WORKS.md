# How Urja Sathi works: end-to-end

This guide explains what happens inside the prototype, from opening the website to resolving a complaint. For exact Windows commands to start the servers, see [README-RUNNING.md](./README-RUNNING.md). For the main feature list and setup overview, see [README.md](./README.md).

## 1. The parts of the system

```text
Consumer or officer's browser / phone
             |
             | React website calls JSON endpoints
             v
       Django Ninja API
       |       |       |
       |       |       +---- TF-IDF/logistic intent classifier
       |       |       +---- private Statement 6 historical profile
       |       |
       |       +------------ Local attachment storage (development)
       |
       +-------------------- PostgreSQL or SQLite database
                                  |
                                  +-- users and role groups
                                  +-- complaints
                                  +-- attachments' metadata
                                  +-- complaint event history
```

- **React** displays the portal and gathers form input. Its source is under `frontend/src/`.
- **Django** provides the application settings, account support, database models, and administration site under `backend/`.
- **Django Ninja** exposes the typed HTTP API under `backend/apps/complaints/api.py`. Its interactive API documentation is available at `/api/docs` while the backend is running.
- **PostgreSQL** is the intended shared database. If `DATABASE_URL` is not set, local development uses SQLite.
- **Complaint intelligence** combines a small text classifier with an aggregate profile built from Statement 6's labeled train/validation records. The text classifier and the structured-data profile are separate components.
- **The mobile experience** is the same responsive website in a phone browser. The PWA shell is defined by the manifest and service worker in `frontend/public/`; the app requires HTTPS to be installed from a public site. It does not queue complaint submissions for offline use.

## 2. A consumer account and sign-in

1. The user chooses **Create an account** in `frontend/src/components/AuthDialog.jsx`.
2. The browser sends the username, email, password, and name to `POST /api/auth/register`.
3. Django validates the input, hashes the password using Django's password handling, creates the user, and puts the account in the `consumer` group.
4. The frontend immediately signs the user in by calling `POST /api/auth/token`.
5. The API returns a signed JWT access token. The frontend saves it in browser `localStorage` and sends it as `Authorization: Bearer ...` on later API requests.
6. `GET /api/auth/me` returns the signed-in user's name and role. An access token expires after 60 minutes by default; this prototype does not implement refresh tokens or password-reset email.

The shared authorization rules are in `backend/apps/complaints/auth.py`. A registered account is a consumer; a user in the `officer` group is an officer; Django staff/superusers are treated as administrators.

## 3. Filing a complaint

The consumer fills in the form in `frontend/src/components/ComplaintForm.jsx`. Required information includes the complaint title and description, a consumer-selected category, name, contact phone, district, locality, full address, and six-digit PIN code. A JPG, PNG, WebP image, or PDF up to 10 MB can be attached. The optional **Use my current location** button requests browser location permission and uses OpenStreetMap Nominatim reverse geocoding to prefill available address fields. The user can review and edit these fields; location lookup failure falls back to manual entry.

The flow is:

1. The frontend performs basic required-field and file checks.
2. `frontend/src/api.js` sends the JSON fields to `POST /api/complaints` with the JWT.
3. Django Ninja validates the submitted values again. The API also checks the phone-number shape, PIN-code shape, category, and that the caller is signed in.
4. The NLP classifier receives only the combined title and description. It does **not** receive the consumer-selected category, location, name, phone number, or full street address.
5. The text classifier predicts an intent and confidence. Separately, the Statement 6 profile receives the predicted intent and locality, then adds a historical resolving-office group, median completion time, and an applicable response target when supported. These remain advisory and do not assign or resolve a case.
6. Django saves the complaint with a generated `OD-...` tracking ID, the consumer's chosen category, initial status `received`, the applicable response target, and the intelligence outputs.
7. Django writes event records for registration and the model/data-assisted decision.
8. If the selected category is `outage`, Django looks for an earlier outage report in the same district and locality from the last 24 hours. If it finds one, it flags a possible relationship for officer review. It does not merge or delete complaints. This prototype's time-and-place heuristic does not determine whether an outage is actually shared.
9. If the consumer selected a file, the frontend makes a separate request to `POST /api/complaints/{id}/attachments`. Django checks the user owns the complaint (or is an officer), the 10 MB size limit, and the extension/content-type combination. Development stores the file in `MEDIA_ROOT` and saves its metadata in the database.
10. The frontend loads the saved complaint and event history, shows its tracking ID, and adds it to the consumer's complaint list.

Location permission is requested only after the user presses the location button. The browser sends the coordinates to the public OpenStreetMap Nominatim service for reverse geocoding; the app does not send them to its backend or save them with the complaint. Address coverage and accuracy depend on OpenStreetMap data, so users should check the suggested fields. Nominatim use is subject to its [usage policy](https://operations.osmfoundation.org/policies/nominatim/) and OpenStreetMap attribution requirements; production deployments with regular or higher lookup volume should use a geocoding service appropriate to that scale.

The request/response field definitions live in `backend/apps/complaints/schemas.py`; the database records are in `backend/apps/complaints/models.py`.

## 4. Where the NLP model fits

The text-classification contract lives in `backend/apps/complaints/services/nlp.py`:

```python
class NLPProvider(Protocol):
    def classify(self, text: str) -> ClassificationResult:
        ...
```

The default provider loads `backend/apps/complaints/data/nlp_training_samples.csv` and fits a TF-IDF word/character feature pipeline with logistic regression once per backend worker. It predicts one of eight intents: supply outage, equipment failure, power quality, metering issue, billing dispute, new connection, theft assessment, or safety hazard. Domain detection is a keyword heuristic because the sample file contains no labeled out-of-domain examples.

The classifier returns the intent, confidence, domain, and—below the 0.60 confidence threshold—a targeted clarification prompt. Its probability scores are not calibrated, and 38 labeled examples are too few to establish production accuracy. Officer review is always required, low-confidence predictions remain advisory, and predicted fields never overwrite the consumer's selected category. Configure the provider import path with `NLP_PROVIDER` in the environment.

The NLP module is decoupled from `backend/apps/complaints/services/dataset_intelligence.py`. When an electrical intent is predicted, the API can ask the Statement 6 profile for historical office/time and response-target data; this remains a suggestion even when the intent is low-confidence, and the complaint still requires officer review. Statement 6 contains structured metadata rather than complaint text, so it is not used to train the text classifier. Intents without a supported Statement 6 category receive no historical recommendation.

The Statement 6 profile builder reads `train/`, `val/`, and `reference/response_time_rules` only. It excludes cancelled and in-progress records, reports a train-only validation score on completed records, then builds aggregate subtype/office/duration and section/segment lookups from completed train and validation records. It does not read the held-out test targets or copy complaint rows/IDs to the profile. Install the optional `backend/requirements-dataset.txt` dependencies and run `python manage.py build_dataset_intelligence` from `backend/`; see [README-RUNNING.md](./README-RUNNING.md). The raw data and generated profile are git-ignored and must remain private under the challenge terms.

The dataset's `office_that_resolved_it` values identify broad groups (Section Office, Billing Group, Meter Management Group), not every named local office. The app suggests the historical group for a predicted subtype; it appends a local section name only on an exact locality-to-section match. Historical resolution time is a subtype median, not a personalized forecast or service promise. Across 90,969 timed completed validation records, the train-only median had 105.84 hours MAE and 18.73 hours median absolute error; long delays create a heavy tail. The subtype-to-office match was 100% across 90,980 routed validation records because each recorded subtype had a consistent historical office group. Neither metric guarantees future performance.

Response deadlines use the reference rule when it can be matched safely: billing's 30-day rule, and fuse-off, line-breakdown, or transformer-failure targets only when locality matches a known urban/rural section and classifier confidence is at least 0.60. Below that confidence, the historical office/time suggestion may still be shown for officer review, but the configured `GRIEVANCE_RESPONSE_HOURS` window is used instead. The office view shows the applicable basis and segment-specific hours. Voltage rules (15 days if no network expansion, or 120/180 days depending on voltage level), burnt-meter replacement rules (30 working days or 15 days depending on cause/payment), and major-breakdown targets (24/48 hours) depend on details the intake form does not capture; those rules are retained as conditional notes, not automatically applied deadlines.

## 5. Complaint tracking and history

The consumer's **My complaints** list calls `GET /api/complaints`; it is filtered to complaints owned by that account. Opening a complaint calls `GET /api/complaints/{id}` to load its full event history. An officer or administrator can list and inspect all complaints.

The history is represented by `ComplaintEvent`. It records the actor (when there is one), event type, old and new values, note, optional structured metadata, and timestamp. Events are written for complaint registration, NLP decisions, attachments, assignment, status changes, officer assessment overrides, and possible outage matches.

The event records are read-only and cannot be added or deleted through the Django Admin interface. This is an application-level safeguard, not a guarantee against someone with direct database access changing records. Protect the database and backups in a real deployment.

## 6. Officer review and resolution

Officers sign in through the same account flow. Django checks the user's group/role on every protected API request; hiding a page in the React app is not the security boundary.

The **Officer desk** in `frontend/src/components/StaffDesk.jsx` calls the following endpoints:

- `GET /api/complaints?office=...` filters assigned cases for that office and unassigned cases suggested for it; the server sorts safety-critical, overdue, high-priority, and due-soon work ahead of standard and closed cases.
- `GET /api/complaints/offices` supplies the office filter.
- `POST /api/complaints/{id}/override` records officer corrections to category, urgency, and safety-critical status.
- `POST /api/complaints/{id}/assign` records a responsible office. Assigning a newly received or under-review complaint also moves it to `assigned`.
- `POST /api/complaints/{id}/status` records a status change and officer note.

Valid status changes are checked in `backend/apps/complaints/api.py`. The normal path is:

```text
received -> under_review -> assigned -> in_progress -> resolved -> closed
```

The API allows selected shortcuts and allows a resolved or closed complaint to be reopened. Invalid transitions are rejected rather than silently accepted. Resolving a complaint records its resolution time; reopening clears it.

Consumers can see the assigned office, status, response target, attachments' filenames, and event timeline. A complaint owner cannot view another consumer's complaint; the API responds as not found for that request.

## 7. How dashboard numbers are produced

`GET /api/analytics/summary` calculates the home-page figures from saved complaint records. The dashboard component `frontend/src/components/Dashboard.jsx` renders them:

- **Complaints received:** all complaint records.
- **Resolved:** complaints whose status is `resolved` or `closed`.
- **Open cases:** complaints not in either terminal status.
- **Resolution rate:** resolved/closed divided by all complaints.
- **Need attention:** open complaints due now or within the next 24 hours. Already overdue complaints are included.
- **Average resolution:** elapsed time between complaint creation and its recorded resolution for resolved/closed complaints with a resolution timestamp.
- **Complaint themes:** counts grouped by the current category.
- **Possible outage clusters:** count of distinct cluster keys created by the prototype's same-district/locality and 24-hour outage heuristic.
- **Service activity chart:** submissions and resolutions by month for the current month and the five preceding months.

These are live aggregates, not sample charts. With an empty database, the dashboard shows zero counts and an empty-state message. The public summary contains aggregate metrics, not names, addresses, contact details, or complaint descriptions.

`GRIEVANCE_RESPONSE_HOURS` sets the fallback response target and defaults to 72 hours. Matched reference rules can set a more specific target. These values are challenge data, not a guaranteed official DISCOM service commitment; confirm SLA and escalation policy with the responsible utility.

## 8. Database records at a glance

| Record | Purpose |
|---|---|
| Django user and group tables | Login accounts and consumer/officer/administrator roles |
| `Complaint` | Consumer, issue, location, category, current status, text-model outputs, dataset-based office/time suggestions, response target, and resolution timestamps |
| `ComplaintAttachment` | File storage path, original filename, content type, uploader, and upload time |
| `ComplaintEvent` | Time-ordered account of important complaint and officer actions |

Database tables are created or updated through Django migrations. Do not edit the database schema by hand; change the model, create a migration with `python manage.py makemigrations`, and apply it with `python manage.py migrate`.

## 9. Main code map

| File | Responsibility |
|---|---|
| `frontend/src/App.jsx` | Main screen, navigation, login state, API refresh, and selected complaint |
| `frontend/src/api.js` | API URL, JWT header, response/error handling, and endpoint helpers |
| `frontend/src/components/AuthDialog.jsx` | Consumer registration and sign-in form |
| `frontend/src/components/ComplaintForm.jsx` | Consumer complaint and attachment form |
| `frontend/src/components/ComplaintDetail.jsx` | Tracking details, attachment names, and event timeline |
| `frontend/src/components/StaffDesk.jsx` | Officer queue, assessment overrides, assignment, and status updates |
| `frontend/src/components/Dashboard.jsx` | Aggregate cards, category breakdown, activity chart, recent cases |
| `backend/config/settings.py` | Database URL, authentication settings, CORS, uploads, and response-target configuration |
| `backend/config/urls.py` | Connects Django Admin and the Ninja API |
| `backend/apps/complaints/api.py` | API routes, validation, access checks, status rules, and analytics |
| `backend/apps/complaints/auth.py` | JWT token handling and role lookup |
| `backend/apps/complaints/models.py` | Complaint, attachment, and history database models |
| `backend/apps/complaints/schemas.py` | API request and response shapes |
| `backend/apps/complaints/services/nlp.py` | AI-team provider contract and safe manual-review fallback |
| `backend/apps/complaints/services/dataset_intelligence.py` | Private historical office, resolution-time, and response-rule lookup |
| `backend/apps/complaints/management/commands/build_dataset_intelligence.py` | Train/validation profile generation and validation metrics |
| `backend/apps/complaints/admin.py` | Django Admin views for complaint records |

## 10. Current prototype boundaries

- The text classifier is a small prototype trained on 38 labeled English, Hinglish, and Odia-English examples because Statement 6 has no complaint text. Its confidence is uncalibrated, its out-of-domain check is heuristic, and every new complaint remains subject to officer review. Dataset-based office/time suggestions remain historical and advisory.
- Outage matching is a basic hint and must not be treated as proof of a shared incident.
- There is no automatic office dispatch, auto-resolution, SMS/email alert, appeal/feedback process, or offline complaint queue.
- Attachments are stored on local disk in development. Production needs private object storage, malware scanning, retention controls, backups, and authorized file download/preview handling.
- JWTs are kept in browser `localStorage`; review the authentication and token-storage design before production deployment.
- The project is a hackathon prototype, not an official Odisha government or DISCOM service.
