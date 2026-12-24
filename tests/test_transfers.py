import asyncio
from unittest.mock import AsyncMock, Mock

import httpx
from fastapi.testclient import TestClient

from server import main


def test_url_build_preview_replay_and_expired_fallback(monkeypatch):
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
    submit = AsyncMock(return_value={"task_id": "one", "status": "pending"})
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
