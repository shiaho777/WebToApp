"""Chunked HTML upload sessions (#341).

A 50 MB body in one POST can outlive the proxy's 100-second timeout on a
slow link; chunks plus a staged session let the file cross the network once
and feed both the analysis and the build.
"""

from concurrent.futures import ThreadPoolExecutor
import tempfile
import time
import unittest
import uuid
from pathlib import Path

from server import upload_sessions


class UploadSessionStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "_uploads"
        self.cap = 1024 * 1024

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _session(self, size=8, device="device-1", filename="app.html"):
        return upload_sessions.create(self.root, filename, size, device, self.cap)

    def test_parallel_writers_only_count_distinct_parts(self):
        width = 16384
        parts = [bytes([i]) * width for i in range(24)]
        session = upload_sessions.create(self.root, "a.html", width * len(parts), "device-1",
                                         self.cap, part_bytes=width)

        def put(i):
            return upload_sessions.append_chunk(self.root, session, "device-1", i, parts[i])

        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(put, list(reversed(range(len(parts)))) * 2))
        data, _ = upload_sessions.read_bytes(self.root, session, "device-1", self.cap)
        self.assertEqual(data, b"".join(parts))

    def test_parallel_part_count_is_bounded(self):
        with self.assertRaises(upload_sessions.UploadSessionError):
            upload_sessions.create(self.root, "a.html", 129 * 16384, "device-1", 4194304, part_bytes=16384)

    def test_chunks_reassemble_in_order(self):
        session = self._session(size=6)
        upload_sessions.append_chunk(self.root, session, "device-1", 0, b"abc")
        upload_sessions.append_chunk(self.root, session, "device-1", 1, b"def")
        data, filename = upload_sessions.read_bytes(self.root, session, "device-1", self.cap)
        self.assertEqual(data, b"abcdef")
        self.assertEqual(filename, "app.html")

    def test_lost_acknowledgement_can_be_replayed_without_duplicate_bytes(self):
        session = self._session(size=6)

        def put(index, data):
            return upload_sessions.append_chunk(self.root, session, "device-1", index, data)

        first = put(0, b"abc")
        self.assertEqual(put(0, b"abc"), first)
        with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
            put(0, b"xyz")
        self.assertEqual(ctx.exception.code, "upload.outOfOrder")
        last = put(1, b"def")
        self.assertEqual(put(1, b"def"), last)
        with self.assertRaises(upload_sessions.UploadSessionError):
            put(0, b"abc")
        data, _ = upload_sessions.read_bytes(self.root, session, "device-1", self.cap)
        self.assertEqual(data, b"abcdef")

    def test_out_of_order_chunk_is_rejected(self):
        session = self._session(size=6)
        with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
            upload_sessions.append_chunk(self.root, session, "device-1", 1, b"def")
        self.assertEqual(ctx.exception.code, "upload.outOfOrder")

    def test_declared_size_cannot_be_overrun(self):
        session = self._session(size=3)
        with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
            upload_sessions.append_chunk(self.root, session, "device-1", 0, b"abcdef")
        self.assertEqual(ctx.exception.code, "upload.overrun")

    def test_incomplete_upload_is_not_readable(self):
        session = self._session(size=6)
        upload_sessions.append_chunk(self.root, session, "device-1", 0, b"abc")
        with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
            upload_sessions.read_bytes(self.root, session, "device-1", self.cap)
        self.assertEqual(ctx.exception.code, "upload.incomplete")

    def test_other_devices_cannot_use_the_session(self):
        session = self._session()
        for call in (
            lambda: upload_sessions.append_chunk(self.root, session, "device-2", 0, b"hi"),
            lambda: upload_sessions.read_bytes(self.root, session, "device-2", self.cap),
        ):
            with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
                call()
            self.assertEqual(ctx.exception.code, "upload.expired")

    def test_expired_sessions_are_purged(self):
        session = self._session()
        with self.assertRaises(upload_sessions.UploadSessionError):
            upload_sessions.purge_stale(self.root, now=time.time() + upload_sessions.UPLOAD_TTL_SECONDS + 5)
            upload_sessions.read_bytes(self.root, session, "device-1", self.cap)
        self.assertFalse((self.root / session).exists())

    def test_unknown_or_malformed_ids_are_not_found(self):
        with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
            upload_sessions.read_bytes(self.root, "not-a-session", "device-1", self.cap)
        self.assertEqual(ctx.exception.status, 404)
        with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
            upload_sessions.read_bytes(self.root, uuid.uuid4().hex, "device-1", self.cap)
        self.assertEqual(ctx.exception.code, "upload.expired")

    def test_oversized_declared_file_is_rejected_at_init(self):
        with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
            upload_sessions.create(self.root, "big.html", self.cap + 1, "device-1", self.cap)
        self.assertEqual(ctx.exception.code, "htmlUpload.tooLarge")

    def test_session_count_is_bounded_per_device(self):
        upload_sessions.create(self.root, "a.html", 4, "device-1", self.cap)
        upload_sessions.create(self.root, "b.html", 4, "device-1", self.cap)
        with self.assertRaises(upload_sessions.UploadSessionError) as ctx:
            upload_sessions.create(self.root, "c.html", 4, "device-1", self.cap)
        self.assertEqual(ctx.exception.code, "upload.busy")

    def test_consume_removes_the_session(self):
        session = self._session(size=2)
        upload_sessions.append_chunk(self.root, session, "device-1", 0, b"hi")
        upload_sessions.consume(self.root, session)
        self.assertFalse((self.root / session).exists())


if __name__ == "__main__":
    unittest.main()
