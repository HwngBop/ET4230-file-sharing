# Báo cáo Kỹ thuật: Kiến trúc Hệ thống, TCP Server Đồng thời & Cấu hình (`S4-01` / `CN21-26`)

**Học phần:** ET4230 — Mạng máy tính  
**Đề 13:** Chia sẻ tệp Client–Server: tin cậy và tính toàn vẹn  
**Nhánh tham chiếu:** `main` (`fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`)  
**Phạm vi tài liệu:** Kiến trúc tổng thể hệ thống, tầng giao thức ứng dụng, vòng đời TCP, mô hình Server đa luồng đồng thời, quản lý tài nguyên/khóa tệp, cấu hình `chunk_size` và đối chiếu kiểm thử trên mã nguồn thực tế `main`.

> **Nguyên tắc trung thực kỹ thuật:** Mọi mô tả dưới đây được đối chiếu trực tiếp với mã nguồn `src/server/`, `src/common/protocol.py`, `configs/server.json`, `scripts/` và bộ kiểm thử trong `tests/` tại commit `fc4d43f`. Tài liệu **không gán** các tính năng chưa triển khai trong `main` và phân tách rạch ròi giữa số liệu loopback đã lưu trong repo với dữ liệu LAN hai máy thật đang chờ nghiệm thu.

---

## 1. Kiến trúc tổng thể hệ thống (PC Ethernet ↔ Laptop Wi-Fi)

Hệ thống được thiết kế theo mô hình **Client–Server qua TCP/IPv4** trong mạng cục bộ (LAN):

- **Phía Server (PC nối Ethernet):** Chạy tiến trình Python (`python -m server`), lắng nghe kết nối TCP trên cổng cấu hình (`0.0.0.0:5000`), quản lý vùng lưu trữ dùng chung `FileStorage` (thư mục đích + vùng tạm `.uploads/*.part`) và ghi nhật ký có cấu trúc JSON Lines (`logs/server.log`).
- **Phía Client (Laptop nối Wi-Fi):** Chạy `FileClient` ([src/client/client.py](../../src/client/client.py)) hoặc runner đo đạc ([scripts/run_concurrent.py](../../scripts/run_concurrent.py), [scripts/run_benchmark.py](../../scripts/run_benchmark.py)). Một tiến trình runner hoặc nhiều người dùng có thể mở đồng thời từ 1, 5 đến 10 kết nối TCP độc lập tới cùng địa chỉ IPv4 LAN của PC Server.

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}, "flowchart": {"nodeSpacing": 35, "rankSpacing": 45}}}%%
flowchart TD
    subgraph ClientSide["Laptop Client (Wi-Fi LAN)"]
        direction LR
        C1["Client #1..#10\nMỗi Worker 1 TCP Socket độc lập"]
        C11["Client #11\nKết nối vượt max_clients"]
    end

    LAN["Mạng LAN (PC Ethernet <-> Laptop Wi-Fi)\nTCP/IPv4 Port 5000 | JSON UTF-8 + LF + Raw Payload"]

    subgraph ServerSide["PC Server (Ethernet LAN) — FileServer"]
        direction TB
        Accept["Main Thread: serve_forever()\nlistener.accept()"]
        Gate{"active_clients < max_clients (10)?"}
        Busy["_reject_busy_client()\nERROR/SERVER_BUSY\nSHUT_WR + drain -> close()"]
        Workers["Worker Threads (Bounded)\n_client_worker()\nConnection(client) + timeout"]
        Storage["Shared FileStorage (1 instance)\nFileLockManager.locked()\nFILE_BUSY nếu trùng tên tệp"]
        Disk[("Storage Directory\n.uploads/*.part -> os.replace()")]
        Log["Logging (EventFormatter)\nstderr + logs/server.log"]
    end

    C1 --> LAN
    C11 --> LAN
    LAN --> Accept
    Accept --> Gate
    Gate -- "Không (>= 10)" --> Busy
    Gate -- "Có (< 10)" --> Workers
    Workers -- "UPLOAD / DOWNLOAD\nchunk = 65536 B" --> Storage
    Storage --> Disk
    Workers -. "connection_id" .-> Log
    Busy -. "SERVER_BUSY" .-> Log
