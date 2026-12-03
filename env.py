"""LAB 19 · Environment sửa chính tả tiếng Việt (phần A).

    reset(seed, difficulty=None, error_types=None) -> task (dict)
    build_prompt(task) -> str
    verify(task, output) -> (passed: bool, reason: str)

Không cần model hay API key. Chạy `python env.py` để tự kiểm.
"""
from __future__ import annotations

import random
import re
import unicodedata
from pathlib import Path

SENTENCES_PATH = Path(__file__).parent / "data" / "sentences.txt"
SENTENCES = [s.strip() for s in SENTENCES_PATH.read_text(encoding="utf-8").splitlines() if s.strip()]

PROMPT_TEMPLATE = (
    "Sửa lỗi chính tả trong câu tiếng Việt sau. "
    "Chỉ trả về câu đã sửa, không giải thích.\n"
    "Câu: {corrupted}"
)

ERROR_TYPES = ["tone", "sx", "chtr", "nl", "dgir", "final", "nodiac"]

# Dấu thanh dạng combining (sau NFD): huyền, sắc, hỏi, ngã, nặng
TONE_MARKS = ["̀", "́", "̉", "̃", "̣"]
TONE_NAME = {"": "ngang", "̀": "huyen", "́": "sac", "̉": "hoi", "̃": "nga", "̣": "nang"}
STOP_FINALS = ("c", "ch", "p", "t")
ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"), None)

TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


# ---------------------------------------------------------------- tiện ích chữ
def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def split_tone(word: str) -> tuple[str, str]:
    """Tách dấu thanh khỏi từ. Trả về (từ không dấu thanh, dấu thanh)."""
    d = unicodedata.normalize("NFD", word)
    tone = ""
    for m in TONE_MARKS:
        if m in d:
            tone = m
            d = d.replace(m, "")
    return nfc(d), tone


def canon(word: str) -> str:
    """Dạng chuẩn để so sánh, không phụ thuộc vị trí đặt dấu (hoà == hòa)."""
    base, tone = split_tone(word)
    return f"{base}|{TONE_NAME[tone]}"


# Biến thể chính tả đều được chấp nhận (phát hiện khi chạy gpt-5-nano, task t1022)
HANG_NEXT = {"ngày", "tuần", "tháng", "năm", "giờ", "quý"}      # hằng tuần = hàng tuần
WEEKDAYS = {"hai", "ba", "tư", "năm", "sáu", "bảy"}            # thứ sáu = thứ Sáu


def canon_seq(tokens: list[str]) -> list[str]:
    """canon() cho cả câu, gộp các biến thể chính tả được chấp nhận."""
    out = []
    for i, tok in enumerate(tokens):
        low = tok.lower()
        nxt = tokens[i + 1].lower() if i + 1 < len(tokens) else ""
        prv = tokens[i - 1].lower() if i > 0 else ""
        if low in ("hàng", "hằng") and nxt in HANG_NEXT:
            out.append("<hằng>")
        elif prv == "thứ" and low in WEEKDAYS:
            out.append(canon(low))
        else:
            out.append(canon(tok))
    return out


def strip_diacritics(word: str) -> str:
    d = unicodedata.normalize("NFD", word)
    d = "".join(c for c in d if not unicodedata.combining(c))
    return d.replace("đ", "d").replace("Đ", "D")


def match_case(src: str, new: str) -> str:
    if src.isupper() and len(src) > 1:
        return new.upper()
    if src[:1].isupper():
        return new[:1].upper() + new[1:]
    return new


def is_word(tok: str) -> bool:
    return bool(re.match(r"\w", tok))


# ------------------------------------------------------------- các hàm tạo lỗi
# Mỗi hàm nhận (word, rng), trả về từ lỗi hoặc None nếu không áp dụng được.

def err_tone(word, rng):
    base, tone = split_tone(word)
    if not tone:  # chỉ đổi dấu ở từ đã có dấu thanh để biết chỗ đặt dấu
        return None
    allowed = TONE_MARKS
    if strip_diacritics(word).lower().endswith(STOP_FINALS):
        # âm tiết tắc (-c, -ch, -p, -t) chỉ mang dấu sắc hoặc nặng
        allowed = ["\u0301", "\u0323"]
    opts = [t for t in allowed if t != tone]
    return put_tone(word, rng.choice(opts)) if opts else None


