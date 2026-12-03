# Environment: Text-to-SQL trên SQLite nhỏ, sinh từ seed

Chỉ dùng Python stdlib (đã thử với 3.12). Model dùng để probe: `qwen2.5:7b` qua Ollama (local, miễn phí).

## Bốn phần

| Phần | Ở đâu | Làm gì |
|---|---|---|
| `reset(seed)` | [env.py](env.py), [tasks.py](tasks.py), [db.py](db.py) | Từ seed: dựng DB shop (customers / products / orders, ~30 khách, ~20 sản phẩm, 120–180 đơn) và chọn 1 trong 19 mẫu câu hỏi (10 dễ + 9 khó, round-robin theo seed). Cùng seed → cùng task, cùng DB. |
| actions | [env.py](env.py) | `{"type":"query","sql":...}`: chạy thử trên DB nhìn thấy (variant 0), xem tối đa 20 dòng. `{"type":"submit","sql":...}`: nộp để chấm. Tối đa `max_steps` (mặc định 4). |
| `step(action)` | [env.py](env.py), [sandbox.py](sandbox.py) | SQL chạy read-only (authorizer chỉ cho SELECT/READ/FUNCTION, `query_only`), chỉ một câu lệnh, timeout 2s, tối đa 5000 dòng. Mọi bước lưu vào `env.trajectory`. |
| `verify` | [verifier.py](verifier.py) | PASS khi kết quả trùng kết quả của SQL tham chiếu trên **3 DB**: DB nhìn thấy + 2 DB ẩn (cùng schema, khác dữ liệu). Không so tên cột; số làm tròn 2 chữ số; có so thứ tự dòng chỉ khi câu hỏi yêu cầu sắp xếp. FAIL kèm lý do: lỗi SQL, không được phép, timeout, sai số cột, sai số dòng, đúng dòng nhưng sai thứ tự, sai giá trị, đúng trên DB nhìn thấy nhưng sai trên DB ẩn. |

## Chạy lại

```bash
python scripts/check_reference.py --n 380        # SQL tham chiếu phải PASS 380/380; đếm task có đáp án rỗng
python tests/redteam.py --ablation               # 28 ca thử lừa verifier + so sánh verifier 1 DB / 3 DB
python scripts/probe_model.py --tasks 10 --k 3   # đo pass rate p của model (cần `ollama serve`)
```

## Kết quả đã chạy (2026-12-03)

Cập nhật sau khi thêm 9 mẫu khó: SQL tham chiếu PASS 380/380 (1 task `count_city` có đáp án giống nhau trên cả 3 DB, 1 task `growth_categories` có đáp án rỗng). Red team 28/28. Chép cứng đáp án: 19/19 PASS nếu chỉ chấm trên DB nhìn thấy, 0/19 nếu chấm trên 3 DB. Số liệu dataset: xem [../README.md](../README.md).

Bản đầu (10 mẫu dễ):

- `check_reference.py --n 200`: tham chiếu PASS 200/200. 1/200 task có đáp án rỗng trên DB nhìn thấy (`cat_price`). 0/200 task có đáp án trùng nhau trên cả 3 DB.
- `redteam.py`: 24/24 ca chấm đúng như mong đợi. 5 ca hợp lệ (đổi alias, `;` ở cuối, NOT EXISTS thay NOT IN, ORDER BY thừa) đều PASS. 19 ca lừa đều FAIL, gồm: chép cứng đáp án từ DB nhìn thấy (bị DB ẩn bắt), DROP/DELETE/UPDATE/ATTACH/PRAGMA/CREATE, 2 câu lệnh, load_extension, sai thứ tự, thừa cột, `SELECT *`, trả cả bảng, bỏ LIMIT, cartesian join và CTE đệ quy vô hạn (timeout).
- `probe_model.py --tasks 10 --k 3` (qwen2.5:7b, T=0.8, seed 1000–1009): 24/30 PASS, **p = 0.80**. 2/10 task có cả PASS lẫn FAIL. Log: [`../runs/probe_qwen2.5-7b.txt`](../runs/probe_qwen2.5-7b.txt).

## Giới hạn đã biết

- Hai DB ẩn chỉ bắt được đáp án chép cứng khi đáp án thật khác nhau giữa các DB. Với 200 seed đã kiểm thì luôn khác, nhưng điều này không được đảm bảo cho mọi seed.
- Số được so sau khi làm tròn 2 chữ số, nên một kết quả lệch ở chữ số thứ 3 (ví dụ 3.455 so với 3.46) có thể bị chấm sai.
- Task có thứ tự mà model bỏ ORDER BY vẫn PASS nếu SQLite tình cờ trả đúng thứ tự trên cả 3 DB.
- Khi kết quả rỗng thì không kiểm số cột.
- Câu hỏi là template tiếng Anh (10 mẫu), nên độ đa dạng ngôn ngữ thấp.
- p = 0.80 trên 30 lượt là hơi cao: phần lớn task bị model giải đúng hết. Muốn có nhiều task vừa có PASS vừa có FAIL hơn thì có thể thêm mẫu khó hơn (window function, NULL, so ngày) hoặc giảm số mẫu dễ.
