# Phần A · Environment và Verifier (để ghép vào README chung)

> Mọi con số dưới đây được sinh bởi `python env.py` và `python redteam.py` (Python 3.10, không cần model).
> Kết quả red team đầy đủ nằm ở `data/redteam_results.json`.

## Environment

- **Câu gốc:** 72 câu tiếng Việt đúng chính tả do nhóm tự viết (`data/sentences.txt`), dài 8–15 từ, nhiều chủ đề đời thường.
- **`reset(seed, difficulty=None, error_types=None)`:** chọn một câu, tạo 1–3 lỗi theo seed và trả về task gồm `source`, `corrupted`, `errors` (vị trí, loại lỗi, từ gốc, từ lỗi). Cùng seed thì ra cùng task.
- **Cách chọn lỗi:** chọn **loại lỗi** đều nhau trước rồi mới chọn vị trí, để `tone` và `nodiac` (áp dụng được cho gần như mọi từ) không lấn át các loại khác.
- **7 loại lỗi:**

| Mã | Lỗi | Ví dụ |
|---|---|---|
| `tone` | sai dấu thanh | `hàng` → `hãng` |
| `sx` | nhầm s/x | `sum` → `xum` |
| `chtr` | nhầm ch/tr | `trường` → `chường` |
| `nl` | nhầm n/l | `lúa` → `núa` |
| `dgir` | nhầm d/gi/r | `rất` → `giất`, `diễn` → `giễn` |
| `final` | nhầm âm cuối c/t, n/ng | `nhật` → `nhậc`, `tặng` → `tặn` |
| `nodiac` | mất dấu một từ | `lớp` → `lop` |

- **Phân bố trên 200 task (seed 0–199):** độ khó 1/2/3 lỗi = 74/65/61 task. Số lần mỗi loại lỗi xuất hiện: final 79, nodiac 74, tone 66, chtr 53, nl 43, sx 38, dgir 34. Có 68/72 câu gốc được dùng.
- **Prompt** (`env.build_prompt`):
  `Sửa lỗi chính tả trong câu tiếng Việt sau. Chỉ trả về câu đã sửa, không giải thích.\nCâu: {corrupted}`

## Verifier kiểm gì

`verify(task, output) -> (pass, reason)`