```

### Các lớp thành phần chính trên Server

| Thành phần | Tệp nguồn | Trách nhiệm chính |
| --- | --- | --- |
| Entry point | [src/server/__main__.py](../../src/server/__main__.py) | Gọi `server.server.main()` khi chạy `python -m server` |
| Cấu hình & Validation | [src/server/config.py](../../src/server/config.py), [configs/server.json](../../configs/server.json) | Đọc JSON config, áp dụng CLI overrides, kiểm tra miền giá trị hợp lệ |
| TCP Server & Workers | [src/server/server.py](../../src/server/server.py) | Vòng lặp `accept()`, admission `max_clients`, cấp phát worker thread, xử lý command và shutdown |
| Lưu trữ & Khóa tệp | [src/server/storage.py](../../src/server/storage.py) | Validate tên tệp (`path_for`), khóa độc quyền theo tên tệp (`FileLockManager`, `locked`), staging `.part` và `os.replace()` |
| Đóng gói khung dây | [src/common/protocol.py](../../src/common/protocol.py) | Lớp `Connection` (buffer đọc riêng từng socket), `encode_header()`, `ProtocolError`, `PeerDisconnected` |
| Ghi log có cấu trúc | [src/server/logging_config.py](../../src/server/logging_config.py) | `EventFormatter` và `RotatingFileHandler` (tối đa 5 MiB, giữ 2 bản backup) |

---

## 2. Giao thức tầng ứng dụng (JSON UTF-8 + LF)

Giao thức tầng ứng dụng giữ nguyên thiết kế framing của Sprint 1 trong [src/common/protocol.py](../../src/common/protocol.py) và đặc tả [report/protocol.md](../protocol.md), không thêm bước greeting khi `connect()` và không thêm length-prefix nhị phân:

```text
Luồng byte TCP trên một kết nối:
[JSON header 1 (UTF-8, 1 dòng)][0x0A '\n'] [file_size byte dữ liệu nhị phân (nếu có)] [JSON header 2][0x0A '\n'] ...
```

### Quy tắc framing bắt buộc

1. **Header (`MAX_HEADER_BYTES = 65536`):** Là một JSON object mã hóa UTF-8 trên một dòng duy nhất (dùng `separators=(",", ":")`, `allow_nan=False`), kết thúc bằng byte LF (`\n`), tổng độ dài **tối đa 65.536 byte** tính cả `\n` ([src/common/protocol.py#L9-L78](../../src/common/protocol.py#L9-L78)).
2. **Buffer tách biệt theo từng kết nối:** Mỗi Worker khởi tạo một đối tượng `Connection(client)` sở hữu `self.buffer = bytearray()` riêng ([src/common/protocol.py#L23-L28](../../src/common/protocol.py#L23-L28)). Khi `recv()` đọc gộp nhiều JSON frame hoặc đọc lẫn phần đầu của binary payload vào buffer, `receive_header()` chỉ tiêu thụ đến byte `\n`, giữ phần dư lại trong `self.buffer` để các lần gọi `receive_chunk(maximum)` hoặc `receive_header()` kế tiếp đọc đúng ranh giới.
3. **Payload nhị phân thuần theo độ dài:** Ngay sau header `READY` (chiều `UPLOAD`) hoặc `OK` (chiều `DOWNLOAD`) với `file_size >= 0`, hai bên truyền đúng `file_size` byte nguyên bản, không mã hóa base64 và không chèn ký tự phân tách.

### Chuỗi thông điệp của 4 lệnh hỗ trợ (`_handle_client`)

| Lệnh | Trình tự khung thông điệp trên dây | Hành vi phía Server |
| --- | --- | --- |
| `UPLOAD` | Client gửi `{"command":"UPLOAD","filename":...,"file_size":N,"sha256":...}` → Server gửi `READY` → Client gửi `N` byte → Server gửi `SUCCESS` (kèm `sha256` thực tế) | Kiểm tra `path_for()`, `file_size`, `max_file_size`, định dạng `sha256` 64-hex; chiếm lock `storage.locked()`; ghi `.uploads/*.part`; tính SHA-256 streaming; kiểm tra khớp hash (nếu Client có gửi); `os.replace()`; trả `SUCCESS` sau khi nhả lock |
| `DOWNLOAD` | Client gửi `{"command":"DOWNLOAD","filename":...}` → Server gửi `OK` (`file_size`) → Server gửi `N` byte → Server gửi `SUCCESS` (`sha256`) | Chiếm lock `storage.locked()`; mở tệp bằng `open_download()`; bật cờ `connection.sending_payload = True` để chặn gửi JSON lỗi chen giữa byte nhị phân; đọc từng chunk tối đa `config.chunk_size`, cập nhật SHA-256 và gửi bằng `sendall()` |
| `LIST` | Client gửi `{"command":"LIST"}` → Server gửi `{"status":"OK","command":"LIST","files":[...]}` | Gọi `storage.list_files()` liệt kê các tệp hợp lệ đã commit (bỏ qua `.uploads/`, thư mục con, symlink, `.gitkeep`) theo thứ tự sắp xếp |
| `QUIT` | Client gửi `{"command":"QUIT"}` → Server gửi `{"status":"OK","command":"QUIT"}` | Ghi log `SUCCESS`, thoát vòng lặp worker và đóng socket sạch sẽ |

---

## 3. Vòng đời TCP và Mô hình Multi-Client Worker/Thread

```mermaid
%%{init: {"themeVariables": {"fontSize": "18px"}}}%%
stateDiagram-v2
    direction TB
    [*] --> Listening: start() - bind + listen
    Listening --> AcceptCheck: accept() nhận socket mới
    AcceptCheck --> BusyReject: active_clients >= max_clients
    BusyReject --> Listening: SERVER_BUSY + drain + close()
    AcceptCheck --> WorkerActive: active_clients < max_clients (cấp conn-N)
    WorkerActive --> HandleCommands: settimeout + Connection(client)
    HandleCommands --> HandleCommands: LIST / UPLOAD / DOWNLOAD / FILE_BUSY
    HandleCommands --> Cleanup: QUIT / EOF / TIMEOUT / Fatal Error
    Cleanup --> [*]: finally - release_all(conn-N) + close()
```

### 3.1. Vòng đời TCP của Main Thread và từng Worker

1. **Khởi tạo & Lắng nghe (`FileServer.start()`, [src/server/server.py#L59-L83](../../src/server/server.py#L59-L83)):**
   - Tạo socket TCP/IPv4 (`AF_INET`, `SOCK_STREAM`). Trên Windows bật `SO_EXCLUSIVEADDRUSE` để tránh tiến trình khác chiếm trùng cổng; trên POSIX bật `SO_REUSEADDR`.
   - Gọi `listener.bind((host, port))` và `listener.listen(max(16, self.config.max_clients * 2))`. Tham số `backlog` được đặt tối thiểu `16` (lớn hơn `max_clients = 10`) nhằm yêu cầu tăng sức chứa hàng đợi kết nối chờ của kernel (trong giới hạn cho phép của hệ điều hành) khi nhiều Client kết nối đồng thời trước lúc vòng `accept()` kịp xử lý, chứ không phải cam kết tuyệt đối không rơi gói `SYN` nếu hàng đợi đầy.
   - Đặt `listener.settimeout(0.5)` giúp vòng lặp `serve_forever()` kiểm tra cờ `self.stopping` định kỳ thay vì bị treo vô hạn ở `accept()` khi shutdown.
2. **Tiếp nhận & Điều phối (`FileServer._accept_client()`, [src/server/server.py#L103-L139](../../src/server/server.py#L103-L139)):**
   - Main thread **không xử lý truyền tệp trực tiếp**. Mỗi kết nối được cấp một mã định danh tăng dần `conn-<seq>` dưới khóa `self._lock`.
   - Nếu `len(self._active_clients) < self.config.max_clients`, Server đăng ký socket vào `self._active_clients[connection_id]` và tạo `threading.Thread` (`daemon=True`, tên `client-worker-conn-<seq>`) chạy `_client_worker()`.
   - `self._lock` chỉ bảo vệ việc đọc/ghi hai dictionary theo dõi (`_active_clients`, `_workers`) và bộ đếm `_connection_seq` — **tuyệt đối không giữ global lock trong lúc chờ mạng hoặc đọc/ghi đĩa**.
3. **Cách ly lỗi & Timeout theo từng kết nối (`FileServer._client_worker()` & `_handle_client()`, [src/server/server.py#L187-L297](../../src/server/server.py#L187-L297)):**
   - Mỗi Worker đặt `client.settimeout(self.config.client_timeout)` riêng trên socket của mình. Khi Client A đứng yên quá `client_timeout` (mặc định `30.0` giây), chỉ socket của Client A phát sinh `socket.timeout` → nhận `ERROR/TIMEOUT` → thoát Worker và giải phóng slot; các Client khác không bị ảnh hưởng.
   - Khi Client ngắt kết nối đột ngột giữa header/payload (`PeerDisconnected` hoặc `OSError`), khối `finally:` trong `_handle_client()` luôn gọi `self.storage.release_all(connection_id)` và khối `finally:` trong `_client_worker()` luôn đóng socket (`with client:`) và gỡ bỏ `connection_id` khỏi `_active_clients`, `_workers`.
   - Nếu đang gửi binary payload của `DOWNLOAD` (`connection.sending_payload == True`) mà xảy ra lỗi, `_send_error()` bỏ qua việc gửi JSON error để tránh làm hỏng luồng byte của Client ([src/server/server.py#L236-L242](../../src/server/server.py#L236-L242)).
4. **Dừng Server an toàn (`FileServer.close()`, [src/server/server.py#L199-L227](../../src/server/server.py#L199-L227)):**
   - Đặt `self.stopping = True`, đóng `listener` để ngừng nhận kết nối mới.
   - Lấy snapshot danh sách socket và worker thread đang hoạt động dưới `self._lock`, gọi `shutdown(SHUT_RDWR)` và `close()` lên từng client socket để đánh thức các Worker đang chặn ở `recv()`/`sendall()`.
   - Gọi `worker.join(timeout=5.0)` chờ các Worker thoát sạch sẽ (các Worker tự xóa tracking trong `finally:`).

---

## 4. Giới hạn kết nối `max_clients`, cơ chế `SERVER_BUSY` và `FILE_BUSY`

### 4.1. Giới hạn `max_clients` & xử lý quá tải `SERVER_BUSY`

- **Cấu hình:** `max_clients` mặc định bằng `10` ([configs/server.json#L9](../../configs/server.json#L9), [src/server/config.py#L21](../../src/server/config.py#L21)), miền hợp lệ `[1, 65535]` (kiểu `int`, không chấp nhận `bool`).
- **Luồng từ chối (`_reject_busy_client()`, [src/server/server.py#L141-L185](../../src/server/server.py#L141-L185)):**
  - Khi số kết nối đang phục vụ đạt `max_clients`, kết nối thứ `max_clients + 1` không được tạo worker thread.
  - Server gửi ngay JSON frame:
    ```json
    {"status":"ERROR","code":"SERVER_BUSY","message":"Server has reached max_clients limit"}
    ```
  - Sau khi gửi, Server gọi `client.shutdown(socket.SHUT_WR)` và thực hiện **bounded socket drain** (đọc tối đa 1.0 giây các byte request mà Client có thể đã gửi sẵn trước khi đóng socket). Cơ chế này khắc phục lỗi TCP `RST` trên Windows khiến Client chưa kịp đọc JSON `SERVER_BUSY` đã gặp `ConnectionAbortedError` (đã tích hợp từ PR #12).
  - `SERVER_BUSY` là lỗi **fatal**: Server đóng socket ngay sau khi từ chối, còn Client phải reset phiên và kết nối lại thủ công khi Server trống slot.

### 4.2. Khóa tệp đồng thời `FILE_BUSY` (`FileStorage` & `FileLockManager`)

Server dùng chung **một** instance `self.storage = FileStorage(config.storage_dir)` cho toàn bộ kết nối ([src/server/server.py#L24](../../src/server/server.py#L24)). Khóa tệp được hiện thực trong [src/server/storage.py#L73-L117](../../src/server/storage.py#L73-L117):

- **Chính sách khóa độc quyền không chặn (non-blocking exclusive lock):**
  - `FileLockManager` dùng một `threading.Lock()` nội bộ (`_guard`) chỉ để bảo vệ thao tác kiểm tra/thêm/xóa dictionary `self._held` (`key -> (token, owner)`), **không giữ mutex khi truyền mạng hay đọc/ghi file**.
  - Chuẩn hóa khóa bằng `os.path.normcase(filename)` ([src/server/storage.py#L84](../../src/server/storage.py#L84)) để trên Windows các tên `sample.bin` và `SAMPLE.BIN` được xem là cùng một tài nguyên.
  - Mỗi lần acquire sinh một UUID `token` duy nhất; thao tác `release(filename, token)` chỉ xóa khóa nếu khớp token, ngăn việc giải phóng nhầm khóa thuộc Client khác.
- **Tích hợp trong `FileServer._upload()` và `_download()`:**
  - `with self.storage.locked(request.get("filename"), owner=context.get("connection_id", "")):` được đặt **trước** khi tạo `.part`/gửi `READY` (ở `_upload`, [src/server/server.py#L313](../../src/server/server.py#L313)) và **trước** `open_download()`/gửi `OK` (ở `_download`, [src/server/server.py#L349](../../src/server/server.py#L349)).
  - Nếu tên tệp đang bị kết nối khác giữ khóa (cả `UPLOAD` lẫn `DOWNLOAD`), `locked()` ném `FileBusyError` — một lớp con của `ProtocolError("FILE_BUSY", ..., fatal=False)`.
  - `FILE_BUSY` là lỗi **recoverable**: Server trả JSON lỗi `FILE_BUSY`, **không đọc/gửi payload** và **giữ nguyên kết nối TCP** để Client thực hiện lệnh khác (`LIST`, upload file tên khác, hoặc thử lại sau).
  - Các tệp khác tên nhau không chặn nhau và được các Worker truyền tải hoàn toàn song song.
  - Khi kết nối kết thúc bất thường, khối `finally:` trong `_handle_client()` gọi `self.storage.release_all(connection_id)` ([src/server/server.py#L297](../../src/server/server.py#L297)) để bảo đảm không sót khóa bị treo.

### So sánh hợp đồng xử lý `SERVER_BUSY` vs `FILE_BUSY`

| Tiêu chí | `SERVER_BUSY` | `FILE_BUSY` |
| --- | --- | --- |
| Điều kiện phát sinh | Số kết nối active đã đạt `max_clients` | Tên tệp đích đang bị một kết nối khác khóa (`UPLOAD` hoặc `DOWNLOAD`) |
| Thời điểm phản hồi | Ngay sau `accept()`, không tạo Worker | Trước `READY` (`UPLOAD`) hoặc trước `OK` (`DOWNLOAD`) |
| Trạng thái kết nối | **Fatal** — Server gửi lỗi, drain ngắn rồi đóng socket | **Recoverable** — Giữ kết nối TCP sống cho các lệnh tiếp theo |
| Ảnh hưởng tới Client khác | 10 phiên đang chạy vẫn hoạt động bình thường | Các Client thao tác trên tên tệp khác vẫn chạy song song |

---

## 5. Cấu hình Server và `chunk_size = 65536`

### 5.1. Tham số cấu hình ([src/server/config.py](../../src/server/config.py), [configs/server.json](../../configs/server.json))

| Tham số JSON | Cờ CLI | Mặc định | Miền hợp lệ | Ý nghĩa |
| --- | --- | --- | --- | --- |
| `host` | `--host` | `"0.0.0.0"` | Chuỗi không rỗng | Địa chỉ IPv4 lắng nghe trên Server |
| `port` | `--port` | `5000` | `int` trong `[0, 65535]` | Cổng TCP lắng nghe (`0` để OS cấp phát tự động khi test) |
| `storage_dir` | `--storage-dir` | `src/server/storage` | Đường dẫn thư mục | Thư mục chia sẻ tệp và staging `.uploads/` |
| `log_file` | `--log-file` | `logs/server.log` | Đường dẫn tệp | Tệp nhật ký JSON Lines |
| `chunk_size` | `--chunk-size` | `65536` | `int` trong `[1, 1048576]` | Kích thước bộ đệm đọc/ghi tối đa mỗi vòng lặp (byte) |
| `client_timeout` | `--client-timeout` | `30.0` | `int`/`float` trong `(0, 86400]` | Timeout không hoạt động I/O trên mỗi socket Client (giây) |
| `max_file_size` | `--max-file-size` | `1073741824` | `int` trong `[0, 2^63 - 1]` | Kích thước tệp tối đa cho phép upload (1 GiB) |
| `max_clients` | `--max-clients` | `10` | `int` trong `[1, 65535]` | Số kết nối Client đồng thời tối đa |

### 5.2. Vai trò của `chunk_size = 65536` trên Server

1. **Trong đường dẫn dữ liệu của Server:**
   - Khi nhận `UPLOAD`: `connection.receive_chunk(min(remaining, self.config.chunk_size))` ([src/server/server.py#L323](../../src/server/server.py#L323)) giới hạn kích thước đọc mỗi lần từ buffer/socket, sau đó ghi ra `.uploads/*.part` và cập nhật streaming SHA-256.
   - Khi gửi `DOWNLOAD`: `stream.read(min(remaining, self.config.chunk_size))` ([src/server/server.py#L362](../../src/server/server.py#L362)) đọc tối đa `chunk_size` byte từ đĩa mỗi lượt rồi đưa xuống `sendall()`.
2. **Chính sách cấu hình trong Benchmark Sprint 3:**
   - Server hỗ trợ tùy biến `--chunk-size` (đã kiểm chứng với `16384`, `65536`, `262144` byte ở [tests/test_server_chunk_benchmark.py](../../tests/test_server_chunk_benchmark.py) và ghi rõ `chunk_size` vào bản ghi log `LISTENING` ở [src/server/server.py#L76-L83](../../src/server/server.py#L76-L83)).
   - Tuy nhiên, theo hợp đồng thực nghiệm `S3-01 V1` chốt trong [report/sprint3-benchmark-runbook.md#L7-L9](../sprint3-benchmark-runbook.md#L7-L9) và kiểm tra `validate_acceptance_config()` trong [scripts/run_benchmark.py#L118-L119](../../scripts/run_benchmark.py#L118-L119), **Server cố định `chunk_size = 65536` (64 KiB)** khi chạy benchmark LAN chính thức, trong khi biến thiên `16384 / 65536 / 262144` được quét ở bộ đệm phía Client.

---

## 6. Phân biệt Application Chunks và Network Packets

Một nguyên tắc cốt lõi của lập trình socket TCP trong hệ thống là **không đồng nhất `chunk_size` tầng ứng dụng với kích thước gói tin tầng mạng**:

| Tiêu chí | Application Chunk (Tầng Ứng dụng) | Network Packet / Segment (Tầng Giao vận & Liên kết) |
| --- | --- | --- |
| **Định nghĩa** | Kích thước khối byte mà `FileServer` hoặc `FileClient` đọc/ghi mỗi vòng lặp (`chunk_size = 65536` byte = 64 KiB) | TCP segment (tầng Transport) đóng gói trong IP packet / Ethernet frame (tầng Network/Link) |
| **Kích thước điển hình** | Cấu hình bởi phần mềm: `16384`, `65536`, `262144` byte | Giới hạn bởi MTU mạng (Ethernet chuẩn 1500 byte → IP+TCP header 40 byte → **MSS ≈ 1460 byte**; có thể gộp qua TSO/GSO ở NIC nhưng trên dây vẫn chia theo MTU) |
| **Ranh giới dữ liệu** | Do ứng dụng tự kiểm soát thông qua trường `file_size` trong JSON header | **TCP là byte stream không bảo toàn ranh giới thông điệp:** một lần `sendall(65536)` tạo ra nhiều TCP segment; một lần `recv(65536)` có thể trả về ít hơn (1460 B, 4 KiB...) hoặc gộp dữ liệu nhiều lần gửi |
| **Độc lập hai đầu** | Client gửi/nhận với `16384` hay `262144` vẫn làm việc bình thường với Server cấu hình `65536` | Hai đầu thương lượng MSS lúc bắt tay 3 bước (`SYN`/`SYN-ACK`) và dùng cửa sổ trượt TCP (`rwnd`, `cwnd`) độc lập với `chunk_size` của Python |
| **Tệp không chia hết** | `min(remaining, self.config.chunk_size)` bảo đảm lần đọc/ghi cuối cùng ở tầng ứng dụng chỉ xử lý đúng phần byte dư để tổng khớp `file_size` (ví dụ `1.000.000`, `10.000.000`, `50.000.000` byte) | Stack TCP của hệ điều hành tự chia hoặc gộp các lần ghi của ứng dụng thành các segment phù hợp với MSS/cửa sổ trượt; tầng ứng dụng không kiểm soát hay đảm bảo segment cuối trên dây trùng khớp ranh giới phần dư đó |

---

## 7. Ví dụ Concurrent 10 Client và Trạng thái Bằng chứng LAN

### 7.1. Tình trạng bằng chứng thực nghiệm trên nhánh `main` (`fc4d43f`)

Theo rà soát trung thực toàn bộ nhánh `main`:
- **Chưa có kết quả chạy LAN hai máy (PC Ethernet ↔ Laptop Wi-Fi) cho 10 Client được commit trên `main`.** Cụ thể, tệp [results/sprint3/samples/verification-2026-12-08/manifest.json#L20-L21](../../results/sprint3/samples/verification-2026-12-08/manifest.json#L20-L21) và [README.md#L308](../../README.md#L308) ghi nhận rõ: `two_host_lan_smoke: NOT RUN`, `windows_full_pytest: NOT RUN` (tại đợt kiểm chứng Linux 08/12/2026).
- Các dữ liệu chạy thật **10 Client đồng thời** hiện có sẵn trong repo là các phiên **Linux loopback (`127.0.0.1`, `same_host=true`)** chạy với đúng code Server concurrent của dự án. Vì vậy tài liệu trình bày chi tiết ví dụ 10 Client từ dữ liệu thật trong repo, đồng thời **không gán nhãn đây là tốc độ LAN thật** và giữ mục chờ điền số liệu khi nhóm chạy nghiệm thu LAN hai máy.

### 7.2. Ví dụ thực tế 10 Client đồng thời từ mẫu đã lưu trong repo

#### Ví dụ A — Phiên kiểm chứng concurrency 10 Client (`results/sprint2-samples/clients-10/`)

- **Nguồn dữ liệu:** [results/sprint2-samples/clients-10/environment.json](../../results/sprint2-samples/clients-10/environment.json), [summary.json](../../results/sprint2-samples/clients-10/summary.json), [all-transfers.csv](../../results/sprint2-samples/clients-10/all-transfers.csv), [runner.log](../../results/sprint2-samples/clients-10/runner.log).
- **Cấu hình phiên (`session_id = 9952f39d-e52a-4562-bdb0-4dfa6289f2d2`):**
  - Môi trường: Linux (`127.0.0.1`, loopback), Python `3.12.14`, Server concurrent (`max_clients = 10`, `chunk_size_bytes = 65536`).
  - Khối lượng: **10 Client** (`client-01` đến `client-10`), mỗi Client kết nối bằng cổng TCP nguồn riêng (`46956`–`47036`) tới cùng một Server socket (cổng `44779`), upload và download 3 tệp `1.000.000`, `10.000.000`, `50.000.000` byte → **tổng cộng 60 lượt truyền**.
- **Bằng chứng xử lý đồng thời thực sự (READY gate trong `summary.json`):**
  - `all_ready_before_payload = true`, `ready_gate_broken = false`: cả 10 worker đều đã nhận được phản hồi `READY` từ Server **trước khi bất kỳ worker nào gửi payload** của lượt upload đầu tiên (`ready_times_s` từ `455.708601 s` của `client-03` đến `455.744040 s` của `client-01`, trước `payload_release_times_s` sớm nhất là `455.744099 s`).
  - Khoảng chồng lấn xử lý sau READY: `shared_processing_overlap_s = 0.098573 s`.
  - Khoảng chồng lấn truyền payload sau khi mở gate: `shared_payload_completion_overlap_s = 0.096855 s`.
  - Kết quả: **60/60 dòng `SUCCESS`**, `checksum_match = true`, `runner.log` ghi nhận toàn bộ `client-01`..`client-10: PASS`, `concurrency: PASS`, `scenario: PASS`.

Trích xuất một phần dữ liệu thực tế từ [results/sprint2-samples/clients-10/all-transfers.csv](../../results/sprint2-samples/clients-10/all-transfers.csv) (lưu ý: lượt `upload` `test_10MB.bin` đầu tiên bao gồm thời gian chờ READY gate):

| Client ID | Hướng | Tên tệp gốc | Kích thước (byte) | `chunk_size` | Thời gian (s) | Throughput (Mbps) | Checksum |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `client-01` | `upload` | `test_10MB.bin` | 10,000,000 | 65536 | 0.261676 | 305.72 | `true` |
| `client-01` | `download` | `test_10MB.bin` | 10,000,000 | 65536 | 0.155791 | 513.51 | `true` |
| `client-02` | `upload` | `test_50MB.bin` | 50,000,000 | 65536 | 0.602044 | 664.40 | `true` |
| `client-02` | `download` | `test_50MB.bin` | 50,000,000 | 65536 | 1.060346 | 377.24 | `true` |
| `client-08` | `upload` | `test_10MB.bin` | 10,000,000 | 65536 | 0.105273 | 759.93 | `true` |
| `client-10` | `upload` | `test_50MB.bin` | 50,000,000 | 65536 | 0.622831 | 642.23 | `true` |
| `client-10` | `download` | `test_50MB.bin` | 50,000,000 | 65536 | 1.012616 | 395.02 | `true` |

#### Ví dụ B — Ma trận 10 Client với Server chunk `65536` trong Sprint 3 (`results/sprint3/samples/matrix-smoke.json`)

Trong đợt chạy smoke Sprint 3 trên Linux Python `3.11.17` ([matrix-smoke.json#L65-L90](../../results/sprint3/samples/matrix-smoke.json#L65-L90)), Server chạy cố định `server_chunk_size_bytes = 65536` phục vụ **10 Client đồng thời** trên cả 3 kích thước buffer Client:

| `num_clients` | Server chunk (byte) | Client chunk (byte) | Tổng transfers | Thành công (`SHA-256 MATCH`) | Tổng wall-clock (s) | Exit code |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 65536 | 16384 | 60 | 60 / 60 (`PASS`) | 4.916 | 0 |
| 10 | 65536 | 65536 | 60 | 60 / 60 (`PASS`) | 3.799 | 0 |
| 10 | 65536 | 262144 | 60 | 60 / 60 (`PASS`) | 3.559 | 0 |

#### Khung ghi nhận bằng chứng LAN hai máy thật (chờ cập nhật từ đợt đo S3-07)

Khi nhóm hoàn tất phép đo chính thức trên hai máy (**PC Ethernet `192.168.x.x` ↔ Laptop Wi-Fi**) theo [report/sprint3-benchmark-runbook.md](../sprint3-benchmark-runbook.md), cập nhật trực tiếp các thông số thực đo của đợt chạy 10 Client vào bảng dưới (không sao chép số liệu loopback):

| Trường đối chiếu LAN | Giá trị cần điền từ kết quả đo thực tế (`--mode benchmark`) |
| --- | --- |
| Commit SHA (Client & Server) | `<40-char git rev-parse HEAD>` |
| Địa chỉ & Giao diện mạng | Server Ethernet `<IP>:5000` (`chunk=65536`, `max_clients=10`) ↔ Client Wi-Fi `<IP>` |
| Experiment ID / `num_clients=10` | `<experiment_id>` — `300` rows/chunk (`10 clients × 3 files × 2 directions × 5 repeats`) |
| Kết quả xác thực & Log Server | `acceptance_status`, số lượng `conn-*` đồng thời trong `logs/server.log`, mean/median/std Mbps |

---

## 8. Bảng trích dẫn mã nguồn và bộ kiểm thử liên quan

### 8.1. Vị trí mã nguồn Server & Protocol

| Hạng mục kiến trúc | Tập tin | Ký hiệu / Dòng tham chiếu |
| --- | --- | --- |
| Khởi tạo 1 `FileStorage` dùng chung & trạng thái tracking | [src/server/server.py](../../src/server/server.py) | `FileServer.__init__` (dòng 21–31), `active_client_count` / `active_workers` (dòng 40–52) |
| Mở socket, `SO_EXCLUSIVEADDRUSE`/`SO_REUSEADDR`, backlog, log `LISTENING` | [src/server/server.py](../../src/server/server.py) | `FileServer.start` (dòng 59–83) |
| Accept loop & điều phối bounded thread-per-connection | [src/server/server.py](../../src/server/server.py) | `FileServer.serve_forever` (dòng 85–101), `_accept_client` (dòng 103–139), `_client_worker` (dòng 187–197) |
| Từ chối quá tải `SERVER_BUSY` & Windows socket drain | [src/server/server.py](../../src/server/server.py) | `FileServer._reject_busy_client` (dòng 141–185) |
| Shutdown sạch: dừng accept, đóng socket active, `join()` worker | [src/server/server.py](../../src/server/server.py) | `FileServer.close` (dòng 199–227) |
| Xử lý vòng lặp command, `timeout`, `release_all(connection_id)` | [src/server/server.py](../../src/server/server.py) | `FileServer._handle_client` (dòng 244–297) |
| Luồng `UPLOAD` / `DOWNLOAD` với `storage.locked()`, `chunk_size`, SHA-256 | [src/server/server.py](../../src/server/server.py) | `FileServer._upload` (dòng 299–346), `FileServer._download` (dòng 348–376) |
| Cấu hình `chunk_size`, `max_clients`, `client_timeout`, `max_file_size` | [src/server/config.py](../../src/server/config.py) | `ServerConfig` (dòng 13–41), `load_config` (dòng 44–73) |
| Cấu hình JSON mặc định | [configs/server.json](../../configs/server.json) | `chunk_size: 65536`, `max_clients: 10`, `client_timeout: 30` (dòng 1–10) |
| Khóa tệp độc quyền non-blocking, staging `.part`, `os.replace()` | [src/server/storage.py](../../src/server/storage.py) | `FileBusyError` (dòng 55–57), `FileLockManager` (dòng 73–117), `FileStorage.path_for` / `locked` / `release_all` (dòng 255–346) |
| Framing JSON UTF-8 + LF và buffer tách biệt từng kết nối | [src/common/protocol.py](../../src/common/protocol.py) | `MAX_HEADER_BYTES = 65536` (dòng 9), `Connection` (dòng 23–70), `encode_header` (dòng 73–79) |
| Structured JSON Lines logging | [src/server/logging_config.py](../../src/server/logging_config.py) | `EventFormatter` (dòng 9–22), `configure_logging` (dòng 25–40) |

### 8.2. Vị trí các bài kiểm thử liên quan & kết quả regression

| Nhóm kiểm thử | Tập tin | Nội dung kiểm chứng chính |
| --- | --- | --- |
| Unit & TCP integration cơ bản (Sprint 1) | [tests/test_server.py](../../tests/test_server.py) | `ServerTests` (dòng 49–238): upload/download nhị phân & rỗng, gộp nhiều frame TCP, filename/size sai, cleanup `.part`, timeout, log fields, `ConfigTests` |
| Toàn vẹn dữ liệu & framing | [tests/test_integrity.py](../../tests/test_integrity.py) | `IntegrityIntegrationTests` (dòng 17–118): SHA-256 roundtrip, tương thích client cũ, `CHECKSUM_MISMATCH` giữ tệp cũ, `INVALID_CHECKSUM` trước `READY` |
| Server đa luồng & quản lý tài nguyên (Sprint 2) | [tests/test_server_concurrent.py](../../tests/test_server_concurrent.py) | `ConcurrentServerTests` (dòng 79–585): `TC01` 5 client song song qua barrier, `TC02` client A idle/timeout không chặn B, `TC03` 5 upload khác tên `SHA-256 MATCH`, `TC04` ngắt đột ngột, `TC05` `SERVER_BUSY` khi quá `max_clients`, `TC06` shutdown sạch không treo worker/socket, `AC05`/`AC06`/`AC08` |
| `FILE_BUSY` qua TCP Server thật | [tests/test_server_file_busy.py](../../tests/test_server_file_busy.py) | `FileBusyServerTests` (dòng 21–128): trùng tên `UPLOAD`/`DOWNLOAD` trả `FILE_BUSY` và phục hồi khi nhả khóa, khác tên chạy song song, ngắt kết nối nhả khóa |
| Khóa tệp & concurrency của `FileStorage` | [tests/test_storage_concurrency.py](../../tests/test_storage_concurrency.py) | `TestIntegrity`, `TestConcurrencyPolicy`, `TestLockedContext`, `TestFailureAndCleanup` (dòng 64–291): file 1 MB/50 MB, stress cùng tên, `normcase`, `release_all` và token chống nhả nhầm |
| Tùy biến `chunk_size` & an toàn benchmark (Sprint 3) | [tests/test_server_chunk_benchmark.py](../../tests/test_server_chunk_benchmark.py) | `ServerChunkBenchmarkTests` (dòng 78–397): `TC01` spy chứng minh data path dùng đúng `16384/65536/262144`, `TC02` non-aligned sizes & chunk bất đối xứng, `TC03` 5/10 clients × 16/64/256 KiB, `TC04` từ chối chunk sai, `TC05` regression `FILE_BUSY`/`SERVER_BUSY`/`TIMEOUT` |
| Ma trận toàn vẹn & giám sát tài nguyên | [tests/test_sprint3_integrity.py](../../tests/test_sprint3_integrity.py) | `Sprint3IntegrityTests` (dòng 283–518): theo dõi RSS, số thread, worker peak và `.part` trên tổ hợp 1/5/10 clients × 16/64/256 KiB × file non-aligned 1/10/50 MiB |

**Bằng chứng regression đã ghi nhận:**
- Kiểm thử full suite trên `main` (`fc4d43f`) chạy tại Windows Python `3.12.6` (ngày 13/12/2026): **236 passed in 36.30s** (`python -m pytest -q`).
- Kiểm thử Linux Python `3.11.17` ngày 08/12/2026: **230 passed** ([results/sprint3/samples/verification-2026-12-08/pytest-linux-python311.txt](../../results/sprint3/samples/verification-2026-12-08/pytest-linux-python311.txt)).
- Kiểm thử Server chunk & full regression trên Windows Python `3.12.6` đợt PR #14: **161 passed** ([results/sprint3/server-regression/pytest-full.txt](../../results/sprint3/server-regression/pytest-full.txt)) và log chạy thực `--chunk-size 16384/65536/262144` ([chunk-smoke.log](../../results/sprint3/server-regression/chunk-smoke.log)).

---

## 9. Đóng góp cá nhân và Giới hạn hệ thống

### 9.1. Đóng góp cá nhân (Thành viên phụ trách TCP Server — `CN21-4`, `CN21-10`, `CN21-20`, `CN21-26`)

- **Sprint 1 (`CN21-4`):** Xây dựng khung `FileServer` ([src/server/server.py](../../src/server/server.py)), bộ đọc cấu hình JSON + CLI `ServerConfig`/`load_config` ([src/server/config.py](../../src/server/config.py)), `FileStorage` cơ bản ([src/server/storage.py](../../src/server/storage.py)), logging JSON Lines ([src/server/logging_config.py](../../src/server/logging_config.py)), đặc tả giao thức/hướng dẫn Server ([report/protocol.md](../protocol.md), [report/server-guide.md](../server-guide.md)) và bộ test TCP loopback ([tests/test_server.py](../../tests/test_server.py)).
- **Sprint 2 (`CN21-10`):** Nâng cấp Server từ xử lý tuần tự sang mô hình **bounded thread-per-connection**, bổ sung tham số `max_clients = 10`, từ chối quá tải `SERVER_BUSY`, log `connection_id` theo từng phiên, xử lý timeout/ngắt kết nối độc lập, shutdown giải phóng socket/worker, tích hợp API `FileStorage.locked()` + `release_all(connection_id)` của `CN21-12` (PR #7/#9) và viết bộ kiểm thử đồng thời ([tests/test_server_concurrent.py](../../tests/test_server_concurrent.py)).
- **Sprint 3 (`CN21-20`):** Xác thực data path sử dụng động `self.config.chunk_size` (`16384 / 65536 / 262144`), bổ sung thông tin `chunk_size` và `max_clients` vào log `LISTENING` đầu phiên, biên soạn [report/sprint3-server-configuration.md](../sprint3-server-configuration.md), viết [tests/test_server_chunk_benchmark.py](../../tests/test_server_chunk_benchmark.py) và lưu bằng chứng regression tại [results/sprint3/server-regression/](../../results/sprint3/server-regression/).
- **Sprint 4 (`CN21-26` / `S4-01`):** Tổng hợp báo cáo kiến trúc Server, vòng đời TCP, giao thức, đồng thời, cấu hình và trích dẫn kiểm chứng trên nền code `main` (`fc4d43f`) tại tài liệu này.

### 9.2. Giới hạn kỹ thuật hiện tại của hệ thống

1. **Giới hạn phạm vi giao thức & bảo mật:** Hệ thống chưa triển khai **TLS/mã hóa đường truyền**, **xác thực người dùng / phân quyền**, **giao diện GUI**, và **tiếp tục truyền dở dang (resume)**. Checksum SHA-256 chỉ kiểm chứng tính toàn vẹn dữ liệu giữa nguồn và đích, không chống nghe lén hoặc tấn công MITM.
2. **Chính sách khóa tệp đơn giản:** `FileLockManager` áp dụng khóa độc quyền hoàn toàn cho cả đọc lẫn ghi theo từng tên tệp (kể cả hai Client cùng `DOWNLOAD` một tệp thì Client thứ hai nhận `FILE_BUSY`), chưa triển khai mô hình Read–Write Lock (nhiều reader đồng thời). Khóa chỉ có hiệu lực bên trong tiến trình `FileServer`, không chặn tiến trình bên ngoài OS chỉnh sửa trực tiếp thư mục lưu trữ.
3. **Phân trang `LIST` & giới hạn header:** Phản hồi `LIST` nằm trong một JSON frame tối đa `65536` byte; nếu thư mục lưu trữ chứa quá nhiều tệp làm header vượt 64 KiB, Server trả `HEADER_TOO_LARGE` và đóng kết nối.
4. **Hành vi `client_timeout`:** `client_timeout` (mặc định `30s`) là timeout cho từng thao tác I/O socket; một lượt truyền tệp rất lớn không bị cắt giữa chừng nếu dòng dữ liệu vẫn tiến triển liên tục, nhưng nếu mạng treo lâu hơn ngưỡng này thì socket đóng và Client phải tải/gửi lại từ đầu.
5. **Xác nhận phiên bản Server từ xa:** `scripts/run_benchmark.py` đối chiếu `commit_sha` giữa Client và tệp JSON metadata do người vận hành thu trên máy Server (`collect_environment.py`); giao thức chưa có lệnh handshake để Client truy vấn trực tiếp commit SHA hay `chunk_size` từ tiến trình Server đang chạy.
6. **Bằng chứng LAN và Windows/Python 3.11:** Các số liệu 10 Client đang có trong `main` đều là kiểm thử loopback trên Linux; cần bổ sung kết quả chạy thực tế trên hai máy LAN (PC Ethernet ↔ Laptop Wi-Fi) và log full pytest trên Windows/Python 3.11 để hoàn tất nghiệm thu cuối môn học.
