# S4-04 — Kết quả benchmark và diễn giải thống kê

**Trạng thái: DRAFT — BLOCKED_BY_CN21-24_AND_CN21-25.**

Nguồn mã đối chiếu: main `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`. Bản này chuẩn bị phần trình bày S4-04; chưa phải báo cáo kết quả hiệu năng cuối. Tại snapshot này chưa thấy raw benchmark LAN chính thức được audit (CN21-25) hoặc script phân tích/processed CSV/plots đã review (CN21-24). Không thay thế hai dependency bằng một pipeline khác trong S4-04.

## 1. Câu hỏi nghiên cứu và trạng thái bằng chứng

Câu hỏi: với Server cố định 64 KiB, thay đổi chunk Client và số Client ảnh hưởng như thế nào đến application throughput, độ phân tán, tỷ lệ lỗi và thời gian hoàn thành của cùng khối lượng file? Upload và download khác nhau ra sao trong workload thực tế?

| Bằng chứng | Có thể kết luận | Không thể kết luận |
| --- | --- | --- |
| Test chức năng / pytest PASS | Những kịch bản được test đã qua ở revision/môi trường ghi trong log | Ma trận hiệu năng LAN đã được đo đủ |
| LAN smoke 1/10 Client, nếu được bàn giao | Đường đi mạng và chức năng của đúng lượt smoke | Mean/std của ít nhất 5 repeats/config hoặc chunk tối ưu |
| [Mẫu Sprint 2](../../results/sprint2-samples/README.md) | Dispatch/I/O concurrency trên loopback có bằng chứng READY gate | Throughput LAN; upload đầu còn bao gồm gate wait |
| [Mẫu Sprint 3](../../results/sprint3/samples/README.md) | Smoke loopback, một repetition/config trong batch lịch sử | Benchmark nghiệm thu trên PC Ethernet ↔ laptop Wi-Fi |
| Raw LAN CN21-25 + pipeline CN21-24 đã review | Nguồn cần thiết cho phần kết quả cuối dưới đây | Chưa được bàn giao ở snapshot này |

PR #20 (S4-02), chưa merge, bổ sung báo cáo kiểm chứng Windows 11/Python 3.11.9 trên main `fc4d43f`: lần đầu 235 passed/1 failed, lần hai 236 passed; test Server lỗi ở lần đầu chạy riêng 3 lần đều qua. Đây là kết quả do tác giả tài liệu báo, chưa được chạy lại trong S4-04; không dùng làm sample size hiệu năng hoặc nghiệm thu LAN. Xem [đối chiếu nguồn và bố cục báo cáo](report-integration.md). Dữ liệu chưa có ghi `NOT_MEASURED`/`PENDING`, tuyệt đối không ghi 0, không nội suy từ smoke.

## 2. Thiết kế thực nghiệm đã chốt

- PC Server Ethernet; laptop Client Wi-Fi; Python 3.11, môi trường `et4230`; hai checkout cùng full commit SHA và clean tree.
- Server chunk cố định **65536 byte**. Client chunk **16384/65536/262144 byte** (16/64/256 KiB).
- **1/5/10 Client**, fixture **1.000.000/10.000.000/50.000.000 byte** (MB thập phân), upload + download, tối thiểu 5 repetitions độc lập/config.
- [`run_benchmark.py`](../../scripts/run_benchmark.py): `--mode benchmark`; barrier trước request, ngoài transfer timer. `--mode smoke` có `acceptance_status=NOT_APPLICABLE` ngay cả khi PASS.
- Mỗi repetition một session/environment, mỗi worker một socket/Client/CSV, file remote và thư mục download riêng. Runner không tự xóa storage Server.
- Thứ tự hiện tại: số Client → chunk → tên file sắp chữ → repetition. Trong mỗi worker: upload rồi download. Hai hướng có thể chồng nhau giữa các worker; đây là **mixed workload**, không phải hai pha thuần upload và download tách rời.

