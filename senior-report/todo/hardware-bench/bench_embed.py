#!/usr/bin/env python3
"""Embedding throughput for the bundled all-MiniLM-L6-v2 model. Run from src/backend.

Usage: PYTHONPATH=. python bench_embed.py cpu|cuda
"""
import sys
import time

from sentence_transformers import SentenceTransformer

from modules.embeddings import resolve_embedding_model_dir

device = sys.argv[1]
model = SentenceTransformer(str(resolve_embedding_model_dir()), device=device, local_files_only=True)
texts = ["Synthetic lab line: glucose 95 mg/dL, reference 70-100, collected 2026-01-10. " * 12] * 512
for bs in (16, 32, 64):
    model.encode(texts[:bs], batch_size=bs)  # warm-up
    t0 = time.perf_counter()
    model.encode(texts, batch_size=bs)
    dt = time.perf_counter() - t0
    print(f"{device} batch {bs}: {len(texts) / dt:.1f} chunks/s")
