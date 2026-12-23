# Bản thảo để ghép báo cáo ET4230

Hai tài liệu trong thư mục này là bản thảo. Khi ghép bản nộp, bổ sung [phân công của 5 thành viên](../report-integration.md) và đối chiếu [6 biểu đồ chính thức](../benchmark-results.md), gồm cả thời gian hoàn thành và tỷ lệ lỗi.

[Báo cáo tổng hợp](Bao_cao_TCP_tong_hop.pdf) gồm 16 trang, có sơ đồ giao thức, bố trí mạng và nhật ký kiểm tra cục bộ. [Bản Word](Bao_cao_TCP_tong_hop.docx) ghi thông tin và phần việc của Hà Như Nguyệt. Danh sách đầy đủ của nhóm do người tổng hợp bổ sung khi ghép bài.

[Phần thực nghiệm](S4_04_Nguyet_ket_qua_va_danh_gia.pdf) gồm 12 trang. [Bản Word riêng](S4_04_Nguyet_ket_qua_va_danh_gia.docx) dùng để ghép vào báo cáo nhóm. Hai bản cùng sử dụng thí nghiệm LAN 0d359eac-31ec-4af1-b65f-fab529391dd5. Dữ liệu kiểm tra cục bộ chỉ minh họa chức năng.

## Tái lập

Từ thư mục gốc, chạy [quy trình phân tích](../../../results/sprint4/official/README.md) trước. Để kiểm tra nhật ký phụ, truyền đường dẫn đến ZIP gốc được bàn giao. Bước này độc lập với bước tính thống kê.

```powershell
python scripts/audit_worker_evidence.py ET4230_BENCHMARK_FINAL.zip
python -m pip install python-docx==1.2.0
python scripts/build_final_report.py
```

Script dùng hai DOCX đã biên tập làm mẫu, đối chiếu 54 hàng phụ lục với statistics.csv và dựng lại bốn biểu đồ từ repetitions.csv và aggregate.csv. Hai hình thời gian và tỷ lệ lỗi lấy từ processed. Sơ đồ F06 nằm ở Hình 4.2 của bản tổng hợp. Kết quả nằm trong build/reports. Bản dùng để kiểm tra chạy với Matplotlib 3.10.8. Nếu thay dữ liệu, cần rà lại nội dung diễn giải trước khi xuất.

Trong Word, cập nhật mục lục sau khi sửa hoặc ghép chương rồi xuất PDF. page-index.json ghi số trang của PDF hiện tại. verification.json lưu SHA-256 của các bản giao. [Kết quả đối chiếu nhật ký](../../../results/sprint4/official/worker-audit.txt) và [báo cáo phương pháp](../benchmark-results.md) đi kèm để phục vụ review.
