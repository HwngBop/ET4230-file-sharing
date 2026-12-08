# Sprint 3 — Integrity, Storage, and Resource Results

## Scope and method

This is a storage/IO regression matrix over the existing `FileServer`; no server
or benchmark-runner data path was changed. The test generates deterministic
pseudo-random bytes into temporary files in 64 KiB pieces, then streams uploads,
downloads, and hashes. The 50 MiB case is 52,441,145 bytes (50 MiB + 12,345),
so it is deliberately not chunk-aligned and is never constructed as one
in-memory payload.

Run from the repository root in Windows PowerShell:

```powershell
$python = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
$env:PYTHONPATH = "src"
& $python -m unittest tests.test_sprint3_integrity tests.test_storage_concurrency -v
& $python -m unittest discover -s tests -v
```

The integrity test writes lightweight evidence to
[`results/sprint3/integrity/integrity_matrix.csv`](../results/sprint3/integrity/integrity_matrix.csv)
and [`results/sprint3/integrity/environment.txt`](../results/sprint3/integrity/environment.txt).
The complete Python 3.11 run is captured in
[`results/sprint3/integrity/python311-full-suite.log`](../results/sprint3/integrity/python311-full-suite.log).
Fixtures and downloaded `.bin` files live in temporary directories and are
deleted after each test.

## Test outcomes

| Case | Matrix | Result |
| --- | --- | --- |
| TC01 — SHA-256 and exact bytes | 16/64/256 KiB × 1/10/50 MiB + non-alignment | 9/9 PASS |
| TC02 — independent filenames | 16/64/256 KiB × 1/5/10 clients | 9/9 PASS; no cross-file `FILE_BUSY` |
| TC03 — same-name contention | 2-client busy/retry and 10-client retry contention, each chunk size | 6/6 PASS |
| TC04 — invalid/interrupted upload | checksum mismatch and disconnect, each chunk size | 3/3 PASS; old file preserved and staging cleared |
| Storage locking/cleanup regression | `test_storage_concurrency.py` | 24 tests PASS, including `release_all`, stale token safety, orphan `.part` cleanup, and retry |

TC01 checks the source, committed server file, and downloaded file hashes, then
also compares source/server/download bytes exactly. The invalid checksum case
must return `ERROR/CHECKSUM_MISMATCH`; no upload success is accepted without the
expected digest. `SHA-256` is used only for integrity verification, not
encryption.

The existing server/client regression tests additionally cover the atomic
upload/download failure paths (preserving the prior complete destination on an
interrupted or mismatched transfer). They passed in the full-suite run.

## Resource measurement

The recorded environment is Windows 10 build 19045, 64-bit Python 3.11.9.
Python was installed for the current user at
`%LOCALAPPDATA%\Programs\Python\Python311` and was not added to `PATH`.
RSS was sampled from the current process with Windows `GetProcessMemoryInfo`
(`WorkingSetSize`, via `ctypes`; no `psutil` dependency required). Sampling
interval is 20 ms. The same process hosts the loopback test client and server,
so these are not standalone server-only measurements. Python thread count uses
`threading.active_count()`; server workers are sampled from
`FileServer.active_workers`. The staging count is the number of `*.part` files
visible under `.uploads` at each sample. Short-lived peaks can be missed by
20 ms sampling, especially for temporary files and brief worker lifetimes.

| Scenario | Chunk | RSS base → peak (delta) | Peak Python threads | Sampled peak server workers | Sampled peak `.part` |
| --- | ---: | ---: | ---: | ---: | ---: |
| TC01, 50 MiB + 12,345 bytes, one client | 16 KiB | 29.3 → 29.4 MiB (+0.1 MiB) | 4 | 1 | 1 |
| TC01, 50 MiB + 12,345 bytes, one client | 64 KiB | 29.4 → 29.5 MiB (+0.1 MiB) | 4 | 1 | 1 |
| TC01, 50 MiB + 12,345 bytes, one client | 256 KiB | 29.9 → 30.5 MiB (+0.7 MiB) | 4 | 1 | 1 |
| TC02, ten clients, per-client ~2 MiB | 16 KiB | 29.8 → 30.9 MiB (+1.1 MiB) | 23 | 10 | 10 |
| TC02, ten clients, per-client ~2 MiB | 64 KiB | 30.1 → 32.4 MiB (+2.3 MiB) | 23 | 10 | 0 |
| TC02, ten clients, per-client ~2 MiB | 256 KiB | 30.4 → 34.0 MiB (+3.6 MiB) | 17 | 7 | 5 |

These are observed samples, not capacity guarantees. The test's streaming
implementation and small measured RSS deltas provide evidence against loading
the whole 50 MiB fixture into this process, but do not measure OS file cache,
system-wide memory, or production/LAN load.

## Validation and limitations

- Targeted integrity plus storage-lock tests: **30 tests PASS** on Python 3.11.9.
- Full `unittest` discovery on Python 3.11.9: **182/182 PASS**. The Windows
  path assertion in `test_server.ConfigTests.test_cli_overrides_json_and_resolves_paths`
  now compares resolved paths, avoiding false failures between equivalent
  `C:\Users\Administrator\...` and `C:\Users\ADMINI~1\...` spellings.
- The measurements use loopback on one Windows machine, not two physical
  machines or LAN. They are integrity/resource evidence only, not throughput
  benchmark results. No performance optimization is proposed because this
  evidence does not establish a bottleneck or regression.
