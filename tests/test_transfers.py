import asyncio
import json
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from starlette.requests import ClientDisconnect
from fastapi.testclient import TestClient

from server import main, upload_sessions
from server.build_queue import DistillTaskQueue
from server.task_store import TaskStore


def install_queue(monkeypatch, tmp_path):
    store = TaskStore(tmp_path / "tasks.db")
    queue = DistillTaskQueue(Mock(), store=store, max_pending_per_device=10)
    monkeypatch.setattr(main, "task_store", store)
    monkeypatch.setattr(main, "distill_queue", queue)
    monkeypatch.setattr(main, "APPS_DIR", tmp_path)
    return queue


def test_url_build_preview_replay_and_expired_fallback(monkeypatch, tmp_path):
    icon = "data:image/png;base64," + "a" * 50000
    url = "https://preview.example/"
    monkeypatch.setattr(main.analyzer, "analyze", AsyncMock(return_value={"faviconDataUrl": icon}))
    monkeypatch.setattr(main.analyzer, "icon_result", AsyncMock(return_value=icon))
    for limiter in (main.distill_rate_limiter, main.analyze_rate_limiter):
        monkeypatch.setattr(limiter, "allow", AsyncMock(return_value=True))
    budget = AsyncMock()
    proof = Mock()
    monkeypatch.setattr(main, "_enforce_build_budgets", budget)
    monkeypatch.setattr(main, "_require_pow", proof)
    monkeypatch.setattr(main, "_enforce_daily_quota", Mock())
    queue = install_queue(monkeypatch, tmp_path)
    submit = AsyncMock(wraps=queue.submit)
    monkeypatch.setattr(main.distill_queue, "submit", submit)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="https://test") as client:
            direct = (await client.post("/api/analyze", json={"url": url})).json()
            deferred = (await client.get("/api/analyze/icon/test")).json()
            assert direct["faviconDataUrl"] == deferred["faviconDataUrl"] == icon
            for preview in (direct, deferred):
                headers = {"Idempotency-Key": preview["iconRef"]}
                options = {"analysis-icon-ref": preview["iconRef"]}
                payload = {"url": url, "options": options}
                before = submit.await_count

                async def send():
                    return await client.post("/api/distill", json=payload, headers=headers)

                a, b = await asyncio.gather(send(), send())
                assert a.status_code == b.status_code == 202
                assert a.json() == b.json()
                assert len(a.request.content) < 200
                assert sorted(r.headers.get("x-wta-replayed", "") for r in (a, b)) == ["", "1"]
                assert submit.await_count == budget.await_count == proof.call_count == before + 1
                assert submit.await_args.args[0]["options"] == {"custom-icon-data-url": icon}
                payload["name"] = "changed"
                assert (await send()).json()["detail"]["code"] == "submission.conflict"
                headers["Idempotency-Key"] += "x"
                options["analysis-icon-ref"] = "expired"
                assert (await send()).json()["detail"]["code"] == "icon.expired"
                assert submit.await_count == budget.await_count == proof.call_count == before + 1
                options.clear()
                options["custom-icon-data-url"] = "custom"
                assert (await send()).headers["x-wta-icon"] == "inline"
                assert submit.await_args.args[0]["options"] == options

    asyncio.run(run())


def test_download_revalidation_ranges_and_accounting(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "APPS_DIR", tmp_path)
    visit = Mock()
    monkeypatch.setattr(main.history_store, "record_visit", visit)
    path = tmp_path / "ab407abc" / "downloads" / "android.apk"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"0123456789")
    client = TestClient(main.app)
    url = "/a/ab407abc/download/android"
    head = client.head(url)
    assert head.headers["content-length"] == "10" and not head.content
    assert not visit.called
    full = client.get(url)
    assert full.content == client.get(url).content == path.read_bytes()
    assert full.headers["cache-control"] == "private, no-cache"
    tag = full.headers["etag"]
    cached = client.get(url, headers={"If-None-Match": "W/" + tag})
    assert cached.status_code == 304 and not cached.content
    for span, data in [("0-3", b"0123"), ("3-6", b"3456"), ("7-", b"789"), ("-2", b"89")]:
        part = client.get(url, headers={"Range": "bytes=" + span, "If-Range": tag})
        assert part.status_code == 206 and part.content == data
        assert int(part.headers["content-length"]) == len(data)
        assert part.headers["content-disposition"] == full.headers["content-disposition"]
    bad = client.get(url, headers={"Range": "bytes=10-"})
    assert bad.status_code == 416 and bad.headers["content-range"] == "bytes */10"
    visit.assert_called_once_with("ab407abc", "download:android")
    path.write_bytes(b"updated")
    fresh = client.get(url, headers={"If-None-Match": tag, "If-Range": tag, "Range": "bytes=3-"})
    assert fresh.status_code == 200 and fresh.content == b"updated"
    assert fresh.headers["etag"] != tag and visit.call_count == 2

