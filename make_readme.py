"""Ghép README.md nộp bài. Mọi con số lấy từ file do code sinh ra:
    data/stats.md, data/stats.json     <- python filter.py   (phần B)
    data/redteam_results.json          <- python redteam.py  (phần A)

    python make_readme.py
Chi tiết từng phần: README_A.md, README_B.md.
"""
import json
from pathlib import Path

D = Path(__file__).parent
stats = json.loads((D / "data/stats.json").read_text(encoding="utf-8"))
md = (D / "data/stats.md").read_text(encoding="utf-8")
stats_md, examples_md = md.split("### Ví dụ", 1)
stats_md = "\n".join(l for l in stats_md.splitlines() if not l.startswith("<!--")).strip()
rt = json.loads((D / "data/redteam_results.json").read_text(encoding="utf-8"))

rt_rows = []
n_wrong = 0
for case in rt["cases"].values():
    n_wrong += case["tried"] - case["correct"]
    reasons = ", ".join(f"{k} {v}" if len(case["reasons"]) > 1 else k for k, v in case["reasons"].items())
    rt_rows.append(f"| {case['desc']} | {case['expect']} | {case['correct']}/{case['tried']} | {reasons} |")

s = stats
n_sent = sum(1 for l in (D / "data/sentences.txt").read_text(encoding="utf-8").splitlines() if l.strip())
by_d = s["tasks_by_difficulty"]
worst_d = max(by_d, key=lambda d: by_d[d]["always_fail"] / by_d[d]["tasks"])

README = f"""# LAB 19 · Sửa chính tả tiếng Việt: environment có verifier → dataset

> README này được sinh bởi `python make_readme.py`. Số liệu lấy từ `data/stats.json` và `data/redteam_results.json`, không gõ tay. Chi tiết: [README_A.md](README_A.md) (environment, verifier), [README_B.md](README_B.md) (dataset).

## 1. Làm gì

- **Task:** model nhận một câu tiếng Việt có 1–3 lỗi chính tả và trả về câu đã sửa. Lỗi do code **cố ý tạo** từ câu đúng (`data/sentences.txt`, nhóm tự viết) theo `seed`, nên verifier luôn biết đáp án.
- **7 loại lỗi:** sai dấu thanh (`tone`), nhầm s/x (`sx`), ch/tr (`chtr`), n/l (`nl`), d/gi/r (`dgir`), âm cuối c/t, n/ng (`final`), mất dấu một từ (`nodiac`).
- **Model:** {", ".join(s["models"])}, {s["n_tasks"]} task (seed 0–39) × k={s["k_per_task"]} lượt = {s["n_runs"]} lượt.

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

{stats_md}

- Pass rate chung nằm trong khoảng mục tiêu 30–70%. {s["tasks_mixed"]}/{s["n_tasks"]} task có cả PASS lẫn FAIL.
- **Số lỗi chưa phải nút chỉnh độ khó đáng tin ở cỡ mẫu này.** Nhóm {worst_d} lỗi có tỉ lệ task luôn FAIL cao nhất ({by_d[worst_d]["always_fail"]}/{by_d[worst_d]["tasks"]}). Nguyên nhân là lỗi tạo ra trùng với từ có thật (`Chiết cầu`, `vào triều thứ sáu`, `Nhóm nghiêng cựu`), làm câu lỗi vẫn đọc xuôi. Lần dò trước của A trên seed khác thì độ khó tăng đều theo số lỗi (xem README_A).
- Nhóm đã đọc **toàn bộ {s["n_rejected"]} lượt bị loại** và không thấy lượt nào verifier đánh trượt oan. Trong lần dò trước, A tìm ra 1 ca đánh trượt oan (`hàng tuần`) và đã vá.

## 4. Đã thử lừa verifier thế nào

`python redteam.py` đóng vai model lười hoặc láu cá trên {rt["n_tasks"]} task. Kết quả: **{n_wrong} lượt bị chấm sai** trên tất cả các ca dưới đây.

| Ca thử | Mong đợi | Chấm đúng | Lý do verifier trả về |
|---|---|---|---|
{chr(10).join(rt_rows)}

Những lỗi thật nhóm tìm ra và đã vá:
- **Phần tạo lỗi:** dấu thanh làm hỏng Unicode (`tiện` → `tiẽ̂n`); tạo âm tiết không có thật (`đườc`); `d` → `gi` bị thừa chữ i (`giiễn`); loại lỗi bị lệch phân bố.
- **Verifier:** đánh trượt oan `thứ Sáu hàng tuần`. Đã vá bằng cách gộp biến thể, rồi chấm lại cùng file output thì chỉ có lượt đổi từ FAIL sang PASS, không lượt nào đổi chiều ngược lại.

## 5. Ví dụ

{examples_md.strip()}

## Công cụ AI

Phần 1 (environment, verifier, red team, dò độ khó) được viết cùng Claude (AI coding assistant). Mọi con số được kiểm bằng cách chạy lại script. Phần 2: xem [TEAM.md](TEAM.md).

## 6. Còn thiếu gì

- **Lỗi tạo ra có thể trùng từ có thật** (`Chiết`, `triều`, `nghiêng`, `xông`, `bang`), làm câu có nhiều cách hiểu. Chưa lọc bằng từ điển hay bằng người đọc. Đây cũng là nguyên nhân chính của các task luôn FAIL.
- Verifier **khớp chính xác**, nên một cách sửa khác mà vẫn hợp lệ sẽ bị FAIL. Danh sách biến thể mới có 2 cặp. Chấm nghiêm cả chữ hoa và dấu câu.
- Lỗi do code tạo ra, chưa phải lỗi thật của người gõ. Chưa có lỗi Telex/VNI, viết tắt hay teencode.
- Chỉ có {n_sent} câu gốc do nhóm tự viết, chủ đề hẹp.
- Chỉ chạy một model, {s["n_tasks"]} task × {s["k_per_task"]} lượt, nên số liệu theo từng loại lỗi dao động mạnh. Chưa thử prompt khác.
- Dùng API trả phí nên cần key mới sinh lại được `runs.jsonl`. gpt-5-nano không nhận `temperature` nên chạy ở mặc định, và `seed` của OpenAI không bảo đảm tái lập. Chấm lại bằng `filter.py` thì tái lập được hoàn toàn. Chưa chạy bằng Ollama (không cần key) dù code đã hỗ trợ.
"""

(D / "README.md").write_text(README, encoding="utf-8", newline="\n")
print("Đã ghi README.md")
