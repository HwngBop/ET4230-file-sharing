# 101 câu hỏi bảo vệ ET4230

Mã đối chiếu: `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`. Trả lời trước khi mở đáp án; câu hỏi tiếp dùng để kiểm tra chiều sâu.

[Sổ tay](defense-guide.md) · [Quiz offline](quiz.html) · [S4-04](../sprint4/benchmark-results.md)

## Mạng và TCP

### Q001 · Mức 1 · Đề tài giải quyết bài toán gì?

Chia sẻ file nhị phân giữa Client và Server qua TCP/IPv4 bằng UPLOAD, DOWNLOAD, LIST, QUIT; kiểm tra đủ byte và SHA-256; Server phục vụ nhiều kết nối; runner ghi phép đo có thể truy vết. Chưa có TLS, phân quyền, resume hay GUI.

**Hỏi tiếp:** Nếu chỉ copy được file thì đóng góp của phần đo lường nằm ở đâu?

**Dẫn chứng:**
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q002 · Mức 1 · Vì sao dùng TCP thay vì UDP?

TCP cung cấp byte stream có thứ tự, phát hiện mất dữ liệu và truyền lại, flow/congestion control. Nó phù hợp truyền file tin cậy. UDP có thể dùng nhưng ứng dụng phải thiết kế lại sequencing, retransmission, congestion control và integrity; UDP không mặc nhiên nhanh hơn cho cùng mức tin cậy.

**Hỏi tiếp:** TCP đã tin cậy thì tại sao ứng dụng vẫn cần SHA-256?

