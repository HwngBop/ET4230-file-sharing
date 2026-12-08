# Sprint 3 benchmark runbook

## Phạm vi và trạng thái tích hợp

`run_benchmark.py` đã cập nhật trên main `4410a67` sau khi PR #14 (Server/S3-02) và #15 (Client/S3-03) được merge ngày 05/12/2026. API `FileClient(chunk_size=N)` và cửa sổ đo không đổi; CLI Client mới có `--chunk-size`, metadata CLI so với chunk đang chạy. Benchmark truyền trực tiếp chunk qua API, không phụ thuộc parser CLI của Client. Runner, READY gate, CSV schema và raw data Sprint 1–2 giữ nguyên.

**Contract S3-01 V1:** theo quyết định của Hưng trong review PR #13, dẫn chiếu [CN21-19](https://operationsystem20252.atlassian.net/browse/CN21-19), PC Server giữ **65536 byte**, chỉ quét chunk Client **16384/65536/262144**; **1/5/10 Client**, file **1/10/50 MB thập phân**, **5 repetitions độc lập/config**, upload và download, PC Ethernet ↔ laptop Wi-Fi, Python 3.11/Conda `et4230`. Raw CSV, SHA-256 và error accounting bắt buộc. Phần quyết định này được đối chiếu qua review trên GitHub; toàn văn comment Jira chưa được truy cập từ môi trường kiểm chứng.

Chunk trong CSV là **bộ đệm Client**. Chunk Server nằm riêng trong metadata và cố định 64 KiB cho benchmark LAN; runner từ chối metadata LAN khai báo Server chunk khác 65536. Runner không gửi lệnh đổi chunk Server. Các regression loopback có đổi Server chunk chỉ kiểm tra tính đúng đắn TCP và không được trộn vào benchmark chính thức. Sample loopback không chứng minh tốc độ LAN hoặc khả năng chạy Windows.

## Chuẩn bị hai máy (PowerShell)

PC Server nối Ethernet, laptop Client nối Wi-Fi cùng LAN. Thay IPv4 ví dụ bằng IPv4 thật từ `ipconfig`; không dùng `0.0.0.0` làm địa chỉ kết nối. Chạy lệnh từ gốc repository đã checkout nhánh benchmark được review. Cả hai máy dùng cùng commit, Python 3.11 và môi trường conda đã cài.

```powershell
conda activate et4230
python --version
python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
git rev-parse HEAD
git status --short
```

Nếu chưa có environment, tạo một lần rồi activate:

```powershell
conda create -n et4230 python=3.11 -y
conda activate et4230
```

Trên PC Server, chọn **thư mục storage mới, rỗng** dành riêng đợt đo. Thư mục dưới đây chỉ là ví dụ; đổi tên cho đợt khác. Kiểm tra dung lượng trống trước khi chạy.

```powershell
python scripts/collect_environment.py collect --role server --ip 192.168.1.10 --network-type Ethernet --chunk-size 65536 --output ../et4230-benchmark-results/server-s3.json
python -m server --host 0.0.0.0 --port 5000 --max-clients 10 --chunk-size 65536 --storage-dir ../et4230-benchmark-storage/s3-batch-01 --client-timeout 60
```

Cho phép TCP port 5000 qua Windows Firewall trên mạng riêng. Chuyển `../et4230-benchmark-results/server-s3.json` từ PC Server sang laptop; không tạo metadata Server bằng cấu hình laptop. Metadata phải có role `server`, IP đúng `--host`, network type và chunk thực tế. Khi dùng Server PR #14, đối chiếu `chunk_size`/`max_clients` trong log `LISTENING` với lệnh khởi động và metadata. Metadata là khai báo của người vận hành; protocol hiện chưa cung cấp endpoint để runner đọc/xác minh trực tiếp cấu hình Server. Không thay IP hoặc chunk trong metadata để làm hợp lệ cấu hình sai.

Trên laptop, tạo file đúng **MB thập phân**: 1.000.000, 10.000.000, 50.000.000 byte. Chunk dùng **KiB nhị phân**: 16.384, 65.536, 262.144 byte.

```powershell
python scripts/generate_test_files.py --output-dir ../et4230-benchmark-fixtures
Test-NetConnection 192.168.1.10 -Port 5000
```

Generator không ghi đè nếu đã có file; chọn thư mục mới hoặc kiểm tra các file cũ. Runner lấy mọi `.bin` không rỗng trong `--files-dir`, vì vậy chỉ đặt các fixture cần đo tại đó. Manifest lưu kích thước và SHA-256 thực; không suy ra kích thước từ tên file.

