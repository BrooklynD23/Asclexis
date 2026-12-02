#!/usr/bin/env python3
"""Per-page extraction time through the product path. Run from src/backend.

Usage: PYTHONPATH=. python bench_extract.py <synthetic.pdf> <page_count> text|scanned
"""
import asyncio
import io
import sys
import time
from pathlib import Path

from modules.extract import ExtractModule


async def main(pdf, pages, mode):
    mod = ExtractModule()
    data = Path(pdf).read_bytes()
    for i in range(3):  # run 0 includes the first-call model load
        t0 = time.perf_counter()
        if mode == "scanned":
            await mod.extract_from_scanned_pdf(io.BytesIO(data), f"bench-{i}")
        else:
            await mod.extract_from_pdf(io.BytesIO(data), f"bench-{i}")
        dt = time.perf_counter() - t0
        print(f"run {i} ({mode}): {dt:.2f} s total, {dt / pages:.2f} s per page")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]), sys.argv[3]))
