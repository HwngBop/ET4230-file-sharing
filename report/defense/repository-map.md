# Bản đồ repo và bằng chứng bảo vệ

Snapshot: `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`. [Inventory](source-inventory.json) kiểm kê byte/hash của toàn bộ file tracked ở commit này, kèm các định nghĩa AST Python, heading tài liệu và số row CSV. Không bao gồm code/tài liệu chưa merge của nhánh khác như production main.

## Đường thực thi cần nắm

| File | Phần cần giải thích | Điểm dễ hiểu nhầm |
| --- | --- | --- |
| [protocol.py](../../src/common/protocol.py) | Connection.buffer, header+LF, bounded parse, receive_chunk | TCP không giữ write boundary; buffer dư không được bỏ |
| [client.py](../../src/client/client.py) | exclusive, connect/error, _upload, _download, measured_transfer, CLI | Một instance không dùng đồng thời; connect không có version handshake; rename sau verify |
| [server.py](../../src/server/server.py) | start/accept/admission, worker, command dispatch, upload/download, shutdown | Thread theo connection; max_clients khác backlog; SUCCESS endpoint khác nhau |
| [storage.py](../../src/server/storage.py) | validation, _locks/token/owner, locked, staging/replace, release_all | Chỉ lock trong process; DownloadHandle/UploadSession là API có sẵn nhưng production dùng đường with locked riêng |
| [config.py](../../src/server/config.py), [server.json](../../configs/server.json) | Default, JSON path resolution, CLI override, bounds | Server chunk int1..1048576, mặc định65536, official giữ64KiB; không suy mọi giá trị là mức benchmark |
| [logging_config.py](../../src/server/logging_config.py) | JSON Lines event metadata và timestamp | Log SUCCESS không thay verification cuối phía Client |
| [measurement.py](../../src/common/measurement.py) | start/end, UUID, SUCCESS/FAILED, Mbps | Duration khác UTC timestamp; throughput FAILED trống |
| [csv_logger.py](../../src/common/csv_logger.py) | Append, schema check, single writer | Thread-safe không có sẵn cho shared file |
| [environment.py](../../src/common/environment.py) | OS-visible hardware, commit/dirty, snapshots | Không probe được hardware/commit tiến trình Server từ xa |
| [transfer.py](../../src/common/transfer.py) | recv_exact, send/receive helpers, checksum comparison | Không gán mọi kiểm tra helper cho loop production có implementation riêng |
| [run_baseline.py](../../scripts/run_baseline.py) | Một Client, chuẩn64KiB, metadata, fixture exact bytes | Baseline cũ giữ nguyên, không trộn schema mới |
| [run_concurrent.py](../../scripts/run_concurrent.py) | WorkerClient hook READY, ReadyGate.evidence, per-worker CSV | First upload time gồm gate, không so throughput như baseline không gate |
| [run_benchmark.py](../../scripts/run_benchmark.py) | verify_commits, acceptance preflight, start barrier, validate_row, summarize | Smoke PASS không nghiệm thu; summary stats per-transfer chưa phải aggregate pipeline |
| [generate_test_files.py](../../scripts/generate_test_files.py) | Deterministic fixture, decimal MB, no overwrite mặc định | Seed/chunk tạo file không phải TCP packet size |
| [collect_environment.py](../../scripts/collect_environment.py) | Thu trên mỗi host, merge/archive | Không copy hardware laptop làm PC |
| [smoke_test.py](../../scripts/smoke_test.py) | Protocol smoke, byte/hash checks | Giữ payload trong RAM; không phải benchmark runner đầy đủ |

## Toàn bộ nhóm test

