import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from server import cloud_releases, main
from server.engine import managed_desktop
from server.engine.apk_builder import ApkBuilder
from server.cloud_store import CloudStore
from server.community_store import CommunityStore
from server.history_store import HistoryStore


@pytest.fixture
def managed(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_MANAGEMENT", "1")
    monkeypatch.setattr(main, "APPS_DIR", tmp_path)
    monkeypatch.setattr(main, "cloud_store", CloudStore(tmp_path / "_cloud.sqlite3"))
    monkeypatch.setattr(
        main, "community_store", CommunityStore(tmp_path / "_community.sqlite3")
    )
    monkeypatch.setattr(
        main, "history_store", HistoryStore(tmp_path / "_history.sqlite3")
    )
    monkeypatch.setattr(main, "_keystore_dir", lambda: tmp_path / "keys")
    app = tmp_path / "testapp"
    app.mkdir()
    recipe = {
        "id": app.name,
        "edit_token": "owner-key",
        "url": "https://example.org",
        "android_version_code": 1,
        "name": "Example",
    }
    (app / "recipe.json").write_text(json.dumps(recipe))
    main.history_store.record_build("creator", recipe, "/a/testapp", None)
    client = TestClient(main.app)
    client.cookies.set("webtoapp_device_fingerprint", "creator")
    client.headers["x-edit-token"] = "owner-key"
    return client, app


def test_claim_retention_recovery_and_retirement(managed, monkeypatch):
    client, app = managed
    url = "/api/apps/testapp/cloud"
    assert (
        client.post(url + "/claim", headers={"x-edit-token": "wrong"}).status_code
        == 403
    )
    assert client.get("/api/history").json()["items"][0]["cloud_managed"] is False
    assert client.post(url + "/claim").status_code == 200
    assert client.get("/api/history").json()["items"][0]["cloud_managed"] is True
    assert client.get(url).json()["builds"] == []
    assert client.post(url + "/claim").status_code == 200
    assert client.delete("/api/history/testapp").status_code == 200
    monkeypatch.setattr(
        main.history_store, "list_expired_apps", lambda _: [{"app_id": app.name}]
    )
    assert main._purge_expired_generated_apps() == 0
    assert (app / "recipe.json").exists()
    client.cookies.set("webtoapp_device_fingerprint", "replacement")
    assert client.post(url + "/claim").status_code == 409
    user = client.get("/api/me").json()["profile"]["user_num"]
    monkeypatch.setattr(main.config, "admin_token", lambda: "operator")
    action = {"user_num": user, "reason": "Verified creator"}
    recovery = "/api/admin/apps/testapp/recovery"
    assert client.post(recovery, json=action).status_code == 403
    approval = client.post(recovery, json=action, headers={"x-admin-token": "operator"})
    code = approval.json()["code"]
    result = client.post(url + "/recover", json={"code": code})
    assert result.status_code == 200
    assert client.post(url + "/recover", json={"code": code}).status_code == 403
    assert client.delete(url, headers={"x-confirm-retire": app.name}).status_code == 403
    client.headers["x-edit-token"] = result.json()["edit_token"]
    assert client.delete(url).status_code == 409
    assert client.delete(url, headers={"x-confirm-retire": app.name}).status_code == 200
    assert not app.exists()


def test_releases_keep_drafts_out_of_downloads(managed):
    from server.cloud_releases import snapshot

    client, app = managed
    url = "/api/apps/testapp/cloud"
    assert client.post(url + "/claim").is_success
    recipe = main._load_recipe(app.name)
    artifacts = app / "downloads"
    artifacts.mkdir()
    current = artifacts / "windows.zip"
    current.write_bytes(b"baseline")
    snapshot(main.cloud_store, app.parent, app.name, app, recipe, baseline=True)
    current.unlink()
    current.write_bytes(b"new")
    recipe.update(managed_origin="https://example.org", android_version_code=2)
    (app / "recipe.json").write_text(json.dumps(recipe))
    snapshot(main.cloud_store, app.parent, app.name, app, recipe)
    assert client.get("/a/testapp/download/windows").content == b"baseline"
    assert client.get("/a/testapp/builds/2/windows").status_code == 404
    link = client.post(url + "/builds/2/windows/preview").json()["url"]
    assert client.get(link).content == b"new"
    assert client.get(link.replace("testapp", "anotherapp")).status_code == 410
    with main.cloud_store.transaction() as db:
        db.execute("UPDATE previews SET expires=0")
    assert client.get(link).status_code == 410
    where = "/api/apps/testapp/runtime/check-in"
    headers = {"Authorization": "Bearer " + "a" * 64}
    state = {"platform": "windows", "version": 1}
    assert client.post(where, json=state).status_code == 401
    instance = client.post(where, json=state, headers=headers).json()
    policy = {
        "platform": "windows",
        "notes": "Update",
        "version": 2,
        "minimum": 2,
        "audience": {"device": instance["device"]},
    }
    assert (
        client.post(url + "/releases?preview=true", json=policy).json()["required"] == 1
    )
    release = client.post(url + "/releases", json=policy).json()["release"]
    answer = client.post(where, json=state, headers=headers).json()["update"]
    assert answer["required"]
    assert client.get(answer["url"]).content == b"new"
    assert client.get("/a/testapp/download/windows").content == b"baseline"
    assert (
        client.post(
            where, json=state, headers={"Authorization": "Bearer " + "b" * 64}
        ).json()["update"]
        is None
    )
    assert client.delete(url + f"/releases/{release}").is_success
    assert client.post(where, json=state, headers=headers).json()["update"] is None


def test_scheduled_notification_permissions_and_receipts(managed, monkeypatch):
    from server import cloud_messages

    client, app = managed
    manage = "/api/apps/testapp/cloud"
    run = "/api/apps/testapp/runtime"
    client.post(manage + "/claim").raise_for_status()
    headers = {"Authorization": "Bearer " + "1" * 64}
    client.post(
        run + "/check-in", headers=headers, json={"platform": "linux", "version": 1}
    ).raise_for_status()
    item = {
        "title": "Maintenance",
        "body": "Tomorrow",
        "mode": "system",
        "audience": {"platform": "linux"},
    }
    assert (
        client.post(manage + "/notices?preview=true", json=item).json()["reachable"]
        == 1
    )
    notice = client.post(manage + "/notices", json=item).json()["notice"]
    assert client.post(run + "/pending", headers=headers).json()["enabled"] is False
    client.post(
        run + "/subscription", headers=headers, json={"enabled": True}
    ).raise_for_status()
    assert (
        client.post(run + "/pending", headers=headers).json()["messages"][0]["id"]
        == notice
    )
    assert not client.post(run + "/pending", headers=headers).json()["messages"]
    client.post(
        run + "/receipt", headers=headers, json={"notice": notice, "state": "displayed"}
    ).raise_for_status()
    listing = client.get(manage).json()["notices"][0]
    assert listing["displayed"] == 1 and listing["opened"] == 0
    client.delete(manage + f"/notices/{notice}").raise_for_status()
    check = client.post(
        run + "/check-in", headers=headers, json={"platform": "linux", "version": 1}
    ).json()
    assert check["messages"] == []
    when = cloud_messages.now() + 3600
    client.post(manage + "/notices", json={**item, "starts": when}).raise_for_status()
    assert not client.post(run + "/pending", headers=headers).json()["messages"]
    monkeypatch.setattr(cloud_messages, "now", lambda: when + 10)
    assert client.post(run + "/pending", headers=headers).json()["messages"]
    client.post(
        run + "/subscription", headers=headers, json={"enabled": False}
    ).raise_for_status()
    assert not client.post(run + "/pending", headers=headers).json()["enabled"]


def test_license_concurrency_transfer_pause_and_launch(managed):
    from concurrent.futures import ThreadPoolExecutor

    client, app = managed
    cloud = "/api/apps/testapp/cloud"
    run = "/api/apps/testapp/runtime"
    client.post(cloud + "/claim").raise_for_status()
    client.post(cloud + "/licensing", json={"enabled": True}).raise_for_status()
    issued = client.post(cloud + "/codes", json={"kind": "trial", "slots": 1}).json()[
        "codes"
    ][0]
    state = {"version": 1, "platform": "android"}
    headers = [{"Authorization": "Bearer " + c * 64} for c in "ab"]
    ids = []
    for h in headers:
        check = client.post(run + "/check-in", headers=h, json=state).json()
        assert check["license"]["required"] and not check["license"]["active"]
        ids.append(check["device"])
        assert client.post(run + "/launch", headers=h).status_code == 403
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda h: client.post(
                    run + "/redeem", json={"code": issued}, headers=h
                ).json(),
                headers,
            )
        )
    winner = next(i for i, v in enumerate(results) if v.get("active"))
    other = 1 - winner
    assert results[other]["transfer"][0]["device"] == ids[winner]
    assert client.post(
        run + "/redeem", json={"code": issued}, headers=headers[winner]
    ).json()["active"]
    assert client.post(
        run + "/redeem",
        json={"code": issued, "replace_device": ids[winner]},
        headers=headers[other],
    ).json()["active"]
    assert client.post(run + "/launch", headers=headers[winner]).status_code == 403
    assert client.post(run + "/launch", headers=headers[other]).is_success
    record = client.get(cloud).json()
    assert record["codes"][0]["used"] == 1 and issued not in json.dumps(record)
    endpoint = cloud + "/codes/" + record["codes"][0]["id"]
    client.post(endpoint, json={"action": "pause"}).raise_for_status()
    assert client.post(run + "/launch", headers=headers[other]).status_code == 403
    client.post(endpoint, json={"action": "resume"}).raise_for_status()
    client.post(run + "/unbind", headers=headers[other]).raise_for_status()
    assert client.get(cloud).json()["codes"][0]["used"] == 0


