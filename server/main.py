"""
WebToApp — Distillation Engine Server
FastAPI backend: site analysis, content distillation, app generation & download.
"""

import asyncio
import base64
import hashlib
import io
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from contextlib import ExitStack, closing
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx
from PIL import Image, ImageOps
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, RedirectResponse, PlainTextResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Optional

from server.build_queue import DistillTaskQueue, QueueFullError, distill_app_id
from server.rate_limit import IPRateLimiter
from server import config, cloud_releases
from server import html_site
from server import transfers, upload_sessions
from server.thumbnails import thumbnail_response
from server import pow as pow_gate
from server.engine.analyzer import SiteAnalyzer
from server.engine.distiller import Distiller, android_download_filename
from server.engine.recipe import RecipeStore
from server.engine import mobileconfig_signer
from server.engine.cache import analysis_cache, html_cache, icon_cache
from server.engine.storage import r2_storage
from server.community_store import CommunityStore, MAX_BIO_LEN, MAX_COMMENT_LEN
from server.compression import TextCompressionMiddleware
from server.history_store import HistoryStore
from server.market import MARKET_PAGE_MAX, list_market
from server.market_dedupe import conflicts_with_newer, dedupe_creator, dedupe_public_market
from server.logging_util import log_event, setup_logging
from server.schemas import (
    AnalyzeRequest, CommentPayload, DistillRequest, HistoryBulkDeletePayload, HistoryImportPayload,
    HtmlUploadStartRequest, ProfileUpdatePayload, ReportPayload, UpdateUrlRequest, VisibilityPayload,
)
from server.task_store import TaskStore
from server.cloud_store import CloudStore

