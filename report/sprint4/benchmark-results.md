# S4-04 — Kết quả benchmark LAN và diễn giải thống kê

Dữ liệu B01 được bàn giao trong `ET4230_BENCHMARK_FINAL.zip`. Nhóm dùng riêng dữ liệu của đợt đo LAN này cho các bảng và biểu đồ.

## 1. Dữ liệu, thiết kế và kiểm tra

Dùng duy nhất `benchmark/0d359eac-31ec-4af1-b65f-fab529391dd5/raw.csv` của ZIP. Bản sao byte gốc nằm ở [source/raw.csv](../../results/sprint4/official/source/raw.csv). Không nối raw con hoặc smoke. Experiment UUID: **0d359eac-31ec-4af1-b65f-fab529391dd5**; thời điểm raw bắt đầu 19/12/2026 04:29 UTC; mã hai phía `fc4d43f9a57c7f9530e5c67db4b98dcf6e535cda`, metadata ghi clean tree và `commit_check=MATCH`.

Ma trận 1/5/10 Client × 16/64/256 KiB Client buffer × 1/10/50 MB thập phân, upload và download, **5 session repetitions/config**. Server chunk giữ 64 KiB. Mỗi worker upload rồi download; các worker có thể ở khác hướng cùng lúc: đây là mixed workload, không phải hai pha thuần một chiều. Thứ tự batch cố định clients → chunk → filename → repetition.

Kết quả kiểm tra: **27 cấu hình, 54 nhóm cấu hình×hướng, 135 session, 1.440 run_id duy nhất; 1.440 SUCCESS, 0 FAILED, 0 invalid, 0 missing**, checksum flag đều true, byte count khớp, duration/Mbps finite và đúng công thức. Mỗi nhóm có n=5/25/50 transfer theo C=1/5/10, nhưng chỉ R=5 repetitions. Không gọi 50 transfer là 50 lần lặp độc lập. Pipeline kiểm metadata/UUID/run_mode, completeness và so [summary.json](../../results/sprint4/official/source/summary.json): mọi mean/median/sample std/error rate/count và tổng repetition makespan khớp trong tolerance 1e-9. [Bảng đối chiếu](../../results/sprint4/official/processed/summary-comparison.csv).

Checksum flag là kết quả verifier lúc truyền được lưu trong raw, không phải lần hash lại payload trong bước phân tích: ZIP không cần chứa file nhị phân nguồn/tải về. Manifest chứa fixture SHA-256 và liên kết run/session/environment. Hash artifact bảo vệ việc đối chiếu dữ liệu, không phải chứng thực từ xa quá trình Server.

## 2. Thiết bị và điều kiện

| Thuộc tính | Laptop Client | PC Server |
| --- | --- | --- |
| OS string nguyên bản | Windows-10-10.0.26200-SP0 | Windows-10-10.0.26300-SP0 |
| Python | 3.11.18 | 3.11.18 |
| CPU OS-visible | Intel64 Family 6 Model 126 Stepping 5 | Intel64 Family 6 Model 151 Stepping 5 |
| Logical CPU | 8 | 12 |
| RAM bytes (~GiB) | 16.934.588.416 (~15,77) | 34.164.097.024 (~31,82) |
| Kết nối theo metadata | Wi-Fi | Ethernet |
| IP socket / port | 192.168.1.215 | 192.168.1.115:5000 |
| Buffer ứng dụng | 16/64/256 KiB | 64 KiB cố định |

Nguồn: [experiment](../../results/sprint4/official/source/experiment.json) và các environment/repetition manifests cùng thư mục. Client IP trong experiment là `unknown`, còn environment và worker socket ghi 192.168.1.215; không tự sửa metadata gốc. OS string không tự suy thành tên thương mại Windows. Không có model ổ đĩa, RSSI/band/channel/AP/link speed, CPU/disk counters, cache-reset log hay pcap đủ để xác nhận bottleneck vật lý. Giá trị CPU/RAM là OS-visible theo collector.

## 3. Chỉ số và cửa sổ thời gian

**Per-client application throughput**: `8 × file_size_bytes / (1.000.000 × transfer_time_s)` Mbps. Timer Client từ trước request đến completion, kiểm checksum và rename download. Không gồm source prehash upload, setup connection, start barrier, metadata và CSV. Không tương đương MB/s, wire rate, hoặc tốc độ ghi đĩa bền vững.

