"""Sprint 3 server chunk-size verification and benchmark safety tests (CN21-20 / S3-02)."""

import hashlib
import io
import json
import logging
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from common.protocol import Connection
from common.transfer import MATCH, compare_checksums
from server.config import ServerConfig, load_config
from server.logging_config import EventFormatter
from server.server import FileServer

BENCHMARK_CHUNK_SIZES = (16384, 65536, 262144)


class ChunkTestClient:
    def __init__(self, address, timeout=10.0):
        self.socket = socket.create_connection(address, timeout=timeout)
        self.socket.settimeout(timeout)
        self.connection = Connection(self.socket)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        try:
            self.socket.close()
        except OSError:
            pass

    def send(self, command, **values):
        self.connection.send_header({"command": command, **values})

    def receive(self):
        return self.connection.receive_header()

    def upload(self, filename, data, *, send_chunk_size=32768):
        expected_sha256 = hashlib.sha256(data).hexdigest()
        self.send("UPLOAD", filename=filename, file_size=len(data), sha256=expected_sha256)
        ready = self.receive()
        if ready is None or ready.get("status") != "READY":
            raise AssertionError(f"Expected READY, got {ready}")
        offset = 0
        while offset < len(data):
            piece = data[offset : offset + send_chunk_size]
            self.socket.sendall(piece)
            offset += len(piece)
        result = self.receive()
        return result, expected_sha256

    def download(self, filename, *, recv_chunk_size=32768):
        self.send("DOWNLOAD", filename=filename)
        header = self.receive()
        if header is None or header.get("status") != "OK":
            raise AssertionError(f"Expected OK, got {header}")
        file_size = header["file_size"]
        received = bytearray()
        while len(received) < file_size:
            chunk = self.connection.receive_chunk(min(recv_chunk_size, file_size - len(received)))
            received.extend(chunk)
        completion = self.receive()
        return bytes(received), completion


class ServerChunkBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.log_lock = threading.Lock()
        self.log_output = io.StringIO()
        self.logger = logging.Logger(self.id())

        class ThreadSafeStreamHandler(logging.StreamHandler):
            def __init__(self, stream, lock):
                super().__init__(stream)
                self._write_lock = lock

            def emit(self, record):
                with self._write_lock:
                    super().emit(record)

        handler = ThreadSafeStreamHandler(self.log_output, self.log_lock)
        handler.setFormatter(EventFormatter())
        self.logger.addHandler(handler)
        self.server = None
        self.thread = None
        self.server_errors = []

    def tearDown(self):
        self.stop_server()
        self.temporary.cleanup()

    def start_server(self, *, chunk_size=65536, max_clients=10, client_timeout=5.0, subdir="storage"):
        self.stop_server()
        self.server_errors = []
        storage_dir = self.root / subdir
        config = ServerConfig(
            host="127.0.0.1",
            port=0,
            storage_dir=storage_dir,
            log_file=self.root / f"{subdir}.log",
            chunk_size=chunk_size,
            max_file_size=64 * 1024 * 1024,
            client_timeout=client_timeout,
            max_clients=max_clients,
        )
        self.server = FileServer(config, self.logger)
        self.server.start()
        self.address = self.server.address

        def run_server():
            try:
                self.server.serve_forever()
            except BaseException as exc:
                self.server_errors.append(exc)

        self.thread = threading.Thread(target=run_server, name="chunk-test-server", daemon=True)
        self.thread.start()
        return self.server

    def stop_server(self):
        if self.server is not None:
            self.server.close()
            self.server = None
        if self.thread is not None:
            self.thread.join(timeout=5.0)
            self.assertFalse(self.thread.is_alive(), "Server thread did not terminate cleanly")
            self.thread = None
        self.assertEqual(self.server_errors, [])

    def log_records(self):
        with self.log_lock:
            lines = self.log_output.getvalue().splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def test_tc01_server_starts_and_enforces_configured_chunk_sizes(self):
        """TC01: Server start với --chunk-size 16384, 65536, 262144 và data path dùng đúng chunk_size."""
        payload = bytes((i % 251 for i in range(600_000)))
        for chunk_size in BENCHMARK_CHUNK_SIZES:
            with self.subTest(chunk_size=chunk_size):
                cfg = load_config(["--chunk-size", str(chunk_size)])
                self.assertEqual(cfg.chunk_size, chunk_size)

                self.start_server(chunk_size=chunk_size, subdir=f"tc01_{chunk_size}")
                listening_logs = [
                    r for r in self.log_records()
                    if r.get("status") == "LISTENING" and r.get("chunk_size") == chunk_size
                ]
                self.assertTrue(listening_logs, f"Missing LISTENING log with chunk_size={chunk_size}")

                # Spy on server-side open_download stream.read() and upload stream.write()
                # to prove the data path is bounded by self.config.chunk_size (never hardcoded 65536).
                upload_write_sizes = []
                download_read_sizes = []
                orig_create_upload = self.server.storage.create_upload
                orig_open_download = self.server.storage.open_download

                def tracked_create_upload():
                    temp_file = orig_create_upload()
                    orig_write = temp_file.write

                    def tracking_write(b):
                        upload_write_sizes.append(len(b))
                        return orig_write(b)

                    temp_file.write = tracking_write
                    return temp_file

                def tracked_open_download(filename):
                    stream = orig_open_download(filename)
                    orig_read = stream.read

                    def tracking_read(n=-1):
                        download_read_sizes.append(n)
                        return orig_read(n)

                    stream.read = tracking_read
                    return stream

                self.server.storage.create_upload = tracked_create_upload
                self.server.storage.open_download = tracked_open_download

                with ChunkTestClient(self.address) as client:
                    result, expected_sha = client.upload(
                        "probe.bin", payload, send_chunk_size=262144
                    )
                    self.assertEqual(result["status"], "SUCCESS")
                    self.assertEqual(result["sha256"], expected_sha)

                    downloaded, dl_result = client.download(
                        "probe.bin", recv_chunk_size=262144
                    )
                    self.assertEqual(dl_result["status"], "SUCCESS")
                    self.assertEqual(dl_result["sha256"], expected_sha)
                    self.assertEqual(downloaded, payload)
                    client.send("QUIT")
                    self.assertEqual(client.receive()["status"], "OK")

                self.assertTrue(upload_write_sizes)
                self.assertLessEqual(max(upload_write_sizes), chunk_size)
                self.assertTrue(download_read_sizes)
                self.assertEqual(max(download_read_sizes), chunk_size)
                self.assertTrue(all(1 <= n <= chunk_size for n in download_read_sizes))
                self.stop_server()

    def test_tc02_upload_download_non_aligned_sizes_and_asymmetric_chunks(self):
        """TC02: UPLOAD/DOWNLOAD các file non-aligned size và chunk lệch giữa Client/Server, SHA-256 MATCH."""
        non_aligned_sizes = (
            0,
            1,
            16383,
            16384,
            16385,
            65535,
            65537,
            262143,
            262145,
            1_000_000,  # 1 MB decimal (not divisible by 16 KiB, 64 KiB, or 256 KiB)
        )
        client_chunk_sizes = (4099, 16384, 65536, 262144)

        for server_chunk in BENCHMARK_CHUNK_SIZES:
            with self.subTest(server_chunk=server_chunk):
                self.start_server(chunk_size=server_chunk, subdir=f"tc02_{server_chunk}")
                with ChunkTestClient(self.address) as client:
                    for idx, size in enumerate(non_aligned_sizes):
                        client_chunk = client_chunk_sizes[idx % len(client_chunk_sizes)]
                        filename = f"file_{size}.bin"
                        data = bytes(((size + i * 31) % 256 for i in range(size)))
                        result, expected_sha = client.upload(
                            filename, data, send_chunk_size=client_chunk
                        )
                        self.assertEqual(result["status"], "SUCCESS")
                        self.assertEqual(result["file_size"], size)
                        self.assertEqual(compare_checksums(expected_sha, result["sha256"]), MATCH)

                        downloaded, dl_result = client.download(
                            filename, recv_chunk_size=client_chunk
                        )
                        self.assertEqual(dl_result["status"], "SUCCESS")
                        self.assertEqual(dl_result["file_size"], size)
                        self.assertEqual(compare_checksums(expected_sha, dl_result["sha256"]), MATCH)
                        self.assertEqual(downloaded, data)

                    client.send("QUIT")
                    self.assertEqual(client.receive()["status"], "OK")
                self.stop_server()

    def test_tc03_concurrent_5_and_10_clients_across_chunk_sizes(self):
        """TC03: 5 và 10 clients chạy song song với 16/64/256 KiB, không mất file/lock hoặc crash."""
        for server_chunk in BENCHMARK_CHUNK_SIZES:
            for num_clients in (5, 10):
                with self.subTest(server_chunk=server_chunk, num_clients=num_clients):
                    self.start_server(
                        chunk_size=server_chunk,
                        max_clients=10,
                        client_timeout=10.0,
                        subdir=f"tc03_{server_chunk}_{num_clients}",
                    )
                    ready_barrier = threading.Barrier(num_clients, timeout=10.0)
                    errors = []

                    def worker(index):
                        try:
                            # Non-aligned payload larger than 256 KiB
                            size = 300_003 + index * 137
                            payload = bytes(((index * 17 + j) % 256 for j in range(size)))
                            expected_sha = hashlib.sha256(payload).hexdigest()
                            filename = f"c_{index}.bin"
                            client_send_chunk = BENCHMARK_CHUNK_SIZES[index % len(BENCHMARK_CHUNK_SIZES)]

                            with ChunkTestClient(self.address) as client:
                                client.send(
                                    "UPLOAD",
                                    filename=filename,
                                    file_size=size,
                                    sha256=expected_sha,
                                )
                                ready = client.receive()
                                self.assertEqual(ready["status"], "READY")
                                ready_barrier.wait()

                                offset = 0
                                while offset < size:
                                    piece = payload[offset : offset + client_send_chunk]
                                    client.socket.sendall(piece)
                                    offset += len(piece)

                                up_res = client.receive()
                                self.assertEqual(up_res["status"], "SUCCESS")
                                self.assertEqual(compare_checksums(expected_sha, up_res["sha256"]), MATCH)

                                downloaded, dl_res = client.download(
                                    filename, recv_chunk_size=client_send_chunk
                                )
                                self.assertEqual(dl_res["status"], "SUCCESS")
                                self.assertEqual(compare_checksums(expected_sha, dl_res["sha256"]), MATCH)
                                self.assertEqual(downloaded, payload)

                                client.send("QUIT")
                                self.assertEqual(client.receive()["status"], "OK")
                        except BaseException as exc:
                            errors.append(exc)

                    threads = [threading.Thread(target=worker, args=(i,)) for i in range(num_clients)]
                    for thread in threads:
                        thread.start()
                    for thread in threads:
                        thread.join(timeout=15.0)
                        self.assertFalse(thread.is_alive(), "Concurrent client thread hung")

                    self.assertEqual(errors, [])
                    self.assertEqual(self.server.storage.locks.locked_count(), 0)
                    self.assertEqual(list(self.server.storage.staging.glob("*.part")), [])
                    self.assertEqual(len(self.server.storage.list_files()), num_clients)
                    self.stop_server()

    def test_tc04_invalid_chunk_size_rejected_and_default_works(self):
        """TC04: invalid chunk-size bị từ chối rõ, default 65536 hoạt động."""
        self.assertEqual(ServerConfig().chunk_size, 65536)
        self.assertEqual(load_config([]).chunk_size, 65536)

        for valid in BENCHMARK_CHUNK_SIZES:
            self.assertEqual(ServerConfig(chunk_size=valid).chunk_size, valid)
            self.assertEqual(load_config(["--chunk-size", str(valid)]).chunk_size, valid)

        for invalid in (0, -1, -65536, 1048577, True, False, 16384.5, "65536", None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                ServerConfig(chunk_size=invalid)

        for cli_invalid in ("0", "-1", "1048577", "abc"):
            with self.subTest(cli_invalid=cli_invalid), self.assertRaises(SystemExit):
                load_config(["--chunk-size", cli_invalid])

    def test_tc05_file_busy_server_busy_and_timeout_regressions(self):
        """TC05: FILE_BUSY / SERVER_BUSY / timeout regressions PASS trên các chunk size."""
        for chunk_size in (16384, 262144):
            with self.subTest(chunk_size=chunk_size):
                self.start_server(
                    chunk_size=chunk_size,
                    max_clients=2,
                    client_timeout=0.5,
                    subdir=f"tc05_{chunk_size}",
                )
                payload = b"regression-payload" * 100
                sha = hashlib.sha256(payload).hexdigest()

                with ChunkTestClient(self.address) as client_1, ChunkTestClient(self.address) as client_2:
                    # 1. FILE_BUSY before READY when uploading same filename concurrently
                    client_1.send("UPLOAD", filename="lock.bin", file_size=len(payload), sha256=sha)
                    self.assertEqual(client_1.receive()["status"], "READY")

                    client_2.send("UPLOAD", filename="lock.bin", file_size=len(payload), sha256=sha)
                    busy_file = client_2.receive()
                    self.assertEqual((busy_file["status"], busy_file["code"]), ("ERROR", "FILE_BUSY"))

                    # 2. SERVER_BUSY when a 3rd client exceeds max_clients=2
                    with ChunkTestClient(self.address) as client_3:
                        busy_srv = client_3.receive()
                        self.assertEqual((busy_srv["status"], busy_srv["code"]), ("ERROR", "SERVER_BUSY"))

                    # Keep client_2 active with LIST halfway through client_1's inactivity stall
                    time.sleep(0.25)
                    client_2.send("LIST")
                    self.assertEqual(client_2.receive()["status"], "OK")

                    # 3. Client 1 stalls and hits TIMEOUT; lock and staging are cleaned up, Client 2 stays alive
                    timeout_resp = client_1.receive()
                    self.assertEqual((timeout_resp["status"], timeout_resp["code"]), ("ERROR", "TIMEOUT"))

                    deadline = time.monotonic() + 2.0
                    while time.monotonic() < deadline and self.server.storage.locks.is_locked("lock.bin"):
                        time.sleep(0.02)
                    self.assertFalse(self.server.storage.locks.is_locked("lock.bin"))

                    # Client 2 can now upload lock.bin on its surviving connection
                    res, _ = client_2.upload("lock.bin", payload, send_chunk_size=chunk_size)
                    self.assertEqual(res["status"], "SUCCESS")
                    client_2.send("QUIT")
                    self.assertEqual(client_2.receive()["status"], "OK")

                self.assertEqual(self.server.storage.locks.locked_count(), 0)
                self.assertEqual(list(self.server.storage.staging.glob("*.part")), [])
                self.stop_server()


if __name__ == "__main__":
    unittest.main()