app = FastAPI(title="WebToApp Distillation Engine", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# Not every OS mime table knows .webmanifest; StaticFiles would fall back to
# text/plain and browsers would ignore the manifest.
mimetypes.add_type("application/manifest+json", ".webmanifest")

_WEBTOAPP_PATH = "/WebToApp/"
_WEBTOAPP_WORKER_PATH = _WEBTOAPP_PATH + "sw.js"

_LONG_CACHE_PREFIXES = ("/css/", "/js/", "/assets/")
_LONG_CACHE_SUFFIXES = (".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".woff", ".woff2")

# Paths that must never be reachable through the catch-all StaticFiles mount,
# which is rooted at the whole project dir. Signing keystores, server source
# and cert material live under these — serving them would leak private keys.
# ``/generated`` holds per-app recipe.json files (which carry the secret
# edit_token); they must only be reached via the curated /a/{id}/... routes.
_BLOCKED_STATIC_PREFIXES = ("/certs", "/server", "/.git", "/deploy", "/generated")
# ``.env`` covers the deployed webtoapp.env (R2 credentials); ``.json`` is
# deliberately NOT listed — /a/{id}/manifest.json is a legitimate route, and
# sensitive .json files all live under blocked prefixes anyway.
_BLOCKED_STATIC_SUFFIXES = (".keystore", ".jks", ".pem", ".key", ".p12", ".pfx", ".env", ".bak", ".sqlite3", ".log")

# Defense in depth: the catch-all mount only serves the frontend allowlist.
# Anything else (server source, tests, .venv, docs, dotfiles, repo metadata)
# is unreachable even if the blocklist above misses a new sensitive path.
_STATIC_ALLOWED_PREFIXES = ("/css/", "/js/", "/assets/")
_STATIC_ALLOWED_FILES = {
    "/index.html", "/sw.js", "/manifest.webmanifest", "/favicon.ico", "/robots.txt",
    _WEBTOAPP_PATH.rstrip("/").lower(), _WEBTOAPP_WORKER_PATH.lower(),
}


def _normalize_request_path(raw_path: str) -> str:
    """Collapse duplicate slashes, strip trailing ones, lower-case.

    StaticFiles resolves '//server/x' on disk just like '/server/x', so the
    blocklist must judge the same normalized form — matching the raw string
    let doubled slashes evade every prefix rule (issue #18).
    """
    return re.sub(r"/{2,}", "/", str(raw_path or "").rstrip("/")).lower()


def _is_sensitive_path(raw_path: str) -> bool:
    normalized = _normalize_request_path(raw_path)
    if (
        any(normalized == p or normalized.startswith(p + "/") for p in _BLOCKED_STATIC_PREFIXES)
        or normalized.endswith(_BLOCKED_STATIC_SUFFIXES)
    ):
        return True
    # Allowlist gate for the catch-all StaticFiles mount: API/app routes are
    # handled by explicit routers above it, everything else must be a known
    # frontend file. Unknown paths (/.venv/..., /tests/..., /README.md, ...)
    # never reach the filesystem layer.
    if normalized in ("", "/"):
        return False
    # Explicit routers own these namespaces (mounted before StaticFiles);
    # unknown subpaths already 404 at the routing layer, never at the mount.
    if normalized.startswith(("/api/", "/a/", "/u/", "/board/img/")) or normalized in ("/healthz", "/readyz"):
        return False
    if normalized in _STATIC_ALLOWED_FILES:
        return False
    if any(normalized.startswith(p) for p in _STATIC_ALLOWED_PREFIXES):
        return False
    return True


# App ids are minted server-side (md5[:8]) and become directory names under
# generated/. Allowlist the shape so a crafted id can never traverse out of
# the apps dir or smuggle markup into generated pages.
_APP_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{4,64}")
_HISTORY_RESERVED = {"import", "export", "delete-bulk", "attach"}


def _path_app_id(raw_path: str) -> Optional[str]:
    """The app_id addressed by the request path, or None for paths without one."""
    parts = str(raw_path or "").split("/")
    if len(parts) >= 3 and parts[1] == "a":
        return parts[2]
    if len(parts) >= 4 and parts[1] == "api" and parts[2] in ("app", "apps"):
        return parts[3]
    if len(parts) >= 4 and parts[1] == "api" and parts[2] == "history":
        seg = parts[3]
        if seg == "attach":
            return parts[4] if len(parts) >= 5 else ""
        return None if seg in _HISTORY_RESERVED or not seg else seg
    return None


@app.middleware("http")
async def block_sensitive_paths(request: Request, call_next):
    """Hard 404 for sensitive paths before they hit the static file mount.

    The frontend is served via ``StaticFiles(directory=ROOT)``, which would
    otherwise expose ``certs/`` (signing keystores + private keys) and the
    server source to anyone who guesses the path. The same gate rejects
    malformed app ids on every route that maps one onto the apps dir —
    ``/a/{id}``, ``/api/app/{id}/...`` and ``/api/history/{id}`` — so a path
    segment like ``..`` can never reach the filesystem layer.

    We return a Response directly rather than raising HTTPException: user
    middleware runs outside Starlette's ExceptionMiddleware, so a raised
    HTTPException here would surface as a 500 instead of a 404.
    """
    if _is_sensitive_path(request.url.path):
        return PlainTextResponse("Not found", status_code=404)
    app_id = _path_app_id(request.url.path)
    if app_id is not None and not _APP_ID_PATTERN.fullmatch(app_id):
        return PlainTextResponse("Not found", status_code=404)
    return await call_next(request)


@app.middleware("http")
async def add_cache_headers(request: Request, call_next):
    """Tag static-ish responses so Cloudflare (or any CDN) will cache them.

    We never override an upstream-supplied Cache-Control; this only fills in
    defaults for static assets and per-app icons.
    """
    response = await call_next(request)
    path = request.url.path
    existing = response.headers.get("cache-control")
    if existing:
        return response
    if path in (_WEBTOAPP_PATH, _WEBTOAPP_WORKER_PATH, "/sw.js", "/manifest.webmanifest"):
        # Entry HTML must revalidate on every load. All frontend upgrades
        # ride on ?v= cache-busters *inside* this file, so a heuristically
        # cached copy strands users on stale UI talking to a new API
        # (all-zero stats, missing panels). StaticFiles emits ETag and
        # Last-Modified, so this costs a cheap 304, not a full download.
        # The service worker script must revalidate too, or browsers can
        # keep running an old worker after a deploy.
        response.headers["Cache-Control"] = "no-cache"
        if path in (_WEBTOAPP_WORKER_PATH, "/sw.js", "/manifest.webmanifest"):
            response.headers["CDN-Cache-Control"] = "no-store"
    elif path.startswith(_LONG_CACHE_PREFIXES) or path.endswith(_LONG_CACHE_SUFFIXES):
        # 1 day fresh, 7 days stale-while-revalidate. Hashed query strings
        # (?v=...) used in index.html keep these effectively immutable.
        response.headers["Cache-Control"] = "public, max-age=86400, stale-while-revalidate=604800"
    elif path.endswith("/icon.png") or path.endswith("/manifest.json"):
        response.headers["Cache-Control"] = "public, max-age=3600"
    return response


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Baseline security headers on EVERY response, independent of any CDN
    edge config (#238): direct-IP deployments previously shipped none.

    - nosniff + Referrer-Policy everywhere.
    - Anti-framing: CSP frame-ancestors + X-Frame-Options. Hosted user content
      (/a/<id>/site/) is denied framing outright; first-party pages allow
      same-origin framing (the download page previews its PWA in an iframe).
    - HSTS on HTTPS (incl. via a trusted proxy's X-Forwarded-Proto). The edge
      may already add HSTS; browsers enforce the strictest policy seen, so a
      second, stronger header is safe.
    """
    response = await call_next(request)
    headers = response.headers
    if "x-content-type-options" not in headers:
        headers["X-Content-Type-Options"] = "nosniff"
    if "referrer-policy" not in headers:
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    normalized = _normalize_request_path(request.url.path)
    is_site_content = normalized.startswith("/a/") and "/site" in normalized
    if "x-frame-options" not in headers:
        headers["X-Frame-Options"] = "DENY" if is_site_content else "SAMEORIGIN"
    if "content-security-policy" not in headers:
        headers["Content-Security-Policy"] = (
            "frame-ancestors 'none'" if is_site_content else "frame-ancestors 'self'"
        )
    https = request.url.scheme == "https" or (
        _request_is_from_trusted_proxy(request)
        and request.headers.get("x-forwarded-proto", "").lower() == "https"
    )
    if https and "strict-transport-security" not in headers:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
    return response


# Registered last so it wraps every other middleware and compresses the final
# response, headers included.
app.add_middleware(TextCompressionMiddleware)

ROOT = Path(__file__).parent.parent
APPS_DIR = ROOT / "generated"
APPS_DIR.mkdir(exist_ok=True)
cloud_store = CloudStore(APPS_DIR / "_cloud.sqlite3")
history_store = HistoryStore(APPS_DIR / "_history.json")
task_store = TaskStore(APPS_DIR / "_tasks.sqlite3")
community_store = CommunityStore(APPS_DIR / "_community.sqlite3")
AVATARS_DIR = APPS_DIR / "_avatars"
AVATARS_DIR.mkdir(exist_ok=True)
# Site feedback board image attachments (#248). Content-addressed by row id;
# files are immutable once written, so they can be cached aggressively.
BOARD_IMG_DIR = APPS_DIR / "_board"
BOARD_IMG_DIR.mkdir(exist_ok=True)
# One-time backfill: existing device fingerprints get sequential user_nums
# in first-seen order, and apps they already hold get creator attribution.
community_store.backfill_devices(history_store.device_rows())
setup_logging()
_analyze_stats = {"total": 0, "cache_hits": 0, "total_ms": 0}
_analyze_stats_lock = threading.Lock()
_android_build_stats = {"apk_total": 0, "fallback_total": 0, "total_ms": 0, "count": 0}
_android_build_stats_lock = threading.Lock()
_recipe_cache = OrderedDict()
_recipe_cache_lock = threading.RLock()

analyzer = SiteAnalyzer()
distiller = Distiller()
recipes = RecipeStore()
# Shared async HTTP client used for outbound calls (Cloudflare cache purge etc).
http_client = httpx.AsyncClient(
    follow_redirects=False,
    timeout=30.0,
    headers={"User-Agent": "WebToApp/1.0 (+https://github.com/)"},
)
DISTILL_WORKER_COUNT = config.distill_worker_count()
RECIPE_CACHE_SIZE = config.recipe_cache_size()
APP_RETENTION_DAYS = 30
APP_RETENTION_SWEEP_INTERVAL_SECONDS = 60 * 60
RATE_LIMIT_BUCKET_TTL = 5 * 60  # forget IPs idle for this long


def _trusted_proxy_networks():
    networks = []
    for raw in config.trusted_proxy_cidrs():
        try:
            networks.append(ipaddress.ip_network(raw, strict=False))
        except ValueError:
            continue
    return tuple(networks)


TRUSTED_PROXY_NETWORKS = _trusted_proxy_networks()

def _retention_cutoff_iso() -> str:
    cutoff = datetime.now(timezone.utc) - timedelta(days=APP_RETENTION_DAYS)
    return cutoff.isoformat().replace("+00:00", "Z")


_APP_WRITE_LOCKS = tuple(threading.Lock() for _ in range(64))


def _app_write_lock(app_id: str):
    return _APP_WRITE_LOCKS[hash(app_id) % len(_APP_WRITE_LOCKS)]


# --- API Routes ---
@app.post("/api/analyze")
async def analyze_url(req: AnalyzeRequest, request: Request, defer_icon: bool = True):
    if not await analyze_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    try:
        result = await analyzer.analyze(str(req.url), defer_icon=defer_icon)
        with _analyze_stats_lock:
            _analyze_stats["total"] += 1
            if result.get("cacheHit"):
                _analyze_stats["cache_hits"] += 1
            _analyze_stats["total_ms"] += int(result.get("durationMs") or 0)
        log_event(
            "analyze_done",
            url=str(req.url),
            cache_hit=bool(result.get("cacheHit")),
            duration_ms=result.get("durationMs"),
            host=result.get("host"),
        )
        return transfers.preview(result)
    except Exception as e:
        log_event("analyze_failed", url=str(req.url), error=str(e))
        raise HTTPException(status_code=422, detail=str(e))


@app.get("/api/analyze/icon/{token}")
async def analysis_icon(token: str):
    icon = await analyzer.icon_result(token)
    if icon is None:
        raise HTTPException(404, "Icon preview expired")
    return JSONResponse(transfers.preview({"faviconDataUrl": icon}), headers={"Cache-Control": "no-store"})


def _resolve_base_url(request: Request) -> str:
    configured = config.public_base_url()
    if configured:
        return configured
    if _request_is_from_trusted_proxy(request):
        scheme = request.headers.get("x-forwarded-proto") or request.url.scheme
        host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    else:
        scheme = request.url.scheme
        host = request.headers.get("host") or request.url.netloc
    return f"{scheme}://{host}".rstrip("/")


def _public_recipe(recipe: dict) -> dict:
    safe = dict(recipe)
    safe.pop("_custom_icon_data_url", None)
    safe.pop("_about_text", None)
    safe.pop("_about_images", None)
    safe.pop("_icon_rejected", None)
    safe.pop("edit_token", None)
    return safe


def _device_fingerprint(request: Request) -> Optional[str]:
    raw = str(request.cookies.get("webtoapp_device_fingerprint", "") or "").strip()
    if not raw:
        return None
    cleaned = re.sub(r"[^A-Za-z0-9._:-]", "", raw)[:160]
    return cleaned or None


def _decorate_ratings(items) -> None:
    ratings = community_store.rating_stats_map([item.get("app_id") for item in items])
    for item in items:
        stats = ratings.get(item.get("app_id")) or {}
        item["rating_avg"] = stats.get("avg")
        item["rating_count"] = stats.get("count", 0)


def _history_payload(request: Request) -> dict:
    items = history_store.list_history(_device_fingerprint(request), APPS_DIR)
    _decorate_ratings(items)
    return {"items": items}


def _html_site_public_base(base_url: str) -> str:
    """Origin that uploaded-site content should live on.

    SITE_PUBLIC_BASE_URL wins over the request-derived origin when configured,
    so uploaded pages execute on an isolated host instead of the API origin
    (issue #20). Empty config keeps the legacy main-origin behaviour.
    """
    return config.site_public_base_url() or str(base_url or "").rstrip("/")


def _import_recipe_from_payload(item: dict, base_url: str = "") -> dict:
    snapshot = deepcopy(item.get("snapshot") or {})
    recipe = deepcopy(item.get("recipe") or snapshot.get("recipe") or {})
    app_id = str(item.get("app_id") or snapshot.get("app_id") or recipe.get("id") or "").strip()
    source_type = recipe.get("source_type") or snapshot.get("source_type") or "url"
    if source_type == "html":
        # The stored URL embeds the exporting server's base URL; re-derive it
        # from the importing server so artifacts point at the right host.
        target_url = f"{_html_site_public_base(base_url)}/a/{app_id}/site/{html_site.INDEX_NAME}"
    else:
        target_url = str(recipe.get("url") or snapshot.get("target_url") or "").strip()
    if not app_id or not target_url:
        raise ValueError("invalid history item")
    # app_id becomes a directory name under APPS_DIR and appears inside
    # generated URLs — allowlist it instead of sanitizing.
    if not _APP_ID_PATTERN.fullmatch(app_id):
        raise ValueError("invalid app id")
    parsed_url = urlparse(target_url)
    if parsed_url.scheme.lower() not in ("http", "https") or not parsed_url.netloc:
        raise ValueError("invalid target url")
    normalized = {
        "id": app_id,
        "url": target_url,
        "source_type": source_type,
        "name": recipe.get("name") or snapshot.get("name") or app_id,
        "color": recipe.get("color") or snapshot.get("color") or "#7c3aed",
        "display": recipe.get("display") or snapshot.get("display") or "fullscreen",
        "orientation": recipe.get("orientation") or snapshot.get("orientation") or "any",
        "android_version_code": recipe.get("android_version_code") or snapshot.get("android_version_code") or 1,
        "android_version_name": recipe.get("android_version_name") or snapshot.get("android_version_name") or "1.0.0",
        "android_package_prefix": recipe.get("android_package_prefix") or snapshot.get("android_package_prefix") or config.android_package_prefix(),
        "custom_icon_uploaded": bool(item.get("icon_data_url") or recipe.get("custom_icon_uploaded") or snapshot.get("custom_icon_uploaded")),
        "options": recipe.get("options") or {},
    }
    if source_type == "html":
        normalized["content_hash"] = recipe.get("content_hash") or snapshot.get("content_hash") or ""
    icon_data_url = str(item.get("icon_data_url") or "").strip()
    if icon_data_url:
        normalized["_custom_icon_data_url"] = icon_data_url
    return normalized


def _update_proof(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest() if token else ""


def _owned_update_recipe(app_id: str, proof: str, source_type: str) -> dict:
    if not _APP_ID_PATTERN.fullmatch(app_id):
        raise HTTPException(404, "App not found")
    recipe = _load_recipe(app_id)
    expected = _update_proof(str(recipe.get("edit_token") or ""))
    if not expected or not proof or not secrets.compare_digest(expected, proof):
        raise HTTPException(403, detail={"code": "update.notOwner", "message": "An owner edit token is required"})
    if (recipe.get("source_type") or "url") != source_type:
        raise HTTPException(409, "Update must use the original source type")
    return recipe


def _update_upload_dir(name: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", name):
        raise ValueError("Invalid staged upload")
    return APPS_DIR / ".updates" / name


def _stage_update_upload(data: bytes, filename: str) -> dict:
    upload_dir = _update_upload_dir(uuid.uuid4().hex)
    try:
        info = html_site.validate_and_extract(data, filename, upload_dir)
    except Exception:
        shutil.rmtree(upload_dir, ignore_errors=True)
        raise
    return {
        "update_upload": upload_dir.name,
        "content_hash": info["content_hash"],
        "site_bytes": info["total_bytes"],
    }


def _site_dir_bytes(site_dir: Path) -> int:
    total = 0
    try:
        for path in site_dir.rglob("*"):
            if path.is_file():
                total += path.stat().st_size
    except OSError:
        pass
    return total


def _large_html_app_count(identity: str, threshold: int, exclude: str = "") -> int:
    """Distinct HTML apps above ``threshold`` this device keeps or is building.

    Completed apps come from the device history; queued or running builds are
    counted from the distiller queue, because a task is not in the history
    until its build finishes. The same app_id in both places counts once."""
    large: set[str] = set()
    for item in history_store.list_history(identity, APPS_DIR):
        app_id = str(item.get("app_id") or "")
        if not app_id:
            continue
        try:
            recipe = json.loads((APPS_DIR / app_id / "recipe.json").read_text())
        except (OSError, ValueError):
            continue
        if recipe.get("source_type") != "html":
            continue
        if _site_dir_bytes(APPS_DIR / app_id / "site") > threshold:
            large.add(app_id)
    for payload in distill_queue.active_payloads():
        if payload.get("source_type") != "html":
            continue
        if str(payload.get("device_fingerprint") or "") != identity:
            continue
        app_id = str(payload.get("app_id") or "")
        if not app_id or int(payload.get("site_bytes") or 0) <= threshold:
            continue
        large.add(app_id)
    large.discard(exclude)
    return len(large)


def _enforce_large_html_quota(identity: str, size_bytes: int, exclude: str = "") -> None:
    """One device may keep at most N HTML apps above the size threshold (#335).

    ``size_bytes`` is the app's uncompressed stored size, so a zip that
    expands past the threshold counts even when the upload itself is small.
    """
    threshold = config.html_large_app_threshold_bytes()
    if size_bytes <= threshold:
        return
    limit = config.html_large_app_limit()
    if _large_html_app_count(identity, threshold, exclude) >= limit:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "htmlUpload.largeQuota",
                "message": "Too many large HTML apps",
                "limit": limit,
                "threshold": threshold,
            },
        )


def _record_app_build(payload: dict, recipe: dict, build_meta: dict) -> None:
    history_store.record_build(
        payload.get("device_fingerprint"),
        recipe,
        f"/a/{recipe['id']}",
        build_meta.get("runtime_url"),
    )


def _write_updated_app(app_dir: Path, recipe: dict, payload: dict, progress_cb) -> dict:
    with tempfile.TemporaryDirectory(prefix=".update-build-", dir=APPS_DIR) as work_dir:
        workspace = Path(work_dir)
        candidate = workspace / "candidate"
        candidate.mkdir()
        about_images = [
            path.name for path in app_dir.glob("about-*.webp")
            if re.fullmatch(r"about-\d\.webp", path.name)
        ]
        for name in ("recipe.json", "icon.png", *about_images):
            source = app_dir / name
            if source.is_file():
                shutil.copy2(source, candidate / name)
        if recipe["source_type"] == "html":
            upload = payload.get("update_upload")
            site = _update_upload_dir(upload) if upload else app_dir / "site"
            if not site.is_dir():
                raise RuntimeError("The hosted HTML is missing. Choose a replacement file and retry.")
            shutil.copytree(site, candidate / "site", symlinks=True)
        build_meta = distiller.write_app_files(
            candidate, recipe, base_url=payload.get("base_url") or "",
            progress_cb=progress_cb, updating=True,
        )
        _owned_update_recipe(recipe["id"], payload["update_proof"], recipe["source_type"])
        if recipe.get("managed_origin"):
            if not _load_recipe(recipe["id"]).get("managed_origin"):
                cloud_releases.snapshot(cloud_store, APPS_DIR, recipe["id"], app_dir,
                                        _load_recipe(recipe["id"]), baseline=True)
        previous = workspace / "previous"
        app_dir.replace(previous)
        try:
            candidate.replace(app_dir)
            if recipe.get("managed_origin"):
                cloud_releases.snapshot(cloud_store, APPS_DIR, recipe["id"], app_dir, recipe)
            _record_app_build(payload, recipe, build_meta)
        except Exception:
            if app_dir.exists():
                app_dir.replace(candidate)
            previous.replace(app_dir)
            if recipe.get("managed_origin"):
                with cloud_store.transaction() as db:
                    db.execute("DELETE FROM builds WHERE app=? AND version=? AND published=0",
                               (recipe["id"], recipe["android_version_code"]))
                shutil.rmtree(APPS_DIR / "_releases" / recipe["id"] / str(recipe["android_version_code"]), ignore_errors=True)
            raise
        return build_meta


def _build_distill_response(payload: dict, progress_cb=None) -> dict:
    source_type = payload.get("source_type") or "url"
    app_id = distill_app_id(payload)
    app_dir = APPS_DIR / app_id
    proof = payload.get("update_proof")
    if not proof and cloud_store.managed(app_id):
        raise HTTPException(409, "Managed builds require an owner update")
    previous = _owned_update_recipe(app_id, proof, source_type) if proof else {}
    if source_type == "html":
        base_url = _html_site_public_base(payload.get("base_url"))
        site_index = payload.get("site_index") or html_site.INDEX_NAME
        target_url = previous.get("url") or f"{base_url}/a/{app_id}/site/{site_index}"
    else:
        target_url = str(payload.get("url") or previous.get("url") or "")
    options = payload.get("options") or {}
    if previous:
        options = {**(previous.get("options") or {}), **options}
        if not options.get("android-version-name") and not options.get("android_version_name"):
            options["android-version-name"] = previous.get("android_version_name")
    if previous or options.get("preserve-listing") is True:
        options = dict(options)
        existing = previous
        if not existing:
            try:
                existing = _load_recipe(app_id)
            except HTTPException as exc:
                if exc.status_code != 404:
                    raise
        for key in ("visibility", "tags", "languages", "description"):
            options[key] = existing.get(key)
    recipe = distiller.create_recipe(
        app_id=app_id,
        url=target_url,
        name=payload.get("name") or previous.get("name") or "",
        color=payload.get("color") or previous.get("color") or "#7c3aed",
        display=payload.get("display") or previous.get("display") or "fullscreen",
        orientation=payload.get("orientation") or previous.get("orientation") or "any",
        options=options,
        source_type=source_type,
        content_hash=payload.get("content_hash") or previous.get("content_hash"),
    )
    if previous:
        if cloud_store.managed(app_id):
            origin = config.public_base_url()
            if not origin or urlparse(origin).scheme != "https":
                raise ValueError("Set PUBLIC_BASE_URL to an HTTPS origin for managed apps")
            if source_type == "html" and urlparse(recipe["url"]).netloc == urlparse(origin).netloc:
                raise ValueError("Managed HTML requires an isolated site origin")
            recipe["managed_origin"] = origin.rstrip("/")
        recipe["edit_token"] = previous["edit_token"]
        recipe["android_package_prefix"] = previous.get("android_package_prefix") or config.android_package_prefix()
        next_version = int(previous.get("android_version_code") or 0) + 1
        recipe["android_version_code"] = max(recipe["android_version_code"], next_version)
        if recipe["android_version_code"] > 2_147_483_647:
            raise ValueError("Android version code exceeds the supported limit.")
        if not recipe.get("_custom_icon_data_url"):
            recipe["custom_icon_uploaded"] = previous.get("custom_icon_uploaded", False)
        build_meta = _write_updated_app(app_dir, recipe, payload, progress_cb)
    else:
        build_meta = distiller.write_app_files(
            app_dir, recipe, base_url=payload.get("base_url") or "", progress_cb=progress_cb,
        )
        _record_app_build(payload, recipe, build_meta)
    _creator_fp = payload.get("device_fingerprint")
    # Quota fallback may have stored "ip:<addr>" as the identity — that is a
    # bucket key, not a person; only real fingerprints get creator credit.
    retired = []
    if _creator_fp and not str(_creator_fp).startswith("ip:"):
        community_store.ensure_user(_creator_fp)
        community_store.set_creator(app_id, _creator_fp)
        if recipe.get("visibility") == "public":
            creator = community_store.creator_of(app_id) if previous else _creator_fp
            retired = dedupe_creator(history_store, community_store, APPS_DIR, creator)
    public_recipe = _public_recipe(recipe)
    if app_id in retired:
        public_recipe["visibility"] = "private"
    response = {
        "app_id": app_id,
        "url": f"/a/{app_id}",
        "recipe": public_recipe,
        "retired_app_ids": retired,
        "edit_token": recipe.get("edit_token"),
        "ios": build_meta.get("ios", {}),
        "android": build_meta.get("android", {}),
        "runtime_url": build_meta.get("runtime_url"),
        "platform_errors": build_meta.get("platform_errors") or {},
        "signing_available": mobileconfig_signer.can_sign(),
    }
    return response


def _run_distill_job(payload: dict, queue: Optional["DistillTaskQueue"] = None, loop=None) -> dict:
    task_id = payload.get("_task_id")
    started = time.perf_counter()

    def progress_cb(stage: str, detail=None):
        if queue is None or not task_id or loop is None:
            return
        # Fire-and-forget: the build thread must never wait on the event loop
        # (set_progress persists to SQLite behind an asyncio.Lock). The old
        # fut.result(timeout=2) handoff added a context switch per progress
        # tick and, under lock contention, stalled real build work for up to
        # 2 s per tick. Ordering loss is fine — every tick overwrites the
        # same task row and the frontend polls the latest state anyway.
        try:
            asyncio.run_coroutine_threadsafe(queue.set_progress(task_id, stage, detail), loop)
        except Exception:
            pass

    try:
        with _app_write_lock(distill_app_id(payload)):
            result = _build_distill_response(payload, progress_cb=progress_cb)
    finally:
        if payload.get("update_upload"):
            shutil.rmtree(_update_upload_dir(payload["update_upload"]), ignore_errors=True)
    duration_ms = int((time.perf_counter() - started) * 1000)
    result["duration_ms"] = duration_ms
    android_meta = result.get("android") or {}
    with _android_build_stats_lock:
        _android_build_stats["count"] += 1
        _android_build_stats["total_ms"] += duration_ms
        if android_meta.get("apk"):
            _android_build_stats["apk_total"] += 1
        elif android_meta.get("fallback"):
            _android_build_stats["fallback_total"] += 1
    log_event(
        "distill_timing",
        task_id=task_id,
        app_id=result.get("app_id"),
        duration_ms=duration_ms,
        android=android_meta,
    )
    return result


distill_queue = DistillTaskQueue(_run_distill_job, worker_count=DISTILL_WORKER_COUNT, store=task_store)
# Cheap anti-abuse safety net for the build endpoint: ~10 submissions / minute
# per source IP. The real quota lives on device fingerprint (see config.daily_build_quota_per_device).
distill_rate_limiter = IPRateLimiter(max_requests=10, window_seconds=60, idle_ttl=RATE_LIMIT_BUCKET_TTL)
# History import can rebuild unknown app ids inline (bypassing the task
# queue), so it needs the same submission cap plus an item-count limit.
import_rate_limiter = IPRateLimiter(max_requests=10, window_seconds=60, idle_ttl=RATE_LIMIT_BUCKET_TTL)
# /api/analyze performs outbound fetches — cap it so the service can't be
# used as a free probing oracle.
analyze_rate_limiter = IPRateLimiter(max_requests=20, window_seconds=60, idle_ttl=RATE_LIMIT_BUCKET_TTL)
upload_chunk_rate_limiter = IPRateLimiter(max_requests=240, window_seconds=60, idle_ttl=RATE_LIMIT_BUCKET_TTL)
# Comments are unauthenticated (fingerprint identity) — cap writes.
comment_rate_limiter = IPRateLimiter(max_requests=10, window_seconds=60, idle_ttl=RATE_LIMIT_BUCKET_TTL)
# Abuse reports are unauthenticated too — cap them so the queue can't be
# flooded (#240).
report_rate_limiter = IPRateLimiter(max_requests=5, window_seconds=60, idle_ttl=RATE_LIMIT_BUCKET_TTL)
# Site feedback board (#248): 3 posts per identity per rolling hour, counted
# on the device fingerprint (the spec's "per user" cap). Topics and replies
# share the same budget. The per-IP minute cap still guards raw floods.
board_hourly_limiter = IPRateLimiter(max_requests=3, window_seconds=3600, idle_ttl=7200)

# --- Identity-independent throughput budgets (#242) ---
# Fingerprints are client-minted (free to rotate) and IPs rotate too, so
# per-identity caps alone cannot stop sustained "drain the CPU/disk" abuse.
# These budgets key on TOTAL system load / raw IP / target URL instead.
_GLOBAL_BUDGET_KEY = "__global__"
global_build_budget = IPRateLimiter(
    max_requests=config.global_build_budget_per_hour(), window_seconds=3600, idle_ttl=7200)
ip_daily_build_limiter = IPRateLimiter(
    max_requests=config.ip_daily_build_cap(), window_seconds=86400, idle_ttl=90000)
url_daily_build_limiter = IPRateLimiter(
    max_requests=config.url_daily_build_cap(), window_seconds=86400, idle_ttl=90000)


def _normalize_target_key(url: str) -> str:
    """Canonical key for per-target budgets: scheme/host/path lowercased,
    www. stripped, query dropped (cache-busting params must not mint novelty)."""
    try:
        parsed = urlparse(str(url or "").strip())
        host = (parsed.hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        path = (parsed.path or "/").rstrip("/").lower() or "/"
        return f"{host}{path}"
    except ValueError:
        return str(url or "").strip().lower()


async def _enforce_build_budgets(request: Request, target_url: str) -> None:
    """Shared admission gate for both build endpoints. Order: global budget
    first (cheapest to reason about), then per-IP daily, then per-target."""
    if not await global_build_budget.allow(_GLOBAL_BUDGET_KEY):
        raise HTTPException(
            status_code=429,
            detail="系统生成额度已满，请稍后再试。",
            headers={"Retry-After": "300"},
        )
    if not await ip_daily_build_limiter.allow(_client_ip(request)):
        raise HTTPException(
            status_code=429,
            detail="今日生成次数已达上限，请明天再试。",
            headers={"Retry-After": "3600"},
        )
    target_key = _normalize_target_key(target_url)
    if target_key and not await url_daily_build_limiter.allow(target_key):
        raise HTTPException(
            status_code=429,
            detail="该网址今日生成次数已达上限，请明天再试。",
            headers={"Retry-After": "3600"},
        )


retention_task = None
push_task = None


def _client_ip(request: Request) -> str:
    if _request_is_from_trusted_proxy(request):
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            first = _normalized_ip(forwarded.split(",", 1)[0].strip())
            if first:
                return first
        real_ip = _normalized_ip(request.headers.get("x-real-ip", "").strip())
        if real_ip:
            return real_ip
    client = request.client
    direct_ip = _normalized_ip(client.host if client else "")
    return direct_ip or "unknown"


def _normalized_ip(value: str) -> str:
    try:
        return str(ipaddress.ip_address(str(value or "").strip()))
    except ValueError:
        return ""


def _request_is_from_trusted_proxy(request: Request) -> bool:
    client = request.client
    client_ip = _normalized_ip(client.host if client else "")
    if not client_ip:
        return False
    parsed = ipaddress.ip_address(client_ip)
    return any(parsed in network for network in TRUSTED_PROXY_NETWORKS)



def _keystore_dir() -> Path:
    return Path(config.android_keystore_dir())


def _keystore_stats() -> dict:
    root = _keystore_dir()
    if not root.exists():
        return {"dir": str(root), "count": 0, "bytes": 0}
    count = 0
    total = 0
    for path in root.glob("*.keystore"):
        count += 1
        try:
            total += path.stat().st_size
        except OSError:
            pass
    return {"dir": str(root), "count": count, "bytes": total}


def _purge_keystores_for_apps(app_ids) -> int:
    root = _keystore_dir()
    if not root.exists():
        return 0
    removed = 0
    for app_id in app_ids:
        safe_id = re.sub(r"[^a-z0-9_]", "", str(app_id or "").lower()) or "app"
        for path in (root / f"{safe_id}.keystore", root / f"{safe_id}.json"):
            try:
                if path.exists():
                    path.unlink()
                    removed += 1
            except OSError:
                continue
    return removed


def _purge_orphan_keystores() -> int:
    root = _keystore_dir()
    if not root.exists():
        return 0
    live_ids = cloud_store.protected()
    for recipe_path in APPS_DIR.glob("*/recipe.json"):
        live_ids.add(recipe_path.parent.name)
    removed = 0
    for keystore in root.glob("*.keystore"):
        app_id = keystore.stem
        if app_id in live_ids:
            continue
        meta = root / f"{app_id}.json"
        try:
            keystore.unlink()
            removed += 1
        except OSError:
            pass
        try:
            if meta.exists():
                meta.unlink()
                removed += 1
        except OSError:
            pass
    return removed

# --- Storage economics (#242) ---
_disk_usage_cache: Dict[str, object] = {"at": 0.0, "bytes": 0}
_disk_usage_lock = threading.Lock()
_DISK_USAGE_TTL_SECONDS = 60
_disk_check_lock = asyncio.Lock()


def _generated_disk_bytes() -> int:
    """Total size of generated/ (60s cached — the tree can hold thousands of
    apps; walking it per upload request would be its own DoS vector)."""
    now = time.time()
    with _disk_usage_lock:
        if now - float(_disk_usage_cache["at"]) < _DISK_USAGE_TTL_SECONDS:
            return int(_disk_usage_cache["bytes"])
    total = 0
    try:
        for path in APPS_DIR.rglob("*"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except OSError:
                continue
    except OSError:
        pass
    with _disk_usage_lock:
        _disk_usage_cache["at"] = time.time()
        _disk_usage_cache["bytes"] = total
    return total


def _disk_budget_exceeded() -> bool:
    budget_mb = config.generated_disk_budget_mb()
    if budget_mb <= 0:
        return False
    return _generated_disk_bytes() > budget_mb * 1024 * 1024


async def _upload_disk_full() -> bool:
    async with _disk_check_lock:
        return await asyncio.to_thread(_disk_budget_exceeded)


def _app_dir_size(app_id: str) -> int:
    total = 0
    try:
        for path in (APPS_DIR / app_id).rglob("*"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except OSError:
                continue
    except OSError:
        pass
    return total


def _invalidate_disk_usage_cache() -> None:
    with _disk_usage_lock:
        _disk_usage_cache["at"] = 0.0


# R2 deletes that failed (network blip, 5xx) are retried on later sweeps —
# otherwise the CDN keeps orphan objects forever with no compensation path.
_r2_delete_retry_ids: set = set()
_R2_DELETE_RETRY_CAP = 1000


def _purge_expired_generated_apps() -> int:
    expired = history_store.list_expired_apps(_retention_cutoff_iso())
    # Fast reclaim (#242): private apps with zero visits/downloads die after
    # zero_signal_retention_hours instead of waiting out the 30-day window.
    zero_hours = config.zero_signal_retention_hours()
    if zero_hours > 0:
        zero_cutoff = (
            datetime.now(timezone.utc) - timedelta(hours=zero_hours)
        ).isoformat().replace("+00:00", "Z")
        seen = {item["app_id"] for item in expired}
        for item in history_store.list_zero_signal_apps(zero_cutoff):
            if item["app_id"] not in seen:
                expired.append(item)
                seen.add(item["app_id"])
    # Disk watermark (#242): over budget, purge zero-signal apps oldest-first
    # regardless of age until usage drops back under the budget.
    if _disk_budget_exceeded():
        forced = history_store.list_zero_signal_apps(
            datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        )
        seen = {item["app_id"] for item in expired}
        budget_bytes = config.generated_disk_budget_mb() * 1024 * 1024
        usage = _generated_disk_bytes()
        for item in forced:
            if usage <= budget_bytes:
                break
            if item["app_id"] in seen:
                continue
            expired.append(item)
            seen.add(item["app_id"])
            usage -= _app_dir_size(item["app_id"])
        log_event("disk_budget_enforced", usage_bytes=_generated_disk_bytes())
    removed_ids = []
    for item in expired:
        app_id = item["app_id"]
        app_dir = APPS_DIR / app_id
        try:
            with _app_write_lock(app_id):
                if cloud_store.managed(app_id):
                    continue
                if app_dir.exists():
                    shutil.rmtree(app_dir)
                removed_ids.append(app_id)
        except Exception:
            continue
    if removed_ids:
        history_store.purge_apps(removed_ids)
        with _recipe_cache_lock:
            for app_id in removed_ids:
                _recipe_cache.pop(app_id, None)
        keystore_removed = _purge_keystores_for_apps(removed_ids)
        orphan_removed = _purge_orphan_keystores()
        _invalidate_disk_usage_cache()
        log_event(
            "retention_purged",
            count=len(removed_ids),
            app_ids=removed_ids[:10],
            keystores_removed=keystore_removed,
            orphan_keystores_removed=orphan_removed,
        )
    if r2_storage.configured:
        pending = list(_r2_delete_retry_ids) + removed_ids
        _r2_delete_retry_ids.clear()
        for app_id in pending:
            try:
                r2_storage.delete_app(app_id)
            except Exception as exc:  # noqa: BLE001
                if len(_r2_delete_retry_ids) < _R2_DELETE_RETRY_CAP:
                    _r2_delete_retry_ids.add(app_id)
                log_event("retention_r2_failed", app_id=app_id, error=str(exc))
    return len(removed_ids)


async def _retention_loop() -> None:
    next_sweep = time.monotonic() + APP_RETENTION_SWEEP_INTERVAL_SECONDS
    while True:
        try:
            await asyncio.to_thread(community_store.purge_board_uploads, BOARD_IMG_DIR)
        except Exception as exc:
            log_event("board_sweep_failed", error=str(exc))
        try:
            if time.monotonic() >= next_sweep:
                await asyncio.to_thread(_purge_expired_generated_apps)
                next_sweep = time.monotonic() + APP_RETENTION_SWEEP_INTERVAL_SECONDS
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log_event("retention_sweep_failed", error=str(exc))
        await asyncio.sleep(300)


@app.on_event("startup")
async def _startup_services():
    global retention_task, push_task
    if not config.site_public_base_url():
        log_event(
            "site_isolation_disabled",
            hint="Set SITE_PUBLIC_BASE_URL to an isolated origin for uploaded HTML "
                 "(issue #20); serving fails closed unless SITE_ALLOW_SAME_ORIGIN=1.",
        )
    await asyncio.to_thread(_purge_expired_generated_apps)
    try:
        summary = await asyncio.to_thread(
            dedupe_public_market, history_store, community_store, APPS_DIR,
        )
        if summary.get("retired_apps") or summary.get("removed_ratings"):
            log_event(
                "market_deduped",
                retired_apps=len(summary.get("retired_apps") or []),
                removed_ratings=summary.get("removed_ratings") or 0,
            )
    except Exception as exc:
        log_event("market_dedupe_failed", error=str(exc))
    await distill_queue.start()
    if os.getenv("CLOUD_MANAGEMENT") == "1":
        push_task = asyncio.create_task(cloud_messages.sender(), name="managed-notifications")
    retention_task = asyncio.create_task(_retention_loop(), name="app-retention-sweeper")


def _enforce_daily_quota(device_fingerprint: Optional[str]) -> None:
    quota = config.daily_build_quota_per_device()
    if quota <= 0 or not device_fingerprint:
        return
    _raise_if_over_quota(device_fingerprint, quota)


def _quota_identity(request: Request, device_fingerprint: Optional[str]) -> str:
    """What the daily quota charges against. Without a fingerprint cookie the
    device key is absent and quota would silently skip — fall back to the
    client IP so cookie-less build requests still count."""
    return device_fingerprint or f"ip:{_client_ip(request)}"


def _raise_if_over_quota(identity: str, quota: int) -> None:
    since_iso = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat().replace("+00:00", "Z")
    used = history_store.count_recent_builds(identity, since_iso)
    if used >= quota:
        raise HTTPException(
            status_code=429,
            detail=f"已达每日生成上限（{used}/{quota}），24 小时后自动恢复。",
        )


@app.get("/api/pow/challenge")
async def pow_challenge():
    """Issue an adaptive-difficulty PoW challenge for build submission (#244).
    Difficulty rises with queue depth and recent submission rate."""
    pending = sum(1 for t in distill_queue._tasks.values() if t.get("status") == "pending")
    recent = len(global_build_budget._buckets.get(_GLOBAL_BUDGET_KEY, []))
    return pow_gate.issue(pending=pending, recent_submissions=recent)


def _require_pow(challenge: str, solution: str) -> None:
    if not config.pow_enabled():
        return
    if not pow_gate.verify(challenge, solution):
        raise HTTPException(
            status_code=428,
            detail={"code": "pow.required", "message": "请先完成工作量证明再提交生成。"},
        )


@app.post("/api/distill")
async def distill_app(req: DistillRequest, request: Request):
    if not await distill_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    identity = _quota_identity(request, _device_fingerprint(request))
    return await transfers.submit_url(req, request, identity, _submit_url_build)


async def _submit_url_build(req: DistillRequest, request: Request):
    device_fingerprint = _device_fingerprint(request)
    identity = _quota_identity(request, device_fingerprint)
    _enforce_daily_quota(identity)
    proof = _update_proof(req.edit_token)
    previous = await asyncio.to_thread(_owned_update_recipe, req.app_id, proof, "url") if req.app_id else {}
    url = str(req.url or previous.get("url") or "").strip()
    parsed_target = urlparse(url)
    if parsed_target.scheme.lower() not in ("http", "https") or not parsed_target.netloc:
        raise HTTPException(status_code=422, detail="URL must be an absolute http(s) URL")
    await _enforce_build_budgets(request, url)
    _require_pow(req.pow_challenge, req.pow_solution)
    payload = {
        "url": url if req.url or not previous else "",
        "name": req.name or "",
        "color": req.color,
        "display": req.display,
        "orientation": req.orientation,
        "options": req.options or {},
        "base_url": _resolve_base_url(request),
        "device_fingerprint": identity,
    }
    if previous:
        payload.update(app_id=req.app_id, update_proof=proof)
    try:
        task = await distill_queue.submit(payload)
    except QueueFullError:
        raise HTTPException(status_code=429, detail="生成队列繁忙，请稍后再试。")
    log_event(
        "distill_submitted",
        task_id=task.get("task_id"),
        app_id=task.get("app_id"),
        url=str(req.url),
        client_ip=_client_ip(request),
    )
    return JSONResponse(task, status_code=202)


@app.get("/api/distill/{task_id}")
async def distill_task_status(task_id: str):
    task = await distill_queue.get(task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    if task["status"] == "done":
        return dict(task["result"] or {})
    if task["status"] == "error":
        raise HTTPException(500, task.get("error") or "生成失败")
    detail = task.get("stage_detail") or {}
    platforms_done = detail.get("done")
    platforms_total = detail.get("total")
    payload = {
        "task_id": task["task_id"],
        "app_id": task["app_id"],
        "status": task["status"],
        "stage": task.get("stage") or task["status"],
        "stage_detail": detail,
        "created_at": task["created_at"],
        "updated_at": task["updated_at"],
    }
    if platforms_total:
        payload["progress"] = {
            "done": int(platforms_done or 0),
            "total": int(platforms_total or 0),
            "platform": detail.get("platform"),
            "platform_status": detail.get("platform_status") or {},
        }
    return payload



# --- HTML-to-App uploads ---
# Zip validation buffers the whole bundle in memory; cap how many run at
# once so concurrent uploads cannot stack unbounded peaks.
_upload_slots = asyncio.Semaphore(4)


async def _read_upload_capped(file: UploadFile) -> bytes:
    cap = config.html_upload_max_bytes()
    data = await file.read(cap + 1)
    if len(data) > cap:
        raise HTTPException(
            status_code=413,
            # The client renders ``limit`` so the user sees the real ceiling.
            detail={"code": "htmlUpload.tooLarge", "message": "Uploaded file is too large", "limit": cap},
        )
    if not data:
        raise HTTPException(
            status_code=400,
            detail={"code": "htmlUpload.invalid", "message": "Uploaded file is empty"},
        )
    return data


def _upload_sessions_root() -> Path:
    return APPS_DIR / "_uploads"


def _staged_upload_bytes(upload_id: str, identity: str) -> tuple:
    """Bytes + filename of a completed chunked upload (#341)."""
    if not upload_id:
        raise HTTPException(
            status_code=422,
            detail={"code": "upload.missing", "message": "An HTML file is required"},
        )
    try:
        return upload_sessions.read_bytes(
            _upload_sessions_root(), upload_id, identity, config.html_upload_max_bytes()
        )
    except upload_sessions.UploadSessionError as exc:
        raise HTTPException(
            status_code=exc.status, detail={"code": exc.code, "message": exc.message}
        ) from exc


def _analyze_html_bytes(data: bytes, filename: str) -> dict:
    """Local-only analysis of an uploaded HTML app: title, theme color and a
    favicon preview. Stages into a throwaway temp dir; nothing persists."""
    with tempfile.TemporaryDirectory() as tmp:
        staged_dir = Path(tmp) / "site"
        staged = html_site.validate_and_extract(data, filename, staged_dir)
        meta = html_site.extract_site_meta(staged_dir)
    icon_data_url = None
    if meta.get("icon_png"):
        icon_data_url = "data:image/png;base64," + base64.b64encode(meta["icon_png"]).decode("ascii")
    return {
        "sourceType": "html",
        "name": meta.get("title") or "",
        "color": meta.get("theme_color") or "",
        "iconDataUrl": icon_data_url,
        "fileCount": staged["file_count"],
        "totalBytes": staged["total_bytes"],
    }


@app.post("/api/upload/html")
async def start_html_upload(request: Request, body: HtmlUploadStartRequest):
    """Open a chunked-upload session (#341).

    One session feeds both the analysis and the build, so a large file is
    streamed once even on links where a single 50 MB POST would outlive the
    proxy's 100-second timeout."""
    if not await upload_chunk_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    if await _upload_disk_full():
        raise HTTPException(
            status_code=503,
            detail="存储空间紧张，HTML 上传暂停，请稍后再试。",
            headers={"Retry-After": "600"},
        )
    identity = _quota_identity(request, _device_fingerprint(request))
    write_token = secrets.token_hex(24) if body.part_bytes else ""
    try:
        upload_id = await asyncio.to_thread(
            upload_sessions.create,
            _upload_sessions_root(),
            body.filename,
            int(body.size or 0),
            identity,
            config.html_upload_max_bytes(),
            part_bytes=body.part_bytes,
            write_token=write_token,
        )
    except upload_sessions.UploadSessionError as exc:
        detail = {"code": exc.code, "message": exc.message}
        if exc.code == "htmlUpload.tooLarge":
            detail["limit"] = config.html_upload_max_bytes()
        raise HTTPException(status_code=exc.status, detail=detail) from exc
    result = {"upload_id": upload_id, "chunk_max_bytes": upload_sessions.CHUNK_MAX_BYTES, "gzip_chunks": True}
    if body.part_bytes:
        result.update(part_bytes=body.part_bytes, write_token=write_token)
        origin = config.html_upload_origin()
        if origin:
            result["upload_origin"] = origin
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.get("/api/upload/html/{upload_id}")
async def html_upload_progress(upload_id: str, request: Request):
    if not await upload_chunk_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    identity = _quota_identity(request, _device_fingerprint(request))
    try:
        status = await asyncio.to_thread(upload_sessions.progress, _upload_sessions_root(), upload_id, identity)
    except upload_sessions.UploadSessionError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code, "message": exc.message}) from exc
    return JSONResponse(status, headers={"Cache-Control": "no-store"})


@app.delete("/api/upload/html/{upload_id}")
async def discard_html_upload(upload_id: str, request: Request):
    if not await upload_chunk_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    identity = _quota_identity(request, _device_fingerprint(request))
    try:
        await asyncio.to_thread(upload_sessions.discard, _upload_sessions_root(), upload_id, identity)
    except upload_sessions.UploadSessionError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code, "message": exc.message}) from exc
    return {"ok": True}


@app.put("/api/upload/html/{upload_id}/{index}")
async def upload_html_chunk(upload_id: str, index: int, request: Request):
    if not await upload_chunk_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    identity = _quota_identity(request, _device_fingerprint(request))
    pieces: List[bytes] = []
    size = 0
    async for piece in request.stream():
        size += len(piece)
        if size > upload_sessions.CHUNK_MAX_BYTES:
            raise HTTPException(
                status_code=413,
                detail={"code": "upload.chunkTooLarge", "message": "Chunk is too large"},
            )
        pieces.append(piece)
    try:
        return await asyncio.to_thread(
            upload_sessions.append_chunk, _upload_sessions_root(), upload_id, identity, index, b"".join(pieces),
            compressed=request.headers.get("content-type", "").split(";", 1)[0].strip().lower() == "application/gzip",
            write_token=request.headers.get("x-upload-token", ""),
        )
    except upload_sessions.UploadSessionError as exc:
        raise HTTPException(
            status_code=exc.status, detail={"code": exc.code, "message": exc.message}
        ) from exc


@app.post("/api/analyze/html")
async def analyze_html_upload(
    request: Request,
    file: Optional[UploadFile] = File(None),
    upload_id: str = Form(""),
):
    if not await distill_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    if await _upload_disk_full():
        raise HTTPException(
            status_code=503,
            detail="存储空间紧张，HTML 上传暂停，请稍后再试。",
            headers={"Retry-After": "600"},
        )
    if file is not None:
        data = await _read_upload_capped(file)
        filename = str(file.filename or "")
    else:
        data, filename = await asyncio.to_thread(
            _staged_upload_bytes, upload_id, _quota_identity(request, _device_fingerprint(request))
        )
    try:
        async with _upload_slots:
            result = await asyncio.to_thread(_analyze_html_bytes, data, filename)
    except html_site.HtmlUploadError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "htmlUpload.invalid", "message": str(exc)},
        )
    # Reject a large app early, before the creator configures it (#335).
    _enforce_large_html_quota(
        _quota_identity(request, _device_fingerprint(request)),
        int(result.get("totalBytes") or 0),
    )
    log_event(
        "analyze_html_done",
        filename=filename,
        name=result.get("name"),
        file_count=result.get("fileCount"),
    )
    return result


@app.post("/api/distill/html")
async def distill_html_app(
    request: Request,
    file: Optional[UploadFile] = File(None),
    name: str = Form(""),
    color: Optional[str] = Form(None),
    display: Optional[str] = Form(None),
    orientation: Optional[str] = Form(None),
    options: str = Form(""),
    pow_challenge: str = Form(""),
    pow_solution: str = Form(""),
    app_id: str = Form(""),
    edit_token: str = Form(""),
    upload_id: str = Form(""),
):
    """Build an app from uploaded HTML content (single .html or .zip bundle).

    Mirrors /api/distill: same rate limits and per-device daily quota, same
    202 + task polling contract. The content is staged under
    ``generated/<app_id>/site/`` before the task is enqueued."""
    if not await distill_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    device_fingerprint = _device_fingerprint(request)
    identity = _quota_identity(request, device_fingerprint)
    _enforce_daily_quota(identity)
    proof = _update_proof(edit_token)
    previous = await asyncio.to_thread(_owned_update_recipe, app_id, proof, "html") if app_id else {}
    has_upload = file is not None or bool(upload_id)
    if not has_upload and not previous:
        raise HTTPException(422, "An HTML file is required")
    if not has_upload and not (APPS_DIR / app_id / "site").is_dir():
        raise HTTPException(409, detail={"code": "update.htmlMissing", "message": "Choose a replacement HTML file"})
    target = app_id or name or (file.filename if file else upload_id)
    await _enforce_build_budgets(request, f"html:{target}")
    _require_pow(pow_challenge, pow_solution)
    if await _upload_disk_full():
        raise HTTPException(
            status_code=503,
            detail="存储空间紧张，HTML 上传暂停，请稍后再试。",
            headers={"Retry-After": "600"},
        )
    try:
        parsed_options = json.loads(options) if str(options).strip() else {}
        if not isinstance(parsed_options, dict):
            raise ValueError("options must be a JSON object")
    except ValueError as exc:
        raise HTTPException(422, "options must be a JSON object") from exc
    payload = {
        "source_type": "html",
        "name": name,
        "color": color,
        "display": display,
        "orientation": orientation,
        "options": parsed_options,
        "base_url": _resolve_base_url(request),
        "device_fingerprint": identity,
    }
    if previous:
        payload.update(app_id=app_id, update_proof=proof)
    if has_upload:
        if file is not None:
            data = await _read_upload_capped(file)
            filename = str(file.filename or "")
        else:
            data, filename = await asyncio.to_thread(_staged_upload_bytes, upload_id, identity)
        try:
            async with _upload_slots:
                if previous:
                    upload_info = await asyncio.to_thread(_stage_update_upload, data, filename)
                    try:
                        _enforce_large_html_quota(identity, upload_info["site_bytes"], exclude=app_id)
                    except Exception:
                        shutil.rmtree(_update_upload_dir(upload_info["update_upload"]), ignore_errors=True)
                        raise
                    payload.update(upload_info)
                else:
                    # The check runs after extraction but before the app's site
                    # directory is replaced, so a rejected upload leaves any
                    # existing app untouched (#335).
                    def _quota_check(info):
                        _enforce_large_html_quota(identity, info["total_bytes"])

                    staged = await asyncio.to_thread(
                        html_site.stage_html_app, data, filename, name, APPS_DIR, _quota_check
                    )
                    payload.update(app_id=staged["app_id"], name=staged["name"],
                                   content_hash=staged["content_hash"], site_index=staged["index_name"],
                                   site_bytes=staged["total_bytes"], fresh_stage=True)
        except html_site.HtmlUploadError as exc:
            raise HTTPException(
                status_code=400,
                detail={"code": "htmlUpload.invalid", "message": str(exc)},
            ) from exc
    task = None

    def _quota_guard(submitted: dict) -> None:
        # Re-runs the size check inside the queue lock; between staging and
        # enqueue another submission from this device may have taken the last
        # slot (#337).
        if submitted.get("source_type") != "html":
            return
        _enforce_large_html_quota(
            identity,
            int(submitted.get("site_bytes") or 0),
            exclude=str(submitted.get("app_id") or ""),
        )

    try:
        task = await distill_queue.submit(payload, guard=_quota_guard)
    except QueueFullError:
        raise HTTPException(status_code=429, detail="生成队列繁忙，请稍后再试。")
    except Exception:
        # A guard rejection happens after staging wrote the site; drop a
        # freshly created app directory, but never one that already has a
        # recipe (a same-content app can predate this submission).
        if payload.get("fresh_stage"):
            app_dir = APPS_DIR / str(payload.get("app_id") or "")
            if app_dir.is_dir() and not (app_dir / "recipe.json").exists():
                await asyncio.to_thread(shutil.rmtree, app_dir, True)
        raise
    finally:
        if task is None and payload.get("update_upload"):
            await asyncio.to_thread(shutil.rmtree, _update_upload_dir(payload["update_upload"]), ignore_errors=True)
    if upload_id:
        # The build reads from the staged site; the session is no longer needed.
        await asyncio.to_thread(upload_sessions.consume, _upload_sessions_root(), upload_id)
    log_event(
        "distill_html_submitted",
        task_id=task.get("task_id"),
        app_id=task.get("app_id"),
        filename=filename if has_upload else "",
        client_ip=_client_ip(request),
    )
    return JSONResponse(task, status_code=202)


@app.patch("/api/app/{app_id}/url")
async def update_app_url(app_id: str, body: UpdateUrlRequest, request: Request):
    """Hot-swap the target URL of a Web Clip installed before the direct-URL
    change. Those profiles point at our /launch endpoint, which now redirects
    to the new URL — no reinstall needed. Newly generated profiles point
    straight at the target (a cross-origin /launch redirect would kick the
    FullScreen clip out to Safari), so they must be rebuilt to change URL.

    Authorization: the caller must present the app's ``edit_token`` (returned
    only to the creator in the /api/distill response). Without it, anyone who
    guessed the 8-char app_id could redirect a victim's installed app to a
    phishing site, so a missing/incorrect token is rejected."""
    recipe_path = APPS_DIR / app_id / "recipe.json"
    if not recipe_path.exists():
        raise HTTPException(404, "App not found")
    recipe = json.loads(recipe_path.read_text())

    if recipe.get("source_type") == "html":
        # HTML apps bundle their content on this server; repointing the URL
        # would orphan the hosted site bundle.
        raise HTTPException(409, "URL hot-swap is not supported for HTML apps; rebuild with new content instead")

    expected = str(recipe.get("edit_token") or "")
    supplied = str(body.edit_token or request.headers.get("x-edit-token", "") or "")
    # Constant-time compare; reject if the app has no token or the token is wrong.
    if not expected or not supplied or not secrets.compare_digest(supplied, expected):
        raise HTTPException(403, "Invalid or missing edit token")

    new_url = str(body.url or "").strip()
    parsed = urlparse(new_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(422, "URL must be an absolute http(s) URL")

    old_url = recipe.get("url")
    recipe["url"] = new_url
    recipe_path.write_text(json.dumps(recipe, ensure_ascii=False, indent=2))
    history_store.update_recipe(recipe, public_path=f"/a/{app_id}", runtime_url=recipe.get("url"))
    distiller._write_download_page(APPS_DIR / app_id, recipe)
    purge_result = await _purge_launch_cache(app_id)
    return {
        "app_id": app_id,
        "old_url": old_url,
        "new_url": new_url,
        "cache_purged": purge_result,
    }


async def _purge_launch_cache(app_id: str) -> Optional[bool]:
    """Eagerly evict the ``/launch`` redirect from the Cloudflare edge cache.

    Returns ``True`` on success, ``False`` on failure, ``None`` when no
    Cloudflare API credentials are configured (the caller can rely on the
    short TTL instead).
    """
    if not config.cloudflare_purge_available():
        return None
    base = config.public_base_url()
    if not base:
        return None
    return await _purge_edge_files([f"{base.rstrip('/')}/a/{app_id}/launch"])


async def _purge_edge_files(urls: List[str]) -> bool:
    try:
        resp = await http_client.post(
            f"https://api.cloudflare.com/client/v4/zones/{config.cloudflare_zone_id()}/purge_cache",
            headers={
                "Authorization": f"Bearer {config.cloudflare_api_token()}",
                "Content-Type": "application/json",
            },
            json={"files": urls},
            timeout=8.0,
        )
    except Exception as exc:  # noqa: BLE001
        log_event("edge_purge_failed", count=len(urls), error=str(exc))
        return False
    if resp.status_code >= 400:
        log_event("edge_purge_failed", count=len(urls), status=resp.status_code)
        return False
    return True



@app.get("/healthz")
async def healthz():
    return {"ok": True, "status": "healthy"}


@app.get("/readyz")
async def readyz():
    apps_writable = False
    try:
        APPS_DIR.mkdir(exist_ok=True)
        probe = APPS_DIR / ".healthcheck"
        probe.write_text("ok", encoding="utf-8")
        apps_writable = True
        try:
            probe.unlink()
        except Exception:
            pass
    except Exception as exc:
        return JSONResponse(
            {"ok": False, "status": "not_ready", "error": str(exc)},
            status_code=503,
        )
    return {
        "ok": True,
        "status": "ready",
        "apps_writable": apps_writable,
        "workers": DISTILL_WORKER_COUNT,
        "build_parallelism": config.build_parallelism(),
    }


@app.get("/api/metrics")
async def metrics(request: Request):
    """Ops metrics. Not public: gated by METRICS_TOKEN when configured,
    otherwise restricted to loopback callers (ops curl on the host itself).
    The response discloses filesystem paths, queue depths and keystore
    stats — fine for the operator, nothing a stranger needs."""
    token = config.metrics_token()
    if token:
        supplied = (
            request.headers.get("x-metrics-token", "").strip()
            or request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        )
        if not supplied or not secrets.compare_digest(supplied, token):
            raise HTTPException(403, "Forbidden")
    elif _client_ip(request) not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Forbidden")
    apk_builder_ready = False
    try:
        from server.engine.apk_builder import ApkBuilder
        apk_builder_ready = bool(ApkBuilder().can_build_apk)
    except Exception:
        apk_builder_ready = False
    return {
        "distill": {
            "workers": DISTILL_WORKER_COUNT,
            "completed_total": distill_queue.completed_total,
            "failed_total": distill_queue.failed_total,
            "queue_size": distill_queue._queue.qsize(),
            "in_memory_tasks": len(distill_queue._tasks),
        },
        "caches": {
            "html": html_cache.stats(),
            "icon": icon_cache.stats(),
            "analysis": analysis_cache.stats(),
            "recipe": {"size": len(_recipe_cache), "max_size": RECIPE_CACHE_SIZE},
        },
        "history": history_store.stats() if hasattr(history_store, "stats") else {},
        "tasks": task_store.stats() if hasattr(task_store, "stats") else {},
        "features": {
            "ios_signing": mobileconfig_signer.can_sign(),
            "android_apk": apk_builder_ready,
            "r2": r2_storage.configured,
        },
        "build_parallelism": config.build_parallelism(),
        "analyze": {
            "total": _analyze_stats["total"],
            "cache_hits": _analyze_stats["cache_hits"],
            "avg_ms": int(_analyze_stats["total_ms"] / _analyze_stats["total"]) if _analyze_stats["total"] else 0,
        },
        "android_builds": {
            "apk_total": _android_build_stats["apk_total"],
            "fallback_total": _android_build_stats["fallback_total"],
            "avg_ms": int(_android_build_stats["total_ms"] / _android_build_stats["count"]) if _android_build_stats["count"] else 0,
            "count": _android_build_stats["count"],
        },
        "keystores": _keystore_stats(),
    }


@app.get("/api/recipes/popular")
async def popular_recipes():
    return recipes.get_popular()


_STATS_CACHE_TTL_SECONDS = 30
_stats_cache: Dict[str, object] = {"at": 0.0, "value": None}
_stats_cache_lock = asyncio.Lock()


def _compute_homepage_stats() -> dict:
    app_count = sum(1 for _ in APPS_DIR.glob("*/recipe.json"))
    traffic = history_store.traffic_totals()
    return {
        "generatedApps": app_count,
        "downloads": traffic["downloads"],
        "views": traffic["views"],
    }


@app.get("/api/stats")
async def homepage_stats():
    # The homepage (and every prefetch) hits this; a full generated/ glob +
    # traffic aggregation per request is wasted work for counters that move
    # slowly. 30s staleness is invisible next to the live-counter UX.
    async with _stats_cache_lock:
        now = time.time()
        cached = _stats_cache["value"]
        if cached is not None and now - float(_stats_cache["at"]) < _STATS_CACHE_TTL_SECONDS:
            return cached
        value = await asyncio.to_thread(_compute_homepage_stats)
        _stats_cache["at"] = time.time()
        _stats_cache["value"] = value
        return value


@app.get("/api/history")
async def history_index(request: Request):
    return await asyncio.to_thread(_history_payload, request)


@app.post("/api/history/attach/{app_id}")
async def attach_history_item(app_id: str, request: Request):
    recipe_path = APPS_DIR / app_id / "recipe.json"
    if not recipe_path.exists():
        raise HTTPException(404, "App not found")
    device_fingerprint = _device_fingerprint(request)
    if not device_fingerprint:
        return {"attached": False, "reason": "missing_device_fingerprint"}
    await asyncio.to_thread(history_store.attach_app, device_fingerprint, app_id)
    history = await asyncio.to_thread(_history_payload, request)
    return {"attached": True, "app_id": app_id, "history": history}


def _decode_site_files(item: dict):
    """Decode the base64 site bundle embedded in an exported history item."""
    raw_files = (item.get("site_files") or [])
    files = []
    for entry in raw_files:
        try:
            files.append({"name": str(entry.get("name") or ""), "data": base64.b64decode(entry.get("data") or "")})
        except Exception:
            return None
    return files or None


@app.get("/api/history/export")
async def export_history(request: Request):
    payload = await asyncio.to_thread(history_store.export_history, _device_fingerprint(request), APPS_DIR)
    export_cap = config.html_export_max_bytes()
    for item in payload.get("items") or []:
        recipe = item.get("recipe") or {}
        if recipe.get("source_type") != "html":
            continue
        site_dir = APPS_DIR / str(item.get("app_id") or "") / "site"
        if not site_dir.is_dir():
            item["site_files_skipped"] = True
            continue
        files = html_site.iter_site_files(site_dir)
        total = sum(len(f["data"]) for f in files)
        if total > export_cap:
            item["site_files_skipped"] = True
            continue
        item["site_files"] = [
            {"name": f["name"], "data": base64.b64encode(f["data"]).decode("ascii")} for f in files
        ]
    return payload


HISTORY_IMPORT_MAX_ITEMS = 50


@app.post("/api/history/import")
async def import_history(payload: HistoryImportPayload, request: Request):
    device_fingerprint = _device_fingerprint(request)
    if not device_fingerprint:
        raise HTTPException(400, "Missing device fingerprint")
    if not await import_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(429, "提交太频繁，请稍后再试。")
    if len(payload.items) > HISTORY_IMPORT_MAX_ITEMS:
        raise HTTPException(400, "Too many items")
    base_url = _resolve_base_url(request)
    apps_root = APPS_DIR.resolve()
    imported = 0
    restored = 0
    skipped = 0
    errors = []
    for item in payload.items:
        try:
            recipe = _import_recipe_from_payload(item, base_url)
            app_id = recipe["id"]
            app_dir = (APPS_DIR / app_id).resolve()
            if app_dir.parent != apps_root:
                raise ValueError("invalid app id")
            recipe_path = app_dir / "recipe.json"
            effective_recipe = recipe
            should_restore = not recipe_path.exists()
            if recipe_path.exists():
                # The app already exists on the server: its recipe.json is the
                # source of truth (and holds the secret edit_token). Never let
                # an imported snapshot overwrite it — otherwise anyone could
                # repoint someone else's installed app by importing a crafted
                # snapshot. Import only re-links the app to this device.
                try:
                    effective_recipe = json.loads(recipe_path.read_text())
                except Exception:
                    effective_recipe = recipe
            if should_restore:
                if recipe.get("source_type") == "html":
                    site_files = _decode_site_files(item)
                    if not site_files:
                        raise ValueError("HTML app snapshot carries no site bundle (skipped at export or corrupt)")
                    await asyncio.to_thread(html_site.restore_site_files, app_dir / "site", site_files)
                # Full five-platform build (APK subprocesses, icon fetch, R2
                # upload) — must never run on the event loop, or one import
                # of up to 50 items stalls every other request for minutes.
                await asyncio.to_thread(distiller.write_app_files, app_dir, recipe, base_url=base_url)
                effective_recipe = _load_recipe(app_id)
                restored += 1
            await asyncio.to_thread(
                history_store.import_snapshot,
                device_fingerprint,
                item.get("snapshot") or {},
                effective_recipe,
                public_path=f"/a/{app_id}",
                runtime_url=effective_recipe.get("url"),
            )
            imported += 1
        except Exception as exc:
            skipped += 1
            errors.append(str(exc))
    return {
        "imported": imported,
        "restored": restored,
        "skipped": skipped,
        "errors": errors[:5],
        "history": _history_payload(request),
    }


def _purge_app_fully(app_ids) -> List[str]:
    purged = []
    for app_id in app_ids:
        app_id = str(app_id or "").strip()
        if not app_id or not _APP_ID_PATTERN.fullmatch(app_id):
            continue
        app_dir = APPS_DIR / app_id
        try:
            if r2_storage.configured:
                r2_storage.delete_app(app_id)
            if app_dir.exists():
                shutil.rmtree(app_dir)
        except Exception as exc:
            log_event("app_purge_failed", app_id=app_id, error=str(exc))
            continue
        purged.append(app_id)
    if not purged:
        return []
    history_store.purge_apps(purged)
    community_store.purge_apps(purged)
    with _recipe_cache_lock:
        for app_id in purged:
            _recipe_cache.pop(app_id, None)
    _purge_keystores_for_apps(purged)
    _invalidate_disk_usage_cache()
    log_event("apps_purged_on_history_delete", count=len(purged), app_ids=purged[:20])
    return purged


def _delete_history(fp: str, app_ids: List[str], edit_tokens: dict[str, str], tasks: BackgroundTasks):
    ids = list(dict.fromkeys(app_ids))
    if edit_tokens.keys() - set(ids):
        raise HTTPException(400, "Unexpected app credentials")
    owned = [app_id for app_id in ids if app_id in edit_tokens]
    local = [app_id for app_id in ids if app_id not in edit_tokens]
    purged = []
    if owned:
        with ExitStack() as stack:
            for lock in sorted({_app_write_lock(app_id) for app_id in owned}, key=id):
                stack.enter_context(lock)
            for app_id in owned:
                if not _APP_ID_PATTERN.fullmatch(app_id) or not history_store.device_owns_app(fp, app_id):
                    raise HTTPException(404, "History item not found")
                expected = str(_load_recipe(app_id).get("edit_token") or "")
                creator = community_store.creator_of(app_id)
                supplied = edit_tokens[app_id]
                if (not expected or not secrets.compare_digest(expected.encode(), supplied.encode())
                        or (creator and creator != fp)):
                    raise HTTPException(403, "Not the app owner")
                if cloud_store.managed(app_id):
                    raise HTTPException(409, "Retire managed apps from cloud management")
            purged = _purge_app_fully(owned)
        if purged and config.cloudflare_purge_available() and config.public_base_url():
            base = config.public_base_url().rstrip("/")
            paths = ["", "/launch", "/icon.png", "/manifest.json", "/sw.js"]
            paths.extend(f"/download/{platform}" for platform in DOWNLOAD_TYPES)
            urls = [f"{base}/a/{app_id}{path}" for app_id in purged for path in paths]
            for start in range(0, len(urls), 30):
                tasks.add_task(_purge_edge_files, urls[start:start + 30])
        if not purged:
            raise HTTPException(503, "Could not delete applications")
    removed = set(purged)
    if local:
        removed.update(history_store.remove_many_from_device(fp, local))
    return [app_id for app_id in ids if app_id in removed], purged


@app.delete("/api/history/{app_id}")
def delete_history_item(app_id: str, request: Request, tasks: BackgroundTasks, purge: bool = False):
    fp = _require_fingerprint(request)
    tokens = {app_id: request.headers.get("x-edit-token", "")} if purge else {}
    removed, purged = _delete_history(fp, [app_id], tokens, tasks)
    if not removed:
        raise HTTPException(404, "History item not found")
    return {"removed": True, "app_id": app_id, "purged": bool(purged),
            "history": _history_payload(request)}


HISTORY_BULK_DELETE_MAX = 500


@app.get("/api/market")
def market_listing(
    tag: Optional[str] = None,
    search: Optional[str] = None,
    sort: str = "newest",
    language: Optional[str] = None,
    limit: int = MARKET_PAGE_MAX,
    offset: int = 0,
):
    result = list_market(history_store, community_store, APPS_DIR, tag=tag, search=search,
                         sort=sort, language=language, limit=limit, offset=offset)
    return result


# --- Community: profiles, creator attribution, comments + ratings ---

def _require_fingerprint(request: Request) -> str:
    fp = _device_fingerprint(request)
    if not fp:
        raise HTTPException(400, "missing_device_fingerprint")
    return fp


def _admin_authorized(request: Request) -> bool:
    token = config.admin_token()
    if not token:
        return False
    supplied = str(request.headers.get("x-admin-token", "") or "")
    if not supplied:
        auth = str(request.headers.get("authorization", "") or "")
        if auth.lower().startswith("bearer "):
            supplied = auth[7:].strip()
    return bool(supplied) and secrets.compare_digest(supplied, token)


@app.get("/api/me")
def my_profile(request: Request, summary: bool = False):
    fp = _require_fingerprint(request)
    profile = community_store.ensure_user(fp)
    if summary:
        return {"profile": profile}
    apps = history_store.list_history(fp, APPS_DIR)
    _decorate_ratings(apps)
    return {"profile": profile, "apps": apps}


@app.post("/api/me/profile")
def update_my_profile(payload: ProfileUpdatePayload, request: Request):
    fp = _require_fingerprint(request)
    try:
        profile = community_store.update_profile(fp, name=payload.name, bio_md=payload.bio_md)
    except ValueError as exc:
        code = str(exc)
        raise HTTPException(409 if code == "name_taken" else 422, code)
    return {"profile": profile}


@app.post("/api/me/avatar")
async def upload_my_avatar(request: Request, file: UploadFile = File(...)):
    fp = _require_fingerprint(request)
    raw = await file.read(3 * 1024 * 1024 + 1)
    if len(raw) > 3 * 1024 * 1024:
        raise HTTPException(413, "avatar_too_large")
    png = await asyncio.to_thread(distiller._normalize_uploaded_icon, raw)
    if not png:
        raise HTTPException(422, "avatar_bad_image")
    profile = await asyncio.to_thread(community_store.ensure_user, fp)
    (AVATARS_DIR / f"u{profile['user_num']}.png").write_bytes(png)
    version = await asyncio.to_thread(community_store.bump_avatar, fp)
    return {
        "avatar_url": f"/u/{profile['user_num']}/avatar.png?v={version}",
        "avatar_preview_url": f"/u/{profile['user_num']}/avatar.webp?v={version}",
    }


@app.get("/u/{user_num}/avatar.webp")
def user_avatar_preview(user_num: str, request: Request):
    if not re.fullmatch(r"[0-9]{1,19}", user_num):
        raise HTTPException(404)
    return thumbnail_response(AVATARS_DIR / f"u{int(user_num)}.png", request)


@app.get("/u/{user_num}/avatar.png")
def user_avatar(user_num: str):
    if not user_num.isdigit():
        raise HTTPException(404)
    path = AVATARS_DIR / f"u{int(user_num)}.png"
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/png")


@app.get("/api/users/{user_num}")
def public_user_profile(user_num: str):
    if not user_num.isdigit():
        raise HTTPException(404, "No such user")
    profile = community_store.profile_by_num(int(user_num))
    if not profile:
        raise HTTPException(404, "No such user")
    fp = community_store.fp_by_num(int(user_num))
    app_ids = community_store.apps_by_creator(fp) if fp else []
    apps = history_store.public_snapshots(app_ids, APPS_DIR)
    _decorate_ratings(apps)
    return {"profile": profile, "apps": apps}


@app.get("/api/apps/{app_id}/community")
def app_community(app_id: str, request: Request):
    if not (APPS_DIR / app_id / "recipe.json").exists():
        raise HTTPException(404, "App not found")
    creator_fp = community_store.creator_of(app_id)
    creator = community_store.profile_by_fp(creator_fp)
    other_apps = []
    if creator_fp:
        ids = [a for a in community_store.apps_by_creator(creator_fp) if a != app_id]
        other_apps = history_store.public_snapshots(ids, APPS_DIR)[:12]
        for item in other_apps:
            if item.get("icon_preview_url"):
                item["icon_url"] = item["icon_preview_url"]
    viewer_fp = _device_fingerprint(request)
    comments = community_store.list_comments(app_id, viewer_fp=viewer_fp)
    stats = community_store.rating_stats(app_id)
    return {
        "creator": creator,
        "other_apps": other_apps,
        "comments": comments,
        "rating_avg": stats["avg"],
        "rating_count": stats["count"],
    }


@app.post("/api/apps/{app_id}/comments")
async def post_comment(app_id: str, payload: CommentPayload, request: Request):
    if not await comment_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    if not (APPS_DIR / app_id / "recipe.json").exists():
        raise HTTPException(404, "App not found")
    fp = _require_fingerprint(request)
    rating = payload.rating
    if rating is not None:
        try:
            rating = int(rating)
        except (TypeError, ValueError):
            raise HTTPException(422, "bad_rating")
        if not (1 <= rating <= 5):
            raise HTTPException(422, "bad_rating")
    try:
        comment = await asyncio.to_thread(community_store.add_comment, app_id, fp, payload.body, rating)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"comment": comment}


@app.delete("/api/comments/{comment_id}")
def delete_comment(comment_id: int, request: Request):
    admin = _admin_authorized(request)
    fp = _device_fingerprint(request)
    result = community_store.delete_comment(comment_id, fp=fp, admin=admin)
    if result == "not_found":
        raise HTTPException(404, "Comment not found")
    if result == "forbidden":
        raise HTTPException(403, "Not your comment")
    return {"deleted": True, "id": comment_id}


# --- Site feedback board (#248) ---
# Tagged threads (suggestion | question | help) anyone can post without an
# account: 3 posts/identity/hour, <=500 chars, multiple images totaling <=5MB.
# Toggleable likes (one per identity), threaded replies, cascade delete that
# also removes replies and image files. Admins reply with a visible badge.
BOARD_MAX_IMAGES = 6
BOARD_IMAGE_MAX_BYTES = 5 * 1024 * 1024
BOARD_IMAGE_MAX_PIXELS = 40_000_000
BOARD_IMAGE_SIDE = 2048


_board_image_slots = asyncio.Semaphore(2)
_board_upload_slots = asyncio.Semaphore(6)
board_image_limiter = IPRateLimiter(max_requests=24, window_seconds=60, idle_ttl=RATE_LIMIT_BUCKET_TTL)


def _normalize_board_image(raw: bytes) -> Optional[dict]:
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            if probe.format not in ("JPEG", "PNG", "WEBP") or probe.width * probe.height > BOARD_IMAGE_MAX_PIXELS:
                return None
            probe.verify()
        with Image.open(io.BytesIO(raw)) as source:
            source.thumbnail((BOARD_IMAGE_SIDE, BOARD_IMAGE_SIDE), Image.LANCZOS)
            im = ImageOps.exif_transpose(source)
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA" if "transparency" in im.info or "A" in im.getbands() else "RGB")
            out = io.BytesIO()
            im.save(out, format="WEBP", quality=85, method=3, exif=b"")
            small = io.BytesIO()
            if max(im.size) > 320:
                im.thumbnail((320, 320), Image.LANCZOS)
                im.save(small, format="WEBP", quality=78, method=2, exif=b"")
            return {"ext": "webp", "data": out.getvalue(), "small": small.getvalue()}
    except Exception:
        return None


async def _prepare_board_image(raw):
    async with _board_image_slots:
        spec = await asyncio.to_thread(_normalize_board_image, raw)
    if not spec:
        raise HTTPException(422, "board.badImage")
    return spec


@app.post("/api/board/uploads")
async def prepare_board_upload(request: Request, original_size: int):
    fp = _require_fingerprint(request)
    if not 0 < original_size <= BOARD_IMAGE_MAX_BYTES:
        raise HTTPException(413, "board.imageTooLarge")
    if not await board_image_limiter.allow(_client_ip(request)):
        raise HTTPException(429, "board.tooFast")
    if _board_upload_slots.locked():
        raise HTTPException(503, "upload.busy")
    async with _board_upload_slots:
        if await _upload_disk_full():
            raise HTTPException(503, "upload.busy")
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > original_size:
                raise HTTPException(413, "board.imageTooLarge")
            raw.extend(chunk)
        spec = await _prepare_board_image(raw)
        try:
            token = await asyncio.to_thread(community_store.stage_board_upload, BOARD_IMG_DIR, fp, original_size, spec)
        except ValueError as exc:
            raise HTTPException(503, str(exc)) from exc
    return {"token": token, "ttl": CommunityStore.BOARD_UPLOAD_TTL}


@app.delete("/api/board/uploads/{token}")
async def discard_board_upload(token: str, request: Request):
    fp = _require_fingerprint(request)
    await asyncio.to_thread(community_store.discard_board_upload, BOARD_IMG_DIR, fp, token)
    return {"ok": True}


async def _publish_board(request, fp, body, images, tokens, tag=None, topic_id=None):
    files = [f for f in images if f and f.filename]
    if len(files) + len(tokens) > BOARD_MAX_IMAGES:
        raise HTTPException(422, "board.tooManyImages")
    if (files and tokens) or any(not re.fullmatch("[a-f0-9]{32}", t) for t in tokens):
        raise HTTPException(422, "board.badImage")
    specs = []
    total = 0
    for f in files:
        raw = await f.read(BOARD_IMAGE_MAX_BYTES + 1)
        if len(raw) > BOARD_IMAGE_MAX_BYTES:
            raise HTTPException(413, "board.imageTooLarge")
        total += len(raw)
        if total > BOARD_IMAGE_MAX_BYTES:
            raise HTTPException(413, "board.imagesTooLarge")
        specs.append(await _prepare_board_image(raw))
    try:
        return await asyncio.to_thread(
            community_store.publish_board, BOARD_IMG_DIR, fp, body, _admin_authorized(request),
            tag, topic_id, tokens, specs, BOARD_IMAGE_MAX_BYTES,
        )
    except ValueError as exc:
        code = str(exc)
        status = {"topic_not_found": 404, "board.uploadExpired": 409, "board.imagesTooLarge": 413}
        raise HTTPException(status.get(code, 422), code) from exc


def _remove_board_image_files(names: List[str]) -> None:
    for name in names or []:
        try:
            (BOARD_IMG_DIR / name).unlink(missing_ok=True)
            (BOARD_IMG_DIR / (Path(name).stem + ".small.webp")).unlink(missing_ok=True)
        except OSError:
            pass


async def _enforce_board_post_limit(request: Request, fp: str) -> None:
    if not await comment_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(429, "board.tooFast")
    if not await board_hourly_limiter.allow(fp):
        raise HTTPException(429, "board.hourlyLimit", headers={"Retry-After": "600"})


@app.get("/api/board/topics")
def board_topics(request: Request, tag: str = "", limit: int = 20, offset: int = 0):
    tag = tag.strip().lower()
    if tag and tag not in CommunityStore.BOARD_TAGS:
        raise HTTPException(422, "board.badTag")
    viewer_fp = _device_fingerprint(request)
    return community_store.list_board_topics(
        tag=tag or None, limit=limit, offset=offset, viewer_fp=viewer_fp)


@app.get("/api/board/topics/{topic_id}")
def board_topic_detail(topic_id: int, request: Request):
    viewer_fp = _device_fingerprint(request)
    topic = community_store.board_topic_detail(topic_id, viewer_fp=viewer_fp)
    if not topic:
        raise HTTPException(404, "board.notFound")
    return {"topic": topic}


@app.post("/api/board/topics")
async def create_board_topic(
    request: Request,
    tag: str = Form(""),
    body: str = Form(""),
    images: List[UploadFile] = File(default=[]),
    image_tokens: List[str] = Form(default=[]),
):
    fp = _require_fingerprint(request)
    await _enforce_board_post_limit(request, fp)
    tag = tag.strip().lower()
    if tag not in CommunityStore.BOARD_TAGS:
        raise HTTPException(422, "board.tagRequired")
    body = body.strip()
    if not body:
        raise HTTPException(422, "board.emptyBody")
    if len(body) > CommunityStore.MAX_BOARD_BODY_LEN:
        raise HTTPException(422, "board.bodyTooLong")
    topic = await _publish_board(request, fp, body, images, image_tokens, tag=tag)
    return {"topic": topic}


@app.post("/api/board/topics/{topic_id}/replies")
async def create_board_reply(
    topic_id: int,
    request: Request,
    body: str = Form(""),
    images: List[UploadFile] = File(default=[]),
    image_tokens: List[str] = Form(default=[]),
):
    fp = _require_fingerprint(request)
    await _enforce_board_post_limit(request, fp)
    body = body.strip()
    if not body:
        raise HTTPException(422, "board.emptyBody")
    if len(body) > CommunityStore.MAX_BOARD_BODY_LEN:
        raise HTTPException(422, "board.bodyTooLong")
    reply = await _publish_board(request, fp, body, images, image_tokens, topic_id=topic_id)
    return {"reply": reply}


@app.post("/api/board/{target_type}/{target_id}/like")
def toggle_board_like(target_type: str, target_id: int, request: Request):
    fp = _require_fingerprint(request)
    if target_type not in ("topic", "reply"):
        raise HTTPException(422, "board.badTarget")
    try:
        info = community_store.toggle_board_like(target_type, target_id, fp)
    except ValueError as exc:
        code = str(exc)
        raise HTTPException(404 if code == "not_found" else 422, code)
    return info


@app.delete("/api/board/topics/{topic_id}")
async def delete_board_topic(topic_id: int, request: Request):
    admin = _admin_authorized(request)
    fp = _device_fingerprint(request)
    result = await asyncio.to_thread(
        community_store.delete_board_topic, topic_id, fp, admin)
    if result["result"] == "not_found":
        raise HTTPException(404, "board.notFound")
    if result["result"] == "forbidden":
        raise HTTPException(403, "board.forbidden")
    await asyncio.to_thread(_remove_board_image_files, result["image_files"])
    return {"deleted": True, "id": topic_id}


@app.delete("/api/board/replies/{reply_id}")
async def delete_board_reply(reply_id: int, request: Request):
    admin = _admin_authorized(request)
    fp = _device_fingerprint(request)
    result = await asyncio.to_thread(
        community_store.delete_board_reply, reply_id, fp, admin)
    if result["result"] == "not_found":
        raise HTTPException(404, "board.notFound")
    if result["result"] == "forbidden":
        raise HTTPException(403, "board.forbidden")
    await asyncio.to_thread(_remove_board_image_files, result["image_files"])
    return {"deleted": True, "id": reply_id}


@app.get("/board/img/{filename}")
def board_image(filename: str, thumb: bool = False):
    match = re.fullmatch(r"(\d+)\.(webp|png|jpg)", filename)
    if not match:
        raise HTTPException(404)
    info = community_store.board_image_path(int(match.group(1)))
    if not info or info["ext"] != match.group(2):
        raise HTTPException(404)
    path = BOARD_IMG_DIR / f"{info['id']}.{info['ext']}"
    if thumb:
        small = BOARD_IMG_DIR / f"{info['id']}.small.webp"
        if small.is_file():
            path = small
    if not path.exists():
        raise HTTPException(404)
    media = {"webp": "image/webp", "png": "image/png", "jpg": "image/jpeg"}[info["ext"]]
    return FileResponse(
        path, media_type=media,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


# --- Abuse reports & admin takedown (#240) ---

@app.post("/api/apps/{app_id}/report")
async def report_app(app_id: str, payload: ReportPayload, request: Request):
    """Public abuse report. No account needed; rate-limited per IP. The
    report is queued for admin review — it does not auto-unpublish."""
    if not await report_rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="提交太频繁，请稍后再试。")
    if not (APPS_DIR / app_id / "recipe.json").exists():
        raise HTTPException(404, "App not found")
    reason = str(payload.reason or "").strip()
    if not reason:
        raise HTTPException(422, "reason_required")
    fp = _device_fingerprint(request) or ""
    try:
        report = await asyncio.to_thread(community_store.add_report, app_id, fp, reason)
    except ValueError:
        raise HTTPException(422, "reason_required")
    log_event("app_reported", app_id=app_id, report_id=report["id"])
    return {"reported": True, "id": report["id"]}


@app.get("/api/admin/reports")
def admin_list_reports(request: Request, status: str = "open", limit: int = 200):
    if not _admin_authorized(request):
        raise HTTPException(403, "Admin token required")
    status = status if status in ("open", "resolved", "all") else "open"
    reports = community_store.list_reports(status=None if status == "all" else status, limit=limit)
    return {"reports": reports, "status": status}


@app.post("/api/admin/apps/{app_id}/takedown")
def admin_takedown_app(app_id: str, request: Request):
    """Unpublish an app (market removal, download page stays) and resolve
    its open reports. Audit-logged. Requires the admin token."""
    if not _admin_authorized(request):
        raise HTTPException(403, "Admin token required")
    recipe_path = APPS_DIR / app_id / "recipe.json"
    if not recipe_path.exists():
        raise HTTPException(404, "App not found")
    if not history_store.set_app_visibility(app_id, "private"):
        raise HTTPException(500, "Update failed")
    try:
        stored = json.loads(recipe_path.read_text())
        stored["visibility"] = "private"
        recipe_path.write_text(json.dumps(stored, ensure_ascii=False))
    except Exception:
        pass
    resolved = community_store.resolve_reports(app_id)
    log_event("admin_takedown", app_id=app_id, resolved_reports=resolved)
    return {"taken_down": True, "app_id": app_id, "resolved_reports": resolved}


@app.post("/api/history/{app_id}/visibility")
def set_history_visibility(app_id: str, payload: VisibilityPayload, request: Request):
    with _app_write_lock(app_id):
        return _save_app_visibility(app_id, payload, request)


def _save_app_visibility(app_id: str, payload: VisibilityPayload, request: Request):
    # Ownership check: the edit_token minted at build time is the authority —
    # a device fingerprint alone is not proof (see the recover leak in #59).
    recipe_path = APPS_DIR / app_id / "recipe.json"
    if not recipe_path.exists():
        raise HTTPException(404, "App not found")
    visibility = payload.visibility if payload.visibility in ("public", "private") else None
    if not visibility:
        raise HTTPException(400, "Invalid visibility")
    try:
        stored = json.loads(recipe_path.read_text())
    except Exception:
        raise HTTPException(500, "Corrupt recipe")
    expected = str(stored.get("edit_token") or "")
    supplied = str(payload.edit_token or "")
    if not expected or not supplied or not secrets.compare_digest(supplied, expected):
        raise HTTPException(403, "Not the app owner")
    changes = {}
    if visibility == "public":
        incoming = payload.model_dump(include={"tags", "languages", "description"}, exclude_none=True)
        normalized = distiller.publication_metadata(incoming)
        changes = {key: normalized[key] for key in incoming}
        if not changes.get("tags", stored.get("tags")):
            raise HTTPException(400, "Public apps need at least one tag")
    creator_fp = community_store.creator_of(app_id)
    if (
        visibility == "public"
        and creator_fp
        and conflicts_with_newer(history_store, community_store, APPS_DIR, creator_fp, app_id)
    ):
        raise HTTPException(409, "duplicate_public_app")
    stored.update(changes, visibility=visibility)
    with tempfile.TemporaryDirectory(dir=recipe_path.parent) as staging_dir:
        staged_recipe = Path(staging_dir) / recipe_path.name
        staged_recipe.write_text(json.dumps(stored, ensure_ascii=False))
        if not history_store.set_app_visibility(
            app_id, visibility, stored.get("tags"),
            languages=changes.get("languages"), description=changes.get("description"),
        ):
            raise HTTPException(500, "Update failed")
        staged_recipe.replace(recipe_path)
    with _recipe_cache_lock:
        _recipe_cache.pop(app_id, None)
    retired = []
    if visibility == "public" and creator_fp:
        retired = [item for item in dedupe_creator(
            history_store, community_store, APPS_DIR, creator_fp,
        ) if item != app_id]
    return {
        "app_id": app_id,
        "visibility": visibility,
        "retired_app_ids": retired,
        "history": _history_payload(request),
    }


@app.post("/api/history/delete-bulk")
def delete_history_bulk(payload: HistoryBulkDeletePayload, request: Request, tasks: BackgroundTasks):
    fp = _require_fingerprint(request)
    if len(payload.app_ids) > HISTORY_BULK_DELETE_MAX:
        raise HTTPException(400, "Too many app ids")
    ids = [app_id for app_id in payload.app_ids if app_id]
    removed, purged = _delete_history(fp, ids, payload.edit_tokens, tasks)
    failed = [key for key in payload.edit_tokens if key not in purged]
    return {"removed": removed, "purged": purged, "failed": failed, "history": _history_payload(request)}


@app.on_event("shutdown")
async def _shutdown_clients():
    global retention_task, push_task
    if push_task is not None:
        push_task.cancel()
        await asyncio.gather(push_task, return_exceptions=True)
        push_task = None
    if retention_task is not None:
        retention_task.cancel()
        await asyncio.gather(retention_task, return_exceptions=True)
        retention_task = None
    await asyncio.to_thread(_purge_expired_generated_apps)
    await distill_queue.stop()
    history_store.flush()
    await http_client.aclose()


def _load_recipe(app_id: str) -> dict:
    recipe_path = APPS_DIR / app_id / "recipe.json"
    if not recipe_path.exists():
        raise HTTPException(404, "App not found")
    stat = recipe_path.stat()
    cache_key = (str(recipe_path), stat.st_mtime_ns, stat.st_size)
    with _recipe_cache_lock:
        cached = _recipe_cache.get(app_id)
        if cached and cached.get("key") == cache_key:
            _recipe_cache.move_to_end(app_id)
            return deepcopy(cached["value"])
    value = json.loads(recipe_path.read_text())
    with _recipe_cache_lock:
        _recipe_cache[app_id] = {"key": cache_key, "value": value}
        _recipe_cache.move_to_end(app_id)
        while len(_recipe_cache) > RECIPE_CACHE_SIZE:
            _recipe_cache.popitem(last=False)
    return deepcopy(value)


# --- App Serving ---
DOWNLOAD_TYPES = {
    "windows": ("windows.zip", "application/zip"),
    "macos": ("macos.zip", "application/zip"),
    "linux": ("linux.tar.gz", "application/gzip"),
    "android": ("android.apk", "application/vnd.android.package-archive"),
    "android_fallback": ("android.zip", "application/zip"),
    "ios": ("ios.mobileconfig", "application/x-apple-aspen-config"),
}


@app.get("/a/{app_id}")
async def serve_download_page(app_id: str, request: Request):
    """Serve the download landing page.

    Visits are counted but never attached to the visitor's history —
    history is 'apps generated on this device' (see #67: market visitors
    were inheriting other people's apps, which also granted them
    device-ownership over apps they never built)."""
    app_dir = APPS_DIR / app_id
    recipe_path = app_dir / "recipe.json"
    if not recipe_path.exists():
        raise HTTPException(404, "App not found")
    history_store.record_visit(app_id, "landing")
    page_path = app_dir / "page.html"
    if page_path.exists():
        try:
            # Only the first 256 bytes carry the marker — reading the whole
            # page (hundreds of KB) on every cached hit was pure waste.
            with open(page_path, "rb") as handle:
                head = handle.read(256)
            page_ok = (
                page_path.stat().st_mtime_ns >= recipe_path.stat().st_mtime_ns
                and distiller.download_page_marker().encode("utf-8") in head
            )
        except Exception:
            page_ok = False
        if page_ok:
            return FileResponse(page_path, media_type="text/html; charset=utf-8")
    recipe = _load_recipe(app_id)
    await asyncio.to_thread(distiller._write_download_page, app_dir, recipe)
    if page_path.exists():
        return FileResponse(page_path, media_type="text/html; charset=utf-8")
    return HTMLResponse(await asyncio.to_thread(distiller.render_download_page, app_dir, recipe))


@app.api_route("/a/{app_id}/download/{platform}", methods=["GET", "HEAD"])
async def serve_download(app_id: str, platform: str, request: Request):
    """Download a platform-specific app package.

    Preference order:
      1. Public CDN URL recorded in ``recipe.downloads_cdn`` (302 redirect).
      2. Local file in ``generated/<app_id>/downloads/`` (FileResponse).
    """
    if platform not in DOWNLOAD_TYPES:
        raise HTTPException(400, f"Unsupported platform: {platform}")

    recipe = {}
    if (APPS_DIR / app_id / "recipe.json").exists():
        try:
            # mtime/size-keyed LRU — same freshness as a direct read, without
            # re-parsing the JSON on every download hit.
            recipe = _load_recipe(app_id)
        except Exception:
            recipe = {}

    downloads = APPS_DIR / app_id / "downloads"
    if platform in cloud_releases.FILES and recipe.get("managed_origin"):
        with closing(cloud_store.connect()) as db:
            published = cloud_releases.public_release(db, app_id, platform)
        if published:
            return RedirectResponse(f"/a/{app_id}/builds/{published['version']}/{platform}", status_code=302)
        raise HTTPException(404, "No published build for this platform")
    download_type = platform
    if platform == "android":
        artifact = android_download_filename(downloads, recipe)
        if not artifact:
            raise HTTPException(404, "Download not found")
        if artifact == "android.zip":
            download_type = "android_fallback"
    filename, media_type = DOWNLOAD_TYPES[download_type]
    filepath = downloads / filename
    cdn_url = (recipe.get("downloads_cdn") or {}).get(filename)
    def record(version):
        identity = _device_fingerprint(request) or _client_ip(request)
        if transfers.first_download(request, identity, app_id, platform, version):
            history_store.record_visit(app_id, f"download:{platform}")

    if cdn_url:
        record(cdn_url)
        # 302 keeps the URL hot-swappable if we later re-upload under the same key.
        return RedirectResponse(cdn_url, status_code=302)

    if not filepath.exists():
        raise HTTPException(404, "Download not found")
    name = recipe.get("name") or app_id
    dl_name = f"{name}-{platform}.{filename.split('.', 1)[1]}"
    response = transfers.package_response(request, filepath, media_type, dl_name)
    if response.status_code == 200 or response.headers.get("content-range", "").startswith("bytes 0-"):
        record(response.headers["etag"])
    return response


@app.get("/a/{app_id}/pwa")
async def serve_pwa(app_id: str):
    """Serve the PWA version (for Android install)."""
    pwa = APPS_DIR / app_id / "pwa.html"
    if not pwa.exists():
        raise HTTPException(404)
    history_store.record_visit(app_id, "pwa")
    return FileResponse(pwa, media_type="text/html; charset=utf-8")


@app.get("/a/{app_id}/manifest.json")
async def serve_manifest(app_id: str):
    manifest = APPS_DIR / app_id / "manifest.json"
    if not manifest.exists():
        raise HTTPException(404)
    return FileResponse(manifest, media_type="application/manifest+json")


# Hosted content must never outlive the update that replaced it: a creator who
# uploads a new file and reopens the app has to see the new file, not a copy the
# browser kept for an hour. Revalidating every request costs one conditional
# round-trip per asset and answers with a bodiless 304 while nothing changed.
_SITE_CACHE_CONTROL = "no-cache"


def _site_etag(path: Path) -> str:
    """Validator for a hosted file.

    Updates never rewrite a site in place — _write_updated_app stages the new
    tree and swaps the directory — so size + mtime changes whenever the bytes
    do, and hashing every asset on every request would double the I/O.
    """
    stat = path.stat()
    return f'"{stat.st_size:x}-{stat.st_mtime_ns:x}"'


def _matches_etag(request: Request, etag: str) -> bool:
    supplied = request.headers.get("if-none-match", "")
    if not supplied:
        return False
    if supplied.strip() == "*":
        return True
    return any(secrets.compare_digest(candidate.strip(), etag) for candidate in supplied.split(","))


@app.get("/a/{app_id}/site/{file_path:path}")
@app.get("/a/{app_id}/site")
async def serve_app_site(app_id: str, request: Request, file_path: str = ""):
    """Serve the hosted content of an HTML app.

    Path traversal is contained by resolve_site_file (resolved paths must stay
    inside ``generated/<app_id>/site``); directory requests fall back to
    index.html. Each hit records a visit so the 30-day retention sweep keeps
    actively-used apps alive.

    When SITE_PUBLIC_BASE_URL is configured, content is served from that
    isolated origin only: requests arriving on any other host (the API
    origin) are permanently redirected there — except calls from the site
    gateway itself, which proves itself with X-Site-Origin-Key. Uploaded
    pages must never execute same-origin with the API — hostile JS could
    otherwise invoke /api/* with the visitor's cookies attached (issue #20)."""
    site_base = config.site_public_base_url()
    if site_base:
        supplied_key = request.headers.get("x-site-origin-key", "")
        expected_key = config.site_origin_key()
        from_gateway = (
            bool(expected_key)
            and bool(supplied_key)
            and secrets.compare_digest(supplied_key, expected_key)
        )
        req_host = (request.headers.get("host") or "").lower()
        if not from_gateway and req_host and req_host != urlparse(site_base).netloc.lower():
            target = f"{site_base}/a/{app_id}/site" + (f"/{file_path}" if file_path else "")
            query = str(request.url.query)
            if query:
                target = f"{target}?{query}"
            return RedirectResponse(target, status_code=301)
    elif not config.site_allow_same_origin():
        # Fail closed (#238): without an isolated sandbox origin, uploaded JS
        # would run same-origin with the API and could read the device
        # fingerprint cookie AND localStorage edit tokens. Legacy same-origin
        # hosting now requires an explicit SITE_ALLOW_SAME_ORIGIN=1 opt-in.
        raise HTTPException(
            503,
            "Hosted HTML content requires SITE_PUBLIC_BASE_URL (isolated origin); "
            "set SITE_ALLOW_SAME_ORIGIN=1 to explicitly opt into legacy same-origin serving.",
        )
    site_dir = APPS_DIR / app_id / "site"
    if not site_dir.is_dir():
        raise HTTPException(404, "Site not found")
    path = html_site.resolve_site_file(site_dir, file_path)
    if path is None:
        raise HTTPException(404, "Site file not found")
    history_store.record_visit(app_id, "site")
    etag = _site_etag(path)
    if _matches_etag(request, etag):
        return Response(status_code=304, headers={"Cache-Control": _SITE_CACHE_CONTROL, "ETag": etag})
    if path.suffix.lower() in (".html", ".htm"):
        # Hosted HTML gets an app-grade viewport (edge-to-edge, no pinch zoom)
        # so installed Web Clips don't look like a browser page.
        patched = html_site.appify_index_html(path.read_bytes())
        return Response(
            patched,
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": _SITE_CACHE_CONTROL, "ETag": etag},
        )
    return FileResponse(
        path,
        media_type=html_site.mime_for(path),
        headers={"Cache-Control": _SITE_CACHE_CONTROL, "ETag": etag},
    )


@app.get("/a/{app_id}/sw.js")
async def serve_sw(app_id: str):
    sw = APPS_DIR / app_id / "sw.js"
    if not sw.exists():
        raise HTTPException(404)
    return FileResponse(sw, media_type="application/javascript")


@app.get("/a/{app_id}/icon.webp")
def serve_icon_preview(app_id: str, request: Request):
    return thumbnail_response(APPS_DIR / app_id / "icon.png", request)


@app.get("/a/{app_id}/icon.png")
async def serve_icon(app_id: str):
    """Serve the app's high-resolution icon (used by download page, PWA manifest, etc.)."""
    icon = APPS_DIR / app_id / "icon.png"
    if not icon.exists():
        raise HTTPException(404)
    return FileResponse(icon, media_type="image/png")


@app.get("/a/{app_id}/about/{img_name}")
async def serve_about_image(app_id: str, img_name: str):
    """Creator-uploaded about-fold images. Names are server-generated
    (about-N.webp); anything else is rejected before touching the FS."""
    if not re.fullmatch(r"about-[1-3]\.webp", img_name or ""):
        raise HTTPException(404)
    img = APPS_DIR / app_id / img_name
    if not img.exists():
        raise HTTPException(404)
    return FileResponse(img, media_type="image/webp")


@app.api_route("/a/{app_id}/proxy", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
@app.api_route("/a/{app_id}/proxy/{proxied_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
async def proxy_app(app_id: str, proxied_path: str = ""):
    """Legacy reverse-proxy endpoint, fully removed.

    Earlier PWA shells iframed this route, which forced every target-site
    resource to transit our origin server. New builds load the target URL
    directly. Kept as a stable 410 so any cached/QR-shared link gets a
    deterministic response instead of a 404 chain or accidental revival.

    The 410 itself ships with a long Cache-Control so CDNs (Cloudflare etc.)
    will absorb scanner / botnet traffic at the edge without ever touching
    the origin. 24h is plenty — the route will never come back.
    """
    return JSONResponse(
        {"detail": "Proxy route permanently removed."},
        status_code=410,
        headers={
            "Cache-Control": "public, max-age=86400, s-maxage=86400",
            "CDN-Cache-Control": "public, max-age=86400",
        },
    )


@app.api_route("/a/{app_id}/launch", methods=["GET", "HEAD"])
async def launch_web_clip(app_id: str):
    """Dynamic launcher for installed iOS Web Clips.
    The mobileconfig's WebClip URL points here, so when the user taps the home
    screen icon, iOS opens this endpoint which 302-redirects to the recipe's
    current target. Update the target via PATCH /api/app/{id}/url and every
    subsequent tap loads the new URL — no re-install needed.

    Cached at the edge for ``LAUNCH_CACHE_MAX_AGE`` seconds (default 60s) so a
    swarm of taps doesn't all hit the origin. Hot-swaps via PATCH eagerly
    purge the cache when CLOUDFLARE_API_TOKEN is set; otherwise users see the
    new URL once the TTL expires.
    """
    recipe = _load_recipe(app_id)
    target = recipe.get("url")
    if not target:
        raise HTTPException(500, "Recipe has no target URL")
    history_store.record_visit(app_id, "launch")
    max_age = config.launch_cache_max_age()
    headers = {}
    if max_age > 0:
        # CDN-Cache-Control is honoured by Cloudflare/Fastly even when the
        # client-side Cache-Control would otherwise inhibit caching.
        headers["Cache-Control"] = f"public, max-age={max_age}, s-maxage={max_age}"
        headers["CDN-Cache-Control"] = f"public, max-age={max_age}"
    return RedirectResponse(target, status_code=302, headers=headers)


@app.api_route("/a/{app_id}/install", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_ios_install(app_id: str):
    """Legacy compatibility route.

    iOS install guidance now lives on the main download page, so keep this
    route only as a stable entrypoint for old shared links and QR codes.
    """
    recipe_path = APPS_DIR / app_id / "recipe.json"
    if not recipe_path.exists():
        raise HTTPException(404, "App not found")
    history_store.record_visit(app_id, "install")
    return RedirectResponse(url=f"/a/{app_id}", status_code=307)


# --- Static frontend ---
static_frontend = StaticFiles(directory=str(ROOT), html=True)


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
@app.api_route("/index.html", methods=["GET", "HEAD"], include_in_schema=False)
@app.api_route(_WEBTOAPP_PATH.rstrip("/"), methods=["GET", "HEAD"], include_in_schema=False)
async def redirect_to_webtoapp(request: Request):
    target = _WEBTOAPP_PATH
    if request.url.query:
        target += "?" + request.url.query
    return RedirectResponse(target, status_code=307, headers={"Cache-Control": "no-store"})


@app.api_route(_WEBTOAPP_PATH, methods=["GET", "HEAD"], include_in_schema=False)
async def serve_webtoapp(request: Request):
    return await static_frontend.get_response("index.html", request.scope)


from server.cloud import router as cloud_router

from server.cloud_runtime import router as runtime_router

app.include_router(cloud_router)
app.include_router(runtime_router)
from server import cloud_messages
app.include_router(cloud_messages.router)
from server.cloud_operations import router as operations_router
app.include_router(operations_router)
app.mount("/", static_frontend, name="static")