Với đúng 5 repeats: 27 cấu hình, 54 nhóm cấu hình×hướng, **135 session repetitions**, và **1440 lượt truyền dự kiến** khi đủ cả upload/download: `5 × (1+5+10) × 3 chunks × 3 files × 2`. Đây là số đếm theo thiết kế, không phải số đo đã thu được. Nếu chạy nhiều hơn 5 repeats phải công bố R thực tế.

### Thiết bị và điều kiện mạng chính thức

| Thuộc tính | PC Server | Laptop Client | Nguồn phải đối chiếu |
| --- | --- | --- | --- |
| OS / Python patch / Conda | NOT_MEASURED | NOT_MEASURED | metadata hai máy |
| CPU / logical cores / RAM | NOT_MEASURED | NOT_MEASURED | metadata, không lấy cấu hình container thay máy thật |
| Model ổ đĩa, vị trí storage, free disk | NOT_MEASURED | NOT_MEASURED | nhật ký vận hành; collector chưa ghi đủ thông tin đĩa |
| NIC / link speed; Wi-Fi band/channel/RSSI/AP | NOT_MEASURED | NOT_MEASURED | công cụ OS/AP + nhật ký; không suy ra từ trường network_type |
| Network type | Chờ xác nhận Ethernet thực | Chờ xác nhận Wi-Fi thực | snapshot + kiểm tra vận hành |
| IP / port | NOT_MEASURED | NOT_MEASURED | metadata + địa chỉ socket |
| Commit / dirty / UUID | PENDING | PENDING | HEAD SHA, manifest, environment |
| Client/Server chunk | Server 65536 theo thiết kế | 16384/65536/262144 theo thiết kế | CLI, LISTENING, metadata và raw |
| Nguồn điện, tác vụ nền, cache, thời gian batch | NOT_MEASURED | NOT_MEASURED | nhật ký vận hành |

## 3. Hợp đồng provenance để điền kết quả

CN21-25 bàn giao raw, experiment/environment/repetition/worker manifests, log và audit record. CN21-24 bàn giao script entrypoint, revision, lệnh tái tạo chính xác, processed CSV, plots và cách lọc/nhóm. Không tự đoán tên script hay tạo link giả đến đường dẫn chưa tồn tại.

| Mục | Giá trị hiện tại |
| --- | --- |
| Raw LAN artifact / SHA-256 / nơi lưu | PENDING_CN21-25 |
| experiment_id / environment_id / session_id / run_id được sử dụng | PENDING_CN21-25 |
| Audit record và người duyệt raw | PENDING_CN21-25 |
| Script CN21-24 + commit + command + dependency versions | PENDING_CN21-24 |
| Processed CSV + hash + schema | PENDING_CN21-24 |
| Plot files + hash + mapping đến processed/raw UUID | PENDING_CN21-24 |
| Hưng review báo cáo cuối | PENDING |

Chuỗi truy vết phải là **hình/caption → dòng processed → tập run_id/repetition_index → raw + environment/experiment UUID → cùng commit và điều kiện LAN**. UUID định danh, không chứng minh toàn vẹn hoặc xác thực; cần lưu hash artifact và audit. SHA commit trong metadata là snapshot do người vận hành thu, không phải attestation từ tiến trình Server qua protocol.

Trước khi dùng một dataset: kiểm tra `run_mode=benchmark`, cấu hình, SHA/dirty/Python/mạng, các UUID hợp lệ/không trùng, operation dự kiến, checksum, finite timing/Mbps, số repetition và mọi failure/missing record. Không loại cả experiment FAIL để làm error rate đẹp. Raw thiếu một phần không được bù bằng mẫu giả; ghi riêng số planned, recorded, invalid, skipped và missing.

## 4. Đơn vị phân tích, n và công thức

### Per-client throughput và n

Mỗi transfer thành công hợp lệ có `r_i = 8B_i/(10^6 t_i)` Mbps, t là request đến completion+checksum (+rename download). Upload source hashing, connection setup, barrier wait và CSV nằm ngoài t. Không nhầm Mbps với MB/s; không coi đây là wire bit rate hoặc durable disk write throughput.

