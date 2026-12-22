# Smart-meter Analysis frontend

The frontend is a Next.js App Router application built with React, TypeScript, Tailwind CSS, Recharts, and Lucide React. It provides login and role-aware pages for administrators, analysts, officers, consumers, and field personnel. The FastAPI backend remains authoritative for authentication, permissions, and resource-level data access.

## Local setup (Windows PowerShell)

From the project directory:

```powershell
cd frontend
npm ci
if (-not (Test-Path .env.local)) { Copy-Item .env.local.example .env.local }
npm run dev
```

Open <http://localhost:3000>. Set `NEXT_PUBLIC_API_URL` in `.env.local` if the backend is not available at `http://localhost:8000`. This variable is public frontend configuration; never put backend secrets or database credentials in frontend environment variables.

Start the backend separately by following the project [setup guide](../README.md). The API must allow the frontend origin in `FRONTEND_ORIGINS` and enable credentialed CORS for cookie-based authentication.

## Application structure

- `src/app/`: App Router pages for dashboard, analytics, data management, and role-specific experiences.
- `src/components/`: shared layout, authentication provider, charts, tables, and consumer/field/report panels.
- `src/services/`: typed API clients for auth, analytics, uploads, users, consumer data, field operations, and audit records.
- `public/`: static assets.

The API client sends credentialed requests and the CSRF header for state-changing requests. Do not store passwords or authentication tokens in browser storage. Frontend navigation guards improve the experience but do not replace backend authorization.

## Checks

Run from the `frontend` directory:

```powershell
npm test
npm run lint
npm run build
```

The test command runs Vitest. Lint uses ESLint, and build runs the Next.js production build and TypeScript checks.
