import base64
import hashlib
import json
import secrets
from contextlib import closing
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from server import main
from server.cloud import authorize, enabled
from server.cloud_messages import now
from server.cloud_runtime import budget, installed
from server.net import pinned_targets, read_limited_response


router = APIRouter()


class Switch(BaseModel):
    enabled: bool


class CodeBatch(BaseModel):
    kind: Literal["trial", "standard", "internal"] = "standard"
    count: int = Field(1, ge=1, le=100)
    slots: int = Field(1, ge=1, le=50)
    days: int = Field(30, ge=0, le=3650)


class ChangeCode(BaseModel):
    action: Literal["pause", "resume", "extend", "unbind"]
    days: int = Field(30, ge=1, le=3650)
    device: str = Field("", max_length=24)


class Redeem(BaseModel):
    code: str = Field(min_length=8, max_length=80)
    replace_device: str = Field("", max_length=24)


class DeviceTag(BaseModel):
    tag: str = Field("", max_length=40)


class Channel(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    days: int = Field(30, ge=1, le=365)


class BindChannel(BaseModel):
    code: str = Field(min_length=6, max_length=32)


class Diagnostic(BaseModel):
    stage: Literal["startup", "update", "activation", "site"]
    note: str = Field("", max_length=240)


class Domain(BaseModel):
    device: str = Field("", max_length=24)
    url: str = Field(min_length=10, max_length=1024)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def config_value(db, app, key, default=""):
    row = db.execute(
        "SELECT value FROM settings WHERE app=? AND key=?", (app, key)
    ).fetchone()
    return row[0] if row else default


def configure(db, app, key, value):
    db.execute(
        "INSERT INTO settings VALUES(?,?,?) ON CONFLICT(app,key) DO UPDATE SET value=excluded.value",
        (app, key, value),
    )


def entitlement(db, app_id, device):
    row = db.execute(
        "SELECT g.code,g.expires,c.kind,c.paused,c.expires AS until FROM grants g JOIN codes c "
        "ON c.app=g.app AND c.id=g.code WHERE g.app=? AND g.device=?",
        (app_id, device),
    ).fetchone()
    required = config_value(db, app_id, "license") == "1"
    expiry = row["until"] if row else 0
    active = bool(row and not row["paused"] and (not expiry or expiry > now()))
    return {
        "required": required,
        "active": active,
        "expires": expiry,
        "kind": row["kind"] if row else "",
        "valid_until": min(now() + 86400, expiry)
        if active and expiry
        else now() + 86400,
    }


@router.post("/api/apps/{app_id}/cloud/licensing")
def licensing(app_id: str, action: Switch, request: Request):
    enabled()
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        configure(db, app_id, "license", "1" if action.enabled else "0")
        main.cloud_store.log(
            db,
            app_id,
            owner,
            "activation required" if action.enabled else "activation optional",
        )
    return action


@router.post("/api/apps/{app_id}/cloud/codes")
def issue(app_id: str, batch: CodeBatch, request: Request):
    enabled()
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        if (
            db.execute("SELECT count(*) FROM codes WHERE app=?", (app_id,)).fetchone()[
                0
            ]
            + batch.count
            > 5000
        ):
            raise HTTPException(429, "Code limit reached")
        budget(db, "codes:" + str(owner), 100)
        values = []
        for _ in range(batch.count):
            raw = base64.b32encode(secrets.token_bytes(15)).decode()
            code = "-".join(raw[i : i + 6] for i in range(0, len(raw), 6))
            values.append(code)
            db.execute(
                "INSERT INTO codes(app,id,proof,kind,slots,expires) VALUES(?,?,?,?,?,?)",
                (
                    app_id,
                    raw[-10:],
                    digest(raw),
                    batch.kind,
                    batch.slots,
                    now() + batch.days * 86400 if batch.days else 0,
                ),
            )
        main.cloud_store.log(
            db, app_id, owner, f"issued {batch.count} activation codes"
        )
        return {"codes": values}


@router.post("/api/apps/{app_id}/cloud/codes/{code}")
def change_code(app_id: str, code: str, action: ChangeCode, request: Request):
    enabled()
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        row = db.execute(
            "SELECT * FROM codes WHERE app=? AND id=?", (app_id, code)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Code unavailable")
        if action.action == "unbind":
            if not db.execute(
                "DELETE FROM grants WHERE app=? AND code=? AND device=?",
                (app_id, code, action.device),
            ).rowcount:
                raise HTTPException(404, "Device not bound")
        elif action.action == "extend":
            expires = max(row["expires"], now()) + action.days * 86400
            db.execute(
                "UPDATE codes SET expires=? WHERE app=? AND id=?",
                (expires, app_id, code),
            )
            db.execute(
                "UPDATE grants SET expires=? WHERE app=? AND code=?",
                (expires, app_id, code),
            )
        else:
            db.execute(
                "UPDATE codes SET paused=? WHERE app=? AND id=?",
                (action.action == "pause", app_id, code),
            )
        main.cloud_store.log(db, app_id, owner, action.action + " " + code)
    return {"changed": True}


@router.post("/api/apps/{app_id}/runtime/redeem")
def redeem(app_id: str, action: Redeem, request: Request):
    raw = action.code.upper().replace("-", "").strip()
    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)["device"]
        budget(db, "redeem:" + device, 40)
        budget(db, "redeem:" + main._client_ip(request), 240)
    with main.cloud_store.transaction() as db:
        row = db.execute(
            "SELECT * FROM codes WHERE app=? AND proof=?", (app_id, digest(raw))
        ).fetchone()
        if not row or row["paused"] or (row["expires"] and row["expires"] <= now()):
            raise HTTPException(403, "Code invalid or expired")
        bound = [
            dict(r)
            for r in db.execute(
                "SELECT g.device,i.platform FROM grants g JOIN installs i "
                "ON g.app=i.app AND g.device=i.device WHERE g.app=? AND g.code=?",
                (app_id, row["id"]),
            )
        ]
        if not any(b["device"] == device for b in bound) and len(bound) >= row["slots"]:
            if not action.replace_device:
                return {"transfer": bound}
            if not db.execute(
                "DELETE FROM grants WHERE app=? AND code=? AND device=?",
                (app_id, row["id"], action.replace_device),
            ).rowcount:
                raise HTTPException(409, "Device no longer bound")
            budget(db, "transfer:" + app_id + row["id"], 2)
        db.execute(
            "INSERT INTO grants VALUES(?,?,?,?) ON CONFLICT(app,device) DO UPDATE SET code=excluded.code,expires=excluded.expires",
            (app_id, device, row["id"], row["expires"]),
        )
        return entitlement(db, app_id, device)


@router.post("/api/apps/{app_id}/runtime/unbind")
def unbind(app_id: str, request: Request):
    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)["device"]
        db.execute("DELETE FROM grants WHERE app=? AND device=?", (app_id, device))
        return {"unbound": True}


