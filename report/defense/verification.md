# Kiểm chứng tài liệu và quiz

**Bản hiện hành.** Đã có B01 với 1.440 lượt, 54 nhóm và sáu biểu đồ. Bộ 111 câu có đáp án cho cả câu hỏi nối tiếp. Các đoạn dưới ghi lịch sử theo từng lần kiểm tra.

Mã đối chiếu: `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`. Chỉ bổ sung tài liệu S4-04/học liệu và script dựng học liệu; không thay production Client/Server/Storage, runner, measurement/logger hoặc raw/log lịch sử.

## Kiểm chứng nguồn

Đã kiểm kê toàn bộ **81 file tracked** của snapshot: bytes/SHA-256, Python definitions, Markdown headings, CSV row counts. Đọc đường thực thi runtime, scripts, test groups, các tài liệu và manifest/log hiện có để lập bản đồ dẫn chứng. Kiểm tra cây remote branches không thấy pipeline/processed/plots CN21-24 hoặc raw LAN chính thức được audit CN21-25. Đây là kiểm tra repo, không phải kiểm toán Jira hoặc artifact ngoài repo.

Subset thực đã chạy trên **Linux/Python 3.12.14**:

```text
PYTHONPATH=src python -m unittest -q tests.test_chunk_transfer tests.test_measurement tests.test_integrity
Ran 27 tests in 5.070s
OK
```

Đây là subset chức năng kiểm tra các chi tiết được giải thích (buffering, helpers, checksum, timer/CSV); không chạy lại full pytest, không phải chứng nhận Windows/Python3.11 hoặc LAN. Những số đếm test230/236 trong tài liệu lịch sử giữ nguyên scope/revision của chúng.

## Kiểm chứng học liệu

- 100 question IDs duy nhất; câu hỏi, trả lời, follow-up và dẫn chứng không rỗng; source path/line/symbol được đối chiếu bằng AST hoặc file thật. Câu lý thuyết chỉ rõ đâu là cơ chế code dùng qua OS, đâu là hướng phát triển/giả thuyết chưa đo.
- Markdown links/line references và fences hợp lệ; 27 hàng cấu hình S4-04; không có số đo LAN hoặc hình hiệu năng được tạo để lấp dependency.
- Dựng lại `quiz.html`/`question-bank.md` cho ra cùng nội dung; JSON nhúng đúng 100 câu và không tải nguồn câu hỏi qua mạng.
- Browser automation Chromium headless kiểm tra reveal, ghi chú/reload, tự chấm/ôn lại, bộ lọc/search/empty state, thi 10 câu không trùng và tổng điểm, hết thời gian, reset, viewport390px không tràn ngang, storage bị chặn vẫn hoạt động.
- Không có JavaScript page errors hoặc request đến remote origin trong flow kiểm tra. Link source chỉ đi mạng khi người dùng chủ động mở. Tiến độ là tự chấm, không có automated correctness inference.
- Chính sách Chromium của môi trường chặn `file://`; browser checks thực hiện qua HTTP loopback `127.0.0.1`, không vô hiệu hóa policy. Nội dung quiz nhúng sẵn; hướng dẫn có phương án HTTP local nếu máy người đọc cũng chặn file URL.

## Phạm vi chưa hoàn tất

Tại thời điểm kiểm tra trước khi nhận B01, S4-04 bị chặn bởi CN21-24 và CN21-25: chưa có thiết bị/UUID/raw/processed/plots chính thức để điền n, mean/median/std, error rate, quantitative conclusions và ≥3 chart có provenance. Ba vị trí chart trong báo cáo là kế hoạch, không phải ba chart đã tạo. Quiz và lý thuyết không thay evidence performance hoặc review Hưng.

## Cập nhật đối chiếu S4-02

Đọc PR #20 tại `38bd81f512f5a8cfc087e8e90ae94c2a593f64dc`; main vẫn `fc4d43f`. Bổ sung liên kết nguồn cố định, bảng phân chia nội dung và câu hỏi về test không ổn định, metadata demo/clean tree, encoding PowerShell và giới hạn SHA-256. Kết quả Windows được dẫn là báo cáo của tác giả PR, không nhận là đã chạy lại.

