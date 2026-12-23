# Dataset LAN và pipeline phân tích Sprint 4

Input do nhóm bàn giao qua `ET4230_BENCHMARK_FINAL.zip`. Chỉ chọn `benchmark/0d359eac-31ec-4af1-b65f-fab529391dd5/raw.csv`; `source/raw.csv` là bản sao nguyên byte. Không nối raw.csv con hoặc smoke. Chỉ chép thêm experiment.json, summary.json và 135 cặp repetition/environment manifests để kiểm chứng danh tính/cấu hình và makespan. Không chứa fixture 50 MB hoặc pcap. Metadata có IP LAN riêng, CPU/RAM như artifact đã bàn giao.

Từ gốc repo, Windows PowerShell:

```powershell
conda activate et4230
python -m pip install -r requirements.txt
python scripts/analyze_benchmark.py --source results/sprint4/official/source --output ../et4230-plots
python -m unittest discover -s tests -p test_benchmark_analysis.py -v
```

Input directory là chính experiment root chứa raw.csv/summary.json/experiment.json. Có thể trỏ trực tiếp tới thư mục experiment sau giải nén ZIP; không trỏ tới thư mục benchmark cha. Output phải nằm ngoài source. Script không sửa input và không tự xóa Server/storage. Validation thất bại trả exit khác 0 trước khi viết output mới; không dùng output cũ làm kết quả của một lần chạy lỗi.

| Artifact | Ý nghĩa |
| --- | --- |
| transfers.csv | 1.440 dòng từ root raw duy nhất, giữ run/session/environment/client IDs |
| statistics.csv / statistics.md | 54 nhóm, mean/median/sample SD trên SUCCESS, count và error rate; std là pooled transfers |
| repetitions.csv | 135 session × 3 loại upload/download/combined; per-repetition client-rate stats, verified bytes và goodput theo full makespan |
| upload-download.csv | 135 cặp repetition means upload/download và chênh download−upload |
| aggregate.csv | 27 nhóm, mean/median/std goodput combined qua R=5; mean/std makespan |
| summary-comparison.csv | 378 đối chiếu count/rate/statistic đều MATCH; tổng makespan còn được kiểm trực tiếp trong script |
| clients.png / chunk.png / size.png | So sánh có giữ các tham số còn lại, hai hướng; bar là sample SD của 5 repetition means, không CI |
| aggregate.png | Tổng verified upload+download bytes/full repetition makespan, mean±SD qua 5 session |
| [completion-time.png](processed/completion-time.png) | Thời gian cả phiên theo kích thước tệp, trung bình ± SD mẫu qua 5 phiên, đơn vị giây |
| [error-rate.png](processed/error-rate.png) | 27 cấu hình × 2 chiều, phần trăm và số lượt lỗi/tổng lượt |
| provenance.json | Hash input/script/output, phiên bản Python/Matplotlib và mọi run_id |

Tái lập CSV dùng Python standard library; vẽ cần Matplotlib. Phiên bản thực đã dùng ghi trong provenance; để tái tạo ảnh cùng môi trường dùng đúng phiên bản Matplotlib/fonts, vì backend/font có thể làm PNG khác byte dù điểm dữ liệu như nhau. Pin dependencies dự án trong requirements.txt; không sửa requirements runtime chỉ để khớp máy dựng ảnh. `.mpl-cache` là cache cục bộ, không commit.

Công thức goodput dùng makespan của cả mixed batch, có setup/prehash/barrier/cleanup. Không phải sum Mbps từng Client hoặc throughput một pha thuần upload/download. Mean các repetition ratios khác ratio gộp bytes/sum makespan; artifact hiện công bố cách thứ nhất. Không tự thêm CI hoặc kiểm định với giả định mọi transfer độc lập.

Nguồn thiết kế/runtime: main fc4d43f; [báo cáo kết quả](../../../report/sprint4/benchmark-results.md). Lệnh trên ghi kết quả vào thư mục bên cạnh repo để giữ nguyên bản đã lưu trong `processed/`.

### Khi chạy với dữ liệu có lỗi

Dòng FAILED trước khi bấm giờ hoặc bị bỏ qua phải ghi lý do, có thể để trống thời gian và không gán Mbps. Nếu có thời gian thì phải hữu hạn và không âm. Mẫu số tỷ lệ lỗi gồm các bản ghi theo kế hoạch, kể cả thao tác bị bỏ qua có ghi FAILED. Thiếu hẳn bản ghi làm phân tích dừng. Tốc độ chỉ tính trên lượt thành công. Không có mẫu thì để trống điểm, với một mẫu chỉ vẽ điểm. U và D ghi số phiên có dữ liệu khi thiếu mẫu. SD cần ít nhất hai phiên hợp lệ.

Git giữ LF cho CSV và Markdown đã xử lý, đồng thời bảo toàn từng byte trong thư mục source. So sánh hash sau khi xuất ở thư mục riêng, với cùng phiên bản thư viện và font.
