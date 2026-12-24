"""
Distillation Engine — Generates platform-specific app packages with icons.
Each platform gets a real, installable, few-KB launcher with proper app icon.
"""

import hashlib
import html
import json
import re
import shlex
import uuid
import secrets
import zipfile
import tarfile
import tempfile
import time
import struct
import base64
import io
import zlib
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, as_completed, wait
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse, urljoin
from PIL import Image, ImageOps, UnidentifiedImageError
from server.engine.page_strings import download_page_translations, pwa_translations
from server import config
from server.logging_util import log_event
from server.engine.apk_builder import ApkBuilder
from server.engine import mobileconfig_signer, managed_desktop
from server.engine.cache import html_cache, icon_cache, icon_miss_cache
from server.icon_urls import app_icon_url
from server.engine.storage import r2_storage
from server import html_site
from server.languages import normalize_languages
from server.htmlmeta import parse_html_metadata
from server.logging_util import log_event
from server.net import fetch_public_url_bytes


# Compiled WKWebView helper shipped inside every macos.zip (see
# macos_template/ for source + build.sh). The Linux build server cannot
# cross-compile macOS binaries, so the ad-hoc-signed universal binary is
# committed next to its source and packed verbatim.
_MACOS_TEMPLATE_DIR = Path(__file__).parent / "macos_template"
_MACOS_HELPER_NAME = "wta_webview"

# Standalone-window runtime for the macOS .app launcher: a tiny JXA script that
# opens the target URL in a real WKWebView window using only system frameworks —
# no bundled binaries, nothing to codesign. Kept as a static string so the
# shipped file is byte-identical to what is tested locally. The launcher feeds
# it WTA_URL / WTA_NAME / WTA_ICON through the environment.
_MACOS_WEBVIEW_APP_JS = """\
ObjC.import('Cocoa');
ObjC.import('WebKit');

(function () {
  var env = $.NSProcessInfo.processInfo.environment;
  function envStr(key) { var v = env.objectForKey(key); return v ? v.js : ''; }
  var url = envStr('WTA_URL');
  var name = envStr('WTA_NAME') || 'App';
  var iconPath = envStr('WTA_ICON');
  if (!/^https:\\/\\//i.test(url)) {
    // App Transport Security blocks plain-http loads inside WKWebView; exit
    // non-zero so the shell launcher falls back to browser app mode.
    throw new Error('WTA: embedded WebView requires an https target');
  }
  var app = $.NSApplication.sharedApplication;
  app.setActivationPolicy(0); // regular app: own dock icon + menu bar presence
  app.activateIgnoringOtherApps(true);
  if (iconPath) {
    var img = $.NSImage.alloc.initWithContentsOfFile(iconPath);
    if (img && !img.isNil()) { app.setApplicationIconImage(img); }
  }
  var W = 1280;
  var H = 800;
  var frame = $.NSMakeRect(0, 0, W, H);
  var win = $.NSWindow.alloc.initWithContentRectStyleMaskBackingDefer(frame, 15, 2, false);
  win.setTitle(name);
  var screen = $.NSScreen.mainScreen.frame;
  var x = screen.origin.x + (screen.size.width - W) / 2;
  var y = screen.origin.y + (screen.size.height - H) / 2;
  win.setFrameDisplay($.NSMakeRect(x, y, W, H), true);
  var config = $.WKWebViewConfiguration.alloc.init;
  config.applicationNameForUserAgent = 'Safari/605.1.15';
  var wv = $.WKWebView.alloc.initWithFrameConfiguration(frame, config);
  wv.allowsBackForwardNavigationGestures = true;
  win.contentView = wv;
  // Quit the whole app when the window closes. NSWindow does not retain its
  // delegate, so the instance must stay alive in this scope while run() spins.
  ObjC.registerSubclass({
    name: 'WTALauncherDelegate',
    methods: {
      'windowWillClose:': {
        types: ['void', ['id']],
        implementation: function () { $.NSApp.terminate(null); }
      }
    }
  });
  var delegate = $.WTALauncherDelegate.alloc.init;
  win.setDelegate(delegate);
  var request = $.NSURLRequest.requestWithURLCachePolicyTimeoutInterval(
    $.NSURL.URLWithString(url), $.NSURLRequestReloadIgnoringLocalCacheData, 60);
  wv.loadRequest(request);
  win.makeKeyAndOrderFront(null);
  app.run();
})();
"""


def _esc(value) -> str:
    """HTML-escape a user-controlled value for text/attribute contexts."""
    return html.escape(str(value or ""), quote=True)


def _safe_url(value) -> str:
    """Absolute http(s) URL only — anything else degrades to '#'."""
    try:
        parsed = urlparse(str(value or "").strip())
    except Exception:
        return "#"
    if parsed.scheme.lower() in ("http", "https") and parsed.netloc:
        return str(value).strip()
    return "#"


def _safe_color(value, default="#7c3aed") -> str:
    v = str(value or "").strip()
    return v if re.fullmatch(r"#[0-9A-Fa-f]{3,8}", v) else default


def _js_literal(value) -> str:
    """JSON-encoded JS string literal; '<' is escaped so the value can never
    close the surrounding <script> tag."""
    return json.dumps(str(value or ""), ensure_ascii=False).replace("<", "\\u003c")


def _csp_meta(script_body: str, extra: str = "", self_scripts: bool = False, self_styles: bool = False) -> str:
    """Hash-pinned CSP meta tag: only the exact inline script body we emit may
    execute — injected scripts, javascript: URLs and inline handlers die here.
    ``self_scripts`` additionally allows same-origin <script src> files
    (the download page loads /js/mdmini.js + /js/community.js)."""
    digest = base64.b64encode(hashlib.sha256(script_body.encode("utf-8")).digest()).decode("ascii")
    script_src = f"script-src 'sha256-{digest}'" + (" 'self'" if self_scripts else "")
    style_src = "style-src 'unsafe-inline' https://fonts.googleapis.com" + (" 'self'" if self_styles else "")
    policy = (
        "default-src 'self'; img-src 'self' data: https:; "
        f"{style_src}; "
        "font-src 'self' https://fonts.gstatic.com; "
        f"{script_src}; connect-src 'self' http: https:; "
        "object-src 'none'; base-uri 'none'; form-action 'none'"
    )
    if extra:
        policy += "; " + extra
    return f'<meta http-equiv="Content-Security-Policy" content="{policy}">'


# --- build-artifact contexts (name/url flow into zip entries, batch files,
# plist XML, shell scripts — each needs its own escaping) ---

def _safe_fs_name(value, default="app") -> str:
    """Name for archive entries and generated files: strips separators,
    traversal, drive letters and shell/cmd metacharacters."""
    v = re.sub(r'[\\/:*?"<>|$`\'\[\]\x00-\x1f]', "_", str(value or "")).strip(" .")
    if not v or v in (".", ".."):
        v = default
    return v[:80]


def _xml_esc(value) -> str:
    """Text-node escaping for plist/mobileconfig XML."""
    return html.escape(str(value or ""), quote=False)


def _bat_line(value) -> str:
    """Unquoted batch text (e.g. title): cmd metacharacters neutralized."""
    return re.sub(r'[\x00-\x1f&|<>%^"\']', "_", str(value or ""))[:120]


def _bat_set(value) -> str:
    """Value inside set "X=...": % doubles (batch expansion), " and ! die,
    newlines flatten — & | < > ^ are already inert inside the quotes."""
    v = str(value or "").replace("\r", " ").replace("\n", " ").replace('"', "").replace("!", "")
    return v.replace("%", "%%")


def _sh_dq(value) -> str:
    """Value inside shell double quotes (possibly nested in a single-quoted
    arg): $ ` " \\ ! ' and newlines die."""
    return re.sub(r"[\x00-\x1f\"'$`\\!]", "", str(value or ""))


def _desk_line(value) -> str:
    """Single-line value for .desktop entries — control characters removed."""
    return re.sub(r"[\x00-\x1f]", "", str(value or ""))


def _bundle_id_part(value, default="app") -> str:
    v = re.sub(r"[^A-Za-z0-9-]", "", str(value or ""))
    return v or default


def android_download_filename(downloads: Path, recipe: dict) -> Optional[str]:
    if "android" in (recipe.get("platform_errors") or {}):
        return None
    android = recipe.get("android")
    if not isinstance(android, dict):
        android = {}
    cdn = recipe.get("downloads_cdn") or {}
    if android.get("apk") is True:
        candidates = ("android.apk",)
    elif android.get("fallback") is True:
        candidates = ("android.zip",)
    else:
        candidates = ("android.apk", "android.zip")
    return next((name for name in candidates if cdn.get(name) or (downloads / name).is_file()), None)


_HOMEPAGE_PATH = Path(__file__).resolve().parents[2] / "index.html"
_SHARED_UI_ASSETS = ("/js/theme.js", "/css/theme.css", "/js/motion.js", "/css/motion.css", "/js/ui.js")


@lru_cache(maxsize=2)
def _read_homepage_assets(path: Path, _revision: tuple[int, int, int]) -> tuple[str, ...]:
    page = parse_html_metadata(path.read_text(encoding="utf-8"))
    urls = (*page.script_srcs, *(link["href"] for link in page.link_attrs_by_rel("stylesheet")))
    references = {url.partition("?")[0]: url for url in urls}
    return tuple(references.get(asset, asset) for asset in _SHARED_UI_ASSETS)


def _homepage_ui_assets() -> tuple[str, ...]:
    try:
        stat = _HOMEPAGE_PATH.stat()
        return _read_homepage_assets(_HOMEPAGE_PATH, (stat.st_ino, stat.st_mtime_ns, stat.st_size))
    except OSError:
        return _SHARED_UI_ASSETS


