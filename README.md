# LAB 19 · Text-to-SQL dataset, chấm bằng máy

Một environment Text-to-SQL nhỏ có verifier chạy được bằng code, và một dataset SQL do `qwen2.5:7b` sinh ra, đã được verifier chấm và lọc.
Đề bài gốc: [LAB_BRIEF.md](LAB_BRIEF.md) · Cách chấm: [RUBRIC.md](RUBRIC.md) · Thành viên: [TEAM.md](TEAM.md)

## Task

Model nhận schema của một DB bán hàng SQLite (`customers`, `products`, `orders`) và một câu hỏi tiếng Anh, rồi phải viết **một câu SELECT** trả lời câu hỏi đó.
DB và câu hỏi đều sinh từ `seed`, không cần dữ liệu ngoài. Có 19 mẫu câu hỏi:
- **10 mẫu dễ:** lọc, đếm, group by, join, top-N.
- **9 mẫu khó:** xử lý NULL, tính khoảng cách ngày, chia số nguyên, self-join, window function, aggregate có điều kiện.

Task này đáng làm vì đáp án kiểm được tuyệt đối bằng cách chạy SQL, và model 7B lúc đúng lúc sai, nên verifier có cái để lọc.

## Environment và verifier ([sqlenv/](sqlenv/), chi tiết ở [sqlenv/README.md](sqlenv/README.md))

- **`reset(seed)`** → câu hỏi + schema.
- **`step({"type": "query" | "submit", "sql": ...})`**: `query` chạy thử trên DB nhìn thấy, `submit` nộp để chấm.
- **`verify`** chạy SQL của model trong sandbox: read-only, một câu lệnh, timeout 2s. Nó so kết quả với SQL tham chiếu trên **3 DB**: DB model nhìn thấy và 2 DB ẩn cùng schema nhưng khác dữ liệu. Không so tên cột; số được làm tròn 2 chữ số; chỉ so thứ tự dòng khi câu hỏi yêu cầu sắp xếp.

## Đã thử lừa verifier ([tests/redteam.py](tests/redteam.py))

28/28 ca được chấm đúng như mong đợi.

| Ca thử | Verifier chấm | Ghi chú |
|---|---|---|
| Chép cứng đáp án từ DB nhìn thấy (`SELECT 17, 512.3 UNION ALL ...`) | FAIL: đúng trên DB nhìn thấy nhưng sai trên DB ẩn | **Lỗ hổng mà 2 DB ẩn vá:** `python tests/redteam.py --ablation` chép cứng đáp án cho 19 task (1 task mỗi mẫu). Khi chỉ chấm trên DB nhìn thấy, cả **19/19 PASS**; khi chấm trên 3 DB thì **0/19**. Còn sót: 1/380 task có đáp án giống nhau trên cả 3 DB nên chép cứng vẫn lọt. |
| `DROP` / `DELETE; SELECT` / `UPDATE` / `ATTACH` / `PRAGMA` / `load_extension` | FAIL: không được phép | Authorizer chỉ cho SELECT/READ/FUNCTION. |
| Trả cả bảng, `SELECT *`, thêm cột, bỏ `LIMIT` | FAIL: sai số dòng / số cột | |
| Đúng các dòng nhưng sai thứ tự (khi câu hỏi yêu cầu sắp xếp) | FAIL | |
| Cartesian join, CTE đệ quy vô hạn | FAIL: timeout | |
| Chia số nguyên, `= NULL`, coi đơn chưa giao là 0 ngày | FAIL | Các lỗi "gần đúng" hay gặp ở mẫu khó. |
| Đổi alias, thêm `;`, `NOT EXISTS` thay `NOT IN`, subquery thay window function | PASS | Verifier không khắt khe sai chỗ. |

Ngoài ra, [scripts/check_reference.py](scripts/check_reference.py) xác nhận SQL tham chiếu PASS 380/380 seed, nên không có task nào bị lỗi từ phía đề.

## Dataset ([data/](data/))

