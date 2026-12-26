import hashlib
import json
import re
import secrets
import time
from contextlib import closing
from pathlib import Path
from functools import lru_cache
import maxminddb

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from server import main
from server.cloud import authorize, edit_proof, enabled
from server.cloud_releases import (
    FILES,
    Platform,
    Release,
    fingerprint,
    matches,
    release_for,
)


router = APIRouter()


class CheckIn(BaseModel):
    platform: Platform
    version: int = Field(ge=1, le=2147483647)
    channel: str = Field("", max_length=64)


def identity(request):
    raw = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not re.fullmatch(r"[a-f0-9]{64}", raw):
        raise HTTPException(401, "Installation credential required")
    proof = hashlib.sha256(raw.encode()).hexdigest()
    return proof[:24], proof


def installed(db, app_id, request):
    device, proof = identity(request)
    row = db.execute(
        "SELECT * FROM installs WHERE app=? AND device=?", (app_id, device)
    ).fetchone()
    if not row or not secrets.compare_digest(row["proof"], proof):
        raise HTTPException(401, "Unknown installation")
    return row


def budget_bucket(key):
    day = int(time.time()) // 86400
    return hashlib.sha256((str(day) + key).encode()).hexdigest()


def budget(db, key, limit):
    charge_budget(db, budget_bucket(key), limit)


def charge_budget(db, bucket, limit):
    day = int(time.time()) // 86400
    count = db.execute(
        "SELECT uses FROM budgets WHERE bucket=? AND day=?", (bucket, day)
    ).fetchone()
    if count and count[0] >= limit:
        raise HTTPException(429, "Daily limit reached")
    db.execute(
        "INSERT INTO budgets VALUES(?,?,1) ON CONFLICT(bucket,day) DO UPDATE SET uses=uses+1",
        (bucket, day),
    )
    db.execute("DELETE FROM budgets WHERE day<?", (day - 1,))


@lru_cache(maxsize=1)
def country_database(path, revision):
    return maxminddb.open_database(path)


def country(request):
    path = main.os.getenv("CLOUD_COUNTRY_DB")
    if path:
        try:
            reader = country_database(path, Path(path).stat().st_mtime_ns)
            record = reader.get(main._client_ip(request)) or {}
            return (record.get("country") or {}).get("iso_code") or ""
        except (OSError, ValueError, maxminddb.InvalidDatabaseError):
            return ""
    if main.os.getenv(
        "CLOUD_TRUST_COUNTRY_HEADER"
    ) == "1" and main._request_is_from_trusted_proxy(request):
        region = request.headers.get("cf-ipcountry", "")
        return region if re.fullmatch("[A-Z]{2}", region) else ""
    return ""


def file_path(app_id, platform, version):
    return main.APPS_DIR / "_releases" / app_id / str(version) / FILES[platform]


@router.get("/api/apps/{app_id}/cloud")
def overview(app_id: str, request: Request):
    enabled()
    with closing(main.cloud_store.connect()) as db:
        if not db.execute("SELECT 1 FROM managers WHERE app=?", (app_id,)).fetchone():
            edit_proof(app_id, request)
            return {"managed": False}
        owner = authorize(db, app_id, request)
        builds = db.execute(
            "SELECT * FROM builds WHERE app=? ORDER BY version DESC,platform", (app_id,)
        )
        releases = db.execute(
            "SELECT * FROM releases WHERE app=? ORDER BY id DESC LIMIT 100", (app_id,)
        )
        total_devices = db.execute(
            "SELECT count(*) FROM installs WHERE app=?", (app_id,)
        ).fetchone()[0]
        notices = db.execute(
            "SELECT n.*,count(nullif(r.accepted,0)) AS accepted,count(nullif(r.displayed,0)) AS displayed,"
            "count(nullif(r.opened,0)) AS opened FROM notices n LEFT JOIN receipts r ON n.id=r.notice "
            "WHERE n.app=? GROUP BY n.id ORDER BY n.id DESC LIMIT 100",
            (app_id,),
        )
        from server.cloud_operations import details, device_list

        return {
            **details(db, app_id),
            "notices": list(map(dict, notices)),
            "app": app_id,
            "owner": owner,
            "builds": list(map(dict, builds)),
            "releases": list(map(dict, releases)),
            "name": main._load_recipe(app_id).get("name") or app_id,
            "total_devices": total_devices,
            "country_database": bool(main.os.getenv("CLOUD_COUNTRY_DB")),
            "devices": device_list(db, app_id),
        }


