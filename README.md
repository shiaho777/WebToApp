<div align="center">

<img src="assets/site-logo.jpg" alt="WebToApp" width="120" height="120" style="border-radius: 24px;">

# WebToApp

**Turn any website into an installable app — in seconds.**

One link in, finished products out for **iPhone / iPad · Android · Windows · macOS · Linux** — plus a public app market, creator profiles, comments and ratings, all without sign-up.

[![Live Demo](https://img.shields.io/badge/Live_Demo-shiaho.sbs-c97953?style=for-the-badge)](https://shiaho.sbs/WebToApp/)
[![CI](https://img.shields.io/github/actions/workflow/status/shiaho777/WebToApp/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/shiaho777/WebToApp/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-1e1914?style=for-the-badge)](LICENSE)
[![Platforms](https://img.shields.io/badge/Platforms-5-736357?style=for-the-badge)](#what-you-get)

**English** · [简体中文](docs/README.zh.md) · [日本語](docs/README.ja.md) · [العربية](docs/README.ar.md) · [Русский](docs/README.ru.md) · [Español](docs/README.es.md) · [Português](docs/README.pt.md) · [Français](docs/README.fr.md) · [Deutsch](docs/README.de.md)

QQ group **947508787**

</div>

[Managed apps and creator API](docs/CLOUD-API.md)


---

## What you get

Enter a URL — or upload your own `.html` / `.zip` — and seconds later you get an installable result covering every major platform. Each artifact is a thin native shell pointing at your site, so packages are measured in **kilobytes, not megabytes**, and download almost instantly.

Every generated app lives at its own download page `/a/<id>`: platform picks, a foldable "About this page" section the creator can fill with real content, and a community layer with comments and star ratings. Publish it as a public link and it also appears in the **app market** for everyone to find.

Open source · Free · No sign-up. Try it live at **[shiaho.sbs](https://shiaho.sbs/WebToApp/)**.

---

## Screenshots

[Daybreak](docs/examples/daybreak) is a 25-minute focus timer. Download [daybreak.zip](docs/examples/daybreak.zip) to follow along, or create your own ZIP with `index.html` and `icon.png` at the top level. The screenshots show a local test site with sample links and statistics.

### 1. Start with a link or a file

Paste a link under **Website URL** and select **Get started**. For Daybreak, select **HTML file** and choose the ZIP. You can also upload a single HTML file.

<p align="center"><img src="docs/assets/shots/landing.png" alt="Website URL and HTML file tabs on the start page" width="820"></p>

### 2. Check the app settings

Check the name, color and icon, then choose 1–5 tags. The platform tabs show settings for each build. On Android, you can switch on **Immersive fullscreen** and leave Appearance on **Follow system**. Select **Enable cloud management** before the first build if you want to manage updates from the first release and your site supports it.

<p align="center"><img src="docs/assets/shots/config-platforms.png" alt="Daybreak icon, two tags, cloud switch and Android settings" width="820"></p>

### 3. Add a description and images

Expand **Description and images (optional)** to write a short summary for the market and a longer introduction for the download page. Add up to three images. Android version and package settings are under **Advanced settings**. [Sample image](docs/examples/daybreak-preview.png)

<p align="center"><img src="docs/assets/shots/config-about.png" alt="Description, image preview and Android version fields" width="820"></p>

### 4. Choose who can find the app

**Public** is selected by default and lists the app in the market. Choose **Private** to keep it out of the market. Anyone with the link can still open it. Check the selection before clicking **Generate app**.

<p align="center"><img src="docs/assets/shots/config-publish.png" alt="Public selected beside Generate app" width="820"></p>

### 5. Share the download page

Wait for each platform’s status. In this example, all five are ready. Select **Open download page** to check the result or **Copy link** to share one link for all platforms.

<p align="center"><img src="docs/assets/shots/generated.png" alt="All five platforms ready with a shared download link" width="820"></p>

### 6. Choose a device

The page shows a download for the current device first. Expand **Other devices** to find the others. On iPhone or iPad, open the page in Safari and follow the profile installation guide.

<p align="center"><img src="docs/assets/shots/download-page.png" alt="macOS download and four more devices in the expanded list" width="820"></p>

### 7. Check the introduction

Expand **About this page** to view the text and images you added. Below it, visitors can see the creator, leave a comment and optionally give a star rating.

<p align="center"><img src="docs/assets/shots/about-fold.png" alt="Daybreak timer preview, creator card and sample review" width="820"></p>

### 8. Find a public app

Scroll down on the Create page to **App market**. Search by name, filter by tag or language, or sort by ratings, downloads or visits.

<p align="center"><img src="docs/assets/shots/market.png" alt="Daybreak in the public grid with tag and language filters" width="820"></p>

### 9. Update an existing app

In **My apps**, select an app to see its statistics. Open the **…** menu on its row and choose **Update this app** to change its settings. The separate **…** menu next to the sort control contains **Export history** and **Import history**.

<p align="center"><img src="docs/assets/shots/history.png" alt="Expanded statistics and the menu for updating Daybreak" width="820"></p>

---

## How it works

<p align="center"><img src="docs/assets/fig-pipeline.svg" alt="Pipeline: URL or HTML input → analyze + recipe → five parallel platform builds → app page with community" width="800"></p>

1. **Input** — paste a website URL, or upload a single `.html` file / `.zip` bundle containing `index.html`. Uploaded HTML is hosted by the server under `/a/<id>/site/...` and packaged exactly like a URL app.
2. **Analyze + recipe** — the analyzer fetches the page and extracts the name, theme color and icon (multi-candidate fetch, highest resolution wins), then everything the build needs is pinned into a `recipe.json`.
3. **Parallel builds** — all five platform packages build concurrently; a failure in one (e.g. Android toolchain missing) degrades that platform only.
4. **App page** — the download page renders install entries per platform, the creator's About content, and the community block.

## Features

- **Two input modes**: website URL, or your own HTML (`.html` file or `.zip` with `index.html` inside) — hosted and packaged like any URL app.
- **Site analysis**: name, theme color, best-resolution icon, and ad/tracker/popup counts (display-only estimates).
- **Multi-platform packaging**, one build → five artifacts:
  - **Android** — a real, installable WebView APK (v1+v2+v3 signed), each app with its **own dedicated signing certificate**.
  - **iOS / iPadOS** — a `.mobileconfig` Web Clip profile, optionally CMS-signed with a public-CA certificate ("signature-free" install).
  - **macOS** — a standalone WKWebView `.app` window (no address bar, no third-party browser).
  - **Windows / Linux** — lightweight `.bat` / `.desktop` launchers that open the system browser in app mode.
- **Creator-authored About section**: rich text plus up to 3 images on every app page. Uploads are decode-verified, EXIF-stripped and re-encoded to WebP — anything over 800KB is auto-compressed near-losslessly server-side.
- **Community without accounts**: a device fingerprint becomes a persistent public identity (`?u=N`) — editable name, Markdown bio and avatar. Creators are credited on their apps and get a public profile page.
- **Comments & ratings**: every app page has a comment thread with optional 1–5 star ratings; averages roll up onto market cards.
- **Public app market**: tag filters, search, and sorting by newest, top-rated (avg → count), most downloaded or most visited — with relative timestamps.
- **iPhone and iPad**. The Web Clip opens the target URL directly. If you change the target URL, install the updated profile.
- **App history**. Removing a record from this browser leaves the shared link active. Permanently deleting the app disables its links and deletes the hosted files and signing key.
- **Auto cleanup**: apps with no visits for 30 days are reclaimed automatically.
- **Optional Cloudflare R2 offload**: downloads redirect to the CDN, saving origin bandwidth.
- **Multilingual UI**: 10 languages — English, 简体中文, 日本語, العربية (RTL), Русский, Español, Português, Français, Deutsch, 한국어 — with the generated download pages localized too.

## Community without sign-up

<p align="center"><img src="docs/assets/fig-community.svg" alt="Device fingerprint becomes a sequential public user ID unlocking creator attribution, profiles, comments and ratings" width="800"></p>

There is no registration: the first time a device shows up, its fingerprint is assigned a sequential public number. That `#N` becomes a real profile — set a display name, a Markdown bio and an avatar, and every app you publish carries your creator card. Other users open `?u=N` to see your public profile and the apps you published. Comments support optional star ratings, and the market reflects them on every card.

## App size

These are the five files downloaded from the local Daybreak build on 27 December 2026 with cloud management off. The icon, signing and build settings affect file size.

<p align="center"><img src="docs/assets/fig-sizes.svg" alt="Daybreak download sizes" width="760"></p>

| Platform | Package | Daybreak (KiB) | What's inside |
| --- | --- | --- | --- |
| Android | `Daybreak-android.apk` | **89.5** | A real, installable WebView APK (v1+v2+v3 signed) |
| iOS / iPadOS | `Daybreak-ios.mobileconfig` | **15.4** | A Web Clip configuration profile |
| macOS | `Daybreak-macos.zip` | **161.6** | A `.app` bundle (native WKWebView window + icon) |
| Windows | `Daybreak-windows.zip` | **20.6** | A `.bat` launcher + desktop-shortcut helper + icon |
| Linux | `Daybreak-linux.tar.gz` | **10.5** | A `.desktop` entry + install script + icon |

## Tech stack

- Backend: Python + FastAPI + Uvicorn · SQLite stores (history, tasks, community)
- Frontend: plain HTML / CSS / JS — no build step, served directly by the backend
- Packaging: Android SDK (aapt2 / d8 / apksigner / zipalign), JDK, Pillow, OpenSSL
- CI: `pytest tests/` on Python 3.10 / 3.11 / 3.12

## Project structure

```
.
├── index.html                 Landing page + build form
├── css/ js/ assets/           Frontend static assets
│   ├── js/i18n.js             Lightweight i18n runtime (10 languages)
│   ├── js/i18n.<lang>.js      Per-language translations (en sync, rest on demand)
│   ├── js/community.js        Comments / ratings / creator block on app pages
│   └── js/mdmini.js           Tiny Markdown renderer for bios
├── server/
│   ├── main.py                FastAPI app and routes (35 endpoints)
│   ├── config.py              Environment-variable configuration
│   ├── html_site.py           HTML-upload staging / validation / serving
│   ├── history_store.py       Per-device history + app/visit stats (SQLite)
│   ├── community_store.py     Profiles, creators, comments, ratings (SQLite)
│   ├── task_store.py          Build task queue persistence (SQLite)
│   └── engine/
│       ├── analyzer.py        Site analysis
│       ├── distiller.py       Recipe → packages + download page (core)
│       ├── apk_builder.py     Android APK build and signing
│       ├── mobileconfig_signer.py  iOS profile signing
│       ├── cache.py           Fetch/icon caches
│       └── storage.py         Cloudflare R2 offload
├── certs/                     Signing material (private keys are not committed)
└── generated/                 Runtime-generated apps and data (not committed)
```

## Quick start

Python 3.10+ is required. To generate signed APKs locally, install the Android SDK, a JDK and OpenSSL. See the [deployment guide](docs/DEPLOY.md).

```bash
# 1. Create a virtual environment and install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -r server/requirements.txt

# 2. Configure (optional, everything has defaults)
cp .env.example .env
# Edit .env as needed

# 3. Run
uvicorn server.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000.

> No environment variables are needed for local development. When deploying publicly, set `PUBLIC_BASE_URL`,
> otherwise iPhones cannot open `localhost`. See [`.env.example`](.env.example) for the full list.

### Docker

```bash
docker compose up -d --build
```

The image includes the Android build tools. See [docs/DEPLOY.md](docs/DEPLOY.md#docker).

## Deployment

> For a complete step-by-step production guide (systemd, Nginx, HTTPS, Android/iOS, R2), see **[docs/DEPLOY.md](docs/DEPLOY.md)**.

In production it is common to run it under systemd, behind an Nginx reverse proxy:

```ini
# /etc/systemd/system/webtoapp.service
[Unit]
Description=WebToApp
After=network.target

[Service]
WorkingDirectory=/path/to/web-to-app
Environment=PUBLIC_BASE_URL=https://your-domain.com
ExecStart=/path/to/web-to-app/venv/bin/uvicorn server.main:app --host 127.0.0.1 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

For iOS profile signing ("signature-free" install), see the certificate setup in [`certs/README.md`](certs/README.md).

## How Cloudflare R2 offload works

Generated installers can be large, and serving every download from the origin burns its bandwidth. When R2 is configured:

1. **After each build**, every file in `generated/<app_id>/downloads/` is mirrored to R2 under the key `<app_id>/downloads/<filename>` (`server/engine/storage.py`), and the resulting public URLs are written into the app's `recipe.json` as a `downloads_cdn` map.
2. **On download**, `GET /a/<id>/download/<platform>` prefers the CDN URL in `downloads_cdn` and returns a **302 redirect** to R2; if absent, it falls back to streaming the local file. The origin therefore spends CPU during builds, not bandwidth on every share or QR scan.
3. **On cleanup**, an app's objects under `<app_id>/` are removed from R2 alongside its local data.

If any `R2_*` variable is unset the feature is a no-op and downloads are served locally — nothing breaks. Existing apps built before R2 was enabled can be migrated with `python -m server.scripts.backfill_r2`. Full setup steps (bucket, API token, public access, custom domain, backfill) are in [docs/DEPLOY.md §11](docs/DEPLOY.md#11-cloudflare-r2-offload-optional).

## Security notes

- All secrets (R2, Cloudflare, signing passwords) are read from environment variables; the repository contains no real credentials.
- **Signing private keys (`certs/*.keystore`, `certs/app-keys/`) and runtime data (`generated/`) are excluded by `.gitignore` by default — never commit them.**
- Each generated Android app uses its own independent signing certificate, which avoids the certificate fingerprint being flagged en masse and ensures the same app can be updated in place.
- Creator-uploaded about-images are decode-verified with Pillow, bounded by raw-size / pixel-count / count caps, stripped of all metadata and re-encoded to WebP — never served as uploaded.
- User-generated text is HTML-escaped on render; app-scoped media routes allowlist server-generated filenames only.

## License

[MIT](LICENSE)
