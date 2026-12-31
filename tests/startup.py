"""Measure the application itself from before CreateProcess, using Windows QPC."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time

BASE = Path(__file__).resolve().parents[1]


def measure(exe, folder):
    report = folder / 'startup.json'
    report.unlink(missing_ok=True)
    command = [str(exe), str(folder), "0", "startup"]
    start = time.perf_counter_ns()
    process = subprocess.run([*command, str(start)], cwd=exe.parent, timeout=180, check=True)
    elapsed = (time.perf_counter_ns() - start) / 1e6
    result = json.loads(report.read_text(encoding="utf-8"))
    assert 0 <= result["main"] <= result["interactive"] <= elapsed, (result, elapsed)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, default=BASE / "build/qa/MochiQA.exe")
    ap.add_argument("--runs", type=int, default=6)
    ap.add_argument("--folder", type=Path)
    ns = ap.parse_args()
    folder = ns.folder or Path(tempfile.mkdtemp(prefix="mochi-startup-", dir=BASE / 'build'))
    folder = folder.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    print("Profile:", folder, flush=True)
    rows = []
    for i in range(ns.runs):
        result = measure(ns.exe.resolve(), folder)
        print(f"{i+1:2d}. " + " ".join(f"{k}={v:.1f}" for k, v in result.items()), flush=True)
        rows.append(result)
        (folder / "measurements.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    if len(rows) > 1:
        print("Median after first launch (ms):", {k: round(median(r[k] for r in rows[1:]), 1)
              for k in rows[0]})


if __name__ == "__main__":
    main()
