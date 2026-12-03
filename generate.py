"""LAB 19 · Phần B · Gọi model sinh output cho từng task, ghi data/runs.jsonl.

Không cần API key. Hai backend:
  ollama        (mặc định) gọi http://localhost:11434, cần `ollama pull qwen2.5:1.5b`
  transformers  chạy trên Colab/Kaggle, cần `pip install transformers torch accelerate`

    python generate.py                                   # seed 0-39, k=6, qwen2.5:1.5b
    python generate.py --model qwen2.5:0.5b --k 8
    python generate.py --backend transformers --model Qwen/Qwen2.5-1.5B-Instruct
    python generate.py --difficulty 1                     # nếu pass rate quá thấp
    python generate.py --backend openai --model gpt-5-nano --reasoning-effort minimal

Chạy lại cùng lệnh sẽ bỏ qua các lượt đã có trong file (chạy tiếp được nếu bị ngắt).
Dùng --fresh để xoá file cũ và chạy lại từ đầu.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

import env


# ------------------------------------------------------------------ backends
class Ollama:
    def __init__(self, model: str, host: str):
        self.model, self.url = model, host.rstrip("/") + "/api/chat"

    def __call__(self, prompt: str, temperature: float, seed: int) -> str:
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {"temperature": temperature, "seed": seed, "num_predict": 200},
        }
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())["message"]["content"]


class OpenAIChat:
    """Cần `pip install openai` và OPENAI_API_KEY (biến môi trường hoặc file .env)."""

    def __init__(self, model: str, reasoning_effort: str | None):
        from probe_openai import load_dotenv   # dùng lại hàm đọc .env của A
        load_dotenv()
        import openai
        self.openai, self.client, self.model = openai, openai.OpenAI(), model
        self.extra = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}
        self.dropped: set[str] = set()

    def __call__(self, prompt: str, temperature: float, seed: int) -> str:
        kw = {"model": self.model, "messages": [{"role": "user", "content": prompt}],
              "temperature": temperature, "seed": seed, **self.extra}
        while True:
            for k in self.dropped:
                kw.pop(k, None)
            try:
                return self.client.chat.completions.create(**kw).choices[0].message.content or ""
            except self.openai.BadRequestError as e:
                bad = next((k for k in ("temperature", "seed", "reasoning_effort")
                            if k in kw and k in str(e)), None)
                if bad is None:
                    raise            # vd. prompt bị flagged -> ghi vào call_error
                print(f"   (model không nhận '{bad}', bỏ tham số này)", file=sys.stderr)
                self.dropped.add(bad)


class Transformers:
    def __init__(self, model: str):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(model)
        self.model = AutoModelForCausalLM.from_pretrained(
            model, torch_dtype="auto", device_map="auto")

    def __call__(self, prompt: str, temperature: float, seed: int) -> str:
        self.torch.manual_seed(seed)
        text = self.tok.apply_chat_template([{"role": "user", "content": prompt}],
                                            tokenize=False, add_generation_prompt=True)
        ids = self.tok(text, return_tensors="pt").to(self.model.device)
        out = self.model.generate(**ids, max_new_tokens=200, do_sample=True,
                                  temperature=temperature, top_p=0.95)
        return self.tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["ollama", "transformers", "openai"], default="ollama")
    ap.add_argument("--reasoning-effort", default=None, help="chỉ cho openai gpt-5*, vd. minimal")
    ap.add_argument("--model", default="qwen2.5:1.5b")
    ap.add_argument("--host", default="http://localhost:11434")
    ap.add_argument("--seeds", default="0-39", help="khoảng seed, vd. 0-39")
    ap.add_argument("--k", type=int, default=6, help="số lượt mỗi task (4-8)")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--difficulty", type=int, default=None, help="cố định số lỗi 1-3 (mặc định theo seed)")
    ap.add_argument("--types", default=None, help="chỉ dùng các loại lỗi này, vd. tone,sx,chtr")
    ap.add_argument("--out", default="data/runs.jsonl")
    ap.add_argument("--fresh", action="store_true", help="xoá file out cũ trước khi chạy")
    args = ap.parse_args()

    lo, hi = map(int, args.seeds.split("-"))
    types = args.types.split(",") if args.types else None
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.fresh and out.exists():
        out.unlink()

    # các lượt đã có -> bỏ qua (chạy tiếp được)
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["seed"], r["sample_idx"], r["model"]))

    if args.backend == "ollama":
        call = Ollama(args.model, args.host)
    elif args.backend == "openai":
        call = OpenAIChat(args.model, args.reasoning_effort)
    else:
        call = Transformers(args.model)
    dropped = getattr(call, "dropped", set())

    t0, n_new = time.time(), 0
    with out.open("a", encoding="utf-8") as f:
        for seed in range(lo, hi + 1):
            task = env.reset(seed, difficulty=args.difficulty, error_types=types)
            prompt = env.build_prompt(task)
            for i in range(args.k):
                if (seed, i, args.model) in done:
                    continue
                try:
                    output = call(prompt, args.temperature, seed * 1000 + i)
                    error = None
                except Exception as e:  # ghi lại lỗi gọi model, không bịa output
                    output, error = "", f"{type(e).__name__}: {e}"
                    print(f"  ! {task['task_id']}#{i} lỗi gọi model: {error}", file=sys.stderr)
                    if n_new == 0 and "Connection refused" in error:
                        sys.exit(f"Không kết nối được {args.host}. Bật Ollama (`ollama serve`) rồi chạy lại.")
                rec = {
                    **task,
                    "prompt": prompt,
                    "model": args.model,
                    "backend": args.backend,
                    # None nếu model không nhận temperature (dòng gpt-5 chỉ chạy mặc định)
                    "temperature": None if "temperature" in dropped else args.temperature,
                    "sample_idx": i,
                    "output": output,          # output thô, chưa làm sạch
                    "call_error": error,
                    "verdict": None,           # filter.py sẽ chấm
                    "reason": None,
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                n_new += 1
            print(f"{task['task_id']} d={task['difficulty']} {task['error_types']}  "
                  f"{task['corrupted']}")
    print(f"\nĐã ghi thêm {n_new} lượt vào {out} trong {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