def test_channels_diagnostics_site_tickets_and_signed_offline_policy(managed):
    import base64
    import time
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    client, app = managed
    cloud = "/api/apps/testapp/cloud"
    run = "/api/apps/testapp/runtime"
    h = {"Authorization": "Bearer " + "c" * 64}
    client.post(cloud + "/claim").raise_for_status()
    channel = client.post(cloud + "/channels", json={"name": "beta"}).json()
    assert client.get(channel["url"], follow_redirects=False).status_code == 302
    policy = client.post(
        run + "/check-in", headers=h, json={"platform": "linux", "version": 1}
    ).json()
    lease = policy["lease"]
    key = Ed25519PublicKey.from_public_bytes(base64.b64decode(lease["public_key"]))
    key.verify(base64.b64decode(lease["signature"]), base64.b64decode(lease["payload"]))
    assert json.loads(base64.b64decode(lease["payload"]))["device"] == policy["device"]
    client.post(
        run + "/channel", headers=h, json={"code": channel["code"]}
    ).raise_for_status()
    ref = client.post(
        run + "/diagnostics", headers=h, json={"stage": "site", "note": "White screen"}
    ).json()["reference"]
    data = client.get(cloud).json()
    assert data["channels"][0]["installs"] == 1 and data["diagnostics"][0]["ref"] == ref
    client.delete(cloud + "/channels/" + channel["code"]).raise_for_status()
    assert client.get(channel["url"]).status_code == 410
    assert (
        client.post(
            cloud + "/target", json={"url": "https://backup.example.org"}
        ).status_code
        == 409
    )
    assert client.post(cloud + "/site-key").status_code == 409
    client.post(
        cloud + "/domains", json={"url": "https://example.org"}
    ).raise_for_status()
    with main.cloud_store.transaction() as db:
        db.execute(
            "UPDATE domains SET verified=? WHERE app=?", (int(time.time()), app.name)
        )
    secret = client.post(cloud + "/site-key").json()["key"]
    ticket = (
        client.post(run + "/launch", headers=h).json()["url"].split("wta_ticket=")[1]
    )
    assert (
        client.post(run + "/verify-ticket", json={"ticket": ticket}).status_code == 403
    )
    auth = {"Authorization": "Bearer " + secret}
    assert (
        client.post(
            run + "/verify-ticket", headers=auth, json={"ticket": ticket}
        ).json()["device"]
        == policy["device"]
    )
    assert (
        client.post(
            run + "/verify-ticket", headers=auth, json={"ticket": ticket}
        ).status_code
        == 403
    )