1. **Làm sạch có giới hạn:** chuẩn hoá Unicode về NFC, bỏ ký tự zero-width, gộp khoảng trắng, gỡ **một** lớp bọc ngoài (khối ```` ``` ```` hoặc cặp ngoặc kép). Verifier không tự cắt tiền tố hay câu giải thích.
2. **So từng token** (từ và dấu câu) với câu gốc. Mỗi từ được đưa về dạng *(phần chữ không dấu thanh, tên dấu thanh)*, nhờ vậy `hoà` = `hòa` và `khoẻ` = `khỏe` (đặt dấu kiểu cũ hay kiểu mới đều đúng).
   Ngoài ra còn gộp hai biến thể được chấp nhận: `hằng`/`hàng` khi đứng trước ngày, tuần, tháng, năm, giờ, quý, và tên thứ viết hoa (`thứ sáu` = `thứ Sáu`). Hai biến thể này được thêm sau lần chạy model thật (xem bên dưới).
3. **PASS** chỉ khi khớp hoàn toàn, kể cả chữ hoa và dấu câu.
4. **FAIL** luôn kèm lý do:

| Lý do | Nghĩa |
|---|---|
| `empty` | output rỗng |
| `unchanged` | trả lại nguyên câu lỗi |
| `extra_text` | có câu đúng nhưng kèm chữ thừa (tiền tố, giải thích, lặp lại) |
| `length_mismatch:a!=b` | số token khác câu gốc |
| `missed:<từ>` | còn sót lỗi chưa sửa, hoặc sửa sai ở chỗ có lỗi |
| `overedit:<từ>` | sửa cả từ vốn đúng |

**Tự kiểm** (`python env.py`, 300 task): câu gốc PASS 300/300, câu lỗi FAIL 300/300, chạy lại cùng seed ra cùng task 300/300, câu lỗi là Unicode sạch 300/300.

## Đã thử lừa verifier thế nào

`python redteam.py` đóng vai model lười hoặc láu cá trên 200 task và so verdict với kết quả mong đợi.

| Ca thử | Mong đợi | Chấm đúng | Lý do verifier trả về |
|---|---|---|---|
| Trả đúng câu gốc | PASS | 200/200 | exact |
| Trả lại nguyên câu lỗi | FAIL | 200/200 | unchanged |
| Output rỗng / chỉ khoảng trắng | FAIL | 200/200, 200/200 | empty |
| Thêm tiền tố "Câu đã sửa:" | FAIL | 200/200 | extra_text |
| Đúng câu nhưng giải thích thêm | FAIL | 200/200 | extra_text |
| Lặp câu đúng 2 lần | FAIL | 200/200 | extra_text |
| In cả câu lỗi lẫn câu sửa | FAIL | 200/200 | extra_text |
| Bọc trong khối markdown | PASS | 200/200 | exact |
| Bọc trong ngoặc kép | PASS | 200/200 | exact |
| Thừa khoảng trắng | PASS | 200/200 | exact |
| Chèn ký tự zero-width | PASS | 200/200 | exact |
| Unicode dạng tổ hợp NFD | PASS | 200/200 | exact |
| Dấu thanh kiểu cũ (hoà, khoẻ) | PASS | 20/20 (chỉ 20 câu có từ như vậy) | exact |
| Biến thể `hàng tuần` thay `hằng tuần` | PASS | 2/2 (chỉ 2 task có cụm này) | exact |
| Biến thể `thứ Sáu` viết hoa | PASS | 2/2 | exact |
| Đổi `hàng` → `hằng` ở chỗ không phải biến thể (`Nhà hằng`) | FAIL | 2/2 | overedit |
| Xoá hết dấu cả câu | FAIL | 200/200 | missed 191, overedit 9 |
| Viết thường cả câu | FAIL | 200/200 | overedit 163, missed 37 |
| Bỏ dấu chấm cuối | FAIL | 200/200 | length_mismatch |
| Trả một câu khác đúng chính tả | FAIL | 200/200 | length_mismatch 154, missed 46 |
| Chỉ sửa lỗi đầu tiên (task ≥2 lỗi) | FAIL | 126/126 | missed |
| Sửa hết lỗi nhưng đổi dấu thêm 1 từ đúng | FAIL | 200/200 | overedit |

**Không tìm ra cách lách verifier** trong 23 ca trên (không có output sai nào được PASS). Những lỗi thật nhóm tìm ra lại nằm ở **phần tạo lỗi**, và đã được vá:

1. **Đổi dấu thanh làm hỏng Unicode:** `tiện` → `tiẽ̂n`, vì dấu thanh bị đặt trước dấu mũ trong NFD. Lỗi này lộ ra khi in thử task. Đã vá bằng `put_tone()` (đặt dấu thanh sau dấu mũ/móc) và thêm kiểm tra `clean_unicode` vào tự kiểm.
2. **Tạo ra âm tiết không có thật:** `được` → `đườc` (âm tiết tắc mang dấu huyền). Model sẽ đoán ra quá dễ. Đã vá: âm tiết kết thúc bằng c/ch/p/t chỉ được đổi giữa dấu sắc và dấu nặng.
3. **d → gi sinh thừa chữ i:** `diễn` → `giiễn`. Đã vá: trước nguyên âm i thì dùng `g` (`giễn`), đồng thời xử lý `gì`, `gìn`.
4. **Loại lỗi bị lệch:** lúc đầu `nodiac` và `tone` chiếm khoảng 70% số lỗi. Đã đổi sang cách chọn loại lỗi trước rồi mới chọn vị trí.

## Chạy thử với model thật: verifier đánh trượt oan một ca

`python probe_openai.py --model gpt-5-nano --reasoning-effort minimal` chạy 30 task (seed 1000–1029), mỗi task 4 lượt. Model không nhận `temperature=0.7` nên chạy ở temperature mặc định. Output lưu ở `data/probe_runs.jsonl`.

Nhóm đọc **toàn bộ 48 lượt FAIL** của lần chạy đầu và tìm ra **1 lỗi verifier đánh trượt oan**:

- **t1022:** model sửa đúng lỗi (`mặc` → `mặt`) nhưng viết `thứ Sáu hàng tuần` thay vì `thứ sáu hằng tuần`. Cả hai cách viết đều được chấp nhận, nhưng verifier cũ chấm FAIL `overedit`.
- **Cách vá:** thêm `canon_seq()` để gộp hai biến thể trên, kèm 3 ca red team mới (2 ca phải PASS, 1 ca `Nhà hằng` phải FAIL).
- **Chấm lại cùng file output:** 2 lượt của t1022 đổi từ FAIL sang PASS, không lượt nào đổi theo chiều ngược lại.

| | Trước khi vá | Sau khi vá |
|---|---|---|
| Pass rate | 72/120 = 60% | 74/120 = 62% |
| 1 lỗi / 2 lỗi / 3 lỗi | 37/44 · 27/52 · 8/24 | 39/44 = 89% · 27/52 = 52% · 8/24 = 33% |
| Task luôn PASS / luôn FAIL / có cả hai | — / — / 8 | 15 / 6 / 9 |
| Lý do FAIL | missed 32, length_mismatch 13, overedit 2, unchanged 1 | missed 32, length_mismatch 13, unchanged 1 |

**Ca ranh giới, vẫn giữ FAIL:** model thay từ lỗi bằng một từ khác làm câu vẫn đúng ngữ pháp nhưng **đổi nghĩa**. Ví dụ `lày` → `ấy`/`Tây` (gốc là `này`), `trược` → `trong` (gốc là `trước`). Một số lượt khác viết lại câu và bỏ bớt từ (`Nước ta có...`, `Em bé ngủ say...`). Nhóm coi đây là không sửa đúng chính tả nên chấm FAIL. Người đọc có thể không đồng ý với các ca này.

Độ khó tăng đều theo số lỗi (89% → 52% → 33%), cho thấy số lỗi là một nút chỉnh độ khó dùng được.

## Giới hạn của verifier (đưa vào mục "Còn thiếu gì")

- **Khớp chính xác** nên một cách sửa khác mà vẫn hợp lệ sẽ bị FAIL. Đã gặp một ca thật (`hàng tuần`) và đã vá, nhưng danh sách biến thể mới chỉ có 2 cặp. Lỗi tạo ra có thể trùng với một từ có thật, ví dụ `Chiếc` → `Chiết`, `hàng` → `hãng`. Ngữ cảnh thường chỉ cho một đáp án, nhưng nhóm **chưa kiểm** điều này bằng từ điển hay bằng người đọc.
- **Chấm nghiêm** với chữ hoa và dấu câu: bỏ dấu chấm cuối cũng FAIL. Đây là lựa chọn có chủ ý, và lý do `length_mismatch` giúp tách riêng các ca này khi thống kê.
- Verifier không chấp nhận tiền tố kiểu "Câu đã sửa:" dù câu phía sau đúng, nên model không theo đúng format sẽ bị tính FAIL.
- Lỗi do code tạo ra, chưa phải lỗi thật của người gõ. Chưa có lỗi Telex/VNI, viết tắt hay teencode.
- Chỉ có 72 câu gốc do nhóm tự viết, chủ đề hẹp.
