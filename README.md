# ET4230 — TCP Client–Server File Sharing

**Học phần:** ET4230 — Mạng máy tính  
**Đề 13:** Chia sẻ tệp Client–Server: tin cậy và tính toàn vẹn  
**Ngôn ngữ:** Python 3.11.x  
**Trạng thái:** Sprint 3 — benchmark runner đã được chuẩn bị để tích hợp vào `main`; Windows/Python 3.11, LAN smoke và benchmark chính thức vẫn phải nghiệm thu.

## 1. Mục tiêu và phạm vi

Hệ thống truyền tệp qua TCP socket, có các lệnh `UPLOAD`, `DOWNLOAD`, `LIST`, `QUIT` và đọc/ghi dữ liệu nhị phân theo từng chunk. Phiên bản chỉnh sửa bổ sung SHA-256 end-to-end và kiểm tra file tạm trước khi commit.

| Chức năng | Trạng thái |
| --- | --- |
| Upload / download / list | Đã có, kèm kiểm tra SHA-256 |
| TCP application framing | JSON UTF-8 + `\n`; payload theo `file_size` |
| Chunked file transfer | 64 KiB mặc định |
| SHA-256 upload/download | Đã tích hợp và có regression tests |
| Multi-client đồng thời | Đã tích hợp Server concurrent và runner Sprint 2 |
| Benchmark tham số hóa | Runner Sprint 3; dataset LAN và phân tích S4 đang chờ review |

**Lưu ý:** SHA-256 kiểm tra toàn vẹn dữ liệu, **không phải mã hóa**, không tạo quyền truy cập hay xác thực người gửi. Không truyền dữ liệu nhạy cảm qua mạng chưa tin cậy.

## 2. Cấu trúc repo hiện tại

```text
ET4230-file-sharing/
├── configs/server.json
├── report/protocol.md
├── report/server-guide.md
├── report/client-guide.md
├── report/sprint4/client-and-protocol.md
├── scripts/smoke_test.py
├── scripts/generate_test_files.py
├── scripts/run_concurrent.py
├── scripts/run_benchmark.py
├── report/sprint3-benchmark-runbook.md
├── src/
│   ├── common/protocol.py
│   ├── client/client.py
│   └── server/
│       ├── __main__.py
│       ├── config.py
│       ├── logging_config.py
│       ├── server.py
│       └── storage.py
├── tests/test_server.py
├── tests/test_integrity.py
├── tests/test_benchmark_runner.py
├── requirements.txt
└── README.md
```

`src/server/storage/`, `logs/`, `client_data/uploads/`, `client_data/downloads/` được tạo khi chạy hoặc lúc setup; không commit các tệp runtime hay tệp test lớn. Kết quả benchmark Sprint 3 lưu theo experiment UUID dưới `results/sprint3/<mode>/`; chỉ commit log/CSV nhỏ cần cho kiểm chứng. Hướng dẫn phân tích và minh chứng dùng `plots/`, `demo/` khi có dữ liệu thực.

## 3. Yêu cầu môi trường

- Python **3.11.x** (cài riêng trước, không đặt `python==3.11` trong `requirements.txt`).
- Windows 10/11 hoặc Linux; TCP socket hoạt động qua LAN/Wi-Fi.
- Server/Client core chỉ dùng Python standard library.
- `pytest`, `pandas`, `matplotlib`, `psutil` trong `requirements.txt` dùng cho kiểm thử và các Sprint tiếp theo.

### Cài đặt Windows PowerShell

```powershell
git clone https://github.com/HwngBop/ET4230-file-sharing.git
cd ET4230-file-sharing
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python --version
```

Nếu PowerShell không cho chạy activation script, có thể dùng `.\.venv\Scripts\python.exe` trực tiếp thay cho `python` (không cần đổi execution policy).

### Linux/macOS

```bash
git clone https://github.com/HwngBop/ET4230-file-sharing.git
cd ET4230-file-sharing
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python --version
```

## 4. Chạy TCP Server

**Chạy từ thư mục gốc repo.** Project hiện chưa có `pyproject.toml` nên cần chỉ đường dẫn `src/` khi chạy module server.