@router.post("/api/apps/{app_id}/cloud/releases")
def publish(app_id: str, policy: Release, request: Request, preview: bool = False):
    enabled()
    with main._app_write_lock(app_id), main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        if policy.minimum > policy.version or policy.audience.platform not in (
            "",
            policy.platform,
        ):
            raise HTTPException(422, "Incompatible update policy")
        build = db.execute(
            "SELECT * FROM builds WHERE app=? AND platform=? AND version=?",
            (app_id, policy.platform, policy.version),
        ).fetchone()
        path = file_path(app_id, policy.platform, policy.version)
        if not build or not path.is_file() or build["sha"] != fingerprint(path):
            raise HTTPException(409, "Verified artifact required")
        if policy.platform == "android":
            other = db.execute(
                "SELECT 1 FROM builds WHERE app=? AND platform='android' AND signature<>?",
                (app_id, build["signature"]),
            ).fetchone()
            if other or not build["signature"]:
                raise HTTPException(409, "APK signing identity differs")
        target = policy.audience.model_dump()
        devices = db.execute(
            "SELECT * FROM installs WHERE app=? AND platform=?",
            (app_id, policy.platform),
        )
        affected = [d["version"] for d in devices if matches(target, d)]
        impact = {
            "reachable": len(affected),
            "required": sum(v < policy.minimum for v in affected),
        }
        if preview:
            return impact
        budget(db, "release:" + app_id, 100)
        row = db.execute(
            "INSERT INTO releases(app,platform,version,notes,audience,minimum) VALUES(?,?,?,?,?,?)",
            (
                app_id,
                policy.platform,
                policy.version,
                policy.notes,
                json.dumps(target),
                policy.minimum,
            ),
        )
        db.execute(
            "UPDATE builds SET published=1 WHERE app=? AND platform=? AND version=?",
            (app_id, policy.platform, policy.version),
        )
        main.cloud_store.log(db, app_id, owner, "published " + str(row.lastrowid))
        from server.cloud_messages import Notice, new_notice

        notify_target = policy.audience.model_copy(
            update={
                "platform": policy.platform,
                "max_version": min(policy.audience.max_version, policy.version - 1),
            }
        )
        if policy.version > 1:
            new_notice(
                db,
                app_id,
                owner,
                Notice(
                    title=build["label"],
                    body=policy.notes[:1000],
                    mode="system",
                    audience=notify_target,
                ),
                release_id=row.lastrowid,
            )
        return {**impact, "release": row.lastrowid}


@router.delete("/api/apps/{app_id}/cloud/releases/{release}")
def withdraw(app_id: str, release: int, request: Request):
    enabled()
    with main.cloud_store.transaction() as db:
        owner = authorize(db, app_id, request)
        if not db.execute(
            "UPDATE releases SET active=0 WHERE app=? AND id=?", (app_id, release)
        ).rowcount:
            raise HTTPException(404, "Unknown release")
        db.execute(
            "UPDATE notices SET active=0 WHERE app=? AND release_id=?",
            (app_id, release),
        )
        main.cloud_store.log(db, app_id, owner, "withdrawn " + str(release))
        return {"active": False}


@router.delete("/api/apps/{app_id}/cloud/builds/{version}")
def remove_draft(app_id: str, version: int, request: Request):
    enabled()
    with main._app_write_lock(app_id), main.cloud_store.transaction() as db:
        authorize(db, app_id, request)
        if db.execute(
            "SELECT 1 FROM releases WHERE app=? AND version=? AND active=1",
            (app_id, version),
        ).fetchone():
            raise HTTPException(409, "Version is in use")
        db.execute("DELETE FROM builds WHERE app=? AND version=?", (app_id, version))
        main.shutil.rmtree(
            main.APPS_DIR / "_releases" / app_id / str(version), ignore_errors=True
        )
    return {"removed": version}


@router.get("/a/{app_id}/builds/{version}/{platform}")
def artifact(app_id: str, version: int, platform: Platform, request: Request):
    with closing(main.cloud_store.connect()) as db:
        row = db.execute(
            "SELECT published FROM builds WHERE app=? AND platform=? AND version=?",
            (app_id, platform, version),
        ).fetchone()
    path = file_path(app_id, platform, version)
    if not row or not row[0] or not path.is_file():
        raise HTTPException(404, "Build unavailable")
    invite = request.cookies.get("wta_invite")
    if invite:
        with main.cloud_store.transaction() as db:
            db.execute(
                "UPDATE channels SET downloads=downloads+1 WHERE app=? AND code=? AND active=1 AND expires>?",
                (app_id, invite, int(time.time())),
            )
    main.history_store.record_visit(app_id, "download:" + platform)
    return FileResponse(path, filename=f"{app_id}-{version}-{FILES[platform]}")


