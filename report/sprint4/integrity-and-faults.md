# Sprint 4 — Integrity, Fault Handling, and Evidence Limits

## Result

The existing server/client implementation was exercised without changing its
transfer behavior. Integrity tests verify that completed transfers preserve
the source bytes and SHA-256; failed uploads do not publish partial or
checksum-mismatched data.

| Requirement | Evidence and observed result |
| --- | --- |
| SHA-256 `MATCH` | TC01 uploaded and downloaded non-chunk-aligned files of 1 MiB, 10 MiB, and 50 MiB + 12,345 bytes using 16/64/256 KiB chunks. Source, stored, and downloaded hashes and bytes matched (9/9 combinations). |
| Staging `.part` and atomic publish | Uploads are staged under `.uploads/*.part`; `os.replace` publishes only after all declared bytes and any supplied checksum pass. Existing targets are preserved on failed upload. |
| `FILE_BUSY` | Same-name conflicting transfers receive `FILE_BUSY` before `READY`/`OK`; different names proceed independently. Locks are released after completion, mismatch, or disconnect. |
| Checksum mismatch | Invalid checksum format is rejected before `READY`; a valid-format but incorrect SHA-256 returns `CHECKSUM_MISMATCH`, removes the staged file, and preserves an existing target. |
| Interrupted upload | Disconnect during payload leaves no published partial file; staging is cleaned and the previous complete file remains unchanged. |
| `SERVER_BUSY` | Over-capacity connections receive `SERVER_BUSY`; the client treats it as fatal and requires reconnect. Upload payload is not sent after the error. |
| Resource observations | See the measured RSS/thread/worker observations below. They are sampled loopback evidence, not capacity guarantees. |

### Implementation and test trace

- Server validates upload metadata, streams bytes into staging, hashes during
  receipt, compares before commit, and returns the verified digest:
  [`server.py` upload/download handlers](../../src/server/server.py#L299).
- Staging, same-volume replacement, filename locking, and orphan cleanup:
  [`storage.py`](../../src/server/storage.py#L271).
- End-to-end upload checksum mismatch and invalid-checksum behavior:
  [`test_integrity.py`](../../tests/test_integrity.py#L82).
- Existing-file preservation and successful replacement:
  [`test_server.py`](../../tests/test_server.py#L155).
- Real-server `FILE_BUSY`, `SERVER_BUSY`, and interrupted client transfers:
  [`test_client_real_server.py`](../../tests/test_client_real_server.py#L211).
- Server concurrency, capacity rejection, and lock cleanup:
  [`test_server_concurrent.py`](../../tests/test_server_concurrent.py#L361).
- Additional Sprint 4 fault, storage, and real-server cases across three chunk
  sizes (54 pytest cases):
  [`test_sprint4_integrity_faults.py`](../../tests/test_sprint4_integrity_faults.py#L1).
- 1/10/50 MiB hash-and-byte matrix, contention, mismatch, and interrupted
  upload:
  [`test_sprint3_integrity.py`](../../tests/test_sprint3_integrity.py#L316).

## Commands and regression results

Validated on Windows 11 with Python 3.13.2 and pytest 8.4.2:

```powershell
py -3.13 -m pytest -q tests\test_integrity.py tests\test_server_file_busy.py tests\test_storage_concurrency.py tests\test_sprint3_integrity.py tests\test_sprint4_integrity_faults.py
py -3.13 -m pytest -q
```

- Integrity/storage selection: **92 passed**; log:
  [`pytest-integrity.txt`](../../results/sprint4/pytest-integrity.txt).
- Full checkout: **236 passed**; collected count and log:
  [`pytest-collection.txt`](../../results/sprint4/pytest-collection.txt),
  [`pytest-regression.txt`](../../results/sprint4/pytest-regression.txt).

The 54 new Sprint 4 cases exercise storage and server fault behavior at
16/64/256 KiB chunk sizes. They cover checksum and size failures, preservation
of old files, `.part` cleanup, atomic replacement and retry, lock lifecycle,
`FILE_BUSY`, and `SERVER_BUSY`.

## RSS and thread observations

The integrity matrix was rerun on Windows 11, Python 3.13.2. RSS was sampled
with `psutil` every 20 ms. The same Python process runs the loopback test client,
server, worker threads, and sampler; RSS and `threading.active_count()` are
therefore **client + server in one process**, not server-only measurements.
`FileServer.active_workers` is sampled separately. Short-lived peaks can be
missed by the sampling interval.

| Scenario | Chunk size | RSS base → peak (delta) | Peak Python threads | Peak server workers |
| --- | ---: | ---: | ---: | ---: |
| One client, 50 MiB + 12,345-byte upload/download | 16 KiB | 47.9 → 47.9 MiB (+0.0 MiB) | 4 | 1 |
| One client, 50 MiB + 12,345-byte upload/download | 64 KiB | 47.9 → 47.9 MiB (+0.0 MiB) | 4 | 1 |
| One client, 50 MiB + 12,345-byte upload/download | 256 KiB | 47.5 → 48.3 MiB (+0.8 MiB) | 4 | 1 |
| Ten clients, independent ~2 MiB files, 16 KiB chunks | 16 KiB | 48.2 → 48.8 MiB (+0.6 MiB) | 23 | 10 |
| Ten clients, independent ~2 MiB files, 64 KiB chunks | 64 KiB | 47.3 → 48.8 MiB (+1.5 MiB) | 23 | 10 |
| Ten clients, independent ~2 MiB files, 256 KiB chunks | 256 KiB | 47.4 → 48.4 MiB (+1.1 MiB) | 23 | 10 |

Raw matrix and runtime details:
[`integrity_matrix.csv`](../../results/sprint4/integrity_matrix.csv)
and [`environment.txt`](../../results/sprint4/environment.txt).
The matrix shows bounded sampled RSS during the 50 MiB transfer, but does not
measure OS file cache, system-wide memory, LAN behavior, or production load.

## Security and interpretation limits

- SHA-256 here detects accidental or in-transit content changes when the
  expected digest is supplied. It is not encryption, authentication, or a
  defense against an attacker able to replace both payload and digest.
- For backward compatibility the server permits uploads without `sha256`;
  those uploads get size checks but cannot be reported as source-to-server
  checksum verified.
- The default maximum upload size is 1 GiB. There is no TLS, user
  authentication, authorization, or application-level download acknowledgement.
- File locks coordinate transfers within this server process; they are not a
  distributed lock across multiple server processes.
- `os.replace` is used for same-filesystem staging and publication; this is an
  atomic name replacement, not a guarantee against hardware failure or durable
  replication.
