# Urja Sathi: launch guide for Windows

Follow these steps to run the project on your laptop and open it on a phone connected to the same Wi-Fi network. The phone uses the same responsive website, backend, and database; this is not a separate native mobile app.

## What you need

- Windows 10 or 11.
- Python 3.11 or newer. Check with `python --version`.
- Node.js 20 or newer. Check with `node --version` and `npm --version`.
- Your laptop and phone connected to the same Wi-Fi network.
- Optional: Docker Desktop, if you want to use PostgreSQL instead of SQLite.

Keep the project folder in its current location. The examples below use:

```text
C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype
```

If you moved the folder, replace that path in the commands.

## First-time setup

### 1. Create your local settings file

Open PowerShell and run:

```powershell
cd "C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype"
Copy-Item .env.example .env
notepad .env
```

For the easiest first run, use SQLite:

1. In Notepad, put `#` in front of the `DATABASE_URL=...` line so it reads:

   ```ini
   # DATABASE_URL=postgresql://grievance:grievance@localhost:5432/grievance
   ```

2. Leave `DJANGO_DEBUG=true`.
3. Keep the two development secret values from `.env.example` only for local testing.
4. Save and close Notepad.

The database will be created as `backend\db.sqlite3`. Do not use the example secret values or debug mode for a public/production deployment.

### 2. Install and prepare the backend

In the same PowerShell window:

```powershell
cd "C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
```

`createsuperuser` asks you to choose an administrator username and password. Save those credentials somewhere private. There is no pre-created login.

### Optional: enable dataset-based office and timing suggestions

The app's text classifier works from its example phrases. To also build historical office, resolution-time, and response-target suggestions, extract Statement 6 so this file exists:

```text
<project>\statement_6\statement_6\train\complaints.parquet
```

Then, from `backend`, install the optional Parquet tools and build the aggregate profile:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dataset.txt
.\.venv\Scripts\python.exe manage.py build_dataset_intelligence
```

The command evaluates training-split time estimates on completed records in `val/`, builds the local profile from completed records in `train/` and `val/`, and does not read the held-out `test/` targets. Cancelled and in-progress records are excluded. The output is stored at `backend\apps\complaints\data\statement_6_profile.json`; `.gitignore` excludes it and the raw dataset. The app logs a warning and omits data-derived suggestions if the profile is absent. For a private deployment, provision the profile securely and set `DATASET_INTELLIGENCE_PROFILE` to its path; never publish the archive or profile.

### 3. Install the website dependencies

Open a **second** PowerShell window and run:

```powershell
cd "C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype\frontend"
npm install
```

You only need to repeat the install steps if the project dependencies change.

## Start the project on your laptop

Every time you want to use the project, start the backend and frontend in two separate PowerShell windows.

### Window 1: start the backend/API

```powershell
cd "C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype\backend"
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

Leave this window open. The API is at `http://127.0.0.1:8000/api/`, and interactive API documentation is at `http://127.0.0.1:8000/api/docs`.

### Window 2: start the website

```powershell
cd "C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype\frontend"
$env:VITE_API_URL = "http://127.0.0.1:8000/api"
npm run dev -- --host 0.0.0.0
```

Leave this window open too. On the laptop, open **http://localhost:5173** in your browser.

When you want to stop the project, press **Ctrl+C** in each PowerShell window. Your database records stay on disk.

## Open the website on your phone

Your phone and laptop must be on the same Wi-Fi. Do not use `127.0.0.1` or `localhost` on the phone: those names point to the phone itself, not your laptop.

### 1. Find your laptop's Wi-Fi IP address

Open another PowerShell window and run:

```powershell
ipconfig
```

Under the **Wireless LAN adapter Wi-Fi** section, find **IPv4 Address**, for example `192.168.1.25`. Use your actual address in the steps below.

### 2. Allow the phone's address in Django

Open the project's `.env` file:

```powershell
cd "C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype"
notepad .env
```

Add your laptop IP to both settings. Replace `192.168.1.25` with the IPv4 address you found:

```ini
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.25
DJANGO_CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://192.168.1.25:5173
```

Save `.env`, then stop and restart the backend in Window 1 so Django reloads these settings.

### 3. Point the website to the laptop's API

Stop the frontend in Window 2 with **Ctrl+C**. Start it again, using your laptop IP in the API URL:

```powershell
cd "C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype\frontend"
$env:VITE_API_URL = "http://192.168.1.25:8000/api"
npm run dev -- --host 0.0.0.0
```

The IP here must match the one in `.env`. Keep both servers running.

### 4. Visit the site on your phone

On the phone, open Chrome, Safari, or another browser and enter:

```text
http://192.168.1.25:5173
```

Replace the example IP with your laptop's actual IPv4 address. You can now register or sign in and use the mobile-sized website. Complaints submitted from either device are saved to the same database.

On a phone, browser location access generally requires HTTPS. The local Wi-Fi address above uses HTTP, so the complaint form may require manual address entry unless you serve the site over HTTPS. The form always allows manual entry.

## Optional: use PostgreSQL locally

Docker Desktop must be installed and running. In `.env`, remove the `#` from the `DATABASE_URL` line:

```ini
DATABASE_URL=postgresql://grievance:grievance@localhost:5432/grievance
```

In PowerShell, from the project root, start the database:

```powershell
docker compose up -d db
```

Then run the migrations in another PowerShell window:

```powershell
cd "C:\Users\Anurag Kumar Singh\OneDrive\Desktop\odisha_energy_innovation_hackathon\New folder\Greivance_prototype\Grievenceprototype\backend"
.\.venv\Scripts\python.exe manage.py migrate
```

Restart Django if it was already running. New complaints will now be saved in PostgreSQL. The Compose database credentials are for local development only.

## Accounts and officer access

- Consumers create their own account using **Sign in → Create an account** on the website.
- The superuser created with `createsuperuser` has administrator access. Sign in to Django Admin at `http://localhost:8000/admin/`.
- To make a regular account an officer, open Django Admin → **Groups**, create a group named `officer`, then open that user and add the user to the group. Have the user sign out and back in; the **Officer desk** appears for officer accounts.

## Install it on the phone's home screen

When opened over the local Wi-Fi address above, the website is usable on the phone, but that local `http://` address is not a secure context for PWA installation. To install it using **Add to Home Screen** / **Install app**, the website must be hosted with HTTPS. That hosting step is separate from running it locally.

## Troubleshooting

- **`python` or `npm` is not recognized:** install Python 3.11+ or Node.js 20+, reopen PowerShell, and check their version commands.
- **PowerShell says it cannot run `Activate.ps1`:** this guide runs the virtual environment's Python directly, so activation is not needed.
- **`Address already in use`:** another process is already using port 8000 or 5173. Stop the other server window first.
- **Laptop works but phone cannot open the page:** confirm both are on the same Wi-Fi, recheck `ipconfig`, and allow Python/Node or ports 8000 and 5173 through Windows Firewall when prompted. Some guest Wi-Fi networks block devices from connecting to each other.
- **Phone page loads but API requests fail:** check the IP in `.env` and `VITE_API_URL`, then restart both servers. The address in the phone browser and the API URL must use the laptop's current Wi-Fi IPv4 address.
- **Changes to `.env` do not take effect:** stop the backend with **Ctrl+C** and start it again.
- **The phone stopped connecting after changing networks:** the laptop IP may have changed. Repeat the phone setup with the new IPv4 address.
- **PostgreSQL connection error:** for a simple local run, comment out `DATABASE_URL` and restart the backend; otherwise make sure Docker Desktop is running and `docker compose up -d db` completed.
