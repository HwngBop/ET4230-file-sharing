# Sprint 3 loopback smoke samples

Đo thật ngày 28/11/2026 trên Linux, Python 3.11.17, production Client/Server từ main `fdafef1` cộng runner mới trong working tree. `working_tree_dirty=true` và commit trong metadata phản ánh đúng trạng thái lúc đo; không phải bản release đã review.

SHA-256 của `scripts/run_benchmark.py` lúc đo:

```text
9b3de0857fb0aa031c70a9c2a4507818c954617cba2026baa543133852c3f63d
```

`matrix-smoke.json` ghi chín batch độc lập: 1/5/10 Client × 16/64/256 KiB, mỗi batch có ba fixture 1.000.000/10.000.000/50.000.000 byte và **một repetition**, upload + download. Tổng 288 transfers, tất cả SUCCESS/checksum hợp lệ; exit code từng batch bằng 0. Server chunk giữ cố định 65.536 byte. Mỗi batch dùng production Server mới và storage tạm riêng; việc dọn thư mục tạm thuộc harness kiểm thử, runner không xóa dữ liệu Server.

`raw.csv`, `environment.json`, `repetition.json` là bản sao nguyên vẹn của **một repetition 1 Client, chunk 65.536 byte, file 1 MB**. `experiment.json` là manifest của batch chứa repetition đó và do đó còn liệt kê file 10/50 MB. Đây là trích đoạn, không phải toàn bộ raw CSV của chín batch. Không sửa giá trị đo hoặc sao chép dòng để bổ sung repetitions.

Fixture smoke là dãy byte 0..255 lặp lại, cắt đúng kích thước; SHA-256 lưu trong manifest. Có thể tạo lại trên thư mục trống bằng Python:

```python
from pathlib import Path
root = Path('client_data/s3-smoke')
root.mkdir(parents=True, exist_ok=True)
for size in (1_000_000, 10_000_000, 50_000_000):
    with (root / f'test_{size // 1_000_000}MB.bin').open('xb') as stream:
        remaining = size
        block = bytes(range(256)) * 4096
        while remaining:
            data = block[:min(len(block), remaining)]
            stream.write(data)
            remaining -= len(data)
```

Chạy theo runbook, dùng host `127.0.0.1`, network-type `loopback`, metadata thu từ Server loopback, `--repeats 1`, mỗi batch chọn một num-clients và một chunk. Để tái lập phép đo chính thức trên LAN, dùng generator chuẩn của repo và ít nhất 5 repetitions; không so sánh trực tiếp tốc độ smoke này với LAN.

**Giới hạn:** loopback smoke only; không phải nghiệm thu Windows, Wi-Fi/Ethernet hai máy, hay benchmark chính thức. API S3 và ý nghĩa cấu hình chunk hai phía vẫn cần nhóm review. Không có file nhị phân lớn hoặc pcap trong sample.