## Chọn chế độ và kiểm tra phiên bản

`--mode smoke` (mặc định) kiểm tra tính đúng đắn, có thể chạy ít client/chunk/file hoặc một repetition; không đủ để nghiệm thu. `--mode benchmark` dùng cho đợt thu theo contract, bắt buộc đủ ma trận 1/5/10 Client × 16/64/256 KiB × đúng ba fixture 1/10/50 MB decimal, ít nhất 5 repeats, upload+download và Wi-Fi Client ↔ Ethernet Server. Benchmark mode không cho loopback.

Cả LAN smoke và benchmark đều yêu cầu SHA đầy đủ 40 ký tự từ Git trên Client và metadata Server, và phải khớp nhau (không dùng SHA rút gọn). Nếu metadata Server được cung cấp cho loopback, SHA cũng phải khớp; loopback không metadata chỉ được chạy smoke và ghi `commit_check=UNVERIFIED`. Khi khác/mất SHA, runner dừng trước khi tạo worker hoặc ghi kết quả đo, exit 2.

Chạy `git rev-parse HEAD` trên cả hai máy, checkout cùng commit rồi thu lại metadata Server bằng collector trên chính PC đang chạy Server. Không sửa tay SHA trong JSON để vượt kiểm tra. Benchmark mode còn yêu cầu `working_tree_dirty=false` và Python 3.11 ở cả hai đầu; SHA giống nhau nhưng source chưa commit vẫn không đủ điều kiện. Đặt fixture, storage, metadata và output runtime ngoài checkout hoặc dùng cấu hình ignore runtime phù hợp để giữ working tree sạch, không xóa dữ liệu cần lưu. Kiểm tra `git status --short` trước khi thu metadata.

Đây là đối chiếu metadata, không phải handshake attestation từ Server: người vận hành vẫn phải bảo đảm JSON được thu từ đúng checkout đang khởi động Server, không dùng metadata cũ sau khi đổi phiên bản. Protocol hiện không có endpoint cung cấp commit của tiến trình từ xa.

Các lệnh dưới đặt fixture, metadata, storage và kết quả ngoài checkout để không tự làm dirty working tree. Kiểm tra `git status --short` trên cả hai máy; giữ/lưu thay đổi mã nguồn và chuyển runtime chưa tracked ra nơi lưu ngoài repo trước khi thu lại metadata. Không xóa hoặc bỏ qua thay đổi source để vượt kiểm tra.

## Một lệnh chạy ma trận

Sau khi Server sẵn sàng, trên laptop đã activate conda:

```powershell
python scripts/run_benchmark.py --mode benchmark --host 192.168.1.10 --port 5000 --num-clients 1 5 10 --chunk-size 16384 65536 262144 --files-dir ../et4230-benchmark-fixtures --results-dir ../et4230-benchmark-results --repeats 5 --server-metadata ../et4230-benchmark-results/server-s3.json --network-type Wi-Fi --download
$LASTEXITCODE
```

Mỗi experiment có UUID và thư mục mới dưới `<results-dir>/<mode>/`; lệnh mẫu dùng `../et4230-benchmark-results` ngoài checkout. Nếu không truyền results-dir, mặc định là `results/sprint3`. Mỗi repetition tạo Client/socket mới, session/environment UUID mới, filename remote và download folder riêng. Không nối vào hay ghi đè baseline cũ. `--chunk-size-bytes` là alias của `--chunk-size`. Mặc định: cả ba cấu hình client/chunk và 5 repetitions; `--download` thêm download sau upload của từng worker. Khi thử nhanh có thể dùng `--num-clients 1 --chunk-size 65536 --repeats 1`; kết quả này không phải benchmark chính thức.

Thứ tự cố định: số Client → chunk → filename (thứ tự chữ) → repetition. Mỗi worker upload rồi download cùng file nếu yêu cầu. Các worker có thể ở hai hướng khác nhau cùng lúc; đây là mixed workload, không phải hai pha upload/download tách biệt. Ghi điều kiện mạng, chương trình nền và thứ tự batch khi so sánh. Nếu cần đổi thứ tự để kiểm tra cache/thermal drift, chạy các cấu hình riêng theo kế hoạch đã ghi; không chọn bỏ lượt chậm.

## Dung lượng và reset

Ma trận 1/5/10 Client × 3 chunk × 5 repeats × tổng fixture 61 MB upload khoảng **14,64 GB** vào Server. Có download thì laptop giữ thêm khoảng **14,64 GB** download; hardlink upload giảm bản sao cục bộ khi được hỗ trợ, fallback copy cần thêm dung lượng. Log/runtime cũng cần chỗ trống. Đây không phải dung lượng RAM.

