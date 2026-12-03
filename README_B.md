# Phần B · Sinh và lọc dataset (để ghép vào README chung)

> Mọi con số trong mục *Số liệu* và *Ví dụ* được chèn từ `data/stats.md`, file này do `filter.py` sinh tự động từ `data/stats.json`. Không có số nào gõ tay.

## Chạy lại

```bash
pip install openai            # đặt OPENAI_API_KEY trong .env (đã có trong .gitignore)
python generate.py --backend openai --model gpt-5-nano --reasoning-effort minimal --seeds 0-39 --k 6   # -> data/runs.jsonl
python filter.py                                                                                       # -> kept / rejected / stats.json / stats.md
```

Chạy không cần key: `ollama pull qwen2.5:1.5b` rồi `python generate.py --model qwen2.5:1.5b --seeds 0-39 --k 6`. Nhóm chưa chạy cách này.

- 40 task (seed 0–39) sinh từ `env.reset(seed)`, mỗi task chạy 6 lượt. Seed 0–39 không trùng với seed 1000+ mà A dùng để dò độ khó.
- gpt-5-nano không nhận `temperature=0.7` nên chạy ở temperature mặc định. Trường `temperature` trong `runs.jsonl` vì vậy là `null`.
- `runs.jsonl` lưu **output thô** của model kèm toàn bộ task (`source`, `corrupted`, `errors`, `prompt`).
- `filter.py` luôn chấm lại từ đầu bằng `env.verify` hiện tại. Khi verifier được vá chỉ cần chạy lại `filter.py`, không cần key. Lượt nào gọi model bị lỗi được loại khỏi thống kê (lần chạy này không có lượt nào).

## Số liệu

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

Có hai cách đo theo loại lỗi:
- **Pass rate theo lượt:** tỉ lệ PASS của các lượt có chứa loại lỗi đó. Cột này bị lẫn với các lỗi khác cùng câu.
- **Tỉ lệ sửa đúng từng lỗi:** xét riêng từ bị lỗi, model đã đưa nó về đúng từ gốc chưa.

**Nhận xét**
- Pass rate chung nằm trong khoảng mục tiêu 30–70%, và gần một nửa số task có cả PASS lẫn FAIL. Các task này phân biệt được lượt tốt với lượt xấu, nên có ích nhất cho dataset.
- Theo từng lỗi, `tone` và `nodiac` gần như luôn được sửa đúng. `dgir`, `sx`, `nl` và `final` khó hơn nhiều, vì các lỗi này hay tạo ra một từ có thật khác.
- **Câu 3 lỗi có pass rate cao hơn câu 2 lỗi**, trái với kỳ vọng. Bảng theo task cho thấy lý do: phần lớn task luôn FAIL rơi vào nhóm 2 lỗi. Đọc lại các task luôn FAIL thì thấy lỗi được tạo ra trùng với một từ có thật, làm câu lỗi vẫn đọc xuôi, ví dụ `Chiết cầu`, `vào triều thứ sáu`, `Nhóm nghiêng cựu`, `dòn xông`, `bang hành`. Model hoặc giữ nguyên, hoặc sửa theo hướng khác. Với chỉ 10–16 task mỗi mức, vài task "bẫy" như vậy đủ đảo thứ tự độ khó. Kết luận: số lỗi chưa phải nút chỉnh độ khó đáng tin ở cỡ mẫu này. Lần dò của A trên seed 1000+ thì ra thứ tự đúng (89% → 52% → 33%).
- **Đọc toàn bộ lượt bị loại:** nhóm không tìm thấy lượt nào verifier đánh trượt oan. Các lượt `length_mismatch` đều là thêm hoặc bớt từ thật (`Chi phí cầu`, `Nhóm nghiên cứu cựu`, bỏ chữ `chiều`). Các lượt `missed` đều là thay bằng một từ khác nghĩa (`tốc` → `nhanh` thay vì `tốt`, `nưng` → `bụng` thay vì `lưng`).

## Ví dụ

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

## Còn thiếu gì (phần B)

- **Lỗi tạo ra trùng từ có thật** (`Chiết`, `triều`, `nghiêng`, `xông`, `bang`) làm một số task có nhiều cách hiểu, vi phạm yêu cầu "chỉ một cách sửa hợp lý". Cần lọc bằng từ điển hoặc bằng người đọc. Đây là phần của environment, nhóm chưa kịp vá.
- Chỉ chạy **một model** (gpt-5-nano) với 40 task × 6 lượt. Mẫu nhỏ nên pass rate theo từng loại lỗi dao động mạnh, ví dụ `dgir` chỉ có 24 lượt.
- Dùng API trả phí nên người khác cần key mới sinh lại được `runs.jsonl`. Model chạy ở temperature mặc định và `seed` của OpenAI không bảo đảm tái lập. Chấm lại bằng `filter.py` thì tái lập được hoàn toàn.
- Kết quả phụ thuộc vào prompt. Chưa thử prompt khác hay few-shot.