**Windows PowerShell:**

```powershell
$env:PYTHONPATH = "src"
python -m server --host 0.0.0.0 --port 5000
```

**Linux/macOS:**

```bash
PYTHONPATH=src python -m server --host 0.0.0.0 --port 5000
```

Có thể tùy chỉnh:

```text
--config configs/server.json
--host 0.0.0.0
--port 5000
--storage-dir <path>
--chunk-size 65536
--client-timeout 30
--max-file-size 1073741824
--max-clients 10
```

Máy server thường dùng `0.0.0.0` để lắng nghe tất cả IPv4 interface. Địa chỉ **client phải kết nối** là IPv4 LAN thực của server, ví dụ `192.168.1.10`, không phải `0.0.0.0`.

## 5. Chạy TCP Client

Trong terminal khác tại thư mục gốc repo:

```powershell
python src/client/client.py
```

Ví dụ một phiên dùng:

```text
> connect 192.168.1.10 5000
> upload "C:\Users\me\Desktop\test.pdf"
> list
> download test.pdf
> quit
```

Client tìm tệp upload theo đường dẫn nhập hoặc trong `client_data/uploads/`. Tệp tải về nằm trong `client_data/downloads/`. Khi hoàn thành, Client hiển thị **SHA-256 MATCH**, transfer time và application throughput bằng **Mbps**.

**Khuyến nghị:** chạy Client và Server ở **hai laptop/host khác nhau**, cùng mạng LAN/Wi-Fi; mở TCP port 5000 trên firewall của máy Server nếu cần. Không dùng localhost làm minh chứng mạng hai máy.

## 6. Protocol tầng ứng dụng

**Đặc tả chính:** [report/protocol.md](report/protocol.md)

Một header: JSON UTF-8 trên **một dòng**, kết thúc bằng byte LF (`0A`), tối đa **65.536 byte** bao gồm LF. Khi có payload, nhận **đúng `file_size` byte** bằng các lần `recv` (không giả định một `send` tương ứng một `recv`).

```text
[JSON header][LF][file_size binary bytes][next JSON header][LF]...
```

UPLOAD: `UPLOAD + filename + file_size + sha256` → `READY` → file bytes → `SUCCESS + sha256` (hoặc `ERROR`).

DOWNLOAD: `DOWNLOAD + filename` → `OK + file_size` → file bytes → `SUCCESS + sha256`. Client kiểm tra checksum trước khi đổi `.part` thành file đích.

### Tài liệu Client và hướng dẫn demo

[report/sprint4/client-and-protocol.md](report/sprint4/client-and-protocol.md) tổng hợp, đối chiếu với code hiện hành: sơ đồ UPLOAD/DOWNLOAD/LIST/QUIT, header framing và metadata, chunk Client 16/64/256 KiB, checksum trước/trong/sau truyền, cách tính thời gian và Mbps, timeout/retry/lỗi, hướng dẫn demo từ bản clone mới (Python 3.11) và bằng chứng kiểm chứng. SHA-256 là kiểm tra toàn vẹn, không phải mã hóa; resume và TLS nằm ngoài phạm vi.

## 7. Kiểm thử tự động

Cài dependencies xong, chạy từ gốc repo:

