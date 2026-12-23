# 111 câu hỏi bảo vệ ET4230

Mã đối chiếu: `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`. Trả lời trước khi mở đáp án; câu hỏi tiếp dùng để kiểm tra chiều sâu.

[Sổ tay](defense-guide.md) · [Quiz offline](quiz.html) · [S4-04](../sprint4/benchmark-results.md)

## Mạng và TCP

### Q001 · Mức 1 · Đề tài giải quyết bài toán gì?

Chia sẻ file nhị phân giữa Client và Server qua TCP/IPv4 bằng UPLOAD, DOWNLOAD, LIST, QUIT; kiểm tra đủ byte và SHA-256; Server phục vụ nhiều kết nối; runner ghi phép đo có thể truy vết. Chưa có TLS, phân quyền, resume hay GUI.

**Hỏi tiếp:** Nếu chỉ copy được file thì đóng góp của phần đo lường nằm ở đâu?

**Gợi ý:** Mã lượt, thời lượng, cấu hình và kết quả kiểm tra tệp cho phép so sánh các lần chạy và truy ngược số liệu.

**Dẫn chứng:**
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q002 · Mức 1 · Vì sao dùng TCP thay vì UDP?

TCP cung cấp byte stream có thứ tự, phát hiện mất dữ liệu và truyền lại, flow/congestion control. Nó phù hợp truyền file tin cậy. UDP có thể dùng nhưng ứng dụng phải thiết kế lại sequencing, retransmission, congestion control và integrity; UDP không mặc nhiên nhanh hơn cho cùng mức tin cậy.

**Hỏi tiếp:** TCP đã tin cậy thì tại sao ứng dụng vẫn cần SHA-256?

**Gợi ý:** Ứng dụng phải xác minh nội dung thực nhận với tệp nguồn. TCP không kiểm tra tệp đích trên đĩa.

