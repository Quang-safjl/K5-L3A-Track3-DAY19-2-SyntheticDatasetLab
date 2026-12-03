"""Thử nhanh độ khó với OpenAI trước khi B chạy thật (phần A dùng để chỉnh độ khó).

Cần: pip install openai, và biến môi trường OPENAI_API_KEY
(đặt trong terminal hoặc trong file .env; .env đã nằm trong .gitignore, KHÔNG commit key).

    python probe_openai.py                     # 30 task x 4 lượt, gpt-4o-mini
    python probe_openai.py --model gpt-4.1-nano --n 30 --k 4

Mục tiêu: pass rate khoảng 30-70%. Nếu quá cao thì tăng --difficulty hoặc dùng model yếu hơn.
"""
from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from pathlib import Path

import env


def load_dotenv():
    p = Path(__file__).parent / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_DROPPED: set[str] = set()


def ask(client, args, prompt: str) -> list[str]:
    """Gọi model k lượt. Model nào từ chối temperature / n / reasoning_effort
    thì bỏ tham số đó và thử lại (dòng gpt-5 chỉ nhận temperature mặc định)."""
    import openai
    kw = {"model": args.model, "messages": [{"role": "user", "content": prompt}],
          "n": args.k, "temperature": args.temperature}
    if args.reasoning_effort:
        kw["reasoning_effort"] = args.reasoning_effort
    for name in list(_DROPPED):
        kw.pop(name, None)
    while True:
        try:
            if "n" in _DROPPED:
                return [c.message.content or "" for _ in range(args.k)
                        for c in client.chat.completions.create(**kw).choices]
            return [c.message.content or "" for c in client.chat.completions.create(**kw).choices]
        except openai.BadRequestError as e:
            msg = str(e)
            if "flagged" in msg or "usage policy" in msg:
                return None   # bộ lọc của OpenAI chặn nhầm prompt: bỏ qua task, không tính
            bad = next((k for k in ("temperature", "reasoning_effort", "n") if k in kw and
                        (f"'{k}'" in msg or f"`{k}`" in msg or f'"{k}"' in msg)), None)
            if bad is None:
                raise
            print(f"   (model không nhận '{bad}', bỏ tham số này và thử lại)")
            _DROPPED.add(bad)
            kw.pop(bad)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-4o-mini")
    ap.add_argument("--n", type=int, default=30, help="số task (seed 1000..)")
    ap.add_argument("--k", type=int, default=4, help="số lượt mỗi task")
    ap.add_argument("--difficulty", type=int, default=None, help="cố định số lỗi (1-6)")
    ap.add_argument("--types", default=None, help="vd. tone,final,dgir,sx,chtr,nl (bỏ nodiac cho khó hơn)")
    ap.add_argument("--out", default="data/probe_runs.jsonl")
    ap.add_argument("--reasoning-effort", default=None,
                    help="cho model reasoning (gpt-5*), vd. minimal / low. Thấp = nhanh, rẻ, yếu hơn")
    ap.add_argument("--list-models", action="store_true", help="liệt kê model chat tài khoản dùng được rồi thoát")
    ap.add_argument("--temperature", type=float, default=0.7)
    args = ap.parse_args()

    load_dotenv()
    from openai import OpenAI
    client = OpenAI()  # đọc OPENAI_API_KEY từ môi trường

    if args.list_models:
        names = sorted(m.id for m in client.models.list())
        skip = ("embedding", "tts", "whisper", "dall-e", "image", "audio", "realtime",
                "transcribe", "moderation", "search", "davinci", "babbage")
        for n in names:
            if not any(k in n for k in skip):
                print(n)
        return

    types = args.types.split(",") if args.types else None
    fout = open(args.out, "w", encoding="utf-8")
    skipped = []
    by_diff = defaultdict(lambda: [0, 0])
    per_task, reasons = [], defaultdict(int)
    for seed in range(1000, 1000 + args.n):   # seed riêng, không trùng dữ liệu B sinh
        t = env.reset(seed, difficulty=args.difficulty, error_types=types)
        outs = ask(client, args, env.build_prompt(t))
        if outs is None:
            skipped.append(t["task_id"])
            print(f"{t['task_id']} BỎ QUA: OpenAI chặn prompt (flagged)  {t['corrupted']}")
            continue
        passes, fails = 0, []
        for i, out in enumerate(outs):
            ok, why = env.verify(t, out)
            passes += ok
            reasons[why.split(":")[0]] += 1
            if not ok:
                fails.append((out, why))
            fout.write(json.dumps({**t, "model": args.model, "sample_idx": i, "output": out,
                                   "verdict": "PASS" if ok else "FAIL", "reason": why},
                                  ensure_ascii=False) + "\n")
        by_diff[t["difficulty"]][0] += passes
        by_diff[t["difficulty"]][1] += args.k
        per_task.append(passes)
        print(f"{t['task_id']} d={t['difficulty']} {passes}/{args.k}  {t['corrupted']}")
        for out, why in fails[:2]:
            print(f"      FAIL [{why}] -> {out!r}")
        if fails:
            print(f"      gốc: {t['source']}")

    total, runs = sum(per_task), len(per_task) * args.k
    print(f"\nModel {args.model}: pass rate {total}/{runs} = {total / runs:.0%}"
          f"  ({len(per_task)} task chạy được, bỏ qua {len(skipped)}: {skipped})")
    for d in sorted(by_diff):
        p, n = by_diff[d]
        print(f"  {d} lỗi: {p}/{n} = {p / n:.0%}")
    mixed = sum(0 < p < args.k for p in per_task)
    print(f"Task có cả PASS lẫn FAIL: {mixed}/{len(per_task)}")
    print("Lý do:", dict(reasons))
    print(f"Đã lưu mọi output vào {args.out}")


if __name__ == "__main__":
    main()