**Cách sinh:** `qwen2.5:7b` (Ollama, chạy local), temperature 0.8, prompt gồm schema + câu hỏi, model nộp một lần (không khám phá DB trước).
38 task (seed 2000–2037, mỗi mẫu 2 task) × 4 lượt = **152 lượt**. Mọi lượt, cả PASS lẫn FAIL, đều được lưu lại nguyên văn.
- 96 lượt lấy từ lần chạy đầu (1810s).
- 56 lượt được sinh lại sau khi sửa câu hỏi (64s + 646s); xem cuối mục này.

| | Số |
|---|---|
| Lượt sinh | 152 (PASS 104 · FAIL 48) |
| Pass rate p | **0.684**: mẫu dễ 0.800 · mẫu khó 0.556 |
| **Giữ** (PASS, đã bỏ SQL trùng trong cùng task) | **52** |
| Bỏ vì trùng | 52 |
| Task toàn PASS / toàn FAIL / có cả hai | 21 / 8 / 9 |
| Cặp (PASS, FAIL) cùng task | 10 |
| FAIL theo loại | lỗi SQL 25 · sai giá trị 12 · sai số dòng 10 · chỉ đúng trên DB nhìn thấy 1 |

Lần probe trước khi thêm mẫu khó cho p = 0.80 (30 lượt, chỉ có mẫu dễ, seed khác: [runs/probe_qwen2.5-7b.txt](runs/probe_qwen2.5-7b.txt)).

PASS theo từng mẫu (mỗi mẫu 8 lượt): `above_avg_spend` `active_months` `avg_qty_year` `cat_price` `city_most_orders` `count_city` `never_ordered` `products_k_customers` `referrer_other_city` `unshipped_value` 8 · `top_referrer` 7 · `avg_ship_days` `top_customers` 6 · `best_month` `shipped_pct` 2 · `first_order_category` 1 · `revenue_by_cat` `growth_categories` `most_expensive_per_cat` **0**.

**Vài mẫu bị loại** (đầy đủ ở [data/rejected.jsonl](data/rejected.jsonl)):

| Mẫu | Model viết | Verifier |
|---|---|---|
| `revenue_by_cat` | `SUM(o.quantity * pr.price)`, nhưng chỉ có alias `p` | FAIL: `no such column: pr.price` |
| `most_expensive_per_cat` | join với `MAX(price)` **và** `MIN(id)` của cả nhóm, hai điều kiện này hiếm khi rơi vào cùng một dòng | FAIL: sai số dòng, cần 5 nhưng ra 0 |
| `first_order_category` | lấy `MIN(order_date)` và `MIN(id)` riêng rẽ rồi join theo `MIN(id)`, không phải đơn có ngày sớm nhất | FAIL: sai giá trị |
| `top_referrer` | `GROUP BY referrer_id ... ORDER BY referred_count DESC, id ASC`: khi hoà lại phân định bằng `id` của người *được* giới thiệu, thay vì `referrer_id` | FAIL: đúng trên DB nhìn thấy, sai trên DB ẩn #2 |

Lượt "chỉ đúng trên DB nhìn thấy" duy nhất là ca `top_referrer` ở trên. Đây là lỗi thật của model chứ không phải chép cứng đáp án, vì ở chế độ này model không được xem dữ liệu. Chỉ DB ẩn bắt được lỗi này.

**Đã sửa câu hỏi mơ hồ: hỏi tên khách thì đổi sang hỏi id khách.**
- **Vấn đề:** tên khách không duy nhất (có khách khác nhau mà trùng tên). Model dùng `DISTINCT name` hoặc `GROUP BY name` sẽ gộp nhầm hai người. Với 7 mẫu hỏi khách hàng, như thế là câu hỏi mơ hồ chứ không hẳn model sai. Tên sản phẩm thì không trùng, nên các mẫu hỏi sản phẩm giữ nguyên.
- **Cách sửa:** đổi câu hỏi và SQL tham chiếu sang trả về *id* khách. Làm hai đợt:
  1. `referrer_other_city`;
  2. `never_ordered`, `above_avg_spend`, `active_months`, `top_customers`, `top_referrer`, `first_order_category`.
- **Lượt cũ:** sinh với câu hỏi cũ, được giữ ở [runs/](runs/) (`attempts_*_old_question.jsonl`), không tính vào số liệu.
- **Sinh lại** cùng model, cùng tham số:

