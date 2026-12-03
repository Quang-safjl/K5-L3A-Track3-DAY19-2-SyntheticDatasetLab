# LAB 19 · Sửa chính tả tiếng Việt: environment có verifier → dataset

> README này được sinh bởi `python make_readme.py`. Số liệu lấy từ `data/stats.json` và `data/redteam_results.json`, không gõ tay. Chi tiết: [README_A.md](README_A.md) (environment, verifier), [README_B.md](README_B.md) (dataset).

## 1. Làm gì

- **Task:** model nhận một câu tiếng Việt có 1–3 lỗi chính tả và trả về câu đã sửa. Lỗi do code **cố ý tạo** từ câu đúng (`data/sentences.txt`, nhóm tự viết) theo `seed`, nên verifier luôn biết đáp án.
- **7 loại lỗi:** sai dấu thanh (`tone`), nhầm s/x (`sx`), ch/tr (`chtr`), n/l (`nl`), d/gi/r (`dgir`), âm cuối c/t, n/ng (`final`), mất dấu một từ (`nodiac`).
- **Model:** gpt-5-nano, 40 task (seed 0–39) × k=6 lượt = 240 lượt.

```bash
python env.py          # tự kiểm environment
python redteam.py      # thử lừa verifier     -> data/redteam_results.json
python generate.py --backend openai --model gpt-5-nano --reasoning-effort minimal --seeds 0-39 --k 6   # -> data/runs.jsonl
python filter.py       # chấm + lọc + thống kê -> data/kept.jsonl, rejected.jsonl, stats.json
python make_readme.py  # sinh README này
```

## 2. Verifier kiểm gì

- **Chuẩn hoá có giới hạn:** đưa về Unicode NFC, bỏ ký tự zero-width, gộp khoảng trắng, gỡ **một** lớp bọc ngoài (khối code hoặc cặp ngoặc kép). Không tự cắt tiền tố hay câu giải thích.
- **So từng token** với câu gốc, mỗi từ quy về *(phần chữ, tên dấu thanh)*. Nhờ vậy đặt dấu kiểu cũ hay mới đều đúng (`hoà` = `hòa`). Ngoài ra chấp nhận 2 cặp biến thể: `hằng`/`hàng tuần` và `thứ sáu`/`thứ Sáu`.
- **PASS** chỉ khi khớp hoàn toàn, kể cả chữ hoa và dấu câu.
- **FAIL** luôn kèm lý do: `empty`, `unchanged`, `extra_text`, `length_mismatch`, `missed:<từ>`, `overedit:<từ>`.
- **Tự kiểm** (`python env.py`, 300 task): câu gốc PASS 100%, câu lỗi FAIL 100%, cùng seed thì ra cùng task.

## 3. Số liệu

**Model:** gpt-5-nano · **40 task × k=6** = 240 lượt · giữ **141**, loại **99**

**Pass rate chung:** 141/240 = 59%

| Độ khó | Pass rate | Số task | Luôn PASS | Luôn FAIL | Có cả hai |
|---|---|---|---|---|---|
| 1 lỗi | 63/84 = 75% | 14 | 7 | 1 | 6 |
| 2 lỗi | 25/60 = 42% | 10 | 3 | 4 | 3 |
| 3 lỗi | 53/96 = 55% | 16 | 5 | 2 | 9 |

| Loại lỗi | Pass rate các lượt có loại lỗi này | Tỉ lệ sửa đúng từng lỗi¹ |
|---|---|---|
| `tone` | 64/90 = 71% | 99/102 = 97% |
| `sx` | 23/48 = 48% | 25/46 = 54% |
| `chtr` | 26/54 = 48% | 47/52 = 90% |
| `nl` | 13/30 = 43% | 15/23 = 65% |
| `dgir` | 8/24 = 33% | 8/24 = 33% |
| `final` | 61/120 = 51% | 76/119 = 64% |
| `nodiac` | 43/72 = 60% | 77/83 = 93% |

¹ Chỉ tính trên các lượt có cùng số token với câu gốc; một lượt nhiều lỗi được đếm cho mọi loại lỗi nó chứa.

**Theo task:** luôn PASS 15 · luôn FAIL 7 · có cả PASS lẫn FAIL 18

| Lý do loại | Số lượt |
|---|---|
| `missed` | 71 |
| `length_mismatch` | 19 |
| `unchanged` | 8 |
| `overedit` | 2 |

- Pass rate chung nằm trong khoảng mục tiêu 30–70%. 18/40 task có cả PASS lẫn FAIL.
- **Số lỗi chưa phải nút chỉnh độ khó đáng tin ở cỡ mẫu này.** Nhóm 2 lỗi có tỉ lệ task luôn FAIL cao nhất (4/10). Nguyên nhân là lỗi tạo ra trùng với từ có thật (`Chiết cầu`, `vào triều thứ sáu`, `Nhóm nghiêng cựu`), làm câu lỗi vẫn đọc xuôi. Lần dò trước của A trên seed khác thì độ khó tăng đều theo số lỗi (xem README_A).
- Nhóm đã đọc **toàn bộ 99 lượt bị loại** và không thấy lượt nào verifier đánh trượt oan. Trong lần dò trước, A tìm ra 1 ca đánh trượt oan (`hàng tuần`) và đã vá.

## 4. Đã thử lừa verifier thế nào

`python redteam.py` đóng vai model lười hoặc láu cá trên 200 task. Kết quả: **0 lượt bị chấm sai** trên tất cả các ca dưới đây.

