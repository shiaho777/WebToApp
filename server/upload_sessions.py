"""Server-side staging for chunked HTML uploads (#341).

Slow links (mainland China to a Cloudflare edge measured at 8-40 KB/s) blow
through the proxy's 100-second request timeout when a 50 MB file goes up in
one POST, and the same file used to be sent twice (analyze, then build).
Smaller chunks reduce the time spent on each request, and one session feeds both
steps.

Layout: ``<root>/<session_id>/meta.json`` plus ``data.bin`` appended in
order. Sessions are bound to a device identity and expire after an hour;
``purge_stale`` runs on every create so crashed clients leave nothing for
long.
"""

import hashlib
import json
import os
import re
import shutil
import threading
import time
import uuid
import zlib
from pathlib import Path
from typing import Optional, Tuple

UPLOAD_TTL_SECONDS = 3600
MAX_ACTIVE_SESSIONS = 32
MAX_SESSIONS_PER_DEVICE = 2
CHUNK_MAX_BYTES = 4 * 1024 * 1024

_SESSION_RE = re.compile(r"[a-f0-9]{32}")
_meta_lock = threading.Lock()


class UploadSessionError(Exception):
    """A chunked-upload request that cannot be served (HTTP error detail)."""

    def __init__(self, code: str, message: str, status: int = 409):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _session_dir(root: Path, session_id: str) -> Path:
    if not _SESSION_RE.fullmatch(str(session_id or "")):
        raise UploadSessionError("upload.invalid", "Unknown upload session", 404)
    return Path(root) / session_id


