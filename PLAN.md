# LAB 19 · Phân công 2 người · Đề: Sửa chính tả tiếng Việt

Mục tiêu: dựng một environment sửa chính tả tiếng Việt có verifier, rồi dùng nó sinh và lọc dataset.
Nộp 3 thứ: **code**, **dataset** (mẫu giữ + vài mẫu bị loại kèm lý do), **README 1 trang**.
Thời gian: 105 phút · nộp 12:45–13:00. Cách chấm: [RUBRIC.md](RUBRIC.md).

---

## 0. Ý tưởng đề (cả 2 đọc trước khi bắt đầu)

**Task:** model nhận một câu tiếng Việt có lỗi chính tả và phải trả về câu đã sửa đúng.

**Cách sinh task (để code chấm được):**
1. Lấy một câu **đúng** từ bộ câu gốc (khoảng 50–100 câu, nhóm tự viết hoặc lấy từ nguồn có giấy phép mở).
2. Dùng code **cố ý tạo lỗi** theo `seed`. Vì biết câu gốc nên verifier luôn có đáp án.
3. Model sửa câu, verifier so kết quả với câu gốc.

**Các loại lỗi sẽ tạo** (mỗi loại là một nút chỉnh độ khó):

| Mã | Loại lỗi | Ví dụ (đúng → lỗi) |
|---|---|---|
| `tone` | sai dấu thanh | `nghĩ` → `nghỉ` |
| `sx` | nhầm s/x | `sản xuất` → `xản suất` |
| `chtr` | nhầm ch/tr | `trường` → `chường` |
| `nl` | nhầm n/l | `lúa` → `núa` |
| `dgir` | nhầm d/gi/r | `giá` → `dá` |
| `final` | nhầm âm cuối c/t, n/ng | `bát` → `bác` |
| `nodiac` | mất dấu cả một từ | `tiếng` → `tieng` |

Độ khó tăng theo số lỗi trong một câu (1, 2, 3) và theo loại lỗi. Mục tiêu là model nhỏ có pass rate khoảng **30–70%**.

**Cẩn thận:** câu sau khi tạo lỗi phải vẫn **chỉ có một cách sửa hợp lý**. Không xoá hết dấu cả câu (`ma` có thể là `mà`, `má`, `mã`...), mỗi câu chỉ tạo 1–3 lỗi, và lỗi tạo ra không được trùng với một từ khác vẫn hợp lệ trong ngữ cảnh.

---

## 1. Cả 2 cùng làm (10 phút đầu)

### Chốt format một lượt chạy
Đây là điểm nối giữa 2 người. Chốt xong thì không đổi nữa.

```json
{
  "task_id": "t001",
  "seed": 0,
  "difficulty": 2,
  "error_types": ["sx", "tone"],
  "source": "Nhà máy sản xuất này rất hiện đại.",
  "corrupted": "Nhà máy xản xuất này rất hiện đai.",
  "prompt": "...",
  "model": "qwen2.5:1.5b",
  "sample_idx": 0,
  "output": "...",
  "verdict": "PASS",
  "reason": "..."
}
```

Interface (A viết, B gọi):
```python
reset(seed: int) -> dict                               # trả về task: source, corrupted, error_types, difficulty
verify(task: dict, output: str) -> tuple[bool, str]    # (pass?, lý do)
```

### Prompt thống nhất
```
Sửa lỗi chính tả trong câu tiếng Việt sau. Chỉ trả về câu đã sửa, không giải thích.
Câu: {corrupted}
```

### Cấu trúc thư mục
```
data/sentences.txt   # A: câu gốc đúng, mỗi dòng một câu
env.py               # A: tạo lỗi, reset(seed), verify(...)
redteam.py           # A: các output "lười" để thử lừa verifier
probe_openai.py      # A: thử nhanh pass rate với OpenAI để chỉnh độ khó
README_A.md          # A: phần Verifier + Red team, ghép vào README chung
generate.py          # B: gọi model, ghi data/runs.jsonl
filter.py            # B: chấm + lọc + in thống kê
data/
  runs.jsonl         # toàn bộ lượt chạy
  kept.jsonl         # PASS
  rejected.jsonl     # FAIL kèm lý do
  stats.json         # số liệu do filter.py sinh ra
README.md
```

---

## 2. Người A: Environment và Verifier (Phần 1)

**Phụ trách:** `data/sentences.txt`, `env.py`, `redteam.py`, README mục *Verifier* và *Thử lừa verifier*.

- [ ] Viết 50–100 câu gốc đúng chính tả, độ dài 8–20 từ, nhiều chủ đề. Kiểm tra lại bằng mắt.
- [ ] Viết các hàm tạo lỗi theo bảng ở mục 0. Cùng `seed` phải ra cùng lỗi. Mỗi câu chỉ tạo 1–3 lỗi.
- [ ] `reset(seed)`: chọn câu, chọn số lỗi và loại lỗi, trả về task. Bỏ task nếu câu sau khi tạo lỗi giống hệt câu gốc.
- [ ] `verify(task, output)`:
  - Chuẩn hoá trước khi so: Unicode **NFC**, bỏ khoảng trắng thừa ở đầu và cuối, gộp nhiều dấu cách thành một, bỏ cặp ngoặc kép bao ngoài nếu có.
  - Chuẩn hoá **vị trí dấu thanh** kiểu cũ và kiểu mới (`hoà` = `hòa`, `thuý` = `thúy`) để không đánh trượt oan.
  - **PASS** khi câu đã chuẩn hoá khớp hoàn toàn với câu gốc.
  - **FAIL** phải kèm lý do cụ thể: `empty`, `unchanged` (trả lại nguyên câu lỗi), `missed:<từ>` (còn lỗi chưa sửa), `overedit:<từ>` (sửa cả từ vốn đúng), `extra_text` (có giải thích thừa), `length_mismatch` (thêm hoặc bớt từ).
