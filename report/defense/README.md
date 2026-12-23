# Bộ tài liệu bảo vệ ET4230

Mã đối chiếu: main `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`. Bộ này dùng để học cơ chế, tự thử và giải thích evidence; không thay nghiệm thu benchmark LAN.

## Đọc theo mục tiêu

| Tài liệu | Mục đích |
| --- | --- |
| [Sổ tay bảo vệ](defense-guide.md) | Nền tảng mạng/TCP, framing, upload/download, thread/lock, integrity, measurement, thống kê, demo và giới hạn |
| [111 câu hỏi có lời giải](question-bank.md) | Câu trả lời mẫu, câu hỏi truy vấn tiếp, file/hàm dẫn chứng; ba mức độ sâu |
| [Quiz vấn đáp offline](quiz.html) | Lọc chủ đề/độ sâu, tìm kiếm, thi thử 10 câu/10 phút, tự chấm, lưu ghi chú/câu cần ôn |
| [Bản đồ repo](repository-map.md) | Module và test nào chứng minh điều gì, chỗ tài liệu lịch sử khác code hiện tại |
| [Kiểm kê snapshot](source-inventory.json) | Tất cả file tracked của main tham chiếu, dung lượng và SHA-256; không phải inventory raw LAN mới |
| [S4-04 benchmark results](../sprint4/benchmark-results.md) | Kết quả LAN 1.440 lượt, 54 nhóm, 6 biểu đồ và hướng dẫn tái lập |
| [Đối chiếu báo cáo Sprint 4](../sprint4/report-integration.md) | Phân chia nội dung giữa S4-01/S4-02/S4-04; bằng chứng Windows mới từ PR #20 và câu hỏi phản biện |
| [Kiểm chứng bộ tài liệu](verification.md) | Phạm vi kiểm tra link, dữ liệu câu hỏi, browser và subset tests thực đã chạy |

## Dùng quiz trên Windows

1. Lấy repository ở nhánh `main`, hoặc tải file `report/defense/quiz.html` bằng **Download raw file** trên GitHub. Mở file `.html` bằng trình duyệt. GitHub hiển thị source HTML khi xem file trực tiếp, không phải giao diện quiz.
2. Câu hỏi/đáp án nhúng sẵn nên hoạt động offline. Link source main mở GitHub khi có mạng; link đến tài liệu mới hoạt động khi có đủ cấu trúc repo. Nếu chỉ tải một HTML, nội dung luyện tập vẫn dùng được.
3. Tự trả lời bằng lời của mình rồi bấm xem đáp án. Mức 0: chưa giải thích được; mức 1: đúng ý nhưng thiếu cơ chế/code; mức 2: chỉ được code, giải thích và xử lý câu hỏi tiếp. Đây là **tự chấm**, không có bộ chấm tự động suy ra mức hiểu biết.
4. Thi thử lấy tối đa 10 câu ngẫu nhiên trong bộ lọc hiện tại; hết 10 phút hoặc hết danh sách thì tổng kết. Câu chưa chấm không tự coi là đã đúng. Ôn lại lấy những câu đã tự chấm 0/1.
5. Trong khi thi, bộ lọc được khóa. Điểm tự chấm khi thi cũng được lưu vào tiến độ như khi luyện tập, nên câu chấm 0/1 sẽ xuất hiện trong **Câu cần ôn lại**. Nếu bấm thi thử khi bộ lọc không còn câu nào, đổi bộ lọc sẽ quay về chế độ luyện tập.
6. Ghi chú/tiến độ chỉ lưu tại trình duyệt qua localStorage nếu được cho phép. Nếu storage bị chặn vẫn có thể luyện trong phiên; không đồng bộ giữa máy, không gửi nội dung ra mạng. “Xóa tiến độ” cần xác nhận và chỉ xóa dữ liệu ôn tập của trang.

Nếu chính sách trình duyệt chặn `file://`, có thể dùng HTTP loopback từ gốc repo (chỉ phục vụ trên máy hiện tại):

```powershell
python -m http.server 8765 --bind 127.0.0.1
```

Mở `http://127.0.0.1:8765/report/defense/quiz.html`; khi xong Ctrl+C để dừng. Không cần triển khai hoặc công khai website.

## Tạo lại học liệu

`question-bank.json` là nội dung nguồn của 111 câu. Chỉnh nội dung/nguồn tại đó, rồi từ gốc repo chạy:

```powershell
python scripts/build_defense_materials.py
```

Script chỉ dựng `quiz.html` và `question-bank.md` từ nội dung học liệu, không xử lý benchmark/raw/processed/plot và không thay pipeline CN21-24. Sổ tay và báo cáo S4-04 được biên soạn riêng. Script chỉ cần Python standard library; link source dựa trên snapshot inventory và base_commit, không cần Git khi dựng lại từ bộ ZIP.

## Đối chiếu kết quả

Đợt đo LAN B01 gồm 135 phiên với 1.440 lượt truyền. Kết quả xử lý từ `raw.csv` cấp thí nghiệm khớp `summary.json`. Xem [6 biểu đồ và dữ liệu](../../results/sprint4/official/README.md) để ôn cách tính. Các số liệu loopback chỉ minh họa chức năng.
