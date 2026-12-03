"""LAB 19 · Phần B · Chấm lại runs.jsonl bằng env.verify, tách kept/rejected, tính thống kê.

    python filter.py                       # đọc data/runs.jsonl
    python filter.py --runs data/runs.jsonl --model qwen2.5:1.5b

Sinh ra:
    data/kept.jsonl       lượt PASS
    data/rejected.jsonl   lượt FAIL, có verdict + reason
    data/stats.json       mọi con số dùng trong README
    data/stats.md         bảng markdown + ví dụ, copy thẳng vào README

Luôn chấm lại từ đầu bằng verifier hiện tại, nên A vá env.py thì chỉ cần chạy lại file này.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import env


def rate(p: int, n: int) -> dict:
    return {"pass": p, "total": n, "rate": round(p / n, 4) if n else None}


def pct(d: dict) -> str:
    return "—" if d["rate"] is None else f"{d['pass']}/{d['total']} = {d['rate']:.0%}"


def fixed_errors(task: dict, output: str) -> list[bool] | None:
    """Với từng lỗi trong task: model đã sửa đúng từ đó chưa?
    Chỉ tính được khi output có cùng số token với câu gốc."""
    out_tok = env.TOKEN_RE.findall(env.clean_output(output))
    src_tok = env.TOKEN_RE.findall(task["source"])
    if len(out_tok) != len(src_tok):
        return None
    o, s = env.canon_seq(out_tok), env.canon_seq(src_tok)
    return [o[e["pos"]] == s[e["pos"]] for e in task["errors"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="data/runs.jsonl")
    ap.add_argument("--outdir", default="data")
    ap.add_argument("--model", default=None, help="chỉ lấy lượt của model này (nếu file có nhiều model)")
    args = ap.parse_args()

    runs_path, outdir = Path(args.runs), Path(args.outdir)
    rows = [json.loads(l) for l in runs_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.model:
        rows = [r for r in rows if r["model"] == args.model]
    call_errors = [r for r in rows if r.get("call_error")]
    rows = [r for r in rows if not r.get("call_error")]   # lỗi gọi model: không phải output, không chấm

    kept, rejected = [], []
    by_diff = defaultdict(lambda: [0, 0])
    by_type_run = defaultdict(lambda: [0, 0])      # lượt có chứa loại lỗi này -> PASS?
    by_type_fix = defaultdict(lambda: [0, 0])      # từng lỗi riêng lẻ -> đã sửa đúng?
    per_task = defaultdict(lambda: [0, 0])
    reasons, reason_full = Counter(), Counter()

    for r in rows:
        ok, why = env.verify(r, r["output"])
        r["verdict"], r["reason"] = ("PASS" if ok else "FAIL"), why
        (kept if ok else rejected).append(r)

        by_diff[r["difficulty"]][0] += ok
        by_diff[r["difficulty"]][1] += 1
        for t in set(r["error_types"]):
            by_type_run[t][0] += ok
            by_type_run[t][1] += 1
        fx = fixed_errors(r, r["output"])
        if fx is not None:
            for e, good in zip(r["errors"], fx):
                by_type_fix[e["type"]][0] += good
                by_type_fix[e["type"]][1] += 1
        per_task[r["task_id"]][0] += ok
        per_task[r["task_id"]][1] += 1
        if not ok:
            # "missed:a->b;overedit:c->d" -> đếm cả missed và overedit
            for part in why.split(";"):
                reasons[part.split(":")[0]] += 1
            reason_full[why] += 1

    outdir.mkdir(parents=True, exist_ok=True)
    for name, data in (("kept.jsonl", kept), ("rejected.jsonl", rejected)):
        with (outdir / name).open("w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    n, p = len(rows), len(kept)
    always_pass = sorted(t for t, (a, b) in per_task.items() if a == b)
    always_fail = sorted(t for t, (a, b) in per_task.items() if a == 0)
    mixed = sorted(t for t, (a, b) in per_task.items() if 0 < a < b)
    ks = sorted({b for _, b in per_task.values()})
    diff_of = {r["task_id"]: r["difficulty"] for r in rows}

    stats = {
        "source_file": str(runs_path),
        "runs_sha256": hashlib.sha256(runs_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16],
        "models": sorted({r["model"] for r in rows}),
        "n_tasks": len(per_task),
        "k_per_task": ks[0] if len(ks) == 1 else ks,
        "n_runs": n,
        "n_kept": p,
        "n_rejected": len(rejected),
        "n_call_errors_excluded": len(call_errors),
        "pass_rate": rate(p, n),
        "pass_rate_by_difficulty": {str(d): rate(*by_diff[d]) for d in sorted(by_diff)},
        "pass_rate_by_error_type": {t: rate(*by_type_run[t]) for t in env.ERROR_TYPES if t in by_type_run},
        "fix_rate_by_error_type": {t: rate(*by_type_fix[t]) for t in env.ERROR_TYPES if t in by_type_fix},
        "tasks_by_difficulty": {
            str(d): {
                "tasks": sum(1 for t in per_task if diff_of[t] == d),
                "always_pass": sum(1 for t in always_pass if diff_of[t] == d),
                "always_fail": sum(1 for t in always_fail if diff_of[t] == d),
                "mixed": sum(1 for t in mixed if diff_of[t] == d),
            } for d in sorted(by_diff)
        },
        "tasks_always_pass": len(always_pass),
        "tasks_always_fail": len(always_fail),
        "tasks_mixed": len(mixed),
        "task_ids": {"always_pass": always_pass, "always_fail": always_fail, "mixed": mixed},
        "reject_reasons": dict(reasons.most_common()),
        "reject_reasons_top_detail": dict(reason_full.most_common(10)),
    }
    (outdir / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "stats.md").write_text(to_markdown(stats, kept, rejected), encoding="utf-8")

    # ---- in ra màn hình
    print(f"Model: {', '.join(stats['models'])} · {stats['n_tasks']} task × k={stats['k_per_task']}")
    print(f"Tổng lượt: {n} · giữ {p} · loại {len(rejected)} · lỗi gọi model (bỏ ra): {len(call_errors)}")
    print(f"Pass rate chung: {pct(stats['pass_rate'])}")
    for d, v in stats["pass_rate_by_difficulty"].items():
        print(f"  {d} lỗi: {pct(v)}")
    print("Theo loại lỗi (pass rate lượt chứa loại đó | tỉ lệ sửa đúng từng lỗi):")
    for t in stats["pass_rate_by_error_type"]:
        fx = stats["fix_rate_by_error_type"].get(t, rate(0, 0))
        print(f"  {t:7s} {pct(stats['pass_rate_by_error_type'][t]):>18s} | {pct(fx)}")
    print(f"Task luôn PASS {len(always_pass)} · luôn FAIL {len(always_fail)} · có cả hai {len(mixed)}")
    print("Lý do loại:", dict(reasons.most_common()))
    pr = stats["pass_rate"]["rate"]
    if pr is not None and (pr < 0.15 or pr > 0.85):
        print(f"\n!! Pass rate {pr:.0%} lệch xa khoảng 30-70%: báo A / thử --difficulty hoặc --types.")
    print(f"\nĐã ghi {outdir}/kept.jsonl, rejected.jsonl, stats.json, stats.md")


def pick_examples(rows: list[dict], n: int, key) -> list[dict]:
    """Chọn n ví dụ khác task (và khác key nếu có), theo thứ tự file -> chạy lại ra cùng kết quả."""
    out, seen_t, seen_k = [], set(), set()
    for r in rows:
        k = key(r)
        if r["task_id"] in seen_t or k in seen_k:
            continue
        out.append(r)
        seen_t.add(r["task_id"])
        seen_k.add(k)
        if len(out) == n:
            break
    return out


def to_markdown(s: dict, kept: list[dict], rejected: list[dict]) -> str:
    L = [
        "<!-- Sinh tự động bởi filter.py từ stats.json. Không sửa tay. -->",
        f"**Model:** {', '.join(s['models'])} · **{s['n_tasks']} task × k={s['k_per_task']}** "
        f"= {s['n_runs']} lượt · giữ **{s['n_kept']}**, loại **{s['n_rejected']}**"
        + (f" · {s['n_call_errors_excluded']} lượt lỗi gọi model bị bỏ ra" if s["n_call_errors_excluded"] else ""),
        "",
        f"**Pass rate chung:** {pct(s['pass_rate'])}",
        "",
        "| Độ khó | Pass rate | Số task | Luôn PASS | Luôn FAIL | Có cả hai |", "|---|---|---|---|---|---|",
        *[f"| {d} lỗi | {pct(v)} | {s['tasks_by_difficulty'][d]['tasks']} | "
          f"{s['tasks_by_difficulty'][d]['always_pass']} | {s['tasks_by_difficulty'][d]['always_fail']} | "
          f"{s['tasks_by_difficulty'][d]['mixed']} |"
          for d, v in s["pass_rate_by_difficulty"].items()],
        "",
        "| Loại lỗi | Pass rate các lượt có loại lỗi này | Tỉ lệ sửa đúng từng lỗi¹ |", "|---|---|---|",
        *[f"| `{t}` | {pct(v)} | {pct(s['fix_rate_by_error_type'].get(t, rate(0, 0)))} |"
          for t, v in s["pass_rate_by_error_type"].items()],
        "",
        "¹ Chỉ tính trên các lượt có cùng số token với câu gốc; một lượt nhiều lỗi được đếm cho mọi loại lỗi nó chứa.",
        "",
        f"**Theo task:** luôn PASS {s['tasks_always_pass']} · luôn FAIL {s['tasks_always_fail']} · "
        f"có cả PASS lẫn FAIL {s['tasks_mixed']}",
        "",
        "| Lý do loại | Số lượt |", "|---|---|",
        *[f"| `{k}` | {v} |" for k, v in s["reject_reasons"].items()],
        "",
        "### Ví dụ",
        "",
    ]
    for r in pick_examples(kept, 2, key=lambda r: r["difficulty"]):
        L += [f"**Giữ** · `{r['task_id']}` · {r['difficulty']} lỗi {r['error_types']}",
              f"- Câu lỗi: {r['corrupted']}", f"- Output: {r['output'].strip()!r}", ""]
    for r in pick_examples(rejected, 2, key=lambda r: r["reason"].split(":")[0]):
        L += [f"**Loại** · `{r['task_id']}` · lý do `{r['reason']}`",
              f"- Câu lỗi: {r['corrupted']}", f"- Câu gốc: {r['source']}",
              f"- Output: {r['output'].strip()!r}", ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
