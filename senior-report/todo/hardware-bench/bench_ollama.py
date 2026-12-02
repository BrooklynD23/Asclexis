#!/usr/bin/env python3
"""Ollama timing, cold and warm, one model. Synthetic prompt only. Standard library only.

Usage: python bench_ollama.py <model> <prompt.txt>
"""
import json
import sys
import urllib.request

HOST = "http://127.0.0.1:11434"  # localhost only (local-first rule)


def generate(model, prompt, keep_alive, num_predict=256, think=None):
    body = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": keep_alive,
        "options": {"num_ctx": 8192, "num_predict": num_predict, "temperature": 0},
    }
    if think is not None:
        body["think"] = think  # thinking models only (qwen3); see core/llm/ollama_provider.py:152
    req = urllib.request.Request(
        HOST + "/api/generate",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=900) as resp:
        return json.load(resp)


def report(label, r):
    sec = lambda ns: ns / 1e9
    decode_s = sec(r["eval_duration"])
    print(
        f"{label}: load {sec(r['load_duration']):.2f} s | "
        f"prefill {r['prompt_eval_count']} tok in {sec(r['prompt_eval_duration']):.3f} s | "
        f"decode {r['eval_count']} tok in {decode_s:.2f} s = {r['eval_count'] / decode_s:.1f} tok/s | "
        f"TTFT~{sec(r['load_duration'] + r['prompt_eval_duration']):.2f} s"
    )


if __name__ == "__main__":
    model = sys.argv[1]
    with open(sys.argv[2], encoding="utf-8") as fh:
        prompt = fh.read()
    generate(model, "warm-up", keep_alive=0, num_predict=1)  # unload, so the next call is cold
    report("cold", generate(model, prompt, keep_alive="5m"))
    report("warm (same prompt)", generate(model, prompt, keep_alive="5m"))