[statistics.csv](../../results/sprint4/official/processed/statistics.csv) tính mean, median và **sample standard deviation (ddof=1)** trên SUCCESS hợp lệ từng cấu hình×hướng; [bảng đầy đủ 54 dòng](../../results/sprint4/official/processed/statistics.md). Error rate = FAILED/recorded attempted, giữ failure trong mẫu số; invalid evidence làm pipeline dừng, không âm thầm bỏ dòng. Missing báo riêng và cũng làm pipeline dừng. Error rate quan sát ở mọi nhóm là **0%**, không chứng minh xác suất lỗi bằng 0 ngoài lần đo này.

Worker cùng session chia sẻ mạng/Server nên phụ thuộc nhau. Biểu đồ vẽ mean của 5 **repetition means**, error bar là sample SD giữa 5 repetition means, **không phải CI**, không dùng pooled transfer std làm sai số giữa các lần chạy. Vì dataset đầy đủ và cùng số worker mỗi repetition, mean hai cách bằng nhau; std hai cách khác nhau. [repetitions.csv](../../results/sprint4/official/processed/repetitions.csv) chứa cả hai hướng và combined, session/environment UUID; [transfers.csv](../../results/sprint4/official/processed/transfers.csv) giữ từng run_id/client_id. Client-01 ở session khác không mặc định là cùng một thiết bị độc lập.

**Combined verified batch goodput** mỗi repetition = `8 × tổng byte SUCCESS upload+download / (1.000.000 × makespan_s)`. Makespan lấy từ repetition.json, từ trước tạo worker pool tới cleanup; có connect, prehash, barrier, hai hướng và worker cleanup. Không cộng các Mbps riêng có cửa sổ khác nhau. Chia riêng upload/download bytes cho cùng makespan chỉ là đóng góp theo hướng trong mixed batch, không phải throughput pha thuần upload/download. Không cộng lặp makespan hai hướng. [aggregate.csv](../../results/sprint4/official/processed/aggregate.csv) tính thống kê combined qua R=5.

`summary.total_wall_clock_s = 952,9997212 s` là thời gian toàn experiment theo runner, rộng hơn tổng các cửa sổ transfer; không dùng nó thay makespan từng config hoặc suy active per-direction window từ timestamp không đầy đủ. Tất cả cửa sổ đo là phía Client; không so perf_counter giữa hai máy.

## 4. Kết quả chính

Bảng dưới trích file **50 MB**, Mean ± pooled transfer sample SD, Mbps; median và toàn bộ cấu hình ở bảng 54 dòng. Mỗi ô U/D có n=5/25/50 theo số Client; R=5, error rate=0%.

| C | KiB | Upload mean ± std | Download mean ± std | Combined goodput mean (Mbps) | Makespan mean (s) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 16 | 141,062 ± 5,032 | 182,048 ± 2,663 | 155,893 | 5,134 |
| 1 | 64 | 184,452 ± 17,230 | 181,470 ± 3,123 | 176,577 | 4,539 |
| 1 | 256 | 270,588 ± 11,906 | 183,333 ± 4,791 | 212,761 | 3,761 |
| 5 | 16 | 53,465 ± 2,190 | 47,841 ± 1,447 | 248,264 | 16,117 |
| 5 | 64 | 56,653 ± 1,789 | 46,319 ± 5,723 | 250,460 | 16,067 |
| 5 | 256 | 60,554 ± 6,936 | 50,267 ± 2,387 | 266,886 | 15,015 |
| 10 | 16 | 28,906 ± 0,890 | 22,384 ± 1,063 | 248,648 | 32,195 |
| 10 | 64 | 29,409 ± 1,237 | 22,431 ± 0,820 | 251,484 | 31,837 |
| 10 | 256 | 31,422 ± 4,207 | 23,819 ± 1,591 | 262,615 | 30,555 |

Ví dụ ở 10 Client, 256 KiB và 50 MB, SD tải lên trong bảng là 4,207 Mbps tính từ 50 lượt. Thanh sai số là 2,787 Mbps tính từ 5 trung bình phiên. Mỗi phiên có 10 lượt cùng chia sẻ tài nguyên. Không dùng giả định 720 lượt mỗi chiều độc lập để công bố cận lỗi.