@router.post("/api/apps/{app_id}/cloud/devices/{device}")
def tag(app_id: str, device: str, action: DeviceTag, request: Request):
    enabled()
    with main.cloud_store.transaction() as db:
        authorize(db, app_id, request)
        if not db.execute(
            "UPDATE installs SET tag=? WHERE app=? AND device=?",
            (action.tag, app_id, device),
        ).rowcount:
            raise HTTPException(404, "Installation unavailable")
        return action


@router.post("/api/apps/{app_id}/cloud/channels")
def invite(app_id: str, action: Channel, request: Request):
    enabled()
    code = secrets.token_hex(5)
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        budget(db, "channels:" + str(owner), 50)
        db.execute(
            "INSERT INTO channels(app,code,name,expires) VALUES(?,?,?,?)",
            (app_id, code, action.name, now() + action.days * 86400),
        )
        return {"code": code, "url": f"/a/{app_id}/invite/{code}"}


@router.delete("/api/apps/{app_id}/cloud/channels/{code}")
def revoke_channel(app_id: str, code: str, request: Request):
    enabled()
    with main.cloud_store.transaction() as db:
        authorize(db, app_id, request)
        db.execute(
            "UPDATE channels SET active=0 WHERE app=? AND code=?", (app_id, code)
        )
    return {"active": False}


