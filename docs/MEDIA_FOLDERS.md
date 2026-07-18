# Local media folders

Phase 3 monitors local folders and builds a duplicate-safe media queue. It does
not publish files to Facebook.

## Create the folders

Create four different folders on a local or mounted drive. Example:

```text
D:\AutoPost Media\Images
D:\AutoPost Media\Videos
D:\AutoPost Media\Posted
D:\AutoPost Media\Failed
```

Open **Media Folders** in AutoPost Studio, enter the four absolute paths, and
choose **Save folder settings**. All folders must already exist and each field
must point to a different directory.

The image and video folders are monitored recursively. Subfolders are allowed.
The posted and failed folders are reserved for later publishing workflow phases.
Phase 3 never moves or deletes the source file.

## Supported formats

Images:

- `.jpg`
- `.jpeg`
- `.png`
- `.webp`

Videos:

- `.mp4`
- `.mov`

Extension matching is case-insensitive. Unsupported files are ignored by the
watcher and reported by a manual scan.

## Automatic monitoring

The backend uses `watchdog` to observe the configured image and video folders.
Newly created or moved files are debounced and checked for a stable file size
before hashing. Saving new folder settings reloads the observer without
restarting the backend.

Set `MEDIA_WATCHDOG_ENABLED=false` to disable automatic observation. Manual
scanning remains available.

## Manual scanning

Choose **Scan Now** or call:

```text
POST /media/scan
```

The scan recursively examines both input folders and returns added, duplicate,
unsupported, and error counts.

## Duplicate detection

AutoPost Studio calculates a SHA-256 hash from the complete file contents. The
hash is stored with a unique database index. If the same content appears again,
even under another filename or in the other monitored folder, it is not added
to the queue twice.

Removing an item from the queue deletes only its database record. The local
source file remains untouched. A later scan can add it again.

## Queue statuses

- `queued`
- `caption_pending`
- `ready`
- `scheduled`
- `posted`
- `failed`

Phase 3 stores and displays these workflow states but does not post media.