def put_tone(word: str, new_tone: str) -> str:
    """Đặt dấu thanh mới vào đúng nguyên âm đang mang dấu cũ.

    Dấu thanh phải đứng sau dấu mũ/móc/trăng trong NFD, nếu không NFC sẽ
    ra ký tự hỏng (vd. tiện -> tiẽ̂n)."""
    d = list(unicodedata.normalize("NFD", word))
    i = next(k for k, c in enumerate(d) if c in TONE_MARKS)
    base = max(k for k in range(i) if not unicodedata.combining(d[k]))
    del d[i]
    j = base + 1
    while j < len(d) and unicodedata.combining(d[j]):
        j += 1
    d.insert(j, new_tone)
    return nfc("".join(d))


def _swap_initial(word, pairs, rng):
    low = word.lower()
    opts = []
    for src, dsts in pairs:
        if low.startswith(src):
            rest = word[len(src):]
            if src == "n" and rest[:1].lower() in ("g", "h"):  # ng, nh, ngh
                continue
            if src == "d" and rest[:1].lower() == "đ":
                continue
            for dst in dsts:
                opts.append(match_case(word, dst + rest))
    return rng.choice(opts) if opts else None


def err_sx(word, rng):
    return _swap_initial(word, [("s", ["x"]), ("x", ["s"])], rng)


def err_chtr(word, rng):
    return _swap_initial(word, [("tr", ["ch"]), ("ch", ["tr"])], rng)


def err_nl(word, rng):
    return _swap_initial(word, [("n", ["l"]), ("l", ["n"])], rng)


def err_dgir(word, rng):
    """Nhầm d / gi / r. Trước nguyên âm i thì 'gi' rút thành 'g' (gì, gìn)."""
    low, base = word.lower(), strip_diacritics(word).lower()
    if low.startswith("đ"):
        return None
    if low.startswith("gi") and len(low) > 2:       # giá, gia, giữ: 'gi' là phụ âm
        init, rest = word[:2], word[2:]
    elif base.startswith("gi"):                       # gì, gìn: 'g' + i có dấu
        init, rest = word[:1], word[1:]
    elif low.startswith(("d", "r")):
        init, rest = word[:1], word[1:]
    else:
        return None
    gi = "g" if strip_diacritics(rest).lower().startswith("i") else "gi"
    cur = "gi" if init.lower() in ("gi", "g") else init.lower()
    dst = rng.choice([x for x in ("d", "gi", "r") if x != cur])
    dst = gi if dst == "gi" else dst
    return match_case(init, dst) + rest


def err_final(word, rng):
    low = word.lower()
    for src, dst in (("ng", "n"), ("nh", None), ("ch", None), ("c", "t"), ("t", "c"), ("n", "ng")):
        if low.endswith(src):
            if dst is None:
                return None
            return word[: len(word) - len(src)] + dst
    return None


def err_nodiac(word, rng):
    new = strip_diacritics(word)
    return new if new != word else None


ERROR_FUNCS = {
    "tone": err_tone, "sx": err_sx, "chtr": err_chtr, "nl": err_nl,
    "dgir": err_dgir, "final": err_final, "nodiac": err_nodiac,
}


# --------------------------------------------------------------------- reset
def reset(seed: int, difficulty: int | None = None, error_types: list[str] | None = None) -> dict:
    """Sinh một task. Cùng seed (và cùng tham số) thì ra cùng task.

    difficulty = số lỗi trong câu (1-3). Mặc định chọn ngẫu nhiên theo seed.
    """
    rng = random.Random(seed)
    types = error_types or ERROR_TYPES
    want = difficulty or rng.choice([1, 2, 3])

    # thử lần lượt các câu cho tới khi tạo đủ lỗi
    order = list(range(len(SENTENCES)))
    rng.shuffle(order)
    for idx in order:
        source = SENTENCES[idx]
        tokens = TOKEN_RE.findall(source)
        by_type = {t: [i for i, tok in enumerate(tokens) if is_word(tok)
                       and ERROR_FUNCS[t](tok, random.Random(0)) not in (None, tok)]
                   for t in types}
        new_tokens, errors, used = list(tokens), [], set()
        for _ in range(want):
            avail = [t for t in types if any(i not in used for i in by_type[t])]
            if not avail:
                break
            t = rng.choice(avail)                      # loại lỗi: đều nhau
            pos = rng.choice([i for i in by_type[t] if i not in used])
            new = ERROR_FUNCS[t](tokens[pos], rng)
            if new is None or new == tokens[pos]:
                continue
            used.add(pos)
            new_tokens[pos] = new
            errors.append({"pos": pos, "type": t, "from": tokens[pos], "to": new})
        errors.sort(key=lambda e: e["pos"])
        if len(errors) != want:
            continue
        corrupted = detokenize(source, new_tokens)
        if corrupted == source:
            continue
        return {
            "task_id": f"t{seed:04d}",
            "seed": seed,
            "sentence_idx": idx,
            "difficulty": want,
            "error_types": [e["type"] for e in errors],
            "errors": errors,
            "source": source,
            "corrupted": corrupted,
        }
    raise ValueError(f"Không tạo được task cho seed={seed}, difficulty={want}")