def valid_channel(db, app, code):
    return db.execute(
        "SELECT code FROM channels WHERE app=? AND code=? AND active=1 AND expires>?",
        (app, code, now()),
    ).fetchone()


@router.get("/a/{app_id}/invite/{code}")
def visit_channel(app_id: str, code: str):
    with main.cloud_store.transaction() as db:
        if not valid_channel(db, app_id, code):
            raise HTTPException(410, "Invitation expired")
        db.execute(
            "UPDATE channels SET visits=visits+1 WHERE app=? AND code=?", (app_id, code)
        )
    response = RedirectResponse(
        f"/a/{app_id}?invite={code}",
        status_code=302,
        headers={"Cache-Control": "no-store"},
    )
    response.set_cookie(
        "wta_invite",
        code,
        max_age=86400,
        path=f"/a/{app_id}/",
        httponly=True,
        secure=True,
        samesite="lax",
    )
    return response


@router.post("/api/apps/{app_id}/runtime/channel")
def bind_channel(app_id: str, action: BindChannel, request: Request):
    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)
        if not valid_channel(db, app_id, action.code):
            raise HTTPException(410, "Invitation expired")
        if device["channel"] and device["channel"] != action.code:
            raise HTTPException(409, "Installation already attributed")
        db.execute(
            "UPDATE installs SET channel=? WHERE app=? AND device=?",
            (action.code, app_id, device["device"]),
        )
    return {"channel": action.code}


@router.post("/api/apps/{app_id}/runtime/diagnostics")
def diagnostic(app_id: str, action: Diagnostic, request: Request):
    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)
        budget(db, "diag:" + device["device"], 8)
        ref = secrets.token_hex(5)
        db.execute("DELETE FROM diagnostics WHERE created<?", (now() - 30 * 86400,))
        db.execute(
            "INSERT INTO diagnostics VALUES(?,?,?,?,?,?,?,?)",
            (
                app_id,
                ref,
                device["device"],
                device["platform"],
                device["version"],
                action.stage,
                action.note,
                now(),
            ),
        )
    return {"reference": ref}


def https_origin(value):
    u = urlsplit(value)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username
        or u.password
        or u.port not in (443, None)
    ):
        raise HTTPException(422, "A public HTTPS website is required")
    return "https://" + u.hostname


@router.post("/api/apps/{app_id}/cloud/domains")
def challenge(app_id: str, action: Domain, request: Request):
    enabled()
    origin = https_origin(action.url)
    with main.cloud_store.transaction() as db:
        authorize(db, app_id, request)
        budget(db, "domain:" + app_id, 30)
        proof = secrets.token_urlsafe(32)
        db.execute(
            "INSERT INTO domains(app,origin,proof) VALUES(?,?,?) ON CONFLICT(app,origin) DO NOTHING",
            (app_id, origin, proof),
        )
        row = db.execute(
            "SELECT proof,verified FROM domains WHERE app=? AND origin=?",
            (app_id, origin),
        ).fetchone()
        return {
            "file": origin + "/.well-known/webtoapp-" + app_id + ".txt",
            "content": row["proof"],
            "verified": bool(row["verified"]),
        }


