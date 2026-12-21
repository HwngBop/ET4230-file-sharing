# ET4230 — TCP Client–Server File Sharing

**Học phần:** ET4230 — Mạng máy tính  
**Đề 13:** Chia sẻ tệp Client–Server: tin cậy và tính toàn vẹn  
**Ngôn ngữ:** Python 3.11.x  
**Trạng thái:** Nhóm đã chạy thử trên hai máy trong mạng LAN và hoàn thành đợt đo B01 ngày 19/12/2026. Cả 1.440 lượt truyền đều đủ số byte và khớp SHA-256 trong đợt đo này.

- Để chạy chương trình, xem mục 3–5. Để thử nhanh một tệp 1 MB, xem mục 7.
- Để xem lại số liệu và vẽ 6 biểu đồ từ CSV đã có, xem mục 12. Chỉ cần làm theo mục 11 khi muốn đo lại trên hai máy.
- [Kiến trúc và xử lý đồng thời](report/sprint4/server-and-architecture.md) · [Giao thức](report/sprint4/client-and-protocol.md) · [Kiểm thử lỗi](report/sprint4/integrity-and-faults.md) · [Kết quả thực nghiệm](report/sprint4/benchmark-results.md)

## 1. Mục tiêu và phạm vi

Hệ thống truyền tệp qua TCP socket, có các lệnh `UPLOAD`, `DOWNLOAD`, `LIST`, `QUIT` và đọc/ghi dữ liệu nhị phân theo từng chunk. Phiên bản chỉnh sửa bổ sung SHA-256 end-to-end và kiểm tra file tạm trước khi commit.

| Chức năng | Trạng thái |
| --- | --- |
| Upload / download / list | Đã có, kèm kiểm tra SHA-256 |
| TCP application framing | JSON UTF-8 + `\n`; payload theo `file_size` |
| Chunked file transfer | 64 KiB mặc định |
| SHA-256 upload/download | Đã tích hợp và có regression tests |
| Multi-client đồng thời | Đã tích hợp Server concurrent và runner Sprint 2 |
| Benchmark tham số hóa | 27 cấu hình × 5 lần lặp trên LAN, 720 lượt tải lên và 720 lượt tải xuống |

**Lưu ý:** SHA-256 kiểm tra toàn vẹn dữ liệu, **không phải mã hóa**, không tạo quyền truy cập hay xác thực người gửi. Không truyền dữ liệu nhạy cảm qua mạng chưa tin cậy.

## 2. Cấu trúc repo hiện tại

