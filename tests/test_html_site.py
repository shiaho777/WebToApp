"""Tests for the HTML-to-App feature: staging, validation, serving, endpoints."""

import gzip
import io
import json
import os
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from server import html_site
from server.engine.distiller import Distiller


def _zip_bytes(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return buf.getvalue()


INDEX_HTML = b"""<!DOCTYPE html>
<html><head>
<title>My Html App</title>
<meta name="theme-color" content="#123456">
<link rel="apple-touch-icon" href="icon.png">
</head><body><h1>Hello</h1></body></html>"""

TINY_PNG = Distiller()._make_placeholder_png("#123456", 16)


def _pattern_png():
    from PIL import Image
    image = Image.new("RGBA", (8, 8))
    pixels = image.load()
    for y in range(8):
        for x in range(8):
            pixels[x, y] = ((x * 32) % 256, (y * 28) % 256, (x * y * 3) % 256, 255)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


PATTERN_PNG = _pattern_png()


class ValidateAndExtractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_single_html_file_staged_as_index(self):
        dest = self.tmp / "site"
        info = html_site.validate_and_extract(INDEX_HTML, "app.html", dest)
        self.assertEqual((dest / "index.html").read_bytes(), INDEX_HTML)
        self.assertEqual(info["index_name"], "index.html")
        self.assertEqual(info["file_count"], 1)
        self.assertEqual(info["total_bytes"], len(INDEX_HTML))
        self.assertTrue(info["content_hash"])

    def test_zip_with_single_root_flattens(self):
        data = _zip_bytes({"mysite/index.html": INDEX_HTML, "mysite/app.js": b"console.log(1)"})
        dest = self.tmp / "site"
        info = html_site.validate_and_extract(data, "site.zip", dest)
        self.assertEqual((dest / "index.html").read_bytes(), INDEX_HTML)
        self.assertEqual((dest / "app.js").read_bytes(), b"console.log(1)")
        self.assertEqual(info["file_count"], 2)

    def test_zip_keeps_layout_with_root_files(self):
        data = _zip_bytes({"index.html": INDEX_HTML, "img/logo.png": TINY_PNG})
        dest = self.tmp / "site"
        html_site.validate_and_extract(data, "site.zip", dest)
        self.assertTrue((dest / "img" / "logo.png").is_file())

    def test_zip_without_index_rejected(self):
        data = _zip_bytes({"about.html": b"<p>x</p>"})
        dest = self.tmp / "site"
        with self.assertRaises(html_site.HtmlUploadError):
            html_site.validate_and_extract(data, "site.zip", dest)
        self.assertFalse(dest.exists())

    def test_zip_slip_rejected(self):
        data = _zip_bytes({"../evil.txt": b"boom", "index.html": INDEX_HTML})
        dest = self.tmp / "site"
        with self.assertRaises(html_site.HtmlUploadError):
            html_site.validate_and_extract(data, "site.zip", dest)
        self.assertFalse((self.tmp / "evil.txt").exists())

    def test_absolute_path_entry_rejected(self):
        data = _zip_bytes({"/etc/passwd": b"boom"})
        with self.assertRaises(html_site.HtmlUploadError):
            html_site.validate_and_extract(data, "site.zip", self.tmp / "site")

    def test_file_count_cap(self):
        entries = {f"f{i}.txt": b"x" for i in range(5)}
        entries["index.html"] = INDEX_HTML
        data = _zip_bytes(entries)
        with patch.object(html_site.config, "html_site_max_file_count", return_value=3):
            with self.assertRaises(html_site.HtmlUploadError):
                html_site.validate_and_extract(data, "site.zip", self.tmp / "site")

    def test_uncompressed_size_cap(self):
        entries = {"index.html": INDEX_HTML, "big.bin": b"a" * (64 * 1024 + 1)}
        data = _zip_bytes(entries)
        with patch.object(html_site.config, "html_site_max_uncompressed_bytes", return_value=64 * 1024):
            with self.assertRaises(html_site.HtmlUploadError):
                html_site.validate_and_extract(data, "site.zip", self.tmp / "site")

    def test_junk_entries_filtered_anywhere(self):
        data = _zip_bytes({
            "index.html": INDEX_HTML,
            "__MACOSX/junk": b"junk",
            "nested/__MACOSX/junk": b"junk",
            "nested/.DS_Store": b"junk",
        })
        dest = self.tmp / "site"
        info = html_site.validate_and_extract(data, "site.zip", dest)
        self.assertEqual(info["file_count"], 1)
        self.assertFalse((dest / "__MACOSX").exists())
        self.assertFalse((dest / "nested").exists())

    def test_unsupported_extension_rejected(self):
        with self.assertRaises(html_site.HtmlUploadError):
            html_site.validate_and_extract(b"x", "app.exe", self.tmp / "site")

    def test_empty_upload_rejected(self):
        with self.assertRaises(html_site.HtmlUploadError):
            html_site.validate_and_extract(b"", "app.html", self.tmp / "site")


class AppIdAndStagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_app_id_stable_for_same_content_and_name(self):
        first = html_site.app_id_for("hash123", "My App")
        second = html_site.app_id_for("hash123", "My App")
        self.assertEqual(first, second)
        self.assertNotEqual(first, html_site.app_id_for("hash123", "Other"))
        self.assertNotEqual(first, html_site.app_id_for("hash456", "My App"))

    def test_stage_html_app_writes_under_apps_dir(self):
        data = _zip_bytes({"index.html": INDEX_HTML})
        info = html_site.stage_html_app(data, "site.zip", "My App", self.tmp)
        site_dir = self.tmp / info["app_id"] / "site"
        self.assertEqual(site_dir, info["site_dir"])
        self.assertTrue((site_dir / "index.html").is_file())
        # No staging leftovers.
        self.assertEqual([p.name for p in self.tmp.iterdir() if p.name.startswith(".stage-")], [])

    def test_stage_html_app_replaces_previous_site(self):
        data = _zip_bytes({"index.html": INDEX_HTML})
        info = html_site.stage_html_app(data, "site.zip", "My App", self.tmp)
        site_dir = self.tmp / info["app_id"] / "site"
        (site_dir / "old.txt").write_bytes(b"stale")
        html_site.stage_html_app(data, "site.zip", "My App", self.tmp)
        self.assertFalse((site_dir / "old.txt").exists())
        self.assertTrue((site_dir / "index.html").is_file())

    def test_stage_failure_leaves_nothing(self):
        data = _zip_bytes({"nope.txt": b"x"})
        with self.assertRaises(html_site.HtmlUploadError):
            html_site.stage_html_app(data, "site.zip", "My App", self.tmp)
        self.assertEqual(list(self.tmp.iterdir()), [])


class ResolveAndMetaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.site = self.tmp / "site"
        html_site.restore_site_files(self.site, [
            {"name": "index.html", "data": INDEX_HTML},
            {"name": "icon.png", "data": TINY_PNG},
            {"name": "sub/page.html", "data": b"<p>sub</p>"},
            {"name": "sub/index.html", "data": b"<p>sub home</p>"},
        ])

    def test_resolve_index_and_files(self):
        # resolve() follows symlinks (/var → /private/var on macOS), so compare
        # against resolved expectations rather than literal joins.
        self.assertEqual(html_site.resolve_site_file(self.site, ""), (self.site / "index.html").resolve())
        self.assertEqual(html_site.resolve_site_file(self.site, "index.html"), (self.site / "index.html").resolve())
        self.assertEqual(html_site.resolve_site_file(self.site, "icon.png"), (self.site / "icon.png").resolve())
        self.assertEqual(html_site.resolve_site_file(self.site, "sub/page.html"), (self.site / "sub" / "page.html").resolve())

    def test_resolve_directory_falls_back_to_index(self):
        self.assertEqual(html_site.resolve_site_file(self.site, "sub"), (self.site / "sub").resolve() / "index.html")
        self.assertIsNone(html_site.resolve_site_file(self.site, "sub/nested-missing/"))

    def test_resolve_traversal_blocked(self):
        # Paths that resolve back INSIDE the site dir are allowed (they name
        # the same file); only real escapes are rejected.
        self.assertEqual(html_site.resolve_site_file(self.site, "../site/icon.png"), (self.site / "icon.png").resolve())
        self.assertIsNone(html_site.resolve_site_file(self.site, "../../etc/passwd"))
        self.assertIsNone(html_site.resolve_site_file(self.site, "../outside.txt"))

    def test_mime_types(self):
        self.assertEqual(html_site.mime_for(Path("a.html")), "text/html; charset=utf-8")
        self.assertEqual(html_site.mime_for(Path("a.js")), "text/javascript; charset=utf-8")
        self.assertEqual(html_site.mime_for(Path("a.png")), "image/png")
        self.assertEqual(html_site.mime_for(Path("a.xyz")), "application/octet-stream")

    def test_appify_merges_existing_viewport(self):
        out = html_site.appify_index_html(
            b'<html><head><meta name="viewport" content="width=device-width,initial-scale=1,shrink-to-fit=no"></head></html>')
        text = out.decode()
        self.assertIn('user-scalable=no', text)
        self.assertIn('viewport-fit=cover', text)
        self.assertIn('maximum-scale=1', text)
        self.assertIn('shrink-to-fit=no', text)

    def test_appify_inserts_missing_viewport(self):
        out = html_site.appify_index_html(b'<html><head><title>x</title></head></html>')
        self.assertIn('name="viewport"', out.decode())

    def test_appify_leaves_non_html_and_headless(self):
        blob = b'\x89PNG binary \x00\x01'
        self.assertEqual(html_site.appify_index_html(blob), blob)
        no_head = b'just text'
        self.assertEqual(html_site.appify_index_html(no_head), no_head)

    def test_extract_site_meta(self):
        meta = html_site.extract_site_meta(self.site)
        self.assertEqual(meta["title"], "My Html App")
        self.assertEqual(meta["theme_color"], "#123456")
        self.assertEqual(meta["icon_png"], TINY_PNG)

    def test_extract_site_meta_data_url_icon(self):
        site = self.tmp / "site2"
        import base64

        html = (
            b'<html><head><title>T</title>'
            + b'<link rel="icon" href="data:image/png;base64,'
            + base64.b64encode(TINY_PNG)
            + b'"></head></html>'
        )
        html_site.restore_site_files(site, [{"name": "index.html", "data": html}])
        meta = html_site.extract_site_meta(site)
        self.assertEqual(meta["icon_png"], TINY_PNG)

    def test_extract_site_meta_ignores_corrupt_data_url_icon(self):
        site = self.tmp / "site3"
        html = b'<html><head><link rel="icon" href="data:image/png;base64,iVBORw0KGgo="></head></html>'
        html_site.restore_site_files(site, [{"name": "index.html", "data": html}])
        meta = html_site.extract_site_meta(site)
        self.assertIsNone(meta["icon_png"])

    def test_restore_rejects_unsafe_and_missing_index(self):
        with self.assertRaises(html_site.HtmlUploadError):
            html_site.restore_site_files(self.tmp / "bad1", [{"name": "../x.txt", "data": b"x"}])
        with self.assertRaises(html_site.HtmlUploadError):
            html_site.restore_site_files(self.tmp / "bad2", [{"name": "a.txt", "data": b"x"}])


class DistillerHtmlModeTests(unittest.TestCase):
    def test_create_recipe_html_fields(self):
        distiller = Distiller()
        recipe = distiller.create_recipe(
            app_id="ab12cd34", url="https://self.test/a/ab12cd34/site/index.html",
            name="App", color="#123456", display="fullscreen", orientation="any",
            options={}, source_type="html", content_hash="c0ffee",
        )
        self.assertEqual(recipe["source_type"], "html")
        self.assertEqual(recipe["content_hash"], "c0ffee")

    def test_create_recipe_url_mode_has_no_content_hash(self):
        distiller = Distiller()
        recipe = distiller.create_recipe(
            app_id="ab12cd34", url="https://example.com",
            name="App", color="#123456", display="fullscreen", orientation="any", options={},
        )
        self.assertEqual(recipe["source_type"], "url")
        self.assertNotIn("content_hash", recipe)

    def test_fetch_icon_uses_local_site_icon_for_html(self):
        distiller = Distiller()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_site.restore_site_files(root / "ab12cd34" / "site", [{"name": "index.html", "data": INDEX_HTML},
                                                                      {"name": "icon.png", "data": PATTERN_PNG}])
            with patch.object(distiller, "_generated_root", return_value=root):
                recipe = {"id": "ab12cd34", "url": "https://x/", "color": "#123456", "source_type": "html"}
                icon = distiller._fetch_icon(recipe)
        # Normalization re-encodes via Pillow, so compare decoded pixels.
        import io as _io
        from PIL import Image as _Image
        self.assertEqual(
            _Image.open(_io.BytesIO(icon)).tobytes(),
            _Image.open(_io.BytesIO(PATTERN_PNG)).tobytes(),
        )

    def test_fetch_icon_accepts_solid_local_icon(self):
        distiller = Distiller()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_site.restore_site_files(
                root / "ab12cd34" / "site",
                [{"name": "index.html", "data": INDEX_HTML}, {"name": "icon.png", "data": TINY_PNG}],
            )
            with patch.object(distiller, "_generated_root", return_value=root):
                recipe = {"id": "ab12cd34", "url": "https://x/", "color": "#123456", "source_type": "html"}
                icon = distiller._fetch_icon(recipe)
        self.assertIsNotNone(icon)

    def test_fetch_icon_has_no_solid_placeholder(self):
        distiller = Distiller()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_site.restore_site_files(root / "ab12cd34" / "site", [{"name": "index.html", "data": b"<p>no icon</p>"}])
            with patch.object(distiller, "_generated_root", return_value=root):
                recipe = {"id": "ab12cd34", "url": "https://x/", "color": "#112233", "source_type": "html"}
                icon = distiller._fetch_icon(recipe)
        self.assertIsNone(icon)

    def test_download_page_marks_html_apps(self):
        distiller = Distiller()
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "ab12cd34"
            recipe = distiller.create_recipe(
                app_id="ab12cd34", url="https://self.test/a/ab12cd34/site/index.html",
                name="App", color="#123456", display="fullscreen", orientation="any",
                options={}, source_type="html",
            )
            html = distiller.render_download_page(app_dir, recipe)
        self.assertIn('data-i18n="openApp"', html)
        self.assertIn("HTML App", html)
        # URL-mode pages keep the original label.
        url_recipe = distiller.create_recipe(
            app_id="ab12cd34", url="https://example.com",
            name="App", color="#123456", display="fullscreen", orientation="any", options={},
        )
        url_html = distiller.render_download_page(app_dir, url_recipe)
        self.assertIn('data-i18n="openSite"', url_html)


class HtmlAppEndpointTests(unittest.TestCase):
    def setUp(self):
        from server import main

        self.main = main
        # These tests exercise legacy same-origin serving; since #238 that
        # mode requires an explicit opt-in (default is fail-closed 503).
        self._env = patch.dict(os.environ, {"SITE_ALLOW_SAME_ORIGIN": "1"})
        self._env.start()
        self.client = TestClient(main.app)
        self.tmp = Path(tempfile.mkdtemp())
        self._apps_dir = main.APPS_DIR
        main.APPS_DIR = self.tmp
        self._allow = main.distill_rate_limiter.allow
        main.distill_rate_limiter.allow = AsyncMock(return_value=True)

    def tearDown(self):
        self.main.APPS_DIR = self._apps_dir
        self.main.distill_rate_limiter.allow = self._allow
        self._env.stop()

    def test_analyze_html_endpoint(self):
        resp = self.client.post(
            "/api/analyze/html",
            files={"file": ("app.html", INDEX_HTML, "text/html")},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["sourceType"], "html")
        self.assertEqual(body["name"], "My Html App")
        self.assertEqual(body["color"], "#123456")
        self.assertEqual(body["fileCount"], 1)
        self.assertTrue(body["iconDataUrl"].startswith("data:image/png;base64,") if body["iconDataUrl"] else True)

    def test_analyze_html_rejects_bad_zip(self):
        resp = self.client.post(
            "/api/analyze/html",
            files={"file": ("app.zip", b"not a zip", "application/zip")},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["code"], "htmlUpload.invalid")

    def test_distill_html_stages_and_submits(self):
        submitted = {}

        async def fake_submit(payload, guard=None):
            if guard is not None:
                guard(payload)
            submitted.update(payload)
            return {"task_id": "t1", "app_id": payload.get("app_id"), "status": "pending"}

        data = _zip_bytes({"index.html": INDEX_HTML, "icon.png": TINY_PNG})
        with patch.object(self.main.distill_queue, "submit", side_effect=fake_submit):
            resp = self.client.post(
                "/api/distill/html",
                files={"file": ("site.zip", data, "application/zip")},
                data={"name": "My App", "color": "#123456", "options": json.dumps({"feature-desktop-mode": True})},
            )
        self.assertEqual(resp.status_code, 202)
        body = resp.json()
        self.assertEqual(body["status"], "pending")
        self.assertEqual(submitted["source_type"], "html")
        self.assertEqual(submitted["name"], "My App")
        self.assertEqual(submitted["options"], {"feature-desktop-mode": True})
        site_dir = self.tmp / submitted["app_id"] / "site"
        self.assertTrue((site_dir / "index.html").is_file())
        self.assertTrue((site_dir / "icon.png").is_file())

    def test_distill_html_rejects_oversized(self):
        big = b"<html>" + b"x" * (64 * 1024 + 16)
        with patch.object(self.main.config, "html_upload_max_bytes", return_value=64 * 1024):
            resp = self.client.post(
                "/api/distill/html",
                files={"file": ("big.html", big, "text/html")},
                data={},
            )
        self.assertEqual(resp.status_code, 413)
        self.assertEqual(resp.json()["detail"]["code"], "htmlUpload.tooLarge")

    def test_serve_app_site_routes(self):
        app_id = "ff001122"
        html_site.restore_site_files(self.tmp / app_id / "site", [
            {"name": "index.html", "data": INDEX_HTML},
            {"name": "app.js", "data": b"console.log(1);"},
            {"name": "img/logo.png", "data": TINY_PNG},
        ])
        root = self.client.get(f"/a/{app_id}/site")
        self.assertEqual(root.status_code, 200)
        self.assertIn("text/html", root.headers["content-type"])
        self.assertIn(b"My Html App", root.content)

        js = self.client.get(f"/a/{app_id}/site/app.js")
        self.assertEqual(js.status_code, 200)
        self.assertIn("text/javascript", js.headers["content-type"])
        # #307: hosted content revalidates so a replaced file is never served
        # from the cache the previous version left behind.
        self.assertEqual(js.headers.get("cache-control"), "no-cache")
        self.assertTrue(js.headers.get("etag"))
        again = self.client.get(
            f"/a/{app_id}/site/app.js",
            headers={"If-None-Match": js.headers["etag"]},
        )
        self.assertEqual(again.status_code, 304)
        self.assertFalse(again.content)

        png = self.client.get(f"/a/{app_id}/site/img/logo.png")
        self.assertEqual(png.status_code, 200)
        self.assertEqual(png.headers["content-type"], "image/png")

        missing = self.client.get(f"/a/{app_id}/site/nope.css")
        self.assertEqual(missing.status_code, 404)

        unknown_app = self.client.get("/a/deadbeef/site/index.html")
        self.assertEqual(unknown_app.status_code, 404)

    def test_patch_url_rejected_for_html_apps(self):
        app_id = "ab99cd88"
        app_dir = self.tmp / app_id
        app_dir.mkdir(parents=True)
        (app_dir / "recipe.json").write_text(json.dumps({
            "id": app_id, "url": "https://self.test/a/ab99cd88/site/index.html",
            "source_type": "html", "edit_token": "tok",
        }))
        resp = self.client.patch(
            f"/api/app/{app_id}/url",
            json={"url": "https://evil.test", "edit_token": "tok"},
        )
        self.assertEqual(resp.status_code, 409)


class LargeHtmlQuotaTests(unittest.TestCase):
    """Guards for issue #335: one device keeps at most 3 large HTML apps."""

    THRESHOLD = 1024
    LIMIT = 3

    def setUp(self):
        from server import main

        self.main = main
        self._env = patch.dict(os.environ, {"SITE_ALLOW_SAME_ORIGIN": "1"})
        self._env.start()
        self.client = TestClient(main.app)
        self.tmp = Path(tempfile.mkdtemp())
        self._apps_dir = main.APPS_DIR
        main.APPS_DIR = self.tmp
        self._allow = main.distill_rate_limiter.allow
        main.distill_rate_limiter.allow = AsyncMock(return_value=True)
        self._threshold = patch.object(
            main.config, "html_large_app_threshold_bytes", return_value=self.THRESHOLD
        )
        self._threshold.start()
        self._limit = patch.object(main.config, "html_large_app_limit", return_value=self.LIMIT)
        self._limit.start()
        self.entries = []
        self._history_patcher = patch.object(main, "history_store")
        self._history = self._history_patcher.start()
        self._history.list_history.side_effect = lambda *_: list(self.entries)
        self._history.count_recent_builds.return_value = 0

    def tearDown(self):
        self._limit.stop()
        self._threshold.stop()
        self._history_patcher.stop()
        self.main.APPS_DIR = self._apps_dir
        self.main.distill_rate_limiter.allow = self._allow
        self._env.stop()
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _add_app(self, app_id, size):
        site = self.tmp / app_id / "site"
        site.mkdir(parents=True)
        (site / "index.html").write_bytes(b"x" * size)
        (self.tmp / app_id / "recipe.json").write_text(
            json.dumps({"id": app_id, "source_type": "html"})
        )
        self.entries.append({"app_id": app_id})

    def _post_build(self, size):
        async def fake_submit(payload, guard=None):
            if guard is not None:
                guard(payload)
            return {"task_id": "t1", "app_id": payload.get("app_id"), "status": "pending"}

        body = b"<html>" + b"y" * size + b"</html>"
        with patch.object(self.main.distill_queue, "submit", side_effect=fake_submit):
            # A unique name keeps the per-target daily budget out of the way
            # (it keys on the build target, not the device).
            return self.client.post(
                "/api/distill/html",
                files={"file": ("big.html", body, "text/html")},
                data={"name": "Big %s" % uuid.uuid4().hex[:8], "options": "{}"},
                cookies={"webtoapp_device_fingerprint": "device-1"},
            )

    def test_fourth_large_app_is_rejected_before_staging(self):
        for app_id in ("aaa11111", "bbb22222", "ccc33333"):
            self._add_app(app_id, self.THRESHOLD + 1)
        resp = self._post_build(self.THRESHOLD + 1)
        self.assertEqual(resp.status_code, 429)
        detail = resp.json()["detail"]
        self.assertEqual(detail["code"], "htmlUpload.largeQuota")
        self.assertEqual(detail["limit"], self.LIMIT)
        self.assertEqual(detail["threshold"], self.THRESHOLD)
        # Nothing was staged for the rejected upload.
        leftovers = [p.name for p in self.tmp.iterdir() if p.name not in
                     {"aaa11111", "bbb22222", "ccc33333", "_history.json"}]
        self.assertEqual(leftovers, [])

    def test_three_large_apps_leave_no_room_but_two_do(self):
        self._add_app("aaa11111", self.THRESHOLD + 1)
        self._add_app("bbb22222", self.THRESHOLD + 1)
        self.assertEqual(self._post_build(self.THRESHOLD + 1).status_code, 202)

    def test_small_apps_do_not_count_against_the_quota(self):
        for app_id in ("aaa11111", "bbb22222", "ccc33333"):
            self._add_app(app_id, self.THRESHOLD)
        self.assertEqual(self._post_build(self.THRESHOLD + 1).status_code, 202)

    def test_small_upload_is_allowed_when_the_quota_is_full(self):
        for app_id in ("aaa11111", "bbb22222", "ccc33333"):
            self._add_app(app_id, self.THRESHOLD + 1)
        self.assertEqual(self._post_build(16).status_code, 202)

    def test_analyze_rejects_early_when_the_quota_is_full(self):
        for app_id in ("aaa11111", "bbb22222", "ccc33333"):
            self._add_app(app_id, self.THRESHOLD + 1)
        body = b"<html>" + b"y" * (self.THRESHOLD + 1) + b"</html>"
        resp = self.client.post(
            "/api/analyze/html",
            files={"file": ("big.html", body, "text/html")},
            cookies={"webtoapp_device_fingerprint": "device-1"},
        )
        self.assertEqual(resp.status_code, 429)
        self.assertEqual(resp.json()["detail"]["code"], "htmlUpload.largeQuota")

    def test_other_devices_are_counted_separately(self):
        for app_id in ("aaa11111", "bbb22222", "ccc33333"):
            self._add_app(app_id, self.THRESHOLD + 1)

        def only_device_two(identity, apps_dir):
            return [] if identity == "device-2" else list(self.entries)

        self._history.list_history.side_effect = only_device_two
        async def fake_submit(payload, guard=None):
            if guard is not None:
                guard(payload)
            return {"task_id": "t2", "app_id": payload.get("app_id"), "status": "pending"}

        body = b"<html>" + b"y" * (self.THRESHOLD + 1) + b"</html>"
        with patch.object(self.main.distill_queue, "submit", side_effect=fake_submit):
            resp = self.client.post(
                "/api/distill/html",
                files={"file": ("big.html", body, "text/html")},
                data={"name": "Big %s" % uuid.uuid4().hex[:8], "options": "{}"},
                cookies={"webtoapp_device_fingerprint": "device-2"},
            )
        self.assertEqual(resp.status_code, 202)

    def test_queued_large_build_counts_against_the_quota(self):
        # #337: two completed large apps plus a third still in the queue must
        # already fill the quota, so the build endpoint rejects the next one.
        self._add_app("aaa11111", self.THRESHOLD + 1)
        self._add_app("bbb22222", self.THRESHOLD + 1)
        queued = [
            {"source_type": "html", "device_fingerprint": "device-1",
             "app_id": "queue001", "site_bytes": self.THRESHOLD + 1},
        ]
        with patch.object(self.main.distill_queue, "active_payloads", return_value=queued):
            self.assertEqual(self.main._large_html_app_count("device-1", self.THRESHOLD), 3)
            self.assertEqual(self._post_build(self.THRESHOLD + 1).status_code, 429)

    def test_queued_payload_does_not_double_count_a_known_app(self):
        self._add_app("aaa11111", self.THRESHOLD + 1)
        queued = [
            {"source_type": "html", "device_fingerprint": "device-1",
             "app_id": "aaa11111", "site_bytes": self.THRESHOLD + 1},
            {"source_type": "html", "device_fingerprint": "device-2",
             "app_id": "other001", "site_bytes": self.THRESHOLD + 1},
            {"source_type": "url", "device_fingerprint": "device-1",
             "app_id": "url00001", "site_bytes": self.THRESHOLD + 1},
        ]
        with patch.object(self.main.distill_queue, "active_payloads", return_value=queued):
            self.assertEqual(self.main._large_html_app_count("device-1", self.THRESHOLD), 1)


class ChunkedUploadEndpointTests(unittest.TestCase):
    """Guards for issue #341: chunk in, analyse and build from one session."""

    def setUp(self):
        from server import main

        self.main = main
        self._env = patch.dict(os.environ, {"SITE_ALLOW_SAME_ORIGIN": "1"})
        self._env.start()
        self.client = TestClient(main.app)
        self.tmp = Path(tempfile.mkdtemp())
        self._apps_dir = main.APPS_DIR
        main.APPS_DIR = self.tmp
        self._allow = main.distill_rate_limiter.allow
        main.distill_rate_limiter.allow = AsyncMock(return_value=True)
        self._chunk_allow = main.upload_chunk_rate_limiter.allow
        main.upload_chunk_rate_limiter.allow = AsyncMock(return_value=True)

    def tearDown(self):
        self.main.APPS_DIR = self._apps_dir
        self.main.distill_rate_limiter.allow = self._allow
        self.main.upload_chunk_rate_limiter.allow = self._chunk_allow
        self._env.stop()
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _stage(self, payload=INDEX_HTML, filename="app.html", device="device-1"):
        resp = self.client.post(
            "/api/upload/html",
            json={"filename": filename, "size": len(payload)},
            cookies={"webtoapp_device_fingerprint": device},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        upload_id = resp.json()["upload_id"]
        mid = max(1, len(payload) // 2)
        for index, blob in enumerate((payload[:mid], payload[mid:])):
            if not blob:
                continue
            put = self.client.put(
                f"/api/upload/html/{upload_id}/{index}",
                content=blob,
                cookies={"webtoapp_device_fingerprint": device},
            )
            self.assertEqual(put.status_code, 200, put.text)
        return upload_id

    def test_direct_origin_only_for_negotiated_https_part_uploads(self):
        for value, expected, width in [
            ("", None, 16384),
            ("http://upload.example", None, 16384),
            ("https://upload.example/path", None, 16384),
            ("https://token@upload.example", None, 16384),
            ("https://upload.example:65536", None, 16384),
            ("https://upload.example:8443/", None, 0),
            ("https://upload.example:8443/", "https://upload.example:8443", 16384),
        ]:
            with self.subTest(value=value, width=width), patch.dict(os.environ, {"HTML_UPLOAD_ORIGIN": value}):
                start = self.client.post("/api/upload/html", json={
                    "filename": "test.html", "size": 32768, "part_bytes": width,
                })
                self.assertEqual(start.status_code, 200)
                self.assertEqual(start.headers["cache-control"], "no-store")
                self.assertEqual(start.json().get("upload_origin"), expected)
                self.client.delete("/api/upload/html/" + start.json()["upload_id"])

    def test_parallel_parts_allow_reordering_and_scoped_write_replay(self):
        owner = {"webtoapp_device_fingerprint": "test-owner"}
        other = {"webtoapp_device_fingerprint": "test-other"}
        width = 16384
        raw = INDEX_HTML + b" " * (3 * width)
        start = self.client.post("/api/upload/html", cookies=owner, json={
            "filename": "test.html", "size": len(raw), "part_bytes": width,
        }).json()
        self.assertEqual(start["part_bytes"], width)
        path = "/api/upload/html/" + start["upload_id"]
        token = {"X-Upload-Token": start["write_token"]}
        last = raw[3 * width:]
        self.assertEqual(self.client.put(path + "/3", cookies=other, content=last).status_code, 409)
        self.assertEqual(self.client.put(path + "/3", content=last, cookies=other,
                                         headers={"X-Upload-Token": "wrong"}).status_code, 409)
        ack = self.client.put(path + "/3", content=last, headers=token, cookies=other).json()
        self.assertEqual(ack, {"size": len(raw), "index": 3, "next_index": 0, "received": len(last)})
        self.assertEqual(self.client.get(path, headers=token, cookies=other).status_code, 409)
        self.assertEqual(self.client.delete(path, headers=token, cookies=other).status_code, 409)
        self.assertEqual(self.client.put(path + "/3", content=last, cookies=owner).json(), ack)
        self.assertEqual(self.client.put(path + "/3", cookies=owner, content=b"x" * len(last)).status_code, 409)
        for index, data in [(-1, last), (4, last), (1, b"x"), (3, raw[:width])]:
            self.assertEqual(self.client.put(f"{path}/{index}", cookies=owner, content=data).status_code, 400)
        self.assertEqual(self.client.put(path + "/2", cookies=owner, content=gzip.compress(b"a" * (width + 1)),
                                         headers={"Content-Type": "application/gzip"}).status_code, 413)
        pending = self.client.post("/api/analyze/html", data={"upload_id": start["upload_id"]}, cookies=owner)
        self.assertEqual(pending.json()["detail"]["code"], "upload.incomplete")
        self.assertEqual(self.client.get(path, cookies=owner).json()["parts"], [3])
        for i in [1, 0, 2]:
            data = gzip.compress(raw[i * width:(i + 1) * width])
            ack = self.client.put(f"{path}/{i}", content=data, cookies=owner,
                                  headers={"Content-Type": "application/gzip"}).json()
        self.assertEqual(ack["received"], len(raw))
        self.assertEqual(ack["next_index"], 4)
        self.assertEqual((self.tmp / "_uploads" / start["upload_id"] / "data.bin").read_bytes(), raw)
        result = self.client.post("/api/analyze/html", data={"upload_id": start["upload_id"]}, cookies=owner)
        self.assertEqual(result.json()["name"], "My Html App")

    def test_compressed_chunks_resume_and_replay_using_original_bytes(self):
        raw = INDEX_HTML + b" " * 600000
        owner = {"webtoapp_device_fingerprint": "device-1"}
        start = self.client.post("/api/upload/html", json={"filename": "a.html", "size": len(raw)}, cookies=owner).json()
        self.assertTrue(start["gzip_chunks"])
        path = "/api/upload/html/" + start["upload_id"]
        headers = {"Content-Type": "application/gzip"}
        first = raw[:400000]
        packed = gzip.compress(first)
        other = self.client.put(path + "/0", content=packed, headers=headers,
                                cookies={"webtoapp_device_fingerprint": "device-2"})
        self.assertEqual(other.status_code, 409)
        ack = self.client.put(path + "/0", content=packed, headers=headers, cookies=owner).json()
        self.assertEqual(ack, {"received": len(first), "next_index": 1, "size": len(raw)})
        self.assertEqual(self.client.get(path, cookies=owner).json(), ack)
        self.assertEqual(self.client.put(path + "/0", content=first, cookies=owner).json(), ack)
        self.assertEqual(self.client.put(path + "/1", content=raw[len(first):], cookies=owner).status_code, 200)
        self.assertEqual((self.tmp / "_uploads" / start["upload_id"] / "data.bin").read_bytes(), raw)
        result = self.client.post("/api/analyze/html", data={"upload_id": start["upload_id"]}, cookies=owner)
        self.assertEqual(result.json()["name"], "My Html App")

    def test_invalid_gzip_does_not_advance_progress(self):
        owner = {"webtoapp_device_fingerprint": "device-1"}
        start = self.client.post("/api/upload/html", json={"filename": "a.html", "size": 500}, cookies=owner).json()
        path = "/api/upload/html/" + start["upload_id"]
        packed = gzip.compress(b"abc")
        for data, status in [(b"invalid", 400), (packed[:-2], 400), (packed + packed, 400),
                             (gzip.compress(b""), 400), (gzip.compress(b"a" * 10000), 413)]:
            with self.subTest(status=status, length=len(data)):
                res = self.client.put(path + "/0", content=data, headers={"Content-Type": "application/gzip"}, cookies=owner)
                self.assertEqual(res.status_code, status)
                self.assertEqual(self.client.get(path, cookies=owner).json()["received"], 0)

    def test_progress_after_lost_response_is_private_and_resumable(self):
        owner = {"webtoapp_device_fingerprint": "device-1"}
        start = self.client.post("/api/upload/html", json={"filename": "a.html", "size": 6}, cookies=owner)
        path = "/api/upload/html/" + start.json()["upload_id"]
        self.assertEqual(self.client.get(path, cookies=owner).json()["received"], 0)
        self.client.put(path + "/0", content=b"abcd", cookies=owner)
        status = self.client.get(path, cookies=owner)
        self.assertEqual(status.headers["cache-control"], "no-store")
        self.assertEqual(status.json(), {"received": 4, "next_index": 1, "size": 6})
        other = self.client.get(path, cookies={"webtoapp_device_fingerprint": "device-2"})
        self.assertEqual(other.json()["detail"]["code"], "upload.expired")
        self.assertEqual(self.client.put(path + "/1", content=b"ef", cookies=owner).json()["received"], 6)
        self.client.delete(path, cookies=owner)
        self.assertEqual(self.client.get(path, cookies=owner).status_code, 409)

    def test_analyze_reads_the_staged_session(self):
        upload_id = self._stage()
        resp = self.client.post(
            "/api/analyze/html",
            data={"upload_id": upload_id},
            cookies={"webtoapp_device_fingerprint": "device-1"},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.json()["name"], "My Html App")

    def test_build_consumes_the_session(self):
        upload_id = self._stage()

        async def fake_submit(payload, guard=None):
            if guard is not None:
                guard(payload)
            return {"task_id": "t9", "app_id": payload.get("app_id"), "status": "pending"}

        with patch.object(self.main.distill_queue, "submit", side_effect=fake_submit):
            resp = self.client.post(
                "/api/distill/html",
                data={"name": "Chunked %s" % uuid.uuid4().hex[:8], "options": "{}", "upload_id": upload_id},
                cookies={"webtoapp_device_fingerprint": "device-1"},
            )
        self.assertEqual(resp.status_code, 202, resp.text)
        self.assertFalse((self.tmp / "_uploads" / upload_id).exists())
        app_id = resp.json()["app_id"]
        self.assertTrue((self.tmp / app_id / "site" / "index.html").is_file())

    def test_sessions_are_bound_to_the_device(self):
        upload_id = self._stage(device="device-1")
        resp = self.client.post(
            "/api/analyze/html",
            data={"upload_id": upload_id},
            cookies={"webtoapp_device_fingerprint": "device-2"},
        )
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["detail"]["code"], "upload.expired")

    def test_missing_upload_is_a_clear_error(self):
        resp = self.client.post(
            "/api/analyze/html",
            data={},
            cookies={"webtoapp_device_fingerprint": "device-1"},
        )
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()["detail"]["code"], "upload.missing")

    def test_only_owner_can_release_an_unused_upload(self):
        upload_id = self._stage()
        path = f"/api/upload/html/{upload_id}"
        other = self.client.delete(path, cookies={"webtoapp_device_fingerprint": "device-2"})
        self.assertEqual(other.status_code, 409)
        self.assertTrue((self.tmp / "_uploads" / upload_id).exists())
        owner = self.client.delete(path, cookies={"webtoapp_device_fingerprint": "device-1"})
        self.assertEqual(owner.status_code, 200)
        self.assertFalse((self.tmp / "_uploads" / upload_id).exists())

    def test_out_of_order_chunks_are_rejected(self):
        resp = self.client.post(
            "/api/upload/html",
            json={"filename": "app.html", "size": len(INDEX_HTML)},
            cookies={"webtoapp_device_fingerprint": "device-1"},
        )
        upload_id = resp.json()["upload_id"]
        put = self.client.put(
            f"/api/upload/html/{upload_id}/1",
            content=b"late",
            cookies={"webtoapp_device_fingerprint": "device-1"},
        )
        self.assertEqual(put.status_code, 409)
        self.assertEqual(put.json()["detail"]["code"], "upload.outOfOrder")


class BuildResponseAndImportTests(unittest.TestCase):
    def test_build_distill_response_derives_html_url(self):
        from server import main

        payload = {
            "source_type": "html",
            "app_id": "ab12cd34",
            "content_hash": "c0ffee",
            "site_index": "index.html",
            "name": "App",
            "color": "#123456",
            "display": "fullscreen",
            "orientation": "any",
            "options": {},
            "base_url": "https://self.test",
        }
        with tempfile.TemporaryDirectory() as tmp:
            apps_dir = Path(tmp)
            with patch.object(main, "APPS_DIR", apps_dir), \
                 patch.object(main.distiller, "write_app_files", return_value={
                     "ios": {}, "android": {}, "runtime_url": "", "platform_errors": {},
                 }) as write_mock, \
                 patch.object(main.history_store, "record_build") as record_mock:
                result = main._build_distill_response(payload)
        recipe = result["recipe"]
        self.assertEqual(recipe["source_type"], "html")
        self.assertEqual(recipe["content_hash"], "c0ffee")
        self.assertEqual(recipe["url"], "https://self.test/a/ab12cd34/site/index.html")
        write_mock.assert_called_once()
        record_mock.assert_called_once()

    def test_import_recipe_rederives_html_url(self):
        from server import main

        item = {
            "app_id": "ab12cd34",
            "recipe": {
                "id": "ab12cd34",
                "url": "https://old-server.test/a/ab12cd34/site/index.html",
                "source_type": "html",
                "content_hash": "c0ffee",
                "name": "App",
            },
        }
        recipe = main._import_recipe_from_payload(item, base_url="https://new-server.test")
        self.assertEqual(recipe["url"], "https://new-server.test/a/ab12cd34/site/index.html")
        self.assertEqual(recipe["source_type"], "html")
        self.assertEqual(recipe["content_hash"], "c0ffee")

    def test_import_recipe_url_mode_unchanged(self):
        from server import main

        item = {"app_id": "id1x", "recipe": {"id": "id1x", "url": "https://example.com", "name": "X"}}
        recipe = main._import_recipe_from_payload(item, base_url="https://new-server.test")
        self.assertEqual(recipe["url"], "https://example.com")
        self.assertEqual(recipe["source_type"], "url")

    def test_decode_site_files(self):
        from server import main
        import base64

        item = {"site_files": [
            {"name": "index.html", "data": base64.b64encode(INDEX_HTML).decode("ascii")},
            {"name": "icon.png", "data": base64.b64encode(TINY_PNG).decode("ascii")},
        ]}
        files = main._decode_site_files(item)
        self.assertEqual(files[0]["name"], "index.html")
        self.assertEqual(files[0]["data"], INDEX_HTML)
        self.assertIsNone(main._decode_site_files({}))


if __name__ == "__main__":
    unittest.main()