Runner **không tự xóa dữ liệu Server**. Dừng Server sau batch, lưu kết quả và log rồi người vận hành kiểm tra/chọn thư mục storage rỗng mới cho batch sau. Chỉ dọn storage thử nghiệm khi chắc chắn không chứa dữ liệu cần giữ. Không xóa dữ liệu đang được Client sử dụng. Không mặc định coi việc đổi thư mục là xóa cache OS; benchmark này không flush cache hoặc fsync.

## Timing và throughput

Barrier ở trước request, ngoài `Measurement.start()`. Không có READY barrier của Sprint 2. Thời gian Client dùng `perf_counter`, từ trước request đến completion response, xác minh SHA-256 và đổi tên `.part` khi download. Upload hashing nguồn, connect, chuẩn bị file, metadata, CSV và chờ start barrier nằm ngoài transfer time. Chờ Server READY tự nhiên của request vẫn thuộc application latency. Không trừ số thời gian ước lượng sau khi đo.

`throughput_mbps = file_size_bytes * 8 / (transfer_time_s * 1_000_000)`.

Mbps là megabit/giây, không phải MB/s. Makespan mỗi repetition tính trước khi tạo worker pool đến khi worker hoàn tất cleanup: bao gồm setup/connect/hashing/barrier. Không dùng makespan làm transfer time. Total wall-clock experiment còn gồm điều phối và xuất kết quả giữa các repetition; không bằng tổng thời gian truyền cộng các worker.

## Đầu ra và PASS/FAIL

- `experiment.json`: tham số, commit/dirty state, fixture SHA-256, môi trường và thứ tự chạy.
- `<scenario>/rep-NNN/environment.json`: environment/session, IP socket Client và cấu hình repetition.
- `<scenario>/rep-NNN/client-NN/client-transfers.csv`: CSV gốc Client; `worker-result.json`: PASS/FAIL và lỗi.
- `<scenario>/rep-NNN/raw.csv`, `repetition.json`: raw hợp nhất, trạng thái và makespan.
- `raw.csv`, `summary.json`: dữ liệu toàn experiment và thống kê per-config/direction/size.

Raw giữ các field Sprint 2 và thêm `run_mode` cùng `experiment_id`, `scenario_id`, `repetition_index`, `commit`, `source_size_bytes`, `transferred_bytes`, `validation_error`. Schema benchmark riêng, không đưa field mới vào logger lịch sử. Parent writer ghi sau khi worker kết thúc; worker không chia sẻ CSV.

`source_size_bytes` là kích thước fixture, không phải bằng chứng số byte truyền được. Với FAILED hoặc kết quả không hợp lệ, `transferred_bytes` rỗng vì không biết chính xác partial bytes; không suy diễn từ source size. Lượt setup lỗi hoặc download bị skip có dòng FAILED giải thích, không có thời gian/throughput giả. Dữ liệu Client sai vẫn được giữ cùng validation_error và không được đưa vào mẫu SUCCESS.

Summary đếm mọi attempted transfer, completed transfers hợp lệ, failures và error_rate (failures/attempted). Dòng sai num_clients/chunk/direction vẫn được tính là failure của cấu hình đã lên kế hoạch; raw giữ giá trị sai để truy vết. Mean/median/std tính throughput của SUCCESS hợp lệ theo từng số Client/chunk/size/direction; std là sample standard deviation (`n-1`), để null khi chưa đủ hai mẫu. Không có CI. Những mẫu này gồm nhiều Client của cùng repetition nên không được coi là quan sát thống kê độc lập để suy diễn CI.

Manifest, environment, repetition và summary đều ghi `run_mode`. Summary ghi `result_classification=smoke_only` và `acceptance_status=NOT_APPLICABLE` cho smoke, kể cả khi `status=PASS`; benchmark dùng `result_classification=acceptance_benchmark`, `acceptance_status=PASS/FAIL`. Nhãn này đánh giá dữ liệu của đợt chạy, không tự đóng ticket hoặc bỏ qua review/test Windows. Raw/sample cũ giữ nguyên, không gán mode mới hoặc thêm cột bằng tay.

Exit `0`: mọi worker/repetition PASS, UUID duy nhất, cấu hình và checksum/metric hợp lệ. Exit `1`: có transfer/worker thất bại hoặc dữ liệu không hợp lệ. Exit `2`: tham số, metadata hoặc I/O lỗi. Không chỉ đọc `status=SUCCESS`; phải kiểm tra `validation_error`, worker/repetition và exit code. Giữ nguyên FAILED khi gửi S3-06, không copy số đo để đủ repeat.