def test_ntfy_registration_accepts_only_unifiedpush_topics(monkeypatch):
    from server.cloud_messages import endpoint_allowed

    monkeypatch.setenv("CLOUD_PUSH_HOSTS", "ntfy.sh")
    endpoint = "https://ntfy.sh/upC48R2x5fQh6A"
    assert endpoint_allowed(endpoint + "?up=1")
    assert endpoint_allowed(endpoint)
    assert not endpoint_allowed(endpoint + "?up=1&other=1")
    assert not endpoint_allowed(endpoint.replace("ntfy.sh", "example.org"))
    assert not endpoint_allowed(endpoint.replace("/up", "/up/"))


@pytest.fixture
def creation(managed, monkeypatch):
    client, app = managed
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://apps.example.test")
    monkeypatch.setenv("SITE_PUBLIC_BASE_URL", "https://sites.example.test")
    monkeypatch.delenv("CLOUD_PILOT_APP", raising=False)
    monkeypatch.setattr(main, "_enforce_build_budgets", AsyncMock())
    monkeypatch.setattr(main, "distill_rate_limiter", main.IPRateLimiter(max_requests=20, window_seconds=60))
    monkeypatch.setattr(main.distiller, "_generated_root", lambda: app.parent)
    monkeypatch.setattr(main.distiller, "_fetch_icon", lambda *args, **kwargs: None)
    monkeypatch.setattr(main.distiller, "_upload_downloads_to_cdn", lambda *args: {})
    submit = AsyncMock(return_value={"task_id": "pending"})
    monkeypatch.setattr(main.distill_queue, "submit", submit)

    def apk(self, output, url, *args, **kwargs):
        assert kwargs["feature_options"]["managed"]
        Path(output).write_text(url)
        return True

    def desktop(directory, platform, recipe, icon):
        (directory / cloud_releases.FILES[platform]).write_text(str(recipe["android_version_code"]))

    monkeypatch.setattr(ApkBuilder, "build_apk", apk)
    monkeypatch.setattr(managed_desktop, "package", desktop)
    monkeypatch.setattr(cloud_releases, "apk_certificate", lambda path: "a" * 64)
    return client, submit