**Windows:**

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q
```

**Linux/macOS:**

```bash
PYTHONPATH=src python -m pytest -q
```

Có thể chạy riêng bài test checksum:

```powershell
python -m unittest discover -s tests -p "test_integrity.py" -v
```

Test thực tế với Server đang chạy (mặc định 10 MiB):

```bash
python scripts/smoke_test.py --host 192.168.1.10 --port 5000 --size 10485760
```

Kết quả kỳ vọng gồm `UPLOAD OK`, `LIST OK`, `DOWNLOAD OK`, `SHA-256 MATCH`, `QUIT OK`. Ghi lại kết quả màn hình, log server và Wireshark `.pcapng` khi chạy hai máy thật.

## 8. Phương pháp đo hiệu năng


Định nghĩa của nhóm cho application throughput:

$$
\mathrm{Throughput}\;(\mathrm{Mbps}) =
\frac{8 \times \mathrm{FileSizeBytes}}
{10^{6} \times \mathrm{TransferTimeSeconds}}
$$

Trong đó:

- file_size_bytes: Kích thước tệp truyền, tính bằng byte.
- transfer_time_s: Thời gian hoàn tất quá trình truyền, tính bằng giây.
- Throughput (Mbps): Thông lượng ở tầng ứng dụng, tính bằng megabit/giây.

Thời gian đo phía Client được tính từ lúc bắt đầu gửi request đến khi nhận completion response và hoàn tất xác minh checksum.

Đối với upload, không tính thời gian tính SHA-256 của file nguồn trước khi bắt đầu truyền.

Đây là application throughput, không phải tốc độ đường truyền vật lý hay bit rate trên wire.

## 9. Log, kết quả, minh chứng

- Server ghi log JSON Lines tại `logs/server.log` (có `timestamp`, `client_ip`, `command`, `filename`, `file_size`, `status`, `transferred_bytes` khi có).
- CSV baseline Sprint 1 nằm trong `results/raw/`; Sprint 2 và Sprint 3 có thư mục kết quả riêng. Không ghi đè hoặc trộn schema lịch sử.
- Chỉ dùng raw LAN thực cho phân tích benchmark chính thức; lưu script phân tích trong `scripts/` và biểu đồ trong `plots/`.
- Lưu minh chứng demo vào `demo/`: ảnh terminal hai máy, Wireshark PCAP, video 3–5 phút khi hoàn thành.
- Không sửa tay số liệu để làm đẹp biểu đồ; giữ cả raw CSV và phương pháp tính.


## 10. Sprint 2 — concurrent test runner

Runner có cấu hình 1/5/10 client, mỗi worker một connection và CSV riêng; tổng hợp sau khi tất cả worker kết thúc. Hướng dẫn chuẩn bị server, chạy Windows/Linux/LAN và tiêu chí concurrency: [report/sprint2-test-plan.md](report/sprint2-test-plan.md).

Server concurrent đã được tích hợp vào `main` qua PR #9; server tuần tự không thể PASS kịch bản nhiều client. Runner không tự thay server. Mẫu đo thật loopback và kết quả kiểm chứng: [report/sprint2-verification.md](report/sprint2-verification.md).


## 11. Sprint 3 — parameterized benchmark runner

Hướng dẫn đầy đủ: [report/sprint3-benchmark-runbook.md](report/sprint3-benchmark-runbook.md). Sau khi tích hợp, thực hiện các bước dưới đây trên `main`; mở PowerShell từ gốc repository. Không dùng thời gian có READY gate của Sprint 2 để so sánh throughput benchmark.

### Chuẩn bị mã nguồn và Python

Với repository đã clone, kiểm tra và lưu các thay đổi cục bộ trước khi đổi nhánh:

```powershell
git fetch origin
git switch main
git pull --ff-only
conda activate et4230
python --version
python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
```

Yêu cầu Python 3.11. Nếu chưa có môi trường Conda, tạo một lần bằng `conda create -n et4230 python=3.11 -y` rồi activate. PC Server và laptop Client cần cùng phiên bản mã nguồn đã thống nhất.

### Cấu hình thực nghiệm

Server giữ **65536 byte (64 KiB)**; chỉ thay đổi bộ đệm Client **16384/65536/262144 byte**. Ma trận chính thức gồm **1/5/10 Client**, file **1/10/50 MB thập phân**, **5 repetitions độc lập/config**, cả upload và download. PC Server nối Ethernet, laptop Client dùng Wi-Fi trên cùng LAN. Chunk không phải kích thước segment TCP.

Trên **PC Server**, thay IPv4 ví dụ bằng địa chỉ thật từ `ipconfig`; chọn storage thử nghiệm mới/rỗng:

```powershell
conda activate et4230
$env:PYTHONPATH = "src"
python scripts/collect_environment.py collect --role server --ip 192.168.1.10 --network-type Ethernet --chunk-size 65536 --output ../et4230-benchmark-results/server-s3.json
python -m server --host 0.0.0.0 --port 5000 --max-clients 10 --chunk-size 65536 --storage-dir ../et4230-benchmark-storage/s3-batch-01 --client-timeout 60
```

Mở TCP port 5000 trên firewall mạng riêng nếu cần. Chuyển file `../et4230-benchmark-results/server-s3.json` từ PC sang laptop; không thu metadata Server bằng cấu hình laptop. Đối chiếu chunk/max_clients trong log `LISTENING` với cấu hình đã khai báo.

Trên **laptop Client**, tạo fixture và kiểm tra kết nối:

```powershell
python scripts/generate_test_files.py --output-dir ../et4230-benchmark-fixtures
Test-NetConnection 192.168.1.10 -Port 5000
```

File phải đúng 1.000.000, 10.000.000 và 50.000.000 byte; generator không tự ghi đè fixture cũ. Sau khi hoàn tất kiểm thử, LAN smoke và review theo mục dưới, chạy ma trận chính thức bằng một lệnh:

```powershell
python scripts/run_benchmark.py --mode benchmark --host 192.168.1.10 --port 5000 --num-clients 1 5 10 --chunk-size 16384 65536 262144 --files-dir ../et4230-benchmark-fixtures --results-dir D:\E\B01 --repeats 5 --server-metadata ../et4230-benchmark-results/server-s3.json --network-type Wi-Fi --download
$LASTEXITCODE
```

Ma trận giữ khoảng **14,64 GB** upload trên Server và thêm khoảng **14,64 GB** download trên laptop, chưa kể fallback copy/log. Kiểm tra dung lượng trước khi chạy. Runner không tự xóa dữ liệu Server.

### Chế độ chạy và phiên bản

`--mode smoke` là mặc định: thử chức năng/LAN smoke với cấu hình rút gọn; PASS chỉ có nghĩa smoke thành công. `--mode benchmark` bắt buộc đủ ma trận ở trên, ít nhất 5 repeats, upload+download, Client Wi-Fi và Server Ethernet; từ chối loopback. Hai chế độ có thư mục kết quả riêng.

LAN smoke và benchmark đều yêu cầu SHA Client và metadata Server đầy đủ 40 ký tự, khớp nhau. Nếu thiếu hoặc khác SHA, runner từ chối trước khi tạo worker. Thu metadata mới trên đúng PC, không sửa SHA trong JSON. Benchmark còn đòi working tree sạch và Python 3.11 ở cả hai máy. Metadata là khai báo từ PC; protocol chưa có lệnh đọc commit của tiến trình Server đang chạy. Xem runbook để giữ runtime ngoài checkout và tránh dirty working tree do file phát sinh.

### Kết quả và cách đọc

Trên Windows, chọn đường dẫn tuyệt đối ngắn ngoài Git cho kết quả (ví dụ `D:\E\B01` trên ổ D có quyền ghi, đổi B01 khi đo đợt mới). Dùng đường dẫn ngắn cho cả smoke và benchmark để tránh lỗi khi ghi tệp `.part` lồng nhiều cấp. Metadata và fixture có thể nằm ở thư mục riêng như lệnh trên.

Mỗi experiment có thư mục UUID riêng dưới `<results-dir>/smoke/` hoặc `<results-dir>/benchmark/` (ví dụ `D:\E\B01` ngoài checkout): `experiment.json`, `raw.csv`, `summary.json` và các thư mục scenario/repetition/Client. Mỗi repetition tạo session/socket mới, tên file remote và download folder riêng. Parent tổng hợp CSV sau khi worker hoàn tất; không dùng nhiều writer trên cùng CSV.

Raw CSV ghi cấu hình, run/session/environment UUID, commit, thời gian, Mbps, checksum, status và lỗi. Summary đếm completed transfers, failures/error rate, mean/median/sample std theo cấu hình và makespan. Dòng FAILED hoặc có validation_error không được tính vào mẫu thành công; source_size không được coi là transferred_bytes khi thất bại.

Raw CSV có `run_mode`; manifest/summary cũng ghi chế độ. Smoke có `acceptance_status=NOT_APPLICABLE` dù `status=PASS`; benchmark ghi `acceptance_status=PASS/FAIL`. Sample cũ được giữ nguyên, không bổ sung cột hoặc đổi nhãn bằng tay.

Exit `0` là PASS của chế độ đã chọn; `1` có worker/transfer không hợp lệ; `2` là lỗi tham số/metadata/I/O. Giữ nguyên raw và lỗi khi phân tích. Throughput dùng cửa sổ request-to-completion của Client, không gồm start barrier, connect hoặc upload source hashing.

### Kiểm chứng và phần còn chờ

Ngày 05/12/2026, bản benchmark dựa trên main `4410a67` đã **208 tests PASS trên Linux/Python 3.11.17**. [Log và source hashes](results/sprint3/samples/verification-2026-12-05/manifest.json). [Sample loopback](results/sprint3/samples/README.md) không phải benchmark LAN chính thức hoặc bằng chứng Windows.

Để lưu log full test trên Windows:

```powershell
conda activate et4230
$env:PYTHONPATH = "src"
New-Item -ItemType Directory -Force ../et4230-benchmark-results/windows-verification | Out-Null
python --version
git rev-parse HEAD
python -m pytest -q tests 2>&1 | Tee-Object -FilePath ../et4230-benchmark-results/windows-verification/pytest.txt
$LASTEXITCODE
```

Trước khi nghiệm thu cần full pytest Windows/Python 3.11 và một smoke upload/download 1 MB qua **hai máy LAN thật**, lưu raw CSV/metadata/checksum/exit code. Lệnh LAN smoke và các bước chuẩn bị nằm trong runbook. Đối chiếu toàn văn comment Jira CN21-19 V1 và phối hợp schema với S3-06. Sau khi tích hợp PR #13, Hưng chạy Windows regression và LAN smoke/E2E rồi mới thu benchmark chính thức trên hai máy; không coi kết quả Linux loopback là bằng chứng đã nghiệm thu Sprint 3.

Cập nhật 08/12/2026: kiểm tra SHA và phân tách smoke/benchmark có regression tests; full suite **230 tests PASS trên Linux/Python 3.11.17**. [Log và source hashes](results/sprint3/samples/verification-2026-12-08/manifest.json). Chưa có bằng chứng Windows/LAN: phải chạy và lưu kết quả thực tế trước khi đóng S3-07.

## 12. Sprint 4 — trình bày kết quả và chuẩn bị bảo vệ

[S4-04 benchmark results](report/sprint4/benchmark-results.md) đã phân tích dataset LAN được bàn giao: 1.440 transfer, 135 session, 54 nhóm và 6 biểu đồ. [Pipeline và artifacts](results/sprint4/official/README.md) chỉ đọc raw tổng experiment `0d359eac-31ec-4af1-b65f-fab529391dd5`, đối chiếu summary, giữ provenance; chờ Hưng review trước khi chốt Done. Không cộng smoke hoặc CSV con vào số liệu.

[Bộ tài liệu bảo vệ](report/defense/README.md) gồm sổ tay bám code, bản đồ repo, 101 câu hỏi có trả lời mẫu/câu hỏi tiếp/dẫn chứng, và [quiz vấn đáp offline](report/defense/quiz.html). Tải HTML rồi mở bằng trình duyệt hoặc xem hướng dẫn chạy local trong bộ tài liệu. Script dựng học liệu chỉ định dạng nội dung ôn tập, không thay pipeline phân tích benchmark.

[Đối chiếu và ghép báo cáo Sprint 4](report/sprint4/report-integration.md) phân định nội dung S4-01/S4-02/S4-04, ghi nhận kết quả Windows do PR #20 báo cáo cùng lần test lỗi trước đó, và các điểm cần giải thích khi bảo vệ. PR #20 chưa merge; kết quả đó không thay raw benchmark LAN chính thức.

Bản trình bày Word/PDF cập nhật dữ liệu LAN: [báo cáo tổng hợp và phần S4-04 riêng](report/sprint4/final/README.md). Times New Roman cỡ 13, có mục lục, danh mục bảng/hình, 4 biểu đồ và phụ lục 54 nhóm; chờ review.