Kiểm tra lần cập nhật này: liên kết file cục bộ của các tài liệu sửa đều tồn tại; Markdown fences cân bằng; giữ đủ 27 cấu hình; ghi lại trạng thái lịch sử và cả lần pytest lỗi; dựng lại học liệu giữ nguyên byte của quiz/question bank; `git diff --check` qua. Chỉ thay tài liệu, không chạy lại suite runtime hoặc tạo dữ liệu đo mới.

## Phân tích dataset LAN bàn giao

Đã thêm pipeline độc lập `scripts/analyze_benchmark.py` theo phạm vi bàn giao mới: đọc đúng một root raw.csv của experiment 0d359eac-31ec-4af1-b65f-fab529391dd5. 1.440 rows/135 session/54 nhóm khớp summary; 4 unittest groups gồm nhiều mutation subcases PASS trên Linux/Python 3.12.14. Log tại results/sprint4/official/analysis-tests.txt. Kiểm hình PNG và dựng lại CSV/PNG/provenance cùng môi trường cho cùng hash nội dung. Không chạy lại full suite runtime, không nhận đã tự thu raw trên LAN.

Cập nhật bank thành 101 câu, thêm câu hỏi dùng kết quả thật. Các kiểm tra browser và subset runtime ở trên thuộc phiên bản bộ 100 câu trước; lần cập nhật này chỉ dựng lại, kiểm JSON/HTML và link, không nhận đã chạy lại browser suite. S4-04 hiện có processed/plots/report để Hưng review, thay trạng thái BLOCKED vì thiếu dataset của snapshot cũ.

## Đối chiếu trên nhánh fixbug

Bộ hiện hành có 111 câu và 111 gợi ý trả lời câu hỏi tiếp theo. Kiểm tra trên Chromium đã mở đủ các đáp án, chấm thử 10 câu, xác nhận bộ lọc được khóa khi thi và điểm thi không ghi đè điểm luyện. Đã kiểm đường dẫn và số dòng trong danh sách nguồn.

Python 3.11.18 và pytest 8.4.2 trên Linux ghi nhận 299 ca đạt, trong đó có 7 ca kiểm tra phân tích. Hai ca bổ sung kiểm tra lỗi trước khi bấm giờ, thao tác bị bỏ qua và vẽ hình với 0 hoặc 1 trung bình phiên. Kết quả này độc lập với số lượt truyền của B01.

## Sửa quiz ngày 23/12/2026

Lần rà soát trước báo rằng sau khi thi thử xong, nút "Câu trước" vẫn mở lại câu thi. Kiểm tra trên trình duyệt cho thấy lỗi này không xảy ra: các nút nằm trong thẻ câu hỏi, và thẻ bị ẩn khi bài thi tổng kết. Thay đổi "điểm thi tính riêng" dựa trên báo cáo đó lại làm câu tự chấm 0 hoặc 1 trong bài thi không còn xuất hiện ở "Câu cần ôn lại", nên được bỏ.

- Điểm tự chấm khi thi được lưu vào tiến độ như khi luyện tập; bài thi vẫn có tổng kết riêng.
- Nếu bấm thi thử khi bộ lọc không còn câu nào, đổi bộ lọc sẽ quay về chế độ luyện tập thay vì đứng yên ở "Không có câu phù hợp".
- Sửa nội dung Q011 (RST khi đóng socket còn dữ liệu chưa đọc xảy ra trên mọi hệ điều hành, không riêng Windows), Q026 (hashlib nhả GIL khi băm khối lớn hơn 2047 byte) và Q043 (timeout áp cho từng lời gọi socket; runner benchmark mặc định 60 giây); thêm 4 nguồn dẫn.

Kiểm tra: mở quiz qua HTTP loopback 127.0.0.1 trên trình duyệt tích hợp (Chromium) của ứng dụng Claude. Thi 10 câu, chấm một câu mức 0, nộp bài, mở "Câu cần ôn lại" thấy đúng câu đó; tạo bài thi rỗng bằng từ khóa không khớp rồi xóa ô tìm kiếm thì quay về 111 câu luyện tập; không có lỗi JavaScript. Đối chiếu 216 nguồn dẫn: không phát sinh lỗi mới so với trước khi sửa (30 nguồn trỏ tới tệp chưa có ở fc4d43f và 2 dòng lệch ở environment.py vẫn như cũ). Dựng lại học liệu hai lần cho cùng byte. Toàn bộ pytest trên Windows với Python 3.12.10 và pytest 9.2.0: 299 passed, 212 subtests passed; chưa chạy lại trên Python 3.11.
