import hashlib
import json
import os
import secrets
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from server import main


def cloud_enabled():
    return os.getenv("CLOUD_MANAGEMENT", "").lower() in {"1", "true"}


def enabled():
    if not cloud_enabled():
        raise HTTPException(404, "Cloud management disabled")


router = APIRouter(prefix="/api", dependencies=[Depends(enabled)])


class Recovery(BaseModel):
    user_num: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=240)


class Exchange(BaseModel):
    code: str = Field(min_length=16, max_length=128)


def owner_number(request):
    fp = main._require_fingerprint(request)
    return main.community_store.ensure_user(fp)["user_num"]


def edit_proof(app_id, request):
    recipe = main._load_recipe(app_id)
    expected = str(recipe.get("edit_token") or "")
    supplied = request.headers.get("x-edit-token", "")
    if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
        raise HTTPException(403, "App edit credential required")
    return recipe


def authorize(db, app_id, request):
    edit_proof(app_id, request)
    number = owner_number(request)
    row = db.execute("SELECT owner FROM managers WHERE app=?", (app_id,)).fetchone()
    if not row or row["owner"] != number:
        raise HTTPException(403, "App manager required")
    return number


def creation_capabilities():
    available = cloud_enabled() and not os.getenv("CLOUD_PILOT_APP", "").strip()
    origin = urlsplit(main.config.public_base_url() or "")
    site = urlsplit(main.config.site_public_base_url() or "")
    url = bool(available and origin.scheme == "https" and origin.hostname)
    html = bool(url and site.scheme == "https" and site.hostname and site.hostname != origin.hostname)
    return {"enabled": available, "create_url": url, "create_html": html}


def claim_bucket(request):
    from server.cloud_runtime import budget_bucket

    return budget_bucket("claim:" + main._client_ip(request))


def prepare_creation(request, source_type, app_id):
    if app_id:
        raise HTTPException(409, "Use the management page to enable an existing app")
    if not creation_capabilities()["create_" + source_type]:
        raise HTTPException(409, detail={"code": "cloud.createUnavailable"})
    if main._require_fingerprint(request).startswith("ip:"):
        raise HTTPException(400, "missing_device_fingerprint")
    return {"app_id": secrets.token_hex(8), "cloud_claim_bucket": claim_bucket(request)}


def add_manager(db, app_id, number, bucket):
    from server.cloud_runtime import charge_budget

    charge_budget(db, bucket, 30)
    if db.execute("SELECT count(*) FROM managers WHERE owner=?", (number,)).fetchone()[0] >= 50:
        raise HTTPException(429, "Managed app limit reached")
    db.execute("INSERT INTO managers(app,owner) VALUES(?,?)", (app_id, number))
    main.cloud_store.log(db, app_id, number, "claim")


@router.post("/apps/{app_id}/cloud/claim")
def claim(app_id: str, request: Request):
    with main._app_write_lock(app_id), main.cloud_store.transaction() as db:
        pilot = os.getenv("CLOUD_PILOT_APP", "").strip()
        if pilot and pilot != app_id:
            raise HTTPException(404, "Cloud management in pilot")
        edit_proof(app_id, request)
        number = owner_number(request)
        row = db.execute("SELECT owner FROM managers WHERE app=?", (app_id,)).fetchone()
        if row and row[0] != number:
            raise HTTPException(409, "App already managed")
        if not row:
            add_manager(db, app_id, number, claim_bucket(request))
        return {"app_id": app_id, "owner": number}


@router.post("/admin/apps/{app_id}/recovery")
def start_recovery(app_id: str, action: Recovery, request: Request):
    if not main._admin_authorized(request):
        raise HTTPException(403, "Administrator required")
    if not main.community_store.fp_by_num(action.user_num):
        raise HTTPException(404, "Unknown user")
    code = secrets.token_urlsafe(32)
    with main.cloud_store.transaction() as db:
        if not db.execute("SELECT 1 FROM managers WHERE app=?", (app_id,)).fetchone():
            raise HTTPException(404, "Unknown managed app")
        db.execute(
            "INSERT OR REPLACE INTO recoveries VALUES(?,?,?,?)",
            (
                app_id,
                action.user_num,
                hashlib.sha256(code.encode()).hexdigest(),
                int(time.time()) + 900,
            ),
        )
        main.cloud_store.log(
            db, app_id, action.user_num, "recovery approved: " + action.reason
        )
    return {"code": code, "expires_in": 900}


@router.post("/apps/{app_id}/cloud/recover")
def recover(app_id: str, action: Exchange, request: Request):
    number = owner_number(request)
    with main._app_write_lock(app_id), main.cloud_store.transaction() as db:
        row = db.execute(
            "SELECT * FROM recoveries WHERE app=? AND owner=? AND expires>?",
            (app_id, number, int(time.time())),
        ).fetchone()
        if not row or not secrets.compare_digest(
            row["proof"], hashlib.sha256(action.code.encode()).hexdigest()
        ):
            raise HTTPException(403, "Invalid recovery code")
        recipe = main._load_recipe(app_id)
        recipe["edit_token"] = secrets.token_urlsafe(32)
        path = main.APPS_DIR / app_id / "recipe.json"
        with tempfile.TemporaryDirectory(dir=path.parent) as staging:
            staged = Path(staging) / path.name
            staged.write_text(json.dumps(recipe, ensure_ascii=False))
            staged.replace(path)
        db.execute("UPDATE managers SET owner=? WHERE app=?", (number, app_id))
        db.execute("DELETE FROM recoveries WHERE app=?", (app_id,))
        fp = main._require_fingerprint(request)
        main.community_store.transfer_creator(app_id, fp)
        main.history_store.attach_app(fp, app_id)
        main.cloud_store.log(db, app_id, number, "recovered")
        return {"app_id": app_id, "edit_token": recipe["edit_token"]}


@router.delete("/apps/{app_id}/cloud")
def retire(app_id: str, request: Request):
    with main._app_write_lock(app_id), main.cloud_store.transaction() as db:
        number = authorize(db, app_id, request)
        if request.headers.get("x-confirm-retire") != app_id:
            raise HTTPException(409, "Confirm the application ID")
        if not main._purge_app_fully([app_id]):
            raise HTTPException(503, "Could not retire app")
        main.shutil.rmtree(main.APPS_DIR / "_releases" / app_id, ignore_errors=True)
        db.execute("DELETE FROM managers WHERE app=?", (app_id,))
        main.cloud_store.log(db, app_id, number, "retired")
    return {"retired": True}
