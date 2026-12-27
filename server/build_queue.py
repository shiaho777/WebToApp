import asyncio
import hashlib
import time
import uuid
from copy import deepcopy
from typing import Callable, Dict, List, Optional

from server.logging_util import log_event
from server.task_store import TaskStore


DISTILL_TASK_TTL_SECONDS = 6 * 60 * 60
DISTILL_TASK_MAX_FINISHED = 256


class QueueFullError(RuntimeError):
    """Raised when the build queue is saturated (global or per-device cap)."""

    def __init__(self, scope: str):
        self.scope = scope
        super().__init__(f"build queue full ({scope})")


DISTILL_QUEUE_MAX_PENDING = 64
DISTILL_MAX_PENDING_PER_DEVICE = 2
DISTILL_PRUNE_INTERVAL_SECONDS = 60


def _utc_now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def distill_app_id(payload: dict) -> str:
    return payload.get("app_id") or hashlib.md5(
        f"{payload['url']}:{payload.get('name', '')}".encode()
    ).hexdigest()[:8]


class DistillTaskQueue:
    def __init__(self, run_job: Callable[[dict, "DistillTaskQueue", asyncio.AbstractEventLoop], dict],
                 worker_count: int = 1, store: Optional[TaskStore] = None,
                 max_pending: int = DISTILL_QUEUE_MAX_PENDING,
                 max_pending_per_device: int = DISTILL_MAX_PENDING_PER_DEVICE):
        self.run_job = run_job
        self.worker_count = max(1, int(worker_count or 1))
        self.max_pending = max(1, int(max_pending))
        self.max_pending_per_device = max(1, int(max_pending_per_device))
        self._queue = asyncio.Queue()
        self._tasks: Dict[str, dict] = {}
        self._lock = asyncio.Lock()
        self._workers = []
        self._store = store
        self._last_prune = 0.0
        self.completed_total = 0
        self.failed_total = 0

    async def _persist(self, task: dict) -> None:
        if not self._store:
            return
        try:
            await asyncio.to_thread(self._store.upsert, task)
        except Exception as exc:
            log_event("task_persist_failed", task_id=task.get("task_id"), error=str(exc))

    async def start(self) -> None:
        if self._workers:
            return
        if self._store:
            for task in await asyncio.to_thread(self._store.list_resumable):
                task = deepcopy(task)
                task["status"] = "pending"
                task["stage"] = "queued"
                task["updated_at"] = _utc_now_iso()
                self._tasks[task["task_id"]] = task
                await self._persist(task)
                await self._queue.put(task["task_id"])
                log_event("task_resumed", task_id=task["task_id"], app_id=task.get("app_id"))
        self._workers = [
            asyncio.create_task(self._worker_loop(index), name=f"distill-worker-{index}")
            for index in range(self.worker_count)
        ]

    async def stop(self) -> None:
        if not self._workers:
            return
        for _ in self._workers:
            await self._queue.put(None)
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers = []

    async def submit(self, payload: dict, guard=None) -> dict:
        now = _utc_now_iso()
        receipt = payload.pop("_receipt", None)
        task_id = uuid.uuid4().hex
        app_id = distill_app_id(payload)
        task = {
            "task_id": task_id,
            "app_id": app_id,
            "status": "pending",
            "stage": "queued",
            "stage_detail": {},
            "created_at": now,
            "updated_at": now,
            "payload": deepcopy(payload),
            "result": None,
            "error": None,
            "finished_at": None,
        }
        async with self._lock:
            self._prune_locked()
            if guard is not None:
                guard(payload)
            pending = [t for t in self._tasks.values() if t.get("status") == "pending"]
            if len(pending) >= self.max_pending:
                raise QueueFullError("global")
            identity = str(payload.get("device_fingerprint") or "")
            if identity:
                device_pending = sum(
                    1 for t in pending
                    if str((t.get("payload") or {}).get("device_fingerprint") or "") == identity
                )
                if device_pending >= self.max_pending_per_device:
                    raise QueueFullError("device")
            response = {"task_id": task_id, "app_id": app_id, "status": "pending"}
            if receipt and self._store:
                await asyncio.to_thread(self._store.admit, task, receipt, response)
            else:
                await self._persist(task)
            task["queued_at"] = time.monotonic()
            self._tasks[task_id] = task
            self._queue.put_nowait(task_id)
        return response

    def active_payloads(self) -> List[dict]:
        """Payloads of tasks still queued or running.

        Quota checks count them alongside the device history so multiple
        submissions racing before their build finishes cannot overshoot a
        cap (#337)."""
        return [
            deepcopy(task.get("payload") or {})
            for task in list(self._tasks.values())
            if task.get("status") in ("pending", "running")
        ]

    async def get(self, task_id: str) -> Optional[dict]:
        async with self._lock:
            now = time.time()
            if now - self._last_prune >= DISTILL_PRUNE_INTERVAL_SECONDS:
                self._prune_locked(now=now)
            task = self._tasks.get(task_id)
            if task:
                return deepcopy(task)
        if self._store:
            stored = await asyncio.to_thread(self._store.get, task_id)
            if stored:
                return stored
        return None

    async def set_progress(self, task_id: str, stage: str, detail: Optional[dict] = None) -> None:
        async with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.get("status") not in {"pending", "running"}:
                return
            task["status"] = "running"
            task["stage"] = stage
            task["stage_detail"] = detail or {}
            task["updated_at"] = _utc_now_iso()
            if stage.startswith("platform_") and stage != "platform_error":
                return
            await self._persist(task)

    async def _worker_loop(self, _index: int) -> None:
        while True:
            task_id = await self._queue.get()
            try:
                if task_id is None:
                    return
                payload = None
                async with self._lock:
                    task = self._tasks.get(task_id)
                    if not task:
                        continue
                    started = time.monotonic()
                    queued_at = task.pop("queued_at", None)
                    log_event("distill_started", task_id=task_id, resumed=queued_at is None,
                              queue_ms=int((started - queued_at) * 1000) if queued_at is not None else None)
                    task["status"] = "running"
                    task["stage"] = "starting"
                    task["updated_at"] = _utc_now_iso()
                    await self._persist(task)
                    payload = deepcopy(task["payload"])
                payload = dict(payload or {})
                payload["_task_id"] = task_id
                loop = asyncio.get_running_loop()
                try:
                    result = await asyncio.to_thread(self.run_job, payload, self, loop)
                except Exception as exc:
                    log_event("distill_failed", task_id=task_id, error=str(exc),
                              duration_ms=int((time.monotonic() - started) * 1000))
                    async with self._lock:
                        task = self._tasks.get(task_id)
                        if task:
                            task["status"] = "error"
                            task["stage"] = "error"
                            task["error"] = str(exc)
                            task["updated_at"] = _utc_now_iso()
                            task["finished_at"] = time.time()
                            self.failed_total += 1
                            await self._persist(task)
                else:
                    async with self._lock:
                        task = self._tasks.get(task_id)
                        if task:
                            task["status"] = "done"
                            task["stage"] = "done"
                            task["result"] = result
                            task["updated_at"] = _utc_now_iso()
                            task["finished_at"] = time.time()
                            self.completed_total += 1
                            await self._persist(task)
                    log_event("distill_done", task_id=task_id, app_id=(result or {}).get("app_id"))
            finally:
                self._queue.task_done()

    def _prune_locked(self, now: Optional[float] = None) -> None:
        now = time.time() if now is None else now
        self._last_prune = now
        expired = []
        finished = []
        for task_id, task in self._tasks.items():
            finished_at = task.get("finished_at")
            if finished_at:
                finished.append((finished_at, task_id))
                if now - float(finished_at) > DISTILL_TASK_TTL_SECONDS:
                    expired.append(task_id)
        if len(finished) > DISTILL_TASK_MAX_FINISHED:
            finished.sort()
            expired.extend(
                task_id for _finished_at, task_id in finished[:len(finished) - DISTILL_TASK_MAX_FINISHED]
            )
        for task_id in expired:
            self._tasks.pop(task_id, None)
        if self._store and expired:
            self._schedule_store_prune(expired)

    def _schedule_store_prune(self, expired_ids: List[str]) -> None:
        """SQLite cleanup runs off the event loop; _prune_locked is called
        from async contexts holding self._lock, so it must stay sync."""
        def _work() -> None:
            try:
                self._store.prune(DISTILL_TASK_TTL_SECONDS, DISTILL_TASK_MAX_FINISHED)
                for task_id in expired_ids:
                    self._store.delete(task_id)
            except Exception as exc:
                log_event("task_prune_failed", error=str(exc))
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            _work()
            return
        loop.create_task(asyncio.to_thread(_work))