@router.get("/a/{app_id}/runtime-worker")
def runtime_worker(app_id: str):
    return FileResponse(
        main.ROOT / "js" / "runtime-worker.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/a/{app_id}/runtime")
def runtime_page(app_id: str):
    if not main.cloud_store.managed(app_id):
        raise HTTPException(410, "App unavailable")
    return FileResponse(
        Path(__file__).with_name("runtime.html"),
        headers={
            "Cache-Control": "no-cache",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'",
        },
    )


@router.post("/api/apps/{app_id}/runtime/check-in")
def check_in(app_id: str, state: CheckIn, request: Request):
    device, proof = identity(request)
    now = int(time.time())
    recipe = main._load_recipe(app_id)
    with main.cloud_store.transaction() as db:
        if not db.execute("SELECT 1 FROM managers WHERE app=?", (app_id,)).fetchone():
            raise HTTPException(410, "App unavailable")
        previous = db.execute(
            "SELECT * FROM installs WHERE app=? AND device=?", (app_id, device)
        ).fetchone()
        if not previous:
            budget(db, "install:" + main._client_ip(request), 100)
            budget(db, "install:" + app_id, 5000)
        elif previous["platform"] != state.platform or previous["proof"] != proof:
            raise HTTPException(409, "Installation does not match")
        region = country(request)
        db.execute(
            "INSERT INTO installs(app,device,proof,platform,version,channel,region,first_seen,seen) "
            "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(app,device) DO UPDATE SET version=excluded.version, "
            "seen=excluded.seen,region=excluded.region",
            (
                app_id,
                device,
                proof,
                state.platform,
                state.version,
                "",
                region,
                now,
                now,
            ),
        )
        db.execute(
            "INSERT OR IGNORE INTO first_versions VALUES(?,?,?)",
            (app_id, device, state.version),
        )
        row = installed(db, app_id, request)
        current = release_for(db, app_id, row)
        update = None
        if (
            current
            and current["version"] > state.version
            and file_path(app_id, state.platform, current["version"]).is_file()
        ):
            update = {
                "version": current["version"],
                "notes": current["notes"],
                "required": state.version < current["minimum"],
                "url": f"/a/{app_id}/builds/{current['version']}/{state.platform}",
                "id": current["id"],
            }
        if update:
            update["page"] = f"/a/{app_id}/updates/{current['id']}"
        from server.cloud_messages import inbox

        subscription = db.execute(
            "SELECT 1 FROM subscriptions WHERE app=? AND device=?", (app_id, device)
        ).fetchone()
        from server.cloud_operations import config_value, entitlement, signed_policy

        license = entitlement(db, app_id, device)
        policy = {
            "license": license,
            "site_auth": bool(config_value(db, app_id, "site_key")),
            "messages": inbox(db, row),
            "subscribed": bool(subscription),
            "device": device,
            "target": config_value(
                db,
                app_id,
                "target:" + device,
                config_value(db, app_id, "target", recipe["url"]),
            ),
            "name": recipe.get("name") or app_id,
            "update": update,
            "valid_until": license["valid_until"],
        }
        policy["lease"] = signed_policy(db, app_id, row, policy)
        return policy


@router.get("/a/{app_id}/updates/{release}")
def update_page(app_id: str, release: int):
    from html import escape
    from fastapi.responses import HTMLResponse

    with closing(main.cloud_store.connect()) as db:
        row = db.execute(
            "SELECT * FROM releases WHERE app=? AND id=? AND active=1",
            (app_id, release),
        ).fetchone()
    if not row:
        raise HTTPException(410, "Release withdrawn")
    name = escape(str(main._load_recipe(app_id).get("name") or app_id))
    platform = row["platform"]
    href = f"/a/{app_id}/builds/{row['version']}/{platform}"
    return HTMLResponse(
        f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{name}</title><script src="/js/theme.js?v=20261226-mochi"></script>
    <link rel="stylesheet" href="/css/style.css?v=20261201-workspace"><link rel="stylesheet" href="/css/cloud.css?v=20261201-console">
    <link rel="stylesheet" href="/css/theme.css?v=20261226-mochi"></head><body><main class="cloud-runtime"><section class="cloud-card">
    <h1>{name}</h1><strong>{escape(platform)} · v{row["version"]}</strong><p>{escape(row["notes"])}</p>
    <a class="btn-primary" href="{href}">Download · 下载</a><a class="btn-secondary" href="/a/{app_id}">All platforms · 所有平台</a>
    </section></main></body></html>''',
        headers={"Cache-Control": "no-store"},
    )