```text
ET4230-file-sharing/
├── configs/server.json
├── report/protocol.md
├── report/server-guide.md
├── report/client-guide.md
├── report/sprint4/client-and-protocol.md
├── report/sprint4/figures/
├── report/defense/
├── results/sprint4/official/
├── scripts/analyze_benchmark.py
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

`src/server/storage/`, `logs/`, `client_data/uploads/`, `client_data/downloads/` được tạo khi chạy hoặc lúc setup; không commit các tệp runtime hay tệp test lớn. Kết quả benchmark Sprint 3 lưu theo experiment UUID dưới `results/sprint3/<mode>/`; chỉ commit log/CSV nhỏ cần cho kiểm chứng. Dữ liệu B01 nằm trong `results/sprint4/official/source/`. Biểu đồ và bảng số liệu nằm trong `results/sprint4/official/processed/`.

## 3. Yêu cầu môi trường

- Python **3.11.x** (cài riêng trước, không đặt `python==3.11` trong `requirements.txt`).
- Windows 10/11 hoặc Linux; TCP socket hoạt động qua LAN/Wi-Fi.
- Server/Client core chỉ dùng Python standard library.
- `pytest`, `pandas`, `matplotlib`, `psutil` trong `requirements.txt` dùng cho kiểm thử, thu thập thông tin máy và phân tích dữ liệu.

Nếu dùng bản ZIP, giải nén vào đường dẫn ngắn (ví dụ `D:\ET4230`), mở thư mục chứa `requirements.txt`, bỏ qua hai dòng `git clone` và `cd`. Có thể chạy chương trình, pytest và vẽ lại biểu đồ từ bản ZIP. Khi thu dữ liệu LAN bằng `run_benchmark.py`, cả hai máy cần bản Git có cùng commit. Không tự điền SHA cho bản ZIP.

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

### Thử nhanh trước khi trình diễn

Khởi động Server theo mục 4 với kho tệp thử riêng. Từ terminal thứ hai, chạy lệnh dưới đây để tải lên, liệt kê, tải xuống rồi thoát. Nếu chạy trên laptop, thay `127.0.0.1` bằng IPv4 của PC. Dùng tên tệp riêng vì tải lên thành công sẽ thay tệp trùng tên.

```bash
python scripts/smoke_test.py --host 127.0.0.1 --port 5000 --filename demo-et4230-1MB.bin --size 1000000
```

Kết quả kỳ vọng gồm `UPLOAD OK`, `LIST OK`, `DOWNLOAD OK`, `SHA-256 MATCH`, `QUIT OK`. Ghi lại kết quả màn hình, log server và Wireshark `.pcapng` khi chạy hai máy thật.

Kết nối `127.0.0.1` chỉ kiểm tra chức năng trên một máy. Khi trình diễn hai máy, mở thêm nhật ký Server và dùng bộ lọc Wireshark `tcp.port == 5000`. Nếu cần minh họa 10 kết nối, dùng phiên B01 ở mục 12 hoặc thử mục 11 với `--mode smoke --num-clients 10` trên hai máy.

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
- Chỉ dùng raw LAN thực cho phân tích benchmark chính thức; chạy `scripts/analyze_benchmark.py` với thư mục đầu ra mới để giữ nguyên bản đã đối chiếu.
- Lưu minh chứng demo vào `demo/`: ảnh terminal hai máy, Wireshark PCAP, video 3–5 phút khi hoàn thành.
- Không sửa tay số liệu để làm đẹp biểu đồ; giữ cả raw CSV và phương pháp tính.


## 10. Sprint 2 — concurrent test runner

Runner có cấu hình 1/5/10 client, mỗi worker một connection và CSV riêng; tổng hợp sau khi tất cả worker kết thúc. Hướng dẫn chuẩn bị server, chạy Windows/Linux/LAN và tiêu chí concurrency: [report/sprint2-test-plan.md](report/sprint2-test-plan.md).

Server concurrent đã được tích hợp vào `main` qua PR #9; server tuần tự không thể PASS kịch bản nhiều client. Runner không tự thay server. Mẫu đo thật loopback và kết quả kiểm chứng: [report/sprint2-verification.md](report/sprint2-verification.md).


## 11. Sprint 3 — parameterized benchmark runner

Hướng dẫn đầy đủ: [report/sprint3-benchmark-runbook.md](report/sprint3-benchmark-runbook.md). Mở PowerShell ở thư mục gốc trên từng máy. Không dùng thời gian có READY gate của Sprint 2 để so sánh throughput benchmark.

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

Trên **laptop Client**, tạo tệp thử trong một thư mục mới và kiểm tra kết nối:

```powershell
python scripts/generate_test_files.py --output-dir ../et4230-benchmark-fixtures
Test-NetConnection 192.168.1.10 -Port 5000
```

File phải đúng 1.000.000, 10.000.000 và 50.000.000 byte; generator không tự ghi đè fixture cũ. Trước khi chạy toàn bộ ma trận, thử một lượt trên hai máy. Sao chép riêng tệp 1 MB để tránh chạy cả ba kích thước. Kiểm tra thư mục kết quả có quyền ghi và thay địa chỉ IP, ổ đĩa cho đúng máy.

```powershell
$smoke = New-Item -ItemType Directory -Path (Join-Path .. ("smoke-" + [guid]::NewGuid().ToString("N")))
Copy-Item ../et4230-benchmark-fixtures/test_1MB.bin $smoke.FullName
python scripts/run_benchmark.py --mode smoke --host 192.168.1.10 --port 5000 --num-clients 1 --chunk-size 65536 --files-dir $smoke.FullName --results-dir D:\E\smoke --repeats 1 --server-metadata ../et4230-benchmark-results/server-s3.json --network-type Wi-Fi --download
$LASTEXITCODE
```

Khi smoke trả về 0 và cả hai lượt khớp SHA-256, có thể chạy toàn bộ ma trận. Lệnh này tạo dữ liệu mới, mất thời gian và cần dung lượng đĩa như ghi bên dưới.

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

### Kiểm tra phiên bản và lưu log trên Windows

```powershell
python --version
git rev-parse HEAD
git status --short
python -m pytest -q tests 2>&1 | Tee-Object -FilePath ../et4230-pytest.txt
$LASTEXITCODE
```

Lưu thông tin phiên bản cùng kết quả. [Log kiểm thử Windows Sprint 4](results/sprint4/pytest-regression.txt) ghi 290 ca đạt ở lần chạy lại trên Python 3.11.9. [Lần đầu](results/sprint4/pytest-regression-first-run.txt) có một ca lỗi. Số ca trên nhánh hiện tại đã tăng vì nhóm bổ sung kiểm thử phân tích dữ liệu và chạy từ ZIP. Xem [phạm vi và tình huống kiểm thử](report/sprint4/integrity-and-faults.md).

## 12. Tái tạo kết quả LAN B01

Ngày 19/12/2026, một laptop Wi-Fi mở 1, 5 hoặc 10 kết nối TCP tới một PC Ethernet. Hai máy chạy Python 3.11.18 tại [commit dùng để đo](https://github.com/HwngBop/ET4230-file-sharing/commit/fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda). Lệnh sau sử dụng dữ liệu có sẵn, không cần bật Server. Chọn thư mục đầu ra mới, tách khỏi dữ liệu gốc.

```powershell
python scripts/analyze_benchmark.py --source results/sprint4/official/source --output ../et4230-plots
```

Kết quả mong đợi là `Validated 1440 rows, 54 groups; summary MATCH`. Mỗi kết nối tải một tệp lên rồi tải tệp đó về. 27 cấu hình × 5 lần lặp tạo 135 phiên, gồm 720 lượt tải lên và 720 lượt tải xuống. Chỉ lấy [raw.csv cấp thí nghiệm](results/sprint4/official/source/raw.csv). Các tệp con dùng để đối chiếu, không cộng thêm vào số lượt.

| Kết nối trên một laptop | Tải lên mỗi kết nối (Mbps) | Tải xuống mỗi kết nối (Mbps) | Goodput cả phiên (Mbps) |
| ---: | ---: | ---: | ---: |
| 1 | 270,588 | 183,333 | 212,761 |
| 5 | 60,554 | 50,267 | 266,886 |
| 10 | 31,422 | 23,819 | 262,615 |

Ví dụ trên dùng tệp 50 MB, Client 256 KiB và Server 64 KiB. Khi tăng từ 5 lên 10 kết nối, tốc độ từng kết nối giảm và thông lượng tổng thay đổi ít. Mỗi điểm là trung bình 5 phiên. Để tính goodput của một phiên, lấy tổng số byte đã xác minh ở cả hai chiều nhân 8 rồi chia cho thời gian toàn phiên tính bằng giây và chia cho 10⁶. Thời gian này gồm cả thiết lập, băm, đồng bộ và thu dọn. Không cộng tốc độ riêng của từng kết nối.

- [Dữ liệu và cách tính](results/sprint4/official/README.md) · [Bảng tổng hợp](results/sprint4/official/processed/aggregate.csv) · [Mã kiểm tra các tệp](results/sprint4/official/processed/provenance.json)
- Tốc độ theo [số kết nối](results/sprint4/official/processed/clients.png), [bộ đệm](results/sprint4/official/processed/chunk.png) và [cỡ tệp](results/sprint4/official/processed/size.png)
- [Goodput](results/sprint4/official/processed/aggregate.png) · [Thời gian hoàn thành](results/sprint4/official/processed/completion-time.png) · [Tỷ lệ lỗi](results/sprint4/official/processed/error-rate.png)

## 13. Trình diễn và tài liệu của nhóm

1. Trên PC, mở Server với một kho thử riêng và kiểm tra dòng `LISTENING`. Trên laptop, dùng `Test-NetConnection 192.168.1.10 -Port 5000` trong PowerShell, thay `192.168.1.10` bằng địa chỉ thật.
2. Chạy thử 1 MB theo mục 7. Khi trình bày, mở hai cửa sổ để chỉ ra cùng một tên tệp, kết quả SHA-256 và mã kết nối trong log.
3. Giải thích cách phân biệt header và dữ liệu nhị phân, sau đó minh họa `FILE_BUSY` và `SERVER_BUSY` bằng [các ca kiểm thử](report/sprint4/client-and-protocol.md).
4. Dùng bảng ở mục 12 để giải thích vì sao 10 kết nối từ một laptop không tương đương với 10 máy. Nếu mạng tại phòng bảo vệ không ổn định, trình diễn trên localhost và dùng số liệu B01 cho phần LAN.

[Kiến trúc](report/sprint4/figures/ET4230-F02.svg) · [Vòng đời kết nối](report/sprint4/figures/ET4230-F04.svg) · [Xử lý lỗi](report/sprint4/frame-05-integrity-flow.svg) · [Thiết kế thực nghiệm](report/sprint4/figures/ET4230-F06.svg)

[Kiểm tra trước khi nộp](report/sprint4/final-checklist.md) · [Phân công và lịch sử đóng góp](report/sprint4/report-integration.md) · [Bản thảo báo cáo](report/sprint4/final/README.md) · [Sổ tay bảo vệ](report/defense/README.md) · [101 câu hỏi](report/defense/question-bank.md) · [Quiz mở ngoại tuyến](report/defense/quiz.html)
