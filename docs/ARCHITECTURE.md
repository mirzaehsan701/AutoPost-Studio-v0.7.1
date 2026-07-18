# AutoPost Studio Architecture

## Phase 1 through Phase 4 scope

Phase 1 is a local foundation for a future Facebook Page publishing product. It
contains a FastAPI service, SQLite persistence, a React dashboard, and a live
frontend-to-backend health check.

Phase 2 adds official Meta OAuth, managed Page discovery, encrypted Page token
storage, connection controls, and posting enablement flags. Publishing remains
out of scope.

Phase 3 adds local folder settings, recursive manual scanning, watchdog-based
file detection, SHA-256 duplicate prevention, Page assignment, and media queue
workflow states. Files remain local and no Facebook publishing occurs.

Phase 4 adds encrypted Gemini configuration, structured caption generation,
local fallback generation, persistent media-linked caption workspaces, editing,
usage tracking, and cost estimation. Media bytes are not sent for visual
analysis in this phase.

## Application flow

```text
React + TypeScript (Vite)
          |
          | HTTP / JSON
          v
FastAPI application
          |
          | SQLAlchemy
          v
SQLite database
```

## Meta integration boundary

Future Meta functionality must use the official Meta Graph API and its supported
OAuth flow for Facebook Pages. The backend will own the integration boundary so
tokens are never exposed to frontend code.

The following remain intentionally absent:

- Browser automation
- Cookie capture or storage
- Password collection or storage
- Scraping
- Personal profile posting
- Publishing endpoints

`ConnectedPage` stores identity metadata, encrypted Page access tokens,
connection state, optional expiry, and the local posting-enabled preference.
The encryption key is supplied through the environment and is never stored in
the database.

## Backend modules

- `app/core`: environment settings and logging
- `app/db`: SQLAlchemy base, session, engine, and initialization
- `app/models`: Phase 1 database tables
- `app/schemas`: API response models
- `app/api/routes`: HTTP routes
- `tests`: backend tests

## Data model

- `User`: local workspace user
- `ConnectedPage`: Facebook Page metadata
- `MediaFile`: locally managed media metadata
- `Caption`: reusable caption drafts
- `Schedule`: planned Page posts
- `PostHistory`: eventual publishing outcomes
- `AppSetting`: persisted workspace settings
- `ApiLog`: structured API event records

## Security notes

- `.env` files and SQLite runtime files are ignored by Git.
- No password or Meta token column exists in Phase 1.
- CORS accepts only configured frontend origins.
- The health endpoint tests database connectivity without exposing secrets.
