# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm : 2
- Lớp: `L3A`
- Nơi nộp: repo https://github.com/Quang-safjl/K5-L3A-Track3-DAY19-2-SyntheticDatasetLab (bắt đầu đọc từ [README.md](README.md))
- Task nhóm chọn: **Sửa chính tả tiếng Việt.** Code lấy một câu đúng, cố ý tạo 1–3 lỗi chính tả theo `seed` (7 loại: dấu thanh, s/x, ch/tr, n/l, d/gi/r, âm cuối c/t và n/ng, mất dấu). Model phải trả về câu đã sửa, verifier so với câu gốc.

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Hoàng Gia Khiêm | 2A202603540 | Environment + Verifier (phần 1): tạo task, `reset`, `verify`, thử lừa verifier, dò độ khó |
|   2 | Nguyễn Đình Quang | 2A202603620 | Dataset + README (phần 2): sinh, chấm, lọc, thống kê, ghép README |
|   3 |           |      |     |

## Cá nhân

## HoangGiaKhiem-2A202603540

### Phần việc phụ trách

Phần 1 (environment, verifier). File: `data/sentences.txt`, `env.py`, `redteam.py`, `probe_openai.py`, `README_A.md`.

### Đóng góp cụ thể

- **Environment (`env.py`):** viết 72 câu gốc đúng chính tả. `reset(seed)` chọn một câu và tạo 1–3 lỗi thuộc 7 loại. Loại lỗi được chọn đều nhau trước rồi mới chọn vị trí. Cùng seed thì ra cùng task. `build_prompt(task)` tạo prompt cho model.
- **Verifier (`verify(task, output)`):**
  - chuẩn hoá Unicode NFC, bỏ ký tự zero-width, gộp khoảng trắng, gỡ một lớp bọc khối code hoặc ngoặc kép
  - so từng token với câu gốc, không phụ thuộc vị trí đặt dấu (`hoà` = `hòa`), chấp nhận 2 cặp biến thể (`hằng`/`hàng tuần`, `thứ sáu`/`thứ Sáu`)
  - PASS chỉ khi khớp hoàn toàn. FAIL luôn kèm lý do: `empty`, `unchanged`, `extra_text`, `length_mismatch`, `missed:<từ>`, `overedit:<từ>`
- **Thử lừa verifier (`redteam.py`):** 23 ca trên 200 task, gồm trả nguyên câu lỗi, thêm tiền tố hoặc giải thích, lặp câu, xoá hết dấu, viết thường cả câu, trả câu khác, chỉ sửa một nửa số lỗi, sửa thừa, cùng các dạng phải PASS như NFD, zero-width, markdown, dấu kiểu cũ. **Không ca nào lách được** (không có output sai nào được PASS).
- **Lỗi tìm ra và đã vá:**
  - Phần tạo lỗi:
    1. Đổi dấu thanh làm hỏng Unicode (`tiện` → `tiẽ̂n`). Vá bằng `put_tone()` và thêm kiểm tra `clean_unicode`.
    2. Tạo âm tiết không có thật (`đườc`). Vá: âm tiết tắc chỉ đổi giữa dấu sắc và dấu nặng.
    3. `d` → `gi` thừa chữ i (`giiễn`). Đã vá.
    4. Phân bố loại lỗi bị lệch. Đã đổi cách chọn.
  - Verifier: khi chạy model thật, task t1022 bị **đánh trượt oan**. Model viết `thứ Sáu hàng tuần`, một cách viết hợp lệ, nhưng bị chấm FAIL `overedit`. Vá bằng `canon_seq()`, thêm 3 ca red team. Chấm lại cùng file output thì chỉ 2 lượt đổi từ FAIL sang PASS, không lượt nào đổi chiều ngược lại.
- **Dò độ khó (`probe_openai.py`):** `gpt-4o-mini` đạt 92% (2/30 task có cả PASS lẫn FAIL), quá dễ. `gpt-5-nano` với reasoning `minimal` đạt 74/120 = 62% sau khi vá, độ khó tăng đều theo số lỗi (89% → 52% → 33%). Nhóm chốt dùng `gpt-5-nano`.
- **Dùng AI coding assistant:** có dùng Claude (Anthropic) để viết code và tài liệu phần 1. Nội dung được kiểm bằng cách chạy lại script, đọc output của model và đọc từng lượt FAIL.

