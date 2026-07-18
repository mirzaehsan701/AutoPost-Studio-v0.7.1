# Phase 5 — AutoPilot Posting

## The core idea

"Add 50 images to a folder and they post themselves — even with the
laptop switched off."

That works because AutoPilot does NOT publish posts from your computer.
It uploads each post to Facebook ahead of time with a
`scheduled_publish_time`, and **Facebook's servers** publish it at that
moment. Your computer only needs to be on long enough to push the batch
(a few minutes for 50 photos). After that, close the lid.

## What one AutoPilot cycle does

1. **Scan** the image/video folders (new files, duplicates, missing files)
2. **Caption** every uncaptioned item with your default language/tone
   (Gemini if a key is set, local fallback otherwise)
3. **Plan** a slot for each item using your daily posting times
   (e.g. 10:00 / 14:00 / 18:00 → 3 posts per day; 50 photos ≈ 17 days)
4. **Push** every planned post to Facebook as a scheduled post,
   move the file to the *posted* folder, and record it in Post History
   with the Facebook post ID

Failures move the file to the *failed* folder with the error recorded.

## Facebook's scheduling window

Facebook accepts scheduled posts between ~10 minutes and ~30 days ahead.
Posts planned beyond 30 days simply wait locally ("waiting to push") and
get pushed automatically on a later cycle once they enter the window.

## Setup

1. Connect a Page (Facebook Pages screen) and switch **posting_enabled** on
2. Open **Smart Schedule**, enable AutoPilot, pick daily times and a
   default Page, save
3. Drop media into the folders — the background loop (every 2 minutes)
   does the rest, or press **Run now**

## API

- `GET/PUT /schedule/settings` — AutoPilot configuration
- `POST /schedule/run` — run one full cycle immediately
- `GET /schedule/upcoming` — planned / pushed / failed schedule items
- `GET /history` — every push with Facebook post IDs

## Required Meta permissions

`pages_manage_posts` (already requested during OAuth) must be granted,
and your Meta App must be in Live mode (or your account added as a
tester/admin while in Development mode) for real publishing.