@pytest.mark.parametrize("source", ["url", "html"])
def test_first_managed_download_and_owner(creation, source):
    client, submit = creation
    fields = {"enable_cloud": True, "name": "Example"}
    options = {"visibility": "private", "android-version-code": 7}
    if source == "html":
        res = client.post("/api/distill/html", data={**fields, "options": json.dumps(options)},
                          files={"file": ("app.html", b"<h1>Test</h1>", "text/html")})
    else:
        res = client.post("/api/distill", json={**fields, "url": "https://example.org", "options": options})
    assert res.status_code == 202
    payload = submit.await_args.args[0]
    result = main._run_distill_job(payload)
    app = result["app_id"]
    history = client.get("/api/history").json()["items"]
    assert {item["app_id"]: item["cloud_managed"] for item in history} == {app: True, "testapp": False}
    if source == "html":
        assert result["recipe"]["url"] == f"https://sites.example.test/a/{app}/site/index.html"
        assert (main.APPS_DIR / app / "site/index.html").read_bytes() == b"<h1>Test</h1>"
    assert result["recipe"]["visibility"] == "private"
    assert "edit_token" not in result["recipe"]
    assert client.get(f"/a/{app}/download/android").text == (
        f"https://apps.example.test/a/{app}/runtime?platform=android&version=7"
    )
    assert client.get(f"/a/{app}/download/windows").text == "7"
    assert client.get(f"/a/{app}/runtime").is_success
    api = f"/api/apps/{app}"
    check = client.post(api + "/runtime/check-in", json={"platform": "windows", "version": 7},
                        headers={"Authorization": "Bearer " + "a" * 64})
    assert check.json()["update"] is None
    assert client.get(api + "/cloud").status_code == 403
    client.headers["x-edit-token"] = result["edit_token"]
    overview = client.get(api + "/cloud").json()
    assert overview["total_devices"] == 1
    assert {r["platform"] for r in overview["releases"]} == set(cloud_releases.FILES)
    assert all(b["published"] for b in overview["builds"])
    if source == "url":
        update = {"app_id": app, "edit_token": result["edit_token"]}
        assert client.post("/api/distill", json=update).status_code == 202
        next_result = main._run_distill_job(submit.await_args.args[0])
        assert next_result["recipe"]["android_version_code"] == 8
        assert client.get(f"/a/{app}/builds/8/windows").status_code == 404
        assert client.get(f"/a/{app}/download/windows").text == "7"
    client.cookies.set("webtoapp_device_fingerprint", "other")
    assert client.get(api + "/cloud").status_code == 403