### Bằng chứng

- Commit `112e882` (Phần A), `c9fe0e1` (chia việc).
- Chạy lại:
  ```bash
  python env.py        # self_check: source_pass 300/300, corrupted_fail 300/300, deterministic 300/300, clean_unicode 300/300
  python redteam.py    # 23 ca, chấm đúng hết -> data/redteam_results.json
  python probe_openai.py --model gpt-5-nano --reasoning-effort minimal   # cần OPENAI_API_KEY -> data/probe_runs.jsonl
  ```
- Kết quả dò đã lưu trong `data/probe_runs.jsonl` (120 lượt). Chấm lại không cần key bằng `env.verify` trên file này.
- Chưa làm: chưa lọc các lỗi tạo ra trùng với từ có thật (`Chiết`, `bang`, `triều`) bằng từ điển. Điều này đã ghi trong README mục "Còn thiếu gì".

## NguyenDinhQuang-2A202603620

### Phần việc phụ trách

Phần 2 (sinh, chấm, lọc) và ghép README. File: `generate.py`, `filter.py`, `make_readme.py`, `README_B.md`, `README.md`, `data/runs.jsonl`, `data/kept.jsonl`, `data/rejected.jsonl`, `data/stats.json`, `data/stats.md`.

### Đóng góp cụ thể

- **Sinh (`generate.py`):** gọi model với 3 backend (OpenAI, Ollama, transformers). Chạy 40 task (seed 0–39) × 6 lượt = **240 lượt** với `gpt-5-nano`, reasoning `minimal`, temperature mặc định (model không nhận 0.7). Lưu output thô kèm toàn bộ task. Chạy tiếp được nếu bị ngắt. Lỗi gọi model được ghi lại, không bịa output (lần chạy này 0 lỗi).
- **Chấm và lọc (`filter.py`):** chấm lại từ đầu bằng `env.verify`. **Giữ 141, loại 99** (pass rate 59%). Lý do loại: `missed` 71, `length_mismatch` 19, `unchanged` 8, `overedit` 2. Có 18/40 task có cả PASS lẫn FAIL. Thống kê theo độ khó, theo loại lỗi, và tỉ lệ sửa đúng từng lỗi. Đã đọc hết 99 lượt bị loại và không thấy ca nào bị đánh trượt oan.
- **README (`make_readme.py`):** sinh `README.md` tự động từ `stats.json` và `redteam_results.json`, không gõ số tay. Nêu rõ nhóm 2 lỗi khó hơn nhóm 3 lỗi, và nguyên nhân là lỗi tạo ra trùng với từ có thật.
- **Dùng AI coding assistant:** có, dùng Claude (Anthropic) để viết `generate.py`, `filter.py`, `make_readme.py` . Quang tự chạy sinh dữ liệu thật bằng key của mình. Kết quả được kiểm bằng ba cách: cho `filter.py` chấm lại `probe_runs.jsonl` của A và ra khớp từng số A đã ghi; đọc hết 99 lượt bị loại để tìm ca bị đánh trượt oan; clone repo về máy sạch và chạy lại, ra cùng `stats.json` và `README.md`

### Bằng chứng

- Commit `c130882`, `3e301b6` (Phần B), `da81176` (hash `runs.jsonl` không phụ thuộc kiểu xuống dòng).
- Chạy lại không cần key:
  ```bash
  python filter.py       # 240 lượt, giữ 141, loại 99 -> kept/rejected/stats.json (runs_sha256 16a2782b2a056b64)
  python make_readme.py  # sinh lại README.md, khớp bản đã commit
  ```
- Sinh lại `runs.jsonl` cần OpenAI key, và `seed` của OpenAI không bảo đảm ra cùng output. Chưa chạy bằng Ollama dù code đã hỗ trợ. Điều này đã ghi trong README.
