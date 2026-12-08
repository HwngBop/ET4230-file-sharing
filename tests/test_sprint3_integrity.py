"""S3-04 / CN21-22: integrity + resource matrix qua FileServer that.

Chay (tu thu muc goc project):
    PowerShell: $env:PYTHONPATH = 'src'
    python -m unittest tests.test_sprint3_integrity -v
    python -m pytest -q tests/test_sprint3_integrity.py

Ket qua do duoc ghi vao results/sprint3/integrity/ (csv + environment.txt).
Du lieu test sinh bang random.Random(seed) theo tung chunk, ghi/doc/hash theo
tung chunk nen KHONG giu ca file 50 MB trong RAM.
"""

import filecmp
import hashlib
import csv
import os
import platform
import random
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from common.protocol import Connection
from server.server import FileServer

KIB = 1024
MIB = 1024 * 1024
CHUNKS = (16 * KIB, 64 * KIB, 256 * KIB)
CLIENTS = (1, 5, 10)
SIZES = (1 * MIB + 1, 10 * MIB + 777, 50 * MIB + 12345)  # non-aligned
ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results" / "sprint3" / "integrity"
RECORDS = []


# --------------------------------------------------------------------------- #
# Do tai nguyen (khong bat buoc psutil)
# --------------------------------------------------------------------------- #
def _rss_psutil():
    import psutil
    return psutil.Process().memory_info().rss


def _rss_windows():
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    kernel32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
    pmc = PMC()
    pmc.cb = ctypes.sizeof(pmc)
    if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
        raise OSError("GetProcessMemoryInfo failed")
    return pmc.WorkingSetSize


def _rss_proc():
    with open("/proc/self/statm") as handle:
        return int(handle.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")


def _pick_rss_method():
    candidates = [("psutil rss", _rss_psutil)]
    if os.name == "nt":
        candidates.append(("windows WorkingSetSize (ctypes)", _rss_windows))
    else:
        candidates.append(("/proc/self/statm", _rss_proc))
    for name, func in candidates:
        try:
            func()
            return name, func
        except Exception:  # noqa: BLE001
            continue
    return "unavailable", lambda: None


RSS_METHOD, rss_bytes = _pick_rss_method()


class Sampler:
    """Lay mau RSS, thread Python, server worker va file .part moi 20 ms."""

    def __init__(self, staging, server=None, interval=0.02):
        self.staging = Path(staging)
        self.server = server
        self.interval = interval
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.rss_base = rss_bytes()
        self.rss_peak = self.rss_base
        self.threads_base = threading.active_count()
        self.threads_peak = self.threads_base
        self.server_workers_peak = 0
        self.part_peak = 0

    def _sample(self):
        rss = rss_bytes()
        if rss is not None and (self.rss_peak is None or rss > self.rss_peak):
            self.rss_peak = rss
        self.threads_peak = max(self.threads_peak, threading.active_count())
        if self.server is not None:
            self.server_workers_peak = max(
                self.server_workers_peak, len(self.server.active_workers)
            )
        try:
            parts = sum(1 for _ in self.staging.glob("*.part"))
        except OSError:
            parts = 0
        self.part_peak = max(self.part_peak, parts)

    def _run(self):
        while not self._stop.wait(self.interval):
            self._sample()

    def __enter__(self):
        self._sample()
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()
        self._sample()
        return False

    @property
    def rss_delta_mb(self):
        if self.rss_base is None or self.rss_peak is None:
            return None
        return (self.rss_peak - self.rss_base) / MIB

    def summary(self):
        mb = lambda v: None if v is None else round(v / MIB, 1)  # noqa: E731
        delta = self.rss_delta_mb
        return {
            "rss_base_mb": mb(self.rss_base), "rss_peak_mb": mb(self.rss_peak),
            "rss_delta_mb": None if delta is None else round(delta, 1),
            "peak_threads": self.threads_peak, "peak_part_files": self.part_peak,
            "peak_server_workers": self.server_workers_peak,
        }


def record(**fields):
    RECORDS.append(fields)


# --------------------------------------------------------------------------- #
# Du lieu, server, client
# --------------------------------------------------------------------------- #
def make_source(path, seed, size, step=64 * KIB):
    rng = random.Random(seed)
    digest = hashlib.sha256()
    left = size
    with open(path, "wb") as handle:
        while left:
            part = rng.randbytes(min(step, left))
            handle.write(part)
            digest.update(part)
            left -= len(part)
    return digest.hexdigest()


def file_sha(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 * MIB), b""):
            digest.update(block)
    return digest.hexdigest()


