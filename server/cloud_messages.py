import asyncio
import base64
import json
import os
import re
import time
from typing import Literal
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from server import main
from server.cloud import authorize, enabled
from server.cloud_releases import Audience, matches
from server.cloud_runtime import budget, installed
from server.net import pinned_targets


router = APIRouter()


class Notice(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    body: str = Field(min_length=1, max_length=1000)
    mode: Literal["inbox", "popup", "system"] = "inbox"
    starts: int = Field(0, ge=0)
    ends: int = Field(0, ge=0)
    audience: Audience = Field(default_factory=Audience)
    rule: Literal["always", "first", "expiry", "old"] = "always"


class Subscription(BaseModel):
    enabled: bool
    endpoint: str = Field("", max_length=1000)
    p256dh: str = Field("", max_length=90)
    auth: str = Field("", max_length=32)


class Receipt(BaseModel):
    notice: int = Field(gt=0)
    state: Literal["displayed", "opened"]


class Suspension(BaseModel):
    suspended: bool


def now():
    return int(time.time())


def new_notice(db, app, actor, item, release_id=None):
    starts = item.starts or now()
    ends = item.ends or starts + 7 * 86400
    if ends <= max(starts, now()) or ends - starts > 90 * 86400:
        raise HTTPException(422, "Choose a delivery window up to 90 days")
    budget(db, "notice:app:" + app, 25)
    budget(db, "notice:creator:" + str(actor), 100)
    cursor = db.execute(
        "INSERT INTO notices(app,title,body,mode,starts,ends,audience,rule,release_id) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (
            app,
            item.title,
            item.body,
            item.mode,
            starts,
            ends,
            item.audience.model_dump_json(),
            item.rule,
            release_id,
        ),
    )
    main.cloud_store.log(db, app, actor, f"sent notice {cursor.lastrowid}")
    return cursor.lastrowid


def eligible(db, notice, device, stamp):
    if not matches(json.loads(notice["audience"]), device):
        return False
    if notice["rule"] == "first":
        return (
            device["first_seen"] >= notice["starts"]
            and stamp - device["first_seen"] < 86400
        )
    if notice["rule"] == "expiry":
        expiry = db.execute(
            "SELECT expires FROM grants WHERE app=? AND device=?",
            (device["app"], device["device"]),
        ).fetchone()
        return bool(expiry and stamp < expiry[0] <= stamp + 3 * 86400)
    return True


def inbox(db, device, stamp=None):
    stamp = stamp or now()
    rows = db.execute(
        "SELECT n.*,r.displayed,r.opened FROM notices n JOIN managers m ON m.app=n.app "
        "LEFT JOIN receipts r ON r.notice=n.id AND r.device=? "
        "WHERE n.app=? AND m.suspended=0 AND n.active=1 AND n.starts<=? AND n.ends>? "
        "ORDER BY n.id DESC LIMIT 200",
        (device["device"], device["app"], stamp, stamp),
    )
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "body": r["body"],
            "mode": r["mode"],
            "displayed": bool(r["displayed"]),
            "opened": bool(r["opened"]),
        }
        for r in rows
        if eligible(db, r, device, stamp)
    ]


@router.post("/api/apps/{app_id}/cloud/notices")
def post_notice(app_id: str, item: Notice, request: Request, preview: bool = False):
    enabled()
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        if item.rule == "old" and item.audience.max_version == 2147483647:
            raise HTTPException(422, "Choose the last affected version")
        if db.execute(
            "SELECT suspended FROM managers WHERE app=?", (app_id,)
        ).fetchone()[0]:
            raise HTTPException(403, "Sending suspended")
        proposed = {
            "audience": item.audience.model_dump_json(),
            "rule": item.rule,
            "starts": item.starts or now(),
        }
        count = sum(
            eligible(db, proposed, d, now())
            for d in db.execute("SELECT * FROM installs WHERE app=?", (app_id,))
        )
        if preview:
            return {"reachable": count}
        return {"notice": new_notice(db, app_id, owner, item), "reachable": count}


@router.delete("/api/apps/{app_id}/cloud/notices/{notice}")
def retract(app_id: str, notice: int, request: Request):
    enabled()
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        if not db.execute(
            "UPDATE notices SET active=0 WHERE app=? AND id=?", (app_id, notice)
        ).rowcount:
            raise HTTPException(404, "Unknown notice")
        main.cloud_store.log(db, app_id, owner, f"withdrew notice {notice}")
    return {"active": False}