def test_html_ack_survives_restart_and_consumed_uploads(monkeypatch, tmp_path):
    queue = install_queue(monkeypatch, tmp_path)
    budget = AsyncMock()
    monkeypatch.setattr(main, "_enforce_build_budgets", budget)
    monkeypatch.setattr(main, "_enforce_daily_quota", Mock())
    monkeypatch.setattr(main, "_upload_disk_full", AsyncMock(return_value=False))
    monkeypatch.setattr(main.distill_rate_limiter, "allow", AsyncMock(return_value=True))
    monkeypatch.setattr(main.upload_chunk_rate_limiter, "allow", AsyncMock(return_value=True))
    proof = Mock()
    monkeypatch.setattr(main, "_require_pow", proof)
    client = TestClient(main.app)
    client.cookies.set("webtoapp_device_fingerprint", "test-device-a")
    headers = {"Idempotency-Key": "html-retry-fixed-key"}

    def upload(name, data):
        result = client.post("/api/upload/html", json={"filename": name, "size": len(data)})
        token = result.json()["upload_id"]
        assert client.put(f"/api/upload/html/{token}/0", content=data).status_code == 200
        return token

    html = upload("page.html", b"<html>testing</html>")
    images = {"custom-icon-data-url": "data:image/png;base64,eA==",
              "about-images": ["data:image/png;base64,eA=="]}
    assets = upload("build-assets.json", json.dumps(images).encode())
    data = {"name": "Demo", "upload_id": html, "options": json.dumps({"asset-upload-id": assets})}

    def send(fields):
        return client.post("/api/distill/html", data=fields, headers=headers)

    first = send(data)
    assert first.status_code == 202, first.text
    assert queue.active_payloads()[0]["options"] == images
    assert not (tmp_path / "_uploads" / assets).exists()
    assert not (tmp_path / "_uploads" / html).exists()
    install_queue(monkeypatch, tmp_path)
    second = send(dict(data, pow_challenge="refreshed"))
    assert second.status_code == 202 and first.json() == second.json()
    assert second.headers["x-wta-replayed"] == "1"
    assert client.get("/api/build-receipt", headers=headers).json() == first.json()
    assert send(dict(data, name="different")).status_code == 409
    assert budget.await_count == proof.call_count == main.task_store.stats()["total"] == 1
    client.cookies.set("webtoapp_device_fingerprint", "test-device-b")
    assert client.get("/api/build-receipt", headers=headers).json()["status"] == "unknown"
    assert send(data).json()["detail"]["code"] == "upload.expired"
    assert budget.await_count == 1


def test_assets_bound_to_owner_and_restricted_to_images(monkeypatch, tmp_path):
    queue = install_queue(monkeypatch, tmp_path)
    monkeypatch.setattr(main.distill_rate_limiter, "allow", AsyncMock(return_value=True))
    monkeypatch.setattr(main, "_enforce_daily_quota", Mock())
    budget = AsyncMock()
    monkeypatch.setattr(main, "_enforce_build_budgets", budget)
    client = TestClient(main.app)
    headers = {"Idempotency-Key": "image-test-key-001"}
    root = main._upload_sessions_root()
    for assets, code in [({"url": "https://example.com/"}, 422),
                         ({"custom-icon-data-url": "data:image/png;base64,AA=="}, 202)]:
        data = json.dumps(assets).encode()
        owner = "owner-fingerprint"
        token = upload_sessions.create(root, "build-assets.json", len(data), owner, 1024)
        upload_sessions.append_chunk(root, token, owner, 0, data)
        fields = {"url": "https://example.com", "options": {"asset-upload-id": token}}
        client.cookies.set("webtoapp_device_fingerprint", "other-fingerprint")
        assert client.post("/api/distill", json=fields, headers=headers).status_code == 409
        client.cookies.set("webtoapp_device_fingerprint", owner)
        assert client.post("/api/distill", json=fields, headers=headers).status_code == code
        if code == 422:
            upload_sessions.discard(root, token, owner)
    assert queue.active_payloads()[0]["options"] == assets
    assert budget.await_count == 1