@router.post("/api/apps/{app_id}/cloud/domains/verify")
def verify_domain(app_id: str, action: Domain, request: Request):
    enabled()
    origin = https_origin(action.url)
    with main.cloud_store.transaction() as db:
        authorize(db, app_id, request)
        budget(db, "verification:" + app_id, 30)
        row = db.execute(
            "SELECT proof FROM domains WHERE app=? AND origin=?", (app_id, origin)
        ).fetchone()
    if not row:
        raise HTTPException(404, "Create a verification file first")
    url = origin + "/.well-known/webtoapp-" + app_id + ".txt"
    try:
        verified = False
        for pinned, headers, extensions in pinned_targets(url):
            with (
                httpx.Client(timeout=4, trust_env=False) as client,
                client.stream(
                    "GET", pinned, headers=headers, extensions=extensions
                ) as res,
            ):
                verified = (
                    res.status_code == 200
                    and read_limited_response(res, 1024).strip()
                    == row["proof"].encode()
                )
            if verified:
                break
    except (ValueError, OSError, httpx.HTTPError):
        verified = False
    if not verified:
        raise HTTPException(409, "Verification file did not match")
    with main.cloud_store.transaction() as db:
        authorize(db, app_id, request)
        db.execute(
            "UPDATE domains SET verified=? WHERE app=? AND origin=? AND proof=?",
            (now(), app_id, origin, row["proof"]),
        )
    return {"verified": True}


@router.post("/api/apps/{app_id}/cloud/target")
def target(app_id: str, action: Domain, request: Request):
    enabled()
    recipe = main._load_recipe(app_id)
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        if action.url != recipe["url"]:
            if recipe.get("source_type") == "html":
                raise HTTPException(409, "Hosted HTML uses its own isolated origin")
            for origin in (https_origin(recipe["url"]), https_origin(action.url)):
                if not db.execute(
                    "SELECT 1 FROM domains WHERE app=? AND origin=? AND verified>?",
                    (app_id, origin, now() - 90 * 86400),
                ).fetchone():
                    raise HTTPException(
                        409, "Verify both website origins before changing the target"
                    )
        if (
            action.device
            and not db.execute(
                "SELECT 1 FROM installs WHERE app=? AND device=?",
                (app_id, action.device),
            ).fetchone()
        ):
            raise HTTPException(404, "Unknown test installation")
        key = "target:" + action.device if action.device else "target"
        previous = config_value(db, app_id, key, recipe["url"])
        if not action.device:
            db.execute(
                "DELETE FROM settings WHERE app=? AND key LIKE 'target:%'", (app_id,)
            )
        configure(db, app_id, key, action.url)
        main.cloud_store.log(
            db, app_id, owner, "target " + previous + " → " + action.url
        )
    return {"target": action.url}


def signed_policy(db, app, device, policy):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        PublicFormat,
        PrivateFormat,
        NoEncryption,
    )

    raw = config_value(db, app, "lease_private")
    if raw:
        key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(raw))
    else:
        key = Ed25519PrivateKey.generate()
        configure(
            db,
            app,
            "lease_private",
            base64.b64encode(
                key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
            ).decode(),
        )
    policy["installed_version"] = device["version"]
    policy["platform"] = device["platform"]
    body = json.dumps(policy, ensure_ascii=False, separators=(",", ":")).encode()
    return {
        "payload": base64.b64encode(body).decode(),
        "signature": base64.b64encode(key.sign(body)).decode(),
        "public_key": base64.b64encode(
            key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).decode(),
    }


@router.post("/api/apps/{app_id}/cloud/site-key")
def site_key(app_id: str, request: Request):
    enabled()
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        origin = https_origin(
            config_value(db, app_id, "target", main._load_recipe(app_id)["url"])
        )
        if not db.execute(
            "SELECT 1 FROM domains WHERE app=? AND origin=? AND verified>?",
            (app_id, origin, now() - 90 * 86400),
        ).fetchone():
            raise HTTPException(409, "Verify the target website first")
        key = secrets.token_urlsafe(32)
        configure(db, app_id, "site_key", digest(key))
        main.cloud_store.log(db, app_id, owner, "rotated site integration key")
        return {"key": key}


