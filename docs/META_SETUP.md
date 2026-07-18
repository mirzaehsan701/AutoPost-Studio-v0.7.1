# Meta Developer App setup

Phase 2 connects Facebook Pages through Meta's official OAuth and Graph API
flow. It does not support personal profile automation.

## 1. Create or select a Meta app

1. Open [Meta for Developers](https://developers.facebook.com/apps/).
2. Create an app suitable for Facebook Login and Page management, or select an
   existing app.
3. Add the Facebook Login product.
4. Copy the App ID and App Secret into AutoPost Studio **Settings**.

The App Secret is encrypted before being stored in SQLite. Keep
`APP_ENCRYPTION_KEY` private and stable. Changing it makes previously encrypted
secrets and Page tokens unreadable.

## 2. Configure the OAuth redirect URI

For the default local setup, add this exact URI under Facebook Login settings:

```text
http://localhost:8000/auth/facebook/callback
```

Add it to **Valid OAuth Redirect URIs**. The protocol, hostname, port, path, and
trailing slash behavior must match exactly.

The same value must be configured as `META_REDIRECT_URI` in `backend/.env`.
For production, use an HTTPS URL on the deployed backend and update both Meta
and AutoPost Studio.

The included configuration uses Graph API `v25.0`, verified against Meta's
official endpoint on June 15, 2026. Review Meta's versioning changelog before
future upgrades.

## 3. Permissions

AutoPost Studio requests:

- `pages_show_list`: list Pages the person manages
- `pages_read_engagement`: read Page content and engagement data
- `pages_manage_posts`: create and manage Page posts in a later phase
- `pages_manage_metadata`: Page metadata/webhook management when required
- `read_insights`: Page insights when available and approved

App administrators, developers, and testers can normally test while the app is
in development mode. Access for other people and advanced permissions may
require Meta App Review and a clear screencast explaining the permission use.

Only request permissions the deployed product actually uses. If
`pages_manage_metadata` or `read_insights` is not part of the approved product
scope, remove it from `META_PERMISSIONS` before review.

## 4. Page access token flow

1. The frontend opens `GET /auth/facebook/login`.
2. The backend creates a signed, short-lived OAuth `state` value and redirects
   to Meta's Facebook Login dialog.
3. Meta redirects to `GET /auth/facebook/callback` with an authorization code.
4. The backend validates `state` and exchanges the code server-side for a user
   access token.
5. The backend exchanges that token for a long-lived user access token.
6. `GET /me/accounts` returns managed Pages and Page access tokens.
7. The user selects a Page in AutoPost Studio.
8. The selected Page access token is encrypted and stored server-side.

Tokens are never returned to the React frontend and full tokens are redacted
from application logs.

## 5. Local test

Run the backend and frontend, open **Settings**, save the Meta App ID and App
Secret, then open **Facebook Pages** and choose **Connect Facebook**.

The Meta account must have a Page role/task that grants access to the selected
Page. Personal profiles are not shown or stored.

## Official references

- [Facebook Login](https://developers.facebook.com/docs/facebook-login/)
- [Access tokens](https://developers.facebook.com/docs/facebook-login/guides/access-tokens/)
- [Permissions reference](https://developers.facebook.com/docs/permissions/)
- [User accounts edge](https://developers.facebook.com/docs/graph-api/reference/user/accounts/)
