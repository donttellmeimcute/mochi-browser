"""Measure an unmodified portable Mochi.exe. Each run exits on its own after painting the home."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import time

BASE = Path(__file__).resolve().parents[1]


def measure(exe):
    args = [str(exe), "--medir-inicio"]
    start = time.perf_counter_ns()
    proc = subprocess.run(args, cwd=exe.parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    end = time.perf_counter_ns()
    if proc.returncode or len(proc.stdout.split()) != 3:
        raise RuntimeError("No interactive home timing", proc.returncode, proc.stdout[:120], proc.stderr[:120])
    freq, main, ready = map(int, proc.stdout.split())
    # Windows time.perf_counter_ns() and the .NET Stopwatch use QueryPerformanceCounter.
    main_ms = (main*1_000_000_000 // freq - start) / 1_000_000
    interactive = (ready*1_000_000_000 // freq - start) / 1_000_000
    if not 0 <= main_ms <= interactive <= (end-start)/1_000_000:
        raise RuntimeError("Inconsistent counters", main_ms, interactive)
    return {"main": round(main_ms,2), "interactive": round(interactive,2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=BASE / "out/Mochi/Mochi.exe")
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--out", type=Path, default=BASE / "build/startup-release.json")
    ns = parser.parse_args()
    if not 1 <= ns.runs <= 100:
        parser.error("Use 1 to 100 starts.")
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    exe = ns.exe.resolve(strict=True)
    results = []
    for i in range(ns.runs):
        item = measure(exe)
        results.append(item)
        ns.out.write_text(json.dumps(results, indent=2)+"\n", encoding="utf8")
        print(f"{i+1:2d}   time to Main {item['main']:7.2f} ms   interactive {item['interactive']:7.2f} ms", flush=True)
    scores = [r["interactive"] for r in results]
    print(f"{sum(t < 500 for t in scores)}/{ns.runs} below 500 ms, median for all {median(scores):.2f} ms")
    if len(scores)>1:
        print(f"Median after first launch {median(scores[1:]):.2f} ms")


if __name__ == "__main__":
    main()
