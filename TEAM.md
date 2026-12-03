# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `TranQuocTuanKhanh`
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): repo https://github.com/VictorUIT/K5-L3B-Track3-DAY19-TranQuocTuanKhanh-2A202603625-SyntheticDatasetLab (bắt đầu đọc từ [README.md](README.md))
- Task nhóm chọn: Text-to-SQL trên DB SQLite bán hàng sinh từ seed. Verifier chạy SQL của model và so kết quả với SQL tham chiếu trên 3 DB (1 DB model nhìn thấy, 2 DB ẩn).

## Thành viên

Nhóm một người.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Trần Quốc Tuấn Khanh | 2A202603625 | Environment, verifier, dataset và README |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

## TranQuocTuanKhanh-2A202603625

### Phần việc phụ trách

Làm cả hai phần.
- **Phần 1 (environment, verifier):** [sqlenv/db.py](sqlenv/db.py), [sqlenv/tasks.py](sqlenv/tasks.py), [sqlenv/env.py](sqlenv/env.py), [sqlenv/sandbox.py](sqlenv/sandbox.py), [sqlenv/verifier.py](sqlenv/verifier.py), [tests/redteam.py](tests/redteam.py), [scripts/check_reference.py](scripts/check_reference.py).
- **Phần 2 (sinh, chấm, lọc):** [scripts/generate.py](scripts/generate.py), [scripts/build_dataset.py](scripts/build_dataset.py), [scripts/probe_model.py](scripts/probe_model.py), [data/](data/), [README.md](README.md).

### Đóng góp cụ thể

- **Task:** 19 mẫu câu hỏi SQL (10 dễ, 9 khó: NULL, khoảng cách ngày, chia số nguyên, self-join, window function, aggregate có điều kiện) trên DB `customers` / `products` / `orders` sinh từ seed.
- **Verifier kiểm:**
  - SQL chỉ có một câu lệnh, read-only (authorizer chỉ cho SELECT), chạy trong 2s;
  - kết quả trùng với kết quả của SQL tham chiếu trên 3 DB: so số cột, so các dòng (theo thứ tự khi câu hỏi yêu cầu sắp xếp), số làm tròn 2 chữ số.
- **Ca đã thử lừa:** chép cứng đáp án lấy từ DB nhìn thấy (`SELECT 'tên', 123.4 UNION ALL ...`).
  - Nếu verifier chỉ chấm trên DB nhìn thấy thì 19/19 ca lọt.
  - Vá bằng 2 DB ẩn (cùng schema, khác dữ liệu): còn 0/19 ca lọt.
  - Còn sót 1/380 task có đáp án giống nhau trên cả 3 DB, nên với task đó chép cứng vẫn lọt.
  - Ngoài ra đã thử 27 ca khác (DROP/DELETE, 2 câu lệnh, thừa cột, sai thứ tự, timeout, chia số nguyên, `= NULL`...): verifier chấm đúng tất cả, tổng 28/28.
- **Dataset:** sinh 152 lượt (38 task × 4, qwen2.5:7b), PASS 98 / FAIL 54 (p = 0.645; mẫu dễ 0.787, mẫu khó 0.486). Giữ 51 mẫu PASS sau khi bỏ 47 SQL trùng; 12 cặp PASS/FAIL. Lý do loại: lỗi SQL 29, sai giá trị 12, sai số dòng 11, chỉ đúng trên DB nhìn thấy 2 (do `GROUP BY name` gộp khách trùng tên, không phải chép cứng). Đã sửa câu hỏi `referrer_other_city` sang trả về id vì hỏi tên bị mơ hồ khi trùng tên; 8 lượt của mẫu này được sinh lại, 8 lượt cũ lưu ở `runs/`.
- **AI coding assistant:** code và bản nháp README được viết cùng Claude Code; số liệu lấy từ output của các script (đã ghi trong README).

### Bằng chứng

- Các lệnh tính lại số liệu (không cần model):
  - `python tests/redteam.py --ablation` → 28/28 ca, và 19/19 so với 0/19 PASS khi chép cứng;
  - `python scripts/check_reference.py --n 380` → SQL tham chiếu PASS 380/380;
  - `python scripts/build_dataset.py` → chấm lại [data/attempts.jsonl](data/attempts.jsonl), in số sinh / số giữ / số loại, ghi vào [data/stats.json](data/stats.json).
- Log các lần chạy model: [runs/](runs/).
- Phần chưa chạy hoặc chạy dở:
  - Lần probe thứ hai trên 19 mẫu ([runs/probe_qwen2.5-7b_v2.txt](runs/probe_qwen2.5-7b_v2.txt)) bị dừng tay sau 8 lượt, vì lần sinh dataset đã đo pass rate trên cả 19 mẫu.
  - Chưa dùng bước `query` (khám phá DB) khi sinh dữ liệu: model chỉ nộp một lần.
