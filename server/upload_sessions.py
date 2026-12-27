import hashlib
import json
import os
import re
import secrets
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


def create(root: Path, filename: str, size: int, device: str, max_bytes: int, *,
           part_bytes: int = 0, write_token: str = "", request_key: str = "") -> str:
    """Open a session for ``size`` bytes (declared up front by the client)."""
    if not device:
        raise UploadSessionError("upload.deviceRequired", "A device identity is required", 403)
    if size <= 0 or size > max_bytes:
        raise UploadSessionError("htmlUpload.tooLarge", "Uploaded file is too large", 413)
    if part_bytes and (part_bytes < 16384 or part_bytes > CHUNK_MAX_BYTES or size > 128 * part_bytes):
        raise UploadSessionError("upload.invalid", "Invalid part size", 400)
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
            if request_key and meta.get("request_key") == request_key:
                if (filename, size, part_bytes) != (meta["filename"], meta["size"], meta["part_bytes"]):
                    raise UploadSessionError("upload.conflict", "Upload parameters changed")
                return entry.name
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
            "request_key": request_key,
            "filename": str(filename or ""),
            "size": int(size),
            "device": str(device),
            "part_bytes": part_bytes,
            "parts": {},
            "write_token": write_token if part_bytes else "",
            "next_index": 0,
            "received": 0,
        })
    except OSError as exc:
        shutil.rmtree(target, ignore_errors=True)
        raise UploadSessionError("upload.failed", "Could not stage the upload", 503) from exc
    return session_id


def start(root, filename, size, device, max_bytes, part_bytes, request_key):
    with _meta_lock:
        session_id = create(root, filename, size, device, max_bytes, part_bytes=part_bytes,
                            write_token=secrets.token_hex(24) if part_bytes else "", request_key=request_key)
        meta = _read_meta(_session_dir(root, session_id) / "meta.json")
        return session_id, meta["write_token"], meta["received"], meta["next_index"]


def _load(root: Path, session_id: str, device: str, *, write_token: str = "") -> Tuple[Path, dict]:
    target = _session_dir(root, session_id)
    meta_path = target / "meta.json"
    if not meta_path.is_file():
        raise UploadSessionError("upload.expired", "Upload session has expired", 409)
    meta = _read_meta(meta_path)
    if _is_stale(meta, time.time()):
        shutil.rmtree(target, ignore_errors=True)
        raise UploadSessionError("upload.expired", "Upload session has expired", 409)
    if write_token:
        if not secrets.compare_digest(write_token.encode(), meta.get("write_token", "").encode()):
            raise UploadSessionError("upload.expired", "Upload session has expired", 409)
    elif str(meta.get("device") or "") != str(device or ""):
        raise UploadSessionError("upload.expired", "Upload session has expired", 409)
    return target, meta


def progress(root: Path, session_id: str, device: str) -> dict:
    with _meta_lock:
        _, meta = _load(root, session_id, device)
        result = {key: meta[key] for key in ("received", "size", "next_index")}
        if meta.get("part_bytes"):
            result["parts"] = sorted(map(int, meta["parts"]))
        return result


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


def _write_part(target: Path, meta: dict, index: int, data: bytes, digest: str) -> dict:
    width = meta["part_bytes"]
    offset = index * width
    if index < 0 or len(data) != min(width, meta["size"] - offset):
        raise UploadSessionError("upload.invalid", "Invalid part index or size", 400)
    key = str(index)
    parts = meta["parts"]
    if key in parts:
        if parts[key] != digest:
            raise UploadSessionError("upload.conflict", "Part already stored with different bytes", 409)
    else:
        try:
            with (target / "data.bin").open("r+b") as handle:
                handle.seek(offset)
                handle.write(data)
            parts[key] = digest
            meta["received"] += len(data)
            while str(meta["next_index"]) in parts:
                meta["next_index"] += 1
            _write_meta(target / "meta.json", meta)
        except OSError as exc:
            raise UploadSessionError("upload.failed", "Could not stage the upload", 503) from exc
    return {"index": index, "received": meta["received"], "size": meta["size"], "next_index": meta["next_index"]}


def append_chunk(root: Path, session_id: str, device: str, index: int, data: bytes, *,
                 compressed: bool = False, write_token: str = "") -> dict:
    """Store an upload chunk or acknowledge an identical replay."""
    if not data:
        raise UploadSessionError("upload.invalid", "Empty chunk", 400)
    if len(data) > CHUNK_MAX_BYTES:
        raise UploadSessionError("upload.chunkTooLarge", "Chunk is too large", 413)
    if compressed:
        with _meta_lock:
            _, meta = _load(root, session_id, device, write_token=write_token)
        data = _decode_gzip(data, min(meta.get("part_bytes") or CHUNK_MAX_BYTES, int(meta["size"])))
        if not data:
            raise UploadSessionError("upload.invalid", "Empty chunk", 400)
    digest = hashlib.sha256(data).hexdigest()
    with _meta_lock:
        target, meta = _load(root, session_id, device, write_token=write_token)
        if meta.get("part_bytes"):
            return _write_part(target, meta, index, data, digest)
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