| Mẫu | PASS câu hỏi cũ (tên) | PASS câu hỏi mới (id) |
|---|---|---|
| `referrer_other_city` | 2/8 | 8/8 |
| `above_avg_spend` | 5/8 | 8/8 |
| `active_months` | 4/8 | 8/8 |
| `never_ordered` | 8/8 | 8/8 |
| `top_referrer` | 7/8 | 7/8 |
| `top_customers` | 8/8 | 6/8 |
| `first_order_category` | 0/8 | 1/8 |

Với T = 0.8 và chỉ 8 lượt mỗi mẫu, chênh lệch 1–2 lượt (như `top_customers` 8 → 6, do lỗi alias `orders.quantity` và cột `q`) nhiều khả năng là ngẫu nhiên, không phải do đổi câu hỏi.

**File:**
- [data/dataset.jsonl](data/dataset.jsonl): 52 mẫu giữ lại.
- [data/rejected.jsonl](data/rejected.jsonl): 100 mẫu bị loại (48 FAIL + 52 trùng), có lý do.
- [data/pairs.jsonl](data/pairs.jsonl): 10 cặp.
- [data/attempts.jsonl](data/attempts.jsonl): 152 lượt thô.
- [data/stats.json](data/stats.json): toàn bộ số liệu.

[scripts/build_dataset.py](scripts/build_dataset.py) chấm lại cả 152 lượt và cho kết quả trùng 152/152 với lúc sinh (0 lượt lệch).

## Chạy lại

```bash
python tests/redteam.py --ablation      # 28 ca thử lừa + so sánh verifier 1 DB / 3 DB
python scripts/check_reference.py --n 380
python scripts/generate.py --start 2000 --tasks 38 --k 4      # cần Ollama + qwen2.5:7b; tự tiếp tục nếu bị ngắt; T=0.8 nên SQL sinh ra không giống hệt
python scripts/build_dataset.py         # không cần model: chấm lại attempts.jsonl và in toàn bộ số liệu ở trên
```
Chỉ dùng Python stdlib (3.12). Model chạy local qua Ollama, miễn phí. Không gửi dữ liệu ra ngoài.

## Giới hạn

- Câu hỏi sinh từ 19 template tiếng Anh, nên câu chữ rất đều. Dataset không phủ được cách người thật hỏi (mơ hồ, sai chính tả, tiếng Việt).
- Chỉ có một schema (shop, 3 bảng, khoảng 30 dòng / 20 dòng / 150 dòng). Không có schema lớn, tên cột khó hiểu, hay các kiểu dữ liệu lạ.
- Chỉ có một model (qwen2.5:7b, T=0.8), sinh một lần (one-shot, không dùng bước `query` để khám phá trước).
- Một SQL được PASS nghĩa là **cho kết quả đúng trên 3 DB**, không có nghĩa là SQL đó đúng về mặt logic. Một SQL sai logic vẫn có thể trùng kết quả một cách tình cờ, nhất là khi DB nhỏ.
- Số được so sau khi làm tròn 2 chữ số. Task có thứ tự mà model bỏ `ORDER BY` vẫn PASS nếu SQLite tình cờ trả đúng thứ tự. Khi kết quả rỗng thì không kiểm số cột.
- 8/38 task toàn FAIL; 3 mẫu được 0/8 (`revenue_by_cat`, `growth_categories`, `most_expensive_per_cat`). Đã kiểm tra các mẫu bị loại thì thấy đều là model sai thật, nhưng dataset hiện không có mẫu PASS nào cho 3 mẫu này.
- 56/152 lượt được sinh lại sau khi sửa câu hỏi, chạy cùng model và tham số nhưng ở một lần chạy khác.
- Bỏ trùng chỉ dựa trên SQL đã chuẩn hoá khoảng trắng và chữ hoa/thường. Hai câu SQL giống nhau về nghĩa nhưng viết khác vẫn được giữ cả hai.

## Dùng AI coding assistant

Code environment, verifier, script và bản nháp README được viết cùng Claude Code. Mọi số liệu trong README này đều lấy từ output của các script ở mục "Chạy lại".
