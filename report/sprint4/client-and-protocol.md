# Sprint 4 — Client, protocol, SHA-256 và hướng dẫn demo tái lập (S4-02)

**Đề 13:** Chia sẻ tệp Client–Server: tin cậy và tính toàn vẹn  
**Phiên bản tài liệu:** S4-02 v1.0 — 16/12/2026  
**Mã nguồn được mô tả:** `main` tại `fc4d43f` (Merge PR #13). Số dòng trong các liên kết bên dưới tính theo commit này.  
**Môi trường kiểm chứng:** Windows 11, Python 3.11.9, bản clone mới từ `main` (mục 9 và 10).

> **Phạm vi và giới hạn — đọc trước.**
> - **SHA-256 là kiểm tra toàn vẹn, không phải mã hóa.** Hệ thống **chưa có TLS**, dữ liệu và header đi trên TCP ở dạng rõ. SHA-256 phát hiện dữ liệu bị hỏng ngẫu nhiên, **không** chống được kẻ chủ động sửa dữ liệu trên đường truyền (kẻ đó sửa được cả hash trong header).
> - **Resume và TLS nằm ngoài phạm vi** của đề tài ở bản này. Truyền lỗi thì làm lại từ byte 0; Client **không tự retry**.
> - Số đo trong chương này lấy trên **loopback, một máy, một lần chạy**: dùng để chứng minh Client chạy đúng, **không** dùng để kết luận chunk nào nhanh hơn. Benchmark LAN chính thức thuộc S3-07 và chưa có dữ liệu nghiệm thu trong repo.

## Mục lục

1. [Bức tranh tổng thể và nguồn code](#1-bức-tranh-tổng-thể-và-nguồn-code)
2. [Header framing và metadata](#2-header-framing-và-metadata)
3. [Sơ đồ các lệnh UPLOAD, DOWNLOAD, LIST, QUIT](#3-sơ-đồ-các-lệnh)
4. [Chunk Client 16 / 64 / 256 KiB](#4-chunk-client-16--64--256-kib)
5. [Checksum trước, trong và sau khi truyền](#5-checksum-trước-trong-và-sau-khi-truyền)
6. [Thời gian và throughput (Mbps)](#6-thời-gian-và-throughput-mbps)
7. [Timeout, retry và các trường hợp lỗi](#7-timeout-retry-và-các-trường-hợp-lỗi)
8. [Giới hạn đã biết](#8-giới-hạn-đã-biết)
9. [Hướng dẫn demo tái lập từ fresh checkout](#9-hướng-dẫn-demo-tái-lập-từ-fresh-checkout)
10. [Bằng chứng kiểm chứng](#10-bằng-chứng-kiểm-chứng)
11. [Đóng góp cá nhân và PR review](#11-đóng-góp-cá-nhân-và-pr-review)
12. [Phụ lục: tự quan sát byte trên dây](#12-phụ-lục-tự-quan-sát-byte-trên-dây)

---

## 1. Bức tranh tổng thể và nguồn code

```text
┌────────────── CLIENT (src/client/client.py) ──────────────┐        ┌──────── SERVER (src/server/) ────────┐
│ CLI: connect | upload | download | list | quit | help      │        │ thread cho mỗi kết nối, tối đa        │
│ FileClient: một socket, một thao tác tại một thời điểm     │  TCP   │ max_clients (mặc định 10)             │
│ Connection (common/protocol.py): header JSON+LF, payload   ├────────┤ Storage: file tạm .part rồi rename    │
│ SHA-256 nguồn (upload) / SHA-256 streaming (download)      │ :5000  │ SHA-256 streaming khi ghi / khi gửi   │
│ Measurement + CSV (common/measurement.py, csv_logger.py)   │        │ log JSON Lines logs/server.log        │
└────────────────────────────────────────────────────────────┘        └───────────────────────────────────────┘
```

TCP chỉ cung cấp **dòng byte tin cậy, đúng thứ tự**; nó không giữ ranh giới thông điệp. Vì vậy tầng ứng dụng tự định nghĩa ranh giới (mục 2) và tự kiểm tra nội dung bằng SHA-256 (mục 5).

| Thành phần | Nguồn code | Test chính |
| --- | --- | --- |
| Framing: `Connection`, `encode_header`, giới hạn 64 KiB | [protocol.py:9-79](../../src/common/protocol.py#L9-L79) | `tests/test_integrity.py::test_header_bounds_and_chunk_argument` |
| Vòng lệnh CLI, phân loại lỗi, hộp thoại lỗi | [client.py:500-554](../../src/client/client.py#L500-L554) (`handle_command`, `run_safely`) | `tests/test_client_reliability.py` |
| `connect` / `quit` / `list` | [client.py:226-256](../../src/client/client.py#L226-L256), [317-334](../../src/client/client.py#L317-L334), [465-480](../../src/client/client.py#L465-L480) | `test_tc07_list_and_quit_like_sprint1`, `test_server_not_reachable` |
| Upload | [client.py:336-402](../../src/client/client.py#L336-L402) | `test_tc01_normal_upload`, `test_connection_lost_mid_upload_is_failed_and_socket_closed` |
| Download | [client.py:404-462](../../src/client/client.py#L404-L462) | `test_download_success_publishes_file`, `test_tc04_interrupted_download_removes_part_file_and_keeps_old_file` |
| Chunk Client, tham số `--chunk-size` | [client.py:37](../../src/client/client.py#L37), [557-568](../../src/client/client.py#L557-L568); [transfer.py:20](../../src/common/transfer.py#L20) | `tests/test_client_chunk_size.py` |
| Đo thời gian, công thức Mbps | [measurement.py:8-55](../../src/common/measurement.py#L8-L55); [client.py:195-220](../../src/client/client.py#L195-L220) | `tests/test_measurement.py::test_formula_and_invalid_duration` |
| Phía Server của UPLOAD / DOWNLOAD | [server.py:299-376](../../src/server/server.py#L299-L376) | `tests/test_integrity.py`, `tests/test_sprint3_integrity.py` |

Đặc tả wire format đầy đủ nằm ở [report/protocol.md](../protocol.md); hướng dẫn thao tác Client ở [report/client-guide.md](../client-guide.md). Chương này không thay thế hai tài liệu đó mà tổng hợp, đối chiếu với code hiện hành và bổ sung cách tái lập.

## 2. Header framing và metadata

**Quy tắc (nguồn: [protocol.py](../../src/common/protocol.py)):**

- Một header là **một JSON object, UTF-8, một dòng, kết thúc bằng một byte LF (`0x0A`)**. `json.dumps(..., separators=(",", ":"), ensure_ascii=True)` nên không có khoảng trắng thừa.
- Header tối đa **65 536 byte, tính cả LF** (`MAX_HEADER_BYTES`). Quá giới hạn: `HEADER_TOO_LARGE` (fatal).
- Nếu header khai báo `file_size > 0`, ngay sau LF là **đúng `file_size` byte nhị phân**, không delimiter, không base64. Phía nhận chỉ đọc header kế tiếp **sau khi** đủ số byte đó.
- Phía nhận luôn dùng **cùng một `Connection`** cho cả header và payload. `receive_header()` có thể đã đọc dư byte payload vào `buffer`; `receive_chunk()` lấy buffer trước rồi mới gọi `recv()`. Vì thế một `recv()` gộp header + một phần payload vẫn đúng.

```text
[JSON header]\n [file_size byte nhị phân] [JSON header kế tiếp]\n ...
```

**Các trường metadata:**

| Trường | Kiểu | Dùng trong | Ý nghĩa |
| --- | --- | --- | --- |
| `command` | string | request và response | `UPLOAD`, `DOWNLOAD`, `LIST`, `QUIT` (phân biệt hoa/thường ở tầng dây) |
| `status` | string | response | `READY`, `OK`, `SUCCESS`, `ERROR` |
| `filename` | string | UPLOAD, DOWNLOAD | Tên file đơn, không đường dẫn, tối đa 255 byte UTF-8 |
| `file_size` | integer ≥ 0 | UPLOAD, READY, OK, SUCCESS | Số byte payload; `true/false` bị từ chối |
| `sha256` | string, 64 ký tự hex | UPLOAD (request), SUCCESS | SHA-256 của toàn bộ file |
| `files` | array of string | response LIST | Tên các file trên Server, đã sắp xếp |
| `code`, `message` | string | response ERROR | Mã lỗi (mục 7) và mô tả cho người dùng |

**Byte thật trên dây** (chụp ngày 16/12/2026 khi chạy Client/Server của `fc4d43f`; payload ví dụ 4 byte `00 FF 0A 58`; cách tự tạo lại ở [mục 12](#12-phụ-lục-tự-quan-sát-byte-trên-dây)):

```text
C->S  {"command":"UPLOAD","filename":"sample.bin","file_size":4,"sha256":"a32e7996473b582a7aba3385548ee277652a339e88218ae0f9e570cade41eb05"}\n
S->C  {"status":"READY","command":"UPLOAD","filename":"sample.bin","file_size":4}\n
C->S  \x00\xff\nX                                   <- payload nhị phân, kể cả byte 0x0A
S->C  {"status":"SUCCESS","command":"UPLOAD","filename":"sample.bin","file_size":4,"sha256":"a32e...eb05"}\n
C->S  {"command":"LIST"}\n
S->C  {"status":"OK","command":"LIST","files":["sample.bin","test_10MB.bin"]}\n
C->S  {"command":"DOWNLOAD","filename":"sample.bin"}\n
S->C  {"status":"OK","command":"DOWNLOAD","filename":"sample.bin","file_size":4}\n
S->C  \x00\xff\nX
S->C  {"status":"SUCCESS","command":"DOWNLOAD","filename":"sample.bin","file_size":4,"sha256":"a32e...eb05"}\n
C->S  {"command":"QUIT"}\n
S->C  {"status":"OK","command":"QUIT"}\n
```

Byte `0A` nằm **trong** payload không làm vỡ framing vì phía nhận đếm theo `file_size`, không tìm LF trong payload.

## 3. Sơ đồ các lệnh

Các sơ đồ từ mục 3.1 mô tả một phiên đã được máy chủ tiếp nhận. [Máy chủ kiểm tra giới hạn kết nối](../../src/server/server.py#L103-L156) ngay sau `accept()`, trước khi tạo luồng xử lý. Khi đã đủ 10 kết nối theo cấu hình của nhóm, máy chủ gửi `SERVER_BUSY` rồi đóng kết nối mới. Client có thể chỉ đọc được lỗi này khi chờ phản hồi đầu tiên. Muốn thử lại, người dùng cần kết nối lại.

Ở phiên đã được tiếp nhận, nếu một thao tác khác đang giữ khóa cùng tên tệp, máy chủ trả `FILE_BUSY` trước `READY` hoặc `OK`. Hai bên chưa truyền nội dung tệp và vẫn có thể gửi lệnh tiếp theo.

**Ví dụ về ranh giới thông điệp.** Khi tải xuống, cùng một luồng byte từ máy chủ có thể đến Client theo ba lần đọc như sau. Vị trí chia chỉ để minh họa. Một lần `recv()` có thể trả về dữ liệu từ nhiều phân đoạn TCP.

| Lần đọc | Nội dung có thể nhận được |
| --- | --- |
| 1 | Header `OK` kết thúc bằng LF và phần đầu tệp |
| 2 | Phần tiếp theo của dữ liệu nhị phân |
| 3 | Các byte cuối của tệp và header `SUCCESS` |

Client đọc đến LF để nhận header, lấy đúng N byte theo `file_size` và giữ phần dư cho lần đọc tiếp. Nếu một thao tác socket quá thời gian chờ (mặc định 30 giây ở Client), Client đóng kết nối, ghi nhận lượt truyền đang thực hiện là `FAILED` và dọn tệp tải xuống tạm. Tổng thời gian truyền có thể dài hơn 30 giây. Xem [kiểm thử mất phản hồi và dọn tệp tạm](../../tests/test_client_reliability.py#L667).

### 3.1 UPLOAD

Nguồn: Client [client.py:341-402](../../src/client/client.py#L341-L402); Server [server.py:299-346](../../src/server/server.py#L299-L346).

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C: mở file, tính SHA-256 nguồn (ngoài thời gian đo)
    Note over C: measurement.start()
    C->>S: header UPLOAD (filename, file_size, sha256) + LF
    alt Server từ chối trước READY (FILE_BUSY, FILE_TOO_LARGE, INVALID_*)
        S-->>C: header ERROR
        Note over C: không gửi payload
    else Server chấp nhận
        S-->>C: header READY
        loop cho đến khi gửi đủ file_size byte
            C->>S: sendall(một chunk, tối đa chunk_size byte)
        end
        Note over S: ghi vào file tạm .part, cập nhật SHA-256 theo từng chunk
        alt đủ byte và hash khớp sha256 trong header
            Note over S: rename file tạm thành file đích
            S-->>C: header SUCCESS (file_size, sha256 thực tế)
            Note over C: so sha256 Server trả về với hash nguồn
            Note over C: measurement.finish() ghi SUCCESS
        else hash khác
            Note over S: xóa file tạm, giữ nguyên file cũ
            S-->>C: header ERROR CHECKSUM_MISMATCH
        end
    end
```

### 3.2 DOWNLOAD

Nguồn: Client [client.py:409-462](../../src/client/client.py#L409-L462); Server [server.py:348-376](../../src/server/server.py#L348-L376).

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C: measurement.start()
    C->>S: header DOWNLOAD (filename) + LF
    alt File không tồn tại hoặc đang bận
        S-->>C: header ERROR (FILE_NOT_FOUND hoặc FILE_BUSY), không có payload
    else Có file
        S-->>C: header OK (file_size)
        loop cho đến khi nhận đủ file_size byte
            S->>C: dữ liệu file
            Note over C: ghi vào tệp tạm .part, cập nhật SHA-256 theo từng chunk
        end
        S-->>C: header SUCCESS (sha256 của các byte đã gửi)
        alt hash Client tính được khớp sha256 của Server
            Note over C: thay tệp đích bằng tệp tạm
            Note over C: measurement.finish() ghi SUCCESS
        else khác hoặc thiếu hash
            Note over C: xóa .part, giữ nguyên file cũ, đóng kết nối, ghi FAILED
        end
    end
```

### 3.3 LIST và QUIT

Nguồn: [client.py:317-334](../../src/client/client.py#L317-L334), [465-480](../../src/client/client.py#L465-L480); Server [server.py:270-273](../../src/server/server.py#L270-L273).

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: LIST
    S-->>C: OK, files = [tên file đã sắp xếp]
    Note over C: in danh sách, hoặc Server has no files
    C->>S: QUIT
    S-->>C: OK
    Note over S: đóng socket của Client này, chỗ trống được trả lại cho max_clients
    Note over C: đóng socket, thoát vòng lặp CLI
```

`LIST` và `QUIT` **không** được ghi vào CSV đo hiệu năng; chỉ upload/download tạo dòng CSV. `Ctrl+C` hoặc EOF trên stdin cũng gọi `quit()` ([client.py:592-600](../../src/client/client.py#L592-L600)). Nếu Server không xác nhận `QUIT`, Client in `Connection closed (server did not confirm QUIT).` và vẫn đóng socket.

## 4. Chunk Client 16 / 64 / 256 KiB

**Định nghĩa.** Chunk là số byte tối đa Client xử lý trong **một lần gọi** ở tầng ứng dụng:

| Hướng | Mỗi vòng lặp | Dòng code |
| --- | --- | --- |
| Upload | `stream.read(min(chunk_size, còn_lại))` rồi `sock.sendall(chunk)` | [client.py:373-381](../../src/client/client.py#L373-L381) |
| Download | `conn.receive_chunk(min(chunk_size, còn_lại))`, ghi file `.part`, cập nhật hash | [client.py:432-444](../../src/client/client.py#L432-L444) |

**Các cấu hình:**

| Tên | Giá trị (byte) | Cách đặt |
| --- | --- | --- |
| 16 KiB | 16 384 | `--chunk-size 16384` |
| 64 KiB (mặc định) | 65 536 | không cần tham số |
| 256 KiB | 262 144 | `--chunk-size 262144` |

CLI chỉ chấp nhận `4096, 16384, 65536, 262144, 1048576` ([transfer.py:20](../../src/common/transfer.py#L20)); API `FileClient(chunk_size=N)` nhận mọi số nguyên dương. Benchmark Sprint 3 chỉ quét ba giá trị trong bảng trên. Giá trị chunk thực dùng được ghi vào cột `chunk_size_bytes` của CSV.

**Điều chunk *không* phải:**

- **Không phải kích thước segment/gói TCP.** Hệ điều hành tự chia dữ liệu (thường ~1 460 byte payload trên Ethernet). Một `sendall()` không tương ứng một gói.
- **Không phải một frame trong protocol.** Không có header theo từng chunk; protocol chỉ có header đầu và payload dài đúng `file_size`.
- **Không buộc Server dùng cùng giá trị.** Server có `chunk_size` riêng (mặc định 64 KiB, [server-guide](../server-guide.md)). File vẫn đúng khi hai phía khác nhau (`test_client_chunk_size.py::test_every_combination_is_correct_and_csv_records_the_client_chunk`). Benchmark chính thức giữ Server ở 64 KiB và chỉ đổi chunk Client.
- **Không phải số byte mỗi lần `recv()` trả về.** `recv(262144)` chỉ là mức trần; kernel có thể trả ít hơn. Vòng lặp download lặp đến khi đủ `file_size`.

Kích thước file không chia hết cho chunk được xử lý nhờ `min(chunk_size, còn_lại)`: file thử 10 000 000 byte với chunk 16 384 có 610 chunk đầy và một chunk cuối 5 760 byte. Test bao phủ biên này: `test_edge_sizes_for_each_chunk`; `test_upload_really_sends_in_configured_chunks` và `test_download_really_requests_configured_chunks` kiểm tra đúng cỡ mỗi lần gọi.

> Tác động của chunk lên throughput **chưa được kết luận ở đây**: cần dữ liệu LAN nhiều lần lặp từ S3-07. Một số liệu loopback một lần (mục 9.4) bị nhiễu bởi khởi động nguội và cache nên không dùng để so sánh.

## 5. Checksum trước, trong và sau khi truyền

SHA-256 cho phép kiểm tra "byte nhận được có đúng là byte nguồn" cho toàn bộ file, điều mà việc đếm đủ `file_size` byte không bảo đảm.

```mermaid
flowchart TD
    A["Upload: Client tính SHA-256 nguồn trước khi gửi"] --> B["Gửi trong header UPLOAD"]
    B --> C{"Server: định dạng đúng 64 ký tự hex?"}
    C -- "không" --> E1["ERROR INVALID_CHECKSUM trước READY"]
    C -- "có" --> D["Server vừa ghi file tạm vừa tính SHA-256 theo từng chunk"]
    D --> F{"hash Server tính == hash trong header?"}
    F -- "không" --> E2["ERROR CHECKSUM_MISMATCH, xóa file tạm, file cũ giữ nguyên"]
    F -- "có" --> G["rename file tạm thành file đích, trả SUCCESS kèm sha256"]
    G --> H{"Client: sha256 trả về == hash nguồn?"}
    H -- "không" --> E3["ChecksumMismatch, đóng kết nối, ghi FAILED"]
    H -- "có" --> OK1["SHA-256 MATCH, ghi SUCCESS"]
```

```mermaid
flowchart TD
    A["Download: Server gửi file, tính SHA-256 trên đúng các byte đã gửi"] --> B["Client ghi filename.part và tính SHA-256 trên các byte đã nhận"]
    B --> C{"nhận đủ file_size và có header SUCCESS?"}
    C -- "không" --> E1["xóa .part, ghi FAILED"]
    C -- "có" --> D{"sha256 Server == sha256 Client tính?"}
    D -- "không hoặc thiếu hoặc sai định dạng" --> E2["xóa .part, giữ file cũ, đóng kết nối, ghi FAILED"]
    D -- "khớp" --> E["đổi .part thành file đích"]
    E --> OK["SHA-256 MATCH, ghi SUCCESS"]
```

**Ba thời điểm kiểm tra:**

| Thời điểm | Upload | Download |
| --- | --- | --- |
| **Trước truyền** | Client đọc cả file (khối 1 MiB, [client.py:123-128](../../src/client/client.py#L123-L128)) để lấy hash nguồn; Server từ chối hash sai định dạng trước `READY` ([server.py:306-311](../../src/server/server.py#L306-L311)) | Không có hash đã lưu sẵn; Server chỉ tính khi gửi |
| **Trong truyền** | Server cập nhật hash theo từng chunk nhận được ([server.py:327](../../src/server/server.py#L327)) | Server hash các byte đã gửi ([server.py:366](../../src/server/server.py#L366)); Client hash các byte đã ghi ([client.py:443](../../src/client/client.py#L443)) |
| **Sau truyền** | Server so trước khi commit ([server.py:336](../../src/server/server.py#L336)); Client so hash Server trả về với hash nguồn ([client.py:397-402](../../src/client/client.py#L397-L402)) | Client so rồi mới `partial.replace(target)` ([client.py:454-456](../../src/client/client.py#L454-L456)) |

**Điều SHA-256 bảo đảm và không bảo đảm:**

- Bảo đảm: file được công bố ở đích (file trên Server sau upload, file trong `client_data/downloads/` sau download) **có nội dung trùng** với phía kia. File lỗi không bao giờ thay thế file cũ và không để lại file dở.
- **Không** mã hóa: người nghe trên mạng đọc được toàn bộ nội dung file. **Không** xác thực: không biết ai gửi. **Không** chống sửa chủ động: không có TLS, kẻ chen giữa sửa được cả dữ liệu lẫn hash.
- Với download, hash do **Server tính lúc gửi**, không phải hash độc lập của file lúc nằm yên trên đĩa; nên nó chứng minh "không hỏng trên đường truyền", không chứng minh "file trên đĩa Server chưa hỏng trước đó". Nguồn gốc của giới hạn này: [protocol.md §10](../protocol.md).
- Server có thể báo `SUCCESS` trước khi Client ghi xong xuống đĩa; không có ACK cho bước lưu của Client ([protocol.md §5.4](../protocol.md)).
- Client chỉ in `Transfer completed; SHA-256 MATCH.` khi `checksum_match` là `True`; `Measurement.finish()` từ chối ghi SUCCESS nếu chưa có checksum xác thực ([measurement.py:51-52](../../src/common/measurement.py#L51-L52)).

Để kiểm tra độc lập với chương trình, so hash bên ngoài (mục 9.5).

## 6. Thời gian và throughput (Mbps)

**Cửa sổ đo (phía Client, `time.perf_counter()`):**

```text
bắt đầu: ngay trước khi gửi header UPLOAD/DOWNLOAD            ([client.py:362](../../src/client/client.py#L362), [418](../../src/client/client.py#L418))
kết thúc: sau khi nhận SUCCESS, so checksum và (download) đổi tên .part   ([client.py:195-220](../../src/client/client.py#L195-L220))
```

| Tính vào thời gian | Không tính |
| --- | --- |
| Gửi request, chờ `READY`/`OK` | `connect`, thu thập environment |
| Gửi/nhận toàn bộ payload | **Tính SHA-256 file nguồn của upload** (làm trước) |
| Server xử lý, trả `SUCCESS` | Ghi dòng CSV |
| Client so checksum; download: ghi đĩa và hash streaming, rename `.part` | Chờ start barrier của runner benchmark |

**Công thức (Mbps, thập phân):**

```text
throughput_mbps = file_size_bytes × 8 / (transfer_time_s × 1 000 000)
```

[`throughput_mbps()`](../../src/common/measurement.py#L8-L14) từ chối thời gian ≤ 0, NaN hoặc vô cực.

**Ví dụ tính tay từ dòng CSV thật** (upload `test_10MB.bin`, chunk 16 384, loopback, 16/12/2026):

```text
file_size_bytes  = 10 000 000
transfer_time_s  = 0.31915850000223145
throughput_mbps  = 10 000 000 × 8 / (0.31915850000223145 × 1 000 000) = 250.659 Mbps   (CSV: 250.6591552455619)
```

Lưu ý đơn vị:

- **Mbps** (megabit/giây, 10⁶ bit) khác **MB/s** (megabyte/giây): 250,66 Mbps ≈ 31,3 MB/s.
- "10 MB" của fixture là **10 000 000 byte** (thập phân); Client in `Size: 9.5 MiB` vì MiB = 1 048 576 byte. Hai cách ghi không mâu thuẫn.
- Đây là **application throughput** (byte file có ích / thời gian từ request đến hoàn tất), **không** phải tốc độ đường truyền vật lý hay bit rate trên dây (không tính header TCP/IP và JSON).

Mỗi dòng CSV lưu `run_id`, `timestamp`, `direction`, `file_name`, `file_size_bytes`, `chunk_size_bytes`, `num_clients`, `bandwidth_limit_mbps` (hiện là chuỗi `unlimited`, chưa có giới hạn băng thông trong code), `transfer_time_s`, `throughput_mbps`, `checksum_match`, `status`, `environment_id`, `error_message`. Dòng `FAILED` **không có throughput** (xem mục 7.4).

## 7. Timeout, retry và các trường hợp lỗi

### 7.1 Timeout

| Phía | Giá trị mặc định | Áp dụng cho | Hết hạn thì |
| --- | --- | --- | --- |
| Client `socket_timeout` | 30 s ([client.py:32](../../src/client/client.py#L32)) | Kết nối, và **mỗi lần** `send`/`recv` (không phải tổng thời gian truyền) | `Server not reachable: ... timed out` khi connect; `TIMEOUT: no response from server within 30 s` khi đang giao tiếp; Client đóng socket |
| Server `client_timeout` | 30 s (`configs/server.json`) | Mỗi lần chờ dữ liệu từ Client, **kể cả lúc nhàn rỗi giữa hai lệnh** | Server gửi `ERROR TIMEOUT` rồi đóng kết nối ([server.py:282-285](../../src/server/server.py#L282-L285)); file tạm bị xóa |

Một file lớn truyền chậm vẫn hoàn tất miễn là không có khoảng im lặng 30 s. CLI **không có** tùy chọn đổi `socket_timeout`; chỉ đổi qua API `FileClient(socket_timeout=...)` (miền `(0, 86400]`). Runner benchmark dùng `--client-timeout 60` ở Server (xem runbook Sprint 3).

### 7.2 Retry: Client không tự thử lại

Không có vòng retry nào trong Client hay runner. Phục hồi là **thao tác thủ công của người dùng**:

| Tình huống | Người dùng làm gì |
| --- | --- |
| Lỗi recoverable (ví dụ `FILE_BUSY`, `FILE_NOT_FOUND`, `CHECKSUM_MISMATCH` của upload) | Phiên còn mở: gõ lệnh tiếp, hoặc chờ rồi gõ lại đúng lệnh đó (`test_upload_file_busy_is_recoverable_then_list_and_retry`) |
| Lỗi fatal (mất kết nối, `TIMEOUT`, `SERVER_BUSY`, hash download sai) | Gõ `connect` lại rồi chạy lại lệnh **từ byte 0**; không có resume (`test_tc06_reconnect_after_fatal_error`) |

Trong toàn bộ code chỉ có một chỗ thử lại bên trong, và nó không liên quan đến mạng: Server gọi `os.replace` tối đa 5 lần khi Windows báo `PermissionError` thoáng qua (antivirus/indexer) lúc commit file upload ([storage.py:275-283](../../src/server/storage.py#L275-L283)).

### 7.3 Phân loại lỗi mà Client áp dụng

Nguồn: [client.py:45-62](../../src/client/client.py#L45-L62), khớp hợp đồng lỗi S2-01 v1.0.

```mermaid
flowchart TD
    A["Server trả header ERROR với code"] --> B{"code thuộc nhóm recoverable?"}
    B -- "có: INVALID_COMMAND, INVALID_FILENAME, INVALID_FILE_SIZE, FILE_TOO_LARGE, INVALID_CHECKSUM, CHECKSUM_MISMATCH, FILE_NOT_FOUND, FILE_BUSY" --> C["in lỗi, giữ kết nối, nhập lệnh tiếp"]
    B -- "không: SERVER_BUSY, INVALID_HEADER, HEADER_TOO_LARGE, TIMEOUT, TRANSFER_INCOMPLETE, CONNECTION_OR_IO_ERROR, mã lạ" --> D["in lỗi, Client tự đóng socket, cần connect lại"]
```

### 7.4 Điều gì xảy ra theo từng giai đoạn

| Giai đoạn / sự cố | Hành vi Client | File | CSV |
| --- | --- | --- | --- |
| `connect` bị từ chối / sai địa chỉ / quá hạn | `Server not reachable: ...`, `Invalid or unknown server address: ...` | — | Không có dòng (chưa có transfer) |
| `list` hoặc lệnh sai khi chưa kết nối | `Not connected. Use: connect <ip> [port]`; `Invalid command: ...` | — | Không có dòng |
| `upload`/`download` khi chưa kết nối | `Not connected. Use: connect <ip> [port]` | — | `FAILED`, không throughput |
| Upload: file local không tồn tại / không đọc được | `Local file does not exist` / `Cannot read local file`; **chưa gửi gì**, phiên giữ nguyên | — | `FAILED`, không throughput |
| Upload: Server trả `FILE_BUSY` / `FILE_TOO_LARGE` / `INVALID_*` trước `READY` | In lỗi, **không gửi payload**, giữ phiên | Server không có file mới | `FAILED` |
| Kết nối bị từ chối, Client đọc `SERVER_BUSY` ở lệnh đầu tiên | In lỗi, đóng socket, không gửi payload | Không | `FAILED` |
| Upload: mất kết nối khi đang gửi | `TransferInterrupted`: `CONNECTION_OR_IO_ERROR: connection lost during upload after X of Y bytes`; đóng socket | Server xóa file tạm, giữ file cũ | `FAILED` |
| Upload: mất kết nối **sau khi gửi hết, trước `SUCCESS`** | `... the result is unverified`; đóng socket. Không biết Server đã lưu chưa: `connect`, `list` để kiểm tra | Không rõ | `FAILED` |
| Upload: Server báo `CHECKSUM_MISMATCH` | In lỗi, **giữ phiên** | File cũ không bị ghi đè | `FAILED`, `checksum_match=false` |
| Upload: `SUCCESS` nhưng hash khác hash nguồn | `CHECKSUM_MISMATCH`, đóng socket | Server đã commit; người dùng cần upload lại | `FAILED` |
| Download: `FILE_NOT_FOUND` / `FILE_BUSY` | In lỗi, giữ phiên, không tạo `.part` | File cũ giữ nguyên | `FAILED` |
| Download: mất kết nối khi đang nhận | `connection lost during download after X of Y bytes ... partial data discarded`; đóng socket | `.part` bị xóa, file cũ giữ nguyên | `FAILED` |
| Download: hash sai / thiếu / sai định dạng | `CHECKSUM_MISMATCH`, đóng socket | `.part` bị xóa, file cũ giữ nguyên | `FAILED`, `checksum_match=false` |
| Server im lặng quá `socket_timeout` | `TIMEOUT: no response from server within N s`; đóng socket | `.part` xóa | `FAILED` |
| Server đóng kết nối không báo lỗi | `CONNECTION_OR_IO_ERROR: Server closed the connection` | — | `FAILED` |
| Nhiều Client cùng tên file | Client thứ hai nhận `FILE_BUSY` ngay (recoverable) | — | `FAILED` rồi `SUCCESS` khi làm lại |
| Tên download chứa đường dẫn (`../x`) | `Invalid filename: give only a file name, without a path.`; không gửi request | — | `FAILED` |

Mọi dòng `FAILED` có `error_message` bắt đầu bằng mã (`TIMEOUT:`, `CONNECTION_OR_IO_ERROR:`, `Server error <MÃ>:` ...) và `throughput_mbps` để trống: một lượt không được Server xác nhận checksum thì không bao giờ có throughput hợp lệ.

**Đầu ra thật** (chạy ngày 16/12/2026, Server đang có sẵn `test_10MB.bin`):

```text
> foo
Error: Invalid command: foo. Type 'help' for the list of commands.
> list
Error: Not connected. Use: connect <ip> [port]
> connect 127.0.0.1 5055
Connected to server.
> download nope.bin
Downloading nope.bin
Error: Server error FILE_NOT_FOUND: Requested file does not exist. Use 'list' to see the files on the server
> upload khong-ton-tai.bin
Error: Local file does not exist: khong-ton-tai.bin
> download ../etc/passwd
Error: Invalid filename: give only a file name, without a path.
> connect 127.0.0.1 5999
Error: Server not reachable: 127.0.0.1:5999 refused the connection
> connect no-such-host.invalid 5000
Error: Invalid or unknown server address: no-such-host.invalid
```

Dòng CSV tương ứng của lệnh `download nope.bin`: `status=FAILED`, `file_size_bytes` và `throughput_mbps` trống, `error_message="Server error FILE_NOT_FOUND: ..."`.

Các sự cố cần mô phỏng mạng (cắt kết nối giữa chừng, Server đầy, file bận, im lặng) được kiểm chứng bằng test tự động dùng TCP proxy thật cắt kết nối: `tests/test_client_real_server.py` (6 test) và `tests/test_client_reliability.py` (35 test). Kịch bản thủ công trên hai máy thật nằm ở [client-guide.md §13](../client-guide.md).

## 8. Giới hạn đã biết

| Hạng mục | Trạng thái |
| --- | --- |
| **TLS / mã hóa** | **Không có.** Nội dung file và header đi dạng rõ. Không truyền dữ liệu nhạy cảm. Không được mô tả hệ thống là "an toàn" hay "mã hóa" |
| **Resume** | **Ngoài phạm vi.** Truyền lỗi thì làm lại từ đầu; `.part` bị xóa, không dùng lại |
| **Retry tự động** | Không có (mục 7.2) |
| **Xác thực / phân quyền** | Không có; ai kết nối được là dùng được |
| **Đồng thời trên một Client** | Một `FileClient` = một socket = một thao tác; dùng từ hai thread cùng lúc báo `RuntimeError`. Muốn song song thì chạy nhiều Client |
| **Băng thông** | Chưa có cơ chế giới hạn; cột `bandwidth_limit_mbps` luôn là `unlimited`. Tham số "băng thông" của đề phải được khảo sát bằng cách khác (loại mạng Ethernet/Wi-Fi) hoặc công cụ ngoài, và phải nêu rõ trong báo cáo |
| **LIST** | Danh sách quá dài làm header vượt 64 KiB gây `HEADER_TOO_LARGE`; chưa có phân trang |
| **Số đo hiệu năng** | Mục 9 chỉ chứng minh Client đúng chức năng; số liệu loopback không đại diện cho LAN. Benchmark hai máy chính thức (S3-07) chưa có trong repo |
| **Windows/PowerShell** | Pipe lệnh vào Client bằng `\|` trong Windows PowerShell 5.1 làm lệnh đầu bị coi là `Invalid command` (ký tự lạ đứng trước `connect`). Dùng nhập tay hoặc chuyển hướng `<` qua `cmd /c` (mục 9.4, đã thử); Git Bash/Linux pipe bình thường (đã thử). Chưa thử PowerShell 7 |
| **File phát sinh khi chạy** | Mỗi lần `connect`, Client ghi `results/environment.json` và `results/environments/<uuid>.json` (chưa nằm trong `.gitignore`) làm working tree "dirty". Chế độ `benchmark` của runner đòi working tree sạch, nên chạy demo xong cần xóa hai đường dẫn này, hoặc chạy demo ở bản clone riêng |

## 9. Hướng dẫn demo tái lập từ fresh checkout

Mục tiêu: một người chưa có gì trong máy dựng lại, chạy Server + Client, nhìn thấy `SHA-256 MATCH` ở cả ba chunk và tự kiểm bằng hash độc lập. Mọi lệnh bên dưới đã được chạy trên bản clone mới từ `main` ngày 16/12/2026 (Windows 11, Python 3.11.9). **Không có secret nào được dùng hay lưu:** repo không chứa token/mật khẩu/khóa (đã rà `git grep`), `.env` nằm trong `.gitignore`, Client không cần tài khoản. Các tệp tạo ra chỉ có dữ liệu giả lập, dữ liệu ngẫu nhiên cố định seed và metadata máy (OS, CPU, RAM, IP, commit) nên **đừng commit** thư mục kết quả demo.

> Nếu chạy hai máy (khuyến nghị cho bằng chứng mạng): Server dùng `--host 0.0.0.0`, Client `connect` tới **IPv4 LAN thật của Server** (lấy bằng `ipconfig`), mở TCP 5000 trên firewall của Server. `127.0.0.1` chỉ chứng minh logic.

### 9.1 Cài đặt (một lần)

Windows PowerShell:

```powershell
git clone https://github.com/HwngBop/ET4230-file-sharing.git
cd ET4230-file-sharing
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python --version                       # phải là Python 3.11.x
```

Linux/macOS: `python3.11 -m venv .venv`, `source .venv/bin/activate`, các lệnh còn lại giống nhau. Server và Client chỉ dùng thư viện chuẩn; `requirements.txt` cần cho test và benchmark.

Tạo thư mục demo **ngoài** repo để working tree không bị bẩn, và tạo 3 file thử có kích thước đúng 1 000 000 / 10 000 000 / 50 000 000 byte (seed cố định, tái lập được):

```powershell
$demo = "..\et4230-demo"
python scripts/generate_test_files.py --output-dir "$demo\fixtures"
```

### 9.2 Terminal 1 — chạy Server

```powershell
$env:PYTHONPATH = "src"
python -m server --host 127.0.0.1 --port 5000 --storage-dir "$demo\storage"
```

Chờ dòng log `LISTENING` (`chunk_size=65536, max_clients=10`). Dừng bằng `Ctrl+C`. Trong terminal mới, đặt lại `$demo` và kích hoạt venv trước khi chạy Client.

### 9.3 Terminal 2 — chạy Client, một chunk

```powershell
python src/client/client.py --chunk-size 16384 --csv "$demo\csv\chunk16384.csv" --download-dir "$demo\dl16384"
```

Gõ lần lượt (đường dẫn upload có thể là đường dẫn đầy đủ hoặc tên file trong `client_data/uploads/`):

```text
> connect 127.0.0.1 5000
> list
> upload ..\et4230-demo\fixtures\test_10MB.bin
> list
> download test_10MB.bin
> quit
```

Kết quả mong đợi (số thời gian khác nhau mỗi lần):

```text
Connected to server.
Server has no files.
Uploading test_10MB.bin
Size: 9.5 MiB
Transfer completed; SHA-256 MATCH.
Time: 0.319 s, Application throughput: 250.66 Mbps
Files on server (1):
  test_10MB.bin
Downloading test_10MB.bin
Transfer completed; SHA-256 MATCH.
Time: 0.018 s, Application throughput: 4531.17 Mbps
Disconnected from server.
```

Lặp lại với `--chunk-size 65536` và `--chunk-size 262144` (mỗi chunk dùng `--csv` và `--download-dir` riêng để không lẫn kết quả). Dùng `Ctrl+C` hoặc `quit` để thoát.

### 9.4 Chạy tự động cả ba chunk (không phải gõ tay)

Windows PowerShell 5.1 không nên `|` thẳng vào Client (xem mục 8). Ghi lệnh vào file ASCII rồi chuyển hướng qua `cmd`:

```powershell
foreach ($c in 16384, 65536, 262144) {
  Set-Content -Encoding ascii -Path "$demo\cmds$c.txt" -Value @(
    "connect 127.0.0.1 5000", "upload $demo\fixtures\test_1MB.bin", "download test_1MB.bin", "quit")
  cmd /c "python src\client\client.py --chunk-size $c --csv $demo\csv\chunk$c.csv --download-dir $demo\dl$c < $demo\cmds$c.txt"
}
```

Linux/macOS (hoặc Git Bash):

```bash
for c in 16384 65536 262144; do
  printf 'connect 127.0.0.1 5000\nupload ../et4230-demo/fixtures/test_1MB.bin\ndownload test_1MB.bin\nquit\n' \
  | python src/client/client.py --chunk-size $c --csv ../et4230-demo/csv/chunk$c.csv --download-dir ../et4230-demo/dl$c
done
```

> **Cách đọc số liệu:** lượt chạy loopback một máy kéo dài vài mili-giây đến vài trăm mili-giây, và lượt đầu thường chậm hơn nhiều do khởi động nguội (ví dụ upload 10 MB chunk 16 KiB mất 0,319 s, còn chunk 64 KiB chạy ngay sau đó chỉ 0,012 s). Chênh lệch này là nhiễu thực nghiệm, **không** phải ảnh hưởng của chunk. Đừng trích các con số này làm kết quả so sánh; kết quả so sánh phải từ benchmark LAN có ≥ 5 lần lặp (mục 9.6).

### 9.5 Kiểm tra độc lập

Hash bốn bản của file phải **giống hệt nhau** (file gốc và ba file tải về), tính bằng công cụ của hệ điều hành chứ không bằng code dự án:

```powershell
Get-FileHash -Algorithm SHA256 "$demo\fixtures\test_1MB.bin","$demo\dl16384\test_1MB.bin","$demo\dl65536\test_1MB.bin","$demo\dl262144\test_1MB.bin" | Format-Table Hash -HideTableHeaders
```

Linux: `sha256sum ../et4230-demo/fixtures/test_1MB.bin ../et4230-demo/dl*/test_1MB.bin`. Giá trị thu được trong lần chạy kiểm chứng:

```text
5BDD8203C65FD0167E115DA5F606BDE4F352E46CD0601D86790F9D6A54781F5B   (cả 4 file)
```

(`test_10MB.bin` chạy trên Linux/Git Bash cho `ddbe2840a9ba9c19c05215eaada3fdbeb8ced8a9c7874f6b119f1c58cc658294` ở cả gốc lẫn ba bản tải về.)

Xem CSV thô, mỗi lần truyền một dòng:

```powershell
Import-Csv "$demo\csv\chunk65536.csv" | Format-Table direction,file_size_bytes,chunk_size_bytes,transfer_time_s,throughput_mbps,checksum_match,status -AutoSize
```

```text
direction file_size_bytes chunk_size_bytes transfer_time_s       throughput_mbps    checksum_match status
upload    1000000         65536            0.0025627000140957534 3121.7075568725095 true           SUCCESS
download  1000000         65536            0.005750899959821254  1391.0866222490595 true           SUCCESS
```

### 9.6 Kiểm thử, lỗi và benchmark chính thức

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q                      # toàn bộ suite, xem mục 10
python -m pytest -q tests/test_client_reliability.py tests/test_client_real_server.py tests/test_client_chunk_size.py
```

Thử các ca lỗi bằng tay trong Client: gõ `foo`, `list` khi chưa `connect`, `download nope.bin`, `upload khong-ton-tai.bin`, `connect 127.0.0.1 5999` (mục 7.4 có đầu ra thật). Khi Server tắt giữa chừng, lệnh kế tiếp báo `CONNECTION_OR_IO_ERROR`; gõ `connect` để vào lại.

Benchmark ma trận 1/5/10 Client × 16/64/256 KiB × 1/10/50 MB, 5 lần lặp, cần hai máy LAN, metadata Server và working tree sạch: làm theo [sprint3-benchmark-runbook.md](../sprint3-benchmark-runbook.md) (lệnh một dòng nằm ở README §11). Dữ liệu từ lượt chạy đó mới là cơ sở để so sánh cấu hình chunk/concurrency trong báo cáo.

### 9.7 Lưu minh chứng sau demo

Dừng Client và Server, giữ thư mục demo cùng CSV và log để đối chiếu. Xem riêng các tệp có thể đã phát sinh:

```powershell
git status --short --untracked-files=all -- results/environment.json results/environments
Get-ChildItem -LiteralPath $demo -Recurse -File
```

Đối chiếu thời gian và UUID với phiên demo. Nếu cần checkout sạch, chuyển riêng các tệp đã xác định thuộc phiên vừa chạy sang thư mục ngoài repo hoặc dùng bản clone sạch khác. Giữ nguyên dữ liệu các lần đo trước. Chạy lại `git status --short` trước khi thu metadata.

## 10. Bằng chứng kiểm chứng

Thực hiện ngày 16/12/2026 trên bản clone mới của `main` (`fc4d43f`), venv Python **3.11.9**, Windows 11, `pip install -r requirements.txt`, `PYTHONPATH=src`:

| Kiểm tra | Kết quả |
| --- | --- |
| `python -m pytest -q` (lần 1) | **235 passed, 1 failed** (38 s) |
| Test thất bại | `tests/test_server_concurrent.py::ConcurrentServerTests::test_tc02_idle_and_timeout_client_does_not_block_other_clients`, `ConnectionAbortedError: [WinError 10053]` ở phía test; thuộc test **Server**, không liên quan Client |
| Chạy riêng test đó 3 lần | 3/3 passed |
| `python -m pytest -q` (lần 2) | **236 passed** (38 s) |
| 8 file test liên quan Client/toàn vẹn/đo đạc (`test_client_reliability` 35, `test_client_real_server` 6, `test_client_chunk_size` 15, `test_client_timeout_label` 2, `test_client_runner_compat` 8, `test_integrity` 4, `test_sprint3_integrity` 6, `test_measurement` 11) | **87 passed** |
| Demo Server + Client, chunk 16/64/256 KiB, upload + download | Cả 6 lượt `SHA-256 MATCH`; hash file tải về = hash file gốc (mục 9.5) |
| Ca lỗi CLI (mục 7.4) | Hiển thị đúng thông báo, Client không thoát bất thường |

Kết luận trung thực: một test Server có tính **không ổn định (flaky) trên Windows** (1 lần fail trong 2 lần chạy toàn bộ). Chưa tìm nguyên nhân; nên báo cho người phụ trách Server (S4-01) thay vì coi là đã sạch. Kết quả này **không** là nghiệm thu Windows/LAN cho S3-07.

## 11. Đóng góp cá nhân và PR review

> **Cần duyệt.** Đóng góp được trình bày theo **nhiệm vụ được giao** (S1, S2, S3-03) và đối chiếu với code, test, lịch sử git của tác giả `AnhDuc289`. Phần thử nghiệm thủ công trên hai máy và phần rà soát/review lấy từ mô tả PR #8, #10, #15 do chính tác giả viết (ảnh minh chứng đính kèm trong các PR đó), không kiểm chứng lại được từ git.

### 11.1 Đối chiếu với nhiệm vụ được giao

**Sprint 1: Basic TCP Client & Command Interface** (PR #1)

| Yêu cầu / tiêu chí | Bằng chứng trong repo |
| --- | --- |
| `connect <ip> [port]`, không hard-code localhost; `upload`, `download`, `list`, `quit` | [client.py:500-532](../../src/client/client.py#L500-L532); `test_tc07_list_and_quit_like_sprint1` |
| File local không tồn tại không làm Client crash | `test_missing_local_file_does_not_crash` |
| Lệnh sai, Server không tồn tại, `FILE_NOT_FOUND` được báo rõ | `test_invalid_command_message`, `test_server_not_reachable`, `test_download_file_not_found_is_recoverable` (đầu ra thật ở mục 7.4) |
| Download lưu vào thư mục riêng; `quit` đóng socket | `client_data/downloads/`; `test_connect_upload_list_download_quit_and_file_not_found` (Server thật) |
| Tuân thủ protocol S1-01 | Mục 2 của chương này, [protocol.md](../protocol.md) |
| Client kết nối tới Server trên **máy khác** | Tác giả đã test trên một máy và trên hai máy chung LAN (khai báo của tác giả; ảnh hai máy của Sprint 2 ở PR #10, xem dưới) |

Ghi chú: ví dụ trong đề dùng `Size: 10.0 MB`; Client in theo MiB (`Size: 9.5 MiB` cho 10 000 000 byte). Đây là khác biệt về cách ghi đơn vị, đã nêu ở mục 6.

**Sprint 2: Client Reliability & Error Handling** (PR #8, PR #10)

| Test case giao | Test tự động |
| --- | --- |
| TC01 upload bình thường | `test_tc01_normal_upload` |
| TC02 `FILE_BUSY` trước `READY`, không gửi payload | `test_tc02_file_busy_before_ready_sends_no_payload` |
| TC03 `SERVER_BUSY`, xử lý kết nối an toàn | `test_tc03_server_busy_is_reported_and_socket_closed` |
| TC04 download ngắt giữa chừng, xóa `.part` | `test_tc04_interrupted_download_removes_part_file_and_keeps_old_file` |
| TC05 checksum sai không ghi đè file cũ | `test_tc05_checksum_mismatch_does_not_overwrite_old_file` |
| TC06 reconnect thủ công sau lỗi fatal | `test_tc06_reconnect_after_fatal_error` |
| TC07 `LIST`/`QUIT` như Sprint 1 | `test_tc07_list_and_quit_like_sprint1` |
| S2-FIX-03: cùng các tình huống với Server thật và TCP proxy cắt kết nối | `tests/test_client_real_server.py` (6 test) |

Các tiêu chí còn lại: không in `SHA-256 MATCH` giả (`test_upload_success_with_wrong_server_hash_is_failed`, `test_download_missing_checksum_is_failed_not_match`), CSV `FAILED` không throughput (mục 7.4), một `FileClient` không dùng cho hai thread (`test_client_cannot_be_used_by_two_threads_at_once`). Kết quả chạy lại ngày 16/12/2026 ở mục 10. **Ảnh/log các tình huống lỗi** (deliverable của S2) nằm trong PR #10 (S2-FIX-03), kiểm thử thật trên hai máy cùng LAN, mỗi Client dùng `--csv` và `--download-dir` riêng:

| Ca | Kết quả đã ghi trong PR #10 |
| --- | --- |
| A1 upload/download bình thường (file nhỏ và lớn) | `SHA-256 MATCH`; hash file gốc, file trên Server và file tải về trùng nhau; CSV `SUCCESS` có throughput |
| A2 `FILE_NOT_FOUND` | Recoverable, `list` chạy ngay, CSV `FAILED` không throughput |
| A3 sai port rồi nhập lại | Client không thoát, kết nối lại được |
| B1 `SERVER_BUSY` (`--max-clients 2`) | `list` và `upload` báo `SERVER_BUSY`, Client đóng socket, Server không có file, CSV `FAILED`; có chỗ trống thì `connect` lại dùng được |
| B2 `FILE_BUSY` | Không gửi payload, `list` chạy ngay, retry thành công; CSV `FAILED` rồi `SUCCESS` |
| C1 upload bị ngắt mạng | `CONNECTION_OR_IO_ERROR` hoặc `TIMEOUT`, không `SHA-256 MATCH`, Server không có file dở hay `.part`, upload lại thành công |
| C2 download bị ngắt mạng | `.part` bị xóa, hash file cũ không đổi, CSV `FAILED`, tải lại thành công |

Các ca này có thể tái hiện bằng [client-guide.md §13](../client-guide.md). Mục 7.4 của chương bổ sung đầu ra thật chạy lại ngày 16/12/2026.

**Sprint 3 S3-03: Client Configurable Transfer Chunk** (PR #15)

| Test case giao | Test tự động (`tests/test_client_chunk_size.py`) |
| --- | --- |
| TC01 upload/download 1 MB và 10 MB với 16/64/256 KiB, hash đúng | `TC01_MatrixRoundtrip` |
| TC02 kích thước không chia hết chunk | `TC02_SizesNotMultipleOfChunk` |
| TC03 Client 16 KiB ↔ Server 64 KiB và ngược lại | `TC03_ClientAndServerChunksDiffer` (4 cặp cấu hình) |
| TC04 `FAILED` không throughput, file cũ còn khi download lỗi | `TC04_FailedRowsAndOldFiles` |
| TC05 không phá runner và full pytest | `TC05_RunnerAndCli`, `tests/test_client_runner_compat.py`; full suite ở mục 10 |

Đường cấu hình chunk chính thức: `FileClient(chunk_size=...)`, `WorkerClient`, CLI `--chunk-size`; không sửa công thức Mbps hay header protocol.

Chạy tay theo mô tả PR #15 (Windows, Python 3.11.9): Client `--chunk-size` 16384, 65536, 262144 với Server chunk mặc định 64 KiB (nên 16 KiB và 256 KiB là trường hợp Client và Server khác chunk), file 10 MiB, mỗi cỡ một lượt connect, upload, download, quit. Cả ba dòng CSV `SUCCESS`, `checksum_match=true`, `chunk_size_bytes` đúng cỡ đã đặt; hash file gốc và ba bản tải về giống nhau. `--chunk-size 1000` bị từ chối (`invalid choice`) và Client không khởi động; `download` file không tồn tại ở chunk 16384 ghi dòng `FAILED` đúng chunk, không throughput. Số throughput của các lượt này không dùng để so sánh chunk.

### 11.2 Lịch sử commit

Nguồn: `git log`, tác giả `AnhDuc289`.

| Ngày | Commit | Nội dung | Tích hợp qua |
| --- | --- | --- | --- |
| 06/11 | `823900c` | CLI Client, client guide, `.gitignore` | PR #1 |
| 22/11 | `1cbf585`, `02028c1`, `8c99c5c` | Client reliability: `SERVER_BUSY`/`FILE_BUSY`, tải an toàn bằng `.part`, test | PR #8 |
| 23/11 | `cddaabc` | Gán nhãn `TIMEOUT`/`CONNECTION_OR_IO_ERROR`, test hợp đồng lỗi S2-01 | PR #8 |
| 26/11 | `acff420` | Thông báo `TIMEOUT` nêu đúng `socket_timeout` của từng Client | PR #10 |
| 26/11 | `7d4eeec`, `2bef227`, `4e5374f` | Test Client với Server thật (S2-FIX-03), khóa hợp đồng Client/runner | PR #10 |
| 26/11 | `63193c2` | Cập nhật client guide cho Sprint 2 | PR #10 |
| 03/12 | `1530f1a` | `--chunk-size` cho CLI, test chunk, tài liệu (S3-03) | PR #15 |
| 16/12 | (nhánh này) | Chương S4-02, rà soát tài liệu Client, kiểm chứng tái lập | Chờ review |

Tổng cộng 11 commit (không tính merge; `2bef227` và `4e5374f` là hai commit cùng tiêu đề), khoảng 2 800 dòng thêm và 110 dòng xóa trên toàn bộ repo theo `git log --numstat`.

**Điều S4-02 bổ sung / sửa so với tài liệu trước:**

- Ví dụ `download` trong [client-guide.md §5](../client-guide.md) in dòng `Size: ...` mà code không in cho download; đã sửa cho khớp.
- Ghi nhận hai điểm mà tài liệu cũ chưa nêu: Client tạo `results/environment*.json` làm working tree dirty, và lỗi pipe BOM trên Windows PowerShell 5.1 (mục 8).
- Ghi nhận một test Server flaky trên Windows (mục 10) để chuyển cho người phụ trách.

### 11.3 Review và rà soát trong các PR

Phần này lấy từ mục "Review / hạn chế", "Lỗi tìm thấy" và "Ghi chú cho người review" của mô tả PR do tác giả viết.

| PR | Nội dung rà soát / phát hiện của tác giả | Kết quả |
| --- | --- | --- |
| #8 (Client reliability) | Đối chiếu source với hợp đồng lỗi S2-01 và Backend đã merge (CN21-12 #7, CN21-10 #9). Tự nêu hạn chế: test dùng fake server loopback, chưa có CI, chưa nghiệm thu LAN/Windows Python 3.11. Lưu ý PR #6 của Hà Như Nguyệt cùng sửa `client.py`, tích hợp runner sau khi Client merge | Merged; hạn chế được xử lý bằng PR #10 |
| #10 (S2-FIX-03) | Sau khi ghép PR #6 và #8, phát hiện `label_error()` vẫn in "within 30 s" dù `socket_timeout=0.4` (sai cả màn hình lẫn CSV `error_message`); sửa và có test đỏ trước, xanh sau. Mỗi test mới được kiểm tra bằng cách cố ý phá hành vi tương ứng rồi xác nhận test đỏ. Ghi chú cho reviewer: mã lỗi lạ coi là fatal; test `SERVER_BUSY` phụ thuộc Server gửi lỗi rồi `shutdown(SHUT_WR)` và đọc nốt trước khi đóng, nếu Server đóng socket thô thì trên Windows Client có thể nhận RST và báo `CONNECTION_OR_IO_ERROR` | Merged |
| #15 (S3-03) | Rà soát `client.py`, `measurement.py`, `csv_logger.py`: chỉ `main()` còn so metadata với hằng 65536 và thiếu `--chunk-size`, còn lại không cần sửa. Cảnh báo cho S3-05: tại `main` `fdafef1`, `scripts/run_concurrent.py` vẫn cố định 65536 (kiểm CSV, metadata Server, `collect_host`, và không truyền `chunk_size` cho `client_factory`) | Merged |

Tác giả **không review PR của thành viên khác**. Việc đọc code Server, runner và hợp đồng lỗi chỉ nhằm làm đúng phần Client được giao (đối chiếu giao thức, tìm lỗi ghép nối như `label_error()` ở PR #10). Các PR #8, #10, #15 của tác giả đều do nhóm trưởng merge (theo lịch sử git).

Theo dõi thay đổi chương này ở [PR #20](https://github.com/HwngBop/ET4230-file-sharing/pull/20) và sơ đồ tuần tự tại [CN21-35](https://operationsystem20252.atlassian.net/browse/CN21-35).

## 12. Phụ lục: tự quan sát byte trên dây

Đoạn mã dưới dùng chính `Connection`/`encode_header` của dự án để gửi một upload 4 byte, `LIST`, `DOWNLOAD` rồi `QUIT`, in từng header đúng như trên dây. Chạy từ gốc repo khi Server đang chạy ở `127.0.0.1:5000`, lưu thành file **ngoài repo**, ví dụ `..\et4230-demo\wire_demo.py`:

```python
import hashlib, socket, sys
sys.path.insert(0, "src")                      # chạy từ gốc repo
from common.protocol import Connection, encode_header

payload = bytes([0x00, 0xFF, 0x0A, 0x58])     # có cả byte 0x0A
sha = hashlib.sha256(payload).hexdigest()

def show(tag, data):
    print(f"{tag:<4}{data!r}")

s = socket.create_connection(("127.0.0.1", 5000), timeout=10)
c = Connection(s)

def send(header):
    raw = encode_header(header); show("C->S", raw); s.sendall(raw)

def recv():
    header = c.receive_header(); show("S->C", encode_header(header)); return header

send({"command": "UPLOAD", "filename": "sample.bin", "file_size": 4, "sha256": sha}); recv()
show("C->S", payload); s.sendall(payload); recv()
send({"command": "LIST"}); recv()
send({"command": "DOWNLOAD", "filename": "sample.bin"}); header = recv()
show("S->C", c.receive_chunk(header["file_size"])); recv()
# Upload với hash cố ý sai: Server phải trả CHECKSUM_MISMATCH và giữ nguyên file cũ
bad = hashlib.sha256(b"khac").hexdigest()
send({"command": "UPLOAD", "filename": "sample.bin", "file_size": 4, "sha256": bad}); recv()
show("C->S", payload); s.sendall(payload); recv()
# File cũ phải còn nguyên sau lần upload sai hash
send({"command": "DOWNLOAD", "filename": "sample.bin"}); header = recv()
show("S->C", c.receive_chunk(header["file_size"])); recv()
send({"command": "QUIT"}); recv()
s.close()
```

```powershell
python ..\et4230-demo\wire_demo.py
```

Kết quả mong đợi: các dòng giống mục 2, và với hash sai:

```text
S->C  b'{"status":"ERROR","code":"CHECKSUM_MISMATCH","message":"Uploaded SHA-256 does not match source checksum"}\n'
```

`DOWNLOAD sample.bin` ngay sau đó vẫn trả `file_size=4` và hash `a32e...eb05`, chứng tỏ file cũ không bị ghi đè.