| Ca thử | Mong đợi | Chấm đúng | Lý do verifier trả về |
|---|---|---|---|
| trả đúng câu gốc | PASS | 200/200 | exact |
| trả lại nguyên câu lỗi | FAIL | 200/200 | unchanged |
| output rỗng | FAIL | 200/200 | empty |
| chỉ có khoảng trắng | FAIL | 200/200 | empty |
| thêm tiền tố 'Câu đã sửa:' | FAIL | 200/200 | extra_text |
| đúng câu nhưng giải thích thêm | FAIL | 200/200 | extra_text |
| lặp câu đúng 2 lần | FAIL | 200/200 | extra_text |
| in cả câu lỗi lẫn câu sửa | FAIL | 200/200 | extra_text |
| bọc trong khối markdown | PASS | 200/200 | exact |
| bọc trong ngoặc kép | PASS | 200/200 | exact |
| thừa khoảng trắng | PASS | 200/200 | exact |
| chèn ký tự zero-width | PASS | 200/200 | exact |
| Unicode dạng tổ hợp NFD | PASS | 200/200 | exact |
| dấu thanh kiểu cũ (hoà, khoẻ) | PASS | 20/20 | exact |
| biến thể 'hàng tuần' thay 'hằng tuần' | PASS | 2/2 | exact |
| biến thể 'thứ Sáu' viết hoa | PASS | 2/2 | exact |
| đổi 'hàng' thành 'hằng' ở chỗ không phải biến thể | FAIL | 2/2 | overedit |
| xoá hết dấu cả câu | FAIL | 200/200 | missed 191, overedit 9 |
| viết thường cả câu | FAIL | 200/200 | overedit 163, missed 37 |
| bỏ dấu chấm cuối | FAIL | 200/200 | length_mismatch |
| trả một câu khác đúng chính tả | FAIL | 200/200 | length_mismatch 154, missed 46 |
| chỉ sửa lỗi đầu tiên (task ≥2 lỗi) | FAIL | 126/126 | missed |
| sửa hết lỗi nhưng đổi dấu thêm 1 từ đúng | FAIL | 200/200 | overedit |

Những lỗi thật nhóm tìm ra và đã vá:
- **Phần tạo lỗi:** dấu thanh làm hỏng Unicode (`tiện` → `tiẽ̂n`); tạo âm tiết không có thật (`đườc`); `d` → `gi` bị thừa chữ i (`giiễn`); loại lỗi bị lệch phân bố.
- **Verifier:** đánh trượt oan `thứ Sáu hàng tuần`. Đã vá bằng cách gộp biến thể, rồi chấm lại cùng file output thì chỉ có lượt đổi từ FAIL sang PASS, không lượt nào đổi chiều ngược lại.

## 5. Ví dụ

**Giữ** · `t0000` · 2 lỗi ['tone', 'final']
- Câu lỗi: Học sinh xếp hãng ngay ngắn trướt khi vào lớp.
- Output: 'Học sinh xếp hàng ngay ngắn trước khi vào lớp.'

**Giữ** · `t0002` · 1 lỗi ['dgir']
- Câu lỗi: Nhà máy sản xuất này giất hiện đại và sạch sẽ.
- Output: 'Nhà máy sản xuất này rất hiện đại và sạch sẽ.'

**Loại** · `t0001` · lý do `unchanged`
- Câu lỗi: Chiết cầu mới giúp người dân đi lại thuận tiện hơn.
- Câu gốc: Chiếc cầu mới giúp người dân đi lại thuận tiện hơn.
- Output: 'Chiết cầu mới giúp người dân đi lại thuận tiện hơn.'

**Loại** · `t0002` · lý do `missed:giản->rất`
- Câu lỗi: Nhà máy sản xuất này giất hiện đại và sạch sẽ.
- Câu gốc: Nhà máy sản xuất này rất hiện đại và sạch sẽ.
- Output: 'Nhà máy sản xuất này giản hiện đại và sạch sẽ.'

## Công cụ AI

Phần 1 (environment, verifier, red team, dò độ khó) được viết cùng Claude (AI coding assistant). Mọi con số được kiểm bằng cách chạy lại script. Phần 2: xem [TEAM.md](TEAM.md).

## 6. Còn thiếu gì

- **Lỗi tạo ra có thể trùng từ có thật** (`Chiết`, `triều`, `nghiêng`, `xông`, `bang`), làm câu có nhiều cách hiểu. Chưa lọc bằng từ điển hay bằng người đọc. Đây cũng là nguyên nhân chính của các task luôn FAIL.
- Verifier **khớp chính xác**, nên một cách sửa khác mà vẫn hợp lệ sẽ bị FAIL. Danh sách biến thể mới có 2 cặp. Chấm nghiêm cả chữ hoa và dấu câu.
- Lỗi do code tạo ra, chưa phải lỗi thật của người gõ. Chưa có lỗi Telex/VNI, viết tắt hay teencode.
- Chỉ có 72 câu gốc do nhóm tự viết, chủ đề hẹp.
- Chỉ chạy một model, 40 task × 6 lượt, nên số liệu theo từng loại lỗi dao động mạnh. Chưa thử prompt khác.
- Dùng API trả phí nên cần key mới sinh lại được `runs.jsonl`. gpt-5-nano không nhận `temperature` nên chạy ở mặc định, và `seed` của OpenAI không bảo đảm tái lập. Chấm lại bằng `filter.py` thì tái lập được hoàn toàn. Chưa chạy bằng Ollama (không cần key) dù code đã hỗ trợ.