Với C Client và R repetitions, mỗi nhóm size×chunk×C×direction có **R×C planned transfers**; R=5 thì là 5/25/50. Nhưng C worker trong cùng repetition chia sẻ Wi-Fi/Server nên các transfer **không độc lập**. “Độc lập” của runner là session/UUID mới; còn độc lập thống kê giữa repetitions vẫn là giả định cần xem xét cache, thứ tự và drift. Báo `R_planned`, `R_observed`, `R_complete`, `n_attempted`, `n_success`, `n_failed`, `n_invalid`, `n_missing` và unit of analysis. Không gọi 50 Client-transfers là 50 repetitions độc lập.

Bảng per-client mô tả mean/median/sample std trên những transfer SUCCESS hợp lệ. Mean = sum(r)/n; median là trung vị; sample std = sqrt(sum((r-mean)^2)/(n-1)). Với n=0: không có estimate; n=1: std `NA`, không ghi 0 để ngụ ý ổn định. Luôn đưa error rate cạnh mean thành công để tránh survivor bias.

Để diễn giải biến thiên giữa lần chạy, CN21-24 cần xuất thêm một statistic per repetition (ví dụ mean per-client throughput hoặc aggregate goodput theo định nghĩa bên dưới), rồi tính mean/median/std qua R repetition tương ứng. Không gộp hai loại std vào một cột. Không tự tính CI như thể các worker độc lập; nếu cần CI, nhóm phân tích phải chốt phương pháp theo repetition, n nhỏ và giả định rõ ràng. 5 repeats là tối thiểu của contract, không bảo đảm ý nghĩa thống kê hoặc phân phối chuẩn.

### Failure accounting

`error_rate = (recorded FAILED + invalid recorded rows) / recorded attempted rows`, với mỗi row chỉ đếm một lần. Ngoài error rate này, báo riêng `missing_rate = missing planned operations / planned operations` và completeness; missing không có row không được âm thầm biến mất khỏi mẫu số. `skipped download` do upload lỗi được đếm theo chính sách attempted của runner và phải giải thích; không gọi nó là lỗi đường truyền download đã thực sự xảy ra. Không đặt throughput FAILED bằng 0 để tính mean thành công; không dùng source_size làm transferred_bytes của partial transfer.

### Aggregate và makespan

Không lấy `sum(throughput_mbps)` làm aggregate khi các t_i khác nhau. Đề xuất CN21-24 công bố **batch verified goodput** mỗi repetition: `8 × sum(verified SUCCESS bytes)/(10^6 × repetition.makespan_s)`. Mẫu số là cùng một cửa sổ wall-clock cho toàn batch, kể cả các worker lỗi; numerator chỉ những byte đã xác minh. Phải ghi rõ đây là chỉ số suy ra cần pipeline triển khai/review, chưa phải field aggregate mà runner hiện tính sẵn.

`makespan_s` hiện tính trước tạo worker pool đến hoàn tất cleanup: gồm setup/connect, hashing, barrier, upload + download nếu bật, và quit/worker-result writing; không gồm mọi thao tác tổng hợp của parent sau pool. `total_wall_clock_s` bao quát vòng điều phối experiment đến điểm chụp số đo summary, không phải sum transfer times và không phải đo end-to-end cả startup/preflight/final summary write.

Vì runner có workload mixed, tổng byte upload+download chia makespan là **combined application goodput** có thể đếm cả hai chiều. Không so thẳng với link speed một chiều. Nếu chia riêng verified upload bytes hoặc download bytes cho cùng makespan, phải gọi là contribution theo hướng trong mixed batch, không gán thành throughput pha thuần một chiều. Per-direction active makespan chuẩn cần timestamp bắt đầu/kết thúc các transfer cùng đồng hồ; raw hiện chỉ có duration và wall timestamp, không lưu monotonic intervals trong benchmark. Không suy active intervals chính xác bằng cách so perf_counter giữa hai máy.

