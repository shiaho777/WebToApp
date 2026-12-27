import asyncio
import hashlib
import json
import re
import secrets

from fastapi import HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse

from server.engine.cache import TTLCache


_icons = TTLCache(max_size=256, ttl_seconds=900, max_bytes=16 * 1024 * 1024)
_locks = tuple(asyncio.Lock() for _ in range(64))
_downloads = TTLCache(max_size=4096, ttl_seconds=30)


def preview(data):
    icon = data.get("faviconDataUrl")
    if not icon:
        return data
    token = secrets.token_urlsafe(24)
    _icons.set(token, icon)
    return {**data, "iconRef": token}


def submission_scope(request, identity):
    key = request.headers.get("Idempotency-Key", "")
    if re.fullmatch(r"[a-zA-Z0-9_-]{16,80}", key):
        return hashlib.sha256(json.dumps([identity, key]).encode()).hexdigest()
    return None


async def submit_once(store, request, identity, fields, accept):
    scope = submission_scope(request, identity)
    if not scope:
        return await accept()
    inputs = {k: v for k, v in fields.items() if k not in ("pow_solution", "pow_challenge")}
    encoded = json.dumps([request.url.path, inputs], sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(encoded.encode()).hexdigest()
    owner = secrets.token_hex(16)
    async with _locks[hash(scope) % len(_locks)]:
        status, response = await asyncio.to_thread(store.reserve, scope, digest, owner)
        if status == "accepted":
            return JSONResponse(response, status_code=202, headers={"X-WTA-Replayed": "1"})
        if status != "new":
            raise HTTPException(409, detail={"code": "submission." + status})
        request.state.receipt = (scope, owner)
        operation = asyncio.create_task(accept())
        try:
            return await asyncio.shield(operation)
        except asyncio.CancelledError:
            await operation
            raise
        finally:
            await asyncio.to_thread(store.release, scope, owner)


def resolve_icon(options):
    token = options.pop("analysis-icon-ref", None)
    if token is not None and not options.get("custom-icon-data-url"):
        icon = _icons.get(token) if isinstance(token, str) else None
        if not icon:
            raise HTTPException(409, detail={"code": "icon.expired"})
        options["custom-icon-data-url"] = icon
        return "reference"
    return "inline" if options.get("custom-icon-data-url") else "none"


def first_download(request, identity, app_id, platform, version):
    if request.method != "GET":
        return False
    key = (identity, hash(request.headers.get("user-agent", "")), app_id, platform, version)
    if _downloads.get(key):
        return False
    _downloads.set(key, True)
    return True


def _read_part(path, start, length):
    with path.open("rb") as stream:
        stream.seek(start)
        while length:
            chunk = stream.read(min(length, 65536))
            if not chunk:
                break
            length -= len(chunk)
            yield chunk


def package_response(request, path, media_type, name):
    stat = path.stat()
    size = stat.st_size
    etag = f'"{stat.st_ino:x}-{stat.st_mtime_ns:x}-{size:x}"'
    headers = {"ETag": etag, "Cache-Control": "private, no-cache", "Accept-Ranges": "bytes"}
    response = FileResponse(path, stat_result=stat, media_type=media_type, filename=name, headers=headers)
    modified = response.headers["last-modified"]
    validators = request.headers.get("if-none-match")
    if validators is not None:
        fresh = any(tag.strip().removeprefix("W/") in ("*", etag) for tag in validators.split(","))
    else:
        fresh = request.headers.get("if-modified-since") == modified
    if fresh:
        return Response(status_code=304, headers=headers)
    if request.method == "HEAD" or request.headers.get("if-range", etag) not in (etag, modified):
        return response
    match = re.fullmatch(r"bytes=([0-9]{0,19})-([0-9]{0,19})", request.headers.get("range", ""), re.I)
    if not match or not any(match.groups()):
        return response
    left, right = match.groups()
    start = int(left) if left else max(0, size - int(right))
    end = min(size - 1, int(right)) if left and right else size - 1
    if start > end:
        return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
    length = end - start + 1
    response.headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    response.headers["Content-Length"] = str(length)
    return StreamingResponse(_read_part(path, start, length), status_code=206, headers=dict(response.headers))