@router.post("/api/apps/{app_id}/runtime/launch")
def launch(app_id: str, request: Request):
    from server.cloud_releases import release_for
    from urllib.parse import urlencode, urlunsplit, parse_qsl

    with main.cloud_store.transaction() as db:
        device = installed(db, app_id, request)
        auth = entitlement(db, app_id, device["device"])
        if auth["required"] and not auth["active"]:
            raise HTTPException(403, "Activation required")
        update = release_for(db, app_id, device)
        if update and device["version"] < update["minimum"]:
            raise HTTPException(426, "Update required")
        target = config_value(
            db,
            app_id,
            "target:" + device["device"],
            config_value(db, app_id, "target", main._load_recipe(app_id)["url"]),
        )
        if config_value(db, app_id, "site_key"):
            origin = https_origin(target)
            if not db.execute(
                "SELECT 1 FROM domains WHERE app=? AND origin=? AND verified>?",
                (app_id, origin, now() - 90 * 86400),
            ).fetchone():
                raise HTTPException(
                    409, "Verify the target before enabling site authentication"
                )
            ticket = secrets.token_urlsafe(32)
            db.execute(
                "DELETE FROM tickets WHERE expires<=? OR (app=? AND device=?)",
                (now(), app_id, device["device"]),
            )
            db.execute(
                "INSERT INTO tickets VALUES(?,?,?,?)",
                (app_id, digest(ticket), device["device"], now() + 60),
            )
            u = urlsplit(target)
            target = urlunsplit(
                u._replace(
                    query=urlencode(
                        [(k, v) for k, v in parse_qsl(u.query) if k != "wta_ticket"]
                        + [("wta_ticket", ticket)]
                    )
                )
            )
        return {"url": target}


class Ticket(BaseModel):
    ticket: str = Field(min_length=16, max_length=100)


@router.post("/api/apps/{app_id}/runtime/verify-ticket")
def verify_ticket(app_id: str, action: Ticket, request: Request):
    with main.cloud_store.transaction() as db:
        expected = config_value(db, app_id, "site_key")
        if not expected or not secrets.compare_digest(
            digest(request.headers.get("authorization", "").removeprefix("Bearer ")),
            expected,
        ):
            raise HTTPException(403, "Site credential required")
        row = db.execute(
            "SELECT device FROM tickets WHERE app=? AND proof=? AND expires>?",
            (app_id, digest(action.ticket), now()),
        ).fetchone()
        if not row:
            raise HTTPException(403, "Invalid or used launch ticket")
        db.execute(
            "DELETE FROM tickets WHERE app=? AND proof=?",
            (app_id, digest(action.ticket)),
        )
        state = entitlement(db, app_id, row["device"])
        if state["required"] and not state["active"]:
            raise HTTPException(403, "Activation required")
        return {"device": row["device"], "authorization": state}


def details(db, app):
    def rows(sql):
        return [dict(row) for row in db.execute(sql, (app,))]

    return {
        "required": config_value(db, app, "license") == "1",
        "target": config_value(db, app, "target", main._load_recipe(app)["url"]),
        "original": main._load_recipe(app)["url"],
        "codes": rows(
            "SELECT c.id,c.kind,c.expires,c.slots,c.paused,count(g.device) AS used FROM codes c "
            "LEFT JOIN grants g ON g.app=c.app AND g.code=c.id WHERE c.app=? GROUP BY c.id ORDER BY c.rowid DESC LIMIT 500"
        ),
        "channels": rows(
            "SELECT c.*,count(DISTINCT i.device) AS installs,count(DISTINCT g.device) AS activated,"
            "count(DISTINCT CASE WHEN i.version>f.version THEN i.device END) AS upgraded FROM channels c "
            "LEFT JOIN installs i ON i.app=c.app AND i.channel=c.code LEFT JOIN first_versions f ON f.app=i.app AND f.device=i.device "
            "LEFT JOIN grants g ON g.app=i.app AND i.device=g.device WHERE c.app=? GROUP BY c.code ORDER BY c.rowid DESC"
        ),
        "regions": rows(
            "SELECT region,count(*) AS devices FROM installs WHERE app=? GROUP BY region ORDER BY devices DESC"
        ),
        "diagnostics": rows(
            "SELECT * FROM diagnostics WHERE app=? ORDER BY created DESC LIMIT 100"
        ),
        "domains": rows("SELECT origin,verified FROM domains WHERE app=?"),
        "audit": rows(
            "SELECT actor,action,happened FROM audit WHERE app=? ORDER BY id DESC LIMIT 50"
        ),
    }


