import hashlib
import json
import os
import re
import shutil
import subprocess
from contextlib import nullcontext
from typing import Literal

from pydantic import BaseModel, Field

from server.engine.apk_builder import ApkBuilder
from server import config


Platform = Literal["android", "windows", "linux"]
FILES = {"android": "android.apk", "windows": "windows.zip", "linux": "linux.tar.gz"}


class Audience(BaseModel):
    platform: Literal["", "android", "windows", "linux"] = ""
    channel: str = Field("", max_length=64)
    tag: str = Field("", max_length=40)
    device: str = Field("", max_length=32)
    max_version: int = Field(2147483647, ge=1, le=2147483647)
    percent: int = Field(100, ge=1, le=100)


def matches(target, device):
    return (
        all(
            not target.get(k) or target[k] == device[k]
            for k in ("platform", "channel", "tag", "device")
        )
        and device["version"] <= target.get("max_version", 2147483647)
        and int(device["device"][:8], 16) % 100 < target.get("percent", 100)
    )


class Release(BaseModel):
    platform: Platform
    version: int = Field(ge=1, le=2147483647)
    notes: str = Field(min_length=1, max_length=2000)
    minimum: int = Field(0, ge=0)
    audience: Audience = Field(default_factory=Audience)


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(262144), b""):
            digest.update(block)
    return digest.hexdigest()


def apk_certificate(path):
    signer = ApkBuilder()._find_tool("apksigner")
    if not signer:
        raise ValueError("Android signature verifier unavailable")
    result = subprocess.run(
        [signer, "verify", "--print-certs", str(path)],
        capture_output=True,
        check=True,
        text=True,
        timeout=45,
    )
    certs = re.findall(
        r"^(?:Signer #\d+|V\d+(?:\.\d+)? Signer:) certificate SHA-256 digest: ([a-fA-F0-9]{64})$",
        result.stdout,
        re.MULTILINE,
    )
    if not certs:
        raise ValueError("APK signature unavailable")
    return ",".join(sorted(set(cert.lower() for cert in certs)))


def snapshot(store, root, app_id, directory, recipe, baseline=False, *, transaction=None):
    version = int(recipe.get("android_version_code") or 1)
    artifacts = root / "_releases" / app_id / str(version)
    artifacts.mkdir(parents=True, exist_ok=True)
    with (store.transaction() if transaction is None else nullcontext(transaction)) as db:
        if (
            db.execute(
                "SELECT count(DISTINCT version) FROM builds WHERE app=?", (app_id,)
            ).fetchone()[0]
            >= 20
        ):
            raise ValueError("Archive full. Remove an unused draft before building.")
        limit = config.generated_disk_budget_mb() * 1024 * 1024
        size = sum(
            (directory / "downloads" / name).stat().st_size
            for name in FILES.values()
            if (directory / "downloads" / name).is_file()
        )
        if (
            limit
            and db.execute("SELECT COALESCE(sum(bytes),0) FROM builds").fetchone()[0]
            + size
            > limit
        ):
            raise ValueError("Managed artifact storage budget reached")
        for platform, name in FILES.items():
            source = directory / "downloads" / name
            if not source.is_file():
                continue
            if db.execute(
                "SELECT 1 FROM builds WHERE app=? AND platform=? AND version=?",
                (app_id, platform, version),
            ).fetchone():
                continue
            dest = artifacts / name
            temp = artifacts / (name + ".partial")
            temp.unlink(missing_ok=True)
            try:
                os.link(source, temp)
            except OSError:
                shutil.copyfile(source, temp)
            digest = fingerprint(temp)
            signature = apk_certificate(temp) if platform == "android" else ""
            temp.replace(dest)
            db.execute(
                "INSERT INTO builds VALUES(?,?,?,?,?,?,?,?)",
                (
                    app_id,
                    platform,
                    version,
                    recipe.get("android_version_name") or str(version),
                    digest,
                    signature,
                    dest.stat().st_size,
                    int(baseline),
                ),
            )
            if baseline:
                db.execute(
                    "INSERT INTO releases(app,platform,version,notes,audience,minimum) VALUES(?,?,?,?,?,0)",
                    (
                        app_id,
                        platform,
                        version,
                        "",
                        "{}",
                    ),
                )


def release_for(db, app_id, device):
    rows = db.execute(
        "SELECT * FROM releases WHERE app=? AND platform=? AND active=1 ORDER BY id DESC",
        (app_id, device["platform"]),
    )
    return next(
        (dict(r) for r in rows if matches(json.loads(r["audience"]), device)), None
    )


def public_release(db, app_id, platform):
    for row in db.execute(
        "SELECT * FROM releases WHERE app=? AND platform=? AND active=1 ORDER BY id DESC",
        (app_id, platform),
    ):
        target = Audience(**json.loads(row["audience"]))
        if (
            (not target.platform or target.platform == platform)
            and not any((target.device, target.tag, target.channel))
            and target.percent == 100
            and target.max_version == 2147483647
        ):
            return row
    return None