**Dẫn chứng:**
- [src/common/protocol.py:23](../../src/common/protocol.py#L23) — `Connection`
- [src/client/client.py:131](../../src/client/client.py#L131) — `verify_checksum`

### Q003 · Mức 1 · Một sendall có tương ứng một recv hay một gói TCP không?

Không. TCP không giữ ranh giới write. Một sendall có thể bị chia thành nhiều segment; một recv có thể trả một phần hoặc gộp nhiều write. Repo dùng JSON+LF cho header và file_size để xác định payload; buffer giữ byte nhận dư.

**Hỏi tiếp:** Header và hai byte đầu file cùng về một recv thì xử lý thế nào?

**Dẫn chứng:**
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`
- [src/common/protocol.py:57](../../src/common/protocol.py#L57) — `Connection.receive_chunk`

### Q004 · Mức 2 · send và sendall khác nhau thế nào?

send trả số byte đã gửi vào socket và có thể ít hơn số yêu cầu, cần lặp. sendall cố gửi hết buffer hoặc ném lỗi. Thành công chỉ là giao cho socket stack theo cơ chế hệ điều hành, không xác nhận ứng dụng bên kia đã lưu file; vẫn phải chờ SUCCESS và checksum.

**Hỏi tiếp:** Nếu sendall lỗi giữa chừng, có biết chính xác bao nhiêu byte đã đến đích không?

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/server/server.py:348](../../src/server/server.py#L348) — `FileServer._download`

### Q005 · Mức 2 · TCP handshake khác READY trong protocol thế nào?

SYN, SYN-ACK, ACK thiết lập kết nối transport. READY là response ứng dụng sau khi Server kiểm tra upload và chuẩn bị staging/lock. TCP connect thành công không chứng minh Server chấp nhận file hoặc còn slot ứng dụng.

**Hỏi tiếp:** Vì sao Client có thể in Connected rồi nhận SERVER_BUSY ở lệnh đầu?

**Dẫn chứng:**
- [src/server/server.py:141](../../src/server/server.py#L141) — `FileServer._reject_busy_client`
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`

### Q006 · Mức 1 · IP và port có vai trò gì? Nhiều Client có dùng chung port 5000 không?

IP định tuyến tới host; port xác định endpoint ứng dụng. Server lắng nghe TCP 5000. Mỗi kết nối được phân biệt bởi cặp endpoint, thường 4-tuple source IP/port và destination IP/port. Nhiều socket cùng laptop có source port khác nhau nên dùng chung Server:5000 được.

**Hỏi tiếp:** Cùng source IP có làm Server không phân biệt được 10 worker không?

**Dẫn chứng:**
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`
- [scripts/run_concurrent.py:169](../../scripts/run_concurrent.py#L169) — `run_scenario`

### Q007 · Mức 1 · 0.0.0.0, 127.0.0.1 và IP LAN khác nhau thế nào?

0.0.0.0 dùng bind để nghe mọi IPv4 interface, không phải IP đích cho Client. 127.0.0.1 đi loopback của chính máy. IP LAN thực dùng khi laptop kết nối PC. Smoke loopback không đi qua đường PC Ethernet ↔ Wi-Fi laptop.

**Hỏi tiếp:** Dùng 127.0.0.1 trên laptop có vào PC bên cạnh được không?

**Dẫn chứng:**
- [src/server/config.py:13](../../src/server/config.py#L13) — `ServerConfig`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q008 · Mức 2 · Flow control và congestion control khác gì nhau?

Flow control bảo vệ receiver qua advertised receive window; congestion control điều chỉnh lượng dữ liệu đang bay để tránh quá tải đường mạng. Cả hai có thể giới hạn throughput dù chunk ứng dụng lớn. Repo dùng TCP của OS, không tự cài thuật toán này.

**Hỏi tiếp:** Muốn khẳng định congestion là bottleneck cần evidence gì?

**Dẫn chứng:**
- [src/server/server.py:59](../../src/server/server.py#L59) — `FileServer.start`
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`

### Q009 · Mức 2 · Chunk 64 KiB có vượt MTU Ethernet và gây lỗi không?

Không. Chunk là lượng dữ liệu tối đa ứng dụng xử lý mỗi vòng. Stack TCP chia theo MSS/MTU và trạng thái mạng. MTU Ethernet thường 1500 byte nhưng không phải hằng do repo áp đặt; 65536 byte không có nghĩa một IP packet 65536 byte trên dây.

**Hỏi tiếp:** MSS còn phụ thuộc IP/TCP options và IPv6 không?

**Dẫn chứng:**
- [src/common/transfer.py:1](../../src/common/transfer.py#L1)

### Q010 · Mức 3 · Bandwidth-delay product giúp giải thích throughput ra sao?

BDP = bandwidth × RTT, biểu thị lượng dữ liệu cần in flight để lấp đường truyền. Socket windows/cwnd quá nhỏ so với BDP có thể giới hạn throughput; tăng chunk Python không tự tăng cwnd. Không có RTT/window trace thì chỉ xem đây là một giả thuyết.

**Hỏi tiếp:** Vì sao đọc 256 KiB không đồng nghĩa có 256 KiB in flight?

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`

### Q011 · Mức 2 · FIN, RST và TIME_WAIT liên quan demo thế nào?

FIN đóng có thứ tự; RST hủy kết nối và có thể làm bên kia không đọc được response cuối. TIME_WAIT là trạng thái TCP sau active close để xử lý segment muộn; không có nghĩa một worker vẫn đang truyền. Repo có nhánh drain khi SERVER_BUSY để giảm reset trên Windows.

**Hỏi tiếp:** SO_REUSEADDR có thay thế việc đóng socket/worker đúng cách không?

**Dẫn chứng:**
- [src/server/server.py:141](../../src/server/server.py#L141) — `FileServer._reject_busy_client`
- [src/server/server.py:199](../../src/server/server.py#L199) — `FileServer.close`

### Q012 · Mức 3 · Nếu thầy hỏi DNS, ARP và OSI nằm ở đâu trong demo?

Protocol JSON/file là tầng ứng dụng; TCP ở transport, IPv4 ở network, Ethernet/Wi-Fi ở link. Dùng IPv4 literal thường không cần DNS để đổi tên. ARP tìm MAC next hop trên IPv4 LAN; khác subnet thì next hop là gateway. Tùy host/interface mà đường đi thực tế khác nhau, cần ipconfig/route/pcap để chứng minh.

**Hỏi tiếp:** Server nối dây thì tại sao Wi-Fi của laptop vẫn là yếu tố giới hạn?

**Dẫn chứng:**
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`
- [src/server/server.py:59](../../src/server/server.py#L59) — `FileServer.start`

## Protocol và luồng byte

### Q013 · Mức 1 · Wire format chính xác của repo là gì?

Một JSON object UTF-8 gọn kết thúc LF; sau đó đúng file_size byte binary nếu command có payload; rồi mới đến header tiếp theo. Không có length-prefix 4 byte, không base64 file và không dùng newline trong file làm delimiter.

**Hỏi tiếp:** Nếu file chứa LF hoặc byte 00 FF thì có bị chia header không?

**Dẫn chứng:**
- [src/common/protocol.py:73](../../src/common/protocol.py#L73) — `encode_header`
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`

### Q014 · Mức 2 · Nếu recv nhận nửa header thì sao?

receive_header thêm dữ liệu vào bytearray tới khi thấy LF, kiểm tra giới hạn rồi parse JSON object. Nếu socket đóng với buffer còn dở thì PeerDisconnected; nếu UTF-8/JSON sai thì INVALID_HEADER fatal. Chưa đủ header không được xử lý command.

**Hỏi tiếp:** Nếu peer không bao giờ gửi LF thì RAM có tăng vô hạn không?

**Dẫn chứng:**
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`

### Q015 · Mức 2 · Nếu recv nhận header kèm payload thì có mất byte không?

Không nếu dùng cùng Connection. receive_header chỉ lấy tới LF và giữ phần sau trong buffer. receive_chunk lấy buffer trước socket. Dùng sock.recv trực tiếp cho payload sau khi Connection đã đọc dư có thể làm mất dấu các byte đó và treo.

**Hỏi tiếp:** Hai header LIST và QUIT gộp trong một TCP write thì sao?

**Dẫn chứng:**
- [src/common/protocol.py:57](../../src/common/protocol.py#L57) — `Connection.receive_chunk`
- [tests/test_server.py:110](../../tests/test_server.py#L110) — `ServerTests.test_multiple_requests_in_one_tcp_write`

### Q016 · Mức 2 · Giới hạn header có bao gồm LF không?

Có: MAX_HEADER_BYTES=65536 bao gồm LF. receive_header và encode_header đều kiểm tra. Một JSON array cũng bị từ chối vì protocol yêu cầu object; file_size=True bị chặn ở Server dù bool là subclass int trong Python.

**Hỏi tiếp:** Tại sao dùng type(value) is int thay vì chỉ isinstance(value,int)?

**Dẫn chứng:**
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q017 · Mức 1 · Diễn giải toàn bộ một UPLOAD thành công.

Client mở/hash nguồn trước timer, gửi UPLOAD(filename,size,sha256); Server validate, lấy lock và mở staging, trả READY; Client gửi đúng size byte; Server nhận/ghi/hash, kiểm tra, replace đích rồi trả SUCCESS+sha256; Client kiểm tra hash trước khi Measurement được đánh SUCCESS và ghi CSV.

**Hỏi tiếp:** READY đã đủ để nói upload thành công chưa?

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q018 · Mức 1 · Diễn giải toàn bộ một DOWNLOAD thành công.

Client gửi DOWNLOAD; Server lấy lock, mở file, trả OK+file_size; gửi đúng size byte và SUCCESS+sha256. Client ghi/hash vào .part, đợi SUCCESS, so hash rồi rename sang đích; lỗi trước publish thì xóa .part và giữ file cũ.

**Hỏi tiếp:** Server báo SUCCESS có chứng minh laptop đã rename thành công không?

**Dẫn chứng:**
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`
- [src/server/server.py:348](../../src/server/server.py#L348) — `FileServer._download`

### Q019 · Mức 2 · File rỗng có được hỗ trợ không?

Production protocol hỗ trợ size=0; không có payload nhưng vẫn có READY/OK và completion, SHA-256 của chuỗi rỗng. Runner benchmark giới hạn fixture không rỗng vì ma trận là 1/10/50 MB. Giới hạn runner không có nghĩa protocol không truyền file rỗng.

**Hỏi tiếp:** Có được gọi receive_chunk(0) cho file rỗng không?

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/common/protocol.py:57](../../src/common/protocol.py#L57) — `Connection.receive_chunk`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q020 · Mức 2 · Khi chunk hai đầu khác nhau hoặc file không chia hết chunk thì sao?

Vẫn đúng vì mỗi bên giới hạn min(chunk, remaining) và giảm remaining theo byte thực nhận/gửi. Byte stream không cần hai vòng lặp trùng nhau. Client 16 KiB và Server 64 KiB vẫn truyền cùng nội dung; CSV ghi chunk Client, metadata ghi Server.

**Hỏi tiếp:** File 1.000.000 byte có bao nhiêu vòng đọc 64 KiB nếu luôn nhận đủ chunk?

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [tests/test_client_chunk_size.py:1](../../tests/test_client_chunk_size.py#L1)

### Q021 · Mức 3 · Có thể chèn JSON ERROR vào giữa payload download không?

Không: Client đang đếm file_size byte nên JSON sẽ bị hiểu là dữ liệu file và làm lệch framing. Server dùng sending_payload để không gửi error header giữa payload; lỗi thì đóng socket/log, Client nhận thiếu byte và fail/cleanup.

**Hỏi tiếp:** Nếu nguồn file bị truncate trong lúc download, điều gì xảy ra?

**Dẫn chứng:**
- [src/server/server.py:236](../../src/server/server.py#L236) — `FileServer._send_error`
- [src/server/server.py:348](../../src/server/server.py#L348) — `FileServer._download`

### Q022 · Mức 3 · Sender gửi thừa file_size byte thì repo làm gì?

Receiver chỉ tiêu thụ đúng file_size. Byte thừa còn trong stream có thể bị parser coi là đầu header tiếp theo và gây lỗi. Không thể lấy TCP làm ranh giới file tự động; phía gửi phải tuân size. Helper send_file_data có kiểm tra nguồn lớn/nhỏ hơn declared size; production Client có loop riêng, không được gán mọi kiểm tra helper cho production.

**Hỏi tiếp:** Nếu byte thừa tình cờ là một JSON command hợp lệ thì sao?

**Dẫn chứng:**
- [src/common/transfer.py:66](../../src/common/transfer.py#L66) — `send_file_data`
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`

### Q023 · Mức 2 · LIST có phân trang không? File tạm có lộ qua LIST không?

Chưa phân trang. FileStorage.list_files chỉ liệt kê regular file hợp lệ và sắp tên, loại staging/symlink. Nếu JSON LIST vượt header limit, Server có thể trả HEADER_TOO_LARGE rồi đóng session; đây là giới hạn cần nêu.

**Hỏi tiếp:** Nâng cấp LIST nhiều file mà giữ tương thích cần thiết kế gì?

**Dẫn chứng:**
- [src/server/storage.py:294](../../src/server/storage.py#L294) — `FileStorage.list_files`
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`

### Q024 · Mức 3 · Client và Server có version handshake hoặc xác thực phiên bản từ xa không?

Chưa. verify_commits so HEAD Client với metadata Server do người vận hành thu độc lập, đòi full 40-char SHA khớp. Metadata có thể cũ; cần thu lại từ đúng checkout đang chạy. Không gọi đây là attestation của tiến trình từ xa.

**Hỏi tiếp:** Nếu metadata SHA đúng nhưng Server đã được restart bằng checkout khác thì sao?

**Dẫn chứng:**
- [scripts/run_benchmark.py:95](../../scripts/run_benchmark.py#L95) — `verify_commits`
- [scripts/collect_environment.py:12](../../scripts/collect_environment.py#L12) — `main`

## Concurrency và storage

### Q025 · Mức 1 · Server dùng mô hình đồng thời gì?

Bounded thread-per-connection: accept loop nhận socket, tạo một worker cho session, các command trong một session tuần tự. Mặc định tối đa 10 active clients. Nhiều worker dùng chung một FileStorage, không phải mỗi request tạo một Server.

**Hỏi tiếp:** Một Client idle có cản Client khác không?

**Dẫn chứng:**
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`
- [src/server/server.py:187](../../src/server/server.py#L187) — `FileServer._client_worker`

### Q026 · Mức 2 · GIL có khiến nhiều thread vô ích không?

Không. Với CPython chuẩn, GIL hạn chế thực thi bytecode CPU-bound song song, nhưng chờ socket/file I/O có thể nhả GIL để worker khác chạy. Hashing thư viện có đặc tính riêng. Concurrency I/O có ích nhưng không được từ đó khẳng định CPU scaling tuyến tính.

**Hỏi tiếp:** Bằng chứng READY gate chứng minh CPU chạy song song hay điều gì?

**Dẫn chứng:**
- [src/server/server.py:187](../../src/server/server.py#L187) — `FileServer._client_worker`
- [scripts/run_concurrent.py:106](../../scripts/run_concurrent.py#L106) — `ReadyGate.evidence`

### Q027 · Mức 2 · max_clients khác listen backlog thế nào?

max_clients giới hạn active application sessions trong dictionary Server; listen backlog là hàng đợi kết nối của OS, không phải số worker cho phép. Repo listen(max(16,2*max_clients)); vượt active limit thì gửi SERVER_BUSY và đóng kết nối.

**Hỏi tiếp:** Tại sao connect vẫn có thể thành công khi ứng dụng đã đủ 10 Client?

**Dẫn chứng:**
- [src/server/server.py:59](../../src/server/server.py#L59) — `FileServer.start`
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`

### Q028 · Mức 2 · SERVER_BUSY và FILE_BUSY khác nhau thế nào?

SERVER_BUSY là quá số session, fatal vì Server đóng socket; Client cần connect lại. FILE_BUSY là xung đột cùng filename, recoverable và trả trước READY/OK, không gửi payload; có thể dùng session đó cho LIST hoặc retry sau khi lock được nhả.

**Hỏi tiếp:** Hai download cùng tên có cùng đọc được không?

**Dẫn chứng:**
- [src/client/client.py:90](../../src/client/client.py#L90) — `ServerError`
- [src/server/storage.py:308](../../src/server/storage.py#L308) — `FileStorage.locked`

### Q029 · Mức 2 · Global lock có bị giữ suốt lúc truyền không?

Không ở đường quản lý chung: Server lock bảo vệ dictionary active clients/workers; FileLockManager._guard bảo vệ thao tác dict _held. Quyền độc quyền filename được giữ bằng token trong lúc I/O, nhưng guard không bị giữ toàn bộ transfer; file khác tên không bị tuần tự hóa bởi guard đó.

**Hỏi tiếp:** Nếu dùng một global lock quanh mọi upload thì benchmark 10 Client sẽ ra sao?

**Dẫn chứng:**
- [src/server/storage.py:86](../../src/server/storage.py#L86) — `FileLockManager.try_acquire`
- [src/server/storage.py:308](../../src/server/storage.py#L308) — `FileStorage.locked`
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`

### Q030 · Mức 3 · Vì sao lock cần owner và token riêng?

Owner=connection_id giúp release_all khi session mất kết nối. Token phân biệt từng lần acquire; một finally muộn của owner cũ không được nhả nhầm lock mới đã được cấp sau cleanup. Đây là chống stale release, không phải quyền truy cập của người dùng.

**Hỏi tiếp:** UUID token có thay thế mutex bảo vệ _held không?

**Dẫn chứng:**
- [src/server/storage.py:95](../../src/server/storage.py#L95) — `FileLockManager.release`
- [src/server/storage.py:104](../../src/server/storage.py#L104) — `FileLockManager.release_all`

### Q031 · Mức 2 · Ai nhả lock và xóa .part khi upload bị cắt?

Context manager locked có finally nhả token; Server._upload có finally unlink staging; _handle_client cuối cùng release_all(connection_id). Nếu tiến trình chết cứng thì finally không chắc chạy; FileStorage có cleanup staging lúc khởi tạo. Không dùng chung staging cho nhiều Server đang chạy.

**Hỏi tiếp:** Client mất điện và Server bị kill có cùng cơ chế cleanup không?

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`
- [src/server/storage.py:348](../../src/server/storage.py#L348) — `FileStorage.cleanup_staging`

### Q032 · Mức 2 · os.replace đảm bảo điều gì? Có bảo đảm mất điện không?

Trong điều kiện filesystem/OS phù hợp và staging cùng filesystem, replace publish tên đích nguyên tử; không cho người đọc thấy file đang ghi dở qua đường ứng dụng. Nó không đồng nghĩa dữ liệu đã bền vững sau mất điện. Production Server flush/close nhưng không fsync đường upload này; một UploadSession khác có fsync song không phải đường Server đang dùng.

**Hỏi tiếp:** Tại sao cùng repo có fsync mà báo cáo vẫn nói không có durable-storage guarantee?

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/server/storage.py:275](../../src/server/storage.py#L275) — `FileStorage.commit_upload`
- [src/server/storage.py:154](../../src/server/storage.py#L154) — `UploadSession.commit`

### Q033 · Mức 2 · Filename được bảo vệ như thế nào?

Server chỉ chấp nhận một tên portable, chặn separator, dấu điều khiển, tên Windows reserved, tên dot/staging, symlink và target không phải regular file. Giới hạn 255 byte UTF-8. Đây là validation giảm path traversal, không phải sandbox hoàn hảo chống tiến trình ngoài thay file đồng thời.

**Hỏi tiếp:** Vì sao phải đếm byte UTF-8 thay vì chỉ số ký tự?

**Dẫn chứng:**
- [src/server/storage.py:255](../../src/server/storage.py#L255) — `FileStorage.path_for`

### Q034 · Mức 3 · Một user ngoài chương trình sửa trực tiếp storage có bị file lock chặn không?

Không. Lock manager là in-process, áp dụng cho các đường gọi FileStorage của Server này; không phải OS advisory/mandatory lock cho mọi tiến trình. Thay đổi ngoài hệ thống có thể làm sai giả định consistency hoặc TOCTOU; quy trình đo cần storage riêng được kiểm soát.

**Hỏi tiếp:** Nếu chạy hai tiến trình Server dùng chung storage thì lock có được chia sẻ không?

**Dẫn chứng:**
- [src/server/storage.py:73](../../src/server/storage.py#L73) — `FileLockManager`
- [src/server/storage.py:243](../../src/server/storage.py#L243) — `FileStorage.__init__`

### Q035 · Mức 3 · Server shutdown xử lý worker thế nào? daemon có đủ không?

close đặt stopping, đóng listener, shutdown/close active sockets để unblock I/O, rồi join các worker khác current thread với timeout. daemon không thay thế cleanup có chủ ý. Không tự hứa mọi external I/O hay worker đều kết thúc tức thì chỉ vì đã join có timeout.

**Hỏi tiếp:** Tại sao không join current thread?

**Dẫn chứng:**
- [src/server/server.py:199](../../src/server/server.py#L199) — `FileServer.close`

### Q036 · Mức 3 · Có giới hạn nào ở đường reject SERVER_BUSY cần thừa nhận?

Reject có drain bounded tối đa khoảng 1 giây để giảm RST Windows, và được gọi trực tiếp từ accept dispatch. Dưới nhiều kết nối bị từ chối, accept loop có thể tốn thời gian tại đó. Nếu worker.start lỗi, code cleanup rồi raise; có thể thoát serve loop. Đây là khả năng đọc từ code, không phải lỗi đã tái hiện hay metric hiệu năng đã đo.

**Hỏi tiếp:** Muốn tăng chịu tải vượt 10 Client sẽ ưu tiên thay đổi và đo gì?

**Dẫn chứng:**
- [src/server/server.py:141](../../src/server/server.py#L141) — `FileServer._reject_busy_client`
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`

## Integrity và xử lý lỗi

### Q037 · Mức 1 · TCP checksum khác SHA-256 thế nào?

TCP checksum bảo vệ transport theo cơ chế checksum 16-bit và không phải cryptographic file digest. SHA-256 kiểm tra nội dung file ở tầng ứng dụng giữa nguồn và đích sau đường xử lý. Đủ byte không đồng nghĩa đúng nội dung; hash cũng không tự đem lại xác thực.

**Hỏi tiếp:** Hai file cùng size nhưng khác một byte có qua kiểm tra size không?

**Dẫn chứng:**
- [src/client/client.py:131](../../src/client/client.py#L131) — `verify_checksum`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q038 · Mức 2 · SHA-256 có mã hóa file và ngăn MITM không?

Không. SHA-256 là hàm băm, 256 bit biểu diễn 64 hex ký tự, không mã hóa hay chứng minh danh tính. Kẻ tấn công kiểm soát payload và checksum có thể thay cả hai. Cần TLS và xác thực/authorization theo threat model nếu triển khai ngoài mạng tin cậy.

**Hỏi tiếp:** Hash giống nhau có phải chứng minh toán học tuyệt đối hai file giống nhau không?

**Dẫn chứng:**
- [src/common/transfer.py:41](../../src/common/transfer.py#L41) — `compare_checksums`
- [src/client/client.py:131](../../src/client/client.py#L131) — `verify_checksum`

### Q039 · Mức 2 · Server có bắt buộc checksum upload cho mọi Client không?

Client production hiện luôn gửi SHA. Server vẫn nhận request thiếu sha256 để tương thích legacy; khi thiếu chỉ tính hash nhận được và không có expected source hash để đối chiếu. Không tuyên bố mọi legacy upload đã được end-to-end verified.

**Hỏi tiếp:** Nếu header có sha256 sai định dạng thì trả lỗi ở trước hay sau READY?

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [tests/test_integrity.py:1](../../tests/test_integrity.py#L1)

### Q040 · Mức 2 · Upload gửi hết byte rồi mất SUCCESS thì có chắc thất bại ở Server không?

Không biết. Server có thể đã commit rồi response bị mất. Client phải ghi FAILED/unverified vì không đủ bằng chứng, không khẳng định Server chưa lưu. Protocol chưa có operation idempotency/query-status đảm bảo exactly-once; reconnect/LIST/kiểm tra hoặc retry là quyết định riêng.

**Hỏi tiếp:** Retry upload cùng tên có gây ghi đè một file đã commit không?

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q041 · Mức 2 · Download lỗi có làm hỏng file cũ không?

Client viết vào filename.part, chỉ replace đích sau đủ byte, SUCCESS và valid matching hash. Lỗi trước publish sẽ cố xóa part và giữ đích cũ. Không hứa cleanup luôn thành công khi OS từ chối xóa; exception cleanup không được che mất lỗi chính.

**Hỏi tiếp:** Hai FileClient dùng chung download_dir và filename có an toàn không?

**Dẫn chứng:**
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`

### Q042 · Mức 2 · Client tự reconnect và retry vô hạn không?

Không. Fatal error/drop cần connect lại; FILE_BUSY là recoverable nhưng caller quyết định retry. Runner không tự biến một transfer lỗi thành success bằng retry ẩn. Nếu bổ sung retry phải định nghĩa attempted count, backoff, timeout và idempotency.

**Hỏi tiếp:** Vì sao auto retry có thể làm sai benchmark?

**Dẫn chứng:**
- [src/client/client.py:535](../../src/client/client.py#L535) — `run_safely`
- [src/client/client.py:90](../../src/client/client.py#L90) — `ServerError`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q043 · Mức 2 · Timeout 30 giây có phải tổng thời gian truyền tối đa không?

Không, đây là timeout cho socket operation/inactivity theo cấu hình; một file truyền lâu hơn vẫn có thể xong nếu mỗi I/O tiến triển trong ngưỡng. Wall-clock transfer và socket timeout là hai đại lượng khác. Client instance timeout được dùng trong thông báo lỗi.

**Hỏi tiếp:** Mạng rất chậm nhưng luôn gửi được dữ liệu có thể vượt 30 giây không?

**Dẫn chứng:**
- [src/client/client.py:144](../../src/client/client.py#L144) — `label_error`
- [src/server/server.py:187](../../src/server/server.py#L187) — `FileServer._client_worker`
- [tests/test_client_timeout_label.py:1](../../tests/test_client_timeout_label.py#L1)

### Q044 · Mức 3 · Một FileClient có thể chia sẻ cho nhiều worker không?

Không dùng đồng thời. exclusive dùng lock acquire nonblocking để phát hiện một instance bị hai thread thao tác cùng lúc. Runner cấp instance/socket/download folder riêng. Có thể chuyển instance giữa thread nếu không overlap, nhưng không multiplex request trên cùng stream.

**Hỏi tiếp:** Nếu hai thread cùng receive_header trên một socket thì lỗi gì có thể xảy ra?

**Dẫn chứng:**
- [src/client/client.py:183](../../src/client/client.py#L183) — `FileClient.exclusive`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q045 · Mức 2 · checksum_match rỗng có nghĩa false không?

Không. true là xác minh khớp; false là xác định mismatch; trống là chưa có đủ bằng chứng/giá trị hợp lệ. status FAILED có nhiều nguyên nhân khác nhau. Không đổi unknown thành mismatch hay tính throughput hợp lệ khi chưa verified.

**Hỏi tiếp:** Một response thiếu checksum có nhất thiết chứng minh payload sai không?

**Dẫn chứng:**
- [src/client/client.py:196](../../src/client/client.py#L196) — `FileClient.measured_transfer`
- [src/common/measurement.py:42](../../src/common/measurement.py#L42) — `Measurement.finish`

### Q046 · Mức 3 · Memory có tăng theo cả file 50 MB cho mỗi worker không?

Production transfer đọc/ghi/hash từng chunk nên working buffers chủ yếu theo số worker và chunk, cộng OS socket/page cache và runtime. Không phải lúc nào O(C×file_size). Nhưng recv_exact có thể giữ n byte nếu caller yêu cầu n lớn, và smoke_test giữ toàn payload trong RAM; không gán đặc tính helper/test cho mọi production path.

**Hỏi tiếp:** RSS đo trong integrity test có phải RAM riêng của Server không?

**Dẫn chứng:**
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`
- [src/common/transfer.py:50](../../src/common/transfer.py#L50) — `recv_exact`
- [scripts/smoke_test.py:25](../../scripts/smoke_test.py#L25) — `main`
- [tests/test_sprint3_integrity.py:97](../../tests/test_sprint3_integrity.py#L97) — `Sampler`

## Đo lường và provenance

### Q047 · Mức 1 · Công thức throughput chính xác và đơn vị là gì?

Mbps = file_size_bytes×8/(transfer_time_s×1.000.000), chỉ tính trên SUCCESS hợp lệ. B là byte, t là giây. MB/s là byte/giây nên khác Mbps hệ số 8. Fixture MB thập phân khác MiB, chunk KiB nhị phân.

**Hỏi tiếp:** 10.000.000 byte trong 2 giây bằng bao nhiêu Mbps? Đây là bài tính, không phải kết quả benchmark.

**Dẫn chứng:**
- [src/common/measurement.py:8](../../src/common/measurement.py#L8) — `throughput_mbps`

### Q048 · Mức 1 · Timer bắt đầu và kết thúc ở đâu?

Client start ngay trước request, kết thúc sau completion, checksum và rename download; CSV/print sau đo. Upload mở/hash nguồn trước timer, connection/metadata/barrier ngoài timer. Trong khoảng đo vẫn có headers, Server wait tự nhiên, payload, file I/O và streaming hash.

**Hỏi tiếp:** Đây là tốc độ network thuần hay application completion throughput?

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`
- [src/common/measurement.py:17](../../src/common/measurement.py#L17) — `Measurement`

### Q049 · Mức 2 · Vì sao dùng perf_counter thay time.time?

perf_counter phù hợp đo khoảng thời gian, độ phân giải cao và tránh dùng wall clock có thể điều chỉnh. Timestamp UTC ISO8601 dùng cho ngày giờ/truy vết, còn duration là hiệu timer. Không so giá trị perf_counter tuyệt đối giữa hai máy.

**Hỏi tiếp:** Có lấy timestamp Server trừ timestamp Client để đo transfer time chính xác được không?

**Dẫn chứng:**
- [src/common/measurement.py:38](../../src/common/measurement.py#L38) — `Measurement.start`
- [src/common/measurement.py:42](../../src/common/measurement.py#L42) — `Measurement.finish`

### Q050 · Mức 3 · S2 READY gate chứng minh đồng thời bằng cách nào?

Worker nhận READY cho first upload rồi cùng chờ barrier trước gửi payload. Gate chỉ qua nếu Server đã dispatch tất cả; evidence kiểm tra mọi READY trước release đầu và các cửa sổ READY/payload-release tới completion có giao chung dương. Server tuần tự có thể nhiều socket queued nhưng không qua gate được.

**Hỏi tiếp:** Điều này có chứng minh các packet cùng có mặt trên dây hoặc CPU song song không?

**Dẫn chứng:**
- [scripts/run_concurrent.py:106](../../scripts/run_concurrent.py#L106) — `ReadyGate.evidence`
- [scripts/run_concurrent.py:138](../../scripts/run_concurrent.py#L138) — `WorkerClient.read_response`

### Q051 · Mức 3 · Vì sao S2 CSV không dùng trực tiếp so sánh hiệu năng S3?

First upload S2 timer bắt đầu trước request và bao gồm chờ READY gate nhân tạo. S3 đồng bộ trước request, không hook READY gate nên không cộng thời gian đó. Giữ S2 cho concurrency evidence, S3 cho benchmark timing; không trừ một số gate ước lượng để sửa raw lịch sử.

**Hỏi tiếp:** Nếu chỉ nhìn nhiều CONNECTED socket rồi kết luận concurrency thì thiếu gì?

**Dẫn chứng:**
- [scripts/run_concurrent.py:138](../../scripts/run_concurrent.py#L138) — `WorkerClient.read_response`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q052 · Mức 2 · UUID các loại có vai trò gì?

experiment_id gom cả đợt đo; scenario_id định danh cấu hình; session_id/repetition_index tách lần lặp; environment_id trỏ snapshot môi trường; run_id định danh từng transfer. client_id định danh worker trong session. UUID không xác thực dữ liệu, không phải checksum và không thay commit.

**Hỏi tiếp:** Muốn đi từ một điểm trên chart về một file raw cần thêm mapping nào?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [src/common/measurement.py:18](../../src/common/measurement.py#L18) — `Measurement.__init__`

### Q053 · Mức 2 · Nhiều worker ghi CSV có race không?

Mỗi Client ghi CSV riêng, parent hợp nhất raw sau khi futures xong, ghi file mới exclusive. csv_logger bản thân chỉ dành single writer; không tự thread/process safe cho một shared file. Không được đổi thành mọi worker append cùng file mà bỏ đồng bộ.

**Hỏi tiếp:** CSV có đúng header mà sai num_clients/size thì tại sao vẫn phải FAIL?

**Dẫn chứng:**
- [src/common/csv_logger.py:15](../../src/common/csv_logger.py#L15) — `append_result`
- [scripts/run_benchmark.py:34](../../scripts/run_benchmark.py#L34) — `write_csv`
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`

### Q054 · Mức 2 · Vì sao giữ FAILED mà không điền throughput bằng 0?

FAILED chưa có verified completion và có thể không biết partial bytes, nên một Mbps thành công không xác định. Throughput để trống; source_size là kế hoạch chứ không phải transferred_bytes. Tính mean trên success hợp lệ nhưng báo failures/error rate/completeness cạnh nó.

**Hỏi tiếp:** Bỏ hết failed rows rồi công bố mean cao gây bias gì?

**Dẫn chứng:**
- [src/common/measurement.py:42](../../src/common/measurement.py#L42) — `Measurement.finish`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q055 · Mức 2 · Hai bug review quan trọng của runner đã sửa là gì?

Một là so full SHA Client với Server metadata và từ chối mismatch/missing trước worker. Hai là tách smoke/benchmark: smoke PASS chỉ là correctness và acceptance_status NOT_APPLICABLE; benchmark preflight đòi đủ contract. Regression chống false PASS bảo vệ cả hai.

**Hỏi tiếp:** SHA giống nhau nhưng source chưa commit có đủ cho official mode không?

**Dẫn chứng:**
- [scripts/run_benchmark.py:95](../../scripts/run_benchmark.py#L95) — `verify_commits`
- [scripts/run_benchmark.py:110](../../scripts/run_benchmark.py#L110) — `validate_acceptance_config`
- [tests/test_benchmark_runner.py:1](../../tests/test_benchmark_runner.py#L1)

### Q056 · Mức 2 · Tại sao working tree phải sạch và runtime để ngoài checkout?

Cùng commit chưa đủ nếu source khác do local edits. collect_host ghi dirty state; benchmark đòi false rõ ràng. Collector tính cả untracked files nên runtime sinh trong repo cũng có thể làm dirty; để output/fixture/metadata ngoài checkout, không sửa JSON dirty=false để vượt kiểm tra.

**Hỏi tiếp:** Nếu branch chỉ đổi README mà SHA khác có qua check cùng commit không?

**Dẫn chứng:**
- [src/common/environment.py:17](../../src/common/environment.py#L17) — `collect_host`
- [scripts/run_benchmark.py:110](../../scripts/run_benchmark.py#L110) — `validate_acceptance_config`

### Q057 · Mức 1 · Smoke PASS, benchmark PASS và test PASS khác nhau thế nào?

Test PASS xác nhận các assertions ở môi trường test. Smoke PASS xác nhận lượt thử cấu hình có thể rút gọn; không nghiệm thu. Benchmark PASS là dataset vượt preflight và transfer validations cho cấu hình chính thức, vẫn không tự đóng ticket hoặc thay review/Windows evidence. Linux loopback không trở thành LAN chỉ vì đổi network_type trong JSON.

**Hỏi tiếp:** Nếu --repeats 1 trên Wi-Fi thì có được công bố official n=5 không?

**Dẫn chứng:**
- [scripts/run_benchmark.py:110](../../scripts/run_benchmark.py#L110) — `validate_acceptance_config`
- [scripts/run_benchmark.py:344](../../scripts/run_benchmark.py#L344) — `main`

### Q058 · Mức 3 · NaN/inf, size sai nhưng công thức Mbps nhất quán có qua được không?

Không: validate_row đối chiếu size fixture, cấu hình, identity, UUID/timestamp, checksum và finite duration/rate; size còn phải khớp biểu diễn byte nguyên. Nếu sửa size và Mbps cùng nhau vẫn phải bị chặn bởi source fixture. Summary đếm lỗi theo cấu hình planned, không nhóm nhầm vào giá trị bị hỏng.

**Hỏi tiếp:** Vì sao chỉ kiểm tra rate = size×8/time chưa đủ?

**Dẫn chứng:**
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [tests/test_benchmark_runner.py:1](../../tests/test_benchmark_runner.py#L1)

## Thống kê và diễn giải

### Q059 · Mức 1 · Có bao nhiêu cấu hình và lượt truyền theo contract?

3 số Client × 3 chunk × 3 file =27 cấu hình, 2 hướng=54 nhóm báo cáo. Với đúng 5 repeats có135 session repetitions. Số transfers dự kiến=5×(1+5+10)×3×3×2=1440, không phải 135 transfers. Đây là arithmetic thiết kế, không phải số đo đã quan sát.

**Hỏi tiếp:** Nhóm 10 Client, một chunk, một file, một direction có bao nhiêu transfer và bao nhiêu repetition?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q060 · Mức 3 · 10 Client ×5 repeats có phải 50 mẫu độc lập không?

Có 50 planned transfers mỗi direction/config, nhưng chỉ 5 repetition clusters. Worker cùng một repetition chia sẻ NIC, AP, Server, disk nên tương quan. Báo n_transfer và R riêng; nếu suy luận uncertainty thì dùng statistic per repetition hoặc phương pháp cluster-aware đã review.

**Hỏi tiếp:** Lấy std/sqrt(50) có thể làm CI quá hẹp thế nào?

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q061 · Mức 2 · Mean, median và sample std nói gì?

Mean nhạy outlier, median mô tả vị trí giữa; sample std đo độ phân tán quanh mean với mẫu số n−1. Std không phải error rate hoặc confidence interval. n=0 không có estimate, n=1 không có sample std; ghi NA/null thay vì tự gán 0.

**Hỏi tiếp:** Hai cấu hình cùng mean nhưng std khác nhau nên trình bày ra sao?

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`

### Q062 · Mức 3 · Vì sao mean của Mbps không bằng tổng byte chia tổng time?

Mean(B_i/t_i) và sum(B_i)/sum(t_i) dùng trọng số khác nhau; với nhiều Client chạy đồng thời, sum t_i còn double-count thời gian chồng lấn. Cần chọn estimand rõ ràng: mean per-transfer rate hoặc goodput theo một common wall-clock window.

**Hỏi tiếp:** Khi mọi file cùng size, mean rates và total sequential goodput liên quan mean điều hòa thế nào?

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q063 · Mức 3 · Có lấy tổng Mbps từng Client làm aggregate được không?

Không mặc định: mỗi Client có khoảng đo riêng, durations không trùng nhau. Định nghĩa hợp lý cho batch là verified SUCCESS bytes toàn batch×8 chia common makespan×1e6, công bố mixed workload và failure accounting. Đây là chỉ số CN21-24 phải triển khai/review, không phải runner hiện đã tính aggregate sẵn.

**Hỏi tiếp:** Tại sao cộng cả upload+download rồi so với link speed một chiều dễ gây hiểu nhầm?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q064 · Mức 2 · Makespan hiện đo khoảng nào?

Per-repetition: từ trước worker pool đến khi workers cleanup xong; gồm connect, hashing, barrier, transfer, quit. Không bằng transfer_time_s và không đo riêng từng hướng. Parent còn làm CSV/environment/summary sau pool. Total experiment wall clock cũng chụp trước final summary write.

**Hỏi tiếp:** Có lấy batch makespan để thay từng Client transfer timer trong công thức cũ không?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q065 · Mức 3 · Runner đo upload và download theo hai pha riêng không?

Không. Mỗi worker upload rồi download ngay; worker nhanh có thể download trong khi worker khác còn upload. Báo per-direction metrics trong mixed workload, không gọi throughput pha thuần. Raw không có monotonic start/end từng transfer để dựng chính xác active window theo hướng.

**Hỏi tiếp:** Muốn đo upload-only rồi download-only cần thiết kế lại thí nghiệm như thế nào?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint3-benchmark-runbook.md:1](../../report/sprint3-benchmark-runbook.md#L1)

### Q066 · Mức 2 · Error rate cần tính thế nào khi thiếu raw rows?

Tỷ lệ failed+invalid trên recorded attempts phải đi kèm số planned/recorded/missing và missing rate. Missing không có row có thể biến mất khỏi denominator nếu chỉ đếm CSV. Skipped download là failed planned attempt theo runner, không nhất thiết là network download đã bắt đầu.

**Hỏi tiếp:** Một worker chết trước khi xuất kết quả thì có được mặc định coi các lượt của nó thành công không?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q067 · Mức 3 · 5 repeats có đủ để khẳng định chunk A tốt hơn B không?

Không tự bảo đảm. Cần xem effect size, dispersion, error/completeness, cách chọn batch và đơn vị độc lập; Wi-Fi/caches/order là confounders. Không thấy khác biệt không chứng minh bằng nhau; thấy mean khác không tự chứng minh có ý nghĩa thống kê hay nhân quả.

**Hỏi tiếp:** Nếu yêu cầu CI/t-test, cần kiểm tra giả định và clustering nào trước?

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q068 · Mức 2 · Wi-Fi, cache và disk I/O có thể làm sai diễn giải ra sao?

Wi-Fi chia sẻ airtime và đổi PHY rate; prehash/upload vừa ghi làm ấm page cache cho download; thứ tự cố định có drift/thermal/background effects; disk/hash CPU cùng nằm trong completion path. Không có trace/counters không xác định bottleneck chỉ từ một rate.

**Hỏi tiếp:** Tăng chunk mà rate không tăng có thể giải thích theo những giả thuyết nào?

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q069 · Mức 2 · Ba hình cuối cần có những gì để truy vết?

Ví dụ chunk-vs-rate, concurrency-vs-goodput/makespan và upload-vs-download: axes/units, điều kiện cấu hình, R/n, meaning of error bars, failures, raw UUID mapping, processed/script revision và lệnh tái tạo. Chỉ nhúng khi CN21-24/25 có nguồn đã audit; không tạo ba đường giả để đủ deliverable.

**Hỏi tiếp:** Nếu chart có std bars, tại sao không gọi nó là 95% CI?

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q070 · Mức 3 · Chưa có raw LAN chính thức thì kết luận định lượng thế nào?

Chưa kết luận chunk tối ưu, scalability LAN, error rate hoặc upload nhanh hơn download. Có thể trình bày kiến trúc đo và functional/loopback evidence đúng phạm vi. S4-04 vẫn draft/block bởi CN21-24 và CN21-25; giữ ô chưa đo khác 0.

**Hỏi tiếp:** Thầy yêu cầu chọn best chunk ngay thì nên trả lời dựa bằng chứng thế nào?

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)
- [results/sprint3/samples/README.md:1](../../results/sprint3/samples/README.md#L1)

## Demo, bằng chứng và phản biện

### Q071 · Mức 1 · Một kịch bản demo ngắn có kiểm chứng nên đi qua bước nào?

Ghi revision và Python/OS; Server LISTENING; connect/LIST; upload file mới; download; verify SHA-256 nguồn/đích; chỉ raw CSV và metadata. Sau đó demo lỗi recoverable như FILE_NOT_FOUND/FILE_BUSY, cuối cùng nói giới hạn và điều kiện chưa đo. Không mở một benchmark 14GB đột xuất khi bảo vệ.

**Hỏi tiếp:** Nếu không có máy thứ hai hôm bảo vệ, nhãn evidence phải thay thế nào?

**Dẫn chứng:**
- [report/sprint3-benchmark-runbook.md:1](../../report/sprint3-benchmark-runbook.md#L1)
- [scripts/smoke_test.py:25](../../scripts/smoke_test.py#L25) — `main`

### Q072 · Mức 2 · Nhìn vào CSV cần kiểm tra gì trước khi đọc cột Mbps?

Mode/scope và metadata, commit/dirty, đúng fixture bytes/chunk/client/direction, UUID/repetition/completeness, SUCCESS+checksum và validation_error. Rate chỉ đáng đọc khi phép đo hợp lệ; nhanh nhưng sai checksum không được xem thành công.

**Hỏi tiếp:** Raw cũ không có run_mode thì có được sửa tay thành benchmark không?

**Dẫn chứng:**
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`
- [results/sprint3/samples/README.md:1](../../results/sprint3/samples/README.md#L1)

### Q073 · Mức 2 · Phần đóng góp của Nguyệt nên trình bày thế nào?

Dẫn các PR/file đã có: nền tảng measurement/logging và concurrent runner, benchmark runner S3-05, fix commit mismatch và phân loại smoke/acceptance; S4-04 là narrative tích hợp pipeline/raw của dependency. Nêu rõ Server/Client/Storage là công việc nhóm; không nhận là tự viết toàn hệ thống hoặc tự chạy LAN chưa có evidence.

**Hỏi tiếp:** Hãy mở một regression test do phần runner yêu cầu và giải thích trước/sau bug.

**Dẫn chứng:**
- [tests/test_benchmark_runner.py:1](../../tests/test_benchmark_runner.py#L1)
- [report/concurrent-csv-validation.md:1](../../report/concurrent-csv-validation.md#L1)
- [scripts/run_benchmark.py:1](../../scripts/run_benchmark.py#L1)

### Q074 · Mức 3 · Nếu thầy sửa raw num_clients hoặc throughput thành NaN thì sao?

Một CSV hỏng không được đưa thẳng vào tính mean. validate_row sẽ báo identity/configuration mismatch hoặc invalid metric; summary account lỗi theo planned configuration. Phải giữ artifact lỗi để audit, không sửa số cho pass. Dữ liệu chính thức vẫn cần pipeline CN21-24 kiểm tra lại đầu vào.

**Hỏi tiếp:** Nếu thầy thay size và throughput cùng lúc để công thức vẫn đúng thì kiểm tra nào bắt được?

**Dẫn chứng:**
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`
- [tests/test_benchmark_runner.py:1](../../tests/test_benchmark_runner.py#L1)

### Q075 · Mức 2 · Nếu kết nối refused hoặc timeout trong demo thì chẩn đoán gì?

Refused thường không có listener hoặc bị reject; timeout có thể là routing/firewall/peer stall. Kiểm tra đúng host/port, LISTENING, cùng LAN/VLAN, firewall, Test-NetConnection và slot còn trống. Không đổi checksum/status hoặc tăng timeout vô hạn để che lỗi.

**Hỏi tiếp:** Có thể phân biệt chắc chắn firewall drop và host down chỉ bằng một timeout không?

**Dẫn chứng:**
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`
- [report/client-guide.md:1](../../report/client-guide.md#L1)

### Q076 · Mức 3 · Nếu hỏi “10 Client là 10 máy thật phải không?” thì trả lời gì?

Không. Runner tạo 10 FileClient/socket trên một laptop, đủ kiểm tra Server phục vụ session đồng thời và contention trên cùng NIC. Không mô phỏng 10 host độc lập có RSSI/AP/load riêng. Benchmark chỉ suy rộng trong topology đã đo.

**Hỏi tiếp:** Muốn nghiên cứu công bằng giữa nhiều laptop Wi-Fi cần bổ sung gì?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q077 · Mức 3 · Nếu thầy yêu cầu bảo đảm exactly-once, resume hoặc TLS ngay trong giải thích?

Nêu hiện chưa có. Exactly-once cần operation id, durable dedup/status và định nghĩa retry; resume cần offset/version/hash từng vùng; TLS cần certificates/verification và threat model. Đây là hướng mở rộng có trade-off, không được gọi là tính năng đã triển khai.

**Hỏi tiếp:** Có dùng QUIT thành công làm bằng chứng tất cả file đã durable được không?

**Dẫn chứng:**
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`
- [src/client/client.py:469](../../src/client/client.py#L469) — `FileClient._quit`

### Q078 · Mức 2 · Làm thế nào chứng minh đã hiểu thay vì chỉ đọc thuộc?

Tự vẽ luồng header/payload, chỉ đúng hàm start/end/lock/finally, dự đoán kết quả khi ngắt mạng/mismatch và chạy test tương ứng; tự tính units/counts rồi giải thích một raw row qua UUID. Khi không có evidence, nêu giới hạn và phép đo cần làm tiếp.

**Hỏi tiếp:** Không nhìn tài liệu: tại sao không chèn ERROR giữa payload, tại sao không cộng Mbps, tại sao cùng SHA chưa là attestation?

**Dẫn chứng:**
- [src/common/protocol.py:23](../../src/common/protocol.py#L23) — `Connection`
- [scripts/run_benchmark.py:1](../../scripts/run_benchmark.py#L1)
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

## Câu hỏi nâng cao và tình huống

### Q079 · Mức 3 · TCP slow start, RTT và file nhỏ có thể ảnh hưởng benchmark ra sao?

File nhỏ có thể bị chi phối bởi request/response, scheduling và giai đoạn tăng congestion window; file lớn dễ amortize fixed overhead hơn. Không có pcap/RTT/cwnd evidence thì không khẳng định slow start là nguyên nhân duy nhất. Kết nối mới ở mỗi repetition cũng là một phần thiết kế.

**Hỏi tiếp:** Nếu tái dùng một connection cho mọi repetition thì estimand có thay đổi không?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q080 · Mức 3 · Nagle/delayed ACK có được tắt trong repo không?

Code không cấu hình TCP_NODELAY; hành vi phụ thuộc mặc định OS. Headers nhỏ có thể tương tác Nagle/delayed ACK nhưng không được lấy đó làm giải thích chắc chắn cho mọi outlier. Muốn thử phải chốt config, capture và so bằng experiment có kiểm soát.

**Hỏi tiếp:** Tắt TCP_NODELAY có tự động làm upload 50 MB nhanh hơn không?

**Dẫn chứng:**
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`
- [src/server/server.py:59](../../src/server/server.py#L59) — `FileServer.start`

### Q081 · Mức 3 · Có thể suy ra fairness từ aggregate throughput không?

Không. Aggregate tốt vẫn có thể một Client chiếm phần lớn băng thông. Cần xem phân phối per-client trong cùng repetition và có thể dùng một metric công bằng được định nghĩa trước; nêu shared NIC/topology. Repo chưa tính fairness index sẵn.

**Hỏi tiếp:** Nếu thêm Jain index thì phải chọn cùng cửa sổ và các rate hợp lệ thế nào?

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q082 · Mức 3 · Thứ tự file có chắc 1 MB rồi 10 MB rồi 50 MB không?

Không. files được sorted theo tên; tên test_10MB.bin có thể đứng trước test_1MB.bin. Phải đọc manifest/ordering và source, không suy thứ tự numeric từ danh sách size. Fixed order và prehash có thể gây cache/order confounding.

**Hỏi tiếp:** Randomize order có phá tái lập không nếu lưu seed và actual ordering?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [scripts/generate_test_files.py:12](../../scripts/generate_test_files.py#L12) — `generate_files`

### Q083 · Mức 3 · Nếu file nguồn đổi sau bước prehash thì chuyện gì xảy ra?

Client gửi hash đã tính trước; nếu byte được gửi khác hash, Server với expected SHA sẽ reject và giữ file cũ. Không có snapshot lock nguồn giữa hash và send, nên đây là giả định cần kiểm soát. Runner kiểm tra fixture hash trước repetition nhưng không khóa mọi tiến trình ngoài.

**Hỏi tiếp:** Nếu source lớn thêm sau declared size, production Client và helper có cùng kiểm tra không?

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/common/transfer.py:66](../../src/common/transfer.py#L66) — `send_file_data`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q084 · Mức 3 · Server log DOWNLOAD SUCCESS nhưng Client log FAILED có mâu thuẫn không?

Không nhất thiết. Server chỉ biết đã gửi bytes/completion; Client có thể lỗi disk, nhận không đủ, mất completion hoặc rename thất bại. Không có application ACK sau Client publish. Phải nêu ý nghĩa status tại từng endpoint, không ép log hai bên giống nhau.

**Hỏi tiếp:** Muốn Server xác nhận Client đã lưu xong phải mở rộng protocol gì?

**Dẫn chứng:**
- [src/server/server.py:348](../../src/server/server.py#L348) — `FileServer._download`
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`

### Q085 · Mức 3 · “Lock nonblocking nên không thể deadlock” có phải kết luận tuyệt đối không?

Không. Nonblocking filename acquisition tránh chu kỳ chờ file lock theo đường đó, nhưng hệ thống còn mutex, socket I/O, joins và external resources. Cần phân tích lock ordering và test timeout/shutdown, không suy an toàn mọi tình huống từ một policy.

**Hỏi tiếp:** Vì sao không giữ guard rồi chờ network?

**Dẫn chứng:**
- [src/server/storage.py:73](../../src/server/storage.py#L73) — `FileLockManager`
- [src/server/server.py:199](../../src/server/server.py#L199) — `FileServer.close`

### Q086 · Mức 3 · JSON parser thành công có nghĩa header hoàn toàn hợp lệ chưa?

Chưa. Parser chỉ kiểm tra decode/object và header bound; command, filename, size, checksum cần validation riêng. encode_header chặn nonfinite khi gửi, còn decoder không thay một schema validator tổng quát. Benchmark còn kiểm tra isfinite trên số đo.

**Hỏi tiếp:** Vì sao validate_row không chỉ dựa vào status SUCCESS từ Client?

**Dẫn chứng:**
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`

### Q087 · Mức 2 · Giới hạn max_file_size có phải giới hạn RAM hoặc quota ổ đĩa không?

Không. Nó từ chối upload lớn hơn limit trước READY. Nó không reserve disk space, không đặt tổng quota nhiều file và không bảo đảm còn đủ dung lượng cho 1440 transfers. Disk full vẫn có thể xảy ra trong write và phải fail/cleanup.

**Hỏi tiếp:** Trước ma trận cần dự tính storage bao nhiêu và ai được xóa?

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/server/config.py:13](../../src/server/config.py#L13) — `ServerConfig`
- [report/sprint3-benchmark-runbook.md:1](../../report/sprint3-benchmark-runbook.md#L1)

### Q088 · Mức 3 · Số 64 KiB của header và chunk có cùng ý nghĩa không?

Không. MAX_HEADER_BYTES giới hạn một JSON frame gồm LF, còn chunk_size giới hạn buffer vòng đọc/ghi binary. Cùng mặc định 65536 chỉ là hai lựa chọn khác nhau; đổi Client chunk không đổi wire header limit.

**Hỏi tiếp:** LIST lớn có được chữa bằng cách tăng --chunk-size Client không?

**Dẫn chứng:**
- [src/common/protocol.py:1](../../src/common/protocol.py#L1)
- [src/client/client.py:154](../../src/client/client.py#L154) — `FileClient.__init__`

### Q089 · Mức 2 · Chạy Server từ thư mục khác thì đường dẫn JSON được hiểu thế nào?

load_config lấy config mặc định theo project root, resolve storage_dir/log_file trong JSON tương đối với thư mục file config; CLI overrides được Path resolve từ môi trường gọi. Cần nêu đúng lệnh và cwd để tái lập, không chỉ copy một folder.

**Hỏi tiếp:** Vì sao chỉ ghi tên storage-dir mà thiếu cwd có thể gây nhầm dữ liệu?

**Dẫn chứng:**
- [src/server/config.py:44](../../src/server/config.py#L44) — `load_config`

### Q090 · Mức 3 · Tại sao một thay đổi chỉ ở tài liệu vẫn làm SHA mismatch?

Check đang so full repository commit, không so riêng source binaries. Đó là policy bảo thủ để chốt cùng revision reproducible; hai commit khác dù runtime trông giống nhau vẫn bị từ chối. Muốn nới thành source fingerprint cần contract mới và audit riêng, không sửa metadata để lách.

**Hỏi tiếp:** Nếu hai checkout cùng SHA nhưng dirty state khác nhau thì benchmark mode làm gì?

**Dẫn chứng:**
- [scripts/run_benchmark.py:95](../../scripts/run_benchmark.py#L95) — `verify_commits`
- [scripts/run_benchmark.py:110](../../scripts/run_benchmark.py#L110) — `validate_acceptance_config`

### Q091 · Mức 2 · Packet Wireshark lớn hơn MTU có chứng minh chunk gửi thành packet lớn không?

Không. Capture trên host có thể chịu offload/coalescing như TSO/GSO/GRO, hoặc ở vị trí khác trên đường mạng. Phân biệt host capture và frames thực trên wire; cần ghi vị trí capture và offload setting nếu diễn giải segment size.

**Hỏi tiếp:** Phân biệt TCP retransmission và app gửi lại toàn file dựa vào đâu?

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/common/protocol.py:1](../../src/common/protocol.py#L1)

### Q092 · Mức 2 · Ping thất bại có đủ kết luận TCP Server không dùng được không?

Không. ICMP có thể bị chặn trong khi TCP port vẫn mở; ping thành công cũng không chứng minh có listener ở port 5000. Kiểm tra TCP bằng Test-NetConnection, LISTENING, IP/route/firewall và response application.

**Hỏi tiếp:** Vì sao IP đúng nhưng khác VLAN/client isolation vẫn không kết nối được?

**Dẫn chứng:**
- [report/client-guide.md:1](../../report/client-guide.md#L1)
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`

### Q093 · Mức 2 · UUID, IP và filename có phải cơ chế xác thực người dùng không?

Không. Chúng phục vụ định danh/truy vết hoặc routing; không chứng minh quyền upload/download. Repo chưa có login/authorization. SHA file và SHA commit cũng không cấp quyền. Khi bảo vệ phải phân biệt integrity, authenticity và confidentiality.

**Hỏi tiếp:** Nếu cần nhiều user riêng biệt thì thêm policy ở những bước nào?

**Dẫn chứng:**
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`
- [src/server/storage.py:255](../../src/server/storage.py#L255) — `FileStorage.path_for`

### Q094 · Mức 3 · Metadata có CPU/RAM vậy đã mô tả đầy đủ thiết bị benchmark chưa?

Chưa. Collector ghi tài nguyên OS nhìn thấy, có thể là VM/container; chưa tự ghi đủ model disk, Wi-Fi band/channel/RSSI, AP, power plan và background load. Cần nhật ký vận hành bổ sung; không lấy cấu hình máy khác để lấp trường unknown.

**Hỏi tiếp:** Thiếu psutil thì collector làm gì và có được tự bịa RAM không?

**Dẫn chứng:**
- [src/common/environment.py:17](../../src/common/environment.py#L17) — `collect_host`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q095 · Mức 3 · Nếu upload thất bại rồi download bị skipped, báo lỗi theo hướng thế nào?

Runner tạo một FAILED record cho download dự kiến bị bỏ qua, không có thời gian/rate giả. Báo attempted/planned policy và skipped riêng để người đọc không nghĩ đã có một network download rồi lỗi. Summary failures vẫn phải phản ánh batch không hoàn chỉnh.

**Hỏi tiếp:** Nếu chỉ giữ các download đã thực sự bắt đầu thì mẫu số planned completeness cần đổi ra sao?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q096 · Mức 3 · Kết quả best chunk từ một file có suy ra mọi size và số Client không?

Không. Fixed overhead, CPU/hash, disk/cache và contention có thể làm interaction giữa size, chunk và C. Trình bày theo config/direction, effect size và uncertainty; không gộp tùy ý 1/10/50 MB rồi công bố một winner phổ quát.

**Hỏi tiếp:** Nếu mean cao hơn nhưng failures cũng cao hơn thì nên đề xuất kết luận gì?

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q097 · Mức 2 · Nếu không có đủ hai sample thành công thì std xử lý thế nào?

n=0 không có mean/median/std; n=1 chỉ mô tả được một rate, sample std chưa xác định. Giữ NA/null, kèm failed/missing counts. Không điền std=0 hoặc copy mẫu cũ để đủ n.

**Hỏi tiếp:** Một config toàn FAIL có được vẽ cột 0 Mbps như một đo throughput thành công không?

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q098 · Mức 3 · Có thể dùng combined bytes/makespan để đánh giá đường truyền full-duplex không?

Có thể báo combined application goodput nếu định nghĩa rõ cả hai hướng và common window, nhưng không gọi đó là tốc độ vật lý một chiều. Workload có protocol/hash/disk và mixed scheduling. Để nghiên cứu duplex riêng cần thí nghiệm/telemetry phù hợp, không suy từ tổng CSV rates.

**Hỏi tiếp:** Vì sao makespan giữ setup/hash có thể làm aggregate thấp hơn trực giác?

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q099 · Mức 3 · Phân biệt điều đã chứng minh, giả thuyết và hướng phát triển thế nào?

Điều đã chứng minh cần code/test hoặc raw evidence đúng scope; giả thuyết bottleneck cần phép đo xác nhận; hướng phát triển như TLS/resume/selector chưa có trong main. Một câu trả lời tốt chỉ rõ ba mức, không biến ý tưởng thành chức năng đã làm.

**Hỏi tiếp:** Nếu chưa từng chạy LAN, mở bằng chứng nào để trình bày đúng mức hiện có?

**Dẫn chứng:**
- [results/sprint3/samples/README.md:1](../../results/sprint3/samples/README.md#L1)
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q100 · Mức 3 · Nếu thầy đưa một câu hỏi chưa chuẩn bị thì suy luận theo khung nào?

Xác định tầng và endpoint, trạng thái trước/sau lỗi, byte/lock/file ownership, timer và evidence cần thiết. Dẫn hàm liên quan, nêu điều chắc từ code rồi phần cần thử nghiệm. Có thể nói chưa có số liệu thay vì phỏng đoán; đề xuất một test có expected result rõ ràng.

**Hỏi tiếp:** Hãy áp dụng khung đó cho “mất điện ngay sau replace nhưng trước SUCCESS”.

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`

## Kết quả LAN thực nghiệm

### Q101 · Mức 3 · Số liệu LAN thật cho thấy tăng Client có làm hệ thống nhanh hơn không?

Dataset 0d359eac có 1.440 SUCCESS/135 session, 27 cấu hình, R=5. File 50 MB/256 KiB: C=1/5/10 cho upload mỗi Client 270,588/60,554/31,422 Mbps; combined batch goodput 212,761/266,886/262,615 Mbps. Tăng Client giảm tốc độ từng Client và tổng gần plateau từ 5 lên 10. Combined là tổng verified bytes upload+download/full repetition makespan, có setup/cleanup; không sum Mbps. Chưa có counters để kết luận Wi-Fi hay CPU/disk là nghẽn.

**Hỏi tiếp:** Tại sao n=50 transfer của cấu hình 10 Client không phải 50 repetitions độc lập? Vì worker trong cùng 5 session chia sẻ tài nguyên. Error bars của hình là sample SD của 5 repetition means, không CI.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1) — `Kết quả LAN và cửa sổ thời gian`