def test_open_upload_retries_reuse_session_and_keep_device_limit(monkeypatch, tmp_path):
    install_queue(monkeypatch, tmp_path)
    monkeypatch.setattr(main, "_upload_disk_full", AsyncMock(return_value=False))
    monkeypatch.setattr(main.upload_chunk_rate_limiter, "allow", AsyncMock(return_value=True))
    client = TestClient(main.app)
    body = {"filename": "test.html", "size": 50000, "part_bytes": 16384}

    def start(key, options=body):
        return client.post("/api/upload/html", json=options, headers={"Idempotency-Key": key})

    request_id = "upload-session-one"
    first = start(request_id).json()
    assert start(request_id).json() == first
    path = "/api/upload/html/" + first["upload_id"]
    assert client.put(path + "/0", content=b"a" * 16384).status_code == 200
    assert start(request_id).json() == dict(first, received=16384, next_index=1)
    assert start(request_id, dict(body, size=60000)).status_code == 409
    assert start("upload-session-two").status_code == 200
    assert start("upload-session-three").status_code == 429
    assert start(request_id).json()["write_token"] == first["write_token"]


def test_receipt_and_admission_commit_together(tmp_path, monkeypatch):
    store = TaskStore(tmp_path / "tasks.db")
    other = TaskStore(tmp_path / "tasks.db")
    receipt = ("scope", "owner")
    assert store.reserve("scope", "digest", "owner")[0] == "new"
    assert other.reserve("scope", "digest", "other")[0] == "pending"
    assert other.reserve("scope", "different", "other")[0] == "conflict"
    with monkeypatch.context() as patch:
        patch.setattr(store, "upsert", Mock(side_effect=OSError("storage full")))
        with pytest.raises(OSError, match="storage full"):
            store.admit({"task_id": "id"}, receipt, {"task_id": "id"})
    assert other.lookup("scope") == {"status": "pending"}
    store.release(*receipt)
    assert other.lookup("scope") is None
    assert other.reserve("scope", "digest", "retry")[0] == "new"
    other.admit({"task_id": "id"}, ("scope", "retry"), {"task_id": "id"})
    assert store.lookup("scope") == {"task_id": "id"}
    assert store.get("id")["task_id"] == "id"


def test_inline_html_replay_checks_bytes_not_multipart_boundary(monkeypatch, tmp_path):
    install_queue(monkeypatch, tmp_path)
    monkeypatch.setattr(main, "_enforce_build_budgets", AsyncMock())
    monkeypatch.setattr(main, "_enforce_daily_quota", Mock())
    monkeypatch.setattr(main, "_upload_disk_full", AsyncMock(return_value=False))
    monkeypatch.setattr(main.distill_rate_limiter, "allow", AsyncMock(return_value=True))
    client = TestClient(main.app)
    headers = {"Idempotency-Key": "multipart-build-42"}

    def send(content):
        return client.post("/api/distill/html", files={"file": ("index.html", content, "text/html")},
                           data={"name": "Inline"}, headers=headers)

    a = send(b"<html>one</html>")
    b = send(b"<html>one</html>")
    assert a.status_code == b.status_code == 202
    assert a.json() == b.json()
    assert send(b"<html>two</html>").status_code == 409
    assert main._enforce_build_budgets.await_count == 1


def test_build_metrics_accept_only_bounded_timings(monkeypatch):
    client = TestClient(main.app)
    events = Mock()
    monkeypatch.setattr(main, "log_event", events)
    fields = {"stage": "uploading", "uploading": 2000, "html": True, "filename": "example.html"}
    assert client.post("/api/build-metrics", json=fields).status_code == 204
    events.assert_called_once_with("build_client_timing", task_id=None, stage="uploading", html=True,
                                   preparing_ms=0, verifying_ms=0, uploading_ms=2000, submitting_ms=0, staged_ms=0)
    for invalid in ({"stage": "secret"}, {"uploading": -1}, {"verifying": "anything"}, {"uploading": True}):
        assert client.post("/api/build-metrics", json={**fields, **invalid}).status_code == 422
    assert events.call_count == 1


def test_interrupted_part_does_not_advance_offset(monkeypatch):
    async def stream():
        yield b'partial'
        raise ClientDisconnect()

    request = Mock(stream=stream, cookies={})
    monkeypatch.setattr(main, "_client_ip", lambda _: "test")
    monkeypatch.setattr(main.upload_chunk_rate_limiter, "allow", AsyncMock(return_value=True))
    writer = Mock()
    monkeypatch.setattr(upload_sessions, "append_chunk", writer)
    event = Mock()
    monkeypatch.setattr(main, "log_event", event)
    result = asyncio.run(main.upload_html_chunk("test", 1, request))
    assert result.status_code == 499
    writer.assert_not_called()
    event.assert_called_once_with("upload_interrupted", received_bytes=7, part_index=1)