def _read_meta(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise UploadSessionError("upload.expired", "Upload session has expired", 409) from exc


def _write_meta(path: Path, meta: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(meta))
    os.replace(tmp, path)


def _is_stale(meta: dict, now: float) -> bool:
    try:
        return now - float(meta.get("created_at") or 0) > UPLOAD_TTL_SECONDS
    except (TypeError, ValueError):
        return True


def purge_stale(root: Path, now: Optional[float] = None) -> int:
    root = Path(root)
    if not root.is_dir():
        return 0
    now = time.time() if now is None else now
    removed = 0
    for entry in root.iterdir():
        if not entry.is_dir() or not _SESSION_RE.fullmatch(entry.name):
            continue
        try:
            meta = json.loads((entry / "meta.json").read_text())
        except (OSError, ValueError):
            meta = {}
        if _is_stale(meta, now):
            shutil.rmtree(entry, ignore_errors=True)
            removed += 1
    return removed


def create(root: Path, filename: str, size: int, device: str, max_bytes: int) -> str:
    """Open a session for ``size`` bytes (declared up front by the client)."""
    if not device:
        raise UploadSessionError("upload.deviceRequired", "A device identity is required", 403)
    if size <= 0 or size > max_bytes:
        raise UploadSessionError("htmlUpload.tooLarge", "Uploaded file is too large", 413)
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    purge_stale(root)
    mine = others = 0
    for entry in root.iterdir():
        if not entry.is_dir() or not _SESSION_RE.fullmatch(entry.name):
            continue
        try:
            meta = json.loads((entry / "meta.json").read_text())
        except (OSError, ValueError):
            continue
        others += 1
        if meta.get("device") == device:
            mine += 1
    if others >= MAX_ACTIVE_SESSIONS:
        raise UploadSessionError("upload.busy", "Too many uploads in progress", 429)
    if mine >= MAX_SESSIONS_PER_DEVICE:
        raise UploadSessionError("upload.busy", "Too many uploads in progress", 429)
    session_id = uuid.uuid4().hex
    target = root / session_id
    try:
        target.mkdir()
        (target / "data.bin").write_bytes(b"")
        _write_meta(target / "meta.json", {
            "created_at": time.time(),
            "filename": str(filename or ""),
            "size": int(size),
            "device": str(device),
            "next_index": 0,
            "received": 0,
        })
    except OSError as exc:
        shutil.rmtree(target, ignore_errors=True)
        raise UploadSessionError("upload.failed", "Could not stage the upload", 503) from exc
    return session_id


def _load(root: Path, session_id: str, device: str) -> Tuple[Path, dict]:
    target = _session_dir(root, session_id)
    meta_path = target / "meta.json"
    if not meta_path.is_file():
        raise UploadSessionError("upload.expired", "Upload session has expired", 409)
    meta = _read_meta(meta_path)
    if _is_stale(meta, time.time()):
        shutil.rmtree(target, ignore_errors=True)
        raise UploadSessionError("upload.expired", "Upload session has expired", 409)
    if str(meta.get("device") or "") != str(device or ""):
        # Never confirm another device's session exists.
        raise UploadSessionError("upload.expired", "Upload session has expired", 409)
    return target, meta


def progress(root: Path, session_id: str, device: str) -> dict:
    with _meta_lock:
        _, meta = _load(root, session_id, device)
        return {key: meta[key] for key in ("received", "size", "next_index")}


def _decode_gzip(data: bytes, limit: int) -> bytes:
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        decoded = decoder.decompress(data, limit + 1)
    except zlib.error as exc:
        raise UploadSessionError("upload.invalid", "Invalid gzip chunk", 400) from exc
    if len(decoded) > limit:
        raise UploadSessionError("upload.chunkTooLarge", "Chunk is too large", 413)
    if not decoder.eof or decoder.unused_data:
        raise UploadSessionError("upload.invalid", "Expected one complete gzip chunk", 400)
    return decoded


def append_chunk(root: Path, session_id: str, device: str, index: int, data: bytes, *, compressed: bool = False) -> dict:
    """Append in order or acknowledge a replay of the most recent chunk."""
    if not data:
        raise UploadSessionError("upload.invalid", "Empty chunk", 400)
    if len(data) > CHUNK_MAX_BYTES:
        raise UploadSessionError("upload.chunkTooLarge", "Chunk is too large", 413)
    if compressed:
        with _meta_lock:
            _, meta = _load(root, session_id, device)
        data = _decode_gzip(data, min(CHUNK_MAX_BYTES, int(meta["size"])))
        if not data:
            raise UploadSessionError("upload.invalid", "Empty chunk", 400)
    digest = hashlib.sha256(data).hexdigest()
    with _meta_lock:
        target, meta = _load(root, session_id, device)
        next_index = int(meta.get("next_index") or 0)
        received = int(meta.get("received") or 0)
        if index == next_index - 1 and meta.get("last_digest") == digest:
            return {"received": received, "size": meta["size"], "next_index": next_index}
        if index != next_index:
            raise UploadSessionError("upload.outOfOrder", "Chunks must be sent in order", 409)
        if received + len(data) > int(meta.get("size") or 0):
            raise UploadSessionError("upload.overrun", "Upload exceeds the declared size", 413)
        try:
            with open(target / "data.bin", "r+b") as handle:
                handle.seek(received)
                handle.write(data)
                handle.truncate()
            meta["received"] = received + len(data)
            meta["next_index"] = index + 1
            meta["last_digest"] = digest
            _write_meta(target / "meta.json", meta)
        except OSError as exc:
            raise UploadSessionError("upload.failed", "Could not stage the upload", 503) from exc
        return {"received": meta["received"], "size": meta["size"], "next_index": meta["next_index"]}


def discard(root: Path, session_id: str, device: str) -> None:
    with _meta_lock:
        target, _ = _load(root, session_id, device)
        shutil.rmtree(target, ignore_errors=True)


def read_bytes(root: Path, session_id: str, device: str, max_bytes: int) -> Tuple[bytes, str]:
    """Return the fully received upload; raises while it is incomplete."""
    target, meta = _load(root, session_id, device)
    size = int(meta.get("size") or 0)
    received = int(meta.get("received") or 0)
    if size <= 0 or size > max_bytes:
        raise UploadSessionError("htmlUpload.tooLarge", "Uploaded file is too large", 413)
    if received != size:
        raise UploadSessionError("upload.incomplete", "Upload is not complete yet", 409)
    try:
        data = (target / "data.bin").read_bytes()
    except OSError as exc:
        raise UploadSessionError("upload.expired", "Upload session has expired", 409) from exc
    if len(data) != size:
        raise UploadSessionError("upload.incomplete", "Upload is not complete yet", 409)
    return data, str(meta.get("filename") or "")


def consume(root: Path, session_id: str) -> None:
    shutil.rmtree(_session_dir(root, session_id), ignore_errors=True)
