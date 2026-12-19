"""Sprint 4 integrity and fault-path regression matrix.

Run from the repository root with:
    py -3.13 -m pytest -q tests\\test_sprint4_integrity_faults.py
"""

import hashlib
import os
import socket
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from common.protocol import Connection, ProtocolError  # noqa: E402
from server.server import FileServer  # noqa: E402
from server.storage import FileBusyError, FileStorage, SizeMismatchError  # noqa: E402


CHUNK_SIZES = (16 * 1024, 64 * 1024, 256 * 1024)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _parts(storage):
    return list(storage.staging.glob("*.part"))


@contextmanager
def _running_server(tmp_path, chunk_size, max_clients=4):
    config = SimpleNamespace(
        host="127.0.0.1",
        port=0,
        storage_dir=tmp_path / "storage",
        log_file=None,
        chunk_size=chunk_size,
        client_timeout=3,
        max_file_size=2 * 1024 * 1024,
        max_clients=max_clients,
    )
    server = FileServer(config)
    server.start()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.close()
        thread.join(timeout=5)
        assert not thread.is_alive()


def _connect(server):
    sock = socket.create_connection(server.address, timeout=3)
    sock.settimeout(3)
    return sock, Connection(sock)


def _wait_for(predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_streamed_upload_preserves_exact_bytes_and_digest(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    data = bytes(range(251)) * ((2 * chunk_size + 97) // 251 + 1)
    data = data[:2 * chunk_size + 97]

    with storage.begin_upload("payload.bin", len(data), _sha(data)) as upload:
        for offset in range(0, len(data), chunk_size):
            upload.write(data[offset : offset + chunk_size])
        upload.commit()

    assert storage.path_for("payload.bin").read_bytes() == data
    assert _sha(storage.path_for("payload.bin").read_bytes()) == _sha(data)
    assert _parts(storage) == []


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_short_upload_does_not_replace_existing_file(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    target = storage.path_for("keep.bin")
    target.write_bytes(b"old")
    upload = storage.begin_upload("keep.bin", chunk_size + 1, _sha(b"new"))
    upload.write(b"new")

    with pytest.raises(SizeMismatchError):
        upload.commit()

    assert target.read_bytes() == b"old"
    assert _parts(storage) == []
    assert storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_extra_upload_bytes_abort_and_remove_staging(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    upload = storage.begin_upload("extra.bin", chunk_size, _sha(b"x" * chunk_size))

    with pytest.raises(SizeMismatchError):
        upload.write(b"x" * (chunk_size + 1))

    assert not storage.path_for("extra.bin").exists()
    assert _parts(storage) == []
    assert storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_checksum_mismatch_preserves_target_and_releases_lock(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    target = storage.path_for("keep.bin")
    target.write_bytes(b"original")
    data = b"changed"

    with storage.begin_upload("keep.bin", len(data), _sha(b"expected")) as upload:
        for offset in range(0, len(data), chunk_size):
            upload.write(data[offset : offset + chunk_size])
        with pytest.raises(ProtocolError) as error:
            upload.commit()

    assert error.value.code == "CHECKSUM_MISMATCH"
    assert target.read_bytes() == b"original"
    assert _parts(storage) == []
    assert storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_uncommitted_upload_context_cleans_up_after_failure(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    with pytest.raises(ConnectionResetError):
        with storage.begin_upload("cut.bin", chunk_size * 2, owner="client-a") as upload:
            upload.write(b"partial" * (chunk_size // 7))
            assert len(_parts(storage)) == 1
            raise ConnectionResetError("simulated interrupted upload")

    assert not storage.path_for("cut.bin").exists()
    assert _parts(storage) == []
    assert not storage.locks.is_locked("cut.bin")


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_atomic_publish_keeps_old_target_until_commit(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    target = storage.path_for("atomic.bin")
    target.write_bytes(b"old-complete")
    data = b"new-content" * chunk_size
    upload = storage.begin_upload("atomic.bin", len(data), _sha(data))
    for offset in range(0, len(data), chunk_size):
        upload.write(data[offset : offset + chunk_size])

    assert target.read_bytes() == b"old-complete"
    assert len(_parts(storage)) == 1
    upload.commit()

    assert target.read_bytes() == data
    assert _parts(storage) == []


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_atomic_publish_retries_transient_windows_permission_error(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    temporary = storage.create_upload()
    temporary.write(b"replacement")
    temporary.close()
    target = storage.path_for("retry.bin")
    target.write_bytes(b"old")
    real_replace = os.replace
    calls = 0

    def replace_after_transient_error(source, destination):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise PermissionError("temporarily busy")
        return real_replace(source, destination)

    with patch("server.storage.os.replace", side_effect=replace_after_transient_error) as replace:
        with patch("server.storage.time.sleep"):
            storage.commit_upload(temporary.name, target)

    assert replace.call_count == 2
    assert target.read_bytes() == b"replacement"
    assert not Path(temporary.name).exists()


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_same_filename_is_busy_until_upload_is_aborted(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    upload = storage.begin_upload("shared.bin", chunk_size, owner="first")

    with pytest.raises(FileBusyError):
        storage.begin_upload("shared.bin", chunk_size, owner="second")

    upload.abort()
    with storage.begin_upload("shared.bin", 0) as retry:
        retry.commit()
    assert storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_different_filename_locks_do_not_block(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    with storage.locked("one.bin", owner="first"):
        with storage.locked("two.bin", owner="second"):
            assert storage.locks.locked_count() == 2
    assert storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_download_lock_is_released_after_close(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    with storage.begin_upload("download.bin", 4) as upload:
        upload.write(b"data")
        upload.commit()

    download = storage.begin_download("download.bin")
    with pytest.raises(FileBusyError):
        storage.begin_upload("download.bin", 0)
    assert download.read(chunk_size) == b"data"
    download.close()

    with storage.begin_upload("download.bin", 0) as upload:
        upload.commit()
    assert storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_missing_download_does_not_leak_lock(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")

    with pytest.raises(ProtocolError) as error:
        storage.begin_download("missing.bin")

    assert error.value.code == "FILE_NOT_FOUND"
    assert storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_invalid_filename_is_rejected_without_lock(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")

    with pytest.raises(ProtocolError) as error:
        storage.begin_upload("../outside.bin", 0)

    assert error.value.code == "INVALID_FILENAME"
    assert storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_startup_removes_orphaned_part_files(tmp_path, chunk_size):
    storage = FileStorage(tmp_path / "store")
    orphan = storage.staging / "interrupted.part"
    orphan.write_bytes(b"partial")

    restarted = FileStorage(tmp_path / "store")

    assert not orphan.exists()
    assert _parts(restarted) == []


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_server_rejects_malformed_checksum_before_ready(tmp_path, chunk_size):
    with _running_server(tmp_path, chunk_size) as server:
        sock, connection = _connect(server)
        with sock:
            connection.send_header({
                "command": "UPLOAD",
                "filename": "invalid.bin",
                "file_size": 1,
                "sha256": "not-a-digest",
            })
            response = connection.receive_header()

        assert (response["status"], response["code"]) == ("ERROR", "INVALID_CHECKSUM")
        assert _parts(server.storage) == []


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_server_checksum_mismatch_preserves_existing_file(tmp_path, chunk_size):
    with _running_server(tmp_path, chunk_size) as server:
        target = server.storage.path_for("keep.bin")
        target.write_bytes(b"old")
        sock, connection = _connect(server)
        with sock:
            connection.send_header({
                "command": "UPLOAD",
                "filename": "keep.bin",
                "file_size": 3,
                "sha256": _sha(b"new"),
            })
            assert connection.receive_header()["status"] == "READY"
            sock.sendall(b"bad")
            response = connection.receive_header()

        assert (response["status"], response["code"]) == ("ERROR", "CHECKSUM_MISMATCH")
        assert target.read_bytes() == b"old"
        assert _parts(server.storage) == []


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_server_cleans_staging_and_keeps_old_file_after_disconnect(tmp_path, chunk_size):
    with _running_server(tmp_path, chunk_size) as server:
        target = server.storage.path_for("keep.bin")
        target.write_bytes(b"old")
        sock, connection = _connect(server)
        connection.send_header({
            "command": "UPLOAD",
            "filename": "keep.bin",
            "file_size": chunk_size * 2,
            "sha256": _sha(b"x" * (chunk_size * 2)),
        })
        assert connection.receive_header()["status"] == "READY"
        sock.sendall(b"x" * chunk_size)
        sock.close()

        assert _wait_for(lambda: server.active_client_count == 0)
        assert target.read_bytes() == b"old"
        assert _parts(server.storage) == []
        assert server.storage.locks.locked_count() == 0


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_server_returns_file_busy_before_ready_then_allows_retry(tmp_path, chunk_size):
    with _running_server(tmp_path, chunk_size) as server:
        first_sock, first = _connect(server)
        second_sock, second = _connect(server)
        data = b"done"
        try:
            first.send_header({
                "command": "UPLOAD",
                "filename": "busy.bin",
                "file_size": len(data),
                "sha256": _sha(data),
            })
            assert first.receive_header()["status"] == "READY"
            second.send_header({
                "command": "UPLOAD",
                "filename": "busy.bin",
                "file_size": len(data),
                "sha256": _sha(data),
            })
            response = second.receive_header()
            assert (response["status"], response["code"]) == ("ERROR", "FILE_BUSY")

            first_sock.sendall(data)
            assert first.receive_header()["status"] == "SUCCESS"
            second.send_header({
                "command": "UPLOAD",
                "filename": "busy.bin",
                "file_size": 0,
                "sha256": _sha(b""),
            })
            assert second.receive_header()["status"] == "READY"
            assert second.receive_header()["status"] == "SUCCESS"
        finally:
            first_sock.close()
            second_sock.close()


@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_server_rejects_over_capacity_connection_with_server_busy(tmp_path, chunk_size):
    with _running_server(tmp_path, chunk_size, max_clients=1) as server:
        first_sock, _ = _connect(server)
        try:
            assert _wait_for(lambda: server.active_client_count == 1)
            second_sock, second = _connect(server)
            with second_sock:
                response = second.receive_header()
            assert (response["status"], response["code"]) == ("ERROR", "SERVER_BUSY")
        finally:
            first_sock.close()
