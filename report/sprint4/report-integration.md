# Đối chiếu nguồn và bố cục báo cáo Sprint 4

## Phân công và lịch sử đóng góp

| Thành viên | Công việc | Minh chứng |
| --- | --- | --- |
| Nguyễn Đỗ Duy Hưng (trưởng nhóm) | Điều phối, xử lý lỗi đóng kết nối trên Windows, chạy B01 trên hai máy và tích hợp báo cáo | [#12](https://github.com/HwngBop/ET4230-file-sharing/pull/12), [cấu hình B01](../../results/sprint4/official/source/experiment.json) |
| Vũ Minh Đức | Phát triển Server đa luồng, cấu hình bộ đệm, mô tả kiến trúc và vòng đời kết nối | [#9](https://github.com/HwngBop/ET4230-file-sharing/pull/9), [#14](https://github.com/HwngBop/ET4230-file-sharing/pull/14), [#18](https://github.com/HwngBop/ET4230-file-sharing/pull/18), [#21](https://github.com/HwngBop/ET4230-file-sharing/pull/21) |
| Đỗ Anh Đức | Phát triển Client, xử lý lỗi, lựa chọn bộ đệm và viết tài liệu giao thức | [#8](https://github.com/HwngBop/ET4230-file-sharing/pull/8), [#15](https://github.com/HwngBop/ET4230-file-sharing/pull/15), [#20](https://github.com/HwngBop/ET4230-file-sharing/pull/20) |
| Nguyễn Phúc Hiển | Kiểm thử khóa tệp, kiểm tra toàn vẹn, xử lý truyền gián đoạn và ghi nhận tài nguyên | [#7](https://github.com/HwngBop/ET4230-file-sharing/pull/7), [#16](https://github.com/HwngBop/ET4230-file-sharing/pull/16), [#23](https://github.com/HwngBop/ET4230-file-sharing/pull/23) |
| Hà Như Nguyệt | Ghi CSV, tự động hóa phép đo, đối chiếu dữ liệu và dựng biểu đồ | [#6](https://github.com/HwngBop/ET4230-file-sharing/pull/6), [#13](https://github.com/HwngBop/ET4230-file-sharing/pull/13), [#19](https://github.com/HwngBop/ET4230-file-sharing/pull/19) |

## Phiên bản và nguồn đối chiếu

Hai máy chạy [fc4d43f](https://github.com/HwngBop/ET4230-file-sharing/commit/fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda) khi đo B01. Khi trích số liệu, giữ nguyên mã này. Ghi riêng mã của bản bàn giao bằng `git rev-parse HEAD` ở lần đóng gói.

- [Chương Server](server-and-architecture.md) và [chương Client](client-and-protocol.md) mô tả hai đầu kết nối.
- [Kiểm thử lỗi](integrity-and-faults.md) dùng các tình huống tạo lỗi có chủ đích. Trong B01, cả 1.440 lượt truyền đều thành công. Hai kết quả trả lời hai câu hỏi khác nhau.
- [Phân tích B01](benchmark-results.md) dùng dữ liệu từ một laptop Wi-Fi và một PC Ethernet. 10 kết nối là 10 socket từ cùng một laptop.

## Bố cục ghép báo cáo, tránh lặp

| Phần | Nguồn chính | Nội dung giữ lại khi tổng hợp |
| --- | --- | --- |
| Mở đầu | Mục tiêu đề tài | Bài toán, phạm vi và tiêu chí; không giảng lại toàn bộ TCP |
| Kiến trúc Server/Storage | S4-01 | Thread, giới hạn kết nối, lock theo filename/owner, staging; chỉ một sơ đồ tổng thể |
| Client và protocol | S4-02 | Framing, UPLOAD/DOWNLOAD/LIST/QUIT, SHA-256, timeout và lỗi; không lặp nguyên client-guide |
| Phương pháp thực nghiệm | Runbook S3 + S4-04 | Ma trận, timer, đơn vị Mbps, repetitions, metadata, error/missing accounting |
| Kết quả và diễn giải | S4-04 + CN21-24/CN21-25 | Bảng n/mean/median/std/error rate, aggregate/makespan, sáu biểu đồ và dữ liệu nguồn và giới hạn |
| Kết luận | Kết quả đã audit | Đáp ứng mục tiêu đến đâu, hạn chế và hướng phát triển; không thêm số mới |
| Phụ lục | Log, manifest, hướng dẫn tái lập | Lệnh CLI, UUID, commit/hash, link script và raw; tránh chèn code dài vào phần chính |

Trong phần kết quả chỉ nhắc lại công thức khi cần định nghĩa chỉ số; thuật toán hash/framing được dẫn sang chương Client. Smoke và pytest đặt trong mục kiểm chứng chức năng, tách khỏi bảng thống kê hiệu năng. Bản S4-04 dùng để ghép vào báo cáo tổng hợp, không thêm như một chương kết quả thứ hai có nội dung tương tự.

## Bằng chứng mới từ S4-02

Theo mục 10 của [chương Client](client-and-protocol.md), tác giả đã ghi nhận các kết quả sau trên Windows.

| Tác giả báo cáo | Phạm vi sử dụng trong S4-04 |
| --- | --- |
| Windows 11, Python 3.11.9; lần full pytest đầu 235 passed, 1 failed; lần thứ hai 236 passed | Ghi đủ cả hai lần; không chỉ chọn lần xanh |
| `test_tc02_idle_and_timeout_client_does_not_block_other_clients` gặp WinError 10053; chạy riêng 3 lần qua | Ghi nhận dấu hiệu không ổn định; chưa kết luận nguyên nhân hoặc lỗi đã được sửa |
| Demo upload/download với Client chunk 16/64/256 KiB đều SHA-256 MATCH | Bằng chứng chức năng loopback do tác giả báo; không chứng minh chunk tối ưu |
| Số đo loopback một lần và hash minh họa | Không đưa vào mean/std của benchmark LAN, không đổi nhãn thành nghiệm thu |

Các lần chạy trên Windows ở bảng trên có phạm vi riêng. Để đối chiếu số ca hiện tại, chạy lại `python -m pytest -q tests` với Python 3.11 từ thư mục gốc.

## Điểm cần giải thích khi bảo vệ

**Vì sao lần hai 236 PASS chưa đủ nói hệ thống hết lỗi?** Một lần fail trước đó vẫn là evidence. Cần giữ cả log, revision, cấu hình và điều tra tính không ổn định; ba lần chạy riêng không chứng minh nguyên nhân đã biến mất. S4-04 không sửa test/Server thuộc thành viên khác.

**Vì sao demo xong benchmark có thể từ chối clean-tree check?** S4-02 ghi nhận Client sinh `results/environment.json` và `results/environments/<uuid>.json` trong repo. Kiểm tra `git status --short` và lưu metadata demo cần giữ ra ngoài trước khi chuẩn bị một checkout benchmark sạch. Không dùng lệnh xóa toàn bộ thư mục results/storage; không xóa artifact chưa xác định nguồn gốc. Hướng dẫn benchmark chính thức vẫn theo runbook S3.

**Vì sao PowerShell 5.1 pipe có thể lỗi dù protocol đúng?** Encoding/BOM ở đầu vào CLI có thể làm lệnh đầu không được nhận diện; đây khác lỗi framing TCP. Dùng runner Python hoặc cách nhập lệnh/redirect đã được kiểm chứng trong S4-02; không suy rằng mọi lỗi CLI là lỗi mạng.

**SHA-256 có chống nghe lén hay sửa dữ liệu chủ động không?** Không. Hash phát hiện sai khác khi so với giá trị nguồn đáng tin cậy; hệ thống chưa có TLS/xác thực để bảo vệ cả payload lẫn hash trước đối thủ chủ động. MATCH cũng không chứng minh dữ liệu đã fsync bền vững.

**Cần gì để kết luận định lượng?** Raw LAN được audit, pipeline và processed/plots được review, đúng ma trận và ít nhất 5 repeats/config, công bố n hợp lệ/lỗi/thiếu, cùng UUID và điều kiện máy/mạng. Tài liệu S4-02 không thay hai dependency này.
