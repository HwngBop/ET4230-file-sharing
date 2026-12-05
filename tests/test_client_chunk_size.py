"""S3-03: Client chunk size có đường cấu hình chính thức (constructor, WorkerClient, CLI) và dữ liệu luôn đúng.

chunk_size_bytes là số byte tối đa mỗi lần Client đọc file + sendall (upload) hoặc mỗi lần yêu cầu recv
payload (download). Nó KHÔNG phải kích thước segment TCP, và độc lập với chunk của Server.

TC01  upload/download 1 MB và 10 MB với 16/64/256 KiB: byte và hash đúng, CSV ghi đúng chunk
TC02  kích thước không chia hết chunk
TC03  Client và Server dùng chunk khác nhau (cả hai chiều) vẫn đúng
TC04  dòng FAILED không có throughput, file tải cũ còn nguyên khi download lỗi
TC05  WorkerClient của runner truyền được chunk_size (chạy runner 1/5/10 do test_concurrent_runner.py lo)
"""
import contextlib
import csv
import hashlib
import io
import math
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import client.client as client_module  # noqa: E402
from client.client import FileClient, ServerError, TransferInterrupted, build_parser  # noqa: E402
from common.csv_logger import CONCURRENT_FIELDS  # noqa: E402
from server.server import FileServer  # noqa: E402
import run_concurrent  # noqa: E402

KiB, MiB = 1024, 1024 * 1024
CHUNKS = (16 * KiB, 64 * KiB, 256 * KiB)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class CuttingProxy:
    """Chuyển tiếp một kết nối rồi cắt đứt sau `cut_after` byte theo hướng "c2s" (upload) hoặc "s2c" (download)."""

    def __init__(self, target, direction, cut_after):
        self.target, self.direction, self.cut_after = target, direction, cut_after
        self.cut = threading.Event()
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    @property
    def address(self):
        return self.listener.getsockname()

    def _serve(self):
        try:
            client, _ = self.listener.accept()
            upstream = socket.create_connection(self.target, timeout=5)
        except OSError:
            return
        for sock in (client, upstream):
            sock.settimeout(10)
        pumps = [
            threading.Thread(target=self._pump, args=(client, upstream,
                             self.cut_after if self.direction == "c2s" else None), daemon=True),
            threading.Thread(target=self._pump, args=(upstream, client,
                             self.cut_after if self.direction == "s2c" else None), daemon=True),
        ]
        for pump in pumps:
            pump.start()
        for pump in pumps:
            pump.join()

    def _pump(self, source, destination, limit):
        sent = 0
        try:
            while True:
                data = source.recv(65536)
                if not data:
                    break
                if limit is not None and sent + len(data) >= limit:
                    data = data[:limit - sent]
                    if data:
                        destination.sendall(data)
                    self.cut.set()
                    break
                destination.sendall(data)
                sent += len(data)
        except OSError:
            pass
        finally:
            for sock in (source, destination):
                with contextlib.suppress(OSError):
                    sock.shutdown(socket.SHUT_RDWR)
                with contextlib.suppress(OSError):
                    sock.close()

    def close(self):
        with contextlib.suppress(OSError):
            self.listener.close()
        self.thread.join(timeout=5)


class RecordingSocket:
    """Bọc socket của Client để ghi lại kích thước từng lần sendall (chỉ phần payload upload dùng self.sock)."""

    def __init__(self, sock):
        self._sock = sock
        self.sendall_sizes = []

    def sendall(self, data, *args):
        self.sendall_sizes.append(len(data))
        return self._sock.sendall(data, *args)

    def __getattr__(self, name):
        return getattr(self._sock, name)


class NoGate:
    """Thay ReadyGate của runner: không chặn, chỉ để WorkerClient chạy được một mình."""

    def wait(self, client_id):
        pass

    def abort(self):
        pass


class ChunkTestCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.storage = self.root / "server-storage"
        self.server = self.thread = None
        self.clients, self.proxies = [], []
        self.last_output = ""

    def tearDown(self):
        for client in self.clients:
            client.drop()
        for proxy in self.proxies:
            proxy.close()
        if self.server is not None:
            self.server.close()
            self.thread.join(10)
        shutil.rmtree(self.root, ignore_errors=True)

    def start_server(self, chunk_size=65536):
        config = SimpleNamespace(
            host="127.0.0.1", port=0, storage_dir=str(self.storage), log_file=None,
            chunk_size=chunk_size, client_timeout=10, max_file_size=64 * MiB, max_clients=8)
        self.server = FileServer(config)
        self.server.start()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def quiet(self, function, *args):
        buffer = io.StringIO()
        try:
            with contextlib.redirect_stdout(buffer):
                return function(*args)
        finally:
            self.last_output = buffer.getvalue()

    def new_client(self, name, chunk_size=None, address=None):
        kwargs = {} if chunk_size is None else {"chunk_size": chunk_size}
        client = FileClient(csv_path=self.root / f"{name}.csv", auto_environment=False, socket_timeout=10,
                            download_dir=self.root / f"dl-{name}", **kwargs)
        self.clients.append(client)
        self.quiet(client.connect, *(address or self.server.address))
        return client

    def make_file(self, name, size):
        path = self.root / "local" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = os.urandom(size)
        path.write_bytes(data)
        return path, data

    def rows(self, client):
        with client.csv_path.open(newline="", encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    def roundtrip(self, client, name, size):
        """Upload rồi download qua Server thật; trả về (dữ liệu gốc, hai dòng CSV mới nhất)."""
        path, data = self.make_file(name, size)
        self.quiet(client.upload, str(path))
        self.assertIn("SHA-256 MATCH", self.last_output)
        self.assertEqual((self.storage / name).read_bytes(), data)
        self.quiet(client.download, name)
        self.assertIn("SHA-256 MATCH", self.last_output)
        self.assertEqual((client.download_dir / name).read_bytes(), data)
        return data, self.rows(client)[-2:]

    def assert_success_rows(self, rows, size, chunk):
        self.assertEqual([r["direction"] for r in rows], ["upload", "download"])
        for row in rows:
            self.assertEqual(row["chunk_size_bytes"], str(chunk))
            self.assertEqual((row["status"], row["checksum_match"]), ("SUCCESS", "true"))
            self.assertEqual(row["file_size_bytes"], str(size))
            # Công thức Mbps không đổi: 8 * bytes / (1e6 * giây)
            expected = size * 8 / (float(row["transfer_time_s"]) * 1_000_000)
            self.assertTrue(math.isclose(float(row["throughput_mbps"]), expected, rel_tol=1e-9))


class TC01_MatrixRoundtrip(ChunkTestCase):
    def check(self, chunk):
        self.start_server(chunk_size=chunk)                      # cấu hình Server trùng chunk của Client
        client = self.new_client("c", chunk_size=chunk)
        self.assertEqual(client.chunk_size, chunk)
        for size in (1 * MiB, 10 * MiB):
            with self.subTest(chunk=chunk, size=size):
                _, rows = self.roundtrip(client, f"m{size}.bin", size)
                self.assert_success_rows(rows, size, chunk)

    def test_16_kib(self):
        self.check(16 * KiB)

    def test_64_kib(self):
        self.check(64 * KiB)

    def test_256_kib(self):
        self.check(256 * KiB)

    def test_default_chunk_is_still_65536(self):
        self.start_server()
        client = self.new_client("default")                      # không truyền chunk_size
        _, rows = self.roundtrip(client, "d.bin", 200_000)
        self.assert_success_rows(rows, 200_000, 65536)


class TC02_SizesNotMultipleOfChunk(ChunkTestCase):
    def test_edge_sizes_for_each_chunk(self):
        self.start_server()
        for chunk in CHUNKS:
            client = self.new_client(f"e{chunk}", chunk_size=chunk)
            for size in (1, chunk - 1, chunk, chunk + 1, 3 * chunk + 7, 1 * MiB + 12345):
                with self.subTest(chunk=chunk, size=size):
                    _, rows = self.roundtrip(client, f"e{chunk}_{size}.bin", size)
                    self.assert_success_rows(rows, size, chunk)


class TC03_ClientAndServerChunksDiffer(ChunkTestCase):
    def test_every_combination_is_correct_and_csv_records_the_client_chunk(self):
        size = 3 * MiB + 1001
        for client_chunk, server_chunk in ((16 * KiB, 64 * KiB), (64 * KiB, 16 * KiB),
                                           (16 * KiB, 256 * KiB), (256 * KiB, 16 * KiB)):
            with self.subTest(client=client_chunk, server=server_chunk):
                self.setUp()                                      # Server mới cho mỗi cặp cấu hình
                try:
                    self.start_server(chunk_size=server_chunk)
                    client = self.new_client("mix", chunk_size=client_chunk)
                    _, rows = self.roundtrip(client, "mix.bin", size)
                    self.assert_success_rows(rows, size, client_chunk)   # ghi chunk của Client, không phải của Server
                finally:
                    self.tearDown()

    def test_upload_really_sends_in_configured_chunks(self):
        self.start_server(chunk_size=256 * KiB)                  # Server chunk khác hẳn
        for chunk, size in ((16 * KiB, 100_000), (256 * KiB, 1 * MiB + 5)):
            with self.subTest(chunk=chunk):
                client = self.new_client(f"up{chunk}", chunk_size=chunk)
                spy = RecordingSocket(client.sock)
                client.sock = spy                                 # payload upload đi qua self.sock.sendall
                path, data = self.make_file(f"up{chunk}.bin", size)
                self.quiet(client.upload, str(path))
                expected = [chunk] * (size // chunk) + ([size % chunk] if size % chunk else [])
                self.assertEqual(spy.sendall_sizes, expected)     # đúng cỡ chunk, không phải 1 sendall = 1 packet
                self.assertEqual((self.storage / f"up{chunk}.bin").read_bytes(), data)

    def test_download_really_requests_configured_chunks(self):
        self.start_server(chunk_size=256 * KiB)
        size = 100_000
        path, data = self.make_file("dn.bin", size)
        uploader = self.new_client("uploader", chunk_size=64 * KiB)
        self.quiet(uploader.upload, str(path))
        for chunk in (16 * KiB, 64 * KiB):
            with self.subTest(chunk=chunk):
                client = self.new_client(f"dn{chunk}", chunk_size=chunk)
                calls, original = [], client.conn.receive_chunk

                def spy(maximum, _original=original, _calls=calls):
                    data = _original(maximum)
                    _calls.append((maximum, len(data)))
                    return data

                client.conn.receive_chunk = spy
                self.quiet(client.download, "dn.bin")
                # Mỗi lần yêu cầu đúng bằng min(chunk, số byte còn lại); số byte trả về có thể nhỏ hơn
                # (Connection đã đệm sẵn một phần payload khi đọc header) nhưng không bao giờ vượt chunk.
                received = 0
                for maximum, returned in calls:
                    self.assertEqual(maximum, min(chunk, size - received))
                    self.assertTrue(0 < returned <= maximum)
                    received += returned
                self.assertEqual(received, size)
                self.assertGreater(len(calls), size // chunk)     # thật sự chia nhỏ theo chunk, không nhận một cục
                self.assertEqual((client.download_dir / "dn.bin").read_bytes(), data)


class TC04_FailedRowsAndOldFiles(ChunkTestCase):
    CHUNK = 16 * KiB

    def test_failed_download_row_keeps_chunk_and_has_no_throughput(self):
        self.start_server()
        client = self.new_client("nf", chunk_size=self.CHUNK)
        with self.assertRaises(ServerError) as ctx:
            self.quiet(client.download, "khong-co.bin")
        self.assertEqual(ctx.exception.code, "FILE_NOT_FOUND")
        row, = self.rows(client)
        self.assertEqual((row["status"], row["chunk_size_bytes"], row["throughput_mbps"], row["checksum_match"]),
                         ("FAILED", str(self.CHUNK), "", ""))
        self.assertTrue(row["error_message"])

    def test_upload_cut_midway_is_failed_without_throughput(self):
        self.start_server()
        path, _ = self.make_file("cut-up.bin", 3 * MiB)
        proxy = CuttingProxy(self.server.address, "c2s", 1 * MiB)
        self.proxies.append(proxy)
        client = self.new_client("cu", chunk_size=self.CHUNK, address=proxy.address)
        with self.assertRaises(TransferInterrupted):
            self.quiet(client.upload, str(path))
        self.assertNotIn("SHA-256 MATCH", self.last_output)
        row, = self.rows(client)
        self.assertEqual((row["status"], row["chunk_size_bytes"], row["throughput_mbps"], row["checksum_match"]),
                         ("FAILED", str(self.CHUNK), "", ""))

    def test_download_cut_midway_keeps_old_file_and_removes_part(self):
        self.start_server()
        self.storage.mkdir(parents=True, exist_ok=True)
        data = os.urandom(3 * MiB)
        (self.storage / "big.bin").write_bytes(data)
        client = self.new_client("cd", chunk_size=self.CHUNK)
        self.quiet(client.download, "big.bin")                    # bản hoàn chỉnh cũ
        target = client.download_dir / "big.bin"
        before = sha(target.read_bytes())
        self.quiet(client.quit)

        proxy = CuttingProxy(self.server.address, "s2c", 1 * MiB)
        self.proxies.append(proxy)
        self.quiet(client.connect, *proxy.address)
        with self.assertRaises(TransferInterrupted):
            self.quiet(client.download, "big.bin")
        self.assertNotIn("SHA-256 MATCH", self.last_output)
        self.assertEqual(sorted(p.name for p in client.download_dir.iterdir()), ["big.bin"])   # không còn .part
        self.assertEqual(sha(target.read_bytes()), before)                                       # file cũ còn nguyên
        success, failed = self.rows(client)
        self.assertEqual((success["status"], failed["status"]), ("SUCCESS", "FAILED"))
        self.assertEqual((failed["chunk_size_bytes"], failed["throughput_mbps"]), (str(self.CHUNK), ""))


class TC05_RunnerAndCli(ChunkTestCase):
    def test_worker_client_forwards_chunk_size_to_csv(self):
        self.start_server()
        worker = run_concurrent.WorkerClient(
            gate=NoGate(), csv_path=self.root / "w.csv", environment_id="env-1", num_clients=5,
            client_id="client-02", session_id="session-x", csv_fields=CONCURRENT_FIELDS,
            socket_timeout=10, download_dir=self.root / "w-dl", auto_environment=False, chunk_size=16 * KiB)
        self.clients.append(worker)
        self.quiet(worker.connect, *self.server.address)
        path, data = self.make_file("w.bin", 100_000)
        self.quiet(worker.upload, str(path))
        self.assertEqual(worker.chunk_size, 16 * KiB)
        row, = self.rows(worker)
        self.assertEqual((row["chunk_size_bytes"], row["client_id"], row["num_clients"], row["status"]),
                         ("16384", "client-02", "5", "SUCCESS"))
        self.assertEqual((self.storage / "w.bin").read_bytes(), data)

    def test_constructor_rejects_invalid_chunk_sizes(self):
        for bad in (0, -1, 1.5, "64", None, True):
            with self.subTest(chunk_size=bad), self.assertRaises(ValueError):
                FileClient(csv_path=self.root / "x.csv", auto_environment=False, chunk_size=bad)

    def test_cli_chunk_size_option(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args([]).chunk_size, 65536)
        for value in (16 * KiB, 64 * KiB, 256 * KiB):
            self.assertEqual(parser.parse_args(["--chunk-size", str(value)]).chunk_size, value)
        for bad in ("1000", "0", "-5", "abc"):
            with self.subTest(value=bad), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                parser.parse_args(["--chunk-size", bad])

    def run_main(self, argv):
        with mock.patch.object(sys, "argv", ["client.py", *argv]), \
                mock.patch("builtins.input", side_effect=["quit"]), \
                mock.patch.object(client_module, "UPLOAD_DIR", self.root / "uploads"), \
                mock.patch.object(client_module, "FileClient", wraps=FileClient) as spy, \
                contextlib.redirect_stdout(io.StringIO()):
            code = client_module.main()
        return code, spy

    def test_cli_passes_chunk_to_client_and_checks_environment_against_it(self):
        environment = self.root / "env.json"
        environment.write_text('{"environment_id": "env-1", "chunk_size_bytes": 16384}', encoding="utf-8")
        common = ["--csv", str(self.root / "cli.csv"), "--download-dir", str(self.root / "cli-dl")]

        code, spy = self.run_main([*common, "--chunk-size", "16384", "--environment", str(environment)])
        self.assertEqual(code, 0)
        self.assertEqual(spy.call_args.kwargs["chunk_size"], 16384)

        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
            self.run_main([*common, "--environment", str(environment)])   # môi trường 16 KiB nhưng Client mặc định 64 KiB
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