Mỗi worker dùng tên tệp riêng. Thí nghiệm chưa đo nhiều người cùng tải một tệp. Máy chủ khóa độc quyền theo tên cả khi đọc nên yêu cầu trùng có thể nhận FILE_BUSY. Khi hết suất, đường trả SERVER_BUSY chạy trong vòng nhận kết nối, có thể làm chậm việc tiếp nhận yêu cầu tiếp theo. B01 không đo độ trễ từ chối này.

### Số Client

![Ảnh hưởng số Client](../../results/sprint4/official/processed/clients.png)

**Hình 1.** Per-client throughput theo C, giữ file size/chunk cố định ở mỗi panel; tách upload/download. Đơn vị Mbps; điểm=mean của R=5 repetition means, bar=sample SD giữa repetitions; n transfer/hướng=5/25/50, không failure/missing. Nguồn: experiment UUID ở mục 1 → repetitions.csv → run_id trong transfers.csv; input/output hashes và script hash ở provenance.json.

Với 50 MB/256 KiB, tăng 1→5→10 Client làm upload mỗi Client giảm 270,588→60,554→31,422 Mbps, download giảm 183,333→50,267→23,819 Mbps. Nhiều kết nối chia sẻ tài nguyên, không nhân băng thông mỗi Client. Tổng lượng byte batch cũng tăng theo C, nên makespan tăng không tự chứng minh Server xử lý tuần tự.

### Chunk size

![Ảnh hưởng chunk](../../results/sprint4/official/processed/chunk.png)

**Hình 2.** Client buffer 16/64/256 KiB, Server cố định 64 KiB; cùng định nghĩa điểm/error bar/n/provenance như Hình 1. Panel giữ C và size; không trộn các kích thước file thành một mean.

Một Client/50 MB: upload 256 KiB đạt 270,588 so với 141,062 Mbps ở 16 KiB (tăng khoảng 91,8%). Download cùng cấu hình gần 181–183 Mbps, không có lợi ích lớn tương tự. Ở 5/10 Client, lợi ích upload của chunk lớn nhỏ hơn về mức tuyệt đối. Giảm số syscall/vòng lặp là cơ chế khả dĩ, chưa được profile để xác nhận nhân quả; không khẳng định chunk lớn luôn tốt nhất cho mọi môi trường.

| Chiều | Bên gửi | Bên nhận và bước lưu trong thời gian đo |
| --- | --- | --- |
| Tải lên | Laptop đọc và gửi tối đa 16, 64 hoặc 256 KiB mỗi vòng sau khi băm nguồn | PC nhận với bộ đệm 64 KiB, băm, ghi tạm và thay tệp trước khi xác nhận |
| Tải xuống | PC gửi tối đa 64 KiB mỗi vòng | Laptop đổi giới hạn nhận, băm, ghi tệp tạm và đổi tên trước khi kết thúc phép đo |

Việc thay bộ đệm Client tác động tới bên gửi khi tải lên và bên nhận khi tải xuống. TCP có thể trả về ít byte hơn mức yêu cầu. Hai chiều còn khác nơi ghi đĩa và hướng Wi-Fi. Với 10 MB và một Client, ba tốc độ tải xuống là 180,76, 178,95 và 168,04 Mbps. Chưa có cơ sở suy ra trần 182 Mbps cho mọi cỡ tệp. Có thể kiểm tra bằng phép đo mạng riêng theo hai hướng, đồng thời theo dõi CPU và ổ đĩa.

### File size và hướng truyền

![Ảnh hưởng file size và hai hướng](../../results/sprint4/official/processed/size.png)

**Hình 3.** File 1/10/50 MB thập phân, panel giữ C/chunk; upload/download trên cùng trục Mbps. Điểm và bar theo R=5 như Hình 1; đầy đủ 54 nhóm, 0% lỗi quan sát. Mỗi hình có thể tạo lại bằng một lệnh ở mục 6.

