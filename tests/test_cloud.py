import json

import pytest
from fastapi.testclient import TestClient

from server import main
from server.cloud_store import CloudStore
from server.community_store import CommunityStore
from server.history_store import HistoryStore


@pytest.fixture
def managed(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_MANAGEMENT", "1")
    monkeypatch.setattr(main, "APPS_DIR", tmp_path)
    monkeypatch.setattr(main, "cloud_store", CloudStore(tmp_path / "_cloud.sqlite3"))
    monkeypatch.setattr(main, "community_store", CommunityStore(tmp_path / "_community.sqlite3"))
    monkeypatch.setattr(main, "history_store", HistoryStore(tmp_path / "_history.sqlite3"))
    monkeypatch.setattr(main, "_keystore_dir", lambda: tmp_path / "keys")
    app = tmp_path / "testapp"
    app.mkdir()
    recipe = {"id": app.name, "edit_token": "owner-key", "url": "https://example.org",
              "android_version_code": 1, "name": "Example"}
    (app / "recipe.json").write_text(json.dumps(recipe))
    main.history_store.record_build("creator", recipe, "/a/testapp", None)
    client = TestClient(main.app)
    client.cookies.set("webtoapp_device_fingerprint", "creator")
    client.headers["x-edit-token"] = "owner-key"
    return client, app


def test_claim_retention_recovery_and_retirement(managed, monkeypatch):
    client, app = managed
    url = "/api/apps/testapp/cloud"
    assert client.post(url + "/claim", headers={"x-edit-token":"wrong"}).status_code == 403
    assert client.post(url + "/claim").status_code == 200
    assert client.post(url + "/claim").status_code == 200
    assert client.delete("/api/history/testapp").status_code == 200
    monkeypatch.setattr(main.history_store, "list_expired_apps", lambda _: [{"app_id": app.name}])
    assert main._purge_expired_generated_apps() == 0
    assert (app / "recipe.json").exists()
    client.cookies.set("webtoapp_device_fingerprint", "replacement")
    assert client.post(url + "/claim").status_code == 409
    user = client.get("/api/me").json()["profile"]["user_num"]
    monkeypatch.setattr(main.config, "admin_token", lambda: "operator")
    action = {"user_num": user, "reason": "Verified creator"}
    recovery = "/api/admin/apps/testapp/recovery"
    assert client.post(recovery, json=action).status_code == 403
    approval = client.post(recovery, json=action, headers={"x-admin-token":"operator"})
    code = approval.json()["code"]
    result = client.post(url + "/recover", json={"code":code})
    assert result.status_code == 200
    assert client.post(url + "/recover", json={"code":code}).status_code == 403
    assert client.delete(url, headers={"x-confirm-retire":app.name}).status_code == 403
    client.headers["x-edit-token"] = result.json()["edit_token"]
    assert client.delete(url).status_code == 409
    assert client.delete(url, headers={"x-confirm-retire":app.name}).status_code == 200
    assert not app.exists()