## Kiểm thử và điều kiện còn chờ

```powershell
conda activate et4230
$env:PYTHONPATH = "src"
python -m pytest -q tests/test_benchmark_runner.py
python -m pytest -q tests
```

Bộ test dùng production Server/Client với fixture nhỏ trong thư mục tạm: ma trận 1/5/10 × 16/64/256 KiB, 5 session độc lập, worker lỗi, thiếu row, UUID trùng, nan/inf và timing không bao gồm start barrier. Các file test lớn không nằm trong Git.

Trước khi công nhận Done: đọc toàn văn comment Jira CN21-19 V1 để kiểm tra các điều kiện ngoài phần quyết định đã ghi trên GitHub, thống nhất schema với S3-06, chạy full pytest Windows/Python 3.11 và một LAN smoke thật trên hai máy; chỉ chuyển PR Ready for Review nếu các bước này PASS theo yêu cầu reviewer. Hưng review trước khi merge và trước đợt benchmark chính thức 5 repetitions với file 1/10/50 MB. Sample loopback không thay thế các bước này.

Kiểm chứng 28/11/2026: full suite **177 tests PASS trên Linux/Python 3.11.17** (21 test benchmark mới). Smoke production TCP chạy đủ 1/5/10 Client × 16/64/256 KiB × 1/10/50 MB, một repetition và cả upload/download: **288 transfers thành công**, Server chunk cố định 64 KiB. Sample và giới hạn kiểm thử: [results/sprint3/samples](../results/sprint3/samples/README.md). Đây chưa phải phép đo LAN 5 repetitions hoặc kiểm thử Windows.

## Cập nhật kiểm chứng 02/12/2026

- Main vẫn ở `fdafef1`; PR #14/S3-02 tại `865772d` chưa merge. PR #13 chưa có phản hồi review tại thời điểm rà soát.
- Nhánh runner với production Client/Server của main: **187 tests PASS trên Python 3.11.17** (31 test benchmark).
- Checkout tích hợp riêng từ PR #14, chép runner và test benchmark vào để kiểm chứng: **192 tests PASS trên Python 3.11.17**, gồm năm test Server của S3-02. Code Server và các file của PR #14 không nằm trong nhánh runner.
- Regression mới chạy production Server ở cả 16/64/256 KiB, mỗi mức quét Client 1/5/10 × 16/64/256 KiB với upload/download và fixture không chia hết cho chunk. Metadata giữ riêng chunk Server và Client. Đây là loopback với fixture nhỏ; không thay thế smoke 1/10/50 MB lịch sử hoặc benchmark LAN.
- Dữ liệu sai configuration/direction được đếm vào failures của cấu hình dự kiến; size dạng số lẻ, thiếu status/run_id và UUID trùng không thể thành PASS. Test sentinel bảo đảm dữ liệu Sprint 1–2 không bị thay đổi.

Log pytest và hash source lúc kiểm chứng: [verification-2026-12-02](../results/sprint3/samples/verification-2026-12-02/manifest.json). Raw/sample ngày 28/11 được giữ nguyên; không tạo thêm repetitions từ dữ liệu cũ.

### Trạng thái tại ngày 02/12/2026 (lịch sử)

| Hạng mục | Trạng thái |
| --- | --- |
| Runner, raw CSV, summary, metadata, exit code và regression | Đã triển khai và kiểm thử Python 3.11 |
| Contract chunk S3-02 | Đã đối chiếu và kiểm thử với commit PR #14; cần chạy lại khi merge nếu code đổi |
| Thiết kế thí nghiệm chunk hai phía | CLI hỗ trợ Client-only và chạy từng batch matching-chunk; người phụ trách benchmark xác nhận phương án dùng chính thức |
| Contract S3-01, API Client S3-03 và schema S3-06 | Chưa có phiên bản công bố trên repo để chốt tích hợp |
| Windows, Ethernet PC ↔ Wi-Fi laptop, ít nhất 5 repetitions chính thức | Chưa đo; cần hai máy LAN và metadata thực |
| Review PR #13 và quyết định merge | Chờ reviewer; chưa tự merge |

## Cập nhật tích hợp 05/12/2026

PR #14 và #15 đã merge; nhánh benchmark được rebase trên main `4410a677cde401954cd17e660a62c83b4a7192df`. Contract V1 đã chốt Server cố định 64 KiB, chỉ quét Client chunk; phương án matching-chunk hai phía không thuộc benchmark chính thức.

