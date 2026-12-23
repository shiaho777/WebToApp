import io
import threading
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, Response
from PIL import Image

from server.engine.cache import TTLCache


_cache = TTLCache(max_size=2048, ttl_seconds=86400, max_bytes=16 * 1024 * 1024)
_locks = [threading.Lock() for _ in range(4)]


def thumbnail_response(path: Path, request: Request) -> Response:
    try:
        stat = path.stat()
    except OSError:
        raise HTTPException(404)
    version = f"{stat.st_mtime_ns:x}-{stat.st_size:x}"
    key = f"{path}:{version}"
    with _locks[hash(path) % len(_locks)]:
        data = _cache.get(key)
        if data is None:
            try:
                with Image.open(path) as image:
                    image.thumbnail((128, 128), Image.Resampling.LANCZOS)
                    output = io.BytesIO()
                    image.save(output, "WEBP", quality=82, method=3)
                    data = output.getvalue()
            except (OSError, ValueError, KeyError, Image.DecompressionBombError):
                return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-cache"})
            _cache.set(key, data)
    versioned = bool(request.query_params.get("v"))
    headers = {"Cache-Control": "public, max-age=2592000, immutable" if versioned else "public, max-age=300"}
    if len(data) >= stat.st_size:
        return FileResponse(path, media_type="image/png", headers=headers)
    headers["ETag"] = f'"webp-{version}"'
    if request.headers.get("if-none-match") == headers["ETag"]:
        return Response(status_code=304, headers=headers)
    return Response(data, media_type="image/webp", headers=headers)
