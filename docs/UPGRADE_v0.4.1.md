# Upgrade Notes — v0.4.1 (Hardening Release)

This release fixes 12 issues found in a full code review. No new product
features were added; every change makes the existing foundation faster,
safer, or more reliable. All 17 backend tests pass and the frontend builds
cleanly with TypeScript.

## Performance

- **Manual folder scans are now fast.** The file-stability wait (0.4s+ per
  file) is skipped during manual scans, where files already exist on disk.
  Scanning hundreds of files now completes in seconds instead of minutes.
- **Unchanged files are no longer re-hashed.** Each media record stores the
  source file's size and modification time. If neither changed, the
  expensive SHA-256 re-hash is skipped — a large win for video folders.

## Reliability

- **Large files no longer get silently dropped.** The watchdog's stability
  wait was raised from ~2s to ~12s, so big videos copied over slow links
  are queued instead of failing quietly.
- **Deleted files are detected.** A new `missing` status marks queue items
  whose source file no longer exists (via a watchdog `on_deleted` handler
  and a cleanup pass at the end of every manual scan). Posted/failed items
  are never touched.
- **Renamed/moved files are relinked** instead of leaving the database
  pointing at a dead path (same content hash, old path gone → record is
  updated to the new location).
- **Caption generation can no longer strand items in `caption_pending`.**
  Any unexpected failure now restores the previous status, not just known
  Gemini errors.
- **True per-path debouncing in the watchdog.** Repeated filesystem events
  for the same file cancel the previous timer, so each file is processed
  exactly once after it goes quiet. `on_modified` is now handled too.
- **SQLite hardening.** WAL journal mode, a 30-second busy timeout, and
  `foreign_keys=ON` are enabled on every connection, preventing
  "database is locked" errors between the watchdog threads and the API.

## Security

- **DNS-rebinding protection.** A trusted-host middleware rejects any
  request whose `Host` header is not in `ALLOWED_HOSTS` (default
  `localhost,127.0.0.1`). This is the key defence for an unauthenticated
  localhost API.
- **Stronger encryption key derivation.** Secrets are now encrypted with a
  PBKDF2-HMAC-SHA256 derived key (600k iterations). Secrets stored by
  older versions still decrypt transparently via a legacy-key fallback —
  no migration needed.
- **Debug mode is off by default.** `DEBUG=false` in config defaults and
  both `.env.example` files.

## API consistency

- `PATCH /captions/{id}` now takes the **media id**, matching
  `GET /captions/{media_id}`. The frontend was updated accordingly.
- `GET /facebook/pages` now returns `user_token_expired`, and the Pages
  screen shows a clear "login expired — reconnect" banner. Expired tokens
  produce a helpful error instead of a cryptic Graph API failure.
- `POST /media/scan` now also returns `removed` (files flagged missing).

## Housekeeping

- Removed unused imports (`decrypt_secret`, `datetime` misuse in
  facebook.py; `hashlib` in init_db.py).
- New migration adds `media_files.source_mtime` automatically on startup.
- New test module `tests/test_improvements.py` covers the host guard,
  missing-file flagging, rename relinking, and legacy decryption
  compatibility.

## Config changes (.env)

New optional key:

```
ALLOWED_HOSTS=localhost,127.0.0.1
```

Changed default:

```
DEBUG=false
```
