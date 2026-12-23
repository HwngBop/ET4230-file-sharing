# ET4230 — Sổ tay hiểu hệ thống và bảo vệ đề tài

**Mã tham chiếu:** main `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`. Đọc cùng [bản đồ repo](repository-map.md), [111 câu hỏi](question-bank.md), [trang luyện tập offline](quiz.html) và [S4-04](../sprint4/benchmark-results.md).

Mục tiêu là tự suy luận từ luồng byte, trạng thái, file/lock, timer và bằng chứng. Câu trả lời mẫu chỉ là điểm xuất phát: trước khi bảo vệ cần tự chạy thao tác, chỉ được hàm xử lý và giải thích điều gì xảy ra nếu một bước thất bại. Không tài liệu nào bảo đảm đoán hết câu hỏi; cách hiểu có cấu trúc giúp xử lý câu hỏi mới. Không nhận đã tự chạy phép đo hoặc viết module của thành viên khác khi chưa có thực tế tương ứng.

Cập nhật tài liệu liên quan: [đối chiếu PR #20 và bố cục báo cáo](../sprint4/report-integration.md). Xem [giao thức và các ca lỗi](../sprint4/client-and-protocol.md) khi chuẩn bị demo.

## 1. Mở đầu trong 90 giây

“Hệ thống chia sẻ file nhị phân qua TCP/IPv4 với bốn command UPLOAD, DOWNLOAD, LIST, QUIT. TCP cung cấp luồng byte tin cậy có thứ tự nhưng không giữ ranh giới thông điệp. Vì vậy nhóm dùng JSON UTF-8 kết thúc LF cho header và đúng file_size byte cho payload. Server tạo worker theo kết nối, giới hạn số session, khóa độc quyền từng filename và ghi upload vào staging trước khi publish. Client kiểm tra completion và SHA-256, tải vào .part rồi mới rename.

Phần đo dùng perf_counter phía Client, CSV/UUID/metadata để truy vết. Runner Sprint 2 dùng READY gate chứng minh dispatch/I/O concurrent; runner Sprint 3 tách gate khỏi timing, tham số hóa số Client/chunk/repetition và phân biệt smoke với benchmark nghiệm thu. Kết quả đo lỗi vẫn được lưu và không được tính như thành công. Nhóm đã dùng dữ liệu LAN B01 để dựng 6 biểu đồ ở Sprint 4.”

Khi nói đóng góp cá nhân: chỉ đúng các file/PR phần measurement, runner/CSV/metadata, fix SHA và smoke-vs-benchmark, cùng phần narrative S4-04. Giải thích được giao diện với Server/Client/Storage do nhóm cùng phát triển. Không chỉ liệt kê tên công nghệ; nêu bug đã gặp và test bắt bug đó.

## 2. Đường đi từ ứng dụng xuống mạng

```mermaid
flowchart LR
  A["Laptop: CLI hoặc runner"] --> B["FileClient: JSON, chunk, hash, timer"]
  B --> C["TCP/IPv4: byte stream"]
  C --> D["LAN: Wi-Fi ↔ AP/switch ↔ Ethernet"]
  D --> E["FileServer: worker theo connection"]
  E --> F["FileStorage: khóa filename, staging, replace"]
```

- JSON/commands/file metadata thuộc tầng ứng dụng; TCP transport; IPv4 network; Ethernet/Wi-Fi link. Code dùng socket TCP của OS, không tự viết TCP stack.
- Server `bind(0.0.0.0,5000)` nghe mọi IPv4 interface. Client dùng IP LAN thật, không dùng 0.0.0.0. `127.0.0.1` là máy hiện tại.
- Kết nối phân biệt bởi source/destination endpoint (IP, port), nên 10 socket của một laptop có thể cùng vào Server:5000. Một laptop nhiều socket khác với 10 thiết bị Wi-Fi độc lập.
- Handshake TCP SYN/SYN-ACK/ACK khác READY ứng dụng. ACK transport không chứng minh file đã được hash/rename/fsync ở ứng dụng.
- IP literal tránh bước đổi hostname qua DNS thông thường; ARP tìm MAC next hop trên LAN IPv4. Có thể cần gateway nếu khác subnet. NAT/firewall/VLAN/AP client isolation có thể ảnh hưởng; không suy đường đi chỉ từ hostname.

**Nguồn:** [`FileServer.start/_accept_client`](../../src/server/server.py), [`FileClient._connect`](../../src/client/client.py). Lý thuyết mở rộng: [RFC 9293 — TCP](https://www.rfc-editor.org/rfc/rfc9293), [RFC 5681 — congestion control](https://www.rfc-editor.org/rfc/rfc5681), [RFC 6298 — retransmission timer](https://www.rfc-editor.org/rfc/rfc6298), [RFC 768 — UDP](https://www.rfc-editor.org/rfc/rfc768).

## 3. Luồng byte: phần phải tự vẽ được

Wire format: `[JSON object UTF-8][LF][đúng file_size bytes][JSON tiếp theo][LF]`. Header tối đa 65536 byte gồm LF; payload không có delimiter và không base64. File có thể chứa 00, FF và LF bình thường.

Giả sử một `recv` trả `{"command":"UPLOAD",...}\n` cộng hai byte đầu file: `Connection.receive_header` lấy đến LF, giữ phần sau trong bytearray; `receive_chunk` dùng byte đã buffer trước. Một header bị chia 3 lần recv cũng được ghép đủ. Một lần sendall không tương ứng một recv/segment. Nếu đổi sang đọc payload bằng sock.recv thẳng và bỏ buffer, file có thể thiếu byte hoặc session treo.

Số byte thực tế trả về mới quyết định remaining, không lấy kích thước chunk yêu cầu làm số đã nhận. File 1.000.000 byte với chunk 65536 có 15 khối đầy và 16960 byte cuối nếu luôn đọc được đủ khối; ở network các recv có thể nhỏ hơn nên số vòng thực có thể nhiều hơn 16.

**Tự làm trên giấy:** vẽ header ở 3 mảnh, payload có LF, completion đi cùng những byte payload cuối. Chỉ lúc remaining=0 mới parse header tiếp. Giải thích `receive_header` trả None khi EOF sạch khác PeerDisconnected khi EOF giữa header/payload.

**Nguồn:** [`Connection`](../../src/common/protocol.py), [`recv_exact`](../../src/common/transfer.py), `tests/test_server.py` (fragmented/coalesced frames) và `tests/test_chunk_transfer.py`.

## 4. Theo chân upload và download

```mermaid
sequenceDiagram
  participant C as Client
  participant S as Server worker
  participant D as Storage
  C->>C: Mở/hash nguồn (ngoài transfer timer)
  C->>S: UPLOAD + filename + size + SHA-256
  S->>D: Validate, locked(owner=connection_id), mở staging
  S-->>C: READY
  C->>S: Đúng size byte binary
  S->>D: Ghi/hash, so size/hash, close, replace
  S-->>C: SUCCESS + SHA-256
  C->>C: So hash, finish timer, ghi CSV
```

**UPLOAD:** Server chỉ READY sau validation/lock/staging. Sai checksum thì không publish và giữ file đích cũ. Server cho phép thiếu SHA upload để tương thích legacy; Client production luôn gửi. Vì vậy không nói “mọi request legacy đều được verify end-to-end”.

**DOWNLOAD:** Client request → Server lock/open → OK+size → binary → SUCCESS+SHA. Client ghi/hash vào `.part`, verify completion/hash rồi replace đích. Cắt mạng trước commit thì xóa part, đích cũ còn. Server SUCCESS không chứng minh Client đã ghi/rename được: protocol chưa có ACK ứng dụng sau publish phía Client.

**File nguồn đổi trong lúc đọc:** size/hash trước đó không phải snapshot filesystem có khóa toàn hệ thống. Hash khác thì Client/Server phải fail theo đường kiểm tra. Process ngoài Server có thể sửa storage mà lock manager không cản được.

**Mất completion sau khi Server đã replace:** Client chỉ biết unverified, ghi FAILED; không thể khẳng định Server chưa lưu. Exactly-once, operation dedup và resume chưa triển khai. Retry ẩn có thể đổi kết quả benchmark và có thể ghi đè file đã commit.

**Điểm code cần mở:** [`FileClient._upload/_download`](../../src/client/client.py), [`FileServer._upload/_download`](../../src/server/server.py), [`FileStorage.commit_upload`](../../src/server/storage.py).

## 5. Concurrency, GIL và khóa

Server là **bounded thread-per-connection**, một accept loop và worker theo session; command trong cùng socket tuần tự. `max_clients=10` là active session limit, khác listen backlog của OS. Idle socket vẫn chiếm slot. `SERVER_BUSY` có thể tới sau TCP connect, ở response đầu; không có welcome/version handshake.

Với CPython chuẩn, GIL hạn chế Python bytecode CPU-bound song song, nhưng blocking I/O có thể nhả GIL; nhiều worker vẫn phục vụ được I/O concurrent. Không lấy số thread làm bằng chứng CPU scaling hoặc wire-level packet overlap. Nếu cần giải thích hashing/GIL, phân biệt thư viện native và kích thước buffer; chưa đo CPU thì không kết luận bottleneck chắc chắn.

`FileLockManager` có `_guard` cho thao tác dictionary ngắn; quyền độc quyền filename được ghi bằng token/owner. `locked` không giữ mutex `_guard` suốt transfer. Hai tên khác không bị guard tuần tự hóa; hai thao tác cùng tên (kể cả hai download) sẽ FILE_BUSY, không có reader-writer sharing. Token tránh finally cũ nhả nhầm lock mới; owner để release_all khi session kết thúc. Đây không phải login hay authorization.

`finally` và context manager nhả lock/xóa staging trên lỗi có thể xử lý. Kill cứng/mất điện không bảo đảm finally chạy; startup cleanup dọn part còn lại. Không chạy hai Server cùng staging directory rồi coi in-process locks là lock liên tiến trình.

Shutdown đặt stopping, đóng listener, shutdown active sockets để unblock, join các worker khác current thread với timeout. Daemon chỉ là một thuộc tính, không thay cleanup.

**Giới hạn đọc từ code:** reject SERVER_BUSY có drain bounded trong accept path; nhiều reject có thể làm chậm accept. Worker.start lỗi được cleanup rồi raise, có thể kết thúc serve loop. Đây là khả năng cần test nếu mở rộng stress; chưa phải kết luận đã quan sát trong benchmark.

**Nguồn:** [`FileServer`](../../src/server/server.py), [`FileLockManager`, `locked`, `release_all`](../../src/server/storage.py), `tests/test_server_concurrent.py`, `tests/test_storage_concurrency.py`, `tests/test_server_file_busy.py`.

## 6. Integrity, nguyên tử và độ bền: ba khái niệm khác nhau

| Khái niệm | Repo làm gì | Không suy diễn thêm |
| --- | --- | --- |
| Byte completeness | Đọc/ghi đúng size với remaining | Cùng size chưa chắc cùng nội dung |
| Integrity | SHA-256 streaming, đối chiếu expected và completion | SHA không mã hóa, không xác thực, không chống MITM nếu kẻ tấn công thay cả file/hash |
| Atomic publication | Staging/part rồi replace đích | Không bảo đảm durable sau mất điện |
| Version reproducibility | Full SHA Client vs metadata Server, clean trees cho benchmark | Metadata snapshot không attestation tiến trình từ xa |

**Chi tiết dễ trả lời sai:** `UploadSession.commit` có fsync, nhưng production `FileServer._upload` dùng `create_upload`/`commit_upload` riêng, không gọi UploadSession đó. Không tìm một dòng fsync ở module rồi gán nó cho luồng đo thực. Tương tự `common.transfer` là helper có test, production Client/Server có vòng lặp truyền riêng. `scripts/smoke_test.py` giữ payload trong RAM; production dùng chunk streaming.

Validate filename chặn path separators, tên reserved Windows, symlink, target không regular, dấu điều khiển, độ dài UTF-8. Giảm path traversal nhưng không phải sandbox chống mọi process ngoài can thiệp. Hiện chưa có TLS, authentication, authorization, resume hoặc exactly-once API.

## 7. Phân loại lỗi và chẩn đoán

- `FILE_BUSY`, `FILE_NOT_FOUND`, input validation và remote upload checksum mismatch là recoverable theo Client contract. Không gửi payload sau ERROR thay READY.
- `SERVER_BUSY`, malformed/oversized header, timeout, incomplete/I/O và unknown code: fatal/drop, cần connect lại. Lỗi checksum do Client tự phát hiện có thể đóng phiên theo nhánh xử lý; không gộp mọi lỗi checksum thành cùng một recovery policy.
- Khi đang gửi binary, không chèn JSON ERROR giữa payload. Đóng kết nối/log, để receiver fail do không đủ byte/completion. `sending_payload` bảo vệ điều này phía Server.
- `checksum_match=true/false/unknown` là ba trạng thái khác nhau. Thiếu checksum chưa chứng minh payload sai; chỉ là không verify được.
- Socket timeout là ngưỡng từng I/O/inactivity, không phải thời gian tối đa toàn file. Transfer dài hơn 30 giây có thể vẫn thành công khi I/O đều tiến triển.
- Refused: kiểm tra LISTENING/IP/port. Timeout: kiểm tra route/firewall/peer stall. Ping fail không đủ kết luận TCP fail; ping pass không xác nhận port 5000 mở. Dùng `Test-NetConnection` và response ứng dụng.

**Nguồn:** [`ServerError`, `label_error`, `run_safely`](../../src/client/client.py), [`_send_error`](../../src/server/server.py). Test real-server có proxy cắt upload/download: [`tests/test_client_real_server.py`](../../tests/test_client_real_server.py).

## 8. Measurement và hai kiểu runner

`throughput_mbps = B×8/(t×1.000.000)`; B byte, t giây. `perf_counter` đo duration; UTC timestamp cho truy vết ngày giờ. Không so perf_counter tuyệt đối giữa hai host.

Timer thành công bắt đầu trước request và kết thúc sau completion/checksum/rename download. Bao gồm header, wait tự nhiên, I/O và hash streaming; loại source hashing upload trước request, connection, metadata, start barrier, CSV và print sau đo. Đây là application completion throughput, không phải PHY/link rate và không có durable write guarantee.

| Runner | Mục đích | Đồng bộ | Đọc kết quả |
| --- | --- | --- | --- |
| Sprint 1 baseline | Một Client, chunk 64 KiB | Tuần tự | Metadata và CSV baseline |
| Sprint 2 concurrent | Chứng minh dispatch/I/O overlap | Start barrier + first-upload READY gate | READY trước payload, giao chung dương; first upload time gồm gate wait |
| Sprint 3 benchmark | Đo theo cấu hình/repetitions | Đồng bộ trước băm nguồn, không chờ thêm sau READY | Timer cùng định nghĩa completion, raw/summary theo mode |

READY gate đòi mọi worker nhận READY trước payload đầu, rồi các cửa sổ sau READY/release tới completion overlap. Server tuần tự có thể nhiều socket queued nhưng không pass bằng việc CONNECTED. Gate không chứng minh CPU hoặc gói tin song song, cũng có thể fail nếu file quá nhỏ để có overlap dương.

Sprint 3 raw có run_id/experiment_id/scenario_id/repetition_index/session/environment, source size, transferred bytes đã verify, Client chunk, C, direction, commit, mode, checksum/status/error/validation_error. Mỗi worker một CSV; parent hợp nhất sau pool. Logger lịch sử không tự hỗ trợ multiwriter.

## 9. Smoke, benchmark, cùng commit và PASS thật sự

LAN preflight đòi full 40-character commit SHA Client với metadata Server khớp; thiếu/sai thì exit 2 trước worker. Đây là commit Git SHA-1 trong repo hiện tại, khác SHA-256 file 64 hex ký tự. Cùng commit nhưng dirty source chưa đủ; official mode đòi clean và Python 3.11 cả hai đầu. Output ngoài checkout tránh dirty do file phát sinh.

`--mode smoke`: correctness, có thể một repetition/config rút gọn; summary `smoke_only`, `acceptance_status=NOT_APPLICABLE`. `--mode benchmark`: LAN Client Wi-Fi ↔ Server Ethernet, Server=65536, đủ các mức C/chunk/size, >=5 repeats, cả hai hướng. Benchmark dataset PASS vẫn không thay review hoặc test Windows. Những log lịch sử thiếu mode giữ nguyên scope đã công bố, không thêm nhãn bằng tay.

`validate_row` không chỉ kiểm tra công thức Mbps; còn so fixture size/config/identity, UUID/timezone, finite rate/time và checksum. Size+Mbps cùng bị sửa vẫn bị so với fixture bắt được. Duplicate UUID fail. Một row status SUCCESS nhưng validation_error không rỗng không được đưa vào successful stats. Summary grouping dùng planned config để row hỏng không “chuyển nhóm” rồi làm biến mất lỗi.

**Nguồn:** [`verify_commits`, `validate_acceptance_config`, `validate_row`, `summarize`](../../scripts/run_benchmark.py), [`tests/test_benchmark_runner.py`](../../tests/test_benchmark_runner.py).

## 10. Thống kê phải bảo vệ được

27 config =3 C×3 chunk×3 size; 54 config-direction groups; R=5 →135 session repetitions. Planned transfers toàn campaign=1440. Mỗi group có n_planned=R×C; 10 Client×5 repeats=50 transfer rows, **5 repetition clusters**, không phải 50 independent repeats. Session mới không tự chứng minh các repetitions độc lập thống kê nếu còn cache/order/network drift. Ghi R observed/complete, successes/failures/invalid/missing.

Mean/median/sample std trên valid SUCCESS rates là mô tả có điều kiện thành công. Report error rate cạnh chúng; missing phải báo completeness riêng. n=0 không có estimate, n=1 sample std NA. Không zero-fill failed throughput rồi gọi mean success, không drop fail/row thiếu mà báo 100% success.

Runner hiện `summarize` tính per-transfer statistics. Bộ phân tích tính trung bình từng phiên trước khi vẽ và dùng SD mẫu giữa các phiên. Không lấy std qua tất cả worker rồi gọi std qua 5 repetitions. CI cần phương pháp hợp clustering, giả định rõ ràng và được review; không tự dùng n=50 làm uncertainty quá nhỏ. Năm repeats không bảo đảm distribution normal hay significance.

### Ba bài tính minh họa, không phải dữ liệu đo

1. 10.000.000 byte/2 s =5 MB/s =40 Mbps. 1 MiB/1 s =8,388608 Mbps. Đổi nhầm MB/MiB sẽ làm sai numerator.
2. Rates giả định 10/20/30 Mbps: mean=20, median=20, sample std=10 Mbps. Std không phải error bar CI mặc định.
3. Hai Client giả định cùng bắt đầu, mỗi file1 MB, durations0,1/0,2 s: individual80/40 Mbps, mean60; total verified bytes2 MB qua common window0,2 s →aggregate80 Mbps, không phải120. Mô hình đơn giản bỏ setup chỉ để hiểu phép chia, không điền vào benchmark.

Đối với runner thật, makespan bao gồm connect/hash/barrier/transfer/quit/worker cleanup nên phải dùng đúng định nghĩa. Tổng upload+download bytes/makespan là combined goodput của **mixed workload**; không so với link speed một chiều. Per-direction active makespan chưa có monotonic intervals trong raw benchmark; không suy nó từ durations rời rạc hoặc đồng hồ hai host.

## 11. Diễn giải khi có dữ liệu và khi chưa có

S4-04 hiện có [kết quả LAN bàn giao](../sprint4/benchmark-results.md): 1.440 SUCCESS, 135 session, 27 cấu hình × 2 hướng, R=5; summary khớp. Với 50 MB/256 KiB, per-client upload giảm 270,588→60,554→31,422 Mbps khi C=1→5→10, trong khi combined batch goodput là 212,761→266,886→262,615 Mbps. Đây là cơ sở nói tài nguyên chia sẻ gần plateau, chưa xác nhận nghẽn ở Wi-Fi/CPU/disk. Combined dùng verified bytes hai chiều/full repetition makespan, không sum Mbps. Ở 50 MB/256 KiB, 5 kết nối có trung bình cao hơn nhưng 10 kết nối có trung vị cao hơn (270,764 so với 269,101 Mbps). Với 5 phiên mỗi cấu hình, chưa thể khẳng định mức nào tốt hơn một cách ổn định. Smoke 288 transfers thành công trong snapshot cũ là functional/loopback evidence, không phải 5 repeats LAN. Test count là số assertion cases được chạy, không sample size benchmark. Log Windows Python3.12 nếu có không thay yêu cầu Python3.11.

Với B01, truy từ hình đến cấu hình, phiên, mã lượt, môi trường và commit. Axes/caption có units, n/R, error bars định nghĩa, error rate, method và provenance. CN21-24 làm pipeline; S4-04 dùng output đã review và diễn giải, không viết một pipeline khác.

Các confounders phải nhận diện: Wi-Fi airtime/RSSI/AP/rate adaptation, upload prehash và cache, download ngay sau upload, file order sắp chữ (10MB có thể trước1MB), thermal/background drift, disk/cache/hashCPU, OS socket windows và TCP slow start. Nhiều giả thuyết đều có thể hợp một throughput thấp; cần counters/pcap/đổi một yếu tố có kiểm soát để quy nguyên nhân. Không bảo đảm 256KiB luôn tốt hơn16KiB hoặc10 Client tăng throughput10 lần.

## 12. Bài thực hành để trả lời bằng hiểu biết

Dùng thư mục thử nghiệm riêng, xem [runbook](../sprint3-benchmark-runbook.md) cho LAN; không tự chạy ma trận nhiều GB khi chỉ cần minh họa. Không xóa storage đang dùng.

1. **Byte stream:** mở `tests/test_server.py`, tìm test fragmented header và payload+next request trong một write. Trước khi chạy, vẽ buffer/remaining sau từng lần đọc.
2. **Integrity:** mở `tests/test_integrity.py`; dự đoán file đích cũ có còn khi hash sai; chỉ đúng finally/context manager làm việc đó.
3. **Concurrency:** mở `tests/test_concurrent_runner.py`; giải thích vì sao fixture Server tuần tự fail gate dù socket đã connect. Phân biệt clock của evidence với wall timestamp.
4. **Version/mode:** mở `tests/test_benchmark_runner.py`; giải thích mismatch/missing SHA phải dừng trước factory, và vì sao smoke PASS có acceptance_status NOT_APPLICABLE.
5. **Calculation:** tự tính1440 transfers, n=50/R=5 và aggregate ví dụ ở trên. Chỉ ra denominator nào sẽ sai nếu bỏ failed/missing.
6. **Bảo vệ đóng góp:** mở một hàm runner, một regression test, một raw row và metadata tương ứng; diễn giải được mà không đọc nguyên văn đáp án.

PowerShell từ gốc repo, Python3.11 môi trường nhóm đã chuẩn bị:

```powershell
conda activate et4230
$env:PYTHONPATH = "src"
python -m pytest -q tests/test_chunk_transfer.py tests/test_integrity.py
python -m pytest -q tests/test_benchmark_runner.py
```

Các lệnh này minh họa cách tự kiểm tra, không có nghĩa đã chạy trên máy Windows của người đọc. Log hiện có phải được diễn giải theo OS/Python/commit thực của nó.

## 13. Cách trả lời câu hỏi lạ và lộ trình ôn

Khung trả lời: **tầng/endpoint → trạng thái trước/sau → ownership byte/file/lock → timer → bằng chứng → giới hạn**. Ví dụ “mất điện sau replace trước SUCCESS”: transport không giúp xác nhận commit; Client chưa verified nên fail, Server có thể đã có đích; không durable guarantee hay exactly-once. Nêu phép kiểm thử hoặc cơ chế cần thêm thay vì đoán một đáp án chắc chắn.

Lộ trình: (1) giải thích protocol và upload/download không nhìn tài liệu; (2) mở code chỉ buffer/lock/finally/start/end; (3) tự làm bài tính và phản biện statistical n; (4) luyện câu hỏi random và follow-up; (5) demo ngắn có checksum/raw/metadata, nói đúng phạm vi evidence. Trong quiz, tự chấm0 nếu chưa giải thích được,1 nếu đúng ý nhưng chưa dẫn chứng,2 nếu có thể giải thích, mở code và xử lý follow-up. Điểm tự chấm không chứng nhận kiến thức; câu chưa chắc đưa vào danh sách ôn lại.

**Các câu không được nói quá evidence:** “Server v1.1 trong tài liệu cũ tuần tự nên main vẫn tuần tự”; “cùng SHA chứng minh tiến trình Server từ xa”; “đủ byte là đúng file”; “Server SUCCESS nghĩa Client đã lưu bền”; “hash là mã hóa”; “một chunk là một packet”; “10 sockets là10 host”; “50 transfers là50 independent repeats”; “sum Mbps là aggregate”; “236 pytest là benchmark nghiệm thu”.

## 14. Đọc sáu hình B01

Mỗi điểm phải nêu số kết nối, dung lượng, bộ đệm và chiều truyền. Biểu đồ 1–3 lấy tốc độ từng chiều. Biểu đồ 4 dùng tổng byte đã xác minh hai chiều chia thời gian chung. Biểu đồ 5 đo thời gian phiên theo giây. Biểu đồ 6 ghi cả số lỗi và mẫu số.

Ở một kết nối, 50 MB, khi đổi bộ đệm laptop từ 16 lên 256 KiB, tải lên tăng 91,8% nhưng tải xuống vẫn quanh 181–183 Mbps. Máy chủ gửi với bộ đệm cố định 64 KiB. Chưa đo riêng giới hạn CPU, Wi-Fi hay đĩa. Ở 1 MB và 64 KiB, chỉ 48,12% thời gian phiên trung bình nằm trong hai lượt. Xem [cách tính và bảng so sánh hai chiều](../sprint4/benchmark-results.md).

Trong S3, các worker đồng bộ trước bước băm nguồn. Thời gian băm nằm ngoài đồng hồ tải lên nhưng trong thời gian phiên. Tránh khẳng định mọi request phát ra cùng thời điểm. Quan sát 0 lỗi trong B01 không xác nhận độ tin cậy khi mất kết nối, tranh khóa hoặc mất điện.