## 5. Bảng kết quả chờ dữ liệu chính thức

Bảng dưới có 27 cấu hình. Với **từng hướng upload/download**, các cột cuối phải được thay bằng `R observed/complete; attempted/success/fail/invalid/missing; mean; median; sample std; error rate`, đơn vị Mbps cho thống kê throughput. `PENDING` là chưa có dataset; không phải n=0 được quan sát.

| Client | Client KiB | File MB decimal | Planned transfers/hướng khi R=5 | Upload: n, mean/median/std, error | Download: n, mean/median/std, error |
| ---: | ---: | ---: | ---: | --- | --- |
| 1 | 16 | 1 | 5 (thiết kế) | PENDING | PENDING |
| 1 | 16 | 10 | 5 (thiết kế) | PENDING | PENDING |
| 1 | 16 | 50 | 5 (thiết kế) | PENDING | PENDING |
| 1 | 64 | 1 | 5 (thiết kế) | PENDING | PENDING |
| 1 | 64 | 10 | 5 (thiết kế) | PENDING | PENDING |
| 1 | 64 | 50 | 5 (thiết kế) | PENDING | PENDING |
| 1 | 256 | 1 | 5 (thiết kế) | PENDING | PENDING |
| 1 | 256 | 10 | 5 (thiết kế) | PENDING | PENDING |
| 1 | 256 | 50 | 5 (thiết kế) | PENDING | PENDING |
| 5 | 16 | 1 | 25 (thiết kế) | PENDING | PENDING |
| 5 | 16 | 10 | 25 (thiết kế) | PENDING | PENDING |
| 5 | 16 | 50 | 25 (thiết kế) | PENDING | PENDING |
| 5 | 64 | 1 | 25 (thiết kế) | PENDING | PENDING |
| 5 | 64 | 10 | 25 (thiết kế) | PENDING | PENDING |
| 5 | 64 | 50 | 25 (thiết kế) | PENDING | PENDING |
| 5 | 256 | 1 | 25 (thiết kế) | PENDING | PENDING |
| 5 | 256 | 10 | 25 (thiết kế) | PENDING | PENDING |
| 5 | 256 | 50 | 25 (thiết kế) | PENDING | PENDING |
| 10 | 16 | 1 | 50 (thiết kế) | PENDING | PENDING |
| 10 | 16 | 10 | 50 (thiết kế) | PENDING | PENDING |
| 10 | 16 | 50 | 50 (thiết kế) | PENDING | PENDING |
| 10 | 64 | 1 | 50 (thiết kế) | PENDING | PENDING |
| 10 | 64 | 10 | 50 (thiết kế) | PENDING | PENDING |
| 10 | 64 | 50 | 50 (thiết kế) | PENDING | PENDING |
| 10 | 256 | 1 | 50 (thiết kế) | PENDING | PENDING |
| 10 | 256 | 10 | 50 (thiết kế) | PENDING | PENDING |
| 10 | 256 | 50 | 50 (thiết kế) | PENDING | PENDING |

Bảng aggregate/makespan cần một dòng/cấu hình: R observed/complete, verified bytes từng repetition, batch goodput mean/median/std (Mbps), makespan mean/median/std (s), failures và danh sách UUID. Hiện **PENDING_CN21-24_AND_CN21-25**; không tự trích mean của smoke để lấp bảng.

## 6. Tích hợp tối thiểu ba hình có provenance

Chưa nhúng hình vì chưa có plot đã review và raw LAN tương ứng. Đây là ba vị trí có kế hoạch, không phải ba hình kết quả đã hoàn thành:

