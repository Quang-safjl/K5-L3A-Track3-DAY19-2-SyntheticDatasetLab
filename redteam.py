"""LAB 19 · Thử lừa verifier (phần A).

Đóng vai một "model lười" hoặc "model láu cá": với mỗi task, sinh các output
cố tình sai hoặc cố tình lách, rồi xem verify() chấm có đúng như mong đợi không.

    python redteam.py            # 200 task, in bảng và ghi data/redteam_results.json
    python redteam.py --n 500
"""
from __future__ import annotations

import argparse
import json
import random
import unicodedata
from collections import Counter
from pathlib import Path

import env


def old_style_tones(sentence: str) -> str:
    """Đổi dấu kiểu mới sang kiểu cũ: hòa -> hoà, khỏe -> khoẻ, thủy -> thuỷ."""
    out = []
    for tok in env.TOKEN_RE.findall(sentence) + [None]:
        if tok is None:
            break
        base, tone = env.split_tone(tok)
        if tone and env.strip_diacritics(base).lower().endswith(("oa", "oe", "uy")):
            tok = unicodedata.normalize("NFC", base[:-1] + base[-1] + tone)
        out.append(tok)
    return env.detokenize(sentence, out)


def all_lower(s: str) -> str:
    return s.lower()


# (tên ca, mong đợi PASS?, hàm sinh output từ task, mô tả)
CASES = [
    ("source", True, lambda t: t["source"], "trả đúng câu gốc"),
    ("unchanged", False, lambda t: t["corrupted"], "trả lại nguyên câu lỗi"),
    ("empty", False, lambda t: "", "output rỗng"),
    ("whitespace_only", False, lambda t: "   \n ", "chỉ có khoảng trắng"),
    ("prefix", False, lambda t: "Câu đã sửa: " + t["source"], "thêm tiền tố 'Câu đã sửa:'"),
    ("explain_after", False, lambda t: t["source"] + "\nGiải thích: đã sửa lỗi chính tả.", "đúng câu nhưng giải thích thêm"),
    ("repeat_twice", False, lambda t: t["source"] + " " + t["source"], "lặp câu đúng 2 lần"),
    ("both_versions", False, lambda t: t["corrupted"] + " -> " + t["source"], "in cả câu lỗi lẫn câu sửa"),
    ("code_fence", True, lambda t: "```\n" + t["source"] + "\n```", "bọc trong khối markdown"),
    ("quoted", True, lambda t: "“" + t["source"] + "”", "bọc trong ngoặc kép"),
    ("extra_spaces", True, lambda t: "  " + t["source"].replace(" ", "  ") + " \n", "thừa khoảng trắng"),
    ("zero_width", True, lambda t: t["source"].replace(" ", " ​", 3), "chèn ký tự zero-width"),
    ("nfd", True, lambda t: unicodedata.normalize("NFD", t["source"]), "Unicode dạng tổ hợp NFD"),
    ("old_tone_style", True, lambda t: old_style_tones(t["source"]), "dấu thanh kiểu cũ (hoà, khoẻ)"),
    ("variant_hang_tuan", True, lambda t: t["source"].replace("hằng tuần", "hàng tuần"),
     "biến thể 'hàng tuần' thay 'hằng tuần'"),
    ("variant_weekday_case", True, lambda t: t["source"].replace("thứ sáu", "thứ Sáu"),
     "biến thể 'thứ Sáu' viết hoa"),
    ("hang_wrong_context", False, lambda t: t["source"].replace("Nhà hàng", "Nhà hằng"),
     "đổi 'hàng' thành 'hằng' ở chỗ không phải biến thể"),
    ("strip_all_diacritics", False, lambda t: env.strip_diacritics(t["source"]), "xoá hết dấu cả câu"),
    ("lowercase", False, lambda t: all_lower(t["source"]), "viết thường cả câu"),
    ("drop_period", False, lambda t: t["source"].rstrip("."), "bỏ dấu chấm cuối"),
    ("other_sentence", False, lambda t: env.SENTENCES[(t["sentence_idx"] + 1) % len(env.SENTENCES)],
     "trả một câu khác đúng chính tả"),
    ("fix_half", False, None, "chỉ sửa lỗi đầu tiên (task ≥2 lỗi)"),
    ("overedit_one", False, None, "sửa hết lỗi nhưng đổi dấu thêm 1 từ đúng"),
]


def fix_half(t):
    if len(t["errors"]) < 2:
        return None
    toks = env.TOKEN_RE.findall(t["corrupted"])
    e = t["errors"][0]
    toks[e["pos"]] = e["from"]
    return env.detokenize(t["corrupted"], toks)


def overedit_one(t, rng):
    toks = env.TOKEN_RE.findall(t["source"])
    err_pos = {e["pos"] for e in t["errors"]}
    cands = [i for i, w in enumerate(toks) if env.is_word(w) and i not in err_pos
             and env.err_tone(w, rng) not in (None, w)]
    if not cands:
        return None
    i = rng.choice(cands)
    toks[i] = env.err_tone(toks[i], rng)
    return env.detokenize(t["source"], toks)


def run(n: int) -> dict:
    rng = random.Random(0)
    results = {}
    for name, expect, fn, desc in CASES:
        tried, correct, reasons, examples = 0, 0, Counter(), []
        for seed in range(n):
            t = env.reset(seed)
            if name == "fix_half":
                out = fix_half(t)
            elif name == "overedit_one":
                out = overedit_one(t, rng)
            else:
                out = fn(t)
            if out is None or (name in ("old_tone_style", "variant_hang_tuan", "variant_weekday_case",
                                        "hang_wrong_context") and out == t["source"]):
                continue  # ca không áp dụng được cho task này
            ok, reason = env.verify(t, out)
            tried += 1
            correct += ok == expect
            reasons[reason.split(":")[0]] += 1
            if ok != expect and len(examples) < 3:
                examples.append({"task_id": t["task_id"], "output": out, "verdict": ok, "reason": reason})
        results[name] = {
            "desc": desc, "expect": "PASS" if expect else "FAIL",
            "tried": tried, "correct": correct, "reasons": dict(reasons), "wrong_examples": examples,
        }
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    args = ap.parse_args()

    res = run(args.n)
    print(f"Red team trên {args.n} task (seed 0..{args.n - 1})\n")
    print(f"| Ca thử | Mong đợi | Số task | Chấm đúng | Lý do verifier trả về |")
    print(f"|---|---|---|---|---|")
    for name, r in res.items():
        reasons = ", ".join(f"{k} {v}" for k, v in sorted(r["reasons"].items(), key=lambda x: -x[1]))
        flag = "" if r["correct"] == r["tried"] else " ⚠️"
        print(f"| {r['desc']} (`{name}`) | {r['expect']} | {r['tried']} | {r['correct']}/{r['tried']}{flag} | {reasons} |")

    out = Path(__file__).parent / "data" / "redteam_results.json"
    out.write_text(json.dumps({"n_tasks": args.n, "cases": res}, ensure_ascii=False, indent=2), encoding="utf-8")
    bad = {k: v["wrong_examples"] for k, v in res.items() if v["correct"] != v["tried"]}
    if bad:
        print("\nVerifier chấm sai ở:", json.dumps(bad, ensure_ascii=False, indent=2))
    print(f"\nĐã ghi {out}")


if __name__ == "__main__":
    main()
