# Managed application API

The interactive API schema at `/docs` in a development FastAPI instance describes field types. Production restricts static paths. Use the routes below for integrations.

## Creator workflow

Turn on **Enable cloud management** during creation to publish a managed first build. Both the URL and HTML build endpoints accept `enable_cloud` for new apps.

In **My apps**, open the app menu in the browser that created it. **Manage app** goes straight to the dashboard. For an ordinary app, **Enable app management** claims it and opens the dashboard in one step. Use **Build update** to preserve its identity. In Releases, choose a platform and a build. Generate a private 15-minute test download, install it on a test device, preview the audience and publish. A full release changes the public installer for that platform. Existing ordinary installations need one manual upgrade to the managed package.

Use Activation codes to issue a limited number of seats and send each code privately. Codes can be paused, extended, or unbound. In Messages, preview the audience before scheduling an inbox message, a popup, or an opt-in system notification. Device tags, invite channels and installed versions can all narrow the audience. The Operations tab contains diagnostics, website verification, target changes and retirement. Android users choose a UnifiedPush distributor, Windows and Linux users enable background notifications in the installed app menu.

## Identities and state

An owner request carries the existing device cookie and the app's `X-Edit-Token`. The public user number identifies the creator. An installed client generates a 32-byte random credential for its own app, encodes it as lowercase hexadecimal, and sends it in `Authorization: Bearer <credential>`. Keep credentials out of URLs and logs. The desktop and Android launchers hand the credential to the trusted runtime in a fragment, which the runtime immediately removes.

| Prefix or route | Operations |
| --- | --- |
| `/api/apps/{app}/cloud` | POST `/claim`, GET dashboard, DELETE with `X-Confirm-Retire: {app}` |
| Creator releases | POST `/builds/{version}/{platform}/preview` for a private test link, POST `/releases?preview=true`, POST `/releases`, DELETE `/releases/{id}`, DELETE `/builds/{version}` for unused builds |
| Creator messages | POST `/notices?preview=true`, POST `/notices`, DELETE `/notices/{id}` |
| Creator operations | GET `/devices?q=...`, POST `/devices/{id}` for tags, POST `/licensing`, POST `/codes`, POST `/codes/{id}` for pause, resume, extend or unbind |
| Channels and configuration | POST `/channels`, DELETE `/channels/{code}`, POST `/domains`, POST `/domains/verify`, POST `/target`, POST `/site-key` |
| `/api/apps/{app}/runtime` | POST `/check-in` with platform and installed version, `/launch`, `/channel`, `/redeem`, `/unbind`, `/diagnostics` |
| Runtime delivery | POST `/subscription`, `/pending`, `/listen`, `/test-notification`, `/receipt`. Windows and Linux use long polling. Android uses an encrypted Web Push wake followed by an authenticated fetch |
| Public files | `/a/{app}/updates/{release}` for release notes, `/a/{app}/builds/{version}/{platform}` for an immutable published artifact |

A release request includes `platform`, `version`, `notes`, `minimum`, and `audience`. Audience fields include `platform`, `device`, `channel`, `tag`, `percent` and `max_version`. Preview reports matching installations and the subset requiring an upgrade. A notice uses `title`, `body`, `mode`, `rule`, `audience` and optional Unix timestamps `starts` and `ends`. Counts reflect clients that have checked in. OS settings, quiet hours and connectivity can affect delivery.

The cloud SQLite database stores management, installation, targeting, authorization and receipt records scoped by app. Full activation codes are only returned at creation. The database holds their hashes. Immutable artifacts live in the private `generated/_releases/` directory. Signing keys and database files must be included in private backups.

## Protecting a source website

Verify control of the HTTPS origin by serving the exact challenge file. Rotate the site integration key in Operations and store the returned secret on the source server. On launch the runtime appends a short-lived `wta_ticket` query parameter to the verified site URL. The site server consumes it with a POST to `/api/apps/{app}/runtime/verify-ticket`, sending JSON `{"ticket":"…"}` and the integration key as its bearer credential. A successful result contains the app-scoped installation ID and current authorization. Establish a source session with an expiry bounded by that authorization and redirect to a clean URL. Tickets expire after 60 seconds and can be consumed once. Keep ticket parameters out of access logs.

The original public URL remains reachable according to the source site's own access controls. For protected content, enforce the source session on every protected route.

## Recovery and moderation

After privately verifying ownership, an operator posts the replacement `user_num` and a reason to `/api/admin/apps/{app}/recovery` with the existing admin credential. Give the one-use, 15-minute code privately to the creator. On the new device open `/WebToApp/?view=cloud&app={app}` and redeem it. This rotates the edit credential and records the transfer. An operator can suspend or restore notifications with `POST /api/admin/apps/{app}/notifications` and `{"suspended":true}`.

Authentication failures return 401/403, an expired invitation returns 410, conflicting state returns 409, a required update blocks launch with 426, and exhausted budgets return 429.