def device_list(db, app, query=""):
    search = "%" + query.strip()[:80] + "%"
    return [
        dict(row)
        for row in db.execute(
            "SELECT i.device,i.platform,i.version,i.tag,i.channel,i.region,i.seen,g.code,s.device IS NOT NULL AS subscribed "
            "FROM installs i LEFT JOIN grants g ON g.app=i.app AND g.device=i.device "
            "LEFT JOIN subscriptions s ON s.app=i.app AND s.device=i.device WHERE i.app=? AND "
            "(i.device LIKE ? OR i.platform LIKE ? OR i.tag LIKE ? OR i.channel LIKE ? OR i.region LIKE ? "
            "OR CAST(i.version AS TEXT) LIKE ? OR g.code LIKE ?) ORDER BY i.seen DESC LIMIT 500",
            (app, *([search] * 7)),
        )
    ]


@router.get("/api/apps/{app_id}/cloud/devices")
def find_devices(app_id: str, request: Request, q: str = ""):
    enabled()
    with closing(main.cloud_store.connect()) as db:
        authorize(db, app_id, request)
        return {"devices": device_list(db, app_id, q)}


@router.get("/api/cloud/capabilities")
def capabilities():
    return {
        "enabled": main.os.getenv("CLOUD_MANAGEMENT") == "1"
        and not main.os.getenv("CLOUD_PILOT_APP")
    }


@router.get("/api/cloud/mine")
def managed_apps(request: Request):
    enabled()
    fp = main._device_fingerprint(request)
    profile = main.community_store.profile_by_fp(fp)
    if not profile:
        return {"apps": []}
    with closing(main.cloud_store.connect()) as db:
        ids = [
            row[0]
            for row in db.execute(
                "SELECT app FROM managers WHERE owner=?", (profile["user_num"],)
            )
        ]
    return {
        "apps": [
            {"id": app, "name": main._load_recipe(app).get("name") or app}
            for app in ids
            if (main.APPS_DIR / app / "recipe.json").is_file()
        ]
    }


@router.post("/api/apps/{app_id}/cloud/builds/{version}/{platform}/preview")
def test_link(app_id: str, version: int, platform: str, request: Request):
    from server.cloud_releases import FILES

    enabled()
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        if (
            platform not in FILES
            or not db.execute(
                "SELECT 1 FROM builds WHERE app=? AND platform=? AND version=?",
                (app_id, platform, version),
            ).fetchone()
        ):
            raise HTTPException(404, "Unknown build")
        budget(db, "preview:" + str(owner), 60)
        code = secrets.token_urlsafe(24)
        db.execute("DELETE FROM previews WHERE expires<=?", (now(),))
        db.execute(
            "INSERT INTO previews VALUES(?,?,?,?,?)",
            (app_id, digest(code), version, platform, now() + 900),
        )
        return {"url": f"/a/{app_id}/preview/{code}", "expires_in": 900}


@router.get("/a/{app_id}/preview/{code}")
def serve_preview(app_id: str, code: str):
    from server.cloud_runtime import file_path
    from fastapi.responses import FileResponse

    with closing(main.cloud_store.connect()) as db:
        row = db.execute(
            "SELECT platform,version FROM previews WHERE app=? AND proof=? AND expires>?",
            (app_id, digest(code), now()),
        ).fetchone()
    if not row:
        raise HTTPException(410, "Test download expired")
    path = file_path(app_id, row["platform"], row["version"])
    if not path.is_file():
        raise HTTPException(404, "Build unavailable")
    return FileResponse(
        path,
        filename=path.name,
        headers={
            "Cache-Control": "private, no-store",
            "Referrer-Policy": "no-referrer",
        },
    )
