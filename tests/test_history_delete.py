import json

import pytest
from fastapi.testclient import TestClient

from server import main
from server.cloud_store import CloudStore
from server.community_store import CommunityStore
from server.history_store import HistoryStore


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "APPS_DIR", tmp_path)
    monkeypatch.setattr(main, "history_store", HistoryStore(tmp_path / "_history.json"))
    monkeypatch.setattr(main, "community_store", CommunityStore(tmp_path / "_community.sqlite3"))
    monkeypatch.setattr(main, "cloud_store", CloudStore(tmp_path / "_cloud.sqlite3"))
    monkeypatch.setattr(main, "_keystore_dir", lambda: tmp_path / "keys")
    monkeypatch.setattr(main.config, "cloudflare_purge_available", lambda: False)
    monkeypatch.setattr(main, "r2_storage", type("Storage", (), {"configured": False})())
    (tmp_path / "keys").mkdir()
    for name in ("published", "another"):
        folder = tmp_path / name
        (folder / "downloads").mkdir(parents=True)
        (folder / "site").mkdir()
        (folder / "downloads/android.apk").write_bytes(b"apk")
        (folder / "site/index.html").write_text("hello")
        (tmp_path / "keys" / f"{name}.keystore").touch()
        recipe = {"id": name, "name": name, "visibility": "public", "source_type": "html",
                  "url": f"https://example.org/a/{name}/site/index.html", "edit_token": f"edit-{name}"}
        (folder / "recipe.json").write_text(json.dumps(recipe))
        main.history_store.record_build("creator", recipe, f"/a/{name}", None)
        main.community_store.set_creator(name, "creator")
    monkeypatch.setenv("SITE_PUBLIC_BASE_URL", "https://pages.test")
    browser = TestClient(main.app)
    browser.cookies.set("webtoapp_device_fingerprint", "creator")
    return browser


def test_delete_removes_hosted_content_market_and_shared_references(client, tmp_path):
    main.history_store.attach_app("viewer", "published")
    (tmp_path / "keys/unrelated.keystore").touch()
    assert client.get("/a/published/site/index.html").text == "hello"
    assert client.get("/a/published/download/android").status_code == 200
    assert {row["app_id"] for row in client.get("/api/market").json()["items"]} == {"published", "another"}
    res = client.delete("/api/history/published?purge=true", headers={"X-Edit-Token": "edit-published"})
    assert res.status_code == 200 and res.json()["purged"] is True
    assert [r["app_id"] for r in res.json()["history"]["items"]] == ["another"]
    assert not main.history_store.device_owns_app("viewer", "published")
    assert not main.community_store.creator_of("published")
    assert not (tmp_path / "published").exists()
    assert not (tmp_path / "keys/published.keystore").exists()
    assert (tmp_path / "keys/unrelated.keystore").exists()
    assert [r["app_id"] for r in client.get("/api/market").json()["items"]] == ["another"]
    for path in ("", "/download/android", "/launch", "/site/index.html"):
        assert client.get("/a/published" + path).status_code == 404


@pytest.mark.parametrize("fp,token", [("creator", ""), ("creator", "bad"), ("viewer", "edit-published")])
def test_denied_delete_preserves_record(client, tmp_path, fp, token):
    main.history_store.attach_app(fp, "published")
    client.cookies.set("webtoapp_device_fingerprint", fp)
    res = client.delete("/api/history/published?purge=true", headers={"X-Edit-Token": token})
    assert res.status_code == 403
    assert main.history_store.device_owns_app(fp, "published")
    assert (tmp_path / "published").exists()


def test_bulk_checks_all_credentials_before_deleting(client, tmp_path):
    body = {"app_ids": ["published", "another"], "edit_tokens": {"published": "edit-published", "another": "bad"}}
    assert client.post("/api/history/delete-bulk", json=body).status_code == 403
    assert (tmp_path / "published").exists()
    assert main.history_store.device_owns_app("creator", "published")
    assert main.history_store.device_owns_app("creator", "another")


def test_bulk_separates_local_removal_and_permanent_deletion(client, tmp_path):
    main.community_store.transfer_creator("another", "other")
    body = {"app_ids": ["published", "another", "published"], "edit_tokens": {"published": "edit-published"}}
    res = client.post("/api/history/delete-bulk", json=body)
    assert res.status_code == 200
    assert res.json()["removed"] == ["published", "another"]
    assert res.json()["purged"] == ["published"]
    assert res.json()["history"]["items"] == []
    assert not (tmp_path / "published").exists()
    assert (tmp_path / "another/downloads/android.apk").is_file()


def test_managed_app_requires_retirement(client, tmp_path):
    with main.cloud_store.transaction() as db:
        db.execute("INSERT INTO managers(app,owner) VALUES('published',1)")
    res = client.delete("/api/history/published?purge=true", headers={"X-Edit-Token": "edit-published"})
    assert res.status_code == 409
    assert main.history_store.device_owns_app("creator", "published")
    assert (tmp_path / "published").exists()


def test_cleanup_failure_keeps_management_entry(client, tmp_path, monkeypatch):
    def fail(path):
        raise OSError("unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(main.shutil, "rmtree", fail)
        res = client.delete("/api/history/published?purge=true", headers={"X-Edit-Token": "edit-published"})
    assert res.status_code == 503
    assert main.history_store.device_owns_app("creator", "published")
    assert (tmp_path / "published").exists()


def test_bulk_keeps_failed_item_and_returns_actual_results(client, tmp_path, monkeypatch):
    original = main.shutil.rmtree

    def fail_one(path):
        if path.name == "another":
            raise OSError("unavailable")
        original(path)

    body = {"app_ids": ["published", "another"],
            "edit_tokens": {"published": "edit-published", "another": "edit-another"}}
    with monkeypatch.context() as patch:
        patch.setattr(main.shutil, "rmtree", fail_one)
        res = client.post("/api/history/delete-bulk", json=body)
    assert res.json()["purged"] == ["published"]
    assert res.json()["failed"] == ["another"]
    assert [r["app_id"] for r in res.json()["history"]["items"]] == ["another"]
    assert (tmp_path / "another").exists()
