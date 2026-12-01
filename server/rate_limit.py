import asyncio
import time
from typing import Dict


class IPRateLimiter:
    """In-memory sliding-window rate limiter, keyed by client IP.

    Cheap enough for a single-process FastAPI deploy. Buckets idle past
    `idle_ttl` are evicted on the fly so memory stays bounded even if the
    proxy is hammered by a botnet rotating IPs.
    """

    def __init__(self, max_requests: int, window_seconds: int, idle_ttl: int = 300):
        self.max_requests = int(max_requests or 0)
        self.window_seconds = int(window_seconds or 60)
        self.idle_ttl = int(idle_ttl or 300)
        self._buckets: Dict[str, list] = {}
        self._lock = asyncio.Lock()
        self._last_sweep = 0.0

    async def allow(self, key: str) -> bool:
        if self.max_requests <= 0:
            return True
        now = time.time()
        cutoff = now - self.window_seconds
        async with self._lock:
            self._sweep_locked(now)
            timestamps = [t for t in self._buckets.get(key, []) if t > cutoff]
            if len(timestamps) >= self.max_requests:
                self._buckets[key] = timestamps
                return False
            timestamps.append(now)
            self._buckets[key] = timestamps
            return True

    def _sweep_locked(self, now: float) -> None:
        if now - self._last_sweep < 30:
            return
        self._last_sweep = now
        idle_cutoff = now - self.idle_ttl
        expired = [key for key, ts in self._buckets.items() if not ts or ts[-1] < idle_cutoff]
        for key in expired:
            self._buckets.pop(key, None)
