# AutoPost Facebook Page Studio

Phase 4 is a working local foundation for a Facebook Page automation app. It
uses FastAPI, SQLAlchemy, SQLite, React, TypeScript, Tailwind CSS, and Vite.

Official Meta OAuth, Facebook Page connection, and AutoPilot posting are
implemented. Drop images or videos into your media folders and AutoPilot
scans them, generates captions, and schedules each one on Facebook's own
servers (scheduled_publish_time), so posts publish on time even when this
computer is off. Local folder monitoring and a duplicate-safe media queue
are included. The project does not use browser
automation, cookies, scraping, personal profile posting, or password storage.

Gemini 2.5 Flash-Lite caption generation is included with encrypted key
storage, editable saved captions, and a no-key local fallback.

## Project structure

```text
autopost-studio/
  backend/       FastAPI application and SQLite models
  frontend/      React dashboard
  docs/          Architecture and phase checklist
  README.md
```

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer
- npm 10 or newer

## Run the backend

Open PowerShell in `backend`:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Set APP_ENCRYPTION_KEY in .env before saving Meta credentials.
.\.venv\Scripts\python.exe -m app.db.init_db
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify:

- API health: http://127.0.0.1:8000/health
- OpenAPI docs: http://127.0.0.1:8000/docs

## Run the frontend

Open another PowerShell window in `frontend`:

```powershell
npm.cmd install
Copy-Item .env.example .env
npm.cmd run dev
```

Open http://127.0.0.1:5173.

## Tests and build

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

Frontend:

```powershell
cd frontend
npm.cmd run build
```

## Environment

Backend values live in `backend/.env`. Frontend values live in
`frontend/.env`. Start from the included `.env.example` files.

The default database is created at `backend/data/autopost.db`. The frontend
expects the backend at `http://localhost:8000`.

## Meta policy boundary

Future Page connections must use Meta's official Graph API and supported OAuth
flow. See `docs/META_SETUP.md` for App configuration, redirect URI, permissions,
and the Page access token flow.

## Local media queue

Create the four local folders, then configure them on the **Media Folders**
screen. See `docs/MEDIA_FOLDERS.md` for supported formats, automatic monitoring,
manual scanning, and SHA-256 duplicate detection.

## AI captions

Open **AI Captions** to generate short, medium, long, and five alternative
captions for queued media. See `docs/GEMINI_SETUP.md` and
`docs/CAPTION_SETTINGS.md`.
