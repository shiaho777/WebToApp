import asyncio
import ipaddress
import socket
from typing import Optional
from urllib.parse import urljoin, urlparse, urlunparse

import httpx

from server import config


class UnsafeOutboundTarget(ValueError):
    pass


def _normalized_http_url(url: str) -> str:
    value = str(url or "").strip()
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or not parsed.hostname:
        raise UnsafeOutboundTarget("URL must be an absolute http(s) URL")
    if parsed.username or parsed.password:
        raise UnsafeOutboundTarget("URL credentials are not allowed")
    return value


def _port_for(parsed) -> int:
    if parsed.port:
        return int(parsed.port)
    return 443 if parsed.scheme == "https" else 80


def _is_forbidden_ip(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _resolve_public_ips(parsed) -> list:
    """Resolve the host and return its addresses, rejecting non-public ones."""
    infos = socket.getaddrinfo(parsed.hostname, _port_for(parsed), type=socket.SOCK_STREAM)
    ips = []
    for info in infos:
        address = info[4][0]
        if _is_forbidden_ip(address):
            raise UnsafeOutboundTarget("URL resolves to a non-public address")
        if address not in ips:
            ips.append(address)
    if not ips:
        raise UnsafeOutboundTarget("URL does not resolve to a public address")
    return ips


def validate_public_http_url(url: str) -> str:
    normalized = _normalized_http_url(url)
    _resolve_public_ips(urlparse(normalized))
    return normalized


def _pinned_request(url: str, ip: str):
    """Connection target for `url` pinned to a pre-validated `ip`.

    Validation resolves the hostname; connecting to the *same* address (with
    the logical Host header and TLS SNI preserved) closes the DNS-rebinding
    window between "resolve & check" and "connect".
    """
    parsed = urlparse(url)
    host_fmt = f"[{ip}]" if ":" in ip else ip
    netloc = f"{host_fmt}:{parsed.port}" if parsed.port else host_fmt
    pinned_url = urlunparse(parsed._replace(netloc=netloc))
    host_header = parsed.hostname or ""
    if parsed.port:
        host_header = f"{host_header}:{parsed.port}"
    extensions = {"sni_hostname": parsed.hostname} if parsed.scheme == "https" else None
    return pinned_url, {"Host": host_header}, extensions


def pinned_targets(url: str) -> list:
    """Validated ``(pinned_url, headers, extensions)`` connect targets for `url`
    — iterate until one connects. Each target is a pre-checked public IP."""
    normalized = _normalized_http_url(url)
    ips = _resolve_public_ips(urlparse(normalized))
    return [_pinned_request(normalized, ip) for ip in ips[:3]]


async def apinned_targets(url: str) -> list:
    return await asyncio.to_thread(pinned_targets, url)


async def avalidate_public_http_url(url: str) -> str:
    return await asyncio.to_thread(validate_public_http_url, url)


def redirect_target(current_url: str, location: str) -> str:
    if not str(location or "").strip():
        raise UnsafeOutboundTarget("Redirect response is missing a location")
    return validate_public_http_url(urljoin(current_url, location))


def read_limited_response(resp, max_bytes: int) -> bytes:
    length = resp.headers.get("content-length")
    if length:
        try:
            parsed_length = int(length)
        except ValueError:
            parsed_length = None
        if parsed_length is not None and parsed_length > max_bytes:
            raise ValueError("Response too large")
    chunks = []
    total = 0
    for chunk in resp.iter_bytes():
        total += len(chunk)
        if total > max_bytes:
            raise ValueError("Response too large")
        chunks.append(chunk)
    return b"".join(chunks)


HTML_BODY_SECONDS = 1.0
HTML_HEAD_GRACE_SECONDS = 0.12


async def aread_page_response(resp, max_bytes: int, *, allow_partial: bool = True) -> tuple[bytes, bool]:
    media_type = resp.headers.get("content-type", "").partition(";")[0].strip().lower()
    allow_partial = allow_partial and media_type in {"", "text/html", "application/xhtml+xml"}
    try:
        oversized = int(resp.headers.get("content-length", "")) > max_bytes
    except ValueError:
        oversized = False
    if oversized and not allow_partial:
        raise ValueError("Response too large")
    body = bytearray()
    stream = resp.aiter_bytes()
    loop = asyncio.get_running_loop()
    deadline = None
    head_complete = False
    while True:
        try:
            if deadline is None:
                chunk = await anext(stream)
            else:
                remaining_time = deadline - loop.time()
                if remaining_time <= 0:
                    return bytes(body), True
                chunk = await asyncio.wait_for(anext(stream), remaining_time)
        except StopAsyncIteration:
            return bytes(body), oversized
        except asyncio.TimeoutError:
            if deadline is None:
                raise
            return bytes(body), True
        if allow_partial and chunk and deadline is None:
            deadline = loop.time() + HTML_BODY_SECONDS
        remaining = max_bytes - len(body)
        if len(chunk) > remaining:
            if not allow_partial:
                raise ValueError("Response too large")
            body.extend(memoryview(chunk)[:remaining])
            return bytes(body), True
        start = max(0, len(body) - 6)
        body.extend(chunk)
        if allow_partial and not head_complete:
            suffix = body[start:].lower()
            head_complete = b"</head>" in suffix or b"<body" in suffix
        if oversized and (len(body) == max_bytes or head_complete):
            return bytes(body), True
        if head_complete and len(body) >= 65536:
            deadline = min(deadline, loop.time() + HTML_HEAD_GRACE_SECONDS)


async def aread_limited_response(resp, max_bytes: int) -> bytes:
    body, _ = await aread_page_response(resp, max_bytes, allow_partial=False)
    return body


def fetch_public_url_bytes(
    url: str,
    *,
    timeout: float,
    headers: Optional[dict] = None,
    max_bytes: Optional[int] = None,
    max_redirects: Optional[int] = None,
) -> bytes:
    current_url = validate_public_http_url(url)
    byte_limit = int(max_bytes or config.outbound_response_max_bytes())
    redirect_limit = int(max_redirects or config.outbound_redirect_limit())
    client = httpx.Client(
        follow_redirects=False,
        timeout=httpx.Timeout(timeout, connect=min(float(timeout), 10.0)),
        headers=headers or None,
        trust_env=False,
    )
    try:
        for _ in range(redirect_limit + 1):
            targets = pinned_targets(current_url)
            ctx = None
            resp = None
            last_err = None
            for pinned_url, req_headers, ext in targets:
                try:
                    ctx = client.stream("GET", pinned_url, headers=req_headers, extensions=ext)
                    resp = ctx.__enter__()
                    break
                except httpx.TransportError as exc:
                    last_err = exc
                    ctx = None
            if resp is None:
                raise last_err or httpx.TransportError(f"All resolved addresses failed for {current_url}")
            try:
                if resp.status_code in {301, 302, 303, 307, 308}:
                    current_url = redirect_target(current_url, resp.headers.get("location", ""))
                    continue
                resp.raise_for_status()
                return read_limited_response(resp, byte_limit)
            finally:
                ctx.__exit__(None, None, None)
        raise httpx.TooManyRedirects(f"Exceeded redirect limit for {url}")
    finally:
        client.close()