| File | Bằng chứng/giới hạn chính |
| --- | --- |
| [test_server.py](../../tests/test_server.py) | Binary/rỗng, frame split/gộp, payload+request trong cùng write, validation, timeout/I/O/log, config |
| [test_integrity.py](../../tests/test_integrity.py) | SHA, legacy request thiếu SHA, mismatch không ghi đè, header bounds |
| [test_chunk_transfer.py](../../tests/test_chunk_transfer.py) | Helper buffering/partial recv, hash/chunk, loại file và interruption |
| [test_transfer_review.py](../../tests/test_transfer_review.py) | Invalid hash, giữ target cũ, send đúng declared size và atomic helper receive |
| [test_client_reliability.py](../../tests/test_client_reliability.py) | Recoverable/fatal, không payload sau ERROR, incomplete/malformed checksum, .part, reconnect và timeout |
| [test_client_real_server.py](../../tests/test_client_real_server.py) | Server/Storage thật, proxy cắt luồng, SERVER_BUSY/FILE_BUSY và hồi quy |
| [test_client_runner_compat.py](../../tests/test_client_runner_compat.py) | Keyword API, WorkerClient gate hook, failed rows và không thành success giả |
| [test_client_timeout_label.py](../../tests/test_client_timeout_label.py) | Timeout trong console/CSV dùng instance config |
| [test_client_chunk_size.py](../../tests/test_client_chunk_size.py) | CLI/API Client chunks, spy read/send/recv, nonaligned và old file preservation |
| [test_server_concurrent.py](../../tests/test_server_concurrent.py) | Many sessions, idle không chặn, bounded admission, shutdown, logs và lock regression |
| [test_server_file_busy.py](../../tests/test_server_file_busy.py) | Same filename busy, file khác không chặn, disconnect nhả lock |
| [test_storage_concurrency.py](../../tests/test_storage_concurrency.py) | Storage API, stress locks/token, checksum/size, abort/release/staging startup |
| [test_server_chunk_benchmark.py](../../tests/test_server_chunk_benchmark.py) | Spy data path chunks, asymmetric/nonaligned/empty sizes, concurrency, invalid configs, regression |
| [test_measurement.py](../../tests/test_measurement.py) | Timer bounds, formula, UUID/schema, metadata/generator, real transfer CSV, fail/checksum |
| [test_concurrent_runner.py](../../tests/test_concurrent_runner.py) |1/5/10, negative sequential control, overlap, bad CSV, failure isolation, baseline sentinel |
| [test_benchmark_runner.py](../../tests/test_benchmark_runner.py) | Matrix/repeats, modes/commit gate, invalid metrics/config/UUID, timing và error accounting |
| [test_sprint3_integrity.py](../../tests/test_sprint3_integrity.py) | Production TCP, nonaligned ~1/10/50MiB, concurrent/same-name, interruption, sampled RSS/worker/part; combined process RSS và observational only |

Tên test/định nghĩa AST không phải số case pytest: parametrization/subTest/discovery làm hai cách đếm khác nhau. PASS chỉ bao phủ scenario/assertions đã chạy ở code/environment đó; không chứng minh hết mọi input hoặc performance/production security.

## Tài liệu cũ và nguồn ưu tiên

- [protocol.md](../protocol.md) và [server-guide.md](../server-guide.md) có mô tả Server tuần tự thuộc bản Sprint1. Main hiện có worker concurrent; phần framing vẫn cần đối chiếu theo code. Không đọc một câu lịch sử rồi kết luận current main tuần tự.
- [measurement-guide.md](../measurement-guide.md) mô tả baseline; [client-guide.md](../client-guide.md) cập nhật S2/S3; [concurrent-csv-validation.md](../concurrent-csv-validation.md) ghi bugfix CSV.
- [sprint2-test-plan.md](../sprint2-test-plan.md), [sprint2-verification.md](../sprint2-verification.md) và results/sprint2-samples chứa scope loopback/gate.
- [sprint3-server-configuration.md](../sprint3-server-configuration.md) mô tả khả năng Server chunk bất đối xứng; [runbook](../sprint3-benchmark-runbook.md) mới là thiết kế benchmark chính thức Server64KiB/Client sweep theo contract.
- README và runbook chứa các cập nhật có ngày/commit lịch sử. “230 PASS Linux” và “236 PASS” từ tài liệu nhánh Server không tự biến thành Windows3.11/LAN evidence.

## Dữ liệu và dependency

results/sprint2-samples có CSV/session/environment/summary/runner logs cho1/5/10 trên loopback; results/sprint3/samples có smoke/metadata/verification manifests, không phải raw LAN acceptance. results/sprint3/server-regression có log Server chức năng trên Windows/Python3.12.6. Không sửa các raw/log này để tạo repetition hoặc mode mới.

Sau đợt đo, nhóm đã bổ sung [kiến trúc Server](../sprint4/server-and-architecture.md), [giao thức phía Client](../sprint4/client-and-protocol.md), [kiểm thử toàn vẹn](../sprint4/integrity-and-faults.md) và [dữ liệu LAN kèm cách dựng biểu đồ](../../results/sprint4/official/README.md) vào `main`. Danh mục ở trên chỉ phản ánh phiên bản dùng khi đo.

## Bổ sung sau khi nhận dữ liệu Sprint 4

| Đường dẫn | Cách kiểm tra |
| --- | --- |
| scripts/audit_worker_evidence.py | Đối chiếu ZIP gốc với 720 cặp nhật ký, không thêm dòng vào mẫu |
| scripts/analyze_benchmark.py | Kiểm 1.440 lượt, 54 nhóm và tạo sáu biểu đồ |
| tests/test_benchmark_analysis.py | Thử dữ liệu thiếu, sai checksum, lỗi trước khi bấm giờ và thiếu mẫu |
| scripts/build_final_report.py | Dựng hai bản Word từ mẫu và bảng số liệu |
| scripts/build_defense_materials.py | Sinh Markdown và quiz từ ngân hàng câu hỏi |
| tests/test_sprint4_integrity_faults.py | Phân biệt test của begin_upload với đường Server dùng create_upload và commit_upload |
