# Phase 6 — Multi-page engine, retries, insights, safety guards

## Added

**Per-page profiles.** Every connected Page can now have its own:
- Content folder — files dropped there are posted ONLY to that Page
- Posting times — each Page runs its own daily timeline
- Caption language and tone — one Page can post in Roman Urdu while
  another posts in Norwegian, from the same app

Configure everything in Smart Schedule → "Per-page setup". The watchdog
monitors per-page folders too.

**Automatic retries.** A failed push stays planned and is retried on the
next cycles (3 attempts total) before the file is moved to the failed
folder — transient Graph API hiccups no longer kill posts.

**Insights.** `GET /facebook/insights` pulls each Page's follower count
plus 28-day reach, engagement, and video views (shown as badges in the
per-page setup). Use it to see which Pages are moving toward
monetization thresholds and which are dead weight.

## Guarded against (the "minus" list, enforced in code)

- **Folder clash guard**: two Pages can never share a content folder
  (HTTP 409). Combined with the global file-hash uniqueness, the same
  file cannot be posted to two Pages — the duplicate-content pattern
  Meta demotes.
- **Missing folder validation** on save, so a typo can't silently
  swallow content.

## Deliberately NOT included

Engagement automation (auto-likes/comments/follows), content scraping,
and mass cross-posting — all of these violate Meta's policies and are
the fastest way to lose monetization for 90 days or permanently. This
tool automates *your own* content's logistics, nothing else.
