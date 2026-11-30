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
import struct
import base64
import io
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse, urljoin
from PIL import Image, ImageOps, UnidentifiedImageError
from server import config
from server.logging_util import log_event
from server.engine.apk_builder import ApkBuilder
from server.engine import mobileconfig_signer
from server.engine.cache import html_cache, icon_cache, icon_miss_cache
from server.engine.icon_quality import is_unusable_icon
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
  var wv = $.WKWebView.alloc.initWithFrame(frame);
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
  wv.loadRequest($.NSURLRequest.requestWithURL($.NSURL.URLWithString(url)));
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
    DOWNLOAD_PAGE_VERSION = "v17-shared-motion"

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
                icon_png = self._usable_icon(icon_path.read_bytes())
        else:
            icon_png = self._fetch_icon(recipe)
        if icon_png:
            icon_path.write_bytes(icon_png)
        elif icon_path.exists():
            # A rebuild that no longer has a usable icon must not keep the
            # old flat-color square on the market.
            try:
                if is_unusable_icon(icon_path.read_bytes()):
                    icon_path.unlink()
            except OSError:
                pass

        report("writing_shell")
        direct_url = recipe["url"]
        self._write_pwa_files(app_dir, recipe, direct_url)

        ios_meta = {"signed": False, "dynamic_url": False}
        android_meta = {"apk": False, "fallback": False}
        platform_errors = {}

        def build_windows():
            self._build_windows(dl, recipe, icon_png, direct_url)
            return "windows", None

        def build_macos():
            self._build_macos(dl, recipe, icon_png, direct_url)
            return "macos", None

        def build_linux():
            self._build_linux(dl, recipe, icon_png, direct_url)
            return "linux", None

        def build_ios():
            meta = self._build_ios(dl, recipe, icon_png, base_url)
            return "ios", meta

        def build_android():
            meta = self._build_android(dl, recipe, icon_png, direct_url)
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
        custom_icon, rejected = self._custom_icon_png(recipe.get("_custom_icon_data_url"))
        if rejected:
            recipe["_icon_rejected"] = rejected
        if custom_icon:
            return custom_icon
        if recipe.get("source_type") == "html":
            # Content is local. A flat-color favicon is not an icon.
            local, rejected = self._local_site_icon(recipe, site_dir)
            if rejected:
                recipe["_icon_rejected"] = rejected
            return local
        url = recipe["url"]
        host = urlparse(url).netloc.lower()
        cache_key = f"icon:{host}"
        cached = icon_cache.get(cache_key)
        if cached and not is_unusable_icon(cached):
            return cached
        if icon_miss_cache.get(cache_key) is not None:
            # Recent sweep found nothing usable — skip re-fetching for ~60s.
            return None
        candidates = self._collect_icon_candidates(url)
        picked = self._choose_best_icon(candidates)
        best, saw_solid = (None, False)
        if isinstance(picked, tuple):
            best = picked[0]
            saw_solid = bool(picked[1]) if len(picked) > 1 else False
        elif picked:
            best = picked
        if saw_solid and not best:
            recipe["_icon_rejected"] = "solid"
        if best:
            icon_cache.set(cache_key, best)
            return best
        icon_miss_cache.set(cache_key, b"")
        return None

    def _usable_icon(self, png):
        if not png or is_unusable_icon(png):
            return None
        return png

    def _local_site_icon(self, recipe, site_dir=None):
        """Favicon extracted from the staged HTML bundle (PNG or ICO → PNG)."""
        site_dir = site_dir if site_dir is not None else self._generated_root() / recipe["id"] / "site"
        if not site_dir.is_dir():
            return None, None
        meta = html_site.extract_site_meta(site_dir)
        raw = meta.get("icon_png")
        if not raw:
            return None, None
        png = self._normalize_to_png(raw)
        if png and is_unusable_icon(png):
            return None, "solid"
        return png, None

    def _custom_icon_png(self, data_url):
        """Return ``(png_or_None, reject_reason_or_None)``.

        A picture that is 90% one color is refused. Callers keep building
        the app and simply ship it without that icon.
        """
        if not data_url:
            return None, None
        match = self._DATA_URL_RE.match(str(data_url))
        if not match:
            return None, None
        try:
            raw = base64.b64decode(match.group("data"), validate=False)
        except Exception:
            return None, None
        png = self._normalize_uploaded_icon(raw)
        if not png:
            return None, None
        if is_unusable_icon(png):
            return None, "solid"
        return png, None

    def _normalize_uploaded_icon(self, raw_bytes):
        try:
            with Image.open(io.BytesIO(raw_bytes)) as image:
                image = ImageOps.exif_transpose(image).convert("RGBA")
                image.thumbnail((512, 512), Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
                x = (512 - image.width) // 2
                y = (512 - image.height) // 2
                canvas.paste(image, (x, y), image)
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

    def _collect_icon_candidates(self, page_url):
        scored = []
        parsed = urlparse(page_url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        html_bytes = self._fetch_url_bytes(page_url, timeout=10, use_cache=True)
        html = html_bytes.decode("utf-8", errors="ignore") if html_bytes else ""

        if html:
            doc = parse_html_metadata(html)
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
                manifest_href = attrs.get("href", "").strip()
                if not manifest_href:
                    continue
                manifest_url = urljoin(page_url, manifest_href)
                for size, icon_url in self._icons_from_manifest(manifest_url):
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

    def _icons_from_manifest(self, manifest_url):
        """Parse a Web App Manifest and yield (size, absolute_url) for each icon."""
        # The same URL is fetched on every build of this site (the analysis
        # step may have grabbed it too), so go through the HTML cache.
        data = self._fetch_url_bytes(manifest_url, timeout=6, use_cache=True)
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

    def _choose_best_icon(self, candidate_urls):
        best_png = None
        best_dim = 0
        limit = int(config.icon_candidate_limit() or 6)
        timeout = float(config.icon_fetch_timeout() or 4)
        urls = list(candidate_urls[:limit])
        saw_solid = False
        if not urls:
            return None, saw_solid

        def fetch_one(url):
            data = self._fetch_url_bytes(url, timeout=timeout)
            if not data:
                return None
            png = self._normalize_to_png(data)
            if not png:
                return None
            return png, self._png_dimension(png), url

        # No "good-enough" racing: candidate priority encodes which source is
        # likely best, and completion-by-size made a fast 96px ico beat a slow
        # 512px apple-touch-icon. But once a PERFECT (512px, non-solid) icon is
        # in hand nothing can beat it — stop waiting on the slow tail (often
        # third-party favicon services) instead of paying the slowest timeout.
        workers = max(1, min(6, len(urls)))
        pool = ThreadPoolExecutor(max_workers=workers)
        futures = [pool.submit(fetch_one, url) for url in urls]
        try:
            for future in as_completed(futures):
                try:
                    result = future.result()
                except Exception:  # noqa: BLE001 - one bad candidate must not sink the sweep
                    continue
                if not result:
                    continue
                png, dim, _url = result
                if is_unusable_icon(png):
                    saw_solid = True
                    continue
                if dim > best_dim:
                    best_dim = dim
                    best_png = png
                if best_dim >= self.ICON_PERFECT_DIM:
                    break
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        return best_png, saw_solid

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
        favicon = _esc(f"{base}/icon.png" if (app_dir / "icon.png").exists()
            else f"https://www.google.com/s2/favicons?domain={parsed.netloc}&sz=128")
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
                    f'<a href="{base}/download/{key}" class="plat-badge plat-dl" data-i18n="{action_key}">'
                    f'{"Install" if key == "ios" else "Download"}</a>'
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
        dl_i18n = self._download_page_translations()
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
  if(ic)ic.addEventListener("error",function(){{ic.style.display="none";}});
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
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&family=Noto+Serif+SC:wght@600;700&family=Spectral:wght@600;700&display=swap" rel="stylesheet">
<style>
:root{{
  color-scheme:light;
  --paper:#f7f3ec;
  --paper-strong:#fbf8f3;
  --paper-deep:#efe7db;
  --surface:#fbf8f3;
  --surface-strong:#fbf8f3;
  --ink:#1e1914;
  --ink-hover:#2e2620;
  --ink-soft:rgba(30,25,20,.68);
  --ink-faint:#6a6560;
  --line:rgba(30,25,20,.1);
  --line-strong:rgba(30,25,20,.16);
  --accent:#c97953;
  --accent-text:#8a4b2d;
  --on-accent:#fff8f2;
  --success-bg:#d9f4e4;
  --success-fg:#17603d;
  --warn-bg:#f8ebc7;
  --warn-fg:#8b6114;
  --avatar-bg:#efe5d6;
  --avatar-fg:#8a7a64;
  --star-off:#ddd3c4;
  --star-on:#e8a33d;
}}
*{{margin:0;padding:0;box-sizing:border-box}}
html{{-webkit-font-smoothing:antialiased}}
body{{
  min-height:100vh;
  font-family:'Inter',system-ui,sans-serif;
  color:var(--ink);
  background:var(--paper);
}}
a{{color:inherit;text-decoration:none}}
.page{{max-width:1100px;margin:0 auto;padding:26px 28px 52px}}
.nav{{display:flex;align-items:center;justify-content:space-between;padding-bottom:18px;border-bottom:1px solid var(--line)}}
.brand{{display:inline-flex;align-items:center;gap:12px;font-size:1.15rem;font-weight:700}}
.brand img{{display:block;width:28px;height:28px;border-radius:8px;object-fit:cover}}
.brand-note{{font-size:.82rem;color:var(--ink-soft);letter-spacing:.14em;text-transform:uppercase}}
.nav-right{{display:inline-flex;align-items:center;gap:14px}}
#dl-lang{{appearance:none;-webkit-appearance:none;font:inherit;font-size:.9rem;color:var(--ink);background-color:var(--surface);background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23736357' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 12px center;border:1px solid var(--line-strong);border-radius:8px;padding:7px 32px 7px 14px;cursor:pointer}}
[dir="rtl"] #dl-lang{{background-position:left 12px center;padding:7px 14px 7px 32px}}
.download-page{{max-width:920px;margin:0 auto;padding-top:46px}}
.app-hero{{text-align:center;padding:4px 0 0}}
.icon{{display:block;width:84px;height:84px;margin:0 auto 18px;border-radius:20px;flex-shrink:0;object-fit:contain;background:var(--paper-strong);border:1px solid var(--line);padding:8px}}
.eyebrow{{margin-bottom:12px;font-size:.78rem;letter-spacing:.16em;color:var(--ink-faint);text-transform:uppercase;text-align:center}}
.title{{max-width:none;font-family:'Spectral','Noto Serif SC','Songti SC',serif;font-size:clamp(2.4rem,5vw,4rem);font-weight:600;line-height:1.08;letter-spacing:0;text-align:center}}
.app-desc{{max-width:42rem;margin:16px auto 0;font-size:1.02rem;line-height:1.6;color:var(--ink-soft);text-align:center}}
.meta-row{{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:18px}}
.meta-chip{{display:inline-flex;align-items:center;padding:6px 11px;border:1px solid var(--line);border-radius:999px;background:transparent;font-size:.82rem;color:var(--ink-soft)}}
.meta-chip-tag{{border-color:var(--line-strong);background:var(--paper-deep);color:var(--accent-text);font-weight:700}}
.tags-row{{margin-top:16px}}
.source{{margin-top:10px;font-size:.86rem;color:var(--ink-faint);font-family:ui-monospace,SFMono-Regular,Menlo,monospace;text-align:center}}
.app-actions{{display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin-top:22px}}
.action{{display:inline-flex;align-items:center;justify-content:center;height:44px;padding:0 18px;border-radius:10px;border:1px solid var(--line-strong);background:var(--surface);font-size:.94rem;font-weight:600;transition:border-color .18s ease,background .18s ease}}
.action:hover{{border-color:var(--line-strong);background:var(--paper-strong)}}
.app-hero .app-rating{{justify-content:center;margin:18px 0 0}}
.hero-panel{{width:100%;margin-top:34px;padding:24px;border:1px solid var(--line);border-radius:20px;background:var(--surface-strong)}}
.section-label{{margin-bottom:16px;font-size:.8rem;letter-spacing:.14em;color:var(--ink-faint);text-transform:uppercase;text-align:center}}
.platforms{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}
.plat{{display:flex;flex-direction:column;align-items:flex-start;gap:12px;height:100%;padding:16px;border:1px solid var(--line);border-radius:14px;background:var(--surface);transition:border-color .18s ease,background .18s ease}}
.plat:hover{{border-color:var(--line-strong);background:var(--paper-strong)}}
#recommended-device .plat{{max-width:520px;margin-inline:auto}}
#other-devices .platforms{{padding:0 12px 12px}}
.plat .ios-fold{{width:100%;margin-top:0}}
.plat-unavailable{{margin-top:auto;color:var(--ink-soft);font-size:.85rem}}
.plat-dl:hover{{background:var(--ink);color:var(--paper)}}
.plat-icon{{width:38px;height:38px;display:flex;align-items:center;justify-content:center;flex-shrink:0;border-radius:10px;background:var(--paper-strong);border:1px solid var(--line)}}
.plat-icon svg{{width:22px;height:22px;fill:currentColor;display:block}}
.plat-icon-windows{{color:#1889d6}}
.plat-icon-apple{{color:#181412}}
.plat-icon-linux{{color:#3f6b4c}}
.plat-icon-android{{color:#4f8f4b}}
.plat-info{{width:100%;flex:1;min-width:0}}
.plat-name{{display:flex;align-items:center;flex-wrap:wrap;gap:4px;font-size:.96rem;font-weight:700}}
.plat-detail{{margin-top:4px;font-size:.8rem;color:var(--ink-soft);line-height:1.5}}
.plat-badge{{display:inline-flex;align-items:center;justify-content:center;width:100%;min-width:0;height:34px;margin-top:auto;padding:0 12px;border-radius:8px;background:var(--accent);color:var(--on-accent);font-size:.82rem;font-weight:700;white-space:nowrap}}
.ios-badge{{display:inline-flex;align-items:center;height:24px;padding:0 9px;border-radius:999px;font-size:.74rem;font-weight:700;white-space:nowrap}}
.ios-badge-ok{{background:var(--success-bg);color:var(--success-fg)}}
.ios-badge-warn{{background:var(--warn-bg);color:var(--warn-fg)}}
.android-badge{{display:inline-flex;align-items:center;height:21px;margin-left:4px;padding:0 7px;border-radius:999px;font-size:.68rem;font-weight:700;vertical-align:middle;white-space:nowrap}}
.android-badge-ok{{background:var(--success-bg);color:var(--success-fg)}}
.android-badge-warn{{background:var(--warn-bg);color:var(--warn-fg)}}
.ios-copy{{font-size:.88rem;line-height:1.7;color:var(--ink-soft)}}
.ios-steps{{margin-top:12px;padding-left:18px;color:var(--ink-soft);font-size:.82rem;line-height:1.7}}
.fold{{margin-top:16px;border:1px solid var(--line);border-radius:14px;background:var(--surface)}}
.about-fold{{margin-top:20px}}
.fold>summary{{display:flex;align-items:center;gap:10px;padding:13px 16px;font-size:.9rem;font-weight:700;cursor:pointer;list-style:none;color:var(--ink)}}
.fold>summary::-webkit-details-marker{{display:none}}
.fold>summary::after{{content:"";margin-left:auto;width:7px;height:7px;flex:none;border-right:2px solid var(--ink-faint);border-bottom:2px solid var(--ink-faint);transform:rotate(45deg);transition:transform .18s ease}}
.fold[open]>summary::after{{transform:rotate(225deg)}}
.fold-body{{padding:0 16px 14px;font-size:.86rem;line-height:1.7;color:var(--ink-soft)}}
.fold-body p+p{{margin-top:8px}}
.fold-body .ios-steps{{margin-top:10px}}
.about-text{{white-space:pre-line;font-size:.92rem;color:var(--ink)}}
.about-imgs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin-top:10px}}
.about-imgs img{{width:100%;display:block;border-radius:10px;border:1px solid var(--line)}}
@media (max-width:720px){{
  .page{{padding:18px 18px 40px}}
  .nav-right{{gap:8px}}
  .brand-note{{display:none}}
  #dl-lang{{max-width:6.5rem}}
  .download-page{{padding-top:30px}}
  .icon{{width:72px;height:72px;border-radius:18px}}
  .title{{font-size:clamp(2rem,9vw,2.8rem)}}
  .platforms{{grid-template-columns:1fr}}
  .app-actions{{flex-direction:column}}
  .action{{width:100%}}
  .hero-panel,.community-sec{{padding:18px}}
}}
/* --- community: creator card / comments / ratings --- */
.community-sec{{width:100%;margin-top:20px;padding:24px;border:1px solid var(--line);border-radius:20px;background:var(--surface)}}
.community-sec .section-label{{text-align:left}}
.app-rating{{display:flex;align-items:center;gap:8px;margin-bottom:16px}}
.stars{{color:var(--star-off);letter-spacing:2px;font-size:1rem}}
.stars .on{{color:var(--star-on)}}
.rating-num{{font-weight:700}}
.rating-cnt,.rating-none{{color:var(--ink-soft);font-size:.85rem}}
.creator-wrap{{margin-bottom:18px}}
#creator-card{{display:block}}
.creator-head{{display:flex;align-items:center;gap:12px;text-decoration:none;color:inherit}}
.creator-avatar{{width:46px;height:46px;border-radius:50%;object-fit:cover;border:1px solid var(--line-strong)}}
.avatar-fallback{{display:inline-flex;align-items:center;justify-content:center;background:var(--avatar-bg);color:var(--avatar-fg);font-weight:700;font-size:.95rem}}
.creator-meta{{display:flex;flex-direction:column;min-width:0}}
.creator-label{{font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;color:var(--ink-soft)}}
.creator-name{{font-weight:700;font-size:1.02rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.creator-num{{font-style:normal;color:var(--ink-soft);font-weight:500;font-size:.85rem}}
.creator-bio{{margin-top:10px;font-size:.9rem;line-height:1.7;color:var(--ink-soft);max-width:34rem}}
.creator-bio code{{background:var(--paper-deep);padding:1px 5px;border-radius:4px;font-size:.85em}}
.creator-bio a{{color:var(--accent)}}
.other-apps{{display:flex;flex-wrap:wrap;gap:8px}}
.other-app{{display:inline-flex;align-items:center;gap:8px;padding:6px 12px 6px 6px;border:1px solid var(--line);border-radius:999px;background:var(--surface);text-decoration:none;color:var(--ink);font-size:.85rem;max-width:220px}}
.other-app img{{width:22px;height:22px;border-radius:6px;object-fit:cover}}
.other-app-dot{{width:22px;height:22px;border-radius:6px;background:var(--paper-deep)}}
.other-app-name{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.comments-wrap{{margin-top:20px}}
.comment-form{{display:flex;flex-direction:column;gap:8px;margin-bottom:16px}}
.comment-form textarea{{font:inherit;font-size:.92rem;padding:10px 12px;border:1px solid var(--line-strong);border-radius:10px;background:var(--surface);color:var(--ink);resize:vertical;min-height:64px}}
.comment-form button[type=submit]{{align-self:flex-end;font:inherit;font-size:.88rem;font-weight:600;padding:8px 20px;border:none;border-radius:8px;background:var(--ink);color:var(--paper);cursor:pointer}}
.comment-form button[disabled]{{opacity:.5;cursor:default}}
.picker-label{{font-size:.85rem;color:var(--ink-soft)}}
.picker-label em{{font-style:normal;opacity:.7}}
.pick-star{{background:none;border:none;font-size:1.25rem;color:var(--star-off);cursor:pointer;padding:0 2px}}
.pick-star.on{{color:var(--star-on)}}
.comment{{border-top:1px solid var(--line);padding:12px 0}}
.comment-head{{display:flex;align-items:center;gap:10px}}
.comment-head-link{{display:flex;align-items:center;gap:10px;flex:1;min-width:0;text-decoration:none;color:inherit}}
.comment-avatar{{width:30px;height:30px;border-radius:50%;object-fit:cover;font-size:.7rem}}
.comment-who{{display:flex;align-items:baseline;gap:6px;min-width:0}}
.comment-who b{{font-size:.9rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.comment-when{{flex:none;font-size:.75rem;color:var(--ink-soft)}}
.comment-body{{margin:6px 0 0 40px;font-size:.9rem;line-height:1.65;word-break:break-word}}
.comment-del{{flex:none;background:none;border:none;color:var(--ink-soft);font-size:.75rem;cursor:pointer;text-decoration:underline}}
.comments-empty{{color:var(--ink-soft);font-size:.9rem}}
.report-wrap{{margin-top:18px;text-align:right}}
.report-link{{background:none;border:none;color:var(--ink-soft);font-size:.8rem;cursor:pointer;text-decoration:underline;padding:4px}}
.report-link:hover{{color:var(--danger)}}
</style>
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
      <img src="{favicon}" alt="{name_esc}" class="icon">
      <p class="eyebrow" data-i18n="eyebrow">INSTALLATION / DOWNLOAD</p>
      <h1 class="title">{name_esc}</h1>
      {desc_html}
      {tags_row}
      <p class="source">{source_host}</p>
      <div id="app-rating" class="app-rating"></div>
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
<script src="/js/community.js?v=20261125-project-path"></script>
</body>
</html>"""
        return html

    def _download_page_translations(self) -> dict:
        """Translation tables for the in-page language switcher on the download
        page (10 languages). '{name}' in pageTitle is filled in by the page JS."""
        return {
            "en": {
                "pageTitle": "{name} — Download | WebToApp",
                "navDownload": "Download",
                "eyebrow": "INSTALLATION / DOWNLOAD",
                "aboutTitle": "About this page",
                "chipPlatforms": "5 platforms ready",
                "chipIcons": "Real icons built in",
                "chipShare": "Link is shareable",
                "heroDesc": "This is not an app store page, just this site's install entry. Pick your device, then download to install, unzip, or add to the iPhone home screen.",
                "appSub": "The multi-platform installers and config profile generated for this site. You can send this page directly to users without explaining the download paths.",
                "openSite": "Open original site",
                "openApp": "Open app",
                "downloadIosProfile": "Download iPhone profile",
                "iosTitle": "iPhone install guide",
                "iosBadgeSigned": "Signed",
                "iosBadgeUnsigned": "Unsigned, but still installable",
                "iosCopy": "iPhone and iPad don't need a separate page. Download the profile right in Safari, then finish installing in Settings and the icon appears on your home screen.",
                "iosStep1": "In Safari, download the profile above.",
                "iosStep2": "Download the .mobileconfig profile",
                "iosStep3": "Open \u201cProfile Downloaded\u201d in Settings and finish installing",
                "iosStep4": "Return to the home screen and tap the icon to open",
                "chooseDevice": "Choose your device",
                "recommendedDevice": "Install on this device",
                "otherDevices": "Other devices",
                "actionDownloadPwa": "Download PWA package",
                "unavailableDevice": "Download unavailable",
                "footnote": "On iPhone install via Safari; on desktop just unzip after downloading. Android ships an installer, while macOS and Windows keep the app icon.",
                "actionInstall": "Install",
                "actionDownload": "Download",
                "platIosDetail": ".mobileconfig \u00b7 download & install via Safari",
                "platAndroidDetail": ".apk / .zip \u00b7 install directly or unzip",
                "platAndroidApkDetail": ".apk \u00b7 signed WebView installer",
                "platAndroidZipDetail": ".zip \u00b7 lightweight PWA package",
                "androidBadgeApk": "Signed APK",
                "androidBadgeZip": "PWA package",
                "platMacDetail": ".zip \u00b7 native .app icon \u00b7 drag to Applications",
                "platWinDetail": ".zip \u00b7 native icon \u00b7 unzip and run",
                "platLinuxDetail": ".tar.gz \u00b7 desktop icon included \u00b7 unzip and run",
            },
            "zh": {
                "pageTitle": "{name} — 下载安装 | WebToApp",
                "navDownload": "下载",
                "eyebrow": "INSTALLATION / 下载页",
                "aboutTitle": "关于本页",
                "chipPlatforms": "5 个平台已就绪",
                "chipIcons": "真实图标已内置",
                "chipShare": "链接可直接分享",
                "heroDesc": "这不是一个市场页，只是这个网站的安装入口。选好你的设备，下载后就可以直接安装、解压，或者在 iPhone 上添加到主屏幕。",
                "appSub": "为当前站点生成的多端安装包与安装描述文件。你可以直接把这个页面发给用户，不需要再解释下载路径。",
                "openSite": "打开原站",
                "openApp": "打开应用",
                "downloadIosProfile": "下载 iPhone 描述文件",
                "iosTitle": "iPhone 安装说明",
                "iosBadgeSigned": "已签名",
                "iosBadgeUnsigned": "未签名，但仍可安装",
                "iosCopy": "iPhone 和 iPad 不需要单独跳去另一个页面。直接在 Safari 里下载描述文件，然后去设置里完成安装，桌面就会出现图标。",
                "iosStep1": "在 Safari 中下载上方的描述文件。",
                "iosStep2": "下载 .mobileconfig 描述文件",
                "iosStep3": "打开“设置”中的“已下载描述文件”并完成安装",
                "iosStep4": "回到桌面，点击图标即可打开",
                "chooseDevice": "选择设备",
                "recommendedDevice": "在此设备上安装",
                "otherDevices": "其他设备",
                "actionDownloadPwa": "下载 PWA 包",
                "unavailableDevice": "暂不可下载",
                "footnote": "iPhone 请在 Safari 中安装；桌面端下载后直接解压即可。Android 提供安装包，macOS 与 Windows 会保留应用图标。",
                "actionInstall": "安装",
                "actionDownload": "下载",
                "platIosDetail": ".mobileconfig · Safari 下载并安装描述文件",
                "platAndroidDetail": ".apk / .zip · 直接安装或解压使用",
                "platAndroidApkDetail": ".apk · 已签名 WebView 安装包",
                "platAndroidZipDetail": ".zip · 轻量 PWA 包",
                "androidBadgeApk": "已签名 APK",
                "androidBadgeZip": "PWA 包",
                "platMacDetail": ".zip · 原生 .app 图标 · 拖入应用文件夹",
                "platWinDetail": ".zip · 原生图标 · 解压即用",
                "platLinuxDetail": ".tar.gz · 桌面图标已内置 · 解压运行",
            },
            "ja": {
                "pageTitle": "{name} — ダウンロード | WebToApp",
                "navDownload": "ダウンロード",
                "eyebrow": "INSTALLATION / ダウンロード",
                "aboutTitle": "このページについて",
                "chipPlatforms": "5 プラットフォーム対応",
                "chipIcons": "実アイコン内蔵",
                "chipShare": "リンク共有可",
                "heroDesc": "これはアプリストアのページではなく、このサイトのインストール入口です。デバイスを選び、ダウンロードしてインストール・解凍、または iPhone のホーム画面に追加してください。",
                "appSub": "このサイト向けに生成したマルチプラットフォームのインストーラーと構成プロファイルです。このページをそのままユーザーに送れます。ダウンロード手順を説明する必要はありません。",
                "openSite": "元のサイトを開く",
                "openApp": "アプリを開く",
                "downloadIosProfile": "iPhone プロファイルをダウンロード",
                "iosTitle": "iPhone インストール手順",
                "iosBadgeSigned": "署名済み",
                "iosBadgeUnsigned": "未署名ですがインストール可能",
                "iosCopy": "iPhone と iPad は別ページに移動する必要はありません。Safari でプロファイルをダウンロードし、設定でインストールを完了するとホーム画面にアイコンが表示されます。",
                "iosStep1": "Safari で上のプロファイルをダウンロードします。",
                "iosStep2": ".mobileconfig プロファイルをダウンロード",
                "iosStep3": "設定の「ダウンロード済みプロファイル」を開いてインストールを完了",
                "iosStep4": "ホーム画面に戻り、アイコンをタップして開く",
                "chooseDevice": "デバイスを選択",
                "recommendedDevice": "この端末にインストール",
                "otherDevices": "その他の端末",
                "actionDownloadPwa": "PWA パッケージをダウンロード",
                "unavailableDevice": "ダウンロード不可",
                "footnote": "iPhone は Safari でインストール。デスクトップはダウンロード後に解凍するだけ。Android はインストーラー、macOS と Windows はアプリアイコンを保持します。",
                "actionInstall": "インストール",
                "actionDownload": "ダウンロード",
                "platIosDetail": ".mobileconfig · Safari でダウンロードしてインストール",
                "platAndroidDetail": ".apk / .zip · そのままインストールまたは解凍",
                "platAndroidApkDetail": ".apk · 署名済み WebView インストーラー",
                "platAndroidZipDetail": ".zip · 軽量 PWA パッケージ",
                "androidBadgeApk": "署名済み APK",
                "androidBadgeZip": "PWA パッケージ",
                "platMacDetail": ".zip · ネイティブ .app アイコン · アプリケーションにドラッグ",
                "platWinDetail": ".zip · ネイティブアイコン · 解凍して実行",
                "platLinuxDetail": ".tar.gz · デスクトップアイコン内蔵 · 解凍して実行",
            },
            "ar": {
                "pageTitle": "{name} — تنزيل | WebToApp",
                "navDownload": "تنزيل",
                "eyebrow": "INSTALLATION / التثبيت",
                "aboutTitle": "حول هذه الصفحة",
                "chipPlatforms": "5 منصات جاهزة",
                "chipIcons": "أيقونات حقيقية مدمجة",
                "chipShare": "الرابط قابل للمشاركة",
                "heroDesc": "هذه ليست صفحة متجر تطبيقات، بل مجرد مدخل التثبيت لهذا الموقع. اختر جهازك، ثم نزّل للتثبيت أو فك الضغط أو الإضافة إلى الشاشة الرئيسية في iPhone.",
                "appSub": "حِزم التثبيت متعددة المنصات وملف التهيئة المُولّدة لهذا الموقع. يمكنك إرسال هذه الصفحة مباشرةً إلى المستخدمين دون شرح مسارات التنزيل.",
                "openSite": "فتح الموقع الأصلي",
                "openApp": "فتح التطبيق",
                "downloadIosProfile": "تنزيل ملف تعريف iPhone",
                "iosTitle": "دليل تثبيت iPhone",
                "iosBadgeSigned": "موقّع",
                "iosBadgeUnsigned": "غير موقّع، لكن قابل للتثبيت",
                "iosCopy": "لا يحتاج iPhone وiPad إلى صفحة منفصلة. نزّل ملف التعريف مباشرةً في Safari، ثم أكمل التثبيت من الإعدادات وستظهر الأيقونة على الشاشة الرئيسية.",
                "iosStep1": "نزّل ملف التعريف أعلاه في Safari.",
                "iosStep2": "نزّل ملف تعريف .mobileconfig",
                "iosStep3": "افتح \u201cملف التعريف الذي تم تنزيله\u201d في الإعدادات وأكمل التثبيت",
                "iosStep4": "ارجع إلى الشاشة الرئيسية واضغط الأيقونة لفتحه",
                "chooseDevice": "اختر جهازك",
                "recommendedDevice": "التثبيت على هذا الجهاز",
                "otherDevices": "الأجهزة الأخرى",
                "actionDownloadPwa": "تنزيل حزمة PWA",
                "unavailableDevice": "التنزيل غير متاح",
                "footnote": "على iPhone ثبّت عبر Safari؛ على سطح المكتب فك الضغط بعد التنزيل. يوفّر Android حزمة تثبيت، بينما يحتفظ macOS وWindows بأيقونة التطبيق.",
                "actionInstall": "تثبيت",
                "actionDownload": "تنزيل",
                "platIosDetail": ".mobileconfig · التنزيل والتثبيت عبر Safari",
                "platAndroidDetail": ".apk / .zip · التثبيت مباشرةً أو فك الضغط",
                "platAndroidApkDetail": ".apk · مثبت WebView موقّع",
                "platAndroidZipDetail": ".zip · حزمة PWA خفيفة",
                "androidBadgeApk": "APK موقّع",
                "androidBadgeZip": "حزمة PWA",
                "platMacDetail": ".zip · أيقونة .app أصلية · اسحبها إلى التطبيقات",
                "platWinDetail": ".zip · أيقونة أصلية · فك الضغط والتشغيل",
                "platLinuxDetail": ".tar.gz · أيقونة سطح المكتب مدمجة · فك الضغط والتشغيل",
            },
            "ru": {
                "pageTitle": "{name} — Скачать | WebToApp",
                "navDownload": "Скачать",
                "eyebrow": "INSTALLATION / УСТАНОВКА",
                "aboutTitle": "Об этой странице",
                "chipPlatforms": "5 платформ готовы",
                "chipIcons": "Настоящие значки встроены",
                "chipShare": "Ссылкой можно делиться",
                "heroDesc": "Это не страница магазина приложений, а просто точка установки этого сайта. Выберите устройство, затем скачайте, чтобы установить, распаковать или добавить на главный экран iPhone.",
                "appSub": "Кроссплатформенные установщики и профиль конфигурации, созданные для этого сайта. Эту страницу можно отправлять пользователям без объяснения путей загрузки.",
                "openSite": "Открыть исходный сайт",
                "openApp": "Открыть приложение",
                "downloadIosProfile": "Скачать профиль iPhone",
                "iosTitle": "Инструкция по установке на iPhone",
                "iosBadgeSigned": "Подписано",
                "iosBadgeUnsigned": "Без подписи, но устанавливается",
                "iosCopy": "Для iPhone и iPad не нужна отдельная страница. Скачайте профиль прямо в Safari, затем завершите установку в Настройках — значок появится на главном экране.",
                "iosStep1": "Скачайте профиль выше в Safari.",
                "iosStep2": "Скачайте профиль .mobileconfig",
                "iosStep3": "Откройте «Загруженный профиль» в Настройках и завершите установку",
                "iosStep4": "Вернитесь на главный экран и нажмите значок, чтобы открыть",
                "chooseDevice": "Выберите устройство",
                "recommendedDevice": "Установить на это устройство",
                "otherDevices": "Другие устройства",
                "actionDownloadPwa": "Скачать пакет PWA",
                "unavailableDevice": "Загрузка недоступна",
                "footnote": "На iPhone устанавливайте через Safari; на десктопе просто распакуйте после загрузки. Android поставляется с установщиком, а macOS и Windows сохраняют значок приложения.",
                "actionInstall": "Установить",
                "actionDownload": "Скачать",
                "platIosDetail": ".mobileconfig · загрузка и установка через Safari",
                "platAndroidDetail": ".apk / .zip · установка напрямую или распаковка",
                "platAndroidApkDetail": ".apk · подписанный WebView-установщик",
                "platAndroidZipDetail": ".zip · лёгкий PWA-пакет",
                "androidBadgeApk": "Подписанный APK",
                "androidBadgeZip": "PWA-пакет",
                "platMacDetail": ".zip · родной значок .app · перетащите в Программы",
                "platWinDetail": ".zip · родной значок · распакуйте и запустите",
                "platLinuxDetail": ".tar.gz · значок рабочего стола включён · распакуйте и запустите",
            },
            "es": {
                "pageTitle": "{name} — Descargar | WebToApp",
                "navDownload": "Descargar",
                "eyebrow": "INSTALLATION / INSTALACIÓN",
                "aboutTitle": "Acerca de esta página",
                "chipPlatforms": "5 plataformas listas",
                "chipIcons": "Iconos reales incluidos",
                "chipShare": "Enlace para compartir",
                "heroDesc": "Esta no es una página de tienda de apps, solo la entrada de instalación de este sitio. Elige tu dispositivo y descarga para instalar, descomprimir o añadir a la pantalla de inicio del iPhone.",
                "appSub": "Los instaladores multiplataforma y el perfil de configuración generados para este sitio. Puedes enviar esta página directamente a los usuarios sin explicar las rutas de descarga.",
                "openSite": "Abrir sitio original",
                "openApp": "Abrir aplicación",
                "downloadIosProfile": "Descargar perfil de iPhone",
                "iosTitle": "Guía de instalación en iPhone",
                "iosBadgeSigned": "Firmado",
                "iosBadgeUnsigned": "Sin firmar, pero instalable",
                "iosCopy": "iPhone y iPad no necesitan otra página. Descarga el perfil en Safari, luego termina de instalar en Ajustes y el icono aparecerá en la pantalla de inicio.",
                "iosStep1": "Descarga el perfil de arriba en Safari.",
                "iosStep2": "Descarga el perfil .mobileconfig",
                "iosStep3": "Abre \u201cPerfil descargado\u201d en Ajustes y termina de instalar",
                "iosStep4": "Vuelve a la pantalla de inicio y toca el icono para abrir",
                "chooseDevice": "Elige tu dispositivo",
                "recommendedDevice": "Instalar en este dispositivo",
                "otherDevices": "Otros dispositivos",
                "actionDownloadPwa": "Descargar paquete PWA",
                "unavailableDevice": "Descarga no disponible",
                "footnote": "En iPhone instala con Safari; en escritorio solo descomprime tras descargar. Android incluye un instalador, mientras que macOS y Windows conservan el icono de la app.",
                "actionInstall": "Instalar",
                "actionDownload": "Descargar",
                "platIosDetail": ".mobileconfig · descarga e instala con Safari",
                "platAndroidDetail": ".apk / .zip · instala directamente o descomprime",
                "platAndroidApkDetail": ".apk · instalador WebView firmado",
                "platAndroidZipDetail": ".zip · paquete PWA ligero",
                "androidBadgeApk": "APK firmado",
                "androidBadgeZip": "Paquete PWA",
                "platMacDetail": ".zip · icono nativo .app · arrastra a Aplicaciones",
                "platWinDetail": ".zip · icono nativo · descomprime y ejecuta",
                "platLinuxDetail": ".tar.gz · icono de escritorio incluido · descomprime y ejecuta",
            },
            "pt": {
                "pageTitle": "{name} — Baixar | WebToApp",
                "navDownload": "Baixar",
                "eyebrow": "INSTALLATION / INSTALAÇÃO",
                "aboutTitle": "Sobre esta página",
                "chipPlatforms": "5 plataformas prontas",
                "chipIcons": "Ícones reais incluídos",
                "chipShare": "Link compartilhável",
                "heroDesc": "Esta não é uma página de loja de apps, apenas a entrada de instalação deste site. Escolha seu dispositivo e baixe para instalar, descompactar ou adicionar à tela inicial do iPhone.",
                "appSub": "Os instaladores multiplataforma e o perfil de configuração gerados para este site. Você pode enviar esta página diretamente aos usuários sem explicar os caminhos de download.",
                "openSite": "Abrir site original",
                "openApp": "Abrir aplicativo",
                "downloadIosProfile": "Baixar perfil do iPhone",
                "iosTitle": "Guia de instalação no iPhone",
                "iosBadgeSigned": "Assinado",
                "iosBadgeUnsigned": "Não assinado, mas instalável",
                "iosCopy": "iPhone e iPad não precisam de outra página. Baixe o perfil no Safari, depois conclua a instalação em Ajustes e o ícone aparecerá na tela inicial.",
                "iosStep1": "Baixe o perfil acima no Safari.",
                "iosStep2": "Baixe o perfil .mobileconfig",
                "iosStep3": "Abra \u201cPerfil Baixado\u201d em Ajustes e conclua a instalação",
                "iosStep4": "Volte à tela inicial e toque no ícone para abrir",
                "chooseDevice": "Escolha seu dispositivo",
                "recommendedDevice": "Instalar neste dispositivo",
                "otherDevices": "Outros dispositivos",
                "actionDownloadPwa": "Baixar pacote PWA",
                "unavailableDevice": "Download indisponível",
                "footnote": "No iPhone instale via Safari; no desktop apenas descompacte após baixar. O Android traz um instalador, enquanto macOS e Windows mantêm o ícone do app.",
                "actionInstall": "Instalar",
                "actionDownload": "Baixar",
                "platIosDetail": ".mobileconfig · baixe e instale via Safari",
                "platAndroidDetail": ".apk / .zip · instale direto ou descompacte",
                "platAndroidApkDetail": ".apk · instalador WebView assinado",
                "platAndroidZipDetail": ".zip · pacote PWA leve",
                "androidBadgeApk": "APK assinado",
                "androidBadgeZip": "Pacote PWA",
                "platMacDetail": ".zip · ícone nativo .app · arraste para Aplicativos",
                "platWinDetail": ".zip · ícone nativo · descompacte e execute",
                "platLinuxDetail": ".tar.gz · ícone de desktop incluído · descompacte e execute",
            },
            "fr": {
                "pageTitle": "{name} — Télécharger | WebToApp",
                "navDownload": "Télécharger",
                "eyebrow": "INSTALLATION / INSTALLATION",
                "aboutTitle": "À propos de cette page",
                "chipPlatforms": "5 plateformes prêtes",
                "chipIcons": "Vraies icônes intégrées",
                "chipShare": "Lien partageable",
                "heroDesc": "Ce n'est pas une page de boutique d'applications, juste le point d'installation de ce site. Choisissez votre appareil, puis téléchargez pour installer, décompresser ou ajouter à l'écran d'accueil de l'iPhone.",
                "appSub": "Les installateurs multiplateformes et le profil de configuration générés pour ce site. Vous pouvez envoyer cette page directement aux utilisateurs sans expliquer les chemins de téléchargement.",
                "openSite": "Ouvrir le site d'origine",
                "openApp": "Ouvrir l'application",
                "downloadIosProfile": "Télécharger le profil iPhone",
                "iosTitle": "Guide d'installation iPhone",
                "iosBadgeSigned": "Signé",
                "iosBadgeUnsigned": "Non signé, mais installable",
                "iosCopy": "iPhone et iPad n'ont pas besoin d'une page séparée. Téléchargez le profil dans Safari, puis terminez l'installation dans Réglages et l'icône apparaît sur l'écran d'accueil.",
                "iosStep1": "Téléchargez le profil ci-dessus dans Safari.",
                "iosStep2": "Téléchargez le profil .mobileconfig",
                "iosStep3": "Ouvrez \u201cProfil téléchargé\u201d dans Réglages et terminez l'installation",
                "iosStep4": "Revenez à l'écran d'accueil et touchez l'icône pour ouvrir",
                "chooseDevice": "Choisissez votre appareil",
                "recommendedDevice": "Installer sur cet appareil",
                "otherDevices": "Autres appareils",
                "actionDownloadPwa": "Télécharger le paquet PWA",
                "unavailableDevice": "Téléchargement indisponible",
                "footnote": "Sur iPhone, installez via Safari ; sur ordinateur, décompressez après le téléchargement. Android fournit un installateur, tandis que macOS et Windows conservent l'icône de l'app.",
                "actionInstall": "Installer",
                "actionDownload": "Télécharger",
                "platIosDetail": ".mobileconfig · téléchargez et installez via Safari",
                "platAndroidDetail": ".apk / .zip · installez directement ou décompressez",
                "platAndroidApkDetail": ".apk · installateur WebView signé",
                "platAndroidZipDetail": ".zip · paquet PWA léger",
                "androidBadgeApk": "APK signé",
                "androidBadgeZip": "Paquet PWA",
                "platMacDetail": ".zip · icône native .app · glissez vers Applications",
                "platWinDetail": ".zip · icône native · décompressez et exécutez",
                "platLinuxDetail": ".tar.gz · icône de bureau incluse · décompressez et exécutez",
            },
            "de": {
                "pageTitle": "{name} — Herunterladen | WebToApp",
                "navDownload": "Herunterladen",
                "eyebrow": "INSTALLATION / INSTALLATION",
                "aboutTitle": "Über diese Seite",
                "chipPlatforms": "5 Plattformen bereit",
                "chipIcons": "Echte Icons integriert",
                "chipShare": "Link teilbar",
                "heroDesc": "Dies ist keine App-Store-Seite, nur der Installationseinstieg dieser Website. Wähle dein Gerät und lade herunter, um zu installieren, zu entpacken oder zum iPhone-Startbildschirm hinzuzufügen.",
                "appSub": "Die plattformübergreifenden Installer und das Konfigurationsprofil, die für diese Website erstellt wurden. Du kannst diese Seite direkt an Nutzer senden, ohne die Download-Pfade zu erklären.",
                "openSite": "Originalseite öffnen",
                "openApp": "App öffnen",
                "downloadIosProfile": "iPhone-Profil herunterladen",
                "iosTitle": "iPhone-Installationsanleitung",
                "iosBadgeSigned": "Signiert",
                "iosBadgeUnsigned": "Unsigniert, aber installierbar",
                "iosCopy": "iPhone und iPad brauchen keine separate Seite. Lade das Profil direkt in Safari herunter, schließe die Installation in den Einstellungen ab und das Icon erscheint auf dem Startbildschirm.",
                "iosStep1": "Lade das Profil oben in Safari herunter.",
                "iosStep2": "Lade das .mobileconfig-Profil herunter",
                "iosStep3": "Öffne \u201eGeladenes Profil\u201c in den Einstellungen und schließe die Installation ab",
                "iosStep4": "Kehre zum Startbildschirm zurück und tippe auf das Icon zum Öffnen",
                "chooseDevice": "Gerät auswählen",
                "recommendedDevice": "Auf diesem Gerät installieren",
                "otherDevices": "Andere Geräte",
                "actionDownloadPwa": "PWA-Paket herunterladen",
                "unavailableDevice": "Download nicht verfügbar",
                "footnote": "Auf dem iPhone über Safari installieren; am Desktop nach dem Download einfach entpacken. Android liefert einen Installer, während macOS und Windows das App-Icon behalten.",
                "actionInstall": "Installieren",
                "actionDownload": "Herunterladen",
                "platIosDetail": ".mobileconfig · über Safari herunterladen & installieren",
                "platAndroidDetail": ".apk / .zip · direkt installieren oder entpacken",
                "platAndroidApkDetail": ".apk · signierter WebView-Installer",
                "platAndroidZipDetail": ".zip · leichtes PWA-Paket",
                "androidBadgeApk": "Signiertes APK",
                "androidBadgeZip": "PWA-Paket",
                "platMacDetail": ".zip · natives .app-Icon · in Programme ziehen",
                "platWinDetail": ".zip · natives Icon · entpacken und ausführen",
                "platLinuxDetail": ".tar.gz · Desktop-Icon enthalten · entpacken und ausführen",
            },
            "ko": {
                "pageTitle": "{name} — 다운로드 | WebToApp",
                "navDownload": "다운로드",
                "eyebrow": "INSTALLATION / 다운로드",
                "aboutTitle": "이 페이지 소개",
                "chipPlatforms": "5개 플랫폼 준비됨",
                "chipIcons": "실제 아이콘 내장",
                "chipShare": "링크 공유 가능",
                "heroDesc": "앱 스토어 페이지가 아니라 이 사이트의 설치 입구입니다. 기기를 선택한 뒤 다운로드하여 설치하거나 압축을 풀거나 iPhone 홈 화면에 추가하세요.",
                "appSub": "이 사이트용으로 생성된 멀티 플랫폼 설치 파일과 구성 프로필입니다. 다운로드 경로를 설명하지 않고 이 페이지를 사용자에게 바로 보낼 수 있습니다.",
                "openSite": "원본 사이트 열기",
                "openApp": "앱 열기",
                "downloadIosProfile": "iPhone 프로필 다운로드",
                "iosTitle": "iPhone 설치 안내",
                "iosBadgeSigned": "서명됨",
                "iosBadgeUnsigned": "서명되지 않았지만 설치 가능",
                "iosCopy": "iPhone과 iPad는 별도 페이지가 필요 없습니다. Safari에서 프로필을 다운로드한 뒤 설정에서 설치를 마치면 홈 화면에 아이콘이 나타납니다.",
                "iosStep1": "Safari에서 위의 프로필을 다운로드하세요.",
                "iosStep2": ".mobileconfig 프로필 다운로드",
                "iosStep3": "설정의 “다운로드된 프로필”을 열고 설치를 완료하세요",
                "iosStep4": "홈 화면으로 돌아가 아이콘을 탭해 여세요",
                "chooseDevice": "기기 선택",
                "recommendedDevice": "이 기기에 설치",
                "otherDevices": "다른 기기",
                "actionDownloadPwa": "PWA 패키지 다운로드",
                "unavailableDevice": "다운로드 불가",
                "footnote": "iPhone은 Safari에서 설치하고, 데스크톱은 다운로드 후 압축을 풀면 됩니다. Android는 설치 파일을 제공하며 macOS와 Windows는 앱 아이콘을 유지합니다.",
                "actionInstall": "설치",
                "actionDownload": "다운로드",
                "platIosDetail": ".mobileconfig · Safari로 다운로드 및 설치",
                "platAndroidDetail": ".apk / .zip · 바로 설치하거나 압축 해제",
                "platAndroidApkDetail": ".apk · 서명된 WebView 설치 파일",
                "platAndroidZipDetail": ".zip · 경량 PWA 패키지",
                "androidBadgeApk": "서명된 APK",
                "androidBadgeZip": "PWA 패키지",
                "platMacDetail": ".zip · 네이티브 .app 아이콘 · Applications로 드래그",
                "platWinDetail": ".zip · 네이티브 아이콘 · 압축 해제 후 실행",
                "platLinuxDetail": ".tar.gz · 데스크톱 아이콘 포함 · 압축 해제 후 실행",
            },
        }

    def _pwa_translations(self) -> dict:
        """Translations for the Android PWA shell page (loading + fallback
        notice). '{name}' in loadingTitle is filled in by the page JS."""
        return {
            "en": {
                "loadingTitle": "Opening {name}",
                "loadingSub": "Loading the target site for you",
                "noticeTitle": "This site can't be shown directly in this window",
                "noticeBody": "Some sites block iframes or require the system browser to finish login, payment or redirects. If that happens, go back and use \u201cOpen full\u201d in the top-right of the site preview.",
                "retry": "Reload",
            },
            "zh": {
                "loadingTitle": "正在打开 {name}",
                "loadingSub": "正在为你打开目标站点",
                "noticeTitle": "这个站点无法在当前窗口直接显示",
                "noticeBody": "部分站点会阻止 iframe 或要求系统浏览器完成登录、支付与跳转。遇到这种情况，请返回上一级，在网站预览窗口右上角使用完整打开。",
                "retry": "重新载入",
            },
            "ja": {
                "loadingTitle": "{name} を開いています",
                "loadingSub": "対象サイトを読み込んでいます",
                "noticeTitle": "このサイトはこのウィンドウで直接表示できません",
                "noticeBody": "一部のサイトは iframe をブロックするか、ログイン・支払い・リダイレクトをシステムブラウザで完了するよう求めます。その場合は前の画面に戻り、サイトプレビュー右上の「フルで開く」を使ってください。",
                "retry": "再読み込み",
            },
            "ar": {
                "loadingTitle": "جارٍ فتح {name}",
                "loadingSub": "جارٍ تحميل الموقع المستهدف لك",
                "noticeTitle": "لا يمكن عرض هذا الموقع مباشرةً في هذه النافذة",
                "noticeBody": "تحظر بعض المواقع إطارات iframe أو تتطلب متصفح النظام لإكمال تسجيل الدخول أو الدفع أو إعادة التوجيه. في هذه الحالة، ارجع واستخدم \u201cفتح كامل\u201d في أعلى يمين معاينة الموقع.",
                "retry": "إعادة التحميل",
            },
            "ru": {
                "loadingTitle": "Открываем {name}",
                "loadingSub": "Загружаем целевой сайт для вас",
                "noticeTitle": "Этот сайт нельзя показать прямо в этом окне",
                "noticeBody": "Некоторые сайты блокируют iframe или требуют системный браузер для входа, оплаты или переходов. В этом случае вернитесь назад и используйте «Открыть полностью» в правом верхнем углу предпросмотра сайта.",
                "retry": "Перезагрузить",
            },
            "es": {
                "loadingTitle": "Abriendo {name}",
                "loadingSub": "Cargando el sitio de destino para ti",
                "noticeTitle": "Este sitio no se puede mostrar directamente en esta ventana",
                "noticeBody": "Algunos sitios bloquean los iframes o requieren el navegador del sistema para completar el inicio de sesión, el pago o las redirecciones. Si ocurre, vuelve atrás y usa \u201cAbrir completo\u201d en la esquina superior derecha de la vista previa del sitio.",
                "retry": "Recargar",
            },
            "pt": {
                "loadingTitle": "Abrindo {name}",
                "loadingSub": "Carregando o site de destino para você",
                "noticeTitle": "Este site não pode ser exibido diretamente nesta janela",
                "noticeBody": "Alguns sites bloqueiam iframes ou exigem o navegador do sistema para concluir login, pagamento ou redirecionamentos. Se isso acontecer, volte e use \u201cAbrir completo\u201d no canto superior direito da pré-visualização do site.",
                "retry": "Recarregar",
            },
            "fr": {
                "loadingTitle": "Ouverture de {name}",
                "loadingSub": "Chargement du site cible pour vous",
                "noticeTitle": "Ce site ne peut pas s'afficher directement dans cette fenêtre",
                "noticeBody": "Certains sites bloquent les iframes ou exigent le navigateur système pour terminer la connexion, le paiement ou les redirections. Dans ce cas, revenez en arrière et utilisez \u201cOuvrir en entier\u201d en haut à droite de l'aperçu du site.",
                "retry": "Recharger",
            },
            "de": {
                "loadingTitle": "{name} wird geöffnet",
                "loadingSub": "Die Zielseite wird für dich geladen",
                "noticeTitle": "Diese Seite kann in diesem Fenster nicht direkt angezeigt werden",
                "noticeBody": "Manche Seiten blockieren iframes oder verlangen den System-Browser für Login, Zahlung oder Weiterleitungen. Gehe in dem Fall zurück und nutze \u201eVollständig öffnen\u201c oben rechts in der Seitenvorschau.",
                "retry": "Neu laden",
            },
            "ko": {
                "loadingTitle": "{name} 여는 중",
                "loadingSub": "대상 사이트를 불러오는 중입니다",
                "noticeTitle": "이 사이트는 이 창에서 직접 표시할 수 없습니다",
                "noticeBody": "일부 사이트는 iframe을 차단하거나 로그인, 결제, 리디렉션을 시스템 브라우저에서 완료하도록 요구합니다. 그런 경우 뒤로 가서 사이트 미리보기 오른쪽 위의 \u201c전체 열기\u201d를 사용하세요.",
                "retry": "새로고침",
            },
        }

    def _write_pwa_files(self, app_dir: Path, r: dict, launch_url: str):
        # Prefer the locally-cached high-res icon for the manifest & meta tags.
        icon_path = app_dir / "icon.png"
        if icon_path.exists():
            icon_url = f"/a/{r['id']}/icon.png"
            icon_dim = self._png_dimension(icon_path.read_bytes()) or 256
            icon_sizes = f"{icon_dim}x{icon_dim}"
        else:
            host = r["url"].split("//")[-1].split("/")[0]
            icon_url = f"https://www.google.com/s2/favicons?domain={host}&sz=512"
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
        pwa_i18n = self._pwa_translations()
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
            info.external_attr = 0o755 << 16
            z.writestr(info, launcher)
            if helper_path.exists():
                helper_info = zipfile.ZipInfo(f"{n_fs}.app/Contents/MacOS/{_MACOS_HELPER_NAME}")
                helper_info.external_attr = 0o755 << 16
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
                feature_options=r.get("options") or {},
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