def wait_until(predicate, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


@contextmanager
def running_server(chunk_size, max_clients=16):
    root = Path(tempfile.mkdtemp())
    config = SimpleNamespace(
        host="127.0.0.1", port=0, storage_dir=str(root / "storage"), log_file=None,
        chunk_size=chunk_size, client_timeout=30, max_file_size=256 * MIB,
        max_clients=max_clients,
    )
    server = FileServer(config)
    server.start()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, root
    finally:
        server.close()
        thread.join(10)
        shutil.rmtree(root, ignore_errors=True)


def parts_in(server):
    return list(server.storage.staging.glob("*.part"))


def server_idle(server):
    return (not parts_in(server)
            and server.storage._locks.locked_count() == 0
            and server.active_client_count == 0)


class Client:
    def __init__(self, address):
        self.sock = socket.create_connection(address, timeout=60)
        self.conn = Connection(self.sock)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def begin_upload(self, name, size, sha):
        self.conn.send_header({"command": "UPLOAD", "filename": name,
                               "file_size": size, "sha256": sha})
        return self.conn.receive_header()

    def send_file(self, path, chunk, limit=None):
        sent = 0
        with open(path, "rb") as handle:
            while limit is None or sent < limit:
                want = chunk if limit is None else min(chunk, limit - sent)
                block = handle.read(want)
                if not block:
                    break
                self.sock.sendall(block)
                sent += len(block)

    def finish(self):
        return self.conn.receive_header()

    def upload(self, name, path, size, sha, chunk):
        reply = self.begin_upload(name, size, sha)
        if reply.get("status") != "READY":
            return reply
        self.send_file(path, chunk)
        return self.finish()

    def download(self, name, dest, chunk):
        self.conn.send_header({"command": "DOWNLOAD", "filename": name})
        reply = self.conn.receive_header()
        if reply.get("status") != "OK":
            return reply, None
        remaining = reply["file_size"]
        digest = hashlib.sha256()
        with open(dest, "wb") as handle:
            while remaining:
                block = self.conn.receive_chunk(min(remaining, chunk))
                handle.write(block)
                digest.update(block)
                remaining -= len(block)
        return self.conn.receive_header(), digest.hexdigest()


# --------------------------------------------------------------------------- #
# Tests
# --------------------------------------------------------------------------- #
class Sprint3IntegrityTests(unittest.TestCase):
    def _single_roundtrip(self, chunk, size):
        with running_server(chunk) as (server, root):
            src, dst = root / "src.bin", root / "down.bin"
            src_sha = make_source(src, seed=size, size=size)
            started = time.monotonic()
            sampler = Sampler(server.storage.staging, server)
            result = "FAIL"
            try:
                with sampler:
                    client = Client(server.address)
                    try:
                        up = client.upload("data.bin", src, size, src_sha, chunk)
                        down, down_sha = client.download("data.bin", dst, chunk)
                    finally:
                        client.close()
                stored = server.storage.directory / "data.bin"
                self.assertEqual((up["status"], up.get("sha256")), ("SUCCESS", src_sha))
                self.assertEqual((down["status"], down.get("sha256")), ("SUCCESS", src_sha))
                self.assertEqual(down_sha, src_sha)
                self.assertEqual(file_sha(stored), src_sha)
                self.assertEqual(file_sha(dst), src_sha)
                self.assertTrue(filecmp.cmp(src, stored, shallow=False))
                self.assertTrue(filecmp.cmp(src, dst, shallow=False))
                self.assertTrue(wait_until(lambda: server_idle(server)))
                # RSS is observational here: Client and Server run in the same
                # process, so it is not a server-only or hard memory SLO.
                # Do not fail a correct transfer on host-dependent RSS noise.
                result = "PASS"
            finally:
                record(test="TC01", chunk_kib=chunk // KIB, clients=1, size_bytes=size,
                       result=result, duration_s=round(time.monotonic() - started, 2),
                       notes="upload+download, sha/byte-exact", **sampler.summary())

    def test_tc01_sha256_match_and_byte_exact(self):
        for chunk in CHUNKS:
            for size in SIZES:
                with self.subTest(chunk_kib=chunk // KIB, size=size):
                    self._single_roundtrip(chunk, size)

    def _multi_client(self, chunk, count):
        with running_server(chunk) as (server, root):
            plans = []
            for i in range(count):
                size = 2 * MIB + 1000 * (i + 1) + i  # non-aligned
                src = root / f"src{i}.bin"
                plans.append((i, src, size, make_source(src, seed=1000 + i, size=size)))
            results, errors = {}, []
            barrier = threading.Barrier(count, timeout=30)

            def worker(i, src, size, sha):
                try:
                    barrier.wait()
                    client = Client(server.address)
                    try:
                        up = client.upload(f"f{i}.bin", src, size, sha, chunk)
                        dst = root / f"down{i}.bin"
                        down, down_sha = client.download(f"f{i}.bin", dst, chunk)
                        results[i] = (up, down, down_sha)
                    finally:
                        client.close()
                except Exception as exc:  # noqa: BLE001
                    errors.append((i, repr(exc)))

            started = time.monotonic()
            sampler = Sampler(server.storage.staging, server)
            result = "FAIL"
            try:
                with sampler:
                    threads = [threading.Thread(target=worker, args=plan) for plan in plans]
                    for t in threads:
                        t.start()
                    for t in threads:
                        t.join(120)
                self.assertEqual(errors, [])
                for i, src, size, sha in plans:
                    up, down, down_sha = results[i]
                    self.assertEqual(up["status"], "SUCCESS", f"client {i}: {up}")  # khong FILE_BUSY nham
                    self.assertEqual(down["status"], "SUCCESS")
                    self.assertEqual(down_sha, sha)
                    self.assertEqual(file_sha(server.storage.directory / f"f{i}.bin"), sha)
                self.assertTrue(wait_until(lambda: server_idle(server)))
                self.assertLessEqual(sampler.threads_peak - sampler.threads_base, 2 * count + 6)
                result = "PASS"
            finally:
                record(test="TC02/TC05", chunk_kib=chunk // KIB, clients=count,
                       size_bytes=2 * MIB, result=result,
                       duration_s=round(time.monotonic() - started, 2),
                       notes="moi client 1 file rieng ~2MB, upload+download", **sampler.summary())

    def test_tc02_multi_client_different_filenames(self):
        for chunk in CHUNKS:
            for count in CLIENTS:
                with self.subTest(chunk_kib=chunk // KIB, clients=count):
                    self._multi_client(chunk, count)

    def test_tc03_same_filename_busy_then_retry_ok(self):
        for chunk in CHUNKS:
            with self.subTest(chunk_kib=chunk // KIB), running_server(chunk) as (server, root):
                src_a, src_b = root / "a.bin", root / "b.bin"
                size_a, size_b = 300 * KIB + 17, 300 * KIB + 29
                sha_a = make_source(src_a, 1, size_a)
                sha_b = make_source(src_b, 2, size_b)
                a, b = Client(server.address), Client(server.address)
                result = "FAIL"
                try:
                    self.assertEqual(a.begin_upload("same.bin", size_a, sha_a)["status"], "READY")
                    busy = b.begin_upload("same.bin", size_b, sha_b)
                    self.assertEqual((busy["status"], busy["code"]), ("ERROR", "FILE_BUSY"))
                    a.send_file(src_a, chunk)
                    self.assertEqual(a.finish()["status"], "SUCCESS")
                    retry = b.upload("same.bin", src_b, size_b, sha_b, chunk)
                    self.assertEqual(retry["status"], "SUCCESS")
                    self.assertEqual(file_sha(server.storage.directory / "same.bin"), sha_b)
                    result = "PASS"
                finally:
                    a.close()
                    b.close()
                    record(test="TC03", chunk_kib=chunk // KIB, clients=2, size_bytes=size_a,
                           result=result, duration_s="", notes="FILE_BUSY roi retry OK",
                           rss_base_mb="", rss_peak_mb="", rss_delta_mb="",
                           peak_threads="", peak_part_files="")

    def test_tc03_contention_many_clients_same_filename(self):
        count = 10
        for chunk in CHUNKS:
            with self.subTest(chunk_kib=chunk // KIB), running_server(chunk) as (server, root):
                plans = []
                for i in range(count):
                    size = 300 * KIB + i
                    src = root / f"c{i}.bin"
                    plans.append((src, size, make_source(src, 50 + i, size)))
                shas = {p[2] for p in plans}
                outcomes, busy_count, errors = {}, [], []
                barrier = threading.Barrier(count, timeout=30)

                def worker(i):
                    src, size, sha = plans[i]
                    try:
                        barrier.wait()
                        client = Client(server.address)
                        try:
                            deadline = time.monotonic() + 60
                            while time.monotonic() < deadline:
                                reply = client.upload("shared.bin", src, size, sha, chunk)
                                if reply.get("code") == "FILE_BUSY":
                                    busy_count.append(i)
                                    time.sleep(0.005)
                                    continue
                                outcomes[i] = reply["status"]
                                break
                        finally:
                            client.close()
                    except Exception as exc:  # noqa: BLE001
                        errors.append((i, repr(exc)))

                result = "FAIL"
                try:
                    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
                    for t in threads:
                        t.start()
                    for t in threads:
                        t.join(120)
                    self.assertEqual(errors, [])
                    self.assertEqual(sorted(outcomes), list(range(count)))
                    self.assertTrue(all(s == "SUCCESS" for s in outcomes.values()), outcomes)
                    self.assertIn(file_sha(server.storage.directory / "shared.bin"), shas)
                    self.assertTrue(wait_until(lambda: server_idle(server)))  # khong lock leak
                    result = "PASS"
                finally:
                    record(test="TC03", chunk_kib=chunk // KIB, clients=count, size_bytes=300 * KIB,
                           result=result, duration_s="",
                           notes=f"cung filename, retry khi FILE_BUSY: {len(busy_count)} lan busy",
                           rss_base_mb="", rss_peak_mb="", rss_delta_mb="",
                           peak_threads="", peak_part_files="")

    def test_tc04_invalid_or_interrupted_upload_keeps_old_file(self):
        for chunk in CHUNKS:
            with self.subTest(chunk_kib=chunk // KIB), running_server(chunk) as (server, root):
                old_src, new_src = root / "old.bin", root / "new.bin"
                old_size, new_size = 100 * KIB + 3, 200 * KIB + 5
                old_sha = make_source(old_src, 7, old_size)
                make_source(new_src, 8, new_size)
                stored = server.storage.directory / "keep.bin"
                result = "FAIL"
                try:
                    client = Client(server.address)
                    self.assertEqual(client.upload("keep.bin", old_src, old_size, old_sha, chunk)["status"], "SUCCESS")

                    # checksum sai: server nhan het byte roi tu choi, file cu giu nguyen
                    self.assertEqual(client.begin_upload("keep.bin", new_size, "0" * 64)["status"], "READY")
                    client.send_file(new_src, chunk)
                    bad = client.finish()
                    self.assertEqual((bad["status"], bad["code"]), ("ERROR", "CHECKSUM_MISMATCH"))
                    self.assertEqual(file_sha(stored), old_sha)
                    client.close()
                    self.assertTrue(wait_until(lambda: server_idle(server)))

                    # client roi giua chung upload
                    client = Client(server.address)
                    self.assertEqual(client.begin_upload("keep.bin", new_size, "1" * 64)["status"], "READY")
                    client.send_file(new_src, chunk, limit=new_size // 2)
                    client.close()
                    self.assertTrue(wait_until(lambda: server_idle(server)))
                    self.assertEqual(file_sha(stored), old_sha)
                    self.assertEqual(parts_in(server), [])
                    result = "PASS"
                finally:
                    record(test="TC04", chunk_kib=chunk // KIB, clients=1, size_bytes=new_size,
                           result=result, duration_s="",
                           notes="checksum sai + disconnect giua chung: giu file cu, don .part",
                           rss_base_mb="", rss_peak_mb="", rss_delta_mb="",
                           peak_threads="", peak_part_files="")

    def test_tc05_measurement_method_is_recorded(self):
        # Neu khong do duoc RSS thi phai ghi ro gioi han, khong tu che so.
        self.assertTrue(RSS_METHOD)


def tearDownModule():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    fields = ["test", "chunk_kib", "clients", "size_bytes", "result", "duration_s",
              "rss_base_mb", "rss_peak_mb", "rss_delta_mb", "peak_threads",
              "peak_server_workers", "peak_part_files", "notes"]
    with open(RESULTS_DIR / "integrity_matrix.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in RECORDS:
            writer.writerow({k: ("N/A" if row.get(k) is None else row.get(k, "")) for k in fields})
    with open(RESULTS_DIR / "environment.txt", "w", encoding="utf-8") as handle:
        handle.write(f"platform: {platform.platform()}\n")
        handle.write(f"python: {sys.version}\n")
        handle.write(f"rss method: {RSS_METHOD}\n")
        handle.write("peak_threads: threading.active_count() (Client + Server in the SAME process, not server-only)\n")
        handle.write("peak_server_workers: FileServer.active_workers, sampled every 20 ms\n")
        handle.write("peak_part_files: so file *.part toi da trong .uploads (lay mau moi 20 ms)\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