Quy trình nghiệm thu còn lại theo reviewer:

1. Trên Windows, checkout nhánh `ha-nguyet-s3-benchmark` mới nhất, activate `et4230`, kiểm tra Python 3.11 và chạy `python -m pytest -q tests`; giữ nguyên stdout/exit code trong log riêng. Test trên Linux không thay thế test này.
2. Trên PC Ethernet, chạy Server với chunk 65536, metadata đúng IP/cấu hình, storage thử nghiệm rỗng và port 5000. Trên laptop Wi-Fi, chạy một smoke thật với file 1 MB, 1 Client, 1 repetition và upload/download. Dùng thư mục chỉ chứa fixture 1 MB để lệnh không chạy cả 10/50 MB.
3. Đối chiếu raw CSV, checksum, địa chỉ Client/Server, điều kiện mạng, status và exit code. Smoke này không được gộp thành 5 repetitions chính thức.
4. Chỉ khi full test Windows và LAN smoke PASS, đưa bằng chứng vào PR #13, chuyển Ready for Review và nhờ Hưng review. Không tự merge hoặc tự coi kết quả Linux/loopback là PASS cho Windows/LAN.

Lệnh smoke trên laptop sau khi chuẩn bị như các mục trên:

```powershell
conda activate et4230
New-Item -ItemType Directory -Force ../et4230-lan-smoke-fixtures | Out-Null
Copy-Item ../et4230-benchmark-fixtures/test_1MB.bin ../et4230-lan-smoke-fixtures/test_1MB.bin
python scripts/run_benchmark.py --mode smoke --host 192.168.1.10 --port 5000 --num-clients 1 --chunk-size 65536 --files-dir ../et4230-lan-smoke-fixtures --results-dir ../et4230-benchmark-results/lan-smoke --repeats 1 --server-metadata ../et4230-benchmark-results/server-s3.json --network-type Wi-Fi --download
$LASTEXITCODE
```

Địa chỉ ví dụ cần thay bằng IPv4 PC thực. Kiểm tra thư mục smoke không chứa fixture khác. Thu metadata Server trên PC và metadata Client do runner tự thu; không chỉnh metadata Linux/loopback cũ thành Windows/LAN. S3-06 dùng schema raw của runner để chuẩn bị công cụ; biểu đồ cuối phải dùng dữ liệu LAN do S3-07 thu, không dựng dữ liệu giả.

Sau rebase, full suite **208 tests PASS trên Linux/Python 3.11.17**, gồm 32 test benchmark và toàn bộ test mới của Server #14/Client #15. [Log và hash source](../results/sprint3/samples/verification-2026-12-05/manifest.json). Đây không phải kết quả Windows hoặc LAN hai máy; PR tiếp tục Draft cho đến khi có bằng chứng đúng điều kiện reviewer.

Để lưu log kiểm thử Windows (chạy từ gốc repo):

```powershell
conda activate et4230
$env:PYTHONPATH = "src"
New-Item -ItemType Directory -Force ../et4230-benchmark-results/windows-verification | Out-Null
python --version
python -m pytest -q tests 2>&1 | Tee-Object -FilePath ../et4230-benchmark-results/windows-verification/pytest.txt
$LASTEXITCODE
```

Giữ log cùng commit đã checkout (`git rev-parse HEAD`) và Python/OS thực tế. Không dùng số 208 trong tài liệu này thay cho output kiểm thử Windows; số lượng test có thể đổi khi code tiếp tục được cập nhật.

## Cập nhật 08/12/2026

Bổ sung kiểm tra SHA Client/Server trước khi tạo worker và hai chế độ smoke/benchmark tường minh. LAN smoke 1 repetition dù PASS vẫn có `acceptance_status=NOT_APPLICABLE`. Chỉ mode benchmark vượt đầy đủ preflight và hoàn thành mọi transfer hợp lệ mới có acceptance_status PASS. Không dùng exit 0 riêng lẻ để gộp smoke vào nghiệm thu. Kết quả đặt trong thư mục riêng theo mode; không sửa benchmark/raw/sample Sprint 1–2 hoặc dữ liệu lịch sử.

Kiểm chứng bản sửa: **230 tests PASS trên Linux/Python 3.11.17**, gồm 54 test benchmark. [Log và source hashes](../results/sprint3/samples/verification-2026-12-08/manifest.json). Đây là regression loopback và preflight policy tests, không phải dữ liệu benchmark nghiệm thu LAN hoặc full test Windows.
