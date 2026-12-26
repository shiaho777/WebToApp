import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from server import main
from server.community_store import CommunityStore
from server.engine.apk_builder import ApkBuilder
from server.history_store import HistoryStore


APP_ID = "a1b2c3d4"
TOKEN = "existing-edit-token"
DEVICE = "update-test-device"
HTML = b"<h1>Existing content</h1>"


@pytest.fixture
def app_updates(tmp_path, monkeypatch):
    history = HistoryStore(tmp_path / "_history.sqlite3")
    community = CommunityStore(tmp_path / "_community.sqlite3")
    monkeypatch.setattr(main, "APPS_DIR", tmp_path)
    monkeypatch.setattr(main, "history_store", history)
    monkeypatch.setattr(main, "community_store", community)
    monkeypatch.setattr(main, "distill_rate_limiter", main.IPRateLimiter(max_requests=10, window_seconds=60))
    monkeypatch.setattr(main, "_enforce_build_budgets", AsyncMock())
    monkeypatch.setattr(main.distiller, "_generated_root", lambda: tmp_path)
    monkeypatch.setattr(main.distiller, "_fetch_icon", lambda *args, **kwargs: None)
    monkeypatch.setenv("SITE_PUBLIC_BASE_URL", "https://sites.example.test")
    with patch.object(main.distiller, "_upload_downloads_to_cdn", return_value={}) as upload, patch.object(
        main.distill_queue, "submit", new_callable=AsyncMock,
        return_value={"task_id": "queued", "app_id": APP_ID, "status": "pending"},
    ) as submit:
        client = TestClient(main.app)
        client.cookies.set("webtoapp_device_fingerprint", DEVICE)
        yield client, tmp_path / APP_ID, submit, upload


def store_app(app_dir, source_type="url"):
    app_dir.mkdir()
    downloads = app_dir / "downloads"
    downloads.mkdir()
    (downloads / "android.apk").write_bytes(b"previous apk")
    target = "https://original.example.test/"
    if source_type == "html":
        site = app_dir / "site"
        site.mkdir()
        (site / "index.html").write_bytes(HTML)
        target = f"https://sites.example.test/a/{app_dir.name}/site/index.html"
    recipe = {
        "id": app_dir.name,
        "url": target,
        "name": "Original app",
        "color": "#123456",
        "display": "standalone",
        "orientation": "portrait",
        "source_type": source_type,
        "content_hash": "original-content",
        "android_package_prefix": "com.example.keep",
        "android_version_code": 7,
        "android_version_name": "2.0",
        "edit_token": TOKEN,
        "visibility": "public",
        "description": "Existing listing",
        "tags": ["tools"],
        "languages": ["zh"],
        "about": {"text": "Existing about text", "images": ["about-1.webp"]},
        "options": {"feature-desktop-mode": True, "android-appearance": "dark"},
    }
    (app_dir / "about-1.webp").write_bytes(b"existing about image")
    (app_dir / "recipe.json").write_text(json.dumps(recipe))
    main.history_store.record_build(DEVICE, recipe, f"/a/{app_dir.name}", target)
    main.community_store.set_creator(app_dir.name, "original-creator")
    return recipe


def write_test_apk(path, *args, **kwargs):
    Path(path).write_bytes(b"current apk")
    return True


def test_update_requires_owner_and_original_source(app_updates):
    client, app_dir, submit, _ = app_updates
    store_app(app_dir, "html")
    denied = client.post("/api/distill/html", data={"app_id": APP_ID, "edit_token": "invalid"})
    assert denied.status_code == 403
    mismatch = client.post("/api/distill", json={"app_id": APP_ID, "edit_token": TOKEN})
    assert mismatch.status_code == 409
    assert not submit.called
    assert (app_dir / "site" / "index.html").read_bytes() == HTML


def test_url_update_keeps_identity_and_listing(app_updates):
    client, app_dir, submit, upload = app_updates
    previous = store_app(app_dir)
    response = client.post("/api/distill", json={
        "app_id": APP_ID, "edit_token": TOKEN, "name": "Renamed", "url": "https://new.example.test/",
        "options": {"android-package-prefix": "com.new.identity", "android-version-code": 1},
    })
    assert response.status_code == 202
    payload = submit.await_args.args[0]
    assert TOKEN not in json.dumps(payload)
    with patch.object(ApkBuilder, "build_apk", side_effect=write_test_apk) as build:
        result = main._run_distill_job(payload)
    assert result["app_id"] == APP_ID
    assert result["url"] == f"/a/{APP_ID}"
    assert result["edit_token"] == TOKEN
    assert build.call_args.args[3] == f"com.example.keep.a{APP_ID}"
    assert build.call_args.kwargs["app_id"] == APP_ID
    assert build.call_args.kwargs["version_code"] == 8
    stored = json.loads((app_dir / "recipe.json").read_text())
    assert stored["name"] == "Renamed"
    assert stored["url"] == "https://new.example.test/"
    for key in ("edit_token", "color", "display", "orientation", "visibility", "tags", "languages",
                "description", "about", "android_package_prefix", "android_version_name"):
        assert stored[key] == previous[key]
    assert stored["options"]["feature-desktop-mode"]
    assert stored["options"]["android-appearance"] == "dark"
    assert build.call_args.kwargs["feature_options"]["android-appearance"] == "dark"
    assert upload.call_args.args[0] == f"{APP_ID}/releases/8"
    assert main.community_store.creator_of(APP_ID) == "original-creator"
    [item] = client.get("/api/history").json()["items"]
    assert item["app_id"] == APP_ID
    assert item["name"] == "Renamed"


