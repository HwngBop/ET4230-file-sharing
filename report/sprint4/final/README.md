# Bản Word/PDF hoàn thiện để review

- `Bao_cao_TCP_tong_hop.docx` / `.pdf`: báo cáo tổng hợp 15 trang, từ cơ sở/thiết kế tới benchmark, kết luận và phụ lục.
- `S4_04_Nguyet_ket_qua_va_danh_gia.docx` / `.pdf`: phần thực nghiệm độc lập 11 trang để ghép vào báo cáo nhóm. Giữ số Bảng 2/3 và A1 như bản tổng hợp để thuận tiện ghép; không đưa cả hai bản vào cùng báo cáo.

Times New Roman, body 13 pt theo cỡ nội dung chủ yếu của Word tham khảo; A4, lề trái 2,5 cm, phải 2 cm, trên/dưới 2 cm, line spacing 1,15. Bảng 10,5 pt, caption 11 pt. Bố cục được rút gọn cho đề tài TCP, không sao chép lý thuyết/kết quả CSMA/CD từ mẫu. Chưa đọc đầy đủ tài liệu Drive bị chặn tải nên không khẳng định mô phỏng mọi chi tiết của nguồn đó.

Hai bản dùng dataset LAN 0d359eac-31ec-4af1-b65f-fab529391dd5. Chỉ raw tổng duy nhất; không nối smoke/raw con. Phụ lục 54 nhóm lấy tự động từ statistics.csv, kiểm tới sai số làm tròn 0,0005 Mbps. Hình trong Word là các lát cắt có ghi rõ cấu hình để đọc rõ ở khổ A4; PNG đầy đủ ma trận vẫn ở `results/sprint4/official/processed/`. Cả hai đều chờ Hưng review; trang bìa tổng hợp còn chỗ điền nhóm/giảng viên theo danh sách chính thức.

Dựng lại từ gốc repo trong môi trường có python-docx và matplotlib (phiên bản dựng: python-docx 1.2.0, matplotlib 3.10.8):

```powershell
python scripts/build_final_report.py
```

Xuất PDF từ Word hoặc LibreOffice. Mục lục dùng số trang đã đối chiếu PDF, không phải trường tự cập nhật trong Word. Nếu sửa nội dung hoặc thay font/máy làm đổi phân trang, xuất PDF trước, rồi dùng PyMuPDF để cập nhật chỉ mục:

```powershell
python scripts/build_final_report.py --index-from-pdf
python scripts/build_final_report.py
```

Xuất lại PDF, đối chiếu mục lục; lặp nếu số trang thay đổi. Trong Word có thể thay mục lục tĩnh bằng mục lục tự động theo Heading 1/2 khi nhóm chỉnh sửa bản tổng hợp. Không dùng số trang cũ nếu đã đổi layout.

`verification.json` lưu hash bản giao và kết quả kiểm font, 54 dòng, 4 ảnh, số trang/mục lục. Đây là kiểm định dạng và đối chiếu nội dung, không thay review khoa học. `page-index.json` là chỉ mục trang cho lần dựng hiện tại.