Một Client/256 KiB, upload tăng 181,993→251,526→270,588 Mbps khi file tăng 1→10→50 MB: phù hợp với việc overhead cố định bị phân bổ trên nhiều byte hơn. Đây là quan sát, không tách được ảnh hưởng cache và thứ tự. Nhóm 1 Client/64 KiB/1 MB download có mean 96,648, median 86,034, std 38,256 Mbps (CV khoảng 39,6%), cho thấy file nhỏ có biến động tương đối lớn; không xóa lượt chậm như outlier khi chưa có quy tắc định trước.

Upload không luôn chậm hơn download: 1 Client/16 KiB/50 MB, download 182,048 > upload 141,062; 1 Client/256 KiB/50 MB thì upload 270,588 > download 183,333. Ở 5/10 Client và 50 MB, upload mean cao hơn download ở cả ba chunk. [upload-download.csv](../../results/sprint4/official/processed/upload-download.csv) lưu paired repetition means và chênh download−upload, tránh ghép nhầm session. Các khác biệt mô tả workload hiện tại, không phải thử nghiệm thuần một chiều độc lập.

### Throughput tổng và cấu hình phù hợp

![Combined goodput theo Client](../../results/sprint4/official/processed/aggregate.png)

**Hình 4.** Tổng verified bytes hai chiều / full repetition makespan; mean ± sample SD qua 5 repetitions; panel theo size, đường theo chunk. Nguồn aggregate.csv và repetition manifests; đây là combined application goodput, không đối chiếu trực tiếp với tốc độ NIC một chiều.

Ở 1 MB, một Client và 64 KiB, thông lượng tổng trung bình là 53,56 Mbps. Với từng phiên, lấy tổng hai thời lượng truyền liên tiếp chia cho thời gian phiên, rồi lấy trung bình năm tỷ lệ. Kết quả là 48,12%, so với 82,18% ở 16 KiB và 80,87% ở 256 KiB. Phần ngoài hai lượt trung bình khoảng 0,167 giây ở 64 KiB. Chưa đo riêng từng bước chuẩn bị và thu dọn. Chỉ cộng thời lượng như vậy khi hai lượt nối tiếp, tránh đếm trùng khi nhiều Client chồng lấn.

Với 50 MB/256 KiB, combined goodput tăng 212,761→266,886 Mbps khi C=1→5, nhưng C=10 đạt 262,615 Mbps, thấp hơn C=5 khoảng 1,6%; makespan tương ứng 3,761/15,015/30,555 s cho khối lượng tăng theo C. Ở 16/64 KiB, combined cũng gần plateau quanh 249–251 Mbps giữa 5 và 10 Client. Khi tăng từ 5 lên 10 kết nối, trung bình giảm 4,271 Mbps nhưng trung vị tăng từ 269,101 lên 270,764 Mbps. Độ lệch chuẩn mẫu giữa các phiên lần lượt là 12,526 và 15,528 Mbps. Với 5 phiên mỗi cấu hình, dữ liệu chưa cho thấy lợi thế rõ ràng của một trong hai mức tải.

Giữ tổng lượng dữ liệu ở 100 MB hai chiều và bộ đệm 256 KiB, một kết nối truyền tệp 50 MB mất trung bình 3,761 giây. Năm kết nối cùng laptop, mỗi kết nối truyền tệp 10 MB, mất 3,003 giây cho cả phiên. Thời gian giảm 20,2% nhưng kích thước từng tệp cũng thay đổi. Cần giữ nguyên danh sách tệp để tách riêng tác động của số kết nối.

### Thời gian hoàn thành theo kích thước tệp

![Thời gian cả phiên](../../results/sprint4/official/processed/completion-time.png)

**Hình 5.** Mỗi điểm là thời gian hoàn thành trung bình của 5 phiên từ khi chuẩn bị luồng đến khi dọn dẹp xong, tính bằng giây. Thanh sai số biểu diễn ±1 độ lệch chuẩn mẫu giữa 5 phiên. Trục dọc có thang riêng cho từng mức số kết nối. Nguồn [aggregate.csv](../../results/sprint4/official/processed/aggregate.csv), hai cột `makespan_mean_s` và `makespan_std_s` của B01.