def test_html_update_reuses_site_and_accepts_replacement(app_updates):
    client, app_dir, submit, _ = app_updates
    previous = store_app(app_dir, "html")
    fields = {"app_id": APP_ID, "edit_token": TOKEN, "name": "Changed HTML"}
    with patch.object(ApkBuilder, "build_apk", side_effect=write_test_apk):
        response = client.post("/api/distill/html", data=fields)
        assert response.status_code == 202
        first = main._run_distill_job(submit.await_args.args[0])
        assert first["app_id"] == APP_ID
        assert first["runtime_url"] == previous["url"]
        assert first["recipe"]["source_type"] == "html"
        assert (app_dir / "site" / "index.html").read_bytes() == HTML

        updated_html = b"<h1>Updated content</h1>"
        response = client.post("/api/distill/html", data=fields, files={"file": ("new.html", updated_html, "text/html")})
        assert response.status_code == 202
        payload = submit.await_args.args[0]
        staged = main._update_upload_dir(payload["update_upload"])
        assert staged.is_dir()
        assert (app_dir / "site" / "index.html").read_bytes() == HTML
        second = main._run_distill_job(payload)
        assert second["app_id"] == APP_ID
        assert second["runtime_url"] == previous["url"]
        assert second["recipe"]["android_version_code"] == 9
        assert second["recipe"]["content_hash"] != previous["content_hash"]
        assert (app_dir / "site" / "index.html").read_bytes() == updated_html
        assert not staged.exists()


def test_failed_replacement_keeps_live_files(app_updates):
    client, app_dir, submit, upload = app_updates
    previous = store_app(app_dir, "html")
    response = client.post(
        "/api/distill/html", data={"app_id": APP_ID, "edit_token": TOKEN},
        files={"file": ("new.html", b"<h1>Replacement</h1>", "text/html")},
    )
    assert response.status_code == 202
    payload = submit.await_args.args[0]
    staged = main._update_upload_dir(payload["update_upload"])
    with patch.object(ApkBuilder, "build_apk", side_effect=write_test_apk), patch.object(
        main.distiller, "_build_macos", side_effect=RuntimeError("platform failure"),
    ):
        with pytest.raises(RuntimeError, match="Update failed for macos"):
            main._run_distill_job(payload)
    assert (app_dir / "site" / "index.html").read_bytes() == HTML
    assert (app_dir / "downloads" / "android.apk").read_bytes() == b"previous apk"
    assert json.loads((app_dir / "recipe.json").read_text()) == previous
    assert not staged.exists()
    assert not upload.called


def test_commit_failure_rolls_back_the_installer_and_recipe(app_updates):
    client, app_dir, submit, _ = app_updates
    previous = store_app(app_dir)
    response = client.post("/api/distill", json={"app_id": APP_ID, "edit_token": TOKEN, "name": "Renamed"})
    assert response.status_code == 202
    with patch.object(ApkBuilder, "build_apk", side_effect=write_test_apk), patch.object(
        main.history_store, "record_build", side_effect=RuntimeError("database failure"),
    ):
        with pytest.raises(RuntimeError, match="database failure"):
            main._run_distill_job(submit.await_args.args[0])
    assert (app_dir / "downloads" / "android.apk").read_bytes() == b"previous apk"
    assert json.loads((app_dir / "recipe.json").read_text()) == previous


def test_replaced_content_is_not_served_from_the_previous_cache(app_updates):
    """#307: an hour of max-age made a successful update look like a failure."""
    client, app_dir, submit, _ = app_updates
    store_app(app_dir, "html")
    (app_dir / "site" / "app.js").write_bytes(b"console.log('old');")
    sandbox = {"Host": "sites.example.test"}

    page = client.get(f"/a/{APP_ID}/site/index.html", headers=sandbox)
    asset = client.get(f"/a/{APP_ID}/site/app.js", headers=sandbox)
    assert page.headers["cache-control"] == "no-cache"
    assert asset.headers["cache-control"] == "no-cache"
    stale = {"Host": "sites.example.test", "If-None-Match": page.headers["etag"]}

    response = client.post(
        "/api/distill/html", data={"app_id": APP_ID, "edit_token": TOKEN},
        files={"file": ("new.html", b"<h1>Updated content</h1><script src=app.js></script>", "text/html")},
    )
    assert response.status_code == 202
    with patch.object(ApkBuilder, "build_apk", side_effect=write_test_apk):
        main._run_distill_job(submit.await_args.args[0])
    (app_dir / "site" / "app.js").write_bytes(b"console.log('new');")

    refreshed = client.get(f"/a/{APP_ID}/site/index.html", headers=stale)
    assert refreshed.status_code == 200
    assert b"Updated content" in refreshed.content

    current = client.get(f"/a/{APP_ID}/site/app.js", headers=sandbox)
    assert b"new" in current.content
    unchanged = client.get(
        f"/a/{APP_ID}/site/app.js",
        headers={"Host": "sites.example.test", "If-None-Match": current.headers["etag"]},
    )
    assert unchanged.status_code == 304
    assert not unchanged.content
