#!/usr/bin/env python3
"""llama.cpp (the app's default runner) through ModelRunner: TTFT and decode rate from wall time.

Run from src/backend. Example (CPU, 8 threads, as the app runs it by default):
  LLM_PROVIDER=llama_cpp LLM_MODEL=/abs/path/model.gguf INFERENCE_THREADS=8 CUDA_VISIBLE_DEVICES= \
    PYTHONPATH=. python ../../senior-report/todo/hardware-bench/bench_llama.py prompt_2500.txt

Method: every call gets a unique prefix so llama.cpp cannot reuse a cached prompt.
  TTFT ~ t1 (prefill plus one token); decode tok/s ~ 255 / (t256 - t1), assuming 256 tokens were produced.
The first call loads the model, so it is a discarded warm-up.
"""
import sys
import time
import uuid

from core.model_runner import InferenceConfig, ModelRunner


def timed(runner, prompt, max_tokens):
    cfg = InferenceConfig(max_tokens=max_tokens, temperature=0.0)
    t0 = time.perf_counter()
    runner.generate(prompt, cfg)
    return time.perf_counter() - t0


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        base = fh.read()
    runner = ModelRunner()
    timed(runner, "Warm-up. Reply OK.", 1)  # loads the model; discarded
    for rep in range(3):
        prompt = f"Run {uuid.uuid4().hex}. " + base  # unique prefix: no prompt-cache reuse
        t1 = timed(runner, prompt, 1)
        t256 = timed(runner, prompt, 256)
        print(f"rep {rep}: TTFT ~{t1:.2f} s | decode ~{255 / (t256 - t1):.1f} tok/s")
