# Sprint 3 — Cấu hình Chunk Size trên TCP Server (`CN21-20` / `S3-02`)

## 1. Cấu hình CLI và JSON

Server đọc cấu hình mặc định từ `configs/server.json` và cho phép ghi đè qua tham số dòng lệnh `--chunk-size`:

- **Mặc định (`configs/server.json` & `ServerConfig`):** `chunk_size = 65536` (`64 KiB`).
- **Miền giá trị hợp lệ (`ServerConfig.__post_init__`):** số nguyên `int` (không chấp nhận `bool`, `float`, chuỗi) trong đoạn `[1, 1048576]` byte (`1 B` đến `1 MiB`). Các giá trị `<= 0` hoặc `> 1048576` bị từ chối ngay khi khởi tạo config/CLI.
- **Ba mức chuẩn cho thực nghiệm Sprint 3 (KiB nhị phân):**
  - `16 KiB` = `16384` bytes (`--chunk-size 16384`)
  - `64 KiB` = `65536` bytes (`--chunk-size 65536`)
  - `256 KiB` = `262144` bytes (`--chunk-size 262144`)

Khi Server bắt đầu lắng nghe, bản ghi log `LISTENING` ở đầu phiên ghi rõ `chunk_size` và `max_clients` hiện hành để đối chiếu với metadata thực nghiệm mà không làm thay đổi schema log của từng lệnh transfer.

---

## 2. Ngữ nghĩa trong Data Path & Contract với Client / Runner

1. **Điều khiển trực tiếp kích thước buffer đọc/ghi ở tầng ứng dụng:**
   - **`UPLOAD` (`FileServer._upload`):** mỗi vòng lặp gọi `connection.receive_chunk(min(remaining, self.config.chunk_size))`, cập nhật streaming `SHA-256` và ghi vào file tạm `.uploads/*.part`. Không có hằng số `65536` hard-code trong luồng nhận payload.
   - **`DOWNLOAD` (`FileServer._download`):** mỗi vòng lặp đọc `stream.read(min(remaining, self.config.chunk_size))`, gửi qua `connection.sock.sendall(chunk)` và cập nhật streaming `SHA-256`.
2. **Độc lập với ranh giới gói TCP (TCP Byte-Stream Semantics):**
   - `chunk_size` là kích thước bộ đệm mỗi lần gọi syscall đọc/ghi ở tầng ứng dụng, **không phải** kích thước frame trên dây và không giả định một lần `send()` tương ứng một lần `recv()`.
   - `chunk_size` của Client và `chunk_size` của Server có thể khác nhau (ví dụ Server cố định `65536` khi Client quét ma trận `16384 / 65536 / 262144`, hoặc cả hai phía cùng đổi sang `16384 / 65536 / 262144`).
   - Hỗ trợ mọi kích thước tệp không chia hết cho `chunk_size` (bao gồm các fixture hệ thập phân `1,000,000` / `10,000,000` / `50,000,000` byte, file rỗng `0` byte và file lẻ byte) nhờ giới hạn `min(remaining, self.config.chunk_size)`.
3. **Bảo toàn toàn bộ cơ chế an toàn & đồng thời của Sprint 2:**
   - Giữ nguyên `max_clients = 10` (mặc định), trả `ERROR/SERVER_BUSY` khi vượt ngưỡng kết nối.
   - Giữ nguyên khóa độc quyền theo tên file `FileStorage.locked(filename, owner=connection_id)` (`ERROR/FILE_BUSY` trước `READY`/`OK`) và `release_all(connection_id)` trong `finally`.
   - Giữ nguyên staging `.part`, kiểm tra đủ `file_size` + `SHA-256` trước khi `commit_upload()` (`os.replace`). Không giữ global lock trong lúc truyền payload.

---

## 3. Lệnh chạy Server theo từng cấu hình Sprint 3

Chạy từ thư mục gốc repository (Windows PowerShell):

```powershell
$env:PYTHONPATH = "src"

# 1. Cấu hình 16 KiB (16384 bytes)
python scripts/collect_environment.py collect --role server --ip <SERVER_LAN_IP> --network-type Ethernet --chunk-size 16384 --output results/server-s3-16k.json
python -m server --host 0.0.0.0 --port 5000 --max-clients 10 --chunk-size 16384 --storage-dir ./benchmark-storage/s3-16k --client-timeout 60

# 2. Cấu hình 64 KiB (65536 bytes - mặc định)
python scripts/collect_environment.py collect --role server --ip <SERVER_LAN_IP> --network-type Ethernet --chunk-size 65536 --output results/server-s3-64k.json
python -m server --host 0.0.0.0 --port 5000 --max-clients 10 --chunk-size 65536 --storage-dir ./benchmark-storage/s3-64k --client-timeout 60

# 3. Cấu hình 256 KiB (262144 bytes)
python scripts/collect_environment.py collect --role server --ip <SERVER_LAN_IP> --network-type Ethernet --chunk-size 262144 --output results/server-s3-256k.json
python -m server --host 0.0.0.0 --port 5000 --max-clients 10 --chunk-size 262144 --storage-dir ./benchmark-storage/s3-256k --client-timeout 60
```

---

## 4. Kiểm thử tự động & Bằng chứng Regression

```powershell
$env:PYTHONPATH = "src"
python -m pytest -v tests/test_server_chunk_benchmark.py
python -m pytest -q
```

- **Full regression log (`161 passed`, Windows 64-bit, Python 3.12.6):** [results/sprint3/server-regression/pytest-full.txt](../results/sprint3/server-regression/pytest-full.txt)
- **Log chạy thực `python -m server --chunk-size 16384 / 65536 / 262144` + `scripts/smoke_test.py` (`size=1000000`, `SHA-256 MATCH`):** [results/sprint3/server-regression/chunk-smoke.log](../results/sprint3/server-regression/chunk-smoke.log)
- **Lưu ý môi trường:** Máy phát triển hiện cài Python 3.12.6 (chưa có Python 3.11 cục bộ); trước khi merge cần chạy kiểm tra lại `pytest` trên Python 3.11 và phối hợp thử nghiệm ma trận 16/64/256 KiB trên LAN thực tế cùng Client/Runner.