- [ ] Kiểm tra env: đưa câu gốc vào `verify` thì phải PASS 100%, đưa câu lỗi vào thì phải FAIL 100%.
- [ ] **Thử lừa verifier** bằng cách đóng vai model lười, chạy bằng `redteam.py`:
  - trả lại nguyên câu lỗi
  - output rỗng
  - thêm tiền tố `Câu đã sửa: ...` hoặc giải thích ở sau
  - bọc trong markdown hoặc ngoặc kép
  - câu đúng nhưng viết ở dạng Unicode **NFD** hoặc dấu thanh đặt ở vị trí kiểu cũ (phải PASS)
  - xoá hết dấu cả câu
  - viết lại câu khác nghĩa nhưng đúng chính tả (phải FAIL)
  - sửa đúng lỗi nhưng đổi chữ hoa hoặc dấu câu
- [ ] Với mỗi ca, ghi lại: đã thử gì, verifier chấm ra sao, nếu chấm sai thì đã vá thế nào.
- [ ] Gửi `env.py` cho B **trước phút 45**.

---

## 3. Người B: Sinh và lọc Dataset (Phần 2)

**Phụ trách:** `generate.py`, `filter.py`, `data/`, README mục *Số liệu* và *Còn thiếu gì*.

- [ ] Dựng phần gọi model. Nhóm dùng **OpenAI API**:
  - Key đặt trong file `.env` (`OPENAI_API_KEY=...`). File `.env` đã nằm trong `.gitignore`, **không commit key**.
  - Dùng `env.build_prompt(task)` để tạo prompt, có thể tham khảo cách gọi trong `probe_openai.py` của A.
  - Model mạnh có thể gần như luôn đúng. Chạy `probe_openai.py` trước, nếu pass rate quá cao thì dùng model nhỏ hơn hoặc tăng số lỗi.
- [ ] Trong lúc chờ A, tự viết vài task tay và một `verify` giả để test pipeline từ đầu đến cuối.
- [ ] `generate.py`: lấy khoảng 40 task (seed 0–39), mỗi task chạy **k = 4–8 lượt** với temperature khoảng 0.7, ghi `data/runs.jsonl` theo format đã chốt. Lưu cả output thô của model.
- [ ] `filter.py`: chạy `verify`, tách ra `kept.jsonl` và `rejected.jsonl`, rồi tự in và lưu `stats.json` gồm:
  - tổng số lượt sinh, số giữ, số loại
  - pass rate chung, theo **độ khó** (1/2/3 lỗi) và theo **loại lỗi**
  - số task luôn PASS, luôn FAIL, có cả PASS lẫn FAIL
  - các lý do bị loại và số lượng mỗi loại
- [ ] Nếu pass rate gần 0% hoặc gần 100%, **báo A ngay** để đổi số lỗi hoặc loại lỗi.
- [ ] Mọi con số trong README phải **lấy từ `stats.json`**, không gõ tay. Ghi lại lệnh để người khác chạy lại.

---

## 4. Timeline

| Phút | A | B |
|---|---|---|
| 0–10 | Cùng đọc đề, chốt format và prompt | Cùng đọc đề, chốt format và prompt |
| 10–45 | Viết câu gốc, hàm tạo lỗi, `env.py`, tự kiểm | Cài model, viết `generate.py`, test với verify giả |
| 45–55 | **Ghép code**: đưa `env.py` cho B | **Ghép code**: chạy thử 5 task với verifier thật |
| 55–80 | Thử lừa verifier và vá lỗi | Chạy sinh dữ liệu thật, viết `filter.py`, tính thống kê |
| 80–100 | Viết README phần của mình | Viết README phần của mình |
| 100–105 | Cùng đọc chéo, kiểm lại số, nộp | Cùng đọc chéo, kiểm lại số, nộp |

Nếu A vá verifier sau phút 55 thì B phải **chạy lại `filter.py`** để số liệu khớp với verifier cuối cùng.
Không cần sinh lại `runs.jsonl`, chỉ cần chấm lại.

---

## 5. Khung README (1 trang)

1. **Làm gì**: task sửa chính tả, cách tạo lỗi, model, k lượt, lệnh chạy lại.
2. **Verifier kiểm gì**: chuẩn hoá những gì, điều kiện PASS, các loại FAIL. *(A)*
3. **Số liệu**: copy từ `stats.json`, có bảng pass rate theo loại lỗi. *(B)*
4. **Đã thử lừa verifier thế nào**: bảng gồm ca thử, kết quả, cách vá. *(A)*
5. **Ví dụ**: 2 mẫu giữ và 2 mẫu bị loại kèm lý do. *(B)*
6. **Còn thiếu gì** *(cả 2)*, ví dụ:
   - lỗi do code tạo ra, không phải lỗi thật của người gõ
   - chưa có lỗi gõ Telex/VNI, viết tắt, teencode
   - câu gốc ít và do nhóm tự viết, chủ đề hẹp
   - verifier khớp chính xác nên có thể đánh trượt một cách sửa khác nhưng vẫn hợp lệ
   - phần nào không chạy kịp

> Phần không chạy nhưng được ghi rõ thì không bị trừ điểm. Số liệu bịa thì bị trừ nặng.