@router.post("/api/admin/apps/{app_id}/notifications")
def moderate(app_id: str, action: Suspension, request: Request):
    if not main._admin_authorized(request):
        raise HTTPException(403, "Administrator required")
    with main.cloud_store.transaction() as db:
        if not db.execute(
            "UPDATE managers SET suspended=? WHERE app=?", (action.suspended, app_id)
        ).rowcount:
            raise HTTPException(404, "Unknown app")
        main.cloud_store.log(
            db, app_id, 0, "push suspended" if action.suspended else "push restored"
        )
    return action


def endpoint_allowed(value):
    parsed = urlparse(value)
    allowed = os.getenv("CLOUD_PUSH_HOSTS", "ntfy.sh").split(",")
    return (
        parsed.scheme == "https"
        and parsed.netloc == parsed.hostname
        and parsed.hostname in {h.strip() for h in allowed}
        and re.fullmatch(r"/up[A-Za-z0-9_-]{8,128}", parsed.path) is not None
        and parsed.query in ("", "up=1")
        and not parsed.fragment
    )


@router.post("/api/apps/{app_id}/runtime/subscription")
def subscribe(app_id: str, item: Subscription, request: Request):
    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)
        if item.enabled and device["platform"] == "android":
            if not endpoint_allowed(item.endpoint):
                raise HTTPException(422, "Unsupported push provider")
            try:
                key = base64.urlsafe_b64decode(item.p256dh + "==")
                auth = base64.urlsafe_b64decode(item.auth + "==")
                from cryptography.hazmat.primitives.asymmetric import ec

                ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), key)
                if len(auth) != 16:
                    raise ValueError()
            except ValueError:
                raise HTTPException(422, "Invalid push keys")
        elif item.endpoint:
            raise HTTPException(422, "Unexpected push endpoint")
        db.execute(
            "DELETE FROM subscriptions WHERE app=? AND device=?",
            (app_id, device["device"]),
        )
        if item.enabled:
            db.execute(
                "INSERT INTO subscriptions VALUES(?,?,?,?,?)",
                (app_id, device["device"], item.endpoint, item.p256dh, item.auth),
            )
        return {"enabled": item.enabled}


@router.post("/api/apps/{app_id}/runtime/pending")
def pending(app_id: str, request: Request):
    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)
        if not db.execute(
            "SELECT 1 FROM subscriptions WHERE app=? AND device=?",
            (app_id, device["device"]),
        ).fetchone():
            return {"messages": [], "enabled": False}
        stamp = now()
        recent = db.execute(
            "SELECT count(*) FROM receipts r JOIN notices n ON n.id=r.notice WHERE n.app=? "
            "AND device=? AND n.mode='system' AND displayed>?",
            (app_id, device["device"], stamp - 86400),
        ).fetchone()[0]
        for entry in inbox(db, device, stamp):
            if recent >= 3 or entry["mode"] != "system" or entry["displayed"]:
                continue
            row = db.execute(
                "SELECT lease FROM receipts WHERE notice=? AND device=?",
                (entry["id"], device["device"]),
            ).fetchone()
            if row and row[0] > stamp:
                continue
            db.execute(
                "INSERT INTO receipts(notice,device,lease) VALUES(?,?,?) ON CONFLICT(notice,device) "
                "DO UPDATE SET lease=excluded.lease",
                (entry["id"], device["device"], stamp + 90),
            )
            return {"messages": [entry], "enabled": True}
        return {"messages": [], "enabled": True}


@router.post("/api/apps/{app_id}/runtime/receipt")
def receipt(app_id: str, action: Receipt, request: Request):
    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)
        if not any(m["id"] == action.notice for m in inbox(db, device)):
            raise HTTPException(404, "Message unavailable")
        stamp = now()
        opened = stamp if action.state == "opened" else 0
        db.execute(
            "INSERT INTO receipts(notice,device,displayed,opened) VALUES(?,?,?,?) "
            "ON CONFLICT(notice,device) DO UPDATE SET displayed=CASE WHEN displayed=0 THEN excluded.displayed ELSE displayed END,"
            "opened=MAX(opened,excluded.opened)",
            (action.notice, device["device"], stamp, opened),
        )
        return {"accepted": True}


