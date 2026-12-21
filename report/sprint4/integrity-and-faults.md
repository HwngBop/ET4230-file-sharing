# Sprint 4 — Integrity, Fault Handling, and Evidence

## Mainline validation

This work is based on `origin/main` at `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`.
The 54 new Sprint 4 cases were added without replacing any existing mainline
tests, including `tests/test_benchmark_runner.py`.

Validated on Windows with Python **3.11.9** and pytest **8.4.2**:

```powershell
python -m pytest --collect-only -q
python -m pytest -q
```

- Collection: **290 tests**, including the benchmark-runner and Sprint 4 tests;
  [collection log](../../results/sprint4/pytest-collection.txt).
- Full suite: **290 passed**;
  [final regression log](../../results/sprint4/pytest-regression.txt).
- Integrity/server/storage selection: **105 passed**;
  [targeted log](../../results/sprint4/pytest-integrity.txt).

The first full-suite attempt had one failure in
`test_production_server_chunks_and_metadata[16384]`: its benchmark runner
returned exit code 1. That test passed in isolation and the second full-suite
run passed all 290 tests. Both the first attempt and isolated retry are retained
in [`pytest-regression-first-run.txt`](../../results/sprint4/pytest-regression-first-run.txt)
and [`pytest-benchmark-isolated.txt`](../../results/sprint4/pytest-benchmark-isolated.txt)
so the transient failure is visible. The collected names include the mainline
[`test_benchmark_runner.py`](../../tests/test_benchmark_runner.py) and the
new [`test_sprint4_integrity_faults.py`](../../tests/test_sprint4_integrity_faults.py).

The all-suite pytest command includes the repository's existing **loopback**
benchmark-runner regression tests. The LAN B01 run with 1,440 transfers was not
started or repeated.

## Integrity and failure behavior

| Case | Expected and tested behavior |
| --- | --- |
| Correct size and SHA-256 | Stream into `.uploads/*.part`; on the expected byte count and matching SHA-256, atomically publish with `os.replace`, release the lock, and return `SUCCESS`. |
| SHA-256 mismatch | Once all declared bytes are received, remove `.part`, preserve any old target, release the lock, and return `ERROR/CHECKSUM_MISMATCH`. The server session remains usable for a retry. |
| Interrupted upload or timeout | Remove `.part`, preserve any old target, release the lock, and close the connection. The client must reconnect. |
| `FILE_BUSY` | A conflicting same-name operation gets `FILE_BUSY` before `READY`; independent filenames do not block one another. |
| `SERVER_BUSY` | A connection over the configured client limit receives `SERVER_BUSY`; the client does not send an upload payload on that connection. |

Focused source tests from `main`:

- [`test_sha_mismatch_does_not_overwrite_old_file`](../../tests/test_integrity.py#L82)
- [`test_partial_upload_preserves_original_and_cleans_temporary_file`](../../tests/test_server.py#L155)
- [`test_timeout_cleans_partial_upload_and_accepts_next_client`](../../tests/test_server.py#L204)

Additional size, checksum, cleanup, atomic-replace retry, locking, busy-client,
and server fault cases across 16/64/256 KiB chunks:
[`test_sprint4_integrity_faults.py`](../../tests/test_sprint4_integrity_faults.py).

## Frame 05 deliverables

The black-and-white upload flow follows the frame brief:

- [Open Frame 05 in FigJam](https://www.figma.com/board/P0JyEaOoCI9yPbtre1miL0/?node-id=57-293)
- [SVG source](./frame-05-integrity-flow.svg)
- [PNG export at 2x](./frame-05-integrity-flow@2x.png)
- [CN21-36 Jira task](https://operationsystem20252.atlassian.net/browse/CN21-36)

The Vietnamese 2x PNG is placed in section 05 of the shared FigJam board. The
SVG source and PNG export are included here and ready to attach to CN21-36. They
show the distinct recoverable checksum-mismatch path and reconnect-required
interruption path, cite the integrity/timeout tests, and label fault tests as
separate from the 1,440-transfer LAN B01 benchmark.

## RSS and thread observations

These are the observations from the **same Python 3.11.9 full-suite rerun** as
the regression log. The source rows and environment are preserved alongside
the report in [`integrity_matrix.csv`](../../results/sprint4/integrity_matrix.csv)
and [`environment.txt`](../../results/sprint4/environment.txt). `rss_delta_mb`
below is copied directly from the CSV; the displayed base and peak values were
rounded independently.

| Case | Chunk | RSS base → peak | RSS delta from CSV |
| --- | ---: | ---: | ---: |
| TC01 — one client, 50 MiB + 12,345 bytes | 16 KiB | 46.4 → 46.5 MiB | 0.1 MiB |
| TC01 — one client, 50 MiB + 12,345 bytes | 64 KiB | 46.4 → 46.4 MiB | 0.1 MiB |
| TC01 — one client, 50 MiB + 12,345 bytes | 256 KiB | 46.0 → 47.1 MiB | 1.1 MiB |
| TC02/TC05 — ten clients, ~2 MiB each | 16 KiB | 46.1 → 47.2 MiB | 1.0 MiB |
| TC02/TC05 — ten clients, ~2 MiB each | 64 KiB | 46.7 → 47.8 MiB | 1.1 MiB |
| TC02/TC05 — ten clients, ~2 MiB each | 256 KiB | 47.4 → 50.9 MiB | 3.6 MiB |

RSS and Python threads were sampled every 20 ms. Client, server, workers, and
sampler run in one loopback process; RSS and `threading.active_count()` are
therefore combined client+server observations, **not server-only** measurements.
`FileServer.active_workers` is sampled separately. Short-lived peaks can be
missed. These observations are not a production or LAN capacity guarantee.

SHA-256 verifies content integrity when a trusted expected digest is supplied;
it is not encryption or sender authentication. Legacy uploads without a digest
remain accepted for compatibility and cannot claim source-to-server checksum
verification. This work does not add TLS or distributed locking.