class Distiller:
    DOWNLOAD_PAGE_VERSION = "v23-download"

    @classmethod
    def download_page_marker(cls, assets: Optional[tuple[str, ...]] = None) -> str:
        assets = assets if assets is not None else _homepage_ui_assets()
        revision = hashlib.sha256("\n".join(assets).encode()).hexdigest()[:12]
        return f"<!-- WebToAppDownloadPage:{cls.DOWNLOAD_PAGE_VERSION}:{revision} -->"

    _ANDROID_PACKAGE_PART_RE = re.compile(r"[^a-z0-9_]")
    _ANDROID_VERSION_NAME_RE = re.compile(r"[^0-9A-Za-z._-]")
    _DATA_URL_RE = re.compile(r"^data:(?P<mime>[^;,]+)?(?:;charset=[^;,]+)?;base64,(?P<data>.+)$", re.I | re.S)
    _FEATURE_DOWNLOAD_DIR_VALUES = {"public_downloads", "app_folder"}
    _FEATURE_PERMISSION_VALUES = {"prompt", "deny"}

    def create_recipe(self, app_id, url, name, color, display, orientation, options,
                      source_type="url", content_hash=None):
        clean_name = name or url.split("//")[-1].split("/")[0].replace("www.", "")
        version_code = self._android_version_code(app_id, options)
        version_name = self._android_version_name(options)
        package_prefix = self._android_package_prefix(options)
        feature_options = self._feature_options(options)
        recipe = {
            "id": app_id, "url": url, "name": clean_name,
            "color": color, "display": display, "orientation": orientation,
            "source_type": source_type or "url",
            "android_version_code": version_code,
            "android_version_name": version_name,
            "android_package_prefix": package_prefix,
            "visibility": self._visibility(options),
            **self.publication_metadata(options),
            "_about_text": self._about_text(options),
            "_about_images": self._about_images(options),
            "_custom_icon_data_url": self._custom_icon_data_url(options),
            "custom_icon_uploaded": bool(self._custom_icon_data_url(options)),
            "edit_token": self._edit_token(app_id),
            "options": feature_options,
        }
        if recipe["source_type"] == "html":
            recipe["content_hash"] = content_hash or ""
        return recipe

    def _edit_token(self, app_id):
        """Secret token gating URL hot-swaps for this app. Stable per app_id:
        we reuse the existing token on rebuild so the original creator keeps
        control, and only mint a fresh one for a brand-new app."""
        recipe_path = self._generated_root() / app_id / "recipe.json"
        try:
            existing = json.loads(recipe_path.read_text()).get("edit_token")
            if isinstance(existing, str) and existing:
                return existing
        except Exception:
            pass
        return secrets.token_urlsafe(24)

    def _android_version_code(self, app_id, options):
        raw = options.get("android-version-code")
        if raw in (None, ""):
            raw = options.get("android_version_code")
        if raw in (None, ""):
            return self._next_android_version_code(app_id)
        try:
            value = int(str(raw).strip())
        except Exception:
            return self._next_android_version_code(app_id)
        return max(1, value)

    def _generated_root(self):
        return Path(__file__).resolve().parents[2] / "generated"

    def _next_android_version_code(self, app_id):
        recipe_path = self._generated_root() / app_id / "recipe.json"
        if not recipe_path.exists():
            return 1
        try:
            recipe = json.loads(recipe_path.read_text())
            prior = int(recipe.get("android_version_code", 0))
            return max(1, prior + 1)
        except Exception:
            return 1

    def _android_version_name(self, options):
        raw = options.get("android-version-name") or options.get("android_version_name") or "1.0.0"
        cleaned = self._ANDROID_VERSION_NAME_RE.sub("", str(raw).strip())
        cleaned = cleaned.strip(".-_")
        return cleaned or "1.0.0"

    def _android_package_prefix(self, options):
        raw = (
            options.get("android-package-prefix")
            or options.get("android_package_prefix")
            or config.android_package_prefix()
        )
        parts = []
        for chunk in str(raw or "").lower().split("."):
            token = self._ANDROID_PACKAGE_PART_RE.sub("", chunk)
            if not token:
                continue
            if token[0].isdigit():
                token = f"p{token}"
            parts.append(token)
        if len(parts) < 2:
            return "com.webtoapp"
        return ".".join(parts)

    def _custom_icon_data_url(self, options):
        raw = options.get("custom-icon-data-url") or options.get("custom_icon_data_url") or ""
        return str(raw).strip()

    ABOUT_MAX_TEXT = 2000
    ABOUT_MAX_IMAGES = 3
    ABOUT_RAW_IMAGES = 6
    ABOUT_IMAGE_LIMIT = 800 * 1024
    ABOUT_RAW_LIMIT = 10 * 1024 * 1024
    ABOUT_MAX_PIXELS = 40_000_000  # decompression-bomb guard

    def _about_text(self, options):
        """None when the key is absent (rebuild keeps the stored text)."""
        if "about-text" not in options and "about_text" not in options:
            return None
        raw = options.get("about-text") or options.get("about_text") or ""
        return str(raw).replace("\r\n", "\n").replace("\r", "\n").strip()[: self.ABOUT_MAX_TEXT]

    def _about_images(self, options):
        """None when absent (rebuild keeps stored images); [] clears."""
        if "about-images" not in options and "about_images" not in options:
            return None
        raw = options.get("about-images") or options.get("about_images") or []
        if not isinstance(raw, (list, tuple)):
            return []
        # Bound the raw list so a huge array can't burn decode time; the
        # real 3-image cap applies to *valid* images inside _resolve_about.
        return [str(item) for item in raw][: self.ABOUT_RAW_IMAGES]

    def _about_image_to_webp(self, data_url):
        """Decode one data-URL image and re-encode as WebP capped at 800KB.

        Pillow re-encodes raw pixels, so EXIF blobs, polyglot payloads and
        scriptable wrappers die at the decode step. Oversized images are
        downscaled/quality-stepped until they fit — near-lossless WebP q90
        first, shrinking dimensions only while the output stays over the cap.
        """
        try:
            header, _, b64 = str(data_url or "").partition(",")
            if not header.lower().startswith("data:image/") or not b64:
                return None
            raw = base64.b64decode(b64, validate=True)
        except Exception:
            return None
        if not raw or len(raw) > self.ABOUT_RAW_LIMIT:
            return None
        try:
            with Image.open(io.BytesIO(raw)) as im:
                im.load()
        except (UnidentifiedImageError, OSError, ValueError):
            return None
        if im.width * im.height > self.ABOUT_MAX_PIXELS:
            return None
        im = ImageOps.exif_transpose(im)
        has_alpha = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
        im = im.convert("RGBA" if has_alpha else "RGB")
        side = 2048
        quality = 90
        while True:
            work = im
            if max(work.size) > side:
                ratio = side / max(work.size)
                work = im.resize(
                    (max(1, round(im.width * ratio)), max(1, round(im.height * ratio))),
                    Image.Resampling.LANCZOS,
                )
            out = io.BytesIO()
            # method=4: ~3-5x faster than the slowest setting (method=6) for a
            # negligible size delta at q90; the retry loop can run up to 5
            # passes per image, so the encoder speed compounds.
            work.save(out, format="WEBP", quality=quality, method=4)
            blob = out.getvalue()
            if len(blob) <= self.ABOUT_IMAGE_LIMIT:
                return blob
            if side > 640:
                side //= 2
            elif quality > 60:
                quality -= 15
            else:
                return None

    def _resolve_about(self, app_dir, text_opt, images_opt):
        """Merge this build's about options with whatever the stored recipe
        already had. ``None`` = key absent → keep prior value; explicit
        value (including empty) replaces it. Image files live next to
        recipe.json under fixed server-generated names."""
        prev = {}
        rp = Path(app_dir) / "recipe.json"
        if rp.exists():
            try:
                prev = (json.loads(rp.read_text()).get("about") or {})
            except Exception:
                prev = {}
        text = prev.get("text", "") if text_opt is None else text_opt
        images = [n for n in (prev.get("images") or [])
                  if re.fullmatch(r"about-\d\.webp", str(n))]
        if images_opt is not None:
            for name in images:
                try:
                    (Path(app_dir) / name).unlink(missing_ok=True)
                except Exception:
                    pass
            images = []
            for data_url in images_opt:
                if len(images) >= self.ABOUT_MAX_IMAGES:
                    break
                blob = self._about_image_to_webp(data_url)
                if not blob:
                    continue
                name = f"about-{len(images) + 1}.webp"
                (Path(app_dir) / name).write_bytes(blob)
                images.append(name)
        return {"text": str(text or "").strip(), "images": images}

    def _visibility(self, options):
        raw = str(options.get("visibility") or "private").strip().lower()
        return raw if raw in ("public", "private") else "private"

    def publication_metadata(self, options):
        return {
            "tags": self._tags(options),
            "languages": self._languages(options),
            "description": self._description(options),
        }

    def _tags(self, options):
        raw = options.get("tags")
        if isinstance(raw, str):
            raw = [part.strip() for part in raw.split(",")]
        if not isinstance(raw, (list, tuple)):
            return []
        cleaned = []
        seen = set()
        for tag in raw:
            value = re.sub(r"\s+", " ", str(tag or "").strip())[:24]
            if value and value.lower() not in seen:
                seen.add(value.lower())
                cleaned.append(value)
        return cleaned[:5]

    def _languages(self, options):
        raw = options.get("languages")
        if raw is None:
            raw = [options.get("language")] if options.get("language") else []
        return normalize_languages(raw)

    def _description(self, options):
        raw = str(options.get("description") or "").strip()
        raw = re.sub(r"\s+", " ", raw)
        return raw[:80]

    def _feature_options(self, options):
        raw = options or {}
        normalized = {
            "feature-immersive-fullscreen": bool(
                raw.get("feature-immersive-fullscreen") or raw.get("feature_immersive_fullscreen")
            ),
            "feature-desktop-mode": bool(
                raw.get("feature-desktop-mode") or raw.get("feature_desktop_mode")
            ),
        }
        # Desktop browser-app shells (Windows .bat, Linux .desktop) honor
        # Chromium's --window-size / --start-maximized flags. Each OS gets its
        # own namespaced keys so a kiosk-style Linux box and a Windows laptop
        # can be sized independently.
        for prefix in ("windows", "linux"):
            width = self._window_dimension(raw, prefix, "width")
            height = self._window_dimension(raw, prefix, "height")
            normalized[f"{prefix}-window-width"] = width
            normalized[f"{prefix}-window-height"] = height
            normalized[f"{prefix}-window-maximized"] = bool(
                raw.get(f"{prefix}-window-maximized") or raw.get(f"{prefix}_window_maximized")
            )
        return normalized

    _WINDOW_MIN_PX = 320
    _WINDOW_MAX_PX = 7680

    def _window_dimension(self, raw_options, prefix, key):
        """Parse a namespaced window dimension (px) or return None when unset.

        Accepts both dash and underscore spellings. Out-of-range values are
        clamped; garbage yields None (= today's behavior, no flag emitted),
        so old/empty option payloads produce byte-identical launchers.
        """
        raw = raw_options if isinstance(raw_options, dict) else {}
        for variant in (f"{prefix}-window-{key}", f"{prefix}_window_{key}"):
            value = raw.get(variant)
            if value in (None, ""):
                continue
            try:
                parsed = int(str(value).strip())
            except (TypeError, ValueError):
                continue
            return max(self._WINDOW_MIN_PX, min(self._WINDOW_MAX_PX, parsed))
        return None

    def _desktop_window_flags(self, opts, prefix):
        """Chromium app-mode flags for a desktop shell, or "" when default.

        Maximized wins over an explicit size (the two contradict each other).
        Dimensions are re-parsed (not just read) so direct builder calls with
        raw user payloads behave exactly like the normalized recipe path.
        The size is only a suggestion: Chromium may restore the last session's
        window instead — the UI copy says so.
        """
        raw = opts if isinstance(opts, dict) else {}
        if raw.get(f"{prefix}-window-maximized") or raw.get(f"{prefix}_window_maximized"):
            return " --start-maximized"
        width = self._window_dimension(raw, prefix, "width")
        height = self._window_dimension(raw, prefix, "height")
        if width is not None and height is not None:
            return f" --window-size={width},{height}"
        return ""

    def _feature_flag(self, raw_options, *keys, default=False):
        raw = raw_options if isinstance(raw_options, dict) else {}
        for key in keys:
            if key in raw:
                return bool(raw.get(key))
        return default

    def write_app_files(
        self,
        app_dir: Path,
        recipe: dict,
        base_url: Optional[str] = None,
        progress_cb: Optional[Callable[[str, Optional[dict]], None]] = None,
        *,
        updating: bool = False,
    ) -> dict:
        def report(stage: str, extra: Optional[dict] = None):
            if progress_cb:
                try:
                    progress_cb(stage, extra)
                except Exception:
                    pass

        app_dir.mkdir(parents=True, exist_ok=True)
        dl = app_dir / "downloads"
        dl.mkdir(exist_ok=True)

        stored_recipe = dict(recipe)
        stored_recipe.pop("_custom_icon_data_url", None)
        about_text_opt = stored_recipe.pop("_about_text", None)
        about_images_opt = stored_recipe.pop("_about_images", None)
        stored_recipe["about"] = self._resolve_about(
            app_dir, about_text_opt, about_images_opt)
        recipe["about"] = stored_recipe["about"]  # the render below reads the caller's dict

        report("fetching_icon")
        icon_path = app_dir / "icon.png"
        if updating:
            icon_png = self._fetch_icon(recipe, site_dir=app_dir / "site")
            if not icon_png and icon_path.is_file():
                icon_png = icon_path.read_bytes()
        else:
            icon_png = self._fetch_icon(recipe)
        if icon_png:
            icon_path.write_bytes(icon_png)

        report("writing_shell")
        direct_url = recipe["url"]
        self._write_pwa_files(app_dir, recipe, direct_url)

        ios_meta = {"signed": False, "dynamic_url": False}
        android_meta = {"apk": False, "fallback": False}
        platform_errors = {}

        def entry(platform):
            if not recipe.get("managed_origin"):
                return direct_url
            return (f"{recipe['managed_origin']}/a/{recipe['id']}/runtime"
                    f"?platform={platform}&version={recipe['android_version_code']}")

        def build_windows():
            if recipe.get("managed_origin"):
                managed_desktop.package(dl, "windows", recipe, icon_png)
                return "windows", None
            self._build_windows(dl, recipe, icon_png, entry("windows"))
            return "windows", None

        def build_macos():
            self._build_macos(dl, recipe, icon_png, direct_url)
            return "macos", None

        def build_linux():
            if recipe.get("managed_origin"):
                managed_desktop.package(dl, "linux", recipe, icon_png)
                return "linux", None
            self._build_linux(dl, recipe, icon_png, entry("linux"))
            return "linux", None

        def build_ios():
            meta = self._build_ios(dl, recipe, icon_png, base_url)
            return "ios", meta

        def build_android():
            meta = self._build_android(dl, recipe, icon_png, entry("android"))
            return "android", meta

        builders = {
            "windows": build_windows,
            "macos": build_macos,
            "linux": build_linux,
            "ios": build_ios,
            "android": build_android,
        }
        platform_status = {name: "pending" for name in builders}
        report("building_platforms", {
            "platforms": list(builders),
            "platform_status": dict(platform_status),
            "done": 0,
            "total": len(builders),
        })
        max_workers = max(1, min(len(builders), int(config.build_parallelism() or 1)))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(fn): name for name, fn in builders.items()}
            for future in as_completed(futures):
                name = futures[future]
                try:
                    platform_name, meta = future.result()
                    if platform_name == "ios" and isinstance(meta, dict):
                        ios_meta = meta
                    elif platform_name == "android" and isinstance(meta, dict):
                        android_meta = meta
                    platform_status[name] = "done"
                    report("platform_done", {
                        "platform": platform_name,
                        "meta": meta or {},
                        "platform_status": dict(platform_status),
                        "done": sum(1 for v in platform_status.values() if v == "done"),
                        "total": len(builders),
                    })
                except Exception as exc:
                    platform_errors[name] = str(exc)
                    platform_status[name] = "error"
                    log_event("platform_build_failed", platform=name, error=str(exc), app_id=recipe.get("id"))
                    report("platform_error", {
                        "platform": name,
                        "error": str(exc),
                        "platform_status": dict(platform_status),
                        "done": sum(1 for v in platform_status.values() if v in {"done", "error"}),
                        "total": len(builders),
                    })

        if updating and platform_errors:
            raise RuntimeError(f"Update failed for {', '.join(sorted(platform_errors))}.")
        report("uploading_cdn")
        cdn_prefix = recipe.get("id") or app_dir.name
        if updating:
            cdn_prefix = f"{cdn_prefix}/releases/{recipe['android_version_code']}"
        cdn_downloads = self._upload_downloads_to_cdn(cdn_prefix, dl)
        if cdn_downloads:
            stored_recipe["downloads_cdn"] = cdn_downloads
            recipe["downloads_cdn"] = cdn_downloads

        stored_recipe["android"] = android_meta
        if platform_errors:
            stored_recipe["platform_errors"] = platform_errors
        (app_dir / "recipe.json").write_text(json.dumps(stored_recipe, ensure_ascii=False, indent=2))
        self._write_download_page(app_dir, stored_recipe)
        report("done", {"android": android_meta, "ios": ios_meta})

        return {
            "ios": ios_meta,
            "android": android_meta,
            "runtime_url": direct_url,
            "downloads_cdn": cdn_downloads,
            "platform_errors": platform_errors,
        }

    def _upload_downloads_to_cdn(self, app_id: str, downloads_dir: Path) -> dict:
        """Push every file in ``downloads/`` to R2. Failures are non-fatal:
        we keep the local files so the endpoint can still serve via
        FileResponse. Per-file failures inside upload_app_downloads no longer
        discard the URLs that DID upload — partial results are kept."""
        if not r2_storage.configured:
            return {}
        try:
            return r2_storage.upload_app_downloads(app_id, downloads_dir)
        except Exception as exc:  # noqa: BLE001 - network/storage errors are non-fatal
            log_event("cdn_upload_failed", app_id=app_id, error=str(exc))
            return {}

    # ===== Icon Fetching =====
    USER_AGENT = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )

    def _fetch_icon(self, recipe, site_dir=None):
        custom_icon = self._custom_icon_png(recipe.get("_custom_icon_data_url"))
        if custom_icon:
            return custom_icon
        if recipe.get("source_type") == "html":
            return self._local_site_icon(recipe, site_dir)
        url = recipe["url"]
        host = urlparse(url).netloc.lower()
        cache_key = f"icon:{host}"
        cached = icon_cache.get(cache_key)
        if cached:
            return cached
        if icon_miss_cache.get(cache_key) is not None:
            # Recent sweep found nothing usable — skip re-fetching for ~60s.
            return None
        candidates = self._collect_icon_candidates(url)
        best = self._choose_best_icon(candidates)
        if best:
            icon_cache.set(cache_key, best)
            return best
        icon_miss_cache.set(cache_key, b"")
        return None

    def _local_site_icon(self, recipe, site_dir=None):
        """Favicon extracted from the staged HTML bundle (PNG or ICO -> PNG)."""
        site_dir = site_dir if site_dir is not None else self._generated_root() / recipe["id"] / "site"
        if not site_dir.is_dir():
            return None
        meta = html_site.extract_site_meta(site_dir)
        raw = meta.get("icon_png")
        if not raw:
            return None
        return self._normalize_to_png(raw)

    def _custom_icon_png(self, data_url):
        if not data_url:
            return None
        match = self._DATA_URL_RE.match(str(data_url))
        if not match:
            return None
        try:
            raw = base64.b64decode(match.group("data"), validate=False)
        except Exception:
            return None
        return self._normalize_uploaded_icon(raw)

    def _normalize_uploaded_icon(self, raw_bytes):
        try:
            with Image.open(io.BytesIO(raw_bytes)) as image:
                frame = ImageOps.exif_transpose(image).convert("RGBA")
                # Cover the square rather than fit inside it. thumbnail() only
                # ever shrinks, so a 32px upload stayed 32px and was pasted into
                # the middle of a clear 512px canvas — 0.4% of the tile, which
                # every platform then masks down to a dot in an empty square
                # (issue #313). Centre-cropping a wide picture is the same
                # trade-off every app-icon pipeline makes.
                scale = max(512 / frame.width, 512 / frame.height)
                covered = frame.resize(
                    (max(1, round(frame.width * scale)), max(1, round(frame.height * scale))),
                    Image.Resampling.LANCZOS,
                )
                canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
                canvas.paste(
                    covered,
                    ((512 - covered.width) // 2, (512 - covered.height) // 2),
                    covered,
                )
                out = io.BytesIO()
                canvas.save(out, format="PNG")
                return out.getvalue()
        except (UnidentifiedImageError, OSError, ValueError):
            return None

    def _fetch_url_bytes(self, url, timeout=8, use_cache=False):
        cache_key = None
        if use_cache:
            cache_key = f"bytes:{url}"
            cached = html_cache.get(cache_key)
            if cached is not None:
                return cached
        try:
            data = fetch_public_url_bytes(
                url,
                timeout=timeout,
                headers={"User-Agent": self.USER_AGENT},
                max_bytes=config.outbound_response_max_bytes(),
                max_redirects=config.outbound_redirect_limit(),
            )
            if use_cache and cache_key and data is not None:
                html_cache.set(cache_key, data)
            return data
        except Exception:
            pass
        return None

    def _collect_icon_candidates(self, page_url, doc=None, *, deadline=None):
        scored = []
        parsed = urlparse(page_url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        if doc is None:
            html_bytes = self._fetch_url_bytes(page_url, timeout=10, use_cache=True)
            if html_bytes:
                doc = parse_html_metadata(html_bytes.decode("utf-8", errors="ignore"))

        if doc is not None:
            for attrs in doc.link_attrs_by_rel("apple-touch-icon", "apple-touch-icon-precomposed"):
                href = attrs.get("href", "").strip()
                if not href:
                    continue
                size = self._extract_sizes_value(attrs.get("sizes", ""))
                scored.append((1000 + size, urljoin(page_url, href)))

            for attrs in doc.link_attrs_by_rel("icon"):
                href = attrs.get("href", "").strip()
                if not href:
                    continue
                size = self._extract_sizes_value(attrs.get("sizes", ""))
                bonus = 50 if href.lower().endswith(".png") else 0
                scored.append((500 + size + bonus, urljoin(page_url, href)))

            for attrs in doc.link_attrs_by_rel("manifest"):
                timeout = 6
                if deadline is not None:
                    timeout = min(1.0, deadline - time.monotonic() - 2.0)
                    if timeout <= 0:
                        break
                manifest_href = attrs.get("href", "").strip()
                if not manifest_href:
                    continue
                manifest_url = urljoin(page_url, manifest_href)
                for size, icon_url in self._icons_from_manifest(manifest_url, timeout=timeout):
                    scored.append((900 + size, icon_url))

            tile_href = doc.meta_content("msapplication-tileimage")
            if tile_href:
                scored.append((400, urljoin(page_url, tile_href)))

        if not scored:
            for prio, path in [
                (300, "/apple-touch-icon.png"),
                (295, "/android-chrome-512x512.png"),
                (290, "/apple-touch-icon-precomposed.png"),
                (285, "/android-chrome-192x192.png"),
                (280, "/favicon-192x192.png"),
                (275, "/favicon-256x256.png"),
                (270, "/favicon-96x96.png"),
                (250, "/favicon.png"),
                (200, "/favicon.ico"),
            ]:
                scored.append((prio, base + path))
        else:
            for prio, path in [
                (250, "/favicon.png"),
                (200, "/favicon.ico"),
            ]:
                scored.append((prio, base + path))
        # Third-party icon services as last-resort fallbacks. DuckDuckGo and
        # Google s2 are both unreachable from CN networks, so two CN-reachable
        # mirrors sit ahead of them — without these, foreign sites whose pages
        # the CN server cannot fetch end up with no icon at all (#71).
        scored.append((175, f"https://favicon.im/{parsed.netloc}"))
        scored.append((165, f"https://favicon.yandex.net/favicon/{parsed.netloc}"))
        scored.append((150, f"https://icons.duckduckgo.com/ip3/{parsed.netloc}.ico"))
        scored.append((100, f"https://www.google.com/s2/favicons?domain={parsed.netloc}&sz=256"))
        seen = set()
        ordered = []
        for _, u in sorted(scored, key=lambda x: -x[0]):
            if u not in seen:
                seen.add(u)
                ordered.append(u)
        return ordered

    def _extract_sizes_value(self, value):
        sizes = str(value or "").lower()
        if "any" in sizes:
            return 512
        nums = re.findall(r"(\d+)\s*x\s*\d+", sizes)
        return max((int(n) for n in nums), default=0)

    def _icons_from_manifest(self, manifest_url, *, timeout=6):
        """Parse a Web App Manifest and yield (size, absolute_url) for each icon."""
        # The same URL is fetched on every build of this site (the analysis
        # step may have grabbed it too), so go through the HTML cache.
        data = self._fetch_url_bytes(manifest_url, timeout=timeout, use_cache=True)
        if not data:
            return
        try:
            manifest = json.loads(data.decode("utf-8", errors="ignore"))
        except (ValueError, json.JSONDecodeError):
            return
        for icon in manifest.get("icons", []) or []:
            src = icon.get("src")
            if not src:
                continue
            sizes = icon.get("sizes", "")
            nums = re.findall(r"(\d+)x\d+", sizes)
            size = max((int(n) for n in nums), default=0)
            yield size, urljoin(manifest_url, src)

    # _normalize_to_png caps every candidate at a 512px canvas, so a usable
    # 512px icon is the maximum achievable quality — nothing left in flight
    # can beat it.
    ICON_PERFECT_DIM = 512

    def _choose_best_icon(self, candidate_urls, *, deadline=None):
        best_png = None
        best_dim = 0
        limit = int(config.icon_candidate_limit() or 6)
        timeout = float(config.icon_fetch_timeout() or 4)
        urls = list(candidate_urls[:limit])
        if not urls or (deadline is not None and deadline <= time.monotonic()):
            return None

        def fetch_one(url):
            budget = timeout if deadline is None else min(timeout, deadline - time.monotonic())
            if budget <= 0:
                return None
            data = self._fetch_url_bytes(url, timeout=budget)
            if not data:
                return None
            png = self._normalize_to_png(data)
            if not png:
                return None
            return png, self._png_dimension(png), url

        # Candidate priority encodes which source is likely best. Once a
        # 512px icon is in hand nothing can beat it, so stop waiting on the
        # slow tail instead of paying the slowest timeout.
        workers = max(1, min(6, len(urls)))
        pool = ThreadPoolExecutor(max_workers=workers)
        pending = [pool.submit(fetch_one, url) for url in urls]
        wait_until = deadline
        try:
            while pending and best_dim < self.ICON_PERFECT_DIM:
                remaining = None if wait_until is None else max(0, wait_until - time.monotonic())
                done, pending = wait(pending, timeout=remaining, return_when=FIRST_COMPLETED)
                if not done:
                    break
                for future in done:
                    try:
                        result = future.result()
                    except Exception:
                        continue
                    if not result:
                        continue
                    png, dim, _url = result
                    if dim > best_dim:
                        best_dim = dim
                        best_png = png
                if best_png and wait_until is not None:
                    wait_until = min(wait_until, time.monotonic() + 0.35)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        return best_png

    def _png_dimension(self, png_data):
        if len(png_data) < 24 or png_data[:4] != b"\x89PNG":
            return 0
        return int.from_bytes(png_data[16:20], "big")

    def _normalize_to_png(self, data):
        """Accept any raster image Pillow can decode — PNG, JPEG, WebP, GIF,
        BMP and ICO (including legacy BMP-encoded entries, which used to be
        dropped and are the most common favicon.ico format). Returns PNG
        bytes, or None for undecodable input such as SVG."""
        try:
            with Image.open(io.BytesIO(data)) as image:
                ico = getattr(image, "ico", None)
                if ico is not None:
                    # An ICO bundles several frames; decode the largest one.
                    for size in sorted(ico.sizes(), key=lambda s: -(s[0] * s[1])):
                        try:
                            image.size = size
                            image.load()
                            break
                        except Exception:
                            continue
                frame = ImageOps.exif_transpose(image).convert("RGBA")
                out = io.BytesIO()
                frame.save(out, format="PNG")
                return out.getvalue()
        except (UnidentifiedImageError, OSError, ValueError):
            return None

    def _make_placeholder_png(self, hex_color: str, size: int = 128) -> bytes:
        """Solid-color PNG kept only so an APK rebuild still has a valid file.

        It is one flat color, so it must not be saved as the app's public
        icon.png. The market and new builds leave the icon off instead.
        aapt2 has a bug parsing some malformed/tiny PNGs, so the bytes
        themselves stay a well-formed image.
        """
        h = hex_color.lstrip('#')
        if len(h) == 3:
            h = ''.join(c * 2 for c in h)
        try:
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        except ValueError:
            r, g, b = 0x7c, 0x3a, 0xed
        # IHDR
        ihdr_data = struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)
        ihdr = b'IHDR' + ihdr_data
        ihdr_chunk = struct.pack('>I', len(ihdr_data)) + ihdr + struct.pack('>I', zlib.crc32(ihdr))
        # IDAT
        raw = b''.join(b'\x00' + bytes([r, g, b, 0xFF]) * size for _ in range(size))
        idat_data = zlib.compress(raw, 9)
        idat = b'IDAT' + idat_data
        idat_chunk = struct.pack('>I', len(idat_data)) + idat + struct.pack('>I', zlib.crc32(idat))
        # IEND
        iend_chunk = struct.pack('>I', 0) + b'IEND' + struct.pack('>I', zlib.crc32(b'IEND'))
        return b'\x89PNG\r\n\x1a\n' + ihdr_chunk + idat_chunk + iend_chunk

    # ===== Icon Format Converters =====
    def _png_to_ico(self, png_data):
        """Convert PNG to ICO (embedded PNG, Windows Vista+)."""
        w = int.from_bytes(png_data[16:20], 'big')
        h = int.from_bytes(png_data[20:24], 'big')
        return (
            struct.pack('<HHH', 0, 1, 1) +  # ICONDIR: reserved, type=ICO, count=1
            struct.pack('<BBBBHHII',
                0 if w >= 256 else w, 0 if h >= 256 else h,
                0, 0, 1, 32, len(png_data), 22) +  # ICONDIRENTRY
            png_data
        )

    def _png_to_icns(self, png_data):
        """Convert PNG to minimal ICNS (macOS icon)."""
        icon_type = b'ic08'  # 256x256
        entry_size = 8 + len(png_data)
        total_size = 8 + entry_size
        return (
            b'icns' + struct.pack('>I', total_size) +
            icon_type + struct.pack('>I', entry_size) +
            png_data
        )

    # ===== Download Landing Page =====
    def _write_download_page(self, app_dir: Path, r: dict):
        # Atomic replace: concurrent readers (FileResponse) must never see a
        # half-written page. The tmp name is unique so parallel renders of
        # the same app cannot clobber each other mid-write.
        target = app_dir / "page.html"
        tmp = app_dir / f"page.html.tmp-{uuid.uuid4().hex[:8]}"
        try:
            tmp.write_text(self.render_download_page(app_dir, r), encoding="utf-8")
            tmp.replace(target)
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)

    def render_download_page(self, app_dir: Path, r: dict) -> str:
        # Everything derived from the recipe is user-controlled and lands in
        # HTML/JS contexts — encode it before interpolation.
        base = f"/a/{_esc(r['id'])}"
        name_esc = _esc(r.get("name"))
        color_safe = _safe_color(r.get("color"))
        url_esc = _esc(_safe_url(r.get("url")))
        parsed = urlparse(str(r.get("url") or ""))
        is_html_app = r.get("source_type") == "html"
        source_host = _esc("HTML App" if is_html_app else (parsed.netloc.replace("www.", "") or r.get("url")))
        open_site_key = "openApp" if is_html_app else "openSite"
        favicon_url = app_icon_url(r['id'], r.get("url"), app_dir.parent, size=128)
        favicon = _esc(favicon_url or "")
        name_initial = _esc((r.get("name") or r['id'] or "?").strip()[:1].upper())
        icon_html = f'<img src="{favicon}" alt="{name_esc}" class="icon">' if favicon else ""
        icon_html += f'<span class="icon-fallback" aria-hidden="true">{name_initial}</span>'
        cfg = app_dir / "downloads" / "ios.mobileconfig"
        ios_signed = cfg.exists() and cfg.read_bytes()[:1] == b"\x30"
        ios_badge = (
            '<span class="ios-badge ios-badge-ok" data-i18n="iosBadgeSigned">Signed</span>'
            if ios_signed else
            '<span class="ios-badge ios-badge-warn" data-i18n="iosBadgeUnsigned">Unsigned, but still installable</span>'
        )
        cdn_downloads = r.get("downloads_cdn") or {}
        platform_errors = r.get("platform_errors") or {}

        def has_download(filename):
            return bool(filename and (cdn_downloads.get(filename) or (app_dir / "downloads" / filename).is_file()))

        managed_info = (f'<p class="source">Android · Windows · Linux — Cloud · 云管理</p>'
                        f'<p id="managed-invite" hidden></p><script defer src="/js/cloud-invite.js?v=20261201-console"></script>'
                        if r.get("managed_origin") else "")
        android_filename = android_download_filename(app_dir / "downloads", r)
        android_apk = android_filename == "android.apk"
        android_zip = android_filename == "android.zip"
        if android_apk:
            android_detail_key = "platAndroidApkDetail"
            android_badge = '<span class="android-badge android-badge-ok" data-i18n="androidBadgeApk">Signed APK</span>'
        elif android_zip:
            android_detail_key = "platAndroidZipDetail"
            android_badge = '<span class="android-badge android-badge-warn" data-i18n="androidBadgeZip">PWA package</span>'
        else:
            android_detail_key = "platAndroidDetail"
            android_badge = ""
        platform_rows = [
            ("ios", "iPhone / iPad", "apple", "ios.mobileconfig", "platIosDetail", "downloadIosProfile", ""),
            ("android", "Android", "android", android_filename,
             android_detail_key, "actionDownloadPwa" if android_zip and not android_apk else "actionDownload", android_badge),
            ("macos", "macOS", "apple", "macos.zip", "platMacDetail", "actionDownload", ""),
            ("windows", "Windows", "windows", "windows.zip", "platWinDetail", "actionDownload", ""),
            ("linux", "Linux", "linux", "linux.tar.gz", "platLinuxDetail", "actionDownload", ""),
        ]
        platform_icons = {
            "windows": (
                '<svg viewBox="0 0 88 88" aria-hidden="true">'
                '<path d="M0 12.402 35.687 7.542l.016 34.423-35.67.203zm35.67 33.529.028 34.453L.028 75.48.026 45.7zm4.326-39.025L87.314 0v41.527l-47.318.376zm47.329 39.349-.011 41.34-47.318-6.678-.066-34.739z"/>'
                '</svg>'
            ),
            "apple": (
                '<svg viewBox="0 0 24 24" aria-hidden="true">'
                '<path d="M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701"/>'
                '</svg>'
            ),
            "linux": (
                '<svg viewBox="0 0 448 512" aria-hidden="true">'
                '<path d="M220.8 123.3c1 .5 1.8 1.7 3 1.7 1.1 0 2.8-.4 2.9-1.5.2-1.4-1.9-2.3-3.2-2.9-1.7-.7-3.9-1-5.5-.1-.4.2-.8.7-.6 1.1.3 1.3 2.3 1.1 3.4 1.7zm-21.9 1.7c1.2 0 2-1.2 3-1.7 1.1-.6 3.1-.4 3.5-1.6.2-.4-.2-.9-.6-1.1-1.6-.9-3.8-.6-5.5.1-1.3.6-3.4 1.5-3.2 2.9.1 1 1.8 1.5 2.8 1.4zM420 403.8c-3.6-4-5.3-11.6-7.2-19.7-1.8-8.1-3.9-16.8-10.5-22.4-1.3-1.1-2.6-2.1-4-2.9-1.3-.8-2.7-1.5-4.1-2 9.2-27.3 5.6-54.5-3.7-79.1-11.4-30.1-31.3-56.4-46.5-74.4-17.1-21.5-33.7-41.9-33.4-72C311.1 85.4 315.7.1 234.8 0 132.4-.2 158 103.4 156.9 135.2c-1.7 23.4-6.4 41.8-22.5 64.7-18.9 22.5-45.5 58.8-58.1 96.7-6 17.9-8.8 36.1-6.2 53.3-6.5 5.8-11.4 14.7-16.6 20.2-4.2 4.3-10.3 5.9-17 8.3s-14 6-18.5 14.5c-2.1 3.9-2.8 8.1-2.8 12.4 0 3.9.6 7.9 1.2 11.8 1.2 8.1 2.5 15.7.8 20.8-5.2 14.4-5.9 24.4-2.2 31.7 3.8 7.3 11.4 10.5 20.1 12.3 17.3 3.6 40.8 2.7 59.3 12.5 19.8 10.4 39.9 14.1 55.9 10.4 11.6-2.6 21.1-9.6 25.9-20.2 12.5-.1 26.3-5.4 48.3-6.6 14.9-1.2 33.6 5.3 55.1 4.1.6 2.3 1.4 4.6 2.5 6.7v.1c8.3 16.7 23.8 24.3 40.3 23 16.6-1.3 34.1-11 48.3-27.9 13.6-16.4 36-23.2 50.9-32.2 7.4-4.5 13.4-10.1 13.9-18.3.4-8.2-4.4-17.3-15.5-29.7zM223.7 87.3c9.8-22.2 34.2-21.8 44-.4 6.5 14.2 3.6 30.9-4.3 40.4-1.6-.8-5.9-2.6-12.6-4.9 1.1-1.2 3.1-2.7 3.9-4.6 4.8-11.8-.2-27-9.1-27.3-7.3-.5-13.9 10.8-11.8 23-4.1-2-9.4-3.5-13-4.4-1-6.9-.3-14.6 2.9-21.8zM183 75.8c10.1 0 20.8 14.2 19.1 33.5-3.5 1-7.1 2.5-10.2 4.6 1.2-8.9-3.3-20.1-9.6-19.6-8.4.7-9.8 21.2-1.8 28.1 1 .8 1.9-.2-5.9 5.5-15.6-14.6-10.5-52.1 8.4-52.1zm-13.6 60.7c6.2-4.6 13.6-10 14.1-10.5 4.7-4.4 13.5-14.2 27.9-14.2 7.1 0 15.6 2.3 25.9 8.9 6.3 4.1 11.3 4.4 22.6 9.3 8.4 3.5 13.7 9.7 10.5 18.2-2.6 7.1-11 14.4-22.7 18.1-11.1 3.6-19.8 16-38.2 14.9-3.9-.2-7-1-9.6-2.1-8-3.5-12.2-10.4-20-15-8.6-4.8-13.2-10.4-14.7-15.3-1.4-4.9 0-9 4.2-12.3zm3.3 334c-2.7 35.1-43.9 34.4-75.3 18-29.9-15.8-68.6-6.5-76.5-21.9-2.4-4.7-2.4-12.7 2.6-26.4v-.2c2.4-7.6.6-16-.6-23.9-1.2-7.8-1.8-15 .9-20 3.5-6.7 8.5-9.1 14.8-11.3 10.3-3.7 11.8-3.4 19.6-9.9 5.5-5.7 9.5-12.9 14.3-18 5.1-5.5 10-8.1 17.7-6.9 8.1 1.2 15.1 6.8 21.9 16l19.6 35.6c9.5 19.9 43.1 48.4 41 68.9zm-1.4-25.9c-4.1-6.6-9.6-13.6-14.4-19.6 7.1 0 14.2-2.2 16.7-8.9 2.3-6.2 0-14.9-7.4-24.9-13.5-18.2-38.3-32.5-38.3-32.5-13.5-8.4-21.1-18.7-24.6-29.9s-3-23.3-.3-35.2c5.2-22.9 18.6-45.2 27.2-59.2 2.3-1.7.8 3.2-8.7 20.8-8.5 16.1-24.4 53.3-2.6 82.4.6-20.7 5.5-41.8 13.8-61.5 12-27.4 37.3-74.9 39.3-112.7 1.1.8 4.6 3.2 6.2 4.1 4.6 2.7 8.1 6.7 12.6 10.3 12.4 10 28.5 9.2 42.4 1.2 6.2-3.5 11.2-7.5 15.9-9 9.9-3.1 17.8-8.6 22.3-15 7.7 30.4 25.7 74.3 37.2 95.7 6.1 11.4 18.3 35.5 23.6 64.6 3.3-.1 7 .4 10.9 1.4 13.8-35.7-11.7-74.2-23.3-84.9-4.7-4.6-4.9-6.6-2.6-6.5 12.6 11.2 29.2 33.7 35.2 59 2.8 11.6 3.3 23.7.4 35.7 16.4 6.8 35.9 17.9 30.7 34.8-2.2-.1-3.2 0-4.2 0 3.2-10.1-3.9-17.6-22.8-26.1-19.6-8.6-36-8.6-38.3 12.5-12.1 4.2-18.3 14.7-21.4 27.3-2.8 11.2-3.6 24.7-4.4 39.9-.5 7.7-3.6 18-6.8 29-32.1 22.9-76.7 32.9-114.3 7.2zm257.4-11.5c-.9 16.8-41.2 19.9-63.2 46.5-13.2 15.7-29.4 24.4-43.6 25.5s-26.5-4.8-33.7-19.3c-4.7-11.1-2.4-23.1 1.1-36.3 3.7-14.2 9.2-28.8 9.9-40.6.8-15.2 1.7-28.5 4.2-38.7 2.6-10.3 6.6-17.2 13.7-21.1.3-.2.7-.3 1-.5.8 13.2 7.3 26.6 18.8 29.5 12.6 3.3 30.7-7.5 38.4-16.3 9-.3 15.7-.9 22.6 5.1 9.9 8.5 7.1 30.3 17.1 41.6 10.6 11.6 14 19.5 13.7 24.6zM173.3 148.7c2 1.9 4.7 4.5 8 7.1 6.6 5.2 15.8 10.6 27.3 10.6 11.6 0 22.5-5.9 31.8-10.8 4.9-2.6 10.9-7 14.8-10.4s5.9-6.3 3.1-6.6-2.6 2.6-6 5.1c-4.4 3.2-9.7 7.4-13.9 9.8-7.4 4.2-19.5 10.2-29.9 10.2s-18.7-4.8-24.9-9.7c-3.1-2.5-5.7-5-7.7-6.9-1.5-1.4-1.9-4.6-4.3-4.9-1.4-.1-1.8 3.7 1.7 6.5z"/>'
                '</svg>'
            ),
            "android": (
                '<svg viewBox="0 0 24 24" aria-hidden="true">'
                '<path d="M18.4395 5.5586c-.675 1.1664-1.352 2.3318-2.0274 3.498-.0366-.0155-.0742-.0286-.1113-.043-1.8249-.6957-3.484-.8-4.42-.787-1.8551.0185-3.3544.4643-4.2597.8203-.084-.1494-1.7526-3.021-2.0215-3.4864a1.1451 1.1451 0 0 0-.1406-.1914c-.3312-.364-.9054-.4859-1.379-.203-.475.282-.7136.9361-.3886 1.5019 1.9466 3.3696-.0966-.2158 1.9473 3.3593.0172.031-.4946.2642-1.3926 1.0177C2.8987 12.176.452 14.772 0 18.9902h24c-.119-1.1108-.3686-2.099-.7461-3.0683-.7438-1.9118-1.8435-3.2928-2.7402-4.1836a12.1048 12.1048 0 0 0-2.1309-1.6875c.6594-1.122 1.312-2.2559 1.9649-3.3848.2077-.3615.1886-.7956-.0079-1.1191a1.1001 1.1001 0 0 0-.8515-.5332c-.5225-.0536-.9392.3128-1.0488.5449zm-.0391 8.461c.3944.5926.324 1.3306-.1563 1.6503-.4799.3197-1.188.0985-1.582-.4941-.3944-.5927-.324-1.3307.1563-1.6504.4727-.315 1.1812-.1086 1.582.4941zM7.207 13.5273c.4803.3197.5506 1.0577.1563 1.6504-.394.5926-1.1038.8138-1.584.4941-.48-.3197-.5503-1.0577-.1563-1.6504.4008-.6021 1.1087-.8106 1.584-.4941z"/>'
                '</svg>'
            ),
        }
        ios_guide = f"""
          <details class="fold ios-fold" data-motion-fold>
            <summary><span data-i18n="iosTitle">iPhone install guide</span>{ios_badge}</summary>
            <div class="fold-body">
              <ol class="ios-steps">
                <li data-i18n="iosStep1">Download the profile above in Safari.</li>
                <li data-i18n="iosStep3">Open "Profile Downloaded" in Settings and finish installing.</li>
                <li data-i18n="iosStep4">Return to the home screen and tap the icon to open.</li>
              </ol>
            </div>
          </details>"""
        platform_cards = []
        for key, name, icon_key, filename, detail_key, action_key, extra_badge in platform_rows:
            available = key not in platform_errors and has_download(filename)
            if available:
                action = (
                    f'<a href="{base}/download/{key}" class="plat-badge plat-dl">'
                    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                    '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg>'
                    f'<span data-i18n="{action_key}">{"Install" if key == "ios" else "Download"}</span></a>'
                )
            else:
                action = '<span class="plat-unavailable" data-i18n="unavailableDevice">Download unavailable</span>'
            guide = ios_guide if key == "ios" and available else ""
            platform_cards.append(
                f'<article class="plat" data-device="{key}" data-available="{str(available).lower()}">'
                f'<span class="plat-icon plat-icon-{icon_key}">{platform_icons[icon_key]}</span>'
                f'<div class="plat-info"><div class="plat-name">{name}{extra_badge}</div>'
                f'<div class="plat-detail" data-i18n="{detail_key}"></div></div>'
                f'{action}{guide}</article>'
            )
        platform_links = "\n".join(platform_cards)
        # ---- i18n: in-page translations (visitor can switch; default English) ----
        dl_i18n = download_page_translations()
        dl_i18n_json = json.dumps(dl_i18n, ensure_ascii=False).replace("<", "\\u003c")
        app_name_js = _js_literal(r.get("name"))
        tags = [str(tag).strip() for tag in (r.get("tags") or []) if str(tag).strip()][:5]
        tags_row = (
            '<div class="meta-row tags-row">' + "".join(
                f'<span class="meta-chip meta-chip-tag">{_esc(tag)}</span>'
                for tag in tags
            ) + "</div>"
            if tags else ""
        )
        desc_html = ""
        _app_desc = str(r.get("description") or "").strip()
        if _app_desc:
            desc_html = f'<p class="app-desc">{_esc(_app_desc)}</p>'
        # Creator-authored about block replaces the boilerplate inside the
        # fold whenever the recipe carries one — the position stays the
        # same, the content becomes theirs.
        about = r.get("about") if isinstance(r.get("about"), dict) else {}
        about_text = str(about.get("text") or "").strip()
        about_imgs = [str(n) for n in (about.get("images") or [])
                      if re.fullmatch(r"about-\d\.webp", str(n))][: self.ABOUT_MAX_IMAGES]
        if about_text or about_imgs:
            about_fold_body = ""
            if about_text:
                paras = [p.strip() for p in re.split(r"\n\s*\n", about_text) if p.strip()]
                about_fold_body += "".join(
                    f'<p class="about-text">{_esc(p).replace(chr(10), "<br>")}</p>'
                    for p in paras
                )
            if about_imgs:
                about_fold_body += '<div class="about-imgs">' + "".join(
                    f'<img src="{base}/about/{_esc(n)}" loading="lazy" decoding="async" alt="">'
                    for n in about_imgs
                ) + "</div>"
        else:
            about_fold_body = (
                '<p data-i18n="heroDesc">This is not an app store page, just this site\'s install entry. Pick your device, then download to install, unzip, or add to the iPhone home screen.</p>'
                '<p data-i18n="footnote">On iPhone install via Safari; on desktop just unzip after downloading. Android ships an installer, while macOS and Windows keep the app icon.</p>'
            )
        inline_js = f"""window.WTA_APP_ID = {_js_literal(str(r.get('id') or ''))};
(function(){{
  var T = {dl_i18n_json};
  var APP_NAME = {app_name_js};
  var SUPPORTED = ["en","zh","ja","ko","ar","ru","es","pt","fr","de"];
  var RTL = ["ar"];
  var NAMES = {{en:"English",zh:"\\u4e2d\\u6587",ja:"\\u65e5\\u672c\\u8a9e",ko:"\\ud55c\\uad6d\\uc5b4",ar:"\\u0627\\u0644\\u0639\\u0631\\u0628\\u064a\\u0629",ru:"\\u0420\\u0443\\u0441\\u0441\\u043a\\u0438\\u0439",es:"Espa\\u00f1ol",pt:"Portugu\\u00eas",fr:"Fran\\u00e7ais",de:"Deutsch"}};
  var KEY = "webtoapp-lang-v1";
  function pick(){{
    try{{ var s=localStorage.getItem(KEY); if(s&&SUPPORTED.indexOf(s)!==-1) return s; }}catch(e){{}}
    try{{
      var ls=(navigator.languages&&navigator.languages.length)?navigator.languages:[navigator.language||navigator.userLanguage||""];
      for(var i=0;i<ls.length;i++){{
        var tg=String(ls[i]||"").toLowerCase(); if(!tg) continue;
        if(SUPPORTED.indexOf(tg)!==-1) return tg;
        var bs=tg.split("-")[0]; if(SUPPORTED.indexOf(bs)!==-1) return bs;
      }}
    }}catch(e){{}}
    return "en";
  }}
  var cur = pick();
  function t(k){{ var tb=T[cur]||T.en||{{}}; return (tb[k]!=null)?tb[k]:((T.en||{{}})[k]!=null?T.en[k]:""); }}
  function apply(){{
    document.documentElement.lang = (cur==="zh")?"zh-CN":cur;
    document.documentElement.dir = (RTL.indexOf(cur)!==-1)?"rtl":"ltr";
    document.querySelectorAll("[data-i18n]").forEach(function(el){{
      var v=t(el.getAttribute("data-i18n")); if(v) el.textContent=v;
    }});
    var titleT=t("pageTitle"); if(titleT) document.title=titleT.replace("{{name}}",APP_NAME);
    try{{ localStorage.setItem(KEY,cur); }}catch(e){{}}
    window.dispatchEvent(new Event("i18n:changed"));
  }}
  function recommendDevice(){{
    var ua = navigator.userAgent || "";
    var hints = navigator.userAgentData;
    var platform = (hints && hints.platform) || navigator.platform || "";
    var device = "";
    if (/iPhone|iPad|iPod/i.test(ua) || (/Mac/i.test(platform) && navigator.maxTouchPoints > 1)) device = "ios";
    else if (/Android/i.test(ua + " " + platform)) device = "android";
    else if (/CrOS|Chrome OS/i.test(ua + " " + platform)) return;
    else if (/Win/i.test(platform)) device = "windows";
    else if (/Mac/i.test(platform)) device = "macos";
    else if (/Linux/i.test(platform)) device = "linux";
    if (!device) return;
    var card = document.querySelector('[data-device="' + device + '"][data-available="true"]');
    if (!card) return;
    var recommended = document.getElementById("recommended-device");
    recommended.appendChild(card);
    recommended.hidden = false;
    document.getElementById("device-title").setAttribute("data-i18n", "recommendedDevice");
    var other = document.getElementById("other-devices");
    other.appendChild(document.getElementById("device-list"));
    other.hidden = false;
    var guide = card.querySelector(".ios-fold");
    if (guide) guide.open = true;
  }}
  var sel=document.getElementById("dl-lang");
  SUPPORTED.forEach(function(l){{ var o=document.createElement("option"); o.value=l; o.textContent=NAMES[l]; sel.appendChild(o); }});
  sel.value=cur;
  sel.addEventListener("change",function(){{ cur=sel.value; apply(); }});
  var ic=document.querySelector("img.icon");
  if(ic){{
    ic.addEventListener("error",function(){{ ic.remove(); }});
    if(ic.complete && !ic.naturalWidth) ic.remove();
  }}
  document.querySelectorAll("a.plat-dl").forEach(function(link){{
    link.addEventListener("click",function(event){{
      if(event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      if(link.hasAttribute("aria-busy")){{
        event.preventDefault();
        return;
      }}
      link.setAttribute("aria-busy","true");
      setTimeout(function(){{ link.removeAttribute("aria-busy"); }},3000);
    }});
  }});
  recommendDevice();
  apply();
}})();"""
        script_body = f"\n{inline_js}\n"
        csp_meta = _csp_meta(script_body, self_scripts=True, self_styles=True)
        assets = _homepage_ui_assets()
        theme_script, theme_stylesheet, motion_script, motion_stylesheet, ui_script = map(_esc, assets)
        html = f"""{self.download_page_marker(assets)}
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
{csp_meta}
<title>{name_esc} — Download | WebToApp</title>
<meta name="description" content="Download the installer or config profile of {name_esc} for your device. Works on iPhone, Android, Windows, macOS and Linux.">
<meta name="theme-color" content="{color_safe}">
<script src="{theme_script}"></script>
<link rel="stylesheet" href="{theme_stylesheet}">
<link rel="icon" href="/assets/site-logo-96.jpg?v=20261104-brand2">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&family=Noto+Serif+SC:wght@400;500&family=Source+Serif+4:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/download.css?v={self.DOWNLOAD_PAGE_VERSION}">
<link rel="stylesheet" href="{motion_stylesheet}">
</head>
<body>
<div class="page">
  <div class="nav">
    <a class="brand" href="/WebToApp/">
      <img src="/assets/site-logo-96.jpg?v=20261104-brand2" alt="WebToApp" width="28" height="28">
      <span>WebToApp</span>
    </a>
    <div class="nav-right">
      <span class="brand-note" data-i18n="navDownload">Download</span>
      <select id="dl-lang" aria-label="Language"></select>
      <details class="theme-picker" hidden>
        <summary aria-label="Appearance" title="Appearance">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
            <circle cx="12" cy="12" r="8.5"/>
            <path d="M12 3.5a8.5 8.5 0 0 1 0 17Z" fill="currentColor" stroke="none"/>
          </svg>
        </summary>
        <div class="theme-options" role="group" aria-label="Appearance">
          <button type="button" data-theme-choice="system" aria-pressed="true">System</button>
          <button type="button" data-theme-choice="light" aria-pressed="false">Light</button>
          <button type="button" data-theme-choice="dark" aria-pressed="false">Dark</button>
        </div>
      </details>
    </div>
  </div>

  <main class="download-page">
    <section class="app-hero">
      {icon_html}
      <h1 class="title">{name_esc}</h1>
      {desc_html}
      {tags_row}
      <p class="source">{source_host}</p>
      <div id="app-rating" class="app-rating"></div>
      {managed_info}
    </section>

    <section class="hero-panel">
      <p id="device-title" class="section-label" data-i18n="chooseDevice">Choose your device</p>
      <div id="recommended-device" hidden></div>
      <div id="device-list" class="platforms">
{platform_links}
      </div>
      <details id="other-devices" class="fold" data-motion-fold hidden>
        <summary data-i18n="otherDevices">Other devices</summary>
      </details>
      <div class="app-actions">
        <a class="action" href="{url_esc}" target="_blank" rel="noopener noreferrer" data-i18n="{open_site_key}">Open original site</a>
      </div>
    </section>

    <details class="fold about-fold" data-motion-fold>
      <summary data-i18n="aboutTitle">About this page</summary>
      <div class="fold-body">
        {about_fold_body}
      </div>
    </details>

    <section class="community-sec" id="community-sec">
      <div class="creator-wrap"><div id="creator-card"></div></div>
      <div id="creator-apps"></div>
      <div class="comments-wrap">
        <div class="section-label" id="comments-title"></div>
        <form id="comment-form" class="comment-form">
          <div id="rating-picker"></div>
          <textarea id="comment-body" rows="3" maxlength="2000"></textarea>
          <button type="submit"></button>
        </form>
        <div id="comments-list"></div>
      </div>
      <div class="report-wrap"><button type="button" id="report-app" class="report-link"></button></div>
    </section>
  </main>
</div>
<script>{script_body}</script>
<script src="{motion_script}"></script>
<script src="{ui_script}"></script>
<script src="/js/mdmini.js"></script>
<script src="/js/community.js?v=20261207-creator-name"></script>
</body>
</html>"""
        return html

    def _write_pwa_files(self, app_dir: Path, r: dict, launch_url: str):
        # Prefer the locally-cached high-res icon for the manifest & meta tags.
        icon_path = app_dir / "icon.png"
        icon_url = app_icon_url(r['id'], r.get("url"), app_dir.parent, size=512)
        if icon_path.exists():
            icon_dim = self._png_dimension(icon_path.read_bytes()) or 256
            icon_sizes = f"{icon_dim}x{icon_dim}"
        else:
            icon_sizes = "512x512"

        shell_start_url = f"/a/{r['id']}/pwa"
        shell_scope = f"/a/{r['id']}/"

        manifest = {
            "name": r["name"], "short_name": r["name"][:12],
            "start_url": shell_start_url, "scope": shell_scope, "display": self._normalized_display_mode(r.get("display")),
            "orientation": r["orientation"],
            "background_color": r["color"], "theme_color": r["color"],
            "icons": [
                {"src": icon_url, "sizes": icon_sizes, "type": "image/png", "purpose": "any maskable"},
            ],
        }
        (app_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))

        cache = f"distill-{r['id']}-v1"
        (app_dir / "sw.js").write_text(
            f"const C={_js_literal(cache)};"
            "self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(['.'])));self.skipWaiting()});"
            "self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))));self.clients.claim()});"
            "self.addEventListener('fetch',e=>{e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)))});"
        )

        name_esc = _esc(r.get("name"))
        color_safe = _safe_color(r.get("color"))
        launch_url_safe = _safe_url(launch_url)
        launch_url_esc = _esc(launch_url_safe)
        icon_url_esc = _esc(icon_url)
        app_name_js = _js_literal(r.get("name"))
        pwa_i18n = pwa_translations()
        pwa_i18n_json = json.dumps(pwa_i18n, ensure_ascii=False).replace("<", "\\u003c")
        pwa_inline_js = f"""if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js');
(function(){{
  var T = {pwa_i18n_json};
  var APP_NAME = {app_name_js};
  var SUPPORTED = ["en","zh","ja","ko","ar","ru","es","pt","fr","de"];
  var RTL = ["ar"];
  var KEY = "webtoapp-lang-v1";
  var cur = (function(){{
    try{{ var s=localStorage.getItem(KEY); if(s&&SUPPORTED.indexOf(s)!==-1) return s; }}catch(e){{}}
    try{{
      var ls=(navigator.languages&&navigator.languages.length)?navigator.languages:[navigator.language||navigator.userLanguage||""];
      for(var i=0;i<ls.length;i++){{
        var tg=String(ls[i]||"").toLowerCase(); if(!tg) continue;
        if(SUPPORTED.indexOf(tg)!==-1) return tg;
        var bs=tg.split("-")[0]; if(SUPPORTED.indexOf(bs)!==-1) return bs;
      }}
    }}catch(e){{}}
    return "en";
  }})();
  function t(k){{ var tb=T[cur]||T.en||{{}}; return (tb[k]!=null)?tb[k]:((T.en||{{}})[k]!=null?T.en[k]:""); }}
  document.documentElement.lang = (cur==="zh")?"zh-CN":cur;
  document.documentElement.dir = (RTL.indexOf(cur)!==-1)?"rtl":"ltr";
  document.getElementById('loading-title').textContent = t('loadingTitle').replace("{{name}}", APP_NAME);
  document.getElementById('loading-sub').textContent = t('loadingSub');
  document.getElementById('notice-title').textContent = t('noticeTitle');
  document.getElementById('notice-body').textContent = t('noticeBody');
  document.getElementById('retry-btn').textContent = t('retry');

  const frame = document.getElementById('app-frame');
  const loading = document.getElementById('loading');
  const notice = document.getElementById('notice');
  const retryBtn = document.getElementById('retry-btn');
  const launchUrl = {_js_literal(launch_url_safe)};
  let settled = false;
  let timer = null;


  function stopTimer(){{
    if (timer) {{
      clearTimeout(timer);
      timer = null;
    }}
  }}

  function showFallback(){{
    if (settled) return;
    loading.classList.add('hidden');
    notice.classList.add('show');
  }}

  function armFallback(){{
    settled = false;
    loading.classList.remove('hidden');
    notice.classList.remove('show');
    stopTimer();
    timer = window.setTimeout(showFallback, 6000);
  }}

  frame.addEventListener('load', function(){{
    settled = true;
    stopTimer();
    loading.classList.add('hidden');
    notice.classList.remove('show');
  }});

  frame.addEventListener('error', showFallback);
  retryBtn.addEventListener('click', function(){{
    armFallback();
    frame.src = launchUrl + (launchUrl.indexOf('?') === -1 ? '?' : '&') + '_reload=' + Date.now();
  }});

  armFallback();
}})();"""
        pwa_script_body = f"\n{pwa_inline_js}\n"
        pwa_csp = _csp_meta(pwa_script_body, extra="frame-src http: https:")
        pwa_html = f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0,viewport-fit=cover">
{pwa_csp}
<meta name="theme-color" content="{color_safe}">
<meta name="apple-mobile-web-app-capable" content="yes">
<link rel="apple-touch-icon" href="{icon_url_esc}">
<title>{name_esc}</title>
<link rel="manifest" href="manifest.json">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:100%;height:100%;overflow:hidden;background:{color_safe};font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
body{{position:relative}}
.shell{{position:relative;width:100%;height:100%}}
iframe{{position:absolute;inset:0;width:100%;height:100%;border:none;overflow:hidden;background:#fff}}
.loading{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:linear-gradient(180deg,rgba(9,9,11,.18),rgba(9,9,11,.34));z-index:3;transition:opacity .2s ease}}
.loading.hidden{{opacity:0;pointer-events:none}}
.loading-card{{display:flex;flex-direction:column;align-items:center;gap:12px;padding:20px 22px;border-radius:18px;background:rgba(9,9,11,.68);color:#fff;border:1px solid rgba(255,255,255,.12);backdrop-filter:blur(14px)}}
.spinner{{width:28px;height:28px;border-radius:50%;border:2px solid rgba(255,255,255,.22);border-top-color:#fff;animation:spin 1s linear infinite}}
.loading-title{{font-size:14px;font-weight:600}}
.loading-sub{{font-size:12px;color:rgba(255,255,255,.7)}}
.notice{{position:absolute;left:12px;right:12px;bottom:max(12px,env(safe-area-inset-bottom));z-index:4;padding:16px;border-radius:18px;background:rgba(9,9,11,.82);border:1px solid rgba(255,255,255,.14);color:#fff;backdrop-filter:blur(16px);display:none}}
.notice.show{{display:block}}
.notice strong{{display:block;font-size:14px;margin-bottom:6px}}
.notice p{{font-size:12px;line-height:1.55;color:rgba(255,255,255,.72)}}
.notice-actions{{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}}
.btn{{display:inline-flex;align-items:center;justify-content:center;min-width:112px;height:38px;padding:0 14px;border-radius:999px;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.05);color:#fff;text-decoration:none;font-size:12px;font-weight:600}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}
</style>
</head><body>
<div class="shell">
  <iframe
    id="app-frame"
    src="{launch_url_esc}"
    allow="fullscreen; clipboard-read; clipboard-write"
    loading="eager"
    referrerpolicy="no-referrer"
    sandbox="allow-downloads allow-forms allow-modals allow-orientation-lock allow-pointer-lock allow-presentation allow-same-origin allow-scripts"
  ></iframe>
  <div id="loading" class="loading">
    <div class="loading-card">
      <div class="spinner"></div>
      <div class="loading-title" id="loading-title"></div>
      <div class="loading-sub" id="loading-sub"></div>
    </div>
  </div>
  <div id="notice" class="notice">
    <strong id="notice-title"></strong>
    <p id="notice-body"></p>
    <div class="notice-actions">
      <button id="retry-btn" class="btn" type="button"></button>
    </div>
  </div>
</div>
<script>{pwa_script_body}</script>
</body></html>"""
        (app_dir / "pwa.html").write_text(pwa_html)

    # ===== Windows — .bat + .ico =====
    def _build_windows(self, dl: Path, r: dict, icon_png, launch_url):
        win_flags = self._desktop_window_flags(r.get("options") or {}, "windows")
        name_fs = _safe_fs_name(r.get("name"))
        vbs_name = _bat_line(r.get("name"))
        bat = f"""@echo off
title {_bat_line(r.get("name"))}
set "URL={_bat_set(launch_url)}"
(where msedge >nul 2>&1) && (start "" msedge --app="%URL%" --new-window{win_flags} & exit /b)
(where chrome >nul 2>&1) && (start "" chrome --app="%URL%" --new-window{win_flags} & exit /b)
start "" "%URL%"
"""
        # VBS shortcut creator — auto-creates a desktop shortcut with the app icon
        vbs = f"""Set ws = CreateObject("WScript.Shell")
Set sc = ws.CreateShortcut(ws.SpecialFolders("Desktop") & "\\{name_fs}.lnk")
sc.TargetPath = ws.CurrentDirectory & "\\{name_fs}.bat"
sc.WorkingDirectory = ws.CurrentDirectory
sc.IconLocation = ws.CurrentDirectory & "\\icon.ico"
sc.Description = "{vbs_name} - WebToApp"
sc.Save
WScript.Echo "桌面快捷方式已创建！"
"""
        with zipfile.ZipFile(dl / "windows.zip", 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"{name_fs}/{name_fs}.bat", bat)
            z.writestr(f"{name_fs}/创建桌面快捷方式.vbs", vbs)
            if icon_png:
                z.writestr(f"{name_fs}/icon.ico", self._png_to_ico(icon_png))
                z.writestr(f"{name_fs}/icon.png", icon_png)

    # ===== macOS — .app bundle + .icns =====
    def _build_macos(self, dl: Path, r: dict, icon_png, launch_url):
        n = r['name']
        n_fs = _safe_fs_name(n)
        # Launch chain, best experience first:
        #   1. The compiled WKWebView helper (Contents/MacOS/wta_webview) — a
        #      native window running inside our bundle identity, so the menu
        #      bar shows the app name and the bundle's ATS exceptions apply.
        #      A non-zero exit (bad target, missing frameworks on old macOS)
        #      falls through to the paths below.
        #   2. A WKWebView window driven by the system osascript (JXA) — works
        #      with zero dependencies but runs under osascript's identity.
        #      app.js refuses plain-http targets (ATS blocks them inside
        #      WKWebView) and exits non-zero so the shell falls through.
        #   3. A Chromium-family browser's "app mode" (--app=URL).
        #   4. The default browser as a last resort.
        launcher = f"""#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
RES="$DIR/../Resources"
export WTA_URL={shlex.quote(launch_url)}
export WTA_NAME={shlex.quote(n)}
export WTA_ICON="$RES/AppIcon.icns"
HELPER="$DIR/{_MACOS_HELPER_NAME}"
if [ -x "$HELPER" ]; then
    "$HELPER"
    [ $? -eq 0 ] && exit 0
fi
if /usr/bin/osascript -l JavaScript "$RES/app.js"; then
    exit 0
fi
CHROMIUM_APPS=(
    "Google Chrome"
    "Google Chrome Canary"
    "Chromium"
    "Microsoft Edge"
    "Brave Browser"
    "Vivaldi"
    "Arc"
    "Opera"
)
for app in "${{CHROMIUM_APPS[@]}}"; do
    if [ -d "/Applications/$app.app" ] || [ -d "$HOME/Applications/$app.app" ]; then
        open -na "$app" --args --app="$WTA_URL"
        exit 0
    fi
done
open "$WTA_URL"
"""
        plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>launcher</string>
<key>CFBundleName</key><string>{_xml_esc(n)}</string>
<key>CFBundleIdentifier</key><string>com.webtoapp.{_bundle_id_part(r['id'])}</string>
<key>CFBundleVersion</key><string>1.0</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsArbitraryLoads</key><true/></dict>
</dict></plist>"""
        helper_path = _MACOS_TEMPLATE_DIR / _MACOS_HELPER_NAME
        with zipfile.ZipFile(dl / "macos.zip", 'w', zipfile.ZIP_DEFLATED) as z:
            info = zipfile.ZipInfo(f"{n_fs}.app/Contents/MacOS/launcher")
            info.external_attr = 0o100755 << 16
            z.writestr(info, launcher)
            if helper_path.exists():
                helper_info = zipfile.ZipInfo(f"{n_fs}.app/Contents/MacOS/{_MACOS_HELPER_NAME}")
                helper_info.external_attr = 0o100755 << 16
                z.writestr(helper_info, helper_path.read_bytes())
            z.writestr(f"{n_fs}.app/Contents/Resources/app.js", _MACOS_WEBVIEW_APP_JS)
            z.writestr(f"{n_fs}.app/Contents/Info.plist", plist)
            if icon_png:
                z.writestr(f"{n_fs}.app/Contents/Resources/AppIcon.icns", self._png_to_icns(icon_png))

    # ===== Linux — .desktop + icon.png =====
    def _build_linux(self, dl: Path, r: dict, icon_png, launch_url):
        n = r['name']
        n_fs = _safe_fs_name(n)
        linux_flags = self._desktop_window_flags(r.get("options") or {}, "linux")
        # Icon path: relative to install location
        icon_line = f"Icon=$HOME/.local/share/icons/{n_fs}.png" if icon_png else "Icon=web-browser"
        exec_url = _sh_dq(launch_url)
        desktop = f"""[Desktop Entry]
Type=Application
Name={_desk_line(n)}
Comment=Distilled by WebToApp
Exec=bash -c 'URL="{exec_url}"; for b in google-chrome chromium-browser microsoft-edge firefox; do command -v "$b" >/dev/null && exec "$b" --app="$URL"{linux_flags}; done; xdg-open "$URL"'
{icon_line}
Terminal=false
Categories=Network;WebBrowser;
"""
        # Install script — copies icon to standard location
        install_sh = f"""#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/share/icons"
mkdir -p "$HOME/.local/share/applications"
cp "$DIR/icon.png" "$HOME/.local/share/icons/{n_fs}.png" 2>/dev/null
cp "$DIR/{n_fs}.desktop" "$HOME/.local/share/applications/"
echo "✓ {n_fs} 已安装到应用菜单"
"""
        tar_path = dl / "linux.tar.gz"
        with tarfile.open(tar_path, 'w:gz') as t:
            self._tar_add(t, f"{n_fs}/{n_fs}.desktop", desktop, 0o755)
            self._tar_add(t, f"{n_fs}/install.sh", install_sh, 0o755)
            if icon_png:
                info = tarfile.TarInfo(name=f"{n_fs}/icon.png")
                info.size = len(icon_png)
                info.mode = 0o644
                t.addfile(info, io.BytesIO(icon_png))

    # ===== iOS — .mobileconfig (optionally CMS-signed "苹果免签") =====
    def _build_ios(self, dl: Path, r: dict, icon_png, base_url: Optional[str] = None):
        """Emit a Web Clip profile.

        The Web Clip points directly at the recipe's URL. Routing it through
        `{base_url}/a/{id}/launch` would 302 cross-origin at open time, and iOS
        pushes out-of-scope navigation into Safari — the clip would never run
        standalone, showing Safari's bottom bar and theme-tinted top instead.
        `base_url` is accepted for signature compatibility but ignored; the
        /launch route and PATCH hot-swap still serve profiles installed before
        this change.

        If a signing cert is configured, the final file is a DER-encoded CMS
        signature — iOS will show the signer's domain in place of the red
        "未签名" warning. Otherwise a plain XML profile is written (still installs
        fine on every iOS version; just shows "未签名").
        """
        uid1 = str(uuid.uuid5(uuid.NAMESPACE_URL, r['url'] + '.clip'))
        uid2 = str(uuid.uuid5(uuid.NAMESPACE_URL, r['url'] + '.profile'))

        # Point the clip at the target itself so FullScreen opens standalone.
        web_clip_url = r['url']
        name_xml = _xml_esc(r['name'])
        clip_url_xml = _xml_esc(_safe_url(web_clip_url))
        id_part = _bundle_id_part(r['id'])
        # A home-screen Web Clip must be FullScreen to launch as a standalone
        # app (no Safari chrome / address bar). Without it, iOS treats the clip
        # as a plain Safari bookmark and taps open the browser — exactly the
        # "opens in the browser instead of a standalone window" bug users hit.
        # Standalone is the baseline "app" behavior, so it is always on here and
        # is NOT tied to the Android-only "immersive" toggle.
        full_screen_tag = "<true/>"

        icon_tag = ""
        if icon_png:
            b64 = base64.b64encode(icon_png).decode()
            icon_tag = f"<key>Icon</key><data>{b64}</data>"

        mobileconfig = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>PayloadContent</key><array><dict>
<key>FullScreen</key>{full_screen_tag}
<key>IgnoreManifestScope</key><true/>
<key>IsRemovable</key><true/>
<key>Label</key><string>{name_xml}</string>
{icon_tag}
<key>PayloadDisplayName</key><string>{name_xml}</string>
<key>PayloadIdentifier</key><string>com.webtoapp.{id_part}.clip</string>
<key>PayloadType</key><string>com.apple.webClip.managed</string>
<key>PayloadUUID</key><string>{uid1}</string>
<key>PayloadVersion</key><integer>1</integer>
<key>URL</key><string>{clip_url_xml}</string>
</dict></array>
<key>PayloadDisplayName</key><string>{name_xml}</string>
<key>PayloadIdentifier</key><string>com.webtoapp.{id_part}</string>
<key>PayloadRemovalDisallowed</key><false/>
<key>PayloadType</key><string>Configuration</string>
<key>PayloadUUID</key><string>{uid2}</string>
<key>PayloadVersion</key><integer>1</integer>
</dict></plist>""".encode("utf-8")

        signed_bytes, was_signed = mobileconfig_signer.sign_or_passthrough(mobileconfig)
        (dl / "ios.mobileconfig").write_bytes(signed_bytes)
        return {
            "signed": was_signed,
            "dynamic_url": False,
            "web_clip_url": web_clip_url,
        }

    # ===== Android — APK or PWA package =====
    def _build_android(self, dl: Path, r: dict, icon_png, shell_url: str):
        builder = ApkBuilder()
        prefix = r.get("android_package_prefix") or config.android_package_prefix()
        pkg = f"{prefix}.a{r['id']}"
        apk_path = dl / "android.apk"
        zip_path = dl / "android.zip"
        with tempfile.TemporaryDirectory(dir=dl) as tmp_dir:
            temporary = Path(tmp_dir)
            apk = temporary / apk_path.name
            if builder.build_apk(
                str(apk),
                shell_url,
                r["name"],
                pkg,
                icon_png,
                version_code=r.get("android_version_code", 1),
                version_name=r.get("android_version_name", "1.0"),
                feature_options={**(r.get("options") or {}), "managed":bool(r.get("managed_origin"))},
                app_id=r["id"],
            ):
                apk.replace(apk_path)
                zip_path.unlink(missing_ok=True)
                return {"apk": True, "fallback": False}

            fallback = temporary / zip_path.name
            builder.build_fallback(str(fallback), shell_url, r["name"], icon_png, r["color"])
            fallback.replace(zip_path)
            apk_path.unlink(missing_ok=True)
            return {"apk": False, "fallback": True}

    def _normalized_display_mode(self, display):
        raw = str(display or "").strip().lower()
        if raw in {"fullscreen", "standalone", "minimal-ui", "browser"}:
            return raw
        return "fullscreen"

    # ===== Helpers =====
    def _tar_add(self, t, name, content, mode=0o644):
        data = content.encode()
        info = tarfile.TarInfo(name=name)
        info.size = len(data)
        info.mode = mode
        t.addfile(info, io.BytesIO(data))
