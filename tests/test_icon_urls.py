import io
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from server import main
from server.engine.app_icon import generate_app_icon
from server.engine.distiller import Distiller
from server.icon_urls import app_icon_fields, app_icon_url
from server.scripts.backfill_icons import repair_app


def test_no_remote_icon_when_missing(tmp_path):
    assert app_icon_url("app1", tmp_path / "app1") is None
    assert app_icon_fields("app1", tmp_path) == {"icon_url": None, "icon_preview_url": None}


def test_local_icon_wins_in_staging_directory(tmp_path):
    (tmp_path / "icon.png").write_bytes(b"png")
    assert app_icon_url("app1", tmp_path) == "/a/app1/icon.png"


def test_monograms_are_repeatable_and_depend_on_name_and_color():
    icon = generate_app_icon("墨笺", "#7563fb")
    assert icon == generate_app_icon("墨笺", "#7563fb")
    assert icon != generate_app_icon("墨水", "#7563fb")
    assert icon != generate_app_icon("墨笺", "#ffbb11")
    for png in (icon, generate_app_icon("🎉", None), generate_app_icon("   ", "invalid")):
        with Image.open(io.BytesIO(png)) as image:
            assert image.format == "PNG"
            assert image.size == (512, 512)
            assert len(set(image.getdata())) > 16


@pytest.fixture
def app_files(tmp_path, monkeypatch):
    distiller = Distiller()
    monkeypatch.setattr(distiller, "_generated_root", lambda: tmp_path)
    monkeypatch.setattr(distiller, "_fetch_icon", Mock(return_value=None))
    monkeypatch.setattr(distiller, "_upload_downloads_to_cdn", Mock(return_value={}))
    for platform in ("android", "ios", "windows", "macos", "linux"):
        monkeypatch.setattr(distiller, "_build_" + platform, Mock(return_value={}))
    recipe = distiller.create_recipe("abcd1234", "https://example.org", "Orbit", "#427fa3", "fullscreen", "any", {})
    folder = tmp_path / recipe["id"]
    distiller.write_app_files(folder, recipe)
    return folder, distiller, recipe


def test_all_outputs_share_the_local_icon_and_updates_keep_existing_icon(app_files):
    folder, distiller, recipe = app_files
    icon = (folder / "icon.png").read_bytes()
    assert icon == generate_app_icon(recipe["name"], recipe["color"])
    for platform in ("android", "ios", "windows", "macos", "linux"):
        assert getattr(distiller, "_build_" + platform).call_args.args[2] == icon
    url = "/a/abcd1234/icon.png"
    for filename in ("page.html", "manifest.json", "pwa.html"):
        text = (folder / filename).read_text()
        assert url in text
        assert "google.com/s2" not in text
    assert app_icon_fields(folder.name, folder.parent)["icon_preview_url"].startswith("/a/abcd1234/icon.webp?v=")
    original = generate_app_icon("Original", "#00dd44")
    (folder / "icon.png").write_bytes(original)
    distiller.write_app_files(folder, recipe, updating=True)
    assert (folder / "icon.png").read_bytes() == original
    distiller._fetch_icon.return_value = icon
    distiller.write_app_files(folder, recipe, updating=True)
    assert (folder / "icon.png").read_bytes() == icon


@pytest.mark.parametrize("missing", [True, False])
def test_backfill_preserves_existing_assets_and_repairs_stale_links(app_files, tmp_path, missing):
    folder, distiller, recipe = app_files
    original = (folder / "icon.png").read_bytes()
    if missing:
        (folder / "icon.png").unlink()
    legacy = "https://www.google.com/s2/favicons?domain=example.org"
    for file in ("page.html", "pwa.html", "manifest.json"):
        path = folder / file
        path.write_text(path.read_text().replace("/a/abcd1234/icon.png", legacy))
    before = {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}
    planned = repair_app(folder, distiller)
    assert {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()} == before
    assert ("icon.png" in planned) == missing
    backup = tmp_path / "backup"
    backup.mkdir()
    assert repair_app(folder, distiller, backup) == planned
    assert (folder / "icon.png").read_bytes() == original
    for file in ("page.html", "pwa.html", "manifest.json"):
        assert legacy not in (folder / file).read_text()
        assert "/a/abcd1234/icon.png" in (folder / file).read_text()
        assert (backup / folder.name / file).read_bytes() == before[file]
    assert (folder / "recipe.json").read_bytes() == before["recipe.json"]
    assert repair_app(folder, distiller) == []


def test_no_beacon_injection_on_download_and_pwa_only(app_files, monkeypatch):
    folder, distiller, recipe = app_files
    monkeypatch.setattr(main, "APPS_DIR", folder.parent)
    monkeypatch.setattr(main, "history_store", Mock())
    client = TestClient(main.app)
    (folder / "page.html").unlink()
    for suffix in ("", "", "/pwa"):
        response = client.get("/a/abcd1234" + suffix)
        assert response.status_code == 200
        assert "no-transform" in response.headers["cache-control"]
        assert "script-src 'sha256-" in response.text
        assert "cloudflareinsights.com" not in response.text
    assert main.history_store.record_visit.call_count == 3
    assert "no-transform" not in client.get("/WebToApp/").headers.get("cache-control", "")
    assert client.get("/a/abcd1234/icon.webp").status_code == 200
    assert client.get("/a/abcd1234/icon.png").content == (folder / "icon.png").read_bytes()