def send_wake(job):
    import http_ece
    from cryptography.hazmat.primitives.asymmetric import ec

    endpoint = job["endpoint"]
    if not endpoint_allowed(endpoint):
        return 410
    key = base64.urlsafe_b64decode(job["p256dh"] + "==")
    auth = base64.urlsafe_b64decode(job["auth"] + "==")
    payload = http_ece.encrypt(
        b"sync",
        private_key=ec.generate_private_key(ec.SECP256R1()),
        dh=key,
        auth_secret=auth,
        version="aes128gcm",
    )
    for url, headers, extensions in pinned_targets(endpoint):
        headers.update(
            {
                "TTL": "600",
                "Content-Encoding": "aes128gcm",
                "Content-Type": "application/octet-stream",
            }
        )
        try:
            with (
                httpx.Client(timeout=6, trust_env=False) as client,
                client.stream(
                    "POST", url, headers=headers, content=payload, extensions=extensions
                ) as response,
            ):
                return response.status_code
        except httpx.TransportError:
            continue
    return 503


def dispatch():
    stamp = now()
    with main.cloud_store.transaction() as db:
        rows = db.execute(
            "SELECT s.*,n.id AS notice,n.audience,n.rule,n.starts,i.platform,i.version,i.channel,i.tag,i.first_seen "
            "FROM notices n JOIN managers m ON m.app=n.app JOIN subscriptions s ON s.app=n.app "
            "JOIN installs i ON i.app=s.app AND i.device=s.device LEFT JOIN receipts r ON r.notice=n.id AND r.device=s.device "
            "WHERE n.mode='system' AND s.endpoint<>'' AND n.active=1 AND m.suspended=0 AND n.starts<=? AND n.ends>? "
            "AND COALESCE(r.accepted,0)=0 AND COALESCE(r.displayed,0)=0 AND COALESCE(r.retry,0)<=? "
            "ORDER BY n.id LIMIT 50",
            (stamp, stamp, stamp),
        ).fetchall()
        jobs = []
        for row in rows:
            match = eligible(db, row, row, stamp)
            db.execute(
                "INSERT INTO receipts(notice,device,retry) VALUES(?,?,?) ON CONFLICT(notice,device) DO UPDATE SET retry=excluded.retry",
                (row["notice"], row["device"], stamp + (300 if match else 3600)),
            )
            if match:
                jobs.append(dict(row))
    for job in jobs:
        try:
            status = send_wake(job)
        except (ValueError, OSError, httpx.HTTPError):
            status = 503
        with main.cloud_store.transaction() as db:
            if 200 <= status < 300:
                db.execute(
                    "UPDATE receipts SET accepted=? WHERE notice=? AND device=?",
                    (stamp, job["notice"], job["device"]),
                )
            elif status in {404, 410}:
                db.execute(
                    "DELETE FROM subscriptions WHERE app=? AND device=? AND endpoint=?",
                    (job["app"], job["device"], job["endpoint"]),
                )


async def sender():
    while True:
        try:
            await asyncio.to_thread(dispatch)
        except Exception as exc:
            main.log_event("cloud_dispatch_error", reason=type(exc).__name__)
        await asyncio.sleep(15)


@router.post("/api/apps/{app_id}/runtime/listen")
async def listen(app_id: str, request: Request):
    for _ in range(9):
        result = await asyncio.to_thread(pending, app_id, request)
        if (
            not result["enabled"]
            or result["messages"]
            or await request.is_disconnected()
        ):
            return result
        await asyncio.sleep(5)
    return {"messages": [], "enabled": True}


@router.post("/api/apps/{app_id}/runtime/test-notification")
def test_notification(app_id: str, request: Request):
    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)
        if not db.execute(
            "SELECT 1 FROM subscriptions WHERE app=? AND device=?",
            (app_id, device["device"]),
        ).fetchone():
            raise HTTPException(409, "Enable system notifications first")
        manager = db.execute(
            "SELECT suspended FROM managers WHERE app=?", (app_id,)
        ).fetchone()
        if manager["suspended"]:
            raise HTTPException(403, "Notifications suspended")
        budget(db, "notification-test:" + device["device"], 3)
        stamp = now()
        row = db.execute(
            "INSERT INTO notices(app,title,body,mode,starts,ends,audience,rule) VALUES(?,?,?,?,?,?,?,?)",
            (
                app_id,
                main._load_recipe(app_id).get("name") or app_id,
                "Test notification · 测试通知",
                "system",
                stamp,
                stamp + 600,
                Audience(device=device["device"]).model_dump_json(),
                "always",
            ),
        )
        return {"queued": row.lastrowid}
