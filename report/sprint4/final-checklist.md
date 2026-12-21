# ET4230 · Kiểm tra trước khi nộp

## Những gì đã kiểm tra ngày 21/12/2026

Dữ liệu B01 được đo ngày 19/12/2026 ở `fc4d43f`. Bản tích hợp các PR của nhóm là [63ad93e](https://github.com/HwngBop/ET4230-file-sharing/commit/63ad93e83707be2a1696fe6f6c093dcc2ec00470). Các lần chạy dưới đây dùng mã sau khi sửa cách nhận biết kho Git và kiểm thử bản ZIP, trên Linux với Python 3.11.18, pytest 8.4.2 và Matplotlib 3.10.7.

| Hạng mục | Kết quả và cách kiểm tra |
| --- | --- |
| Kiểm thử tự động | 297 ca đạt ở cả thư mục có Git và thư mục nguồn không có `.git`. Chạy `python -m pytest -q tests`. |
| Kiểm tra phiên bản | Ba ca kiểm thử kích thước khối dùng thông tin Git giả lập trong pytest, vẫn truyền tệp qua socket thật. Chạy thử độc lập với Git thật cho kết quả `commit_check=MATCH`. Smoke cục bộ khi không có thông tin hai phía ghi `UNVERIFIED`. Đo LAN vẫn yêu cầu SHA hai máy khớp. |
| Thử truyền tệp 1 MB | UPLOAD, LIST, DOWNLOAD, QUIT đều thành công. Dùng 1, 5 và 10 kết nối loopback, mỗi kết nối tải lên rồi tải xuống một tệp. Cả 32 lượt đều khớp SHA-256. Đây là kiểm tra chức năng trên một máy. |
| Đối chiếu LAN B01 | 135 phiên, 720 cặp CSV/JSON của các luồng, 1.440 lượt. Kiểm tra từ ZIP gốc bằng `python scripts/audit_worker_evidence.py ET4230_BENCHMARK_FINAL.zip`. ZIP gốc chỉ cần cho bước đối chiếu bổ sung này. |
| Phân tích lại | [Hướng dẫn](../../results/sprint4/official/README.md). Mã SHA-256 của 273 tệp nguồn và 13 tệp kết quả khớp [bảng đối chiếu](../../results/sprint4/official/processed/provenance.json). Có 6 CSV, một bảng Markdown và 6 biểu đồ. |

## Kiểm tra trên bản bàn giao

- [ ] Ghi commit của bản giao và phiên bản Python. Giữ nguyên mã của phiên đo B01 trong dữ liệu gốc.
- [ ] Mở bản PDF của nhóm, kiểm tra tên và MSSV của 5 thành viên, [phân công và nhật ký đóng góp](report-integration.md), chú thích hình, đơn vị, tài liệu tham khảo và mục lục. Đối chiếu cả 6 biểu đồ với [phần kết quả](benchmark-results.md).
- [ ] Kiểm tra slide ngắn và video 3–5 phút hoặc minh chứng tương đương. Chuẩn bị ảnh terminal, log, bản ghi gói tin nếu có. Chỉ dùng dữ liệu thử nghiệm được phép chia sẻ.
- [ ] Thử trên máy trình bày. Kiểm tra IP, cổng TCP 5000, thư mục tải xuống và kết quả SHA-256. Mỗi thành viên tập giải thích phần mình với một đoạn mã và một kết quả thực tế.
- [ ] Đóng gói đúng tên theo thông báo của lớp. Giữ mã nguồn, cấu hình, README, script phân tích và bộ số liệu. Loại môi trường ảo, cache, tệp thử lớn và thông tin riêng tư.
- [ ] Giải nén vào đường dẫn ngắn trên Windows. Chạy lại pytest, thử 1 MB và dựng lại đồ thị theo [README](../../README.md). Kiểm tra quyền xem các liên kết của nhóm và ngày nộp trên lớp.