def test_cloud_creation_rejects_unsupported_requests(creation, monkeypatch):
    client, submit = creation
    url = "/api/distill"
    fields = {"enable_cloud": True, "url": "https://example.org"}
    assert client.post(url, json={**fields, "app_id": "testapp", "edit_token": "owner-key"}).status_code == 409
    monkeypatch.delenv("SITE_PUBLIC_BASE_URL")
    flags = client.get("/api/cloud/capabilities").json()
    assert flags["create_url"] and not flags["create_html"]
    assert client.post(url + "/html", data={"enable_cloud": True}).status_code == 409
    monkeypatch.setenv("CLOUD_PILOT_APP", "testapp")
    assert client.post(url, json=fields).status_code == 409
    monkeypatch.delenv("CLOUD_PILOT_APP")
    client.cookies.clear()
    assert client.post(url, json=fields).status_code == 400
    monkeypatch.setenv("CLOUD_MANAGEMENT", "0")
    assert client.post(url, json=fields).status_code == 409
    submit.assert_not_awaited()
    assert client.post(url, json={"url": fields["url"]}).status_code == 202
    assert "cloud_claim_bucket" not in submit.await_args.args[0]


def test_first_cloud_archive_failure_rolls_back(creation, monkeypatch):
    client, submit = creation
    monkeypatch.setattr(cloud_releases, "apk_certificate", Mock(side_effect=ValueError("No signature")))
    res = client.post("/api/distill", json={"enable_cloud": True, "url": "https://example.org"})
    assert res.status_code == 202
    payload = submit.await_args.args[0]
    with pytest.raises(ValueError, match="No signature"):
        main._run_distill_job(payload)
    app = payload["app_id"]
    assert not main.cloud_store.managed(app)
    assert not (main.APPS_DIR / app).exists()
    assert not (main.APPS_DIR / "_releases" / app).exists()


@pytest.mark.parametrize("signer", ["Signer #1", "V3.0 Signer:"])
def test_android_certificate_output(monkeypatch, signer):
    monkeypatch.setattr(ApkBuilder, "_find_tool", lambda *_: "apksigner")
    digest = "b" * 64
    output = f"{signer} certificate SHA-256 digest: {digest}\n"
    monkeypatch.setattr(cloud_releases.subprocess, "run", Mock(return_value=Mock(stdout=output)))
    assert cloud_releases.apk_certificate("android.apk") == digest