**Dẫn chứng:**
- [src/common/protocol.py:23](../../src/common/protocol.py#L23) — `Connection`
- [src/client/client.py:131](../../src/client/client.py#L131) — `verify_checksum`

### Q003 · Mức 1 · Một sendall có tương ứng một recv hay một gói TCP không?

Không. TCP không giữ ranh giới write. Một sendall có thể bị chia thành nhiều segment; một recv có thể trả một phần hoặc gộp nhiều write. Repo dùng JSON+LF cho header và file_size để xác định payload; buffer giữ byte nhận dư.

**Hỏi tiếp:** Header và hai byte đầu file cùng về một recv thì xử lý thế nào?

**Gợi ý:** Đọc đến LF, giữ hai byte dư và trừ chúng khỏi số byte còn phải nhận.

**Dẫn chứng:**
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`
- [src/common/protocol.py:57](../../src/common/protocol.py#L57) — `Connection.receive_chunk`

### Q004 · Mức 2 · send và sendall khác nhau thế nào?

send trả số byte đã gửi vào socket và có thể ít hơn số yêu cầu, cần lặp. sendall cố gửi hết buffer hoặc ném lỗi. Thành công chỉ là giao cho socket stack theo cơ chế hệ điều hành, không xác nhận ứng dụng bên kia đã lưu file; vẫn phải chờ SUCCESS và checksum.

**Hỏi tiếp:** Nếu sendall lỗi giữa chừng, có biết chính xác bao nhiêu byte đã đến đích không?

**Gợi ý:** Không suy ra được số đã tới đích từ ngoại lệ. Cần phản hồi ứng dụng để xác minh.

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/server/server.py:348](../../src/server/server.py#L348) — `FileServer._download`

### Q005 · Mức 2 · TCP handshake khác READY trong protocol thế nào?

SYN, SYN-ACK, ACK thiết lập kết nối transport. READY là response ứng dụng sau khi Server kiểm tra upload và chuẩn bị staging/lock. TCP connect thành công không chứng minh Server chấp nhận file hoặc còn slot ứng dụng.

**Hỏi tiếp:** Vì sao Client có thể in Connected rồi nhận SERVER_BUSY ở lệnh đầu?

**Gợi ý:** Hệ điều hành đã thiết lập TCP nhưng Server còn phải xét giới hạn số phiên.

**Dẫn chứng:**
- [src/server/server.py:141](../../src/server/server.py#L141) — `FileServer._reject_busy_client`
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`

### Q006 · Mức 1 · IP và port có vai trò gì? Nhiều Client có dùng chung port 5000 không?

IP định tuyến tới host; port xác định endpoint ứng dụng. Server lắng nghe TCP 5000. Mỗi kết nối được phân biệt bởi cặp endpoint, thường 4-tuple source IP/port và destination IP/port. Nhiều socket cùng laptop có source port khác nhau nên dùng chung Server:5000 được.

**Hỏi tiếp:** Cùng source IP có làm Server không phân biệt được 10 worker không?

**Gợi ý:** Cổng nguồn khác nhau giúp phân biệt các kết nối cùng địa chỉ tới cùng dịch vụ.

**Dẫn chứng:**
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`
- [scripts/run_concurrent.py:169](../../scripts/run_concurrent.py#L169) — `run_scenario`

### Q007 · Mức 1 · 0.0.0.0, 127.0.0.1 và IP LAN khác nhau thế nào?

0.0.0.0 dùng bind để nghe mọi IPv4 interface, không phải IP đích cho Client. 127.0.0.1 đi loopback của chính máy. IP LAN thực dùng khi laptop kết nối PC. Smoke loopback không đi qua đường PC Ethernet ↔ Wi-Fi laptop.

**Hỏi tiếp:** Dùng 127.0.0.1 trên laptop có vào PC bên cạnh được không?

**Gợi ý:** Địa chỉ này chỉ tới chính máy đang chạy Client. Hãy dùng IP LAN của PC.

**Dẫn chứng:**
- [src/server/config.py:13](../../src/server/config.py#L13) — `ServerConfig`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q008 · Mức 2 · Flow control và congestion control khác gì nhau?

Flow control bảo vệ receiver qua advertised receive window; congestion control điều chỉnh lượng dữ liệu đang bay để tránh quá tải đường mạng. Cả hai có thể giới hạn throughput dù chunk ứng dụng lớn. Repo dùng TCP của OS, không tự cài thuật toán này.

**Hỏi tiếp:** Muốn khẳng định congestion là bottleneck cần evidence gì?

**Gợi ý:** Đo mất gói, RTT, cửa sổ, truyền lại và sức tải hai máy, sau đó thử đối chứng với cùng lượng dữ liệu.

**Dẫn chứng:**
- [src/server/server.py:59](../../src/server/server.py#L59) — `FileServer.start`
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`

### Q009 · Mức 2 · Chunk 64 KiB có vượt MTU Ethernet và gây lỗi không?

Không. Chunk là lượng dữ liệu tối đa ứng dụng xử lý mỗi vòng. Stack TCP chia theo MSS/MTU và trạng thái mạng. MTU Ethernet thường 1500 byte nhưng không phải hằng do repo áp đặt; 65536 byte không có nghĩa một IP packet 65536 byte trên dây.

**Hỏi tiếp:** MSS còn phụ thuộc IP/TCP options và IPv6 không?

**Gợi ý:** MTU, độ dài tiêu đề IP, TCP và các tùy chọn chi phối lượng dữ liệu mỗi phân đoạn thực tế.

**Dẫn chứng:**
- [src/common/transfer.py:1](../../src/common/transfer.py#L1)

### Q010 · Mức 3 · Bandwidth-delay product giúp giải thích throughput ra sao?

BDP = bandwidth × RTT, biểu thị lượng dữ liệu cần in flight để lấp đường truyền. Socket windows/cwnd quá nhỏ so với BDP có thể giới hạn throughput; tăng chunk Python không tự tăng cwnd. Không có RTT/window trace thì chỉ xem đây là một giả thuyết.

**Hỏi tiếp:** Vì sao đọc 256 KiB không đồng nghĩa có 256 KiB in flight?

**Gợi ý:** Kích thước đọc tệp do ứng dụng đặt. Cửa sổ nhận và cửa sổ tắc nghẽn còn giới hạn lượng byte chưa xác nhận.

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`

### Q011 · Mức 2 · FIN, RST và TIME_WAIT liên quan demo thế nào?

FIN đóng có thứ tự; RST hủy kết nối và có thể làm bên kia không đọc được response cuối. Nếu đóng socket khi bộ đệm nhận còn byte chưa đọc, TCP gửi RST thay cho FIN (RFC 1122, mục 4.2.2.13); Linux và Windows đều làm vậy, không riêng Windows. Nhóm gặp lỗi này khi chạy trên Windows (PR #12) nên khi trả SERVER_BUSY, Server gọi shutdown(SHUT_WR) rồi đọc bỏ dữ liệu tối đa 1 giây trước khi đóng. TIME_WAIT là trạng thái TCP sau active close để xử lý segment muộn; không có nghĩa một worker vẫn đang truyền.

**Hỏi tiếp:** SO_REUSEADDR có thay thế việc đóng socket/worker đúng cách không?

**Gợi ý:** Không. Tùy chọn khi bind không thu hồi tài nguyên của worker và ổ cắm đang mở.

**Dẫn chứng:**
- [src/server/server.py:141](../../src/server/server.py#L141) — `FileServer._reject_busy_client`
- [src/server/server.py:199](../../src/server/server.py#L199) — `FileServer.close`

### Q012 · Mức 3 · Nếu thầy hỏi DNS, ARP và OSI nằm ở đâu trong demo?

Protocol JSON/file là tầng ứng dụng; TCP ở transport, IPv4 ở network, Ethernet/Wi-Fi ở link. Dùng IPv4 literal thường không cần DNS để đổi tên. ARP tìm MAC next hop trên IPv4 LAN; khác subnet thì next hop là gateway. Tùy host/interface mà đường đi thực tế khác nhau, cần ipconfig/route/pcap để chứng minh.

**Hỏi tiếp:** Server nối dây thì tại sao Wi-Fi của laptop vẫn là yếu tố giới hạn?

**Gợi ý:** Mọi dữ liệu đều qua liên kết vô tuyến trên laptop. Cả nhóm luồng cùng chia sẻ liên kết đó.

**Dẫn chứng:**
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`
- [src/server/server.py:59](../../src/server/server.py#L59) — `FileServer.start`

## Protocol và luồng byte

### Q013 · Mức 1 · Wire format chính xác của repo là gì?

Một JSON object UTF-8 gọn kết thúc LF; sau đó đúng file_size byte binary nếu command có payload; rồi mới đến header tiếp theo. Không có length-prefix 4 byte, không base64 file và không dùng newline trong file làm delimiter.

**Hỏi tiếp:** Nếu file chứa LF hoặc byte 00 FF thì có bị chia header không?

**Gợi ý:** Trong phần nội dung, bộ đọc chỉ đếm byte. LF chỉ là dấu phân cách ở trạng thái đọc tiêu đề.

**Dẫn chứng:**
- [src/common/protocol.py:73](../../src/common/protocol.py#L73) — `encode_header`
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`

### Q014 · Mức 2 · Nếu recv nhận nửa header thì sao?

receive_header thêm dữ liệu vào bytearray tới khi thấy LF, kiểm tra giới hạn rồi parse JSON object. Nếu socket đóng với buffer còn dở thì PeerDisconnected; nếu UTF-8/JSON sai thì INVALID_HEADER fatal. Chưa đủ header không được xử lý command.

**Hỏi tiếp:** Nếu peer không bao giờ gửi LF thì RAM có tăng vô hạn không?

**Gợi ý:** Bộ đọc có ngưỡng 65.536 byte tính cả LF. Khi không có tiến triển còn có timeout.

**Dẫn chứng:**
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`

### Q015 · Mức 2 · Nếu recv nhận header kèm payload thì có mất byte không?

Không nếu dùng cùng Connection. receive_header chỉ lấy tới LF và giữ phần sau trong buffer. receive_chunk lấy buffer trước socket. Dùng sock.recv trực tiếp cho payload sau khi Connection đã đọc dư có thể làm mất dấu các byte đó và treo.

**Hỏi tiếp:** Hai header LIST và QUIT gộp trong một TCP write thì sao?

**Gợi ý:** Xử lý LIST trước, giữ phần sau LF để đọc tiếp QUIT.

**Dẫn chứng:**
- [src/common/protocol.py:57](../../src/common/protocol.py#L57) — `Connection.receive_chunk`
- [tests/test_server.py:110](../../tests/test_server.py#L110) — `ServerTests.test_multiple_requests_in_one_tcp_write`

### Q016 · Mức 2 · Giới hạn header có bao gồm LF không?

Có: MAX_HEADER_BYTES=65536 bao gồm LF. receive_header và encode_header đều kiểm tra. Một JSON array cũng bị từ chối vì protocol yêu cầu object; file_size=True bị chặn ở Server dù bool là subclass int trong Python.

**Hỏi tiếp:** Tại sao dùng type(value) is int thay vì chỉ isinstance(value,int)?

**Gợi ý:** Python chấp nhận bool như lớp con của int. Kiểm đúng kiểu loại được độ dài True hoặc False.

**Dẫn chứng:**
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q017 · Mức 1 · Diễn giải toàn bộ một UPLOAD thành công.

Client mở/hash nguồn trước timer, gửi UPLOAD(filename,size,sha256); Server validate, lấy lock và mở staging, trả READY; Client gửi đúng size byte; Server nhận/ghi/hash, kiểm tra, replace đích rồi trả SUCCESS+sha256; Client kiểm tra hash trước khi Measurement được đánh SUCCESS và ghi CSV.

**Hỏi tiếp:** READY đã đủ để nói upload thành công chưa?

**Gợi ý:** READY cho phép gửi. Phải chờ xử lý nội dung và đối chiếu kết quả cuối.

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q018 · Mức 1 · Diễn giải toàn bộ một DOWNLOAD thành công.

Client gửi DOWNLOAD; Server lấy lock, mở file, trả OK+file_size; gửi đúng size byte và SUCCESS+sha256. Client ghi/hash vào .part, đợi SUCCESS, so hash rồi rename sang đích; lỗi trước publish thì xóa .part và giữ file cũ.

**Hỏi tiếp:** Server báo SUCCESS có chứng minh laptop đã rename thành công không?

**Gợi ý:** Server không nhìn thấy thao tác đổi tên trên ổ đĩa laptop. Cần kết quả của Client.

**Dẫn chứng:**
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`
- [src/server/server.py:348](../../src/server/server.py#L348) — `FileServer._download`

### Q019 · Mức 2 · File rỗng có được hỗ trợ không?

Production protocol hỗ trợ size=0; không có payload nhưng vẫn có READY/OK và completion, SHA-256 của chuỗi rỗng. Runner benchmark giới hạn fixture không rỗng vì ma trận là 1/10/50 MB. Giới hạn runner không có nghĩa protocol không truyền file rỗng.

**Hỏi tiếp:** Có được gọi receive_chunk(0) cho file rỗng không?

**Gợi ý:** Bỏ qua vòng lặp đọc khi số byte còn lại bằng 0, sau đó kiểm phản hồi và mã băm.

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/common/protocol.py:57](../../src/common/protocol.py#L57) — `Connection.receive_chunk`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q020 · Mức 2 · Khi chunk hai đầu khác nhau hoặc file không chia hết chunk thì sao?

Vẫn đúng vì mỗi bên giới hạn min(chunk, remaining) và giảm remaining theo byte thực nhận/gửi. Byte stream không cần hai vòng lặp trùng nhau. Client 16 KiB và Server 64 KiB vẫn truyền cùng nội dung; CSV ghi chunk Client, metadata ghi Server.

**Hỏi tiếp:** File 1.000.000 byte có bao nhiêu vòng đọc 64 KiB nếu luôn nhận đủ chunk?

**Gợi ý:** 16 lần nếu đọc đủ. Khối cuối chỉ có 16.960 byte.

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [tests/test_client_chunk_size.py:1](../../tests/test_client_chunk_size.py#L1)

### Q021 · Mức 3 · Có thể chèn JSON ERROR vào giữa payload download không?

Không: Client đang đếm file_size byte nên JSON sẽ bị hiểu là dữ liệu file và làm lệch framing. Server dùng sending_payload để không gửi error header giữa payload; lỗi thì đóng socket/log, Client nhận thiếu byte và fail/cleanup.

**Hỏi tiếp:** Nếu nguồn file bị truncate trong lúc download, điều gì xảy ra?

**Gợi ý:** Nếu mất phần chưa gửi, bên nhận không đủ dữ liệu và không được thay tệp đích.

**Dẫn chứng:**
- [src/server/server.py:236](../../src/server/server.py#L236) — `FileServer._send_error`
- [src/server/server.py:348](../../src/server/server.py#L348) — `FileServer._download`

### Q022 · Mức 3 · Sender gửi thừa file_size byte thì repo làm gì?

Receiver chỉ tiêu thụ đúng file_size. Byte thừa còn trong stream có thể bị parser coi là đầu header tiếp theo và gây lỗi. Không thể lấy TCP làm ranh giới file tự động; phía gửi phải tuân size. Helper send_file_data có kiểm tra nguồn lớn/nhỏ hơn declared size; production Client có loop riêng, không được gán mọi kiểm tra helper cho production.

**Hỏi tiếp:** Nếu byte thừa tình cờ là một JSON command hợp lệ thì sao?

**Gợi ý:** Sau đúng độ dài khai báo, parser có thể hiểu các byte đó như lệnh tiếp theo.

**Dẫn chứng:**
- [src/common/transfer.py:66](../../src/common/transfer.py#L66) — `send_file_data`
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`

### Q023 · Mức 2 · LIST có phân trang không? File tạm có lộ qua LIST không?

Chưa phân trang. FileStorage.list_files chỉ liệt kê regular file hợp lệ và sắp tên, loại staging/symlink. Nếu JSON LIST vượt header limit, Server có thể trả HEADER_TOO_LARGE rồi đóng session; đây là giới hạn cần nêu.

**Hỏi tiếp:** Nâng cấp LIST nhiều file mà giữ tương thích cần thiết kế gì?

**Gợi ý:** Bổ sung phân trang có phiên bản và giới hạn theo byte, duy trì hành vi LIST cũ cho khách cũ.

**Dẫn chứng:**
- [src/server/storage.py:294](../../src/server/storage.py#L294) — `FileStorage.list_files`
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`

### Q024 · Mức 3 · Client và Server có version handshake hoặc xác thực phiên bản từ xa không?

Chưa. verify_commits so HEAD Client với metadata Server do người vận hành thu độc lập, đòi full 40-char SHA khớp. Metadata có thể cũ; cần thu lại từ đúng checkout đang chạy. Không gọi đây là attestation của tiến trình từ xa.

**Hỏi tiếp:** Nếu metadata SHA đúng nhưng Server đã được restart bằng checkout khác thì sao?

**Gợi ý:** Cần xác nhận lại phiên bản tiến trình đang chạy. Ảnh chụp metadata cũ không đủ.

**Dẫn chứng:**
- [scripts/run_benchmark.py:95](../../scripts/run_benchmark.py#L95) — `verify_commits`
- [scripts/collect_environment.py:12](../../scripts/collect_environment.py#L12) — `main`

## Concurrency và storage

### Q025 · Mức 1 · Server dùng mô hình đồng thời gì?

Bounded thread-per-connection: accept loop nhận socket, tạo một worker cho session, các command trong một session tuần tự. Mặc định tối đa 10 active clients. Nhiều worker dùng chung một FileStorage, không phải mỗi request tạo một Server.

**Hỏi tiếp:** Một Client idle có cản Client khác không?

**Gợi ý:** Một phiên rảnh chiếm một suất đến khi đóng hoặc hết hạn. Các suất còn trống vẫn phục vụ được.

**Dẫn chứng:**
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`
- [src/server/server.py:187](../../src/server/server.py#L187) — `FileServer._client_worker`

### Q026 · Mức 2 · GIL có khiến nhiều thread vô ích không?

Không. Với CPython chuẩn, GIL hạn chế thực thi bytecode CPU-bound song song, nhưng chờ socket/file I/O có thể nhả GIL để worker khác chạy. hashlib cũng nhả GIL khi cập nhật khối dữ liệu lớn hơn 2047 byte (tài liệu Python), nên việc băm từng chunk của nhiều worker có thể chạy song song. Vòng lặp Python và xử lý header JSON vẫn chạy lần lượt dưới GIL. Concurrency I/O có ích nhưng không được từ đó khẳng định CPU scaling tuyến tính.

**Hỏi tiếp:** Bằng chứng READY gate chứng minh CPU chạy song song hay điều gì?

**Gợi ý:** Các giao dịch đều tới READY và có khoảng hoạt động chung. Muốn đo CPU cần số liệu lập lịch.

**Dẫn chứng:**
- [src/server/server.py:187](../../src/server/server.py#L187) — `FileServer._client_worker`
- [scripts/run_concurrent.py:106](../../scripts/run_concurrent.py#L106) — `ReadyGate.evidence`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q027 · Mức 2 · max_clients khác listen backlog thế nào?

max_clients giới hạn active application sessions trong dictionary Server; listen backlog là hàng đợi kết nối của OS, không phải số worker cho phép. Repo listen(max(16,2*max_clients)); vượt active limit thì gửi SERVER_BUSY và đóng kết nối.

**Hỏi tiếp:** Tại sao connect vẫn có thể thành công khi ứng dụng đã đủ 10 Client?

**Gợi ý:** Hàng đợi TCP và số phiên được chương trình chấp nhận là hai giới hạn khác nhau.

**Dẫn chứng:**
- [src/server/server.py:59](../../src/server/server.py#L59) — `FileServer.start`
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`

### Q028 · Mức 2 · SERVER_BUSY và FILE_BUSY khác nhau thế nào?

SERVER_BUSY là quá số session, fatal vì Server đóng socket; Client cần connect lại. FILE_BUSY là xung đột cùng filename, recoverable và trả trước READY/OK, không gửi payload; có thể dùng session đó cho LIST hoặc retry sau khi lock được nhả.

**Hỏi tiếp:** Hai download cùng tên có cùng đọc được không?

**Gợi ý:** Nếu hai thao tác chồng lấn, khóa theo tên có thể khiến yêu cầu sau nhận FILE_BUSY.

**Dẫn chứng:**
- [src/client/client.py:90](../../src/client/client.py#L90) — `ServerError`
- [src/server/storage.py:308](../../src/server/storage.py#L308) — `FileStorage.locked`

### Q029 · Mức 2 · Global lock có bị giữ suốt lúc truyền không?

Không ở đường quản lý chung: Server lock bảo vệ dictionary active clients/workers; FileLockManager._guard bảo vệ thao tác dict _held. Quyền độc quyền filename được giữ bằng token trong lúc I/O, nhưng guard không bị giữ toàn bộ transfer; file khác tên không bị tuần tự hóa bởi guard đó.

**Hỏi tiếp:** Nếu dùng một global lock quanh mọi upload thì benchmark 10 Client sẽ ra sao?

**Gợi ý:** Các tệp khác tên cũng phải đợi nhau. Cổng đồng bộ READY có thể không hoàn thành.

**Dẫn chứng:**
- [src/server/storage.py:86](../../src/server/storage.py#L86) — `FileLockManager.try_acquire`
- [src/server/storage.py:308](../../src/server/storage.py#L308) — `FileStorage.locked`
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`

### Q030 · Mức 3 · Vì sao lock cần owner và token riêng?

Owner=connection_id giúp release_all khi session mất kết nối. Token phân biệt từng lần acquire; một finally muộn của owner cũ không được nhả nhầm lock mới đã được cấp sau cleanup. Đây là chống stale release, không phải quyền truy cập của người dùng.

**Hỏi tiếp:** UUID token có thay thế mutex bảo vệ _held không?

**Gợi ý:** Token nhận diện chủ sở hữu. Mutex bảo vệ cập nhật cấu trúc khóa khỏi thao tác xen ngang.

**Dẫn chứng:**
- [src/server/storage.py:95](../../src/server/storage.py#L95) — `FileLockManager.release`
- [src/server/storage.py:104](../../src/server/storage.py#L104) — `FileLockManager.release_all`

### Q031 · Mức 2 · Ai nhả lock và xóa .part khi upload bị cắt?

Context manager locked có finally nhả token; Server._upload có finally unlink staging; _handle_client cuối cùng release_all(connection_id). Nếu tiến trình chết cứng thì finally không chắc chạy; FileStorage có cleanup staging lúc khởi tạo. Không dùng chung staging cho nhiều Server đang chạy.

**Hỏi tiếp:** Client mất điện và Server bị kill có cùng cơ chế cleanup không?

**Gợi ý:** Khi Client mất điện, Server đang sống còn có thể xử lý timeout. Dừng cứng Server có thể bỏ qua finally.

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`
- [src/server/storage.py:348](../../src/server/storage.py#L348) — `FileStorage.cleanup_staging`

### Q032 · Mức 2 · os.replace đảm bảo điều gì? Có bảo đảm mất điện không?

Trong điều kiện filesystem/OS phù hợp và staging cùng filesystem, replace publish tên đích nguyên tử; không cho người đọc thấy file đang ghi dở qua đường ứng dụng. Nó không đồng nghĩa dữ liệu đã bền vững sau mất điện. Production Server flush/close nhưng không fsync đường upload này; một UploadSession khác có fsync song không phải đường Server đang dùng.

**Hỏi tiếp:** Tại sao cùng repo có fsync mà báo cáo vẫn nói không có durable-storage guarantee?

**Gợi ý:** Phải xét đường thực thi thực tế và cả việc lưu thay đổi thư mục khi mất điện.

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/server/storage.py:275](../../src/server/storage.py#L275) — `FileStorage.commit_upload`
- [src/server/storage.py:154](../../src/server/storage.py#L154) — `UploadSession.commit`

### Q033 · Mức 2 · Filename được bảo vệ như thế nào?

Server chỉ chấp nhận một tên portable, chặn separator, dấu điều khiển, tên Windows reserved, tên dot/staging, symlink và target không phải regular file. Giới hạn 255 byte UTF-8. Đây là validation giảm path traversal, không phải sandbox hoàn hảo chống tiến trình ngoài thay file đồng thời.

**Hỏi tiếp:** Vì sao phải đếm byte UTF-8 thay vì chỉ số ký tự?

**Gợi ý:** Một ký tự có thể chiếm nhiều byte. Giới hạn bộ đọc áp dụng cho dữ liệu đã mã hóa.

**Dẫn chứng:**
- [src/server/storage.py:255](../../src/server/storage.py#L255) — `FileStorage.path_for`

### Q034 · Mức 3 · Một user ngoài chương trình sửa trực tiếp storage có bị file lock chặn không?

Không. Lock manager là in-process, áp dụng cho các đường gọi FileStorage của Server này; không phải OS advisory/mandatory lock cho mọi tiến trình. Thay đổi ngoài hệ thống có thể làm sai giả định consistency hoặc TOCTOU; quy trình đo cần storage riêng được kiểm soát.

**Hỏi tiếp:** Nếu chạy hai tiến trình Server dùng chung storage thì lock có được chia sẻ không?

**Gợi ý:** Hai tiến trình có hai vùng nhớ. Muốn đồng bộ phải có cơ chế liên tiến trình.

**Dẫn chứng:**
- [src/server/storage.py:73](../../src/server/storage.py#L73) — `FileLockManager`
- [src/server/storage.py:243](../../src/server/storage.py#L243) — `FileStorage.__init__`

### Q035 · Mức 3 · Server shutdown xử lý worker thế nào? daemon có đủ không?

close đặt stopping, đóng listener, shutdown/close active sockets để unblock I/O, rồi join các worker khác current thread với timeout. daemon không thay thế cleanup có chủ ý. Không tự hứa mọi external I/O hay worker đều kết thúc tức thì chỉ vì đã join có timeout.

**Hỏi tiếp:** Tại sao không join current thread?

**Gợi ý:** Một luồng không thể đợi chính nó kết thúc. Python báo RuntimeError.

**Dẫn chứng:**
- [src/server/server.py:199](../../src/server/server.py#L199) — `FileServer.close`

### Q036 · Mức 3 · Có giới hạn nào ở đường reject SERVER_BUSY cần thừa nhận?

Reject có drain bounded tối đa khoảng 1 giây để giảm RST Windows, và được gọi trực tiếp từ accept dispatch. Dưới nhiều kết nối bị từ chối, accept loop có thể tốn thời gian tại đó. Nếu worker.start lỗi, code cleanup rồi raise; có thể thoát serve loop. Đây là khả năng đọc từ code, không phải lỗi đã tái hiện hay metric hiệu năng đã đo.

**Hỏi tiếp:** Muốn tăng chịu tải vượt 10 Client sẽ ưu tiên thay đổi và đo gì?

**Gợi ý:** Đo độ trễ, lỗi và tài nguyên trước khi tăng số phiên từng bước. Kiểm cả lúc quá tải.

**Dẫn chứng:**
- [src/server/server.py:141](../../src/server/server.py#L141) — `FileServer._reject_busy_client`
- [src/server/server.py:103](../../src/server/server.py#L103) — `FileServer._accept_client`

## Integrity và xử lý lỗi

### Q037 · Mức 1 · TCP checksum khác SHA-256 thế nào?

TCP checksum bảo vệ transport theo cơ chế checksum 16-bit và không phải cryptographic file digest. SHA-256 kiểm tra nội dung file ở tầng ứng dụng giữa nguồn và đích sau đường xử lý. Đủ byte không đồng nghĩa đúng nội dung; hash cũng không tự đem lại xác thực.

**Hỏi tiếp:** Hai file cùng size nhưng khác một byte có qua kiểm tra size không?

**Gợi ý:** Vẫn qua kiểm tra kích thước. Dùng mã băm để phát hiện thay đổi nội dung.

**Dẫn chứng:**
- [src/client/client.py:131](../../src/client/client.py#L131) — `verify_checksum`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q038 · Mức 2 · SHA-256 có mã hóa file và ngăn MITM không?

Không. SHA-256 là hàm băm, 256 bit biểu diễn 64 hex ký tự, không mã hóa hay chứng minh danh tính. Kẻ tấn công kiểm soát payload và checksum có thể thay cả hai. Cần TLS và xác thực/authorization theo threat model nếu triển khai ngoài mạng tin cậy.

**Hỏi tiếp:** Hash giống nhau có phải chứng minh toán học tuyệt đối hai file giống nhau không?

**Gợi ý:** Mã băm hữu hạn cho bằng chứng thực hành, không phải bảo đảm toán học tuyệt đối.

**Dẫn chứng:**
- [src/common/transfer.py:41](../../src/common/transfer.py#L41) — `compare_checksums`
- [src/client/client.py:131](../../src/client/client.py#L131) — `verify_checksum`

### Q039 · Mức 2 · Server có bắt buộc checksum upload cho mọi Client không?

Client production hiện luôn gửi SHA. Server vẫn nhận request thiếu sha256 để tương thích legacy; khi thiếu chỉ tính hash nhận được và không có expected source hash để đối chiếu. Không tuyên bố mọi legacy upload đã được end-to-end verified.

**Hỏi tiếp:** Nếu header có sha256 sai định dạng thì trả lỗi ở trước hay sau READY?

**Gợi ý:** Nếu trường có mặt nhưng sai định dạng, Server từ chối trước khi gửi READY.

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [tests/test_integrity.py:1](../../tests/test_integrity.py#L1)

### Q040 · Mức 2 · Upload gửi hết byte rồi mất SUCCESS thì có chắc thất bại ở Server không?

Không biết. Server có thể đã commit rồi response bị mất. Client phải ghi FAILED/unverified vì không đủ bằng chứng, không khẳng định Server chưa lưu. Protocol chưa có operation idempotency/query-status đảm bảo exactly-once; reconnect/LIST/kiểm tra hoặc retry là quyết định riêng.

**Hỏi tiếp:** Retry upload cùng tên có gây ghi đè một file đã commit không?

**Gợi ý:** Có. Bản trước có thể đã được công bố nhưng mất phản hồi. Cần xác minh trạng thái trước khi thử lại.

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`

### Q041 · Mức 2 · Download lỗi có làm hỏng file cũ không?

Client viết vào filename.part, chỉ replace đích sau đủ byte, SUCCESS và valid matching hash. Lỗi trước publish sẽ cố xóa part và giữ đích cũ. Không hứa cleanup luôn thành công khi OS từ chối xóa; exception cleanup không được che mất lỗi chính.

**Hỏi tiếp:** Hai FileClient dùng chung download_dir và filename có an toàn không?

**Gợi ý:** Có nguy cơ tranh tệp đích. Mỗi tác vụ nên dùng thư mục hoặc tên riêng.

**Dẫn chứng:**
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`

### Q042 · Mức 2 · Client tự reconnect và retry vô hạn không?

Không. Fatal error/drop cần connect lại; FILE_BUSY là recoverable nhưng caller quyết định retry. Runner không tự biến một transfer lỗi thành success bằng retry ẩn. Nếu bổ sung retry phải định nghĩa attempted count, backoff, timeout và idempotency.

**Hỏi tiếp:** Vì sao auto retry có thể làm sai benchmark?

**Gợi ý:** Nếu chỉ ghi lần cuối, các lần lỗi và chi phí thử lại sẽ biến mất khỏi kết quả.

**Dẫn chứng:**
- [src/client/client.py:535](../../src/client/client.py#L535) — `run_safely`
- [src/client/client.py:90](../../src/client/client.py#L90) — `ServerError`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q043 · Mức 2 · Timeout 30 giây có phải tổng thời gian truyền tối đa không?

Không. Timeout áp cho từng lời gọi socket, không phải cả tệp. Mỗi recv chờ tối đa bằng ngưỡng để có dữ liệu mới; mỗi sendall một chunk phải gửi xong trong ngưỡng (từ Python 3.5, timeout của sendall tính trên tổng thời gian cả lời gọi). Tệp truyền lâu hơn ngưỡng vẫn xong nếu từng thao tác kịp. Server dùng client_timeout 30 giây, Client dòng lệnh dùng SOCKET_TIMEOUT 30 giây, runner benchmark mặc định 60 giây. label_error ghi đúng ngưỡng của Client vào thông báo lỗi.

**Hỏi tiếp:** Mạng rất chậm nhưng luôn gửi được dữ liệu có thể vượt 30 giây không?

**Gợi ý:** Có thể. Timeout từng thao tác không đặt hạn chót chung cho toàn bộ tệp.

**Dẫn chứng:**
- [src/client/client.py:144](../../src/client/client.py#L144) — `label_error`
- [src/server/server.py:187](../../src/server/server.py#L187) — `FileServer._client_worker`
- [tests/test_client_timeout_label.py:1](../../tests/test_client_timeout_label.py#L1)
- [src/client/client.py:32](../../src/client/client.py#L32) — `SOCKET_TIMEOUT`
- [src/server/config.py:19](../../src/server/config.py#L19) — `ServerConfig.client_timeout`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q044 · Mức 3 · Một FileClient có thể chia sẻ cho nhiều worker không?

Không dùng đồng thời. exclusive dùng lock acquire nonblocking để phát hiện một instance bị hai thread thao tác cùng lúc. Runner cấp instance/socket/download folder riêng. Có thể chuyển instance giữa thread nếu không overlap, nhưng không multiplex request trên cùng stream.

**Hỏi tiếp:** Nếu hai thread cùng receive_header trên một socket thì lỗi gì có thể xảy ra?

**Gợi ý:** Hai luồng có thể lấy nhầm dữ liệu của nhau hoặc làm sai trạng thái bộ đọc.

**Dẫn chứng:**
- [src/client/client.py:183](../../src/client/client.py#L183) — `FileClient.exclusive`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q045 · Mức 2 · checksum_match rỗng có nghĩa false không?

Không. true là xác minh khớp; false là xác định mismatch; trống là chưa có đủ bằng chứng/giá trị hợp lệ. status FAILED có nhiều nguyên nhân khác nhau. Không đổi unknown thành mismatch hay tính throughput hợp lệ khi chưa verified.

**Hỏi tiếp:** Một response thiếu checksum có nhất thiết chứng minh payload sai không?

**Gợi ý:** Thiếu mã băm làm mất bằng chứng kiểm tra, chưa xác định được dữ liệu thực sự sai.

**Dẫn chứng:**
- [src/client/client.py:196](../../src/client/client.py#L196) — `FileClient.measured_transfer`
- [src/common/measurement.py:42](../../src/common/measurement.py#L42) — `Measurement.finish`

### Q046 · Mức 3 · Memory có tăng theo cả file 50 MB cho mỗi worker không?

Production transfer đọc/ghi/hash từng chunk nên working buffers chủ yếu theo số worker và chunk, cộng OS socket/page cache và runtime. Không phải lúc nào O(C×file_size). Nhưng recv_exact có thể giữ n byte nếu caller yêu cầu n lớn, và smoke_test giữ toàn payload trong RAM; không gán đặc tính helper/test cho mọi production path.

**Hỏi tiếp:** RSS đo trong integrity test có phải RAM riêng của Server không?

**Gợi ý:** Phép đo tính cả bộ nhớ cư trú của các thành phần khác trong cùng tiến trình kiểm thử.

**Dẫn chứng:**
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`
- [src/common/transfer.py:50](../../src/common/transfer.py#L50) — `recv_exact`
- [scripts/smoke_test.py:25](../../scripts/smoke_test.py#L25) — `main`
- [tests/test_sprint3_integrity.py:97](../../tests/test_sprint3_integrity.py#L97) — `Sampler`

## Đo lường và provenance

### Q047 · Mức 1 · Công thức throughput chính xác và đơn vị là gì?

Mbps = file_size_bytes×8/(transfer_time_s×1.000.000), chỉ tính trên SUCCESS hợp lệ. B là byte, t là giây. MB/s là byte/giây nên khác Mbps hệ số 8. Fixture MB thập phân khác MiB, chunk KiB nhị phân.

**Hỏi tiếp:** 10.000.000 byte trong 2 giây bằng bao nhiêu Mbps? Đây là bài tính, không phải kết quả benchmark.

**Gợi ý:** 40 Mbps. Trước hết đổi 10 triệu byte thành 80 triệu bit rồi chia hai giây.

**Dẫn chứng:**
- [src/common/measurement.py:8](../../src/common/measurement.py#L8) — `throughput_mbps`

### Q048 · Mức 1 · Timer bắt đầu và kết thúc ở đâu?

Client start ngay trước request, kết thúc sau completion, checksum và rename download; CSV/print sau đo. Upload mở/hash nguồn trước timer, connection/metadata/barrier ngoài timer. Trong khoảng đo vẫn có headers, Server wait tự nhiên, payload, file I/O và streaming hash.

**Hỏi tiếp:** Đây là tốc độ network thuần hay application completion throughput?

**Gợi ý:** Đo giao dịch ứng dụng gồm các bước xác nhận và xử lý nằm trong khoảng bấm giờ.

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`
- [src/common/measurement.py:17](../../src/common/measurement.py#L17) — `Measurement`

### Q049 · Mức 2 · Vì sao dùng perf_counter thay time.time?

perf_counter phù hợp đo khoảng thời gian, độ phân giải cao và tránh dùng wall clock có thể điều chỉnh. Timestamp UTC ISO8601 dùng cho ngày giờ/truy vết, còn duration là hiệu timer. Không so giá trị perf_counter tuyệt đối giữa hai máy.

**Hỏi tiếp:** Có lấy timestamp Server trừ timestamp Client để đo transfer time chính xác được không?

**Gợi ý:** Dùng hai mốc đồng hồ đơn điệu trên cùng máy để tránh sai lệch đồng hồ hai đầu.

**Dẫn chứng:**
- [src/common/measurement.py:38](../../src/common/measurement.py#L38) — `Measurement.start`
- [src/common/measurement.py:42](../../src/common/measurement.py#L42) — `Measurement.finish`

### Q050 · Mức 3 · S2 READY gate chứng minh đồng thời bằng cách nào?

Worker nhận READY cho first upload rồi cùng chờ barrier trước gửi payload. Gate chỉ qua nếu Server đã dispatch tất cả; evidence kiểm tra mọi READY trước release đầu và các cửa sổ READY/payload-release tới completion có giao chung dương. Server tuần tự có thể nhiều socket queued nhưng không qua gate được.

**Hỏi tiếp:** Điều này có chứng minh các packet cùng có mặt trên dây hoặc CPU song song không?

**Gợi ý:** Không suy ra lịch chạy CPU hay thời điểm gói tin đi trên mạng từ khoảng giao của các lượt.

**Dẫn chứng:**
- [scripts/run_concurrent.py:106](../../scripts/run_concurrent.py#L106) — `ReadyGate.evidence`
- [scripts/run_concurrent.py:138](../../scripts/run_concurrent.py#L138) — `WorkerClient.read_response`

### Q051 · Mức 3 · Vì sao S2 CSV không dùng trực tiếp so sánh hiệu năng S3?

First upload S2 timer bắt đầu trước request và bao gồm chờ READY gate nhân tạo. S3 đồng bộ trước request, không hook READY gate nên không cộng thời gian đó. Giữ S2 cho concurrency evidence, S3 cho benchmark timing; không trừ một số gate ước lượng để sửa raw lịch sử.

**Hỏi tiếp:** Nếu chỉ nhìn nhiều CONNECTED socket rồi kết luận concurrency thì thiếu gì?

**Gợi ý:** Cần biết các giao dịch đã cùng tiến tới bước sẵn sàng và cùng hoạt động trong một khoảng.

**Dẫn chứng:**
- [scripts/run_concurrent.py:138](../../scripts/run_concurrent.py#L138) — `WorkerClient.read_response`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q052 · Mức 2 · Các mã nhận diện trong dữ liệu đo có vai trò gì?

experiment_id, session_id, environment_id và run_id là UUID của thí nghiệm, phiên, môi trường và lượt. scenario_id là chuỗi cấu hình như c5-b262144-test_50MB.bin. repetition_index là số thứ tự. client_id chỉ worker trong phiên.

**Hỏi tiếp:** Muốn đi từ một điểm trên chart về một file raw cần thêm mapping nào?

**Gợi ý:** Tra cấu hình, chiều, phiên, mã lượt, môi trường và phiên bản tạo dữ liệu.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [src/common/measurement.py:18](../../src/common/measurement.py#L18) — `Measurement.__init__`

### Q053 · Mức 2 · Nhiều worker ghi CSV có race không?

Mỗi Client ghi CSV riêng, parent hợp nhất raw sau khi futures xong, ghi file mới exclusive. csv_logger bản thân chỉ dành single writer; không tự thread/process safe cho một shared file. Không được đổi thành mọi worker append cùng file mà bỏ đồng bộ.

**Hỏi tiếp:** CSV có đúng header mà sai num_clients/size thì tại sao vẫn phải FAIL?

**Gợi ý:** Bản ghi sai thông số sẽ vào nhầm nhóm dù tên cột hợp lệ.

**Dẫn chứng:**
- [src/common/csv_logger.py:15](../../src/common/csv_logger.py#L15) — `append_result`
- [scripts/run_benchmark.py:34](../../scripts/run_benchmark.py#L34) — `write_csv`
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`

### Q054 · Mức 2 · Vì sao giữ FAILED mà không điền throughput bằng 0?

FAILED chưa có verified completion và có thể không biết partial bytes, nên một Mbps thành công không xác định. Throughput để trống; source_size là kế hoạch chứ không phải transferred_bytes. Tính mean trên success hợp lệ nhưng báo failures/error rate/completeness cạnh nó.

**Hỏi tiếp:** Bỏ hết failed rows rồi công bố mean cao gây bias gì?

**Gợi ý:** Chỉ nhìn các lượt thành công có thể làm phương án thường gặp lỗi trông tốt hơn thực tế.

**Dẫn chứng:**
- [src/common/measurement.py:42](../../src/common/measurement.py#L42) — `Measurement.finish`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q055 · Mức 2 · Hai bug review quan trọng của runner đã sửa là gì?

Một là so full SHA Client với Server metadata và từ chối mismatch/missing trước worker. Hai là tách smoke/benchmark: smoke PASS chỉ là correctness và acceptance_status NOT_APPLICABLE; benchmark preflight đòi đủ contract. Regression chống false PASS bảo vệ cả hai.

**Hỏi tiếp:** SHA giống nhau nhưng source chưa commit có đủ cho official mode không?

**Gợi ý:** Chế độ nghiệm thu còn kiểm tra cây làm việc sạch trên cả hai máy.

**Dẫn chứng:**
- [scripts/run_benchmark.py:95](../../scripts/run_benchmark.py#L95) — `verify_commits`
- [scripts/run_benchmark.py:110](../../scripts/run_benchmark.py#L110) — `validate_acceptance_config`
- [tests/test_benchmark_runner.py:1](../../tests/test_benchmark_runner.py#L1)

### Q056 · Mức 2 · Tại sao working tree phải sạch và runtime để ngoài checkout?

Cùng commit chưa đủ nếu source khác do local edits. collect_host ghi dirty state; benchmark đòi false rõ ràng. Collector tính cả untracked files nên runtime sinh trong repo cũng có thể làm dirty; để output/fixture/metadata ngoài checkout, không sửa JSON dirty=false để vượt kiểm tra.

**Hỏi tiếp:** Nếu branch chỉ đổi README mà SHA khác có qua check cùng commit không?

**Gợi ý:** Không. Hai mã commit khác nhau vẫn bị từ chối kể cả khi thay đổi chỉ ở tài liệu.

**Dẫn chứng:**
- [src/common/environment.py:17](../../src/common/environment.py#L17) — `collect_host`
- [scripts/run_benchmark.py:110](../../scripts/run_benchmark.py#L110) — `validate_acceptance_config`

### Q057 · Mức 1 · Smoke PASS, benchmark PASS và test PASS khác nhau thế nào?

Test PASS xác nhận các assertions ở môi trường test. Smoke PASS xác nhận lượt thử cấu hình có thể rút gọn; không nghiệm thu. Benchmark PASS là dataset vượt preflight và transfer validations cho cấu hình chính thức, vẫn không tự đóng ticket hoặc thay review/Windows evidence. Linux loopback không trở thành LAN chỉ vì đổi network_type trong JSON.

**Hỏi tiếp:** Nếu --repeats 1 trên Wi-Fi thì có được công bố official n=5 không?

**Gợi ý:** Chỉ ghi nhận đúng một lần lặp. Không đủ điều kiện so sánh theo thiết kế B01.

**Dẫn chứng:**
- [scripts/run_benchmark.py:110](../../scripts/run_benchmark.py#L110) — `validate_acceptance_config`
- [scripts/run_benchmark.py:344](../../scripts/run_benchmark.py#L344) — `main`

### Q058 · Mức 3 · NaN/inf, size sai nhưng công thức Mbps nhất quán có qua được không?

Không: validate_row đối chiếu size fixture, cấu hình, identity, UUID/timestamp, checksum và finite duration/rate; size còn phải khớp biểu diễn byte nguyên. Nếu sửa size và Mbps cùng nhau vẫn phải bị chặn bởi source fixture. Summary đếm lỗi theo cấu hình planned, không nhóm nhầm vào giá trị bị hỏng.

**Hỏi tiếp:** Vì sao chỉ kiểm tra rate = size×8/time chưa đủ?

**Gợi ý:** Cùng sửa sai dung lượng và tốc độ vẫn có thể tạo đẳng thức đúng. Cần đối chiếu tệp dự kiến.

**Dẫn chứng:**
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [tests/test_benchmark_runner.py:1](../../tests/test_benchmark_runner.py#L1)

## Thống kê và diễn giải

### Q059 · Mức 1 · Có bao nhiêu cấu hình và lượt truyền theo contract?

3 số Client × 3 chunk × 3 file =27 cấu hình, 2 hướng=54 nhóm báo cáo. Với đúng 5 repeats có135 session repetitions. Số transfers dự kiến=5×(1+5+10)×3×3×2=1440, không phải 135 transfers. Đây là arithmetic thiết kế, không phải số đo đã quan sát.

**Hỏi tiếp:** Nhóm 10 Client, một chunk, một file, một direction có bao nhiêu transfer và bao nhiêu repetition?

**Gợi ý:** Một chiều có 5 phiên nhân 10 lượt, tổng 50 lượt.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q060 · Mức 3 · 10 Client ×5 repeats có phải 50 mẫu độc lập không?

Có 50 planned transfers mỗi direction/config, nhưng chỉ 5 repetition clusters. Worker cùng một repetition chia sẻ NIC, AP, Server, disk nên tương quan. Báo n_transfer và R riêng; nếu suy luận uncertainty thì dùng statistic per repetition hoặc phương pháp cluster-aware đã review.

**Hỏi tiếp:** Lấy std/sqrt(50) có thể làm CI quá hẹp thế nào?

**Gợi ý:** Dùng căn 50 thay căn 5 với cùng tử số sẽ thu nhỏ sai số chuẩn khoảng 3,16 lần. Cần tính lại ở cấp phiên.

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q061 · Mức 2 · Mean, median và sample std nói gì?

Mean nhạy outlier, median mô tả vị trí giữa; sample std đo độ phân tán quanh mean với mẫu số n−1. Std không phải error rate hoặc confidence interval. n=0 không có estimate, n=1 không có sample std; ghi NA/null thay vì tự gán 0.

**Hỏi tiếp:** Hai cấu hình cùng mean nhưng std khác nhau nên trình bày ra sao?

**Gợi ý:** Công bố số phiên, trung vị, độ lệch chuẩn và tỷ lệ lỗi cùng với trung bình.

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`

### Q062 · Mức 3 · Vì sao mean của Mbps không bằng tổng byte chia tổng time?

Mean(B_i/t_i) và sum(B_i)/sum(t_i) dùng trọng số khác nhau; với nhiều Client chạy đồng thời, sum t_i còn double-count thời gian chồng lấn. Cần chọn estimand rõ ràng: mean per-transfer rate hoặc goodput theo một common wall-clock window.

**Hỏi tiếp:** Khi mọi file cùng size, mean rates và total sequential goodput liên quan mean điều hòa thế nào?

**Gợi ý:** Khi truyền tuần tự các tệp bằng nhau và bỏ chi phí khác, tốc độ gộp là trung bình điều hòa các tốc độ.

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q063 · Mức 3 · Có lấy tổng Mbps từng Client làm aggregate được không?

Không cộng các tốc độ khi khoảng đo khác nhau. Runner ghi thời gian phiên. analyze_benchmark.py lấy 8 lần tổng byte đã xác minh hai chiều chia cho thời gian phiên tính bằng giây và một triệu. repetitions.csv lưu batch_goodput_mbps. aggregate.csv tổng hợp các tỷ số của 5 phiên.

**Hỏi tiếp:** Tại sao cộng cả upload+download rồi so với link speed một chiều dễ gây hiểu nhầm?

**Gợi ý:** Tổng hữu ích của hai hướng và tốc độ danh nghĩa một hướng có phạm vi khác nhau.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:38](../../report/sprint4/benchmark-results.md#L38)

### Q064 · Mức 2 · Makespan hiện đo khoảng nào?

Per-repetition: từ trước worker pool đến khi workers cleanup xong; gồm connect, hashing, barrier, transfer, quit. Không bằng transfer_time_s và không đo riêng từng hướng. Parent còn làm CSV/environment/summary sau pool. Total experiment wall clock cũng chụp trước final summary write.

**Hỏi tiếp:** Có lấy batch makespan để thay từng Client transfer timer trong công thức cũ không?

**Gợi ý:** Không. Thời gian phiên còn chứa công việc của các Client khác và cả phần chuẩn bị.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q065 · Mức 3 · Runner đo upload và download theo hai pha riêng không?

Không. Mỗi worker upload rồi download ngay; worker nhanh có thể download trong khi worker khác còn upload. Báo per-direction metrics trong mixed workload, không gọi throughput pha thuần. Raw không có monotonic start/end từng transfer để dựng chính xác active window theo hướng.

**Hỏi tiếp:** Muốn đo upload-only rồi download-only cần thiết kế lại thí nghiệm như thế nào?

**Gợi ý:** Chuẩn bị tệp trước, chạy từng chiều riêng và giữ cùng định nghĩa thời gian qua các lần lặp.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint3-benchmark-runbook.md:1](../../report/sprint3-benchmark-runbook.md#L1)

### Q066 · Mức 2 · Error rate cần tính thế nào khi thiếu raw rows?

Tỷ lệ failed+invalid trên recorded attempts phải đi kèm số planned/recorded/missing và missing rate. Missing không có row có thể biến mất khỏi denominator nếu chỉ đếm CSV. Skipped download là failed planned attempt theo runner, không nhất thiết là network download đã bắt đầu.

**Hỏi tiếp:** Một worker chết trước khi xuất kết quả thì có được mặc định coi các lượt của nó thành công không?

**Gợi ý:** Phải đánh dấu thiếu bằng chứng hoặc thất bại theo vị trí phát hiện. Không suy diễn thành công.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q067 · Mức 3 · 5 repeats có đủ để khẳng định chunk A tốt hơn B không?

Không tự bảo đảm. Cần xem effect size, dispersion, error/completeness, cách chọn batch và đơn vị độc lập; Wi-Fi/caches/order là confounders. Không thấy khác biệt không chứng minh bằng nhau; thấy mean khác không tự chứng minh có ý nghĩa thống kê hay nhân quả.

**Hỏi tiếp:** Nếu yêu cầu CI/t-test, cần kiểm tra giả định và clustering nào trước?

**Gợi ý:** Kiểm tra độc lập cấp phiên, dạng phân phối, ghép cặp và hiệu ứng cùng chia sẻ đường truyền.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q068 · Mức 2 · Wi-Fi, cache và disk I/O có thể làm sai diễn giải ra sao?

Wi-Fi chia sẻ airtime và đổi PHY rate; prehash/upload vừa ghi làm ấm page cache cho download; thứ tự cố định có drift/thermal/background effects; disk/hash CPU cùng nằm trong completion path. Không có trace/counters không xác định bottleneck chỉ từ một rate.

**Hỏi tiếp:** Tăng chunk mà rate không tăng có thể giải thích theo những giả thuyết nào?

**Gợi ý:** Giới hạn có thể nằm ở mạng, CPU, đĩa hoặc bộ đệm phía còn lại. Cần đo từng yếu tố.

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q069 · Mức 2 · Sáu biểu đồ B01 lấy dữ liệu từ đâu?

Ba hình đầu lấy trung bình theo phiên từ repetitions.csv. Thông lượng tổng và thời gian hoàn thành dùng aggregate.csv. Tỷ lệ lỗi dùng statistics.csv. Truy ngược về raw.csv cấp B01 qua cấu hình, phiên và run_id. Nêu đơn vị, số lần lặp và ý nghĩa thanh sai số.

**Hỏi tiếp:** Nếu chart có std bars, tại sao không gọi nó là 95% CI?

**Gợi ý:** SD mô tả mức phân tán. Khoảng tin cậy cần mô hình lấy mẫu và sai số chuẩn.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:42](../../report/sprint4/benchmark-results.md#L42)

### Q070 · Mức 3 · B01 cho phép kết luận gì về hiệu năng LAN?

B01 có 27 cấu hình, 135 phiên, 1.440 lượt thành công và 54 nhóm khớp summary.json. Với 50 MB và 256 KiB, 5 và 10 kết nối đạt trung bình 266,886 và 262,615 Mbps cả phiên. Chưa xác định tài nguyên gây giới hạn. Nếu thiếu dữ liệu LAN thì chỉ mô tả phép thử đã chạy.

**Hỏi tiếp:** Thầy yêu cầu chọn best chunk ngay thì nên trả lời dựa bằng chứng thế nào?

**Gợi ý:** Ở một kết nối và 50 MB, 256 KiB cho trung bình tải lên cao nhất trong ba mức. Không ngoại suy sang mọi tải.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:103](../../report/sprint4/benchmark-results.md#L103)

## Demo, bằng chứng và phản biện

### Q071 · Mức 1 · Một kịch bản demo ngắn có kiểm chứng nên đi qua bước nào?

Ghi revision và Python/OS; Server LISTENING; connect/LIST; upload file mới; download; verify SHA-256 nguồn/đích; chỉ raw CSV và metadata. Sau đó demo lỗi recoverable như FILE_NOT_FOUND/FILE_BUSY, cuối cùng nói giới hạn và điều kiện chưa đo. Không mở một benchmark 14GB đột xuất khi bảo vệ.

**Hỏi tiếp:** Nếu không có máy thứ hai hôm bảo vệ, nhãn evidence phải thay thế nào?

**Gợi ý:** Ghi rõ thử tại chỗ bằng loopback. Trình bày riêng số LAN đã lưu kèm mã thí nghiệm.

**Dẫn chứng:**
- [report/sprint3-benchmark-runbook.md:1](../../report/sprint3-benchmark-runbook.md#L1)
- [scripts/smoke_test.py:25](../../scripts/smoke_test.py#L25) — `main`

### Q072 · Mức 2 · Nhìn vào CSV cần kiểm tra gì trước khi đọc cột Mbps?

Mode/scope và metadata, commit/dirty, đúng fixture bytes/chunk/client/direction, UUID/repetition/completeness, SUCCESS+checksum và validation_error. Rate chỉ đáng đọc khi phép đo hợp lệ; nhanh nhưng sai checksum không được xem thành công.

**Hỏi tiếp:** Raw cũ không có run_mode thì có được sửa tay thành benchmark không?

**Gợi ý:** Giữ nguyên dữ liệu lịch sử, thu đợt mới nếu thiếu bằng chứng để nghiệm thu.

**Dẫn chứng:**
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`
- [results/sprint3/samples/README.md:1](../../results/sprint3/samples/README.md#L1)

### Q073 · Mức 2 · Phần đóng góp của Nguyệt nên trình bày thế nào?

Phạm vi gồm đo từng lượt, CSV, bộ chạy đồng thời, kiểm cấu hình hai máy, phân tích B01 và trình bày sáu biểu đồ. Phân biệt công việc xây công cụ và phân tích dữ liệu bàn giao với việc trực tiếp chạy LAN, triển khai Server và Storage.

**Hỏi tiếp:** Hãy mở một regression test do phần runner yêu cầu và giải thích trước/sau bug.

**Gợi ý:** Ví dụ test_barrier_wait_excluded_from_transfer_time tạo thời gian chờ chuẩn bị và kiểm tra đồng hồ từng lượt loại phần đó.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:131](../../report/sprint4/benchmark-results.md#L131)

### Q074 · Mức 3 · Nếu thầy sửa raw num_clients hoặc throughput thành NaN thì sao?

Khi chạy, validate_row kiểm cấu hình và tốc độ. Khi đọc CSV đã lưu, analyze_benchmark.py đối chiếu cấu hình với kế hoạch và từ chối giá trị không hữu hạn. Giữ bản lỗi để kiểm tra, không sửa số bằng tay.

**Hỏi tiếp:** Nếu thầy thay size và throughput cùng lúc để công thức vẫn đúng thì kiểm tra nào bắt được?

**Gợi ý:** Đối chiếu kích thước kế hoạch với file_size_bytes và số byte được xác minh.

**Dẫn chứng:**
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`
- [tests/test_benchmark_runner.py:1](../../tests/test_benchmark_runner.py#L1)

### Q075 · Mức 2 · Nếu kết nối refused hoặc timeout trong demo thì chẩn đoán gì?

Refused thường không có listener hoặc bị reject; timeout có thể là routing/firewall/peer stall. Kiểm tra đúng host/port, LISTENING, cùng LAN/VLAN, firewall, Test-NetConnection và slot còn trống. Không đổi checksum/status hoặc tăng timeout vô hạn để che lỗi.

**Hỏi tiếp:** Có thể phân biệt chắc chắn firewall drop và host down chỉ bằng một timeout không?

**Gợi ý:** Một timeout có nhiều nguyên nhân. Kiểm tra cổng đang lắng nghe, cấu hình và log hai phía.

**Dẫn chứng:**
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`
- [report/client-guide.md:1](../../report/client-guide.md#L1)

### Q076 · Mức 3 · Nếu hỏi “10 Client là 10 máy thật phải không?” thì trả lời gì?

Không. Runner tạo 10 FileClient/socket trên một laptop, đủ kiểm tra Server phục vụ session đồng thời và contention trên cùng NIC. Không mô phỏng 10 host độc lập có RSSI/AP/load riêng. Benchmark chỉ suy rộng trong topology đã đo.

**Hỏi tiếp:** Muốn nghiên cứu công bằng giữa nhiều laptop Wi-Fi cần bổ sung gì?

**Gợi ý:** Dùng nhiều thiết bị, ghi vị trí và tín hiệu, lặp ở nhiều thời điểm rồi so tốc độ trong cùng cửa sổ.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q077 · Mức 3 · Nếu thầy yêu cầu bảo đảm exactly-once, resume hoặc TLS ngay trong giải thích?

Nêu hiện chưa có. Exactly-once cần operation id, durable dedup/status và định nghĩa retry; resume cần offset/version/hash từng vùng; TLS cần certificates/verification và threat model. Đây là hướng mở rộng có trade-off, không được gọi là tính năng đã triển khai.

**Hỏi tiếp:** Có dùng QUIT thành công làm bằng chứng tất cả file đã durable được không?

**Gợi ý:** QUIT xác nhận kết thúc phiên. Độ bền sau mất điện cần phép kiểm riêng.

**Dẫn chứng:**
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`
- [src/client/client.py:469](../../src/client/client.py#L469) — `FileClient._quit`

### Q078 · Mức 2 · Làm thế nào chứng minh đã hiểu thay vì chỉ đọc thuộc?

Tự vẽ luồng header/payload, chỉ đúng hàm start/end/lock/finally, dự đoán kết quả khi ngắt mạng/mismatch và chạy test tương ứng; tự tính units/counts rồi giải thích một raw row qua UUID. Khi không có evidence, nêu giới hạn và phép đo cần làm tiếp.

**Hỏi tiếp:** Không nhìn tài liệu: tại sao không chèn ERROR giữa payload, tại sao không cộng Mbps, tại sao cùng SHA chưa là attestation?

**Gợi ý:** ERROR có thể bị đọc vào nội dung. Các tốc độ có mẫu số thời gian khác nhau. Mã khai báo không xác thực tiến trình.

**Dẫn chứng:**
- [src/common/protocol.py:23](../../src/common/protocol.py#L23) — `Connection`
- [scripts/run_benchmark.py:1](../../scripts/run_benchmark.py#L1)
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

## Câu hỏi nâng cao và tình huống

### Q079 · Mức 3 · TCP slow start, RTT và file nhỏ có thể ảnh hưởng benchmark ra sao?

File nhỏ có thể bị chi phối bởi request/response, scheduling và giai đoạn tăng congestion window; file lớn dễ amortize fixed overhead hơn. Không có pcap/RTT/cwnd evidence thì không khẳng định slow start là nguyên nhân duy nhất. Kết nối mới ở mỗi repetition cũng là một phần thiết kế.

**Hỏi tiếp:** Nếu tái dùng một connection cho mọi repetition thì estimand có thay đổi không?

**Gợi ý:** Có. Kết nối cũ giữ trạng thái và phân bổ chi phí thiết lập cho nhiều lần chạy.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q080 · Mức 3 · Nagle/delayed ACK có được tắt trong repo không?

Code không cấu hình TCP_NODELAY; hành vi phụ thuộc mặc định OS. Headers nhỏ có thể tương tác Nagle/delayed ACK nhưng không được lấy đó làm giải thích chắc chắn cho mọi outlier. Muốn thử phải chốt config, capture và so bằng experiment có kiểm soát.

**Hỏi tiếp:** Bật TCP_NODELAY để tắt Nagle có tự động làm upload 50 MB nhanh hơn không?

**Gợi ý:** Không chắc. Nagle chủ yếu tác động các lần ghi nhỏ. Cần đo đối chứng theo kích thước dữ liệu.

**Dẫn chứng:**
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`
- [src/server/server.py:59](../../src/server/server.py#L59) — `FileServer.start`

### Q081 · Mức 3 · Có thể suy ra fairness từ aggregate throughput không?

Không. Aggregate tốt vẫn có thể một Client chiếm phần lớn băng thông. Cần xem phân phối per-client trong cùng repetition và có thể dùng một metric công bằng được định nghĩa trước; nêu shared NIC/topology. Repo chưa tính fairness index sẵn.

**Hỏi tiếp:** Nếu thêm Jain index thì phải chọn cùng cửa sổ và các rate hợp lệ thế nào?

**Gợi ý:** Lấy byte hữu ích của mỗi người trên cùng khoảng thời gian. Nêu rõ xử lý lỗi và trường hợp mọi tốc độ đều bằng không.

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q082 · Mức 3 · Thứ tự file có chắc 1 MB rồi 10 MB rồi 50 MB không?

Không. files được sorted theo tên; tên test_10MB.bin có thể đứng trước test_1MB.bin. Phải đọc manifest/ordering và source, không suy thứ tự numeric từ danh sách size. Fixed order và prehash có thể gây cache/order confounding.

**Hỏi tiếp:** Randomize order có phá tái lập không nếu lưu seed và actual ordering?

**Gợi ý:** Vẫn tái lập được khi lưu thứ tự thực chạy cùng seed, thuật toán và môi trường.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [scripts/generate_test_files.py:12](../../scripts/generate_test_files.py#L12) — `generate_files`

### Q083 · Mức 3 · Nếu file nguồn đổi sau bước prehash thì chuyện gì xảy ra?

Client gửi hash đã tính trước; nếu byte được gửi khác hash, Server với expected SHA sẽ reject và giữ file cũ. Không có snapshot lock nguồn giữa hash và send, nên đây là giả định cần kiểm soát. Runner kiểm tra fixture hash trước repetition nhưng không khóa mọi tiến trình ngoài.

**Hỏi tiếp:** Nếu source lớn thêm sau declared size, production Client và helper có cùng kiểm tra không?

**Gợi ý:** Client dừng tại độ dài đã khai báo. Hàm send_file_data còn đọc thử thêm một byte.

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/common/transfer.py:66](../../src/common/transfer.py#L66) — `send_file_data`
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`

### Q084 · Mức 3 · Server log DOWNLOAD SUCCESS nhưng Client log FAILED có mâu thuẫn không?

Không nhất thiết. Server chỉ biết đã gửi bytes/completion; Client có thể lỗi disk, nhận không đủ, mất completion hoặc rename thất bại. Không có application ACK sau Client publish. Phải nêu ý nghĩa status tại từng endpoint, không ép log hai bên giống nhau.

**Hỏi tiếp:** Muốn Server xác nhận Client đã lưu xong phải mở rộng protocol gì?

**Gợi ý:** Cần thông báo từ Client sau đổi tên và quy tắc xử lý khi mất chính thông báo đó.

**Dẫn chứng:**
- [src/server/server.py:348](../../src/server/server.py#L348) — `FileServer._download`
- [src/client/client.py:409](../../src/client/client.py#L409) — `FileClient._download`

### Q085 · Mức 3 · “Lock nonblocking nên không thể deadlock” có phải kết luận tuyệt đối không?

Không. Nonblocking filename acquisition tránh chu kỳ chờ file lock theo đường đó, nhưng hệ thống còn mutex, socket I/O, joins và external resources. Cần phân tích lock ordering và test timeout/shutdown, không suy an toàn mọi tình huống từ một policy.

**Hỏi tiếp:** Vì sao không giữ guard rồi chờ network?

**Gợi ý:** Chờ I/O trong lúc giữ khóa quản lý có thể chặn các thao tác với tên không liên quan.

**Dẫn chứng:**
- [src/server/storage.py:73](../../src/server/storage.py#L73) — `FileLockManager`
- [src/server/server.py:199](../../src/server/server.py#L199) — `FileServer.close`

### Q086 · Mức 3 · JSON parser thành công có nghĩa header hoàn toàn hợp lệ chưa?

Chưa. Parser chỉ kiểm tra decode/object và header bound; command, filename, size, checksum cần validation riêng. encode_header chặn nonfinite khi gửi, còn decoder không thay một schema validator tổng quát. Benchmark còn kiểm tra isfinite trên số đo.

**Hỏi tiếp:** Vì sao validate_row không chỉ dựa vào status SUCCESS từ Client?

**Gợi ý:** Cần phát hiện Client ghi sai lượt, cấu hình hoặc tốc độ dù trạng thái là SUCCESS.

**Dẫn chứng:**
- [src/common/protocol.py:29](../../src/common/protocol.py#L29) — `Connection.receive_header`
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [scripts/run_benchmark.py:41](../../scripts/run_benchmark.py#L41) — `validate_row`

### Q087 · Mức 2 · Giới hạn max_file_size có phải giới hạn RAM hoặc quota ổ đĩa không?

Không. Nó từ chối upload lớn hơn limit trước READY. Nó không reserve disk space, không đặt tổng quota nhiều file và không bảo đảm còn đủ dung lượng cho 1440 transfers. Disk full vẫn có thể xảy ra trong write và phải fail/cleanup.

**Hỏi tiếp:** Trước ma trận cần dự tính storage bao nhiêu và ai được xóa?

**Gợi ý:** Ước tính 14,64 GB ở mỗi đầu cho dữ liệu kết quả, cộng tệp tạm. Người quản lý dọn đúng thư mục đã xác nhận.

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/server/config.py:13](../../src/server/config.py#L13) — `ServerConfig`
- [report/sprint3-benchmark-runbook.md:1](../../report/sprint3-benchmark-runbook.md#L1)

### Q088 · Mức 3 · Số 64 KiB của header và chunk có cùng ý nghĩa không?

Không. MAX_HEADER_BYTES giới hạn một JSON frame gồm LF, còn chunk_size giới hạn buffer vòng đọc/ghi binary. Cùng mặc định 65536 chỉ là hai lựa chọn khác nhau; đổi Client chunk không đổi wire header limit.

**Hỏi tiếp:** LIST lớn có được chữa bằng cách tăng --chunk-size Client không?

**Gợi ý:** Không. LIST lớn liên quan tới giới hạn tiêu đề, nên xem xét phân trang.

**Dẫn chứng:**
- [src/common/protocol.py:1](../../src/common/protocol.py#L1)
- [src/client/client.py:154](../../src/client/client.py#L154) — `FileClient.__init__`

### Q089 · Mức 2 · Chạy Server từ thư mục khác thì đường dẫn JSON được hiểu thế nào?

load_config lấy config mặc định theo project root, resolve storage_dir/log_file trong JSON tương đối với thư mục file config; CLI overrides được Path resolve từ môi trường gọi. Cần nêu đúng lệnh và cwd để tái lập, không chỉ copy một folder.

**Hỏi tiếp:** Vì sao chỉ ghi tên storage-dir mà thiếu cwd có thể gây nhầm dữ liệu?

**Gợi ý:** Đường dẫn tương đối phụ thuộc thư mục khởi chạy. Nên ghi đường dẫn tuyệt đối đã phân giải.

**Dẫn chứng:**
- [src/server/config.py:44](../../src/server/config.py#L44) — `load_config`

### Q090 · Mức 3 · Tại sao một thay đổi chỉ ở tài liệu vẫn làm SHA mismatch?

Check đang so full repository commit, không so riêng source binaries. Đó là policy bảo thủ để chốt cùng revision reproducible; hai commit khác dù runtime trông giống nhau vẫn bị từ chối. Muốn nới thành source fingerprint cần contract mới và audit riêng, không sửa metadata để lách.

**Hỏi tiếp:** Nếu hai checkout cùng SHA nhưng dirty state khác nhau thì benchmark mode làm gì?

**Gợi ý:** Chỉ một bên có thay đổi cục bộ cũng khiến nghiệm thu bị từ chối.

**Dẫn chứng:**
- [scripts/run_benchmark.py:95](../../scripts/run_benchmark.py#L95) — `verify_commits`
- [scripts/run_benchmark.py:110](../../scripts/run_benchmark.py#L110) — `validate_acceptance_config`

### Q091 · Mức 2 · Packet Wireshark lớn hơn MTU có chứng minh chunk gửi thành packet lớn không?

Không. Capture trên host có thể chịu offload/coalescing như TSO/GSO/GRO, hoặc ở vị trí khác trên đường mạng. Phân biệt host capture và frames thực trên wire; cần ghi vị trí capture và offload setting nếu diễn giải segment size.

**Hỏi tiếp:** Phân biệt TCP retransmission và app gửi lại toàn file dựa vào đâu?

**Gợi ý:** Truyền lại TCP lặp dải số thứ tự. Thử lại ứng dụng có yêu cầu mới và cần ghi log riêng.

**Dẫn chứng:**
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`
- [src/common/protocol.py:1](../../src/common/protocol.py#L1)

### Q092 · Mức 2 · Ping thất bại có đủ kết luận TCP Server không dùng được không?

Không. ICMP có thể bị chặn trong khi TCP port vẫn mở; ping thành công cũng không chứng minh có listener ở port 5000. Kiểm tra TCP bằng Test-NetConnection, LISTENING, IP/route/firewall và response application.

**Hỏi tiếp:** Vì sao IP đúng nhưng khác VLAN/client isolation vẫn không kết nối được?

**Gợi ý:** Định tuyến, phân vùng mạng hoặc chính sách cô lập thiết bị có thể chặn kết nối.

**Dẫn chứng:**
- [report/client-guide.md:1](../../report/client-guide.md#L1)
- [src/client/client.py:230](../../src/client/client.py#L230) — `FileClient._connect`

### Q093 · Mức 2 · UUID, IP và filename có phải cơ chế xác thực người dùng không?

Không. Chúng phục vụ định danh/truy vết hoặc routing; không chứng minh quyền upload/download. Repo chưa có login/authorization. SHA file và SHA commit cũng không cấp quyền. Khi bảo vệ phải phân biệt integrity, authenticity và confidentiality.

**Hỏi tiếp:** Nếu cần nhiều user riêng biệt thì thêm policy ở những bước nào?

**Gợi ý:** Cần xác thực, kiểm quyền từng lệnh, phân tách vùng lưu trữ và ghi nhật ký truy cập.

**Dẫn chứng:**
- [src/server/server.py:244](../../src/server/server.py#L244) — `FileServer._handle_client`
- [src/server/storage.py:255](../../src/server/storage.py#L255) — `FileStorage.path_for`

### Q094 · Mức 3 · Metadata có CPU/RAM vậy đã mô tả đầy đủ thiết bị benchmark chưa?

Chưa. Collector ghi tài nguyên OS nhìn thấy, có thể là VM/container; chưa tự ghi đủ model disk, Wi-Fi band/channel/RSSI, AP, power plan và background load. Cần nhật ký vận hành bổ sung; không lấy cấu hình máy khác để lấp trường unknown.

**Hỏi tiếp:** Thiếu psutil thì collector làm gì và có được tự bịa RAM không?

**Gợi ý:** Có thể lấy RAM qua sysconf nếu nền tảng hỗ trợ. Giữ trạng thái chưa xác định nếu thiếu dữ liệu.

**Dẫn chứng:**
- [src/common/environment.py:17](../../src/common/environment.py#L17) — `collect_host`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q095 · Mức 3 · Nếu upload thất bại rồi download bị skipped, báo lỗi theo hướng thế nào?

Runner tạo một FAILED record cho download dự kiến bị bỏ qua, không có thời gian/rate giả. Báo attempted/planned policy và skipped riêng để người đọc không nghĩ đã có một network download rồi lỗi. Summary failures vẫn phải phản ánh batch không hoàn chỉnh.

**Hỏi tiếp:** Nếu chỉ giữ các download đã thực sự bắt đầu thì mẫu số planned completeness cần đổi ra sao?

**Gợi ý:** Công bố cả số dự kiến và số bắt đầu thật, tách số bỏ qua. Không âm thầm đổi mẫu số.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q096 · Mức 3 · Kết quả best chunk từ một file có suy ra mọi size và số Client không?

Không. Fixed overhead, CPU/hash, disk/cache và contention có thể làm interaction giữa size, chunk và C. Trình bày theo config/direction, effect size và uncertainty; không gộp tùy ý 1/10/50 MB rồi công bố một winner phổ quát.

**Hỏi tiếp:** Nếu mean cao hơn nhưng failures cũng cao hơn thì nên đề xuất kết luận gì?

**Gợi ý:** Chọn theo ngưỡng tin cậy trước, rồi so tốc độ trong các phương án đáp ứng ngưỡng.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q097 · Mức 2 · Nếu không có đủ hai sample thành công thì std xử lý thế nào?

n=0 không có mean/median/std; n=1 chỉ mô tả được một rate, sample std chưa xác định. Giữ NA/null, kèm failed/missing counts. Không điền std=0 hoặc copy mẫu cũ để đủ n.

**Hỏi tiếp:** Một config toàn FAIL có được vẽ cột 0 Mbps như một đo throughput thành công không?

**Gợi ý:** Không có tốc độ thành công để lấy trung bình. Đánh dấu thiếu giá trị và nêu số lỗi.

**Dẫn chứng:**
- [scripts/run_benchmark.py:72](../../scripts/run_benchmark.py#L72) — `summarize`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q098 · Mức 3 · Có thể dùng combined bytes/makespan để đánh giá đường truyền full-duplex không?

Có thể báo combined application goodput nếu định nghĩa rõ cả hai hướng và common window, nhưng không gọi đó là tốc độ vật lý một chiều. Workload có protocol/hash/disk và mixed scheduling. Để nghiên cứu duplex riêng cần thí nghiệm/telemetry phù hợp, không suy từ tổng CSV rates.

**Hỏi tiếp:** Vì sao makespan giữ setup/hash có thể làm aggregate thấp hơn trực giác?

**Gợi ý:** Mẫu số vẫn bao gồm khâu tạo kết nối và chuẩn bị dù tử số chỉ tính dữ liệu hữu ích.

**Dẫn chứng:**
- [scripts/run_benchmark.py:133](../../scripts/run_benchmark.py#L133) — `run_benchmark`
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q099 · Mức 3 · Phân biệt điều đã chứng minh, giả thuyết và hướng phát triển thế nào?

Điều đã chứng minh cần code/test hoặc raw evidence đúng scope; giả thuyết bottleneck cần phép đo xác nhận; hướng phát triển như TLS/resume/selector chưa có trong main. Một câu trả lời tốt chỉ rõ ba mức, không biến ý tưởng thành chức năng đã làm.

**Hỏi tiếp:** Nếu chưa từng chạy LAN, mở bằng chứng nào để trình bày đúng mức hiện có?

**Gợi ý:** Mở bộ B01 cùng tệp thí nghiệm và bảng đối chiếu. Phân biệt vai trò phân tích với việc vận hành hai máy.

**Dẫn chứng:**
- [results/sprint3/samples/README.md:1](../../results/sprint3/samples/README.md#L1)
- [report/sprint4/benchmark-results.md:1](../../report/sprint4/benchmark-results.md#L1)

### Q100 · Mức 3 · Nếu thầy đưa một câu hỏi chưa chuẩn bị thì suy luận theo khung nào?

Xác định tầng và endpoint, trạng thái trước/sau lỗi, byte/lock/file ownership, timer và evidence cần thiết. Dẫn hàm liên quan, nêu điều chắc từ code rồi phần cần thử nghiệm. Có thể nói chưa có số liệu thay vì phỏng đoán; đề xuất một test có expected result rõ ràng.

**Hỏi tiếp:** Hãy áp dụng khung đó cho “mất điện ngay sau replace nhưng trước SUCCESS”.

**Gợi ý:** Có thể tệp đã đổi tên nhưng Client chưa nhận xác nhận. Cần kiểm tra sau khởi động lại, không tự khẳng định kết quả.

**Dẫn chứng:**
- [src/server/server.py:299](../../src/server/server.py#L299) — `FileServer._upload`
- [src/client/client.py:341](../../src/client/client.py#L341) — `FileClient._upload`

## Kết quả LAN thực nghiệm

### Q101 · Mức 3 · Số liệu LAN thật cho thấy tăng Client có làm hệ thống nhanh hơn không?

Dataset 0d359eac có 1.440 SUCCESS/135 session, 27 cấu hình, R=5. File 50 MB/256 KiB: C=1/5/10 cho upload mỗi Client 270,588/60,554/31,422 Mbps; combined batch goodput 212,761/266,886/262,615 Mbps. Tăng Client giảm tốc độ từng Client và tổng gần plateau từ 5 lên 10. Combined là tổng verified bytes upload+download/full repetition makespan, có setup/cleanup; không sum Mbps. Chưa có counters để kết luận Wi-Fi hay CPU/disk là nghẽn.

**Hỏi tiếp:** Tại sao n=50 transfer của cấu hình 10 Client không phải 50 repetitions độc lập?

**Gợi ý:** Mỗi phiên có 10 lượt cùng chiều dùng chung mạng. Phải tính độ phân tán qua 5 trung bình phiên.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:103](../../report/sprint4/benchmark-results.md#L103)

## Thực nghiệm B01

### Q102 · Mức 3 · Đổi bộ đệm ở Client ảnh hưởng đến chiều nào?

Lúc tải lên, laptop thay cỡ đọc và gửi. Lúc tải xuống, PC vẫn gửi tối đa 64 KiB và laptop thay giới hạn nhận. Với 50 MB và một kết nối, tải lên tăng 91,8% khi đổi 16 sang 256 KiB.

**Hỏi tiếp:** Có chắc số lời gọi hệ thống giảm đúng 16 lần?

**Gợi ý:** Không. Cần đo vì sendall có thể thực hiện nhiều thao tác và khối cuối thường ngắn.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:74](../../report/sprint4/benchmark-results.md#L74)

### Q103 · Mức 3 · Tốc độ tải xuống có luôn bị chặn ở 182 Mbps?

Không. Một kết nối với 50 MB cho khoảng 181–183 Mbps. Với 10 MB và 256 KiB chỉ đạt 168,04 Mbps.

**Hỏi tiếp:** Làm sao phân biệt ảnh hưởng Wi-Fi và ghi đĩa?

**Gợi ý:** Đo mạng hai chiều riêng, theo dõi CPU và ổ đĩa, giữ tải cố định khi thay môi trường.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:83](../../report/sprint4/benchmark-results.md#L83)

### Q104 · Mức 3 · Vì sao cấu hình 1 MB, 64 KiB và một Client chỉ đạt 53,56 Mbps cả phiên?

Hai lượt chiếm trung bình 48,12% thời gian phiên. Chi phí ngoài lượt đáng kể ở cấu hình này.

**Hỏi tiếp:** Vì sao không cộng thời gian khi có 10 Client?

**Gợi ý:** Vì khoảng đo của các Client có thể chồng lấn.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:101](../../report/sprint4/benchmark-results.md#L101)

### Q105 · Mức 3 · Tại sao 10 Client có hai độ lệch chuẩn tải lên khác nhau?

Với 50 MB và 256 KiB, 4,207 Mbps tính từ 50 lượt. Thanh sai số 2,787 Mbps tính từ 5 trung bình phiên.

**Hỏi tiếp:** Có phải khoảng tin cậy 95%?

**Gợi ý:** Không. SD mô tả độ phân tán ở đơn vị đã chọn.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:58](../../report/sprint4/benchmark-results.md#L58)

### Q106 · Mức 3 · So sánh trung vị và trung bình ở 5 và 10 kết nối thế nào?

Với 50 MB và 256 KiB, trung vị tăng 269,101 lên 270,764 Mbps nhưng trung bình giảm 4,271 Mbps.

**Hỏi tiếp:** Có chứng minh hai cấu hình tương đương không?

**Gợi ý:** Chưa. Chỉ có năm phiên mỗi cấu hình và chưa kiểm định tương đương.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:103](../../report/sprint4/benchmark-results.md#L103)

### Q107 · Mức 3 · Tệp lớn hơn có thể vừa truyền nhanh hơn vừa mất lâu hơn không?

Có. Một kết nối, 256 KiB, từ 1 lên 50 MB, thời gian hai chiều tăng từ 0,126 lên 3,761 giây dù tốc độ tải lên tăng.

**Hỏi tiếp:** Nên dùng chỉ số nào để dự báo chờ cả phiên?

**Gợi ý:** Dùng makespan theo giây của cùng cấu hình và khối lượng.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:107](../../report/sprint4/benchmark-results.md#L107)

### Q108 · Mức 3 · Tỷ lệ 0 trên 720 lượt mỗi chiều cho biết gì?

B01 không ghi nhận lỗi. Không suy ra mọi lần chạy tương lai đều thành công.

**Hỏi tiếp:** Vì sao không công bố cận 3/720 như một bảo đảm?

**Gợi ý:** Các lượt chia sẻ phiên và khác cấu hình nên giả định độc lập cùng xác suất chưa được chứng minh.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:115](../../report/sprint4/benchmark-results.md#L115)

### Q109 · Mức 3 · B01 thử nhiều người đọc cùng tên hay nhiều tệp riêng?

Mỗi worker dùng tên riêng. Kịch bản nhiều người đọc cùng một tên có thể gặp FILE_BUSY do khóa độc quyền.

**Hỏi tiếp:** Cần bổ sung phép thử nào?

**Gợi ý:** Chủ động giữ khóa một tên, kiểm phản hồi yêu cầu trùng và thử lại sau khi nhả khóa.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:60](../../report/sprint4/benchmark-results.md#L60)

### Q110 · Mức 3 · Nếu upload lỗi trước khi bấm giờ thì dòng tải xuống ra sao?

Runner ghi lý do bỏ qua, giữ FAILED và không tạo tốc độ giả. Tính lỗi theo kế hoạch nhưng tách trường hợp chưa bắt đầu khi diễn giải.

**Hỏi tiếp:** Nếu CSV thiếu hẳn bản ghi thì sao?

**Gợi ý:** Bộ phân tích dừng do không đủ bằng chứng. Không thay bằng 0.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:30](../../report/sprint4/benchmark-results.md#L30)

### Q111 · Mức 3 · Có bao nhiêu lượt dùng để tính tốc độ của mỗi điểm ở 5 kết nối?

Với một cấu hình và một chiều trong B01, 25 lượt được gom thành 5 trung bình phiên.

**Hỏi tiếp:** Nếu chỉ còn một trung bình phiên hợp lệ?

**Gợi ý:** Vẽ một điểm và nêu số phiên còn lại, không gán độ lệch chuẩn bằng 0.

**Dẫn chứng:**
- [report/sprint4/benchmark-results.md:58](../../report/sprint4/benchmark-results.md#L58)