def detokenize(source: str, new_tokens: list[str]) -> str:
    """Thay từng token trong câu gốc, giữ nguyên khoảng trắng và dấu câu."""
    out, pos = [], 0
    for m, new in zip(TOKEN_RE.finditer(source), new_tokens):
        out.append(source[pos:m.start()])
        out.append(new)
        pos = m.end()
    out.append(source[pos:])
    return "".join(out)


def build_prompt(task: dict) -> str:
    return PROMPT_TEMPLATE.format(corrupted=task["corrupted"])


# -------------------------------------------------------------------- verify
FENCE_RE = re.compile(r"^```[\w-]*\s*\n?(.*?)\n?```$", re.DOTALL)
QUOTE_PAIRS = [('"', '"'), ("“", "”"), ("'", "'"), ("«", "»")]


def clean_output(output: str) -> str:
    """Chỉ gỡ lớp bọc ngoài và khoảng trắng. Không đoán ý, không bỏ chữ."""
    s = nfc((output or "").translate(ZERO_WIDTH)).strip()
    m = FENCE_RE.match(s)
    if m:
        s = m.group(1).strip()
    for a, b in QUOTE_PAIRS:
        if len(s) >= 2 and s.startswith(a) and s.endswith(b):
            s = s[1:-1].strip()
            break
    return re.sub(r"\s+", " ", s)


def verify(task: dict, output: str) -> tuple[bool, str]:
    """PASS khi câu đã sửa khớp câu gốc (sau chuẩn hoá). FAIL kèm lý do."""
    s = clean_output(output)
    if not s:
        return False, "empty"

    src_tok = TOKEN_RE.findall(task["source"])
    out_tok = TOKEN_RE.findall(s)
    cor_tok = TOKEN_RE.findall(task["corrupted"])
    src_c = canon_seq(src_tok)
    out_c = canon_seq(out_tok)

    if out_c == src_c:
        return True, "exact"
    if out_c == canon_seq(cor_tok):
        return False, "unchanged"

    if len(out_c) != len(src_c):
        n = len(src_c)
        if any(out_c[i:i + n] == src_c for i in range(len(out_c) - n + 1)):
            return False, "extra_text"
        return False, f"length_mismatch:{len(out_c)}!={len(src_c)}"

    err_pos = {e["pos"] for e in task["errors"]}
    missed, overedit = [], []
    for i, (o, c) in enumerate(zip(out_c, src_c)):
        if o == c:
            continue
        label = f"{out_tok[i]}->{src_tok[i]}"
        (missed if i in err_pos else overedit).append(label)
    parts = []
    if missed:
        parts.append("missed:" + ",".join(missed))
    if overedit:
        parts.append("overedit:" + ",".join(overedit))
    return False, ";".join(parts)


# ------------------------------------------------------------------ tự kiểm
def self_check(n: int = 300) -> dict:
    """Câu gốc phải PASS 100%, câu lỗi phải FAIL 100%, cùng seed ra cùng task."""
    stats = {"tasks": n, "source_pass": 0, "corrupted_fail": 0, "deterministic": 0}
    for seed in range(n):
        t = reset(seed)
        stats["source_pass"] += verify(t, t["source"])[0]
        stats["corrupted_fail"] += not verify(t, t["corrupted"])[0]
        stats["deterministic"] += reset(seed) == t
        stats["clean_unicode"] = stats.get("clean_unicode", 0) + all(
            not unicodedata.combining(ch) for ch in t["corrupted"])
    return stats


if __name__ == "__main__":
    for seed in range(5):
        t = reset(seed)
        print(f"[{t['task_id']}] d={t['difficulty']} {t['error_types']}")
        print("  gốc :", t["source"])
        print("  lỗi :", t["corrupted"])
    print("\nself_check:", self_check())