| Hình | Nội dung dự kiến | Caption bắt buộc khi điền |
| --- | --- | --- |
| F1 — Client buffer và throughput | x=16/64/256 KiB, y=Mbps; tách C, file size và direction; không nối nhầm các nhóm | Network/máy, Server=64KiB, n_success và R, thống kê được vẽ, ý nghĩa error bars (std per-transfer hay per-repetition; không tự gọi CI), error rate, dataset UUID, script/processed/hash |
| F2 — Concurrency và aggregate/makespan | x=1/5/10 Client; y=verified batch goodput Mbps và/hoặc makespan s trong panels riêng | Định nghĩa numerator/window, workload mixed, R và failures, byte count, UUID và pipeline provenance; không dùng sum Mbps |
| F3 — Upload so với download | Panels matched theo cùng cấu hình, box/points từ đơn vị đã thống nhất, hoặc matched repetition means | Hướng truyền, đơn vị, matched n/R, missing/skipped, điều kiện cache/Wi-Fi và provenance; không suy diễn pha thuần từ mixed workload |

Mỗi hình cuối phải liên kết tới đúng file đã có từ CN21-24 và một provenance record. Lệnh tạo lại nguyên văn đặt ngay cạnh hình hoặc trong phụ lục; chạy từ raw đã audit cho ra processed/plot cùng nội dung. Không vẽ biểu đồ 0, đường giả, hoặc dùng illustration lý thuyết làm kết quả.

## 7. Mẫu diễn giải và giới hạn

Mẫu câu chỉ được điền sau khi có dữ liệu: “Ở [C, size, direction], chunk [A] có [mean/median] = [x] Mbps, so với [B] = [y]; mức thay đổi `(x-y)/y×100%` khi y>0, dựa trên [R] repetitions và [n_success/n_attempted] hợp lệ, error rate [e]. Std [s] được tính trên [unit]. Kết quả trong [điều kiện] chưa chứng minh nhân quả/ưu thế phổ quát.” Không để bracket đã điền bằng số phỏng đoán.

- Wi-Fi: shared airtime, interference, RSSI, rate adaptation, AP contention và vị trí; nhiều socket trên một laptop chia sẻ một NIC, không mô phỏng nhiều máy Wi-Fi độc lập.
- Cache và thứ tự cố định: prehash upload làm ấm OS cache; download sau upload có thể đọc page cache; repetition sau chịu cache/thermal/background drift. Thay đổi storage folder không tự flush cache. Chỉ gọi cold-cache nếu thực sự có phương pháp và evidence.
- Disk/CPU: throughput gồm application I/O/hash, không đo riêng mạng. Production path không fsync mỗi transfer; success không chứng minh dữ liệu đã bền vững sau mất điện. RSS trong integrity test là combined Client+Server process, không phải Server-only RAM benchmark.
- Congestion/flow control của TCP, OS buffering, delayed ACK/Nagle và scheduling có thể ảnh hưởng; chưa có pcap/counters thì chỉ đưa giả thuyết, không xác nhận bottleneck.
- FAIL/missing và n nhỏ: công bố completeness, reason, retry policy và mọi batch; không lựa chọn batch nhanh nhất rồi gọi đại diện. Không suy rằng chunk lớn luôn tốt hơn, 10 Client nhanh gấp 10 hoặc download nhất định nhanh hơn upload.

## 8. Kết luận hiện tại và điều kiện đóng S4-04

Hiện chỉ kết luận được công cụ đo/kiểm tra và thiết kế thí nghiệm đã có trong code. **Chưa có cơ sở định lượng chính thức để chọn chunk tốt nhất, nhận xét scalability LAN, so upload/download hoặc khẳng định error rate thực nghiệm.** Không đánh dấu Done.

Đóng S4-04 sau khi: CN21-25 audit raw LAN; CN21-24 review pipeline/processed/plots; thay PENDING bằng bảng đối chiếu raw và R/n/failure rõ ràng; tích hợp ≥3 hình tái tạo được; giải thích aggregate/makespan đúng cửa sổ; nêu giới hạn; Hưng review. Việc đọc hiểu mã và chuẩn bị tài liệu bảo vệ nằm trong [bộ ôn bảo vệ](../defense/README.md), không thay thế nghiệm thu benchmark.
