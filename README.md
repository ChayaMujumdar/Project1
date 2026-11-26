# Vault: React + FastAPI + PostgreSQL

A small full-stack account demo. React provides sign-up/sign-in forms and a live list of saved usernames. FastAPI exposes the API, and PostgreSQL persists account records.

Passwords are never stored or returned in plaintext. The API creates a unique random salt for each account and stores a derived `scrypt` password hash. The sign-in endpoint verifies a submitted password; it does not create a persistent login session.

## Run locally

Use two terminals from the project root. Copy `.env.example` to `.env` and replace the placeholder with your Supabase PostgreSQL connection string. Keep the `.env` file private; it is excluded from Git. The backend applies `backend/database.sql` automatically at startup.

### Backend

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
# Open .env and paste in your Supabase PostgreSQL connection string.
py -m uvicorn backend.main:app --reload
```

Use the connection string from your Supabase project's database connection settings. If the password contains reserved URL characters, use the URL-encoded password from Supabase's URI. The API listens at `http://127.0.0.1:8000`. Interactive API docs are available at `http://127.0.0.1:8000/docs`.

### Frontend

```powershell
npm install
npm run dev
```

Open the local URL printed by Vite (normally `http://localhost:5173`). Vite proxies `/api` requests to the FastAPI server.

## API

- `POST /api/users` — create an account; expects `{"username":"alex","password":"at-least-8-chars"}`.
- `GET /api/users` — list account IDs, usernames, and creation dates. Password material is never included.
- `POST /api/login` — verify credentials; returns a confirmation only.
- `GET /api/health` — basic API health check.

## Database

- `backend/database.sql` is the single database SQL file. It creates the PostgreSQL `users` table, enforces case-insensitive username uniqueness, and includes the API query reference.
- The API applies this schema on startup. It uses parameterized PostgreSQL statements. The frontend calls the FastAPI `/api` endpoints through Vite's local proxy; the Supabase connection string remains on the backend and is never sent to the browser.

This is an educational starter, not a production authentication system. Add HTTPS, rate limiting, secure session/token management, and deployment-specific secret/configuration handling before production use.