Với 5 kết nối và bộ đệm 256 KiB, thời gian trung bình tăng từ 0,369 giây cho tệp 1 MB lên 3,003 giây cho 10 MB và 15,015 giây cho 50 MB. Khi kích thước mỗi tệp tăng từ 10 lên 50 MB, thời gian tăng gần 5 lần. Mỗi phiên gồm cả tải lên và tải xuống. Mỗi kết nối xử lý một tệp riêng.

### Tỷ lệ lỗi theo kịch bản

![Tỷ lệ lỗi theo cấu hình và hướng](../../results/sprint4/official/processed/error-rate.png)

**Hình 6.** Mỗi ô thể hiện 100 × số lượt FAILED / tổng lượt đã ghi của một cấu hình và chiều truyền qua 5 phiên. Số trong ngoặc là tử số và mẫu số thực tế từ [statistics.csv](../../results/sprint4/official/processed/statistics.csv). Không áp dụng thanh sai số cho các tỷ lệ quan sát này.

Cả 27 cấu hình đều có 0 lỗi ở từng chiều. Với 1, 5 và 10 kết nối, mỗi ô lần lượt ghi nhận 0/5, 0/25 và 0/50. Các mẫu có độ lớn khác nhau và cùng chia sẻ tài nguyên trong phiên. Kết quả chưa đủ để xếp hạng độ tin cậy giữa các cấu hình.

## 5. Biến động, điểm nghẽn và giới hạn

Plateau tổng và giảm throughput mỗi Client phù hợp với một tài nguyên chia sẻ bị giới hạn: Wi-Fi/AP airtime, đường mạng, xử lý hash/CPU, I/O đĩa hoặc scheduling. Không có counters/profile/pcap để chọn một nguyên nhân đã được chứng minh. TCP congestion/flow control và OS buffering cũng có thể góp phần.

Prehash upload có thể làm ấm cache, download sau upload có thể đọc page cache. Thứ tự chạy không random khiến chunk/C/size chịu drift theo thời gian; không có bằng chứng cold-cache/reset disk. Không coi đổi thư mục storage là flush cache. Thời gian gồm I/O/hash ứng dụng nhưng không fsync: SUCCESS không bảo đảm dữ liệu bền vững sau mất điện.

Một laptop tạo nhiều socket vẫn dùng chung NIC; khác 5/10 laptop Wi-Fi. Chỉ một cặp máy, một LAN/batch, R=5; không đủ khái quát cho mạng khác. Error rate 0% trong 1.440 lượt là kết quả quan sát, không phải bảo đảm không lỗi. Metadata mạng/commit là dữ liệu do vận hành thu, không attestation. Các log Windows chức năng trong PR #20 vẫn giữ cả lần fail; không cộng số test hoặc smoke vào n benchmark.

## 6. Tái lập và review

[Hướng dẫn chạy pipeline và mô tả artifacts](../../results/sprint4/official/README.md). Một lệnh từ gốc checkout sau khi cài dependencies:

```powershell
conda activate et4230
python scripts/analyze_benchmark.py --source results/sprint4/official/source --output ../et4230-plots
```

[provenance.json](../../results/sprint4/official/processed/provenance.json) liên kết script/input/output SHA-256 và toàn bộ run_id; [script](../../scripts/analyze_benchmark.py) đọc duy nhất root raw. Manifest con chỉ cung cấp metadata/makespan; descendant CSV không được đọc. Không sửa raw/summary để tạo khớp; mismatch, invalid, duplicate hoặc missing làm exit nonzero.

Khi chạy lại bằng Python 3.11.18 và Matplotlib 3.10.7 trên Linux, cả 273 tệp đầu vào và 13 tệp đầu ra đều khớp mã SHA-256 trong `provenance.json`. Xem thêm [bộ ôn bảo vệ](../defense/README.md).

Bản Word/PDF để đọc và ghép báo cáo: [final/README.md](final/README.md). Nội dung được dựng từ cùng processed CSV, có phụ lục 54 nhóm và hình rút gọn theo cấu hình đã ghi; không thêm raw hoặc số đo mới.

[Đối chiếu nhật ký từng luồng](../../results/sprint4/official/worker-audit.txt) xác nhận 720 cặp CSV/JSON khớp với 1.440 lượt truyền. [Mã kiểm tra](../../scripts/audit_worker_evidence.py) chỉ đối chiếu với ZIP, không thêm mẫu vào thống kê.
